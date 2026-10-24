"""HTTP-only fallback: streamlit run scripts/streamlit_app.py -- --api URL."""

import argparse
import json
import os
import re
from datetime import UTC, datetime
from urllib.parse import quote, urlsplit

import httpx
import streamlit as st

TOPICS_FALLBACK = "topics unavailable: showing themes"
OFFLINE_ASK = "live questions need the network; try a rehearsed question"
TRUST_LABEL = "heuristic trust (hand-set weights)"
# Dimension names follow this project's S9 contract; no pipeline imports.
TRUST_DIMENSIONS = (
    "source_reliability", "temporal_freshness", "corroboration",
    "citation_quality", "internal_consistency", "provenance_integrity",
)


def escape_markdown(text: str) -> str:
    """Keep untrusted text literal, including Streamlit colour/LaTeX syntax."""
    return re.sub(r"([\\`*_{}\[\]()#+.!|<>&~$:=\-])", r"\\\1", str(text))


def classify_card(card: dict) -> dict:
    """S8 display decisions; failures match the complete citation pair."""
    label = card.get("label")
    verification = card.get("verification") or {}
    verdict = verification.get("verdict", "UNCHECKED") if label else "UNLABELLED"
    failures = verification.get("failures") or []
    failed = {(item.get("record_id"), item.get("quote")) for item in failures}
    mark = {"VERIFIED": "✓ verified", "PARTIAL": "passed"}.get(verdict, "not verified")
    citations = (label or {}).get("citations", [])
    quotes = [dict(item, mark=mark) for item in citations
              if (item.get("record_id"), item.get("quote")) not in failed]
    quotes.extend(dict(item, mark="failed") for item in failures)
    reason = verification.get("explanation") or (
        "Not checked by the verifier." if label and card.get("verification") is None
        else "No verifier explanation.")
    if card.get("topic_id") and not label:
        attempts = card.get("label_attempts") or []
        last = attempts[-1] if attempts else {}  # Same rule as the React card: last attempt only.
        reason = verification.get("explanation") or last.get("error") or "No label attempt recorded."
    elif not label:
        attempts = card.get("label_attempts") or []
        last = attempts[-1] if attempts else {}
        reason = (card.get("error") or last.get("error")
                  or (f"Provider refusal: {last['refusal_category']}"
                      if last.get("refusal_category") else None)
                  or (last.get("verification") or {}).get("explanation")
                  or ("Last label attempt returned no label." if attempts
                      else "No label attempt recorded."))
    return {"verdict": verdict, "muted": verdict not in {"VERIFIED", "PARTIAL"},
            "reason": reason, "quotes": quotes}


def badge_text(state: dict | None) -> list[str]:
    state = state or {}
    badges = []
    if state.get("emerging"):
        badges.append(f"Emerging · {state['emerging_score'] + 1:.1f}× baseline")
    if state.get("fading"):
        badges.append("Fading")
    return badges


# Mirrors web/src/api/share.ts: observed share headline, smoothed share (EMA) line.
RECENT_BUCKETS = 7


def percent(value: float) -> str:
    if 0 < value < 0.0005:
        return "<0.1%"
    return f"{value * 100:.1f}%"


def share_text(state: dict, meta: dict) -> str | None:
    """Headline for the share chart; None without daily shares."""
    x, s = state.get("x"), state.get("s") or []
    if not x:
        return None
    unit = "day" if (state.get("bucket_seconds") or meta.get("bucket_seconds")) == 86400 else "bucket"
    recent = x[-RECENT_BUCKETS:]
    reviews = sum((state.get("n") or [])[-RECENT_BUCKETS:])
    count = f"{reviews:,} {'review' if reviews == 1 else 'reviews'} · " if state.get("n") else ""
    return (f"{percent(sum(recent) / len(recent))} of reviews · last {len(recent)} {unit}"
            f"{'' if len(recent) == 1 else 's'} ({count}smoothed {percent(s[-1]) if s else 'n/a'})")


