"""HTTP-only fallback: streamlit run scripts/streamlit_app.py -- --api URL."""

import argparse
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


# Mirrors web/src/api/share.ts: the headline is the observed share, not the gated memory s,
# which freezes at low volume (owner decision 2026-10-22).
RECENT_BUCKETS = 7
FROZEN = re.compile(r"^FALLBACK: temporal gate: memory frozen in ([\d.]+%) of theme-buckets")


def percent(value: float) -> str:
    if 0 < value < 0.0005:
        return "<0.1%"
    return f"{value * 100:.1f}%"


def share_text(state: dict, meta: dict) -> tuple[str, str | None] | None:
    """Headline for the share chart and the frozen-gate note; None without daily shares."""
    x, s = state.get("x"), state.get("s") or []
    if not x:
        return None
    unit = "day" if (state.get("bucket_seconds") or meta.get("bucket_seconds")) == 86400 else "bucket"
    recent = x[-RECENT_BUCKETS:]
    reviews = sum((state.get("n") or [])[-RECENT_BUCKETS:])
    count = f"{reviews:,} {'review' if reviews == 1 else 'reviews'} · " if state.get("n") else ""
    headline = (f"{percent(sum(recent) / len(recent))} of reviews · last {len(recent)} {unit}"
                f"{'' if len(recent) == 1 else 's'} ({count}gated memory {percent(s[-1]) if s else 'n/a'})")
    frozen = next((m.group(1) for m in map(FROZEN.match, meta.get("fallbacks") or []) if m), None)
    note = (f"Gated memory frozen in {frozen} of theme-{unit}s at this review volume, so the line "
            "under-reads. Read the daily share.") if frozen else None
    return headline, note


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
        date = (datetime.fromtimestamp(timestamp, UTC)
                .isoformat(timespec="milliseconds").replace("+00:00", "Z")
                if timestamp is not None else "unavailable")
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
            headline, note = share
            plain("Observed share: " + headline, muted)
            st.line_chart({"daily share (%)": [value * 100 for value in state["x"]],
                           "gated memory (%)": [value * 100 for value in state["s"]]},
                          x_label="bucket", y_label="% of reviews")
            if note:
                plain(note, muted)
        elif state.get("s"):
            plain("Gated memory over time (share of reviews, 0-1)", muted)
            st.line_chart(state["s"])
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


def render_ask(meta: dict, api: ApiClient):
    st.subheader("Ask the evidence")
    with st.form("ask"):
        question = st.text_input("Your question", max_chars=500)
        submitted = st.form_submit_button("Ask")
    if submitted:
        st.session_state.pop("ask_answer", None)
        st.session_state.pop("ask_error", None)
        if not question.strip() or len(question) > 500:
            st.session_state["ask_error"] = "Enter a question between 1 and 500 characters."
        else:
            try:
                with st.spinner("Checking evidence…"):
                    st.session_state["ask_answer"] = api.request("POST", "/ask", json={"question": question.strip()})
            except ApiError as error:
                st.session_state["ask_error"] = ask_error(error)
    if st.session_state.get("ask_error"):
        st.error(escape_markdown(st.session_state["ask_error"]))
    answer = st.session_state.get("ask_answer")
    if answer:
        plain("Source: " + answer.get("source", "unavailable"))
        plain(answer.get("question", ""))
        if answer.get("window"):
            plain("Window: " + str(answer["window"].get("label", "filtered")))
        render_card(answer, meta, api, "ask:answer")
        for index, theme_id in enumerate(answer.get("theme_ids", [])):
            theme_button(theme_id, f"ask:related:{index}")


def main(argv=None):
    base_url = api_url(argv)
    st.set_page_config(page_title="Attributable Theme Tracker", layout="wide")
    st.title("Attributable Theme Tracker")
    # Do not retain an answer or selection after changing API/dataset servers.
    if st.session_state.get("api_url") != base_url:
        for key in ("ask_answer", "ask_error", "selected_theme"):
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
    topics_tab, emerging_tab, detail_tab = st.tabs(["Topics", "Emerging", "Theme detail"])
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
        render_detail(meta, api)
    render_ask(meta, api)
    st.divider()
    plain("UI: Streamlit")
    plain("Embedding model: " + str(meta.get("embedding_model") or "unavailable"))
    plain("Label models: " + ", ".join(meta.get("label_models_served") or ["unavailable"]))
    plain("Fallbacks:")
    fallbacks = fallback_list(meta, fallback)
    for message in fallbacks:
        plain(message)
    if not meta:
        plain("metadata unavailable")
    elif not fallbacks:
        plain("None")


if __name__ == "__main__":
    main()
