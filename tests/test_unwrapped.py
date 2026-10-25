"""E12 artifact-level withholding, honest windows, scope, determinism and stale pins."""

import json
from datetime import UTC, date, datetime, timedelta

import numpy as np
import pytest

from unwrapathon.contracts import (
    Block,
    Citation,
    EvidenceRecord,
    Provenance,
    Theme,
    ThemeLabel,
    Verdict,
)
from unwrapathon.embed.stage import embedding_sha256
from unwrapathon.ingest.spans import build_member_spans
from unwrapathon.io import write_json_atomic, write_jsonl_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.report.review_meta import build_review_meta, write_review_meta
from unwrapathon.report.unwrapped import (
    TAKEN,
    FragmentPool,
    Unwrapped,
    Window,
    build_fragment_pool,
    build_unwrapped,
    compute_cards,
    cut_quote,
    load_fragment_pool,
    load_unwrapped,
    observed_window,
    private_review,
    whole_sentence,
    window_title,
    write_fragment_pool,
    write_unwrapped,
)
from unwrapathon.themes.groups import ThemeGroup
from unwrapathon.verify.verifier import verify


def spare_topics(theme, count):
    """Copies of one topic under new IDs: a deck never repeats a topic, so each card rule
    under test still finds one that no earlier card has shown."""
    return [theme] + [theme.model_copy(update={"theme_id": f"{theme.theme_id}-{i}"}) for i in range(1, count)]