def fallback_list(meta: dict, topics_unavailable: bool) -> list[str]:
    return list(dict.fromkeys([*(meta.get("fallbacks") or []),
                               *([TOPICS_FALLBACK] if topics_unavailable else [])]))


class ApiError(Exception):
    def __init__(self, status: int, payload=None):
        self.status = status
        self.payload = payload if isinstance(payload, dict) else {}
        super().__init__(f"API request failed (HTTP {status})")


def ask_error(error: ApiError) -> str:
    if error.payload.get("error"):
        return str(error.payload["error"])
    if error.status == 503:
        return OFFLINE_ASK
    if error.status == 422:
        return "Question validation failed: enter a question between 1 and 500 characters."
    return str(error)


@st.cache_resource
def http_client() -> httpx.Client:
    # A thread-safe connection pool shared across Streamlit reruns and sessions.
    return httpx.Client(timeout=5, trust_env=False)


def fetch_json(client: httpx.Client, method: str, url: str, **kwargs) -> tuple[int, object]:
    response = client.request(method, url, timeout=35 if method == "POST" else 5, **kwargs)
    try:
        payload = response.json()
    except ValueError:
        payload = None
    return response.status_code, payload


@st.cache_data(ttl=30, show_spinner=False)
def cached_get(base_url: str, path: str, _client: httpx.Client) -> tuple[int, object]:
    # Only URL/path form the key; the resource is not data. Cache 404s too so a
    # missing /topics endpoint is not retried on every click. Connection failures
    # raise and are never cached.
    return fetch_json(_client, "GET", base_url + path)


class ApiClient:
    def __init__(self, base_url: str, transport=None):
        self.base_url = base_url.rstrip("/")
        self.client = (httpx.Client(timeout=5, trust_env=False, transport=transport)
                       if transport is not None else http_client())

    def request(self, method: str, path: str, **kwargs) -> dict:
        try:
            if method == "GET":
                status, payload = cached_get(self.base_url, path, self.client)
            else:
                status, payload = fetch_json(self.client, method, self.base_url + path, **kwargs)
            if status >= 400:
                raise ApiError(status, payload)
            if not isinstance(payload, dict):
                raise ApiError(status, {"error": "Expected a JSON object"})
            return payload
        except httpx.HTTPError:
            raise ApiError(0, {"error": f"Cannot reach the API at {self.base_url}"}) from None

    def theme(self, theme_id: str) -> dict:
        return self.request("GET", "/themes/" + quote(theme_id, safe=""))

    def record(self, record_id: str) -> dict:
        return self.request("GET", "/records/" + quote(record_id, safe=""))


def load_topics(api: ApiClient) -> tuple[dict, bool]:
    try:
        return api.request("GET", "/topics"), False
    except ApiError as error:
        if error.status != 404:
            raise
        return api.request("GET", "/themes"), True


def api_url(argv=None) -> str:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=os.environ.get("UNWRAP_API", "http://127.0.0.1:8000"))
    return parser.parse_args(argv).api.rstrip("/")


def plain(text, muted=False):
    # The card's caption carries the greyed state; bodies stay verbatim,
    # including line breaks. Never put escaped Markdown inside colour syntax.
    # `muted` only documents the call site; st.text has no colour.
    st.text(str(text))


def show_error(error: ApiError):
    st.error(escape_markdown(error.payload.get("error") or str(error)))


def source_link(uri: str):
    try:
        parsed = urlsplit(uri)
        safe = parsed.scheme in {"http", "https"} and bool(parsed.hostname)
    except ValueError:
        safe = False
    if safe:
        st.link_button("Source ↗", uri)
    else:
        plain("Source link unavailable")


def open_theme(theme_id: str):
    st.session_state["selected_theme"] = theme_id


def theme_button(theme_id: str, key: str):
    st.button("Open theme · " + escape_markdown(theme_id), key=key,
              on_click=open_theme, args=(theme_id,))


