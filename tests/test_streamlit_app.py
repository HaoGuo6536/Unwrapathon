"""Pure display decisions and HTTP/UI integration without a Streamlit server."""

import copy
import importlib.util
import json
from html.parser import HTMLParser
from pathlib import Path

import pytest

pytest.importorskip("streamlit")

import httpx
from markdown_it import MarkdownIt
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
APP_PATH = ROOT / "scripts" / "streamlit_app.py"
spec = importlib.util.spec_from_file_location("streamlit_app", APP_PATH)
app = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app)


@pytest.fixture(autouse=True)
def clear_caches():
    app.st.cache_data.clear()
    app.st.cache_resource.clear()
    yield
    app.st.cache_data.clear()
    app.st.cache_resource.clear()


def visible_markdown(value):
    class TextParser(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.parts = []

        def handle_data(self, text):
            self.parts.append(text)

    parser = TextParser()
    parser.feed(MarkdownIt().renderInline(value))
    return "".join(parser.parts)


@pytest.fixture
def run():
    return json.loads((ROOT / "tests" / "fixtures" / "run_fixture.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("theme_id,verdict,muted,marks", [
    ("verified", "VERIFIED", False, ["✓ verified"] * 3),
    ("partial", "PARTIAL", False, ["passed", "failed", "failed"]),
    ("rejected", "REJECTED", True, ["failed"] * 3),
    ("unlabelled", "UNLABELLED", True, []),
])
def test_fixture_s8(run, theme_id, verdict, muted, marks):
    card = next(theme for theme in run["themes"] if theme["theme_id"] == theme_id)
    before = copy.deepcopy(card)
    view = app.classify_card(card)
    assert view["verdict"] == verdict
    assert view["muted"] is muted
    assert [quote["mark"] for quote in view["quotes"]] == marks
    if verdict != "VERIFIED":
        assert all("✓" not in quote["mark"] for quote in view["quotes"])
    for failure in (card.get("verification") or {}).get("failures", []):
        assert dict(failure, mark="failed") in view["quotes"]
    assert view["reason"] == ((card.get("verification") or {}).get("explanation")
                              or "No label attempt recorded.")
    assert card == before


def test_partial_matches_full_pair_and_preserves_extra_failures():
    card = {"label": {"citations": [
        {"record_id": "same", "quote": "passing"},
        {"record_id": "same", "quote": "bad"},
        {"record_id": "other", "quote": "bad"},
    ]}, "verification": {"verdict": "PARTIAL", "failures": [
        {"record_id": "same", "quote": "bad", "reason": "QUOTE_TOO_SHORT"},
        {"record_id": "extra", "quote": "also bad", "reason": "ID_UNKNOWN"},
    ]}}
    quotes = app.classify_card(card)["quotes"]
    assert [(item["record_id"], item["quote"], item["mark"]) for item in quotes] == [
        ("same", "passing", "passed"), ("other", "bad", "passed"),
        ("same", "bad", "failed"), ("extra", "also bad", "failed"),
    ]


def test_labelled_topic_without_verification_matches_theme_reason():
    label = {"label": "Topic", "summary": "S.", "citations": [], "confidence": .5}
    topic = {"topic_id": "grp_x", "label": label, "verification": None}
    theme = {"theme_id": "t", "label": label, "verification": None}
    assert app.classify_card(topic)["reason"] == app.classify_card(theme)["reason"] \
        == "Not checked by the verifier."


def test_unlabelled_uses_last_attempt_only():
    card = {"label": None, "label_attempts": [{"error": "old"}, {"error": "latest failure"}]}
    assert app.classify_card(card)["reason"] == "latest failure"
    assert app.classify_card({"error": "no verified evidence"})["reason"] == "no verified evidence"
    card["label_attempts"][-1] = {
        "error": None, "verification": {"explanation": "model returned no label (max_tokens)"},
    }
    assert app.classify_card(card)["reason"] == "model returned no label (max_tokens)"
    card["label_attempts"][-1] = {"error": None}
    assert app.classify_card(card)["reason"] == "Last label attempt returned no label."
    card["label_attempts"] = []
    assert app.classify_card(card)["reason"] == "No label attempt recorded."


def test_unlabelled_reason_precedence():
    card = {"error": "card error", "label_attempts": [{
        "error": "attempt error", "refusal_category": "safety",
        "verification": {"explanation": "explanation"},
    }]}
    assert app.classify_card(card)["reason"] == "card error"
    card["error"] = None
    assert app.classify_card(card)["reason"] == "attempt error"
    card["label_attempts"][-1]["error"] = None
    assert app.classify_card(card)["reason"] == "Provider refusal: safety"


@pytest.mark.parametrize("verification", [None, {}, {"verdict": "UNKNOWN"}])
def test_unchecked_cards_are_greyed(verification):
    view = app.classify_card({"label": {"citations": []}, "verification": verification})
    assert view["muted"] is True
    assert view["verdict"] == (verification or {}).get("verdict", "UNCHECKED")


@pytest.mark.parametrize("state,expected", [
    (None, []), ({"emerging_score": 9}, []),
    ({"emerging": True, "emerging_score": 2}, ["Emerging · 3.0× baseline"]),
    ({"emerging": True, "emerging_score": 1, "fading": True},
     ["Emerging · 2.0× baseline", "Fading"]),
    ({"fading": True}, ["Fading"]),
])
def test_badges(state, expected):
    assert app.badge_text(state) == expected


@pytest.mark.parametrize("text,expected", [
    ("'", "'"), ("don't", "don't"), ("**", r"\*\*"),
    ("[x](javascript:alert(1))", r"\[x\]\(javascript\:alert\(1\)\)"),
    ("<script>", r"\<script\>"), ("$x$", r"\$x\$"), ("#", r"\#"),
    ("&", r"\&"), ("&lt;", r"\&lt;"),
])
def test_markdown_escaping(text, expected):
    assert app.escape_markdown(text) == expected


@pytest.mark.parametrize("text", [
    "'", "don't", "**", "[x](javascript:alert(1))", "<script>", "$x$", "#", "&lt;",
    "don't ** [x](javascript:alert(1)) <script> $x$ # & :red[claim] `code` \\",
    "Cannot reach the API at http://127.0.0.1:8021",
])
def test_escaped_markdown_renders_verbatim(text):
    assert visible_markdown(app.escape_markdown(text)) == text


def test_topics_404_falls_back_in_api_order():
    calls = []
    themes = [{"theme_id": "z"}, {"theme_id": "a"}]

    def respond(request):
        calls.append(request.url.path)
        if request.url.path == "/topics":
            return httpx.Response(404, json={"detail": "Not Found"})
        return httpx.Response(200, json={"meta": {"fallbacks": ["backend"]}, "themes": themes})

    payload, fallback = app.load_topics(app.ApiClient("http://test", httpx.MockTransport(respond)))
    assert calls == ["/topics", "/themes"]
    assert payload["themes"] == themes
    assert fallback is True
    assert app.fallback_list(payload["meta"], fallback) == ["backend", app.TOPICS_FALLBACK]


def test_topics_success_does_not_fetch_themes():
    calls = []
    payload = {"meta": {}, "topics": [{"topic_id": "z"}, {"topic_id": "a"}]}

    def respond(request):
        calls.append(request.url.path)
        return httpx.Response(200, json=payload)

    assert app.load_topics(app.ApiClient("http://test", httpx.MockTransport(respond))) == (payload, False)
    assert calls == ["/topics"]
    assert app.fallback_list({"fallbacks": ["same", "same"]}, False) == ["same"]


def test_topics_non404_is_not_hidden():
    api = app.ApiClient("http://test", httpx.MockTransport(lambda _: httpx.Response(500, json={})))
    with pytest.raises(app.ApiError) as error:
        app.load_topics(api)
    assert error.value.status == 500


@pytest.mark.parametrize("status,payload,message", [
    (503, {}, app.OFFLINE_ASK), (503, {"error": "question model still loading"}, "question model still loading"),
    (422, {}, "Question validation failed: enter a question between 1 and 500 characters."),
    (500, {"error": "server failure"}, "server failure"),
    (0, {"error": "Cannot reach the API at http://test"}, "Cannot reach the API at http://test"),
])
def test_ask_errors(status, payload, message):
    assert app.ask_error(app.ApiError(status, payload)) == message


def test_api_url_precedence(monkeypatch):
    monkeypatch.delenv("UNWRAP_API", raising=False)
    assert app.api_url([]) == "http://127.0.0.1:8000"
    monkeypatch.setenv("UNWRAP_API", "http://env:8001/")
    assert app.api_url([]) == "http://env:8001"
    assert app.api_url(["--api", "http://cli:8002/"]) == "http://cli:8002"


@pytest.fixture
def ui(run, monkeypatch):
    themes = {item["theme_id"]: item for item in run["themes"]}
    calls = []

    def respond(client, method, url, **kwargs):
        path = httpx.URL(url).path
        calls.append((method, path, kwargs.get("json")))
        status = 200
        if path == "/unwrapped":
            status, payload = (200, run["unwrapped"]) if "unwrapped" in run else (404, {})
        elif path == "/ransom":
            status, payload = run.get("ransom_response", (503, {"error": app.OFFLINE_ASK}))
        elif path.startswith("/topics/"):
            payload = run["topics"][0]
        elif path == "/topics":
            if "topics" in run:
                payload = {"meta": run["meta"], "topics": run["topics"]}
            else:
                status, payload = 404, {}
        elif path in {"/themes", "/emerging"}:
            listed = [copy.deepcopy(item) for item in run["themes"]
                      if item["parent_theme_id"] is None
                      and (path != "/emerging" or item["state"]["emerging"])]
            for item in listed:
                item.pop("label_attempts")
            payload = {"meta": run["meta"], "themes": listed}
        elif path.startswith("/themes/"):
            theme = themes[path.split("/")[-1]]
            payload = dict(theme, children=[themes[key] for key in theme["child_theme_ids"]])
        elif path.startswith("/records/"):
            payload = run["records"][path.split("/")[-1]]
        elif path == "/ask":
            if kwargs["json"]["question"] == "offline":
                status, payload = 503, {"error": "server says offline"}
            elif kwargs["json"]["question"] == "invalid":
                status, payload = 422, {"detail": []}
            else:
                payload = {"question": kwargs["json"]["question"], "source": "cache",
                           "theme_ids": ["verified"], "error": None, "window": None,
                           "label": themes["partial"]["label"],
                           "verification": themes["partial"]["verification"]}
        else:
            raise AssertionError(path)
        return httpx.Response(status, json=payload, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.Client, "request", respond)
    monkeypatch.setattr("sys.argv", [str(APP_PATH)])
    return AppTest.from_file(str(APP_PATH), default_timeout=20), calls


def test_render_walkthrough_and_ask(ui, run):
    page, calls = ui
    run.pop("topics")  # Exercise the themes fallback; topics are covered below.
    page.run()
    assert not page.exception
    assert any(item.value == app.TOPICS_FALLBACK for item in page.text)
    assert any("model self-report" in item.value for item in page.text)
    assert any(item.label == app.TRUST_LABEL for item in page.expander)
    assert any(item.value == "UI: Streamlit" for item in page.text)
    button = next(item for item in page.button if item.key == "topics:theme:0:open")
    button.click().run()
    assert not page.exception
    assert any(item.value == "UNLABELLED" for item in page.text)
    assert any(item.value == "No label attempt recorded." for item in page.text)
    assert any(item.value == "Greyed · UNLABELLED" for item in page.caption)
    next(item for item in page.button if item.key == "detail:child:0:open").click().run()
    assert not page.exception
    assert any(path == "/themes/unlabelled" for _, path, _ in calls)
    page.checkbox[0].check().run()
    assert not page.exception
    assert any("Source timestamp:" in item.value for item in page.text)
    page.text_input[0].input("why")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert not page.exception
    assert any(item.value == "Rehearsed answer" for item in page.text)
    assert ("POST", "/ask", {"question": "why"}) in calls
    for question, expected in [("offline", "server says offline"), ("invalid", "Question validation failed")]:
        page.text_input[0].input(question)
        next(item for item in page.button if item.label == "Ask").click().run()
        assert not page.exception
        assert any(expected in item.value for item in page.error)
        assert not any(item.value == "Rehearsed answer" for item in page.text)


def test_topics_members_and_metadata(ui, run):
    page, calls = ui
    run["meta"]["dataset"] = "fixture dataset"
    topic = copy.deepcopy(run["themes"][0])
    topic.pop("theme_id")
    topic["topic_id"] = "group"
    topic["theme_ids"] = ["partial", "verified"]
    topic["drift"] = {"shifting": True}
    run["topics"] = [topic]
    page.run()
    assert not page.exception
    assert any(item.value == "Dataset: fixture dataset" for item in page.text)
    assert any(item.value == "Shifting" for item in page.text)
    assert any(item.label == "2 member themes · open cards" for item in page.expander)
    assert not any(item.value == app.TOPICS_FALLBACK for item in page.text)
    assert not any(path == "/themes" for _, path, _ in calls)
    member_calls = [path for _, path, _ in calls if path.startswith("/themes/")]
    assert member_calls == ["/themes/partial", "/themes/verified"]


@pytest.mark.parametrize("mode", ["fixture", "literal", "quiet", "empty", "unquoted", "legacy"])
def test_why_shifting_detail_quotes_are_literal(ui, run, mode):
    page, _ = ui
    run.pop("topics")
    theme = run["themes"][0]
    quote = theme["drift"]["quotes"][0]["quote"]
    if mode == "literal":
        quote = "<script>alert(1)</script> **literal** [link](javascript:alert(1))\nNext line."
        theme["drift"]["quotes"][0]["quote"] = quote
    elif mode == "quiet":
        theme["drift"]["shifting"] = False
    elif mode == "empty":  # An older run: no quotes and no readout-day counts.
        theme["drift"].update(quotes=[], day_blocks=None, loose_blocks=None)
    elif mode == "unquoted":
        theme["drift"].update(quotes=[], day_blocks=6, loose_blocks=6)
    elif mode == "legacy":
        theme.pop("drift")
    page.run()
    assert not page.exception
    assert not any(item.value == "Why Shifting" for item in page.subheader)
    next(item for item in page.button if item.key == "topics:theme:0:open").click().run()
    assert not page.exception
    visible = mode in {"fixture", "literal", "unquoted"}
    assert any(item.value == "Why Shifting" for item in page.subheader) is visible
    texts = [item.value for item in page.text]
    if mode == "unquoted":
        # The quote text is also a verified citation; its drift provenance line is not.
        assert not any("Block: b1" in value for value in texts)
        assert any(value.startswith("All 6 passages from that day are among this theme's least typical quarter")
                   and value.endswith("new content attaching to the theme, or loose membership.") for value in texts)
    elif visible:
        assert quote in texts
        assert any("Block: b1" in item.value for item in page.text)
        # Readout bucket 1 on the fixture's daily grid from origin 0.
        assert "Shifting · as of 1970-01-02" in texts
        assert ("1 of 2 passages from that day are among this theme's least typical quarter and are not quoted. "
                "Most of that day is loosely attached, so these quotes may not be what moved the flag.") in texts
        assert not any(quote in item.value for item in page.markdown)


def test_loose_text_covers_quoted_unquoted_and_older_runs():
    drift = {"quotes": [{"quote": "q"}], "day_blocks": 5, "loose_blocks": 0}
    assert app.loose_text(drift) is None
    assert app.loose_text({**drift, "loose_blocks": 2}) == (
        "2 of 5 passages from that day are among this theme's least typical quarter and are not quoted.")
    assert app.loose_text({**drift, "quotes": []}) == "No passage from that day could be quoted."
    assert app.loose_text({"quotes": []}) is None
    assert app.loose_text({**drift, "loose_blocks": 3}).endswith(
        "Most of that day is loosely attached, so these quotes may not be what moved the flag.")


def test_shifting_text_names_the_readout_date():
    meta = {"bucket_origin": 86400.0, "bucket_seconds": 86400}
    assert app.shifting_text({"shifting": True, "bucket": 3}, meta) == "Shifting · as of 1970-01-05"
    assert app.shifting_text({"shifting": True}, meta) == "Shifting"
    assert app.shifting_text({"shifting": True, "bucket": 3}, {}) == "Shifting"


def test_fixture_topics_render_in_api_order(ui, run):
    page, calls = ui
    page.run()
    assert not page.exception
    assert not any(item.value == app.TOPICS_FALLBACK for item in page.text)
    labels = [item.label for item in page.expander]
    assert "1 member theme · open cards" in labels
    assert "2 member themes · open cards" in labels
    member_calls = [path for _, path, _ in calls if path.startswith("/themes/")]
    assert member_calls == ["/themes/" + theme_id
                            for topic in run["topics"] for theme_id in topic["theme_ids"]]


@pytest.mark.parametrize("explanation,attempts,expected", [
    ("Group label failed verification", [{"error": "provider error"}],
     "Group label failed verification"),
    (None, [{"error": "old error"}, {"error": "latest error"}], "latest error"),
    (None, [], "No label attempt recorded."),
])
def test_unlabelled_topic_title_and_reason(ui, run, explanation, attempts, expected):
    page, _ = ui
    topic = copy.deepcopy(run["topics"][0])
    topic.update(label=None, verification={"explanation": explanation}, label_attempts=attempts)
    run["topics"] = [topic]
    page.run()
    assert not page.exception
    texts = [item.value for item in page.text]
    assert f"Unlabelled topic · {topic['topic_id']}" in texts
    assert "Unlabelled · answer" not in texts
    assert expected in texts
    if explanation:
        assert "provider error" not in texts
        assert "No label attempt recorded." not in texts


@pytest.mark.parametrize("latest,counts,expected", [
    (4, {"1": 2, "3": 4, "7": 99}, [0, 2, 0, 4, 0]),
    (0, {"0": 0}, [0]),
    (None, {"0": 2}, None),
    (4, {}, None),
    (4, None, None),
])
def test_topic_records_sparkline(ui, run, monkeypatch, latest, counts, expected):
    page, _ = ui
    topic = copy.deepcopy(run["topics"][0])
    topic.update(bucket_counts=counts, state=None, theme_ids=[])
    run["topics"] = [topic]
    run["meta"].update(latest_bucket=latest, bucket_seconds=None, bucket_origin=None)
    for theme in run["themes"]:
        theme["state"]["emerging"] = False
    charts = []
    monkeypatch.setattr(app.st, "line_chart", lambda data, **_: charts.append(data))
    page.run()
    assert not page.exception
    assert charts == ([] if expected is None else [expected])
    texts = [item.value for item in page.text]
    assert ("Records per bucket (all member themes)" in texts) is (expected is not None)
    assert not any(text.startswith("Observed share") for text in texts)


def test_topic_with_state_keeps_strength_sparkline(ui, run, monkeypatch):
    page, _ = ui
    topic = copy.deepcopy(run["topics"][0])
    topic.update(state=run["themes"][0]["state"], theme_ids=[])
    run["topics"] = [topic]
    for theme in run["themes"]:
        theme["state"]["emerging"] = False
    charts = []
    monkeypatch.setattr(app.st, "line_chart", lambda data, **_: charts.append(data))
    page.run()
    assert not page.exception
    assert charts == [{"daily share (%)": [10.0, 20.0], "smoothed share (%)": [1.0, 3.0]}]
    assert any(item.value == "Observed share: 15.0% of reviews · last 2 days "
               "(3 reviews · smoothed 3.0%)" for item in page.text)
    assert not any(item.value == "Records per bucket (all member themes)" for item in page.text)


@pytest.mark.parametrize("state,meta,expected", [
    # Hades-shaped: the gate froze at s = 0 while the topic held ~7% of each day's reviews.
    ({"bucket_seconds": 86400, "n": [0, 1, 2, 0, 1, 1, 0, 1, 0], "s": [0.0] * 9,
      "x": [0.0, 0.1, 0.2, 0.0, 0.1, 0.1, 0.0, 0.1, 0.0]},
     {"fallbacks": ["FALLBACK: temporal gate: memory frozen in 70.4% of theme-buckets"]},
     "7.1% of reviews · last 7 days (5 reviews · smoothed 0.0%)"),
    ({"bucket_seconds": 604800, "n": [1], "s": [0.00001], "x": [0.00002]}, {"fallbacks": []},
     "<0.1% of reviews · last 1 bucket (1 review · smoothed <0.1%)"),
    ({"s": [0.2]}, {}, None),
])
def test_share_text(state, meta, expected):
    assert app.share_text(state, meta) == expected


def test_smoothed_share_fallback_chart(ui, run, monkeypatch):
    page, _ = ui
    topic = copy.deepcopy(run["topics"][0])
    topic.update(state={**run["themes"][0]["state"], "x": []}, theme_ids=[])
    run["topics"] = [topic]
    for theme in run["themes"]:
        theme["state"]["emerging"] = False
    charts = []
    monkeypatch.setattr(app.st, "line_chart", lambda data, **_: charts.append(data))
    page.run()
    assert not page.exception
    assert charts == [{"smoothed share (%)": [1.0, 3.0]}]
    assert any(item.value == "Smoothed share over time" for item in page.text)
    assert any(item.value == "3.0% smoothed share · latest" for item in page.text)


def test_stripped_unlabelled_history_and_empty_emerging(ui, run):
    page, calls = ui
    run.pop("topics")
    child = run["themes"][-1]
    child["parent_theme_id"] = None
    child["label_attempts"] = [{"error": "old"}, {"error": "latest provider error"}]
    for theme in run["themes"]:
        theme["state"]["emerging"] = False
    page.run()
    assert not page.exception
    assert any(path == "/themes/unlabelled" for _, path, _ in calls)
    assert any(item.value == "latest provider error" for item in page.text)
    assert any(item.value == "No theme met the Emerging rule." for item in page.text)


def test_user_text_stays_literal_and_unsafe_source_is_not_linked(ui, run):
    page, _ = ui
    text = "[malicious](javascript:alert(1)) **review** <script>"
    run["themes"][0]["label"]["summary"] = text
    run["themes"][0]["label"]["label"] = text
    for record in run["records"].values():
        record["source_uri"] = "javascript:alert(1)"
    page.run()
    assert not page.exception
    assert any(item.value == text for item in page.text)
    assert any(item.value == app.escape_markdown(text) for item in page.subheader)
    assert any(item.value == "Source link unavailable" for item in page.text)
    assert not page.get("link_button")


@pytest.mark.parametrize("verdict", ["REJECTED", "UNCHECKED"])
def test_greyed_quotes_and_records_are_verbatim(ui, run, verdict):
    page, _ = ui
    run.pop("topics")
    theme = next(item for item in run["themes"] if item["theme_id"] == "rejected")
    text = "don't ** [x](javascript:alert(1)) <script> $x$\nSecond quote line."
    record_id = next(iter(run["records"]))
    citation = {"record_id": record_id, "quote": text}
    theme["label"]["citations"] = [citation]
    theme["label"]["summary"] = text
    theme["label"]["confidence"] = 0.5
    theme["verification"] = ({
        "verdict": verdict, "explanation": "Rejected reason",
        "failures": [dict(citation, reason="QUOTE_NOT_VERBATIM")],
    } if verdict == "REJECTED" else None)
    record = run["records"][record_id]
    record["content_raw"] = "Record first line.\n" + text
    record["timestamp_source"] = 0
    page.run()
    assert not page.exception
    assert any(item.value == f"Greyed · {verdict}" for item in page.caption)
    # Assert the actual st.text arguments, not the escaping helper's output.
    assert [item.value for item in page.text].count(text) == 2
    assert any(item.value == "Confidence: 0.50 · model self-report" for item in page.text)
    assert not any(text in item.value for item in page.markdown)
    next(item for item in page.checkbox if item.key == "topics:theme:2:quote:0").check().run()
    assert not page.exception
    assert any(item.value == record["content_raw"] for item in page.text)
    assert any(item.value == "Source timestamp: Jan 1, 1970" for item in page.text)


def test_clicks_do_not_refetch_lists_or_records(ui):
    page, calls = ui
    page.run()
    assert not page.exception
    initial_gets = [item for item in calls if item[0] == "GET"]
    page.checkbox[0].check().run()
    assert not page.exception
    assert [item for item in calls if item[0] == "GET"] == initial_gets
    page.text_input[0].input("why")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert not page.exception
    assert [item for item in calls if item[0] == "GET"] == initial_gets
    assert ("POST", "/ask", {"question": "why"}) in calls


def test_get_cache_keys_timeout_and_uncached_post():
    calls = []

    def respond(request):
        calls.append((str(request.url), request.method, request.extensions["timeout"]))
        return httpx.Response(200, json={"call": len(calls)})

    transport = httpx.MockTransport(respond)
    first = app.ApiClient("http://first", transport)
    second = app.ApiClient("http://first/", transport)
    other = app.ApiClient("http://other", transport)
    assert first.request("GET", "/themes") == {"call": 1}
    assert second.request("GET", "/themes") == {"call": 1}
    assert other.request("GET", "/themes") == {"call": 2}
    assert first.record("r") == {"call": 3}
    assert second.record("r") == {"call": 3}
    assert first.theme("t") == {"call": 4}
    assert second.theme("t") == {"call": 4}
    assert first.request("POST", "/ask", json={"question": "why"}) == {"call": 5}
    assert first.request("POST", "/ask", json={"question": "why"}) == {"call": 6}
    for _, method, timeouts in calls:
        assert set(timeouts.values()) == ({35} if method == "POST" else {5})
    assert app.cached_get._info.ttl == 30


def test_clients_share_the_http_connection_pool():
    first = app.ApiClient("http://first")
    second = app.ApiClient("http://other")
    assert first.client is second.client


def test_connection_failures_are_not_cached():
    calls = []

    def respond(request):
        calls.append(request.url.path)
        if len(calls) == 1:
            raise httpx.ConnectError("offline", request=request)
        return httpx.Response(200, json={"themes": []})

    api = app.ApiClient("http://test", httpx.MockTransport(respond))
    with pytest.raises(app.ApiError) as error:
        api.request("GET", "/themes")
    assert app.ask_error(error.value) == "Cannot reach the API at http://test"
    assert api.request("GET", "/themes") == {"themes": []}
    assert calls == ["/themes", "/themes"]


def test_api_down_ask_and_footer(ui, monkeypatch):
    page, _ = ui

    def unreachable(client, method, url, **kwargs):
        raise httpx.ConnectError("offline", request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.Client, "request", unreachable)
    page.run()
    assert not page.exception
    assert any(item.value == "metadata unavailable" for item in page.text)
    assert not any(item.value == "None" for item in page.text)
    page.text_input[0].input("why")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert not page.exception
    expected = "Cannot reach the API at http://127.0.0.1:8000"
    assert visible_markdown(page.error[-1].value) == expected
    assert "\\" not in visible_markdown(page.error[-1].value)


def test_outside_member_span_is_rendered_as_failure(ui, run):
    page, _ = ui
    run.pop("topics")
    theme = run["themes"][1]
    theme["verification"]["failures"][0]["reason"] = "OUTSIDE_MEMBER_SPAN"
    page.run()
    assert not page.exception
    assert "OUTSIDE_MEMBER_SPAN" in [item.value for item in page.text]
    view = app.classify_card(theme)
    failure = next(q for q in view["quotes"] if q.get("reason") == "OUTSIDE_MEMBER_SPAN")
    assert failure["mark"] == "failed"
    assert all(q["mark"] != "✓ verified" for q in view["quotes"])


def presentation_note(run, verdict="VERIFIED"):
    theme = next(item for item in run["themes"] if item["theme_id"] == "verified")
    verification = copy.deepcopy(theme["verification"])
    verification["verdict"] = verdict
    return {"question": "why", "source": "cache", "error": None, "theme_ids": ["verified"],
            "topic_ids": [], "window": None, "verification": verification,
            "fragments": [dict(item, date="2026-10-20", theme_id="verified",
                               source_uri=run["records"][item["record_id"]]["source_uri"])
                          for item in theme["label"]["citations"]]}


@pytest.mark.parametrize("verdict", ["VERIFIED", "PARTIAL", "REJECTED"])
def test_ransom_ui_s8_failures_and_numbered_sources(ui, run, verdict):
    page, calls = ui
    answer = presentation_note(run, verdict)
    answer["verification"]["failures"] = [dict(answer["fragments"][1], reason="NOT_WORD_ALIGNED")]
    run["ransom_response"] = (200, answer)
    page.run()
    page.radio[0].set_value("Ransom note")
    page.text_input[0].input("why")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert not page.exception
    assert ("POST", "/ransom", {"question": "why", "mode": "live"}) in calls
    texts = [item.value for item in page.text]
    assert app.NOTE_DISCLAIMER in texts
    assert any("failed · cut in the middle of a word (NOT_WORD_ALIGNED)" in text for text in texts)
    assert ("1. " + answer["fragments"][0]["quote"] in texts) is (verdict != "REJECTED")
    assert not any(text.startswith("2. " + answer["fragments"][1]["quote"]) for text in texts)
    note_texts = [visible_markdown(item.value) for item in page.caption if "Oct 20, 2026" in visible_markdown(item.value)]
    assert all("✓" not in text for text in note_texts) if verdict != "VERIFIED" else note_texts
    if verdict == "REJECTED":
        assert any(item.value == "Greyed · REJECTED" for item in page.caption)


def test_ransom_lucky_fallback_and_offline(ui, run):
    page, calls = ui
    answer = presentation_note(run)
    topic = run["topics"][0]
    answer.update(source="lucky_dip", error="NO_FRAGMENTS", topic_ids=[topic["topic_id"]])
    run["ransom_response"] = (200, answer)
    page.run()
    page.text_input[0].input("why")
    next(item for item in page.button if item.label.startswith("Lucky dip")).click().run()
    assert not page.exception
    assert ("POST", "/ransom", {"question": "why", "mode": "lucky_dip"}) in calls
    texts = [item.value for item in page.text]
    assert app.NO_FRAGMENTS_TEXT in texts
    assert app.NOTE_DISCLAIMER not in texts
    assert "Lucky dip · assembled without a model" not in texts
    assert not any(text.startswith("1. ") for text in texts)
    assert "Nearest topics:" in texts
    assert any(item.label == app.escape_markdown(app.short_label(topic["label"]["label"])) for item in page.button)
    next(item for item in page.button if item.key == "ask:note:nearest:0").click().run()
    assert not page.exception
    assert page.session_state["main_view"] == "Theme detail"
    assert page.session_state["selected_related"] == (topic["topic_id"], False)
    run["ransom_response"] = (503, {"error": app.OFFLINE_ASK})
    page.radio[0].set_value("Ransom note")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert not page.exception
    assert visible_markdown(page.error[-1].value) == app.OFFLINE_ASK


def test_unwrapped_tab_withheld_c4_c8_and_s8(ui, run):
    page, _ = ui
    note = presentation_note(run, "PARTIAL")
    run["unwrapped"] = {"window": {"start": "2026-10-01", "end": "2026-10-20", "days": 20},
                        "fallbacks": ["deck diagnostic"], "cards": []}
    for card_id in ("C1", "C4", "C8"):
        run["unwrapped"]["cards"].append({
            "card_id": card_id, "title": card_id, "rule": "countable_feedback", "parameters": {},
            "numbers": {"reviews": 123}, "topic_label": "Candidate driver" if card_id == "C4" else None,
            "topic_id": "grp_withheld_candidate" if card_id == "C4" else None,
            "quotes": note["fragments"], "verification": note["verification"],
            "note": note if card_id == "C8" else None,
            "withheld": "Excess below 20" if card_id == "C4" else None})
    page.run()
    assert not page.exception
    assert page.tabs[0].label == "Unwrapped"
    texts = [item.value for item in page.text]
    assert "Reviews: 123" in texts
    withheld = run["unwrapped"]["cards"][1]
    rendered = "\n".join(str(getattr(item, "value", "")) + str(getattr(item, "label", ""))
                         for item in page.tabs[0])
    assert withheld["topic_label"] not in rendered
    assert withheld["topic_id"] not in rendered
    assert "Excess below 20" in texts
    assert app.NOTE_DISCLAIMER in texts
    assert "deck diagnostic" in texts
    assert any(item.value == "Nothing broke this window" for item in page.subheader)
    run["unwrapped"]["cards"][-1]["withheld"] = "No valid rehearsal"
    app.st.cache_data.clear()
    page.run()
    assert not page.exception
    texts = [item.value for item in page.text]
    assert "No valid rehearsal" in texts
    assert app.NOTE_DISCLAIMER not in texts


@pytest.mark.parametrize("kind,title", [("day", "Sep 29"), ("week", "Week of Sep 29"), ("month", "September")])
def test_unwrapped_period_and_human_metrics(ui, run, kind, title):
    page, _ = ui
    note = presentation_note(run)
    card = {"card_id": "C4", "title": "Old headline", "withheld": None,
            "topic_label": "Playback failures", "rule": "period_excess", "parameters": {},
            "numbers": {"period_kind": kind, "period_start": "2026-09-29", "reviews": 1445,
                        "negative_share": .7045, "window_negative_share": .3435,
                        "app_version": "9.1.86.2432", "excess_negative": 521.659},
            "quotes": [], "verification": note["verification"]}
    run["unwrapped"] = {"window": {"start": "2026-07-23", "end": "2026-10-20", "days": 90}, "cards": [card]}
    page.run()
    assert not page.exception
    assert any(visible_markdown(item.value) == title for item in page.subheader)
    texts = [item.value for item in page.tabs[0].get("text")]
    assert "Jul 23 – Oct 20, 2026 · 90 days" in texts
    assert "1,445 reviews · 70% negative (34% usual)" in texts
    assert "Driver: Playback failures" in texts
    assert "Version 9.1.86.2432" in texts
    assert any('"excess_negative": 521.659' in text for text in texts)


def test_human_dates_and_metric_labels():
    assert app.human_date("2026-10-11T23:30:00-07:00") == "Oct 12, 2026"
    assert app.window_text({"start": "2025-12-23", "end": "2026-01-20", "days": 29}) == "Dec 23, 2025 – Jan 20, 2026 · 29 days"
    assert app.metric_text("members", 521.659) == "522"
    assert app.metric_text("busiest_day", "2026-10-11") == "Oct 11, 2026"
    assert app.METRIC_LABELS["C2"]["members"] == "Negative reviews about this topic"
    assert "window_days" not in app.METRIC_LABELS["C1"]
    assert app.fragment_failure("FRAGMENT_TOO_SHORT") == "fewer than 3 words"


def test_ransom_compact_captions_and_abstention_are_not_rejected_notes(run, monkeypatch):
    texts, captions, buttons = [], [], []
    monkeypatch.setattr(app, "plain", lambda text, muted=False: texts.append(str(text)))
    monkeypatch.setattr(app.st, "caption", captions.append)
    monkeypatch.setattr(app.st, "checkbox", lambda *args, **kwargs: False)
    monkeypatch.setattr(app.st, "button", lambda label, **kwargs: buttons.append((label, kwargs)))

    def respond(request):
        return httpx.Response(200, json=run)

    api = app.ApiClient("http://test", httpx.MockTransport(respond))
    answer = presentation_note(run)
    app.render_ransom(answer, api, "isolated")
    for index, fragment in enumerate(answer["fragments"], 1):
        assert texts.count(f"{index}. {fragment['quote']}") == 1
        assert fragment["quote"] not in texts  # No second render_quote copy.
        caption = visible_markdown(captions[index - 1])
        assert "Oct 20, 2026" in caption
        assert "Verified downloads" in caption
        assert "Source ↗" in caption
        assert fragment["record_id"] not in caption
        assert fragment["source_uri"] not in caption
    texts.clear()
    captions.clear()
    answer["error"] = "NO_FRAGMENTS"
    answer["verification"]["verdict"] = "REJECTED"
    answer["topic_ids"] = [run["topics"][0]["topic_id"]]
    app.render_ransom(answer, api, "empty")
    assert texts == [answer["question"], app.NO_FRAGMENTS_TEXT, "Nearest topics:"]
    assert not captions
    assert buttons[0][1]["help"] == run["topics"][0]["label"]["label"]


@pytest.mark.parametrize("status", [404, 503])
def test_hub_discovery_failure_keeps_single_ui_hidden(monkeypatch, status):
    calls = []
    monkeypatch.setattr(app, "cached_get", lambda *args: (status, {}))
    monkeypatch.setattr(app.st.sidebar, "selectbox", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(app.st.sidebar, "caption", lambda *a, **k: calls.append(a))
    assert app.dataset_api_url("http://test") == "http://test"
    assert calls == []


def test_hub_picker_prefixes_all_data_and_clears_cross_dataset_answers(run, monkeypatch):
    calls = []
    themes = {item["theme_id"]: item for item in run["themes"]}

    def respond(client, method, url, **kwargs):
        path = httpx.URL(url).path
        calls.append((method, path))
        if path == "/hub":
            payload = {"default_dataset": "steam_10"}
        elif path == "/datasets":
            payload = [{"slug": slug, "title": title, "source_type": source, "records": 12}
                       for slug, title, source in (("steam_10", "Ten", "steam"),
                                                   ("gplay_com_example", "Example", "app_store"))]
        else:
            assert path.startswith(("/d/steam_10/", "/d/gplay_com_example/")), path
            endpoint = "/" + path.split("/", 3)[-1]
            if endpoint == "/topics":
                payload = {"meta": run["meta"], "topics": run["topics"]}
            elif endpoint == "/emerging":
                payload = {"themes": []}
            elif endpoint == "/unwrapped":
                return httpx.Response(404, json={}, request=httpx.Request(method, url))
            elif endpoint.startswith("/themes/"):
                payload = dict(themes[endpoint.split("/")[-1]], children=[])
            elif endpoint.startswith("/records/"):
                payload = run["records"][endpoint.split("/")[-1]]
            elif endpoint == "/ask":
                payload = {"question": "why", "source": "cache", "theme_ids": [],
                           "label": themes["partial"]["label"], "verification": themes["partial"]["verification"]}
            else:
                raise AssertionError(path)
        return httpx.Response(200, json=payload, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.Client, "request", respond)
    monkeypatch.setattr("sys.argv", [str(APP_PATH)])
    page = AppTest.from_file(str(APP_PATH), default_timeout=20).run()
    assert not page.exception
    picker = page.sidebar.selectbox[0]
    assert picker.label == "Dataset" and picker.value == "steam_10"
    assert "Ten · Steam · 12 records" in picker.options
    assert any("http://127.0.0.1:5173/#/build" in item.value for item in page.sidebar.caption)
    page.text_input[0].input("why")
    next(item for item in page.button if item.label == "Ask").click().run()
    assert ("POST", "/d/steam_10/ask") in calls
    assert "ask_answer" in page.session_state
    page.sidebar.selectbox[0].select("gplay_com_example").run()
    assert not page.exception
    assert page.session_state["api_url"].endswith("/d/gplay_com_example")
    assert "ask_answer" not in page.session_state
    assert ("GET", "/d/gplay_com_example/topics") in calls
    assert calls.count(("GET", "/hub")) == 1
    assert calls.count(("GET", "/datasets")) == 1


def test_hub_discovery_network_failure_is_cached(monkeypatch):
    calls = []

    def fail(*args):
        calls.append(args)
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(app, "cached_get", fail)
    assert app.dataset_api_url("http://test") == "http://test"
    assert app.dataset_api_url("http://test") == "http://test"
    assert len(calls) == 1