def make_dataset(directory, *, source="app_store", count=30, days=30, near_duplicate=False,
                 partial=False, missing_quotes=False, start=date(2026, 7, 23), topics=1):
    records = []
    raw = []
    for i in range(count):
        rid = f"00000000-0000-0000-0000-{i + 1:012d}"
        text = f"Review {i}: playback keeps stopping while I am listening to my favorite music."
        day = start + timedelta(days=i * (days - 1) // max(count - 1, 1))
        record = EvidenceRecord(
            record_id=rid, source_type=source, source_uri=f"https://example.org/reviews/{i}",
            content=text, content_raw=text, content_hash=str(i),
            timestamp_source=datetime.combine(day, datetime.min.time(), UTC).timestamp(), timestamp_ingested=0,
            provenance=Provenance(adapter=source, adapter_version="1", fetched_at=0, external_id=str(i)),
            blocks=[Block(block_id=f"{rid}:0", record_id=rid, ordinal=0,
                          char_start=0, char_end=len(text), text=text)],
            near_duplicate_of=records[0].record_id if near_duplicate and i == count - 1 else None,
        )
        records.append(record)
        metadata = ({"score": 1 if i % 2 == 0 else 5, "thumbsUpCount": 10 + i, "appVersion": "1.0"}
                    if source == "app_store" else
                    {"voted_up": i % 2 != 0, "votes_up": 10 + i, "playtime_at_review": 60 * (i + 1)}
                    if source == "steam" else {})
        raw.append({"source_type": source, "external_id": str(i), "metadata": metadata})
    theme = Theme(theme_id="theme-a", member_block_ids=[b.block_id for r in records for b in r.blocks],
                  member_record_ids=[r.record_id for r in records], centroid=[1.0, 0.0])
    citations = [Citation(record_id=r.record_id, quote=r.content_raw) for r in records[:3]]
    if partial:
        citations = citations[:1]
    label = ThemeLabel(label="Playback trouble", summary="Playback stops", confidence=0.9, citations=citations)
    by_id = {r.record_id: r for r in records}
    verification = verify(label, theme.member_record_ids, {r.record_id: r.content_raw for r in records},
                          member_spans=build_member_spans(theme, by_id))
    themes = spare_topics(theme, topics)
    attempts = [LabelAttempt(theme_id=t.theme_id, attempt=1, model_requested="offline-fixture",
                             label=label, verification=verification) for t in themes]
    write_jsonl_atomic(directory / "records.jsonl", records)
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    write_jsonl_atomic(directory / "labels.jsonl", [] if missing_quotes else attempts)
    write_jsonl_atomic(directory / "groups.jsonl", [
        ThemeGroup(group_id="topic-a" if i == 0 else f"topic-a-{i}", theme_ids=[t.theme_id])
        for i, t in enumerate(themes)])
    write_jsonl_atomic(directory / "raw.jsonl", raw)
    write_json_atomic(directory / "dataset.json", {"dataset": "fixture", "source_type": source,
                                                   "raw_files": ["raw.jsonl"]})
    ids = theme.member_block_ids
    matrix = np.array([[1.0, 0.0]] * count, dtype=np.float32).reshape(count, 2)
    np.save(directory / "block_embeddings.npy", matrix)
    (directory / "block_ids.txt").write_text("".join(bid + "\n" for bid in ids), encoding="utf-8")
    fingerprint = embedding_sha256(matrix, ids)
    write_json_atomic(directory / "embed_stats.json", {"embedding_sha256": fingerprint})
    write_json_atomic(directory / "run.json", {"dataset": "fixture", "meta": {"embedding_sha256": fingerprint},
                                               "records": {r.record_id: {} for r in records}})
    write_review_meta(build_review_meta(directory), directory / "review_meta.json")
    return directory, records, theme


def card(artifact, cid):
    return next(c for c in artifact.cards if c.card_id == cid)


def test_u3_unrated_source_withholds_c2_through_c6(tmp_path):
    directory, _, _ = make_dataset(tmp_path, source="youtube")
    artifact = build_unwrapped(directory)
    for cid in ("C2", "C3", "C4", "C5", "C6"):
        assert card(artifact, cid).withheld
        assert not card(artifact, cid).quotes
    assert card(artifact, "C1").numbers["unrated"] == 30


def test_u3_flat_series_and_nonsteam(tmp_path):
    directory, _, _ = make_dataset(tmp_path, count=60, days=30)
    artifact = build_unwrapped(directory)
    assert card(artifact, "C4").title.startswith("Nothing broke this window")
    assert "no negative reviews above the usual rate" in card(artifact, "C4").withheld
    assert card(artifact, "C6").withheld == "Not Steam"
    assert card(artifact, "C8").withheld


def test_u3_tiny_never_pads_and_partial_topics_ineligible(tmp_path):
    directory, _, _ = make_dataset(tmp_path, count=2, days=2)
    artifact = build_unwrapped(directory)
    assert card(artifact, "C1").verification.verdict == Verdict.REJECTED
    assert card(artifact, "C2").withheld == "No VERIFIED topic"
    assert card(artifact, "C7").withheld
    assert all(len(c.quotes) <= 2 for c in artifact.cards)
    pool = build_fragment_pool(directory)
    assert "theme-a" in pool.themes  # PARTIAL themes are eligible for B2, not A2.


def test_countable_numbers_and_quote_scopes(tmp_path):
    directory, records, _ = make_dataset(tmp_path, near_duplicate=True)
    artifact = build_unwrapped(directory)
    assert card(artifact, "C1").numbers["reviews"] == 29
    assert card(artifact, "C1").numbers["negative"] == 15
    assert card(artifact, "C1").numbers["positive"] == 14
    assert card(artifact, "C1").verification.verdict == Verdict.PARTIAL  # Only one topic, one quote.
    assert card(artifact, "C2").numbers["members"] == 15
    assert card(artifact, "C2").verification.verdict == Verdict.VERIFIED
    by_id = {r.record_id: r for r in records}
    raw = {r.record_id: r.content_raw for r in records}
    all_members = Theme(theme_id="union", member_record_ids=list(by_id),
                        member_block_ids=[b.block_id for r in records for b in r.blocks])
    spans = build_member_spans(all_members, by_id)
    for c in artifact.cards:
        label = ThemeLabel(label=c.title, summary="", citations=c.quotes, confidence=0)
        assert verify(label, c.scope_record_ids, raw, member_spans=spans) == c.verification
        assert all(25 <= len(q.quote) <= 200 for q in c.quotes)
        assert records[-1].record_id not in c.scope_record_ids
        assert len({q.record_id for q in c.quotes}) == len(c.quotes)
    # The only topic is already on C2, and a deck never shows a topic twice.
    assert card(artifact, "C5").withheld == TAKEN and not card(artifact, "C5").quotes


def test_u4_real_window_not_requested_duration(tmp_path):
    directory, _, _ = make_dataset(tmp_path, days=90)
    artifact = build_unwrapped(directory)
    assert artifact.window.days == 90
    for c in artifact.cards:
        assert "from 2026-07-23 to 2026-10-20" in c.title
        assert "of 2026" not in c.title


@pytest.mark.parametrize("start,days,year", [
    (date(2026, 1, 1), 299, None), (date(2026, 1, 1), 300, 2026),
    (date(2025, 9, 1), 300, None), (date(2025, 12, 1), 365, 2026),
])
def test_u4_year_requires_300_days_in_that_year_at_artifact_level(tmp_path, start, days, year):
    directory, _, _ = make_dataset(tmp_path, start=start, days=days)
    artifact = build_unwrapped(directory)
    for c in artifact.cards:
        assert (f"of {year}" in c.title) if year else "of 20" not in c.title
        assert str(artifact.window.start) in c.title and str(artifact.window.end) in c.title


def test_empty_window_is_honest_and_serializable(tmp_path):
    directory, _, _ = make_dataset(tmp_path, count=0, days=0)
    artifact = build_unwrapped(directory)
    assert artifact.window == Window(start=None, end=None, days=0)
    assert card(artifact, "C1").numbers["reviews"] == 0
    assert card(artifact, "C1").withheld is None
    assert all("empty window" in c.title for c in artifact.cards)
    assert Unwrapped.model_validate_json(artifact.model_dump_json()) == artifact
    assert window_title(observed_window({})) == "in this empty window"


def test_u5_determinism_and_explicit_writers(tmp_path):
    directory, _, _ = make_dataset(tmp_path / "inputs")
    first, second = build_unwrapped(directory), build_unwrapped(directory)
    out = tmp_path / "out"
    write_unwrapped(first, out / "first.json")
    write_unwrapped(second, out / "second.json")
    assert (out / "first.json").read_bytes() == (out / "second.json").read_bytes()
    assert not (directory / "unwrapped.json").exists()
    assert load_unwrapped(out / "first.json", directory) == (first, [])
    pool = build_fragment_pool(directory)
    write_fragment_pool(pool, out / "fragments.json")
    assert load_fragment_pool(out / "fragments.json", directory) == (pool, [])
    assert FragmentPool.model_validate_json(pool.model_dump_json()) == pool


@pytest.mark.parametrize("name", [
    "records.jsonl", "themes.jsonl", "groups.jsonl", "labels.jsonl", "review_meta.json", "run.json",
    "dataset.json", "raw.jsonl", "embed_stats.json", "block_ids.txt", "block_embeddings.npy",
])
def test_u5_every_dependency_change_drops_artifact_with_fallback(tmp_path, name):
    directory, _, _ = make_dataset(tmp_path / "inputs")
    target = tmp_path / "unwrapped.json"
    pool_target = tmp_path / "fragments.json"
    write_unwrapped(build_unwrapped(directory), target)
    write_fragment_pool(build_fragment_pool(directory), pool_target)
    path = directory / name
    path.write_bytes(path.read_bytes() + b"\n")
    artifact, fallbacks = load_unwrapped(target, directory)
    assert artifact is None and len(fallbacks) == 1 and "FALLBACK" in fallbacks[0]
    pool, fallbacks = load_fragment_pool(pool_target, directory)
    assert pool is None and "FALLBACK" in fallbacks[0]


def test_u5_embedding_digest_value_change_and_malformed_artifact(tmp_path):
    directory, _, _ = make_dataset(tmp_path / "inputs")
    target = tmp_path / "unwrapped.json"
    write_unwrapped(build_unwrapped(directory), target)
    run = json.loads((directory / "run.json").read_text())
    run["meta"]["embedding_sha256"] = "0" * 64
    write_json_atomic(directory / "run.json", run)
    assert load_unwrapped(target, directory)[0] is None
    with pytest.raises(ValueError, match="embedding_sha256 mismatch"):
        build_unwrapped(directory)
    target.write_text("{}", encoding="utf-8")
    assert load_unwrapped(target, directory)[0] is None
    assert load_unwrapped(tmp_path / "absent.json", directory)[0] is None


def test_external_sidecar_pin_and_no_implicit_write(tmp_path):
    directory, _, _ = make_dataset(tmp_path / "inputs")
    sidecar = directory / "review_meta.json"
    outside = tmp_path / "output" / "review_meta.json"
    write_review_meta(json.loads(sidecar.read_text()), outside)
    sidecar.unlink()
    artifact = build_unwrapped(directory, review_meta_path=outside)
    assert artifact.inputs_sha256["review_meta.json"] == build_unwrapped(directory).inputs_sha256["review_meta.json"]
    assert not sidecar.exists()
    target = tmp_path / "unwrapped.json"
    write_unwrapped(artifact, target)
    assert load_unwrapped(target, directory, review_meta_path=outside) == (artifact, [])
    outside.write_bytes(outside.read_bytes() + b"\n")
    assert load_unwrapped(target, directory, review_meta_path=outside)[0] is None


def test_fragment_pool_contains_exact_spans_dates_and_rows_including_near_duplicates(tmp_path):
    directory, records, _ = make_dataset(tmp_path, near_duplicate=True)
    pool = build_fragment_pool(directory)
    assert len(pool.themes["theme-a"].records) == len(records)
    for i, record in enumerate(records):
        entry = pool.themes["theme-a"].records[record.record_id]
        assert entry.member_spans == [record.content_raw]
        assert entry.block_rows == [i]
        assert entry.block_ids == [record.blocks[0].block_id]
        assert entry.timestamp_source == record.timestamp_source
        assert entry.date == datetime.fromtimestamp(record.timestamp_source, UTC).date()
    assert pool.embedding_sha256 == json.loads((directory / "run.json").read_text())["meta"]["embedding_sha256"]


def test_rejected_and_skipped_child_final_labels_not_in_pool(tmp_path):
    directory, _, theme = make_dataset(tmp_path)
    attempts = [json.loads(line) for line in (directory / "labels.jsonl").read_text().splitlines()]
    attempts[0]["skipped_small_child"] = True
    attempts[0]["verification"] = {"verdict": "REJECTED", "checked": 0, "passed": 0,
                                   "failures": [], "explanation": "small child"}
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    assert not build_fragment_pool(directory).themes
    assert card(build_unwrapped(directory), "C2").withheld
    attempts[0]["skipped_small_child"] = False
    attempts[0]["label"]["citations"][0]["quote"] = "This invented citation was never in a review."
    write_jsonl_atomic(directory / "labels.jsonl", attempts)
    assert build_fragment_pool(directory).themes[theme.theme_id].verification.verdict == Verdict.PARTIAL
    assert card(build_unwrapped(directory), "C2").withheld


@pytest.mark.parametrize("text,uri", [
    ("Contact me at person@example.org about this terrible experience.", "https://example.org/review"),
    ("Please call +1 (805) 555-1234 about this terrible experience.", "https://example.org/review"),
    ("My details are at https://example.org/private about this failure.", "https://example.org/review"),
    ("Tell @myhandle why this experience is broken and unpleasant.", "https://example.org/review"),
])
def test_c5_c6_privacy_patterns(tmp_path, text, uri):
    _, records, _ = make_dataset(tmp_path)
    r = records[0].model_copy(update={"content_raw": text, "source_uri": uri})
    assert private_review(r)


@pytest.mark.parametrize("uri", ["https://steamcommunity.com/profiles/123/recommended/1/",
                                 "https://steamcommunity.com/id/person/recommended/1"])
def test_steam_profile_links_are_not_private(tmp_path, uri):
    # Every Steam review links to its reviewer's profile, so the link alone must not hide it.
    _, records, _ = make_dataset(tmp_path)
    text = "This experience is broken and unpleasant for regular players."
    assert not private_review(records[0].model_copy(update={"content_raw": text, "source_uri": uri}))


def test_c6_steam_playtime_and_partial_single_quote(tmp_path):
    directory, _, _ = make_dataset(tmp_path, source="steam", topics=4)
    artifact = build_unwrapped(directory)
    c = card(artifact, "C6")
    # The 29-hour review is also the most helpful one, so C5 shows it and C6 takes the next.
    assert card(artifact, "C5").numbers == {"helpful_votes": 38}
    assert c.numbers == {"playtime_hours": 27.0}
    assert c.withheld is None and c.verification.verdict == Verdict.PARTIAL
    assert len(c.quotes) == 1


def test_c7_20_floor_not_original_10(tmp_path):
    directory, _, _ = make_dataset(tmp_path, count=30, days=30)
    c = card(build_unwrapped(directory), "C7")
    assert c.withheld and c.parameters["min_last_third_records"] == 20


def test_quote_cut_is_exact_and_word_or_sentence_aligned():
    text = "A long enough complete sentence about music. " + "word " * 80
    quote = cut_quote(text)
    assert quote == "A long enough complete sentence about music."
    text = "music " * 60
    quote = cut_quote(text)
    assert quote in text and 25 <= len(quote) <= 200 and quote.endswith("music")
    assert cut_quote("short") is None
    assert cut_quote("x" * 250) is None


def test_c4_day_and_driver_excess(tmp_path):
    _, records, theme = make_dataset(tmp_path, count=120, days=30)
    metadata = {r.record_id: {"stars": 5, "app_version": "1.0"} for r in records}
    peak = date(2026, 8, 5)
    for record in records[:30]:
        record.timestamp_source = datetime.combine(peak, datetime.min.time(), UTC).timestamp()
        metadata[record.record_id]["stars"] = 1
    theme.label = ThemeLabel(label="Playback trouble", summary="", confidence=0, citations=[
        Citation(record_id=r.record_id, quote=r.content_raw) for r in records[:3]])
    by_id = {r.record_id: r for r in records}
    theme.verification = verify(theme.label, theme.member_record_ids, {r.record_id: r.content_raw for r in records})
    artifact_cards = compute_cards(by_id, metadata, spare_topics(theme, 3), {b.block_id: np.array([1., 0.])
                                  for r in records for b in r.blocks}, by_id, observed_window(by_id))
    c = next(c for c in artifact_cards if c.card_id == "C4")
    assert c.withheld is None and c.numbers["period_kind"] == "day"
    assert c.numbers["period_start"] == str(peak)
    assert c.numbers["negative"] == 30
    assert c.numbers["excess_negative"] == 30 - 0.25 * c.numbers["reviews"]
    assert c.numbers["driver_negative"] == 30
    assert c.numbers["app_version"] == "1.0" and c.numbers["app_version_negative"] == 30
    assert c.verification.verdict == Verdict.VERIFIED


def test_c4_shows_a_worst_day_below_the_old_floors(tmp_path):
    # Half of each day is negative, but one day has two more: a lift near 1.4x and an excess
    # near 2, both under the old 1.5x and 20-review floors.
    _, records, theme = make_dataset(tmp_path, count=300, days=30)
    days = {}
    for record in records:
        days.setdefault(datetime.fromtimestamp(record.timestamp_source, UTC).date(), []).append(record)
    peak = sorted(days)[15]
    metadata = {}
    for day, group in days.items():
        bad = len(group) // 2 + (2 if day == peak else 0)
        metadata.update({r.record_id: {"stars": 1 if i < bad else 5} for i, r in enumerate(group)})
    cited = [r for r in days[peak] if metadata[r.record_id]["stars"] == 1][:6]
    theme.label = ThemeLabel(label="Playback trouble", summary="", confidence=0,
                             citations=[Citation(record_id=r.record_id, quote=r.content_raw) for r in cited])
    theme.verification = verify(theme.label, theme.member_record_ids, {r.record_id: r.content_raw for r in records})
    by_id = {r.record_id: r for r in records}
    cards = compute_cards(by_id, metadata, spare_topics(theme, 3), {}, by_id, observed_window(by_id))
    c = next(c for c in cards if c.card_id == "C4")
    assert c.withheld is None and c.numbers["period_start"] == str(peak)
    assert 1 < c.numbers["negative_share_lift"] < 1.5 and 0 < c.numbers["excess_negative"] < 20


def test_c7_shows_a_riser_below_1_5x(tmp_path):
    _, records, theme = make_dataset(tmp_path, count=300, days=30)
    by_id = {r.record_id: r for r in records}
    window = observed_window(by_id)
    first = [r for r in records if datetime.fromtimestamp(r.timestamp_source, UTC).date() < window.start + timedelta(days=10)]
    last = [r for r in records if datetime.fromtimestamp(r.timestamp_source, UTC).date() > window.end - timedelta(days=10)]
    picked = first[:20] + last[:26]  # About a 1.3x rise in share.
    riser = Theme(theme_id="theme-riser", member_record_ids=[r.record_id for r in picked],
                  member_block_ids=[b.block_id for r in picked for b in r.blocks], centroid=[1.0, 0.0])
    raw = {r.record_id: r.content_raw for r in records}
    for topic, cited in ((theme, records[:3]), (riser, last[:3])):
        topic.label = ThemeLabel(label="Playback", summary="", confidence=0,
                                 citations=[Citation(record_id=r.record_id, quote=r.content_raw) for r in cited])
        topic.verification = verify(topic.label, topic.member_record_ids, raw)
    metadata = {r.record_id: {"stars": 5} for r in records}
    c = next(c for c in compute_cards(by_id, metadata, [theme, riser], {}, by_id, window) if c.card_id == "C7")
    assert c.withheld is None and c.topic_id == "theme-riser"
    assert 1 < c.numbers["growth_ratio"] < 1.5


@pytest.mark.parametrize("text", [
    "See example.org/my-review for details about the broken playback.",
    "See ftp://files.example.org/details for my private review details.",
])
def test_privacy_urls_without_http_or_www(tmp_path, text):
    _, records, _ = make_dataset(tmp_path)
    assert private_review(records[0].model_copy(update={"content_raw": text}))


@pytest.mark.parametrize("text", [
    "The app.Anything I play stops after a minute of playback.",
    "Ads everywhere.Premium is the only way to stop the playback breaks.",
    "I moved from spotify.com to another service after the playback broke.",
])
def test_missing_space_typos_and_bare_domains_are_not_private(tmp_path, text):
    _, records, _ = make_dataset(tmp_path)
    assert not private_review(records[0].model_copy(update={"content_raw": text}))


def test_c5_selects_longest_span_across_a_reviews_topics(tmp_path):
    _, records, theme = make_dataset(tmp_path, count=30)
    target = records[28]
    short = "Playback stops while I am listening to music."
    long = "The longer part describes how the music stops whenever I change screens or try to open another application."
    target.content = target.content_raw = short + " " + long
    target.blocks = [
        Block(block_id=target.blocks[0].block_id, record_id=target.record_id, ordinal=0,
              char_start=0, char_end=len(short), text=short),
        Block(block_id=target.record_id + ":1", record_id=target.record_id, ordinal=1,
              char_start=len(short) + 1, char_end=len(target.content), text=long),
    ]
    second = theme.model_copy(deep=True)
    second.theme_id = "theme-z"
    second.member_block_ids = [target.blocks[1].block_id]
    second.member_record_ids = [target.record_id]
    by_id = {r.record_id: r for r in records}
    raw = {r.record_id: r.content_raw for r in records}
    for t in (theme, second):
        t.label = ThemeLabel(label="Playback", summary="", confidence=0, citations=[
            Citation(record_id=target.record_id, quote=short if t is theme else long)] * 3)
        t.verification = verify(t.label, t.member_record_ids, raw, member_spans=build_member_spans(t, by_id))
    # Only nine negatives and no positives: C2 and C3 stay withheld, so both topics are free.
    metadata = {r.record_id: {"stars": 1 if i < 8 else 3, "helpful_votes": 1} for i, r in enumerate(records)}
    metadata[target.record_id].update(stars=1, helpful_votes=100)
    cards = compute_cards(by_id, metadata, [theme, second], {}, by_id, observed_window(by_id))
    c = next(c for c in cards if c.card_id == "C5")
    assert c.topic_id == second.theme_id and c.quotes[0].quote == long


@pytest.mark.parametrize("days,spike_days,expected", [(90, 7, "week"), (180, 30, "month")])
def test_c4_spread_excess_chooses_week_or_month(tmp_path, days, spike_days, expected):
    _, records, theme = make_dataset(tmp_path, count=days * 10, days=days, start=date(2026, 1, 1))
    by_id = {r.record_id: r for r in records}
    start = date(2026, 3, 2)  # Monday: the peak is not a one-day tail of a preceding ISO week.
    metadata = {r.record_id: {"stars": 1 if start <= datetime.fromtimestamp(r.timestamp_source, UTC).date()
                            < start + timedelta(days=spike_days) else 5} for r in records}
    # Six citations: C2 shows three of them, and C4 may not repeat a review.
    selected = [r for r in records if metadata[r.record_id]["stars"] == 1][:6]
    theme.label = ThemeLabel(label="Playback", summary="", confidence=0,
                             citations=[Citation(record_id=r.record_id, quote=r.content_raw) for r in selected])
    theme.verification = verify(theme.label, theme.member_record_ids, {r.record_id: r.content_raw for r in records})
    cards = compute_cards(by_id, metadata, spare_topics(theme, 3), {}, by_id, observed_window(by_id))
    c = next(c for c in cards if c.card_id == "C4")
    assert c.numbers["period_kind"] == expected
    assert c.withheld is None


def test_build_detects_concurrent_input_change(tmp_path, monkeypatch):
    from unwrapathon.report import unwrapped

    directory, _, _ = make_dataset(tmp_path)
    compute = unwrapped.compute_cards
    def changing(*args, **kwargs):
        result = compute(*args, **kwargs)
        path = directory / "labels.jsonl"
        path.write_bytes(path.read_bytes() + b"\n")
        return result
    monkeypatch.setattr(unwrapped, "compute_cards", changing)
    with pytest.raises(ValueError, match="inputs changed during build"):
        build_unwrapped(directory)


def test_old_artifact_without_note_still_loads(tmp_path):
    directory, _, _ = make_dataset(tmp_path)
    artifact = build_unwrapped(directory)
    legacy = artifact.model_dump(mode="json")
    for row in legacy["cards"]:
        row.pop("note", None)
    path = directory / "unwrapped.json"
    write_json_atomic(path, legacy)
    loaded, fallbacks = load_unwrapped(path, directory)
    assert loaded == artifact and not fallbacks
    assert all(c.note is None for c in loaded.cards)
    assert all("note" not in c.model_dump() for c in loaded.cards)


def test_card_note_validates_ransom_answer_lazily(tmp_path):
    from pydantic import ValidationError

    from unwrapathon.report.unwrapped import Card

    directory, _, _ = make_dataset(tmp_path)
    data = card(build_unwrapped(directory), "C8").model_dump()
    with pytest.raises(ValidationError):
        Card.model_validate({**data, "note": {"fragments": [{"quote": "not an answer"}]}})


def test_quote_cut_skips_overlong_first_sentence_instead_of_lose_a_lot_of():
    first = "All the upgrades feel worthless and you lose a lot of " * 5 + "progress."
    later = "The difficulty modifiers make every attempt feel much harder."
    text = first + " Too short. " + later + " Another complete sentence fits here too."
    assert len(first) > 200
    assert cut_quote(text) == later
    assert cut_quote(text) in text


def test_quote_cut_keeps_last_prefix_sentence_before_later_sentences():
    prefix = "The combat feels repetitive after a while. The quests take too many attempts."
    assert cut_quote(prefix + " " + "word " * 60 + ". A later sentence also fits here.") == prefix


def quote_fixture(tmp_path):
    _, records, theme = make_dataset(tmp_path, count=8)
    by_id = {r.record_id: r for r in records}
    theme.label = ThemeLabel(label="Playback", summary="", confidence=0, citations=[
        Citation(record_id=r.record_id, quote=r.content_raw) for r in records[:2]])
    theme.verification = verify(theme.label, theme.member_record_ids,
                                {rid: r.content_raw for rid, r in by_id.items()})
    embeddings = {r.blocks[0].block_id: np.array([0., 1.]) for r in records}
    embeddings[records[0].blocks[0].block_id] = np.array([10., 0.])
    embeddings[records[1].blocks[0].block_id] = np.array([0., 2.])
    return records, by_id, theme, embeddings


def test_claim_centroid_uses_unique_normalised_cited_member_blocks(tmp_path):
    from unwrapathon.report.unwrapped import _claim_centroid

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    # Duplicate citations do not give a block more votes; noncited blocks do not vote.
    theme.label.citations.append(theme.label.citations[0])
    centroid, rank = _claim_centroid(theme, by_id, embeddings, build_member_spans(theme, by_id))
    assert rank == "citation_centroid"
    np.testing.assert_allclose(centroid, [0.5, 0.5])
    # Quote matching uses the verifier's whitespace/curly-quote normalisation.
    theme.label.citations[1].quote = theme.label.citations[1].quote.replace(" ", "\n")
    again, _ = _claim_centroid(theme, by_id, embeddings, build_member_spans(theme, by_id))
    np.testing.assert_array_equal(centroid, again)
    theme.member_block_ids.remove(records[1].blocks[0].block_id)
    centroid, rank = _claim_centroid(theme, by_id, embeddings, build_member_spans(theme, by_id))
    assert rank == "topic_centroid"
    np.testing.assert_array_equal(centroid, theme.centroid)


@pytest.mark.parametrize("bad", [None, np.array([0., 0.]), np.array([1., 0., 0.])])
def test_claim_centroid_falls_back_with_fewer_than_two_embedded_blocks(tmp_path, bad):
    from unwrapathon.report.unwrapped import _claim_centroid

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    embeddings[records[1].blocks[0].block_id] = bad
    centroid, rank = _claim_centroid(theme, by_id, embeddings, build_member_spans(theme, by_id))
    assert rank == "topic_centroid"
    np.testing.assert_array_equal(centroid, theme.centroid)


def test_fill_quotes_follow_claim_not_topic_and_keep_citations_first(tmp_path):
    from unwrapathon.report.unwrapped import _card

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    # Cited blocks point north, but the topic centre and an unrelated filler point east.
    for r in records[:2]:
        embeddings[r.blocks[0].block_id] = np.array([0., 3.])
    embeddings[records[2].blocks[0].block_id] = np.array([1., 0.])
    c = _card("C2", "Claim", "fixture", observed_window(by_id), set(by_id), {}, by_id,
              topic=theme, embeddings=embeddings)
    assert c.parameters["quote_rank"] == "citation_centroid"
    assert [q.record_id for q in c.quotes] == [r.record_id for r in records[:2]] + [records[3].record_id]
    assert c.verification.verdict == Verdict.VERIFIED
    # Stable ties and input iteration order; no repeated records or padding.
    again = _card("C2", "Claim", "fixture", observed_window(by_id), set(by_id), {},
                  dict(reversed(list(by_id.items()))), topic=theme,
                  embeddings=dict(reversed(list(embeddings.items()))))
    assert c.model_dump_json() == again.model_dump_json()
    embeddings.pop(records[1].blocks[0].block_id)
    fallback = _card("C2", "Claim", "fixture", observed_window(by_id), set(by_id), {}, by_id,
                     topic=theme, embeddings=embeddings)
    assert fallback.parameters["quote_rank"] == "topic_centroid"
    assert fallback.quotes[-1].record_id == records[2].record_id


@pytest.mark.parametrize("cid", ["C1", "C2", "C3", "C4", "C5", "C6", "C7"])
def test_all_ordinary_cards_require_six_letter_containing_words(tmp_path, cid):
    from unwrapathon.report.unwrapped import _card

    _, records, theme = make_dataset(tmp_path, count=8)
    texts = ["I highly recommend this game.", "one two three four five 123 456 !!!",
             "one two three four five six."]
    for record, text in zip(records, texts):
        record.content = record.content_raw = text
        record.blocks[0].text = text
        record.blocks[0].char_end = len(text)
    by_id = {r.record_id: r for r in records}
    quotes = [Citation(record_id=r.record_id, quote=r.content_raw) for r in records[:3]]
    c = _card(cid, "Claim", "fixture", observed_window(by_id), set(by_id), {}, by_id,
              quotes=quotes, spans=build_member_spans(theme, by_id),
              quote_topics={q.record_id: theme.theme_id for q in quotes})
    assert c.quotes == quotes[2:]
    assert c.verification.verdict == Verdict.PARTIAL
    assert c.parameters["quote_min_words"] == 6


def test_generic_citations_and_fill_quotes_are_both_skipped(tmp_path):
    from unwrapathon.report.unwrapped import _quotes

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    for r in records[:3]:
        r.content = r.content_raw = "I highly recommend this game."
        r.blocks[0].text = r.content
        r.blocks[0].char_end = len(r.content)
    theme.label.citations = [Citation(record_id=r.record_id, quote=r.content_raw) for r in records[:2]]
    quotes, _, _ = _quotes(theme, by_id, set(by_id), embeddings)
    assert len(quotes) == 3
    assert not {r.record_id for r in records[:3]} & {q.record_id for q in quotes}
    # A single usable record stays PARTIAL rather than duplicating/padding.
    quotes, spans, _ = _quotes(theme, by_id, {records[0].record_id, records[3].record_id}, embeddings)
    assert len(quotes) == 1
    assert verify(ThemeLabel(label="Claim", summary="", confidence=0, citations=quotes),
                  by_id, {rid: r.content_raw for rid, r in by_id.items()}, member_spans=spans).verdict == Verdict.PARTIAL


@pytest.mark.parametrize("cid", ["C5", "C6"])
def test_single_review_uses_claim_nearest_member_block_not_longest(tmp_path, cid):
    from unwrapathon.report.unwrapped import _card

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    target = records[4]
    long = "Unrelated combat details take a very long time to explain. " * 3
    short = "Playback keeps stopping whenever I try another screen."
    target.content = target.content_raw = long + short
    target.blocks = [Block(block_id=f"{target.record_id}:{i}", record_id=target.record_id,
                           ordinal=i, char_start=start, char_end=end, text=text)
                     for i, start, end, text in [(0, 0, len(long), long),
                                                  (1, len(long), len(target.content), short)]]
    theme.member_block_ids.append(target.blocks[1].block_id)
    for r in records[:2]:
        embeddings[r.blocks[0].block_id] = np.array([0., 1.])
    embeddings[target.blocks[0].block_id] = np.array([1., 0.])
    embeddings[target.blocks[1].block_id] = np.array([0., 1.])
    c = _card(cid, "Claim", "fixture", observed_window(by_id), {target.record_id}, {}, by_id,
              topic=theme, embeddings=embeddings, longest=True)
    assert c.quotes == [Citation(record_id=target.record_id, quote=short)]
    assert c.parameters["quote_rank"] == "citation_centroid"
    assert c.verification.verdict == Verdict.PARTIAL


def split_blocks(record, parts):
    record.content = record.content_raw = "".join(parts)
    starts = [sum(len(p) for p in parts[:i]) for i in range(len(parts))]
    record.blocks = [Block(block_id=f"{record.record_id}:{i}", record_id=record.record_id, ordinal=i,
                           char_start=s, char_end=s + len(p), text=p)
                     for i, (s, p) in enumerate(zip(starts, parts))]


def test_quote_cut_skips_a_sentence_that_shrinks_below_the_floor():
    text = "x" * 205 + ". Good   game   and   fun   ok. This later sentence is long enough to count here."
    assert cut_quote(text) == "This later sentence is long enough to count here."


def test_claim_centroid_votes_only_cited_member_blocks_of_verifiable_citations(tmp_path):
    from unwrapathon.report.unwrapped import _claim_centroid

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    cited = records[0]
    quote = "Playback keeps stopping on every single song."
    # Block 1 repeats the quote but is not a member; block 2 is a member without the quote.
    split_blocks(cited, [quote, " " + quote, " Ads interrupt me between my tracks."])
    theme.member_block_ids += [cited.blocks[2].block_id]
    theme.label = ThemeLabel(label="Playback", summary="", confidence=0, citations=[
        Citation(record_id=cited.record_id, quote=quote),
        Citation(record_id=records[1].record_id, quote=records[1].content_raw)])
    raw = {rid: r.content_raw for rid, r in by_id.items()}
    spans = build_member_spans(theme, by_id)
    theme.verification = verify(theme.label, theme.member_record_ids, raw, member_spans=spans)
    assert theme.verification.verdict != Verdict.REJECTED and not theme.verification.failures
    # A citation that no longer verifies (under 25 characters) but is not in the stored failures.
    theme.label.citations.append(Citation(record_id=records[2].record_id, quote="Review 2: playback"))
    embeddings[cited.blocks[0].block_id] = np.array([0., 1.])
    for block_id in (cited.blocks[1].block_id, cited.blocks[2].block_id, records[2].blocks[0].block_id):
        embeddings[block_id] = np.array([1., 0.])
    centroid, rank = _claim_centroid(theme, by_id, embeddings, spans)
    assert rank == "citation_centroid"
    np.testing.assert_allclose(centroid, [0., 1.])


@pytest.mark.parametrize("cid", ["C5", "C6"])
def test_single_review_cards_skip_citations_and_rank_unembedded_blocks_last(tmp_path, cid):
    from unwrapathon.report.unwrapped import _card

    records, by_id, theme, embeddings = quote_fixture(tmp_path)
    target = records[0]
    first = "Playback keeps stopping whenever I open another screen."
    second = "The queue forgets my songs every time I restart it."
    split_blocks(target, [first + " ", second])
    theme.member_block_ids.append(target.blocks[1].block_id)
    theme.label.citations[0] = Citation(record_id=target.record_id, quote=first)
    theme.verification = verify(theme.label, theme.member_record_ids,
                                {rid: r.content_raw for rid, r in by_id.items()},
                                member_spans=build_member_spans(theme, by_id))
    # The cited first block has no embedding: it must rank after every rankable block.
    embeddings.pop(target.blocks[0].block_id)
    embeddings[target.blocks[1].block_id] = np.array([0., 1.])
    c = _card(cid, "Claim", "fixture", observed_window(by_id), {target.record_id}, {}, by_id,
              topic=theme, embeddings=embeddings, longest=True)
    assert c.quotes == [Citation(record_id=target.record_id, quote=second)]


def test_note_card_has_no_word_minimum(tmp_path):
    from unwrapathon.report.unwrapped import _card

    _, records, _ = make_dataset(tmp_path, count=8)
    by_id = {r.record_id: r for r in records}
    c = _card("C8", "A note from your users", "fixture", observed_window(by_id), [], {}, by_id,
              parameters={"question": "q"}, withheld="Filled at serve time")
    assert "quote_min_words" not in c.parameters
    assert "quote_min_words" in _card("C1", "Numbers", "fixture", observed_window(by_id), set(by_id),
                                      {}, by_id).parameters


def test_deck_never_repeats_a_review_or_a_topic(tmp_path):
    directory, _, _ = make_dataset(tmp_path, source="steam", count=60, topics=6)
    shown = [c for c in build_unwrapped(directory).cards if not c.withheld]
    reviews = [q.record_id for c in shown for q in c.quotes]
    topics = [c.topic_id for c in shown if c.topic_id]
    assert len(shown) >= 4 and len(reviews) == len(set(reviews)) and len(topics) == len(set(topics))


def test_mid_sentence_citation_widens_to_its_sentence(tmp_path):
    from unwrapathon.report.unwrapped import _quotes
    _, records, theme = make_dataset(tmp_path, count=12)
    text = ("I loved the first hour. But why would you ruin the experience by putting in so many "
            "difficult gauntlet portions? The ending is fine.")
    target = records[0]
    target.content = target.content_raw = text
    target.blocks = [Block(block_id=target.blocks[0].block_id, record_id=target.record_id, ordinal=0,
                           char_start=0, char_end=len(text), text=text)]
    by_id = {r.record_id: r for r in records}
    spans = build_member_spans(theme, by_id)
    assert whole_sentence("so many difficult gauntlet portions", spans[target.record_id]) == (
        "But why would you ruin the experience by putting in so many difficult gauntlet portions?")
    assert whole_sentence("not in this review at all", spans[target.record_id]) == "not in this review at all"
    theme.label = ThemeLabel(label="Gauntlets", summary="", confidence=0, citations=[
        Citation(record_id=target.record_id, quote="so many difficult gauntlet portions")])
    theme.verification = verify(theme.label, theme.member_record_ids, {r.record_id: r.content_raw for r in records},
                                member_spans=spans)
    quotes, _, _ = _quotes(theme, by_id, {target.record_id}, {})
    assert quotes[0].quote.startswith("But why would you ruin")