def render_quote(item: dict, api: ApiClient, key: str, muted: bool):
    plain(item["mark"], muted)
    plain(item["quote"], muted)
    plain("Record: " + str(item.get("record_id", "")), muted)
    if item.get("reason"):
        plain(item["reason"], muted)
    try:
        record = api.record(item["record_id"])
    except ApiError as error:
        show_error(error)
        return
    source_link(record.get("source_uri", ""))
    if st.checkbox("Show record", key=key):
        plain(record.get("source_type", ""), muted)
        timestamp = record.get("timestamp_source")
        date = human_date(timestamp)
        plain(f"Source timestamp: {date}", muted)
        plain(record.get("content_raw", ""), muted)


def shifting_text(drift: dict, meta: dict) -> str:
    """Each theme is read out at its own latest scored bucket, so name that bucket's date."""
    bucket, origin, seconds = drift.get("bucket"), meta.get("bucket_origin"), meta.get("bucket_seconds")
    if not isinstance(bucket, int) or origin is None or not seconds:
        return "Shifting"
    return "Shifting · as of " + datetime.fromtimestamp(origin + bucket * seconds, UTC).date().isoformat()


def loose_text(drift: dict) -> str | None:
    """Quotes come only from a theme's tighter three quarters; say what that set aside."""
    day, loose = drift.get("day_blocks"), drift.get("loose_blocks")
    if not isinstance(day, int) or not isinstance(loose, int):
        return None
    if not drift.get("quotes"):
        if day > 0 and loose == day:
            return (f"All {day} passages from that day are among this theme's least typical quarter, so none "
                    "is quoted. This may be new content attaching to the theme, or loose membership.")
        return "No passage from that day could be quoted."
    if not loose:
        return None
    set_aside = f"{loose} of {day} passages from that day are among this theme's least typical quarter and are not quoted."
    if 2 * loose >= day:
        return set_aside + " Most of that day is loosely attached, so these quotes may not be what moved the flag."
    return set_aside


def render_card(card: dict, meta: dict, api: ApiClient, key: str, *, detail=False):
    history_error = None
    if not card.get("label") and "label_attempts" not in card and card.get("theme_id"):
        try:
            card = api.theme(card["theme_id"])
        except ApiError as error:
            history_error = error
    view = classify_card(card)
    muted = view["muted"]
    label = card.get("label") or {}
    with st.container(border=True):
        if muted:
            st.caption("Greyed · " + view["verdict"])
        title = label.get("label") or (
            "Unlabelled topic · " + card["topic_id"] if card.get("topic_id")
            else "Unlabelled · " + card.get("theme_id", "answer"))
        if muted:
            plain(title, muted=True)
        else:
            st.subheader(escape_markdown(title))
        if card.get("topic_id"):
            count = len(card.get("theme_ids") or [])
            plain(f"{count} member {'theme' if count == 1 else 'themes'}", muted)
        plain(view["verdict"], muted)
        if label:
            plain(label.get("summary", ""), muted)
        plain(view["reason"], muted)
        if history_error:
            plain("Last attempt unavailable: " + str(history_error), muted)
        if card.get("error") and label:
            plain(card["error"], muted)
        if "record_count" in card:
            plain(f"{card['record_count']} records", muted)
        state = card.get("state") or {}
        for badge in badge_text(state):
            plain(badge, muted)
        if (card.get("drift") or {}).get("shifting"):
            plain(shifting_text(card["drift"], meta), muted)
        share = share_text(state, meta) if state.get("s") else None
        if share:
            plain("Observed share: " + share, muted)
            st.line_chart({"daily share (%)": [value * 100 for value in state["x"]],
                           "smoothed share (%)": [value * 100 for value in state["s"]]},
                          x_label="bucket", y_label="% of reviews")
        elif state.get("s"):
            plain("Smoothed share over time", muted)
            plain(f"{percent(state['s'][-1])} smoothed share · latest", muted)
            st.line_chart({"smoothed share (%)": [value * 100 for value in state["s"]]},
                          x_label="bucket", y_label="% of reviews")
        elif card.get("topic_id") and card.get("state") is None:
            latest = meta.get("latest_bucket")
            counts = card.get("bucket_counts")
            if isinstance(latest, int) and latest >= 0 and counts:
                plain("Records per bucket (all member themes)", muted)
                st.line_chart([counts.get(str(bucket), 0) for bucket in range(latest + 1)])
        if label:
            confidence = label.get("confidence")
            value = f"{confidence:.2f}" if confidence is not None else "unavailable"
            plain(f"Confidence: {value} · model self-report", muted)
        for index, item in enumerate(view["quotes"]):
            render_quote(item, api, f"{key}:quote:{index}", muted)
        if label and not view["quotes"]:
            plain("No citations supplied.", muted)
        trust = card.get("trust")
        if trust is not None:
            with st.expander(TRUST_LABEL):
                for dimension in TRUST_DIMENSIONS:
                    plain(f"{dimension}: {trust.get(dimension, 'unavailable')}", muted)
                    plain((meta.get("trust_formulas") or {}).get(dimension, "Formula unavailable"), muted)
                    weight = (meta.get("trust_weights") or {}).get(dimension)
                    if weight is not None:
                        plain(f"Weight: {weight}", muted)
                plain(f"Total: {trust.get('total', 'unavailable')} · weighted mean, not a learned score.", muted)
        if card.get("theme_id") and not detail:
            theme_button(card["theme_id"], f"{key}:open")


def render_topics(payload: dict, fallback: bool, meta: dict, api: ApiClient):
    if fallback:
        for index, theme in enumerate(payload["themes"]):
            render_card(theme, meta, api, f"topics:theme:{index}")
        if not payload["themes"]:
            plain("No themes available.")
        return
    topics = payload.get("topics", [])
    if not topics:
        plain("No topics available.")
    for index, topic in enumerate(topics):
        render_card(topic, meta, api, f"topic:{index}")
        ids = topic.get("theme_ids", [])
        with st.expander(f"{len(ids)} member {'theme' if len(ids) == 1 else 'themes'} · open cards"):
            # Preserve API topic/member order; never rank again in the UI.
            for member_index, theme_id in enumerate(ids):
                try:
                    render_card(api.theme(theme_id), meta, api, f"topic:{index}:member:{member_index}")
                except ApiError as error:
                    plain("Member theme: " + theme_id)
                    show_error(error)


def render_detail(meta: dict, api: ApiClient):
    theme_id = st.session_state.get("selected_theme")
    if not theme_id:
        plain("Choose Open theme on a card to see its detail and children here.")
        return
    try:
        theme = api.theme(theme_id)
        render_card(theme, meta, api, "detail:" + theme_id, detail=True)
        drift = theme.get("drift") or {}
        if drift.get("shifting") and (drift.get("quotes") or isinstance(drift.get("day_blocks"), int)):
            st.subheader("Why Shifting")
            plain(shifting_text(drift, meta) + ". Synthetic-calibrated threshold; exploratory signal, "
                  "not verified semantic change.")
            if loose_text(drift):
                plain(loose_text(drift))
            for item in drift.get("quotes") or []:
                plain(item["quote"])
                plain(f"Record: {item['record_id']} · Block: {item['block_id']}")
        if theme.get("parent_theme_id"):
            theme_button(theme["parent_theme_id"], "detail:parent")
        st.subheader("Child themes")
        children = theme.get("children", [])
        if not children:
            plain("No child themes.")
        for index, child in enumerate(children):
            render_card(child, meta, api, f"detail:child:{index}")
    except ApiError as error:
        show_error(error)


NOTE_DISCLAIMER = "Every fragment is a real review. The order is the bot's."
NO_FRAGMENTS_TEXT = "The reviews don't have the words for that."
UNWRAPPED_FALLBACK = "unwrapped unavailable: showing Topics"


def human_date(value, year=True):
    if value is None:
        return "unavailable"
    try:
        date = (datetime.fromtimestamp(value, UTC) if isinstance(value, (int, float))
                else datetime.fromisoformat(str(value)))
        if date.tzinfo:
            date = date.astimezone(UTC)
        return f"{date:%b} {date.day}" + (f", {date.year}" if year else "")
    except ValueError:
        return str(value)


def window_text(window):
    same_year = str(window.get("start"))[:4] == str(window.get("end"))[:4]
    return (f"{human_date(window.get('start'), not same_year)} – "
            f"{human_date(window.get('end'))} · {window.get('days')} days")


def unwrapped_title(card, window):
    if card.get("withheld") and card["card_id"] == "C4":
        return "Nothing broke this window"
    if not card.get("withheld") and card["card_id"] == "C4":
        numbers, parameters = card.get("numbers", {}), card.get("parameters", {})
        start = numbers.get("period_start", parameters.get("period_start"))
        kind = numbers.get("period_kind", parameters.get("period_kind"))
        if start:
            if kind == "month":
                return datetime.fromisoformat(start).strftime("%B")
            return ("Week of " if kind == "week" else "") + human_date(start, False)
    title = card["title"]
    for value in (window.get("start"), window.get("end")):
        if value:
            title = title.replace(value, human_date(value, False))
    return title


def evidence_labels(api):
    labels = {}
    for path, field, id_key in (("/themes", "themes", "theme_id"), ("/topics", "topics", "topic_id")):
        try:
            for item in api.request("GET", path).get(field, []):
                label = (item.get("label") or {}).get("label")
                if label:
                    labels[item[id_key]] = label
        except ApiError:
            pass  # Optional labels; missing labels fall back to IDs.
    return labels


def short_label(label):
    return label[:47].rstrip() + "…" if len(label) > 48 else label


def answer_source(source):
    return {"cache": "Rehearsed answer", "live": "Live answer",
            "lucky_dip": "Lucky dip · assembled without a model"}.get(source, source)


def fragment_failure(reason):
    return {"FRAGMENT_TOO_SHORT": "fewer than 3 words",
            "NOT_WORD_ALIGNED": "cut in the middle of a word"}.get(reason, reason)


METRIC_LABELS = {
    "C1": {"reviews": "Reviews", "negative": "Negative reviews", "positive": "Positive reviews",
           "neutral": "Neutral reviews", "negative_share": "Negative", "positive_share": "Positive",
           "busiest_day": "Busiest day", "busiest_day_reviews": "Reviews that day", "unrated": "Unrated reviews"},
    "C2": {"members": "Negative reviews about this topic", "all_polarity_reviews": "Negative reviews overall",
           "share_of_all_polarity": "Share of all negative reviews", "topic_negative_share": "Negative within this topic",
           "topic_reviews": "Reviews about this topic"},
    "C3": {"members": "Positive reviews about this topic", "all_polarity_reviews": "Positive reviews overall",
           "share_of_all_polarity": "Share of all positive reviews", "topic_negative_share": "Negative within this topic",
           "topic_reviews": "Reviews about this topic"},
    "C4": {}, "C5": {"helpful_votes": "Helpful votes"}, "C6": {"playtime_hours": "Hours played before this review"},
    "C7": {"growth_ratio": "Growth in review share", "first_share": "Share in the first third",
           "last_share": "Share in the last third", "first_members": "Topic reviews in the first third",
           "last_members": "Topic reviews in the last third"}, "C8": {},
}


def metric_text(name, value):
    if name == "busiest_day":
        return human_date(value)
    if isinstance(value, (int, float)):
        if "share" in name and "lift" not in name:
            return percent(value)
        return f"{value:.2f}×" if name == "growth_ratio" else f"{value:,.0f}"
    return str(value)


def render_ransom(answer: dict, api: ApiClient, key: str):
    plain(answer.get("question", ""))
    labels = evidence_labels(api)
    if answer.get("error") == "NO_FRAGMENTS":
        plain(NO_FRAGMENTS_TEXT)
        render_related(answer, api, key, labels, nearest=True)
        return
    verification = answer.get("verification") or {}
    verdict = verification.get("verdict", "UNCHECKED")
    muted = verdict not in {"VERIFIED", "PARTIAL"}
    if muted:
        st.caption("Greyed · " + verdict)
    plain(verdict, muted)
    plain(NOTE_DISCLAIMER, muted)
    plain(answer_source(answer.get("source", "unavailable")), muted)
    if answer.get("window"):
        plain("Window: " + str(answer["window"].get("label", "filtered")), muted)
    if answer.get("error"):
        plain(answer["error"], muted)
    plain(f"{verification.get('passed', 0)}/{verification.get('checked', 0)} fragments passed", muted)
    failures = verification.get("failures") or []
    failed = {(item.get("record_id"), item.get("quote")) for item in failures}
    if not muted and not answer.get("error"):
        fragments = [item for item in answer.get("fragments", [])
                     if (item.get("record_id"), item.get("quote")) not in failed]
        for index, item in enumerate(fragments, 1):
            plain(f"{index}. {item['quote']}")
            label = labels.get(item["theme_id"], item["theme_id"])
            caption = (f"{index} · {human_date(item['date'])} · {label} · "
                       f"{'✓ verified' if verdict == 'VERIFIED' else 'passed'}")
            uri = item["source_uri"]
            parsed = urlsplit(uri)
            safe_uri = quote(uri, safe=":/?#&=%@+;,~!$*-._")
            link = (f" · [Source ↗]({safe_uri})" if parsed.scheme in {"http", "https"} and parsed.hostname else "")
            st.caption(escape_markdown(caption) + link)
            if st.checkbox("Show record", key=f"{key}:fragment:{index}"):
                try:
                    record = api.record(item["record_id"])
                    plain("Record: " + item["record_id"])
                    plain(record.get("content_raw", ""))
                except ApiError as error:
                    show_error(error)
    if failures:
        plain("Failed fragments — not included in the note", muted)
        for item in failures:
            plain(item.get("quote", ""), muted)
            reason = item.get("reason", "")
            plain(f"Record: {item.get('record_id', '')} · failed · {fragment_failure(reason)} ({reason})", muted)
    render_related(answer, api, key, labels)


def open_related(topic_id, is_theme):
    st.session_state["selected_related"] = (topic_id, is_theme)
    st.session_state["main_view"] = "Theme detail"


def render_related(answer, api, key, labels, *, nearest=False):
    if answer.get("topic_ids"):
        plain("Nearest topics:" if nearest else "Related topics:")
    for index, topic_id in enumerate(answer.get("topic_ids", [])):
        label = labels.get(topic_id, topic_id)
        if nearest:
            st.button(escape_markdown(short_label(label)), help=label, key=f"{key}:nearest:{index}",
                      on_click=open_related, args=(topic_id, topic_id in answer.get("theme_ids", [])))
            continue
        with st.expander("Related topic · " + escape_markdown(short_label(label))):
            st.caption(escape_markdown(label), help=label)
            try:
                if topic_id in answer.get("theme_ids", []):
                    render_card(api.theme(topic_id), {}, api, f"{key}:related:{index}")
                else:
                    topic = api.request("GET", "/topics/" + quote(topic_id, safe=""))
                    render_card(topic, {}, api, f"{key}:related:{index}")
            except ApiError as error:
                show_error(error)


def render_unwrapped(payload: dict, api: ApiClient):
    window = payload.get("window") or {}
    for index, card in enumerate(payload.get("cards", [])):
        with st.container(border=True):
            withheld = card.get("withheld")
            title = unwrapped_title(card, window)
            st.subheader(escape_markdown(title))
            plain(window_text(window))
            if withheld:
                plain(withheld)
            else:
                numbers = card.get("numbers", {})
                if card["card_id"] == "C4":
                    plain(f"{numbers.get('reviews', 0):,.0f} reviews · "
                          f"{numbers.get('negative_share', 0) * 100:.0f}% negative "
                          f"({numbers.get('window_negative_share', 0) * 100:.0f}% usual)")
                    if card.get("topic_label"):
                        plain("Driver: " + card["topic_label"])
                    if numbers.get("app_version"):
                        plain("Version " + numbers["app_version"])
                else:
                    for name, label in METRIC_LABELS.get(card["card_id"], {}).items():
                        if name in numbers and (name != "unrated" or numbers[name] > 0):
                            plain(f"{label}: {metric_text(name, numbers[name])}")
                    if card.get("topic_label"):
                        plain(card["topic_label"])
                if card["card_id"] == "C8" and card.get("note"):
                    render_ransom(card["note"], api, f"unwrapped:{index}:note")
                else:
                    view = classify_card({"label": {"citations": card.get("quotes", [])[:3]},
                                          "verification": card.get("verification")})
                    if view["muted"]:
                        st.caption("Greyed · " + view["verdict"])
                    plain(view["verdict"])
                    plain(f"Evidence · {len(card.get('quotes', [])[:3])} quotes · {view['reason']}")
                    for quote_index, item in enumerate(view["quotes"]):
                        render_quote(item, api, f"unwrapped:{index}:quote:{quote_index}", view["muted"])
            with st.expander("How this was computed"):
                plain(card["rule"])
                plain(json.dumps(card.get("numbers", {}), ensure_ascii=False, indent=2))
                plain(json.dumps(card.get("parameters", {}), ensure_ascii=False, indent=2))


def render_ask(meta: dict, api: ApiClient):
    st.subheader("Ask the evidence")
    with st.form("ask"):
        mode = st.radio("Answer style", ["Answer normally", "Ransom note"])
        question = st.text_input("Your question", max_chars=500)
        submitted = st.form_submit_button("Ask")
        lucky = st.form_submit_button("Lucky dip · assembled without a model")
    if submitted or lucky:
        st.session_state.pop("ask_answer", None)
        st.session_state.pop("ask_error", None)
        if not question.strip() or len(question) > 500:
            st.session_state["ask_error"] = "Enter a question between 1 and 500 characters."
        else:
            try:
                with st.spinner("Checking evidence…"):
                    ransom_mode = lucky or mode == "Ransom note"
                    body = {"question": question.strip()}
                    if ransom_mode:
                        body["mode"] = "lucky_dip" if lucky else "live"
                    st.session_state["ask_answer"] = api.request("POST", "/ransom" if ransom_mode else "/ask", json=body)
            except ApiError as error:
                st.session_state["ask_error"] = ask_error(error)
    if st.session_state.get("ask_error"):
        st.error(escape_markdown(st.session_state["ask_error"]))
    answer = st.session_state.get("ask_answer")
    if answer:
        if "fragments" in answer:
            render_ransom(answer, api, "ask:note")
            return
        plain(answer_source(answer.get("source", "unavailable")))
        plain(answer.get("question", ""))
        if answer.get("window"):
            plain("Window: " + str(answer["window"].get("label", "filtered")))
        render_card(answer, meta, api, "ask:answer")
        for index, theme_id in enumerate(answer.get("theme_ids", [])):
            theme_button(theme_id, f"ask:related:{index}")


@st.cache_data(ttl=30, show_spinner=False)
def hub_catalog(base_url: str):
    """Cache optional discovery failures too, without repeating them on each UI click."""
    try:
        client = http_client()
        status, info = cached_get(base_url, "/hub", client)
        if status != 200 or not isinstance(info, dict) or "default_dataset" not in info:
            return None
        status, rows = cached_get(base_url, "/datasets", client)
        if status != 200 or not isinstance(rows, list):
            return None
    except Exception:  # noqa: BLE001 -- optional discovery must not break the legacy UI.
        return None
    return info, rows


def dataset_api_url(base_url: str) -> str:
    """Optional hub discovery; keep the single-server fallback unchanged on failure."""
    catalog = hub_catalog(base_url)
    if catalog is None:
        return base_url
    info, rows = catalog
    rows = [row for row in rows if isinstance(row, dict)
            and re.fullmatch(r"[a-z0-9_]{1,64}", str(row.get("slug", "")))]
    st.sidebar.caption("Add a game or app in React: http://127.0.0.1:5173/#/build")
    if not rows:
        return base_url
    slugs = [row["slug"] for row in rows]
    titles = {row["slug"]: (f"{row.get('title', row['slug'])} · "
              f"{'Steam' if row.get('source_type') == 'steam' else 'Google Play'} · "
              f"{row.get('records', 'unknown')} records") for row in rows}
    default = info.get("default_dataset")
    selected = st.sidebar.selectbox("Dataset", slugs, index=slugs.index(default) if default in slugs else 0,
                                    format_func=titles.get, key="dataset_picker:" + base_url)
    return base_url + "/d/" + selected


def main(argv=None):
    base_url = api_url(argv)
    st.set_page_config(page_title="Attributable Theme Tracker", layout="wide")
    st.title("Attributable Theme Tracker")
    base_url = dataset_api_url(base_url)
    # Do not retain an answer or selection after changing API/dataset servers.
    if st.session_state.get("api_url") != base_url:
        for key in ("ask_answer", "ask_error", "selected_theme", "selected_related", "main_view"):
            st.session_state.pop(key, None)
        st.session_state["api_url"] = base_url
    api = ApiClient(base_url)
    meta, fallback = {}, False
    try:
        payload, fallback = load_topics(api)
        meta = payload.get("meta") or {}
    except ApiError as error:
        payload = None
        show_error(error)
    plain("Dataset: " + str(meta.get("dataset") or base_url))
    deck = None
    unwrapped_fallbacks = []
    try:
        deck = api.request("GET", "/unwrapped")
        unwrapped_fallbacks = deck.get("fallbacks", [])
    except ApiError as error:
        if error.status == 404:
            unwrapped_fallbacks = [UNWRAPPED_FALLBACK]
        else:
            show_error(error)
    unwrapped_tab, topics_tab, emerging_tab, detail_tab = st.tabs(
        ["Unwrapped", "Topics", "Emerging", "Theme detail"], key="main_view", on_change="rerun")
    with unwrapped_tab:
        if deck is not None:
            render_unwrapped(deck, api)
        else:
            plain("Unwrapped unavailable. Browse the Topics tab.")
    with topics_tab:
        if payload is not None:
            render_topics(payload, fallback, meta, api)
    with emerging_tab:
        try:
            emerging = api.request("GET", "/emerging")
            if not emerging.get("themes"):
                plain("No theme met the Emerging rule.")
            for index, theme in enumerate(emerging.get("themes", [])):
                render_card(theme, meta or emerging.get("meta", {}), api, f"emerging:{index}")
        except ApiError as error:
            show_error(error)
    with detail_tab:
        selected = st.session_state.get("selected_related")
        if selected:
            topic_id, is_theme = selected
            try:
                related = api.theme(topic_id) if is_theme else api.request("GET", "/topics/" + quote(topic_id, safe=""))
                render_card(related, meta, api, "nearest:detail", detail=True)
            except ApiError as error:
                show_error(error)
        else:
            render_detail(meta, api)
    render_ask(meta, api)
    st.divider()
    plain("UI: Streamlit")
    plain("Embedding model: " + str(meta.get("embedding_model") or "unavailable"))
    plain("Label models: " + ", ".join(meta.get("label_models_served") or ["unavailable"]))
    plain("Fallbacks:")
    fallbacks = list(dict.fromkeys([*fallback_list(meta, fallback), *unwrapped_fallbacks]))
    for message in fallbacks:
        plain(message)
    if not meta:
        plain("metadata unavailable")
    elif not fallbacks:
        plain("None")


if __name__ == "__main__":
    main()
