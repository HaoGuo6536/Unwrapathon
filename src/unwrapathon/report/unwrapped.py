"""Deterministic, model-free recap cards and the member-span fragment index."""

import hashlib
import json
import re
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

import numpy as np
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SerializeAsAny,
    field_validator,
    model_serializer,
)

from unwrapathon.contracts import (
    Citation,
    EvidenceRecord,
    Theme,
    ThemeLabel,
    Verdict,
    VerificationResult,
)
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.ingest.spans import block_raw_span, build_member_spans
from unwrapathon.io import read_jsonl, write_bytes_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.paths import data_dir
from unwrapathon.report.review_meta import (
    build_review_meta,
    polarity,
    raw_paths,
    review_meta_bytes,
)
from unwrapathon.themes.groups import ThemeGroup, union_theme
from unwrapathon.verify.matching import match_normalise
from unwrapathon.verify.verifier import verify

FIXED_QUESTION = "What do your users want to tell you?"
MIN_NEGATIVES = 10
MIN_RISER_RECORDS = 20
# C4 and C7 show the worst period and the biggest riser whenever they beat the window's
# baseline at all (owner's call, 2026-10-24); the 20-review and 1.5x floors withheld them on
# most real decks. Lift and growth must stay strictly above 1.
MIN_GROWTH = 1.0
MIN_EXCESS = 1
MIN_NEGATIVE_LIFT = 1.0
TAKEN = "Every eligible topic is already on an earlier card"


class Window(BaseModel):
    start: date | None
    end: date | None
    days: int = Field(ge=0)


class Card(BaseModel):
    model_config = ConfigDict(extra="forbid")
    card_id: str
    title: str
    rule: str
    parameters: dict[str, Any]
    scope_record_ids: list[str]
    numbers: dict[str, Any]
    topic_id: str | None = None
    topic_label: str | None = None
    quotes: list[Citation] = Field(default_factory=list)
    quote_topic_ids: dict[str, str] = Field(default_factory=dict)
    verification: VerificationResult
    withheld: str | None = None
    # Validate lazily as RansomAnswer: ransom imports this module's FragmentPool.
    note: SerializeAsAny[BaseModel] | None = None

    @field_validator("note", mode="before")
    @classmethod
    def validate_note(cls, value):
        if value is None:
            return None
        from unwrapathon.report.ransom import RansomAnswer

        return RansomAnswer.model_validate(value)

    @model_serializer(mode="wrap")
    def serialize_card(self, handler):
        payload = handler(self)
        # Preserve pre-note artifact bytes; only the serve-time C8 has this field.
        if self.note is None:
            payload.pop("note", None)
        return payload


class Unwrapped(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    dataset: str
    window: Window
    cards: list[Card]
    inputs_sha256: dict[str, str | None]
    fallbacks: list[str]


class FragmentRecord(BaseModel):
    member_spans: list[str]
    timestamp_source: float
    date: date
    block_rows: list[int]
    block_ids: list[str]
    # Row-aligned raw blocks: merged member spans alone cannot identify a row's text.
    block_spans: list[str] = Field(default_factory=list)


class FragmentTheme(BaseModel):
    parent_theme_id: str | None
    verification: VerificationResult
    records: dict[str, FragmentRecord]


class FragmentPool(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    dataset: str
    embedding_sha256: str | None
    themes_sha256: str
    run_sha256: str
    inputs_sha256: dict[str, str | None]
    themes: dict[str, FragmentTheme]
    fallbacks: list[str]


def _json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _digest(path):
    path = Path(path)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _metadata(directory, review_meta_path):
    path = Path(review_meta_path) if review_meta_path is not None else directory / "review_meta.json"
    if review_meta_path is not None or path.exists():
        return _json(path), _digest(path)
    metadata = build_review_meta(directory)
    return metadata, hashlib.sha256(review_meta_bytes(metadata)).hexdigest()


def input_pins(directory: str | Path, *, review_meta_path: str | Path | None = None) -> dict:
    """Pin every read dependency, including the matrix bytes and ordered row IDs."""
    directory = Path(directory)
    pins = {name: _digest(directory / name) for name in (
        "records.jsonl", "themes.jsonl", "groups.jsonl", "labels.jsonl", "run.json",
        "dataset.json", "block_ids.txt", "block_embeddings.npy", "embed_stats.json",
    )}
    pins["review_meta.json"] = _metadata(directory, review_meta_path)[1]
    pins["embedding_sha256"] = _json(directory / "run.json")["meta"].get("embedding_sha256")
    for path in raw_paths(directory):
        # Keyed relative to the data root, so the artifact holds no machine path and survives a
        # move; only raw files outside it (test fixtures) keep their full path.
        try:
            key = path.resolve().relative_to(data_dir()).as_posix()
        except ValueError:
            key = path.as_posix()
        pins["raw:" + key] = _digest(path)
    return pins


def _matrix(directory, run, fallbacks):
    ids_path, matrix_path = directory / "block_ids.txt", directory / "block_embeddings.npy"
    if not ids_path.exists() or not matrix_path.exists():
        fallbacks.append("FALLBACK: unwrapped embeddings: missing matrix or row IDs; citation-only quotes")
        return {}, {}
    ids = ids_path.read_text(encoding="utf-8").splitlines()
    matrix = np.load(matrix_path, allow_pickle=False)
    if (matrix.ndim != 2 or len(ids) != len(matrix) or len(set(ids)) != len(ids)
            or not np.isfinite(matrix).all()):
        raise ValueError("Block embeddings must be finite, unique and row-aligned")
    # Reuse the S3 fingerprint without constructing an embedder or loading a model.
    from unwrapathon.embed.stage import embedding_sha256

    actual = embedding_sha256(matrix, ids)
    stats_path = directory / "embed_stats.json"
    stats_pin = _json(stats_path).get("embedding_sha256") if stats_path.exists() else None
    if actual != run["meta"].get("embedding_sha256") or actual != stats_pin:
        raise ValueError("embedding_sha256 mismatch; rebuild the report before Unwrapped")
    return dict(zip(ids, matrix, strict=True)), {bid: row for row, bid in enumerate(ids)}


def _load(directory, review_meta_path):
    records = {r.record_id: r for r in read_jsonl(directory / "records.jsonl", EvidenceRecord)}
    raw = {rid: r.content_raw for rid, r in records.items()}
    themes = {t.theme_id: t for t in read_jsonl(directory / "themes.jsonl", Theme)}
    final = {}
    if (directory / "labels.jsonl").exists():
        for attempt in read_jsonl(directory / "labels.jsonl", LabelAttempt):
            final[attempt.theme_id] = attempt
    for tid, theme in themes.items():
        attempt = final.get(tid)
        theme.label = attempt.label if attempt else None
        theme.verification = None
        if attempt and attempt.label:
            theme.verification = (attempt.verification if attempt.skipped_small_child else
                                  verify(attempt.label, theme.member_record_ids, raw,
                                         member_spans=build_member_spans(theme, records)))
    run = _json(directory / "run.json")
    fallbacks = []
    embeddings, rows = _matrix(directory, run, fallbacks)
    topics = []
    if (directory / "groups.jsonl").exists():
        for group in read_jsonl(directory / "groups.jsonl", ThemeGroup):
            if not group.theme_ids or not set(group.theme_ids) <= themes.keys():
                raise ValueError("Stale group membership; rebuild groups before Unwrapped")
            topic = union_theme(group, themes, embeddings)
            if len(group.theme_ids) == 1:
                member = themes[group.theme_ids[0]]
                topic.label, topic.verification = member.label, member.verification
            elif topic.label:
                topic.verification = verify(topic.label, topic.member_record_ids, raw,
                                            member_spans=build_member_spans(topic, records))
            topics.append(topic)
    else:
        fallbacks.append("FALLBACK: unwrapped topics: no groups; using top-level themes")
        topics = [t for t in themes.values() if t.parent_theme_id is None]
    eligible = sorted((t for t in topics if t.label and t.verification
                       and t.verification.verdict == Verdict.VERIFIED), key=lambda t: t.theme_id)
    metadata, _ = _metadata(directory, review_meta_path)
    return records, metadata, themes, eligible, run, embeddings, rows, fallbacks


def observed_window(records) -> Window:
    dates = [_day(r) for r in records.values()]
    if not dates:
        return Window(start=None, end=None, days=0)
    start, end = min(dates), max(dates)
    return Window(start=start, end=end, days=(end - start).days + 1)


def _day(record):
    return datetime.fromtimestamp(record.timestamp_source, UTC).date()


def window_title(window: Window) -> str:
    if not window.days:
        return "in this empty window"
    exact = f"from {window.start.isoformat()} to {window.end.isoformat()}"
    for year in range(window.start.year, window.end.year + 1):
        covered = (min(window.end, date(year, 12, 31)) - max(window.start, date(year, 1, 1))).days + 1
        if covered >= 300:
            return f"of {year} ({exact})"
    return exact


def cut_quote(text: str) -> str | None:
    """An exact substring, never an ellipsis or a repaired/paraphrased sentence."""
    text = text.strip()
    if len(text) > 200:
        endings = [m.end() for m in re.finditer(r"[.!?](?=\s|$)", text[:201]) if 25 <= m.end() <= 200]
        if endings:
            text = text[:endings[-1]]
        else:
            start = 0
            for ending in re.finditer(r"[.!?](?=\s|$)", text):
                sentence = text[start:ending.end()].strip()
                if 25 <= len(sentence) <= 200 and len(match_normalise(sentence)) >= 25:
                    return sentence
                start = ending.end()
            boundaries = [i for i in range(25, min(len(text), 201))
                          if text[i].isspace() or (not text[i - 1].isalnum() and not text[i].isalnum())]
            if not boundaries:
                return None
            text = text[:boundaries[-1]].rstrip()
    return text if len(match_normalise(text)) >= 25 else None


_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n")


def whole_sentence(quote: str, spans: list[str]) -> str:
    """Widen a cited clause to the sentences holding it, inside the member span it came from.

    Member spans start and end on sentence boundaries, so the widened text still verifies.
    A quote not found verbatim in any span is returned unchanged.
    """
    for span in spans:
        at = span.find(quote)
        if at < 0:
            continue
        start = max((m.end() for m in _SENTENCE_BREAK.finditer(span, 0, at)), default=0)
        stop = next((m.start() for m in _SENTENCE_BREAK.finditer(span, at + len(quote))), len(span))
        return span[start:stop].strip()
    return quote


def _label(citations):
    return ThemeLabel(label="Stored review evidence", summary="", citations=citations, confidence=0.0)


def _substantive(quote):
    return sum(any(char.isalpha() for char in word) for word in quote.split()) >= 6


def _passing(topic, records, scope, spans, exclude=frozenset()):
    failed = {(f.record_id, f.quote) for f in topic.verification.failures}
    for citation in topic.label.citations:
        rid = citation.record_id
        if (rid not in scope or rid in exclude or rid not in records or not is_countable(records[rid])
                or (rid, citation.quote) in failed):
            continue
        # A model citation can open mid-sentence; a card quote never does.
        quote = cut_quote(whole_sentence(citation.quote, spans.get(rid, [])))
        if quote and _substantive(quote):
            candidate = Citation(record_id=rid, quote=quote)
            if verify(_label([candidate]), scope, {rid: records[rid].content_raw}, member_spans=spans).passed:
                yield candidate


def _claim_centroid(topic, records, embeddings, spans):
    """One vote per cited member block, independent of card scope and vector length."""
    centroid = np.asarray(topic.centroid, dtype=float)
    failed = {(f.record_id, f.quote) for f in topic.verification.failures}
    members = set(topic.member_block_ids)
    vectors = {}
    for citation in topic.label.citations:
        rid = citation.record_id
        if rid not in records or (rid, citation.quote) in failed:
            continue
        if not verify(_label([citation]), topic.member_record_ids,
                      {rid: records[rid].content_raw}, member_spans=spans).passed:
            continue
        for block in records[rid].blocks:
            vector = embeddings.get(block.block_id)
            span = block_raw_span(records[rid], block) if block.block_id in members else None
            if (span is None or match_normalise(citation.quote).strip() not in match_normalise(span)
                    or vector is None or vector.shape != centroid.shape
                    or not np.isfinite(vector).all() or not np.linalg.norm(vector)):
                continue
            vectors[block.block_id] = vector / np.linalg.norm(vector)
    if len(vectors) >= 2:
        claim = np.mean([vectors[bid] for bid in sorted(vectors)], axis=0)
        if np.linalg.norm(claim):
            return claim, "citation_centroid"
    return centroid, "topic_centroid"


def _quotes(topic, records, scope, embeddings, *, longest=False, exclude=frozenset()):
    spans = build_member_spans(topic, records)
    centroid, rank = _claim_centroid(topic, records, embeddings, spans)
    selected = [] if longest else list(_passing(topic, records, scope, spans, exclude))
    selected = list({c.record_id: c for c in reversed(selected)}.values())[::-1][:3]
    seen = {c.record_id for c in selected}
    if len(selected) == 3:
        return selected, spans, rank
    norm = np.linalg.norm(centroid)
    members = set(topic.member_block_ids)
    ranked = []
    for rid in sorted(scope - seen - exclude):
        if rid not in records or not is_countable(records[rid]):
            continue
        record = records[rid]
        for block in record.blocks:
            vector = embeddings.get(block.block_id)
            if block.block_id not in members:
                continue
            can_rank = (vector is not None and norm and vector.shape == centroid.shape
                        and np.isfinite(vector).all() and np.linalg.norm(vector))
            if not can_rank and not longest:
                continue
            span = block_raw_span(record, block)
            quote = cut_quote(span) if span else None
            if quote and _substantive(quote):
                score = float(vector @ centroid / (np.linalg.norm(vector) * norm)) if can_rank else -2.0
                ranked.append((-score, block.block_id, Citation(record_id=rid, quote=quote)))
    for _, _, citation in sorted(ranked, key=lambda row: (row[0], row[1])):
        if citation.record_id not in seen:
            selected.append(citation)
            seen.add(citation.record_id)
        if len(selected) == (1 if longest else 3):
            break
    return selected, spans, rank


def _card(cid, title, rule, window, scope, numbers, records, *, parameters=None,
          topic=None, embeddings=None, withheld=None, longest=False, quotes=None, spans=None,
          quote_topics=None, exclude=frozenset()):
    scope = set(scope)
    parameters = dict(parameters or {})
    if quotes is None:
        if topic and not withheld:
            quotes, spans, parameters["quote_rank"] = _quotes(
                topic, records, scope, embeddings or {}, longest=longest, exclude=exclude)
        else:
            quotes, spans = [], {}
    if cid != "C8":
        parameters["quote_min_words"] = 6
        quotes = [c for c in quotes if _substantive(c.quote)]
    result = verify(_label(quotes), scope, {rid: r.content_raw for rid, r in records.items()},
                    member_spans=spans or {})
    if not withheld and result.passed == 0 and cid != "C1":
        withheld = "No passing quotes in the card's scope"
    return Card(card_id=cid, title=f"{title} {window_title(window)}", rule=rule,
                parameters={"countable_only": True, "quote_min_chars": 25, "quote_max_chars": 200,
                            "quote_limit": 3, **(parameters or {})},
                scope_record_ids=sorted(scope), numbers=numbers,
                topic_id=topic.theme_id if topic else None,
                topic_label=topic.label.label if topic and topic.label else None,
                quotes=quotes, quote_topic_ids=(quote_topics or {c.record_id: topic.theme_id for c in quotes}),
                verification=result, withheld=withheld)


# C5's mechanical privacy exclusions, not topic/sentiment word lists. A bare "word.word" is not
# a URL: without a scheme, "www." or a path it matched missing-space typos ("app.Anything").
_PRIVATE = re.compile(
    r"[\w.+-]+@[\w.-]+\.[\w-]+|(?:[a-z][a-z0-9+.-]*://|www\.)\S+|"
    r"(?<!\w)(?:[\w-]+\.)+[a-z]{2,}[/?#]\S*|(?<!\w)@[\w]+", re.IGNORECASE)
_PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]*\d(?!\w)")


def private_review(record: EvidenceRecord) -> bool:
    if _PRIVATE.search(record.content_raw) or any(
            sum(char.isdigit() for char in match.group()) >= 7 for match in _PHONE.finditer(record.content_raw)):
        return True
    uri = urlsplit(record.source_uri)
    return (uri.hostname or "").lower() in {"steamcommunity.com", "www.steamcommunity.com"} and bool(
        re.match(r"/(?:profiles|id)/", uri.path, re.IGNORECASE))


def _ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def _review_topic(record_id, topics, records):
    candidates = []
    for topic in topics:
        if record_id not in topic.member_record_ids:
            continue
        scoped = topic.model_copy(update={"member_record_ids": [record_id]})
        spans = build_member_spans(scoped, records).get(record_id, [])
        candidates.append((-max(map(len, spans), default=0), topic.theme_id, topic))
    return min(candidates, key=lambda row: row[:2])[2] if candidates else None


def _periods(records, ids, negatives, kind):
    periods = {}
    for rid in ids:
        day = _day(records[rid])
        start = (day if kind == "day" else day - timedelta(days=day.weekday()) if kind == "week"
                 else day.replace(day=1))
        periods.setdefault(start, set()).add(rid)
    return [(start, members, len(members & negatives)) for start, members in sorted(periods.items())]


def _break_period(records, ids, negatives, window):
    share = len(negatives) / len(ids) if ids else 0
    def excess(period):
        return period[2] - share * len(period[1])
    def peak(kind):
        return min(_periods(records, ids, negatives, kind), key=lambda p: (-excess(p), p[0]), default=None)
    day, week = peak("day"), peak("week")
    if day is None:
        return "day", None, share
    own_week = next(p for p in _periods(records, ids, negatives, "week") if day[0] - timedelta(
        days=day[0].weekday()) == p[0])
    if excess(day) >= 0.5 * excess(own_week):
        return "day", day, share
    if window.days >= 180:
        week_peak_day = min(_periods(records, week[1], negatives, "day"),
                           key=lambda p: (-excess(p), p[0]))[0]
        own_month = next(p for p in _periods(records, ids, negatives, "month")
                         if p[0] == week_peak_day.replace(day=1))
        if excess(week) < 0.5 * excess(own_month):
            return "month", peak("month"), share
    return "week", week, share


def compute_cards(records, metadata, topics, embeddings, run_ids, window):
    """Pure count/calendar rules; never consume temporal states or model outputs beyond labels."""
    ids = {rid for rid, record in records.items() if is_countable(record)}
    classes = {rid: polarity(records[rid].source_type, metadata.get(rid, {})) for rid in ids}
    negatives = {rid for rid in ids if classes[rid] == "negative"}
    positives = {rid for rid in ids if classes[rid] == "positive"}
    rated = any(value != "unrated" for value in classes.values())
    members = {t.theme_id: set(t.member_record_ids) & ids for t in topics}
    day_counts = Counter(_day(records[rid]) for rid in ids)
    busiest = min(day_counts, key=lambda d: (-day_counts[d], d)) if day_counts else None
    # One deck never repeats a review or a topic. C2 to C7 take only what the shown cards
    # before them left; C1's sample quotes are picked last, around all of theirs.
    used_reviews, used_topics, cards = set(), set(), []

    def show(card):
        if not card.withheld:
            used_reviews.update(c.record_id for c in card.quotes)
            if card.topic_id:
                used_topics.add(card.topic_id)
        cards.append(card)

    def unused():
        return [t for t in topics if t.theme_id not in used_topics]

    for cid, title, selected in (("C2", "Your users' top complaint", negatives),
                                 ("C3", "Most loved", positives)):
        topic = min(unused(), key=lambda t: (-len(members[t.theme_id] & selected), t.theme_id), default=None)
        scope = members[topic.theme_id] & selected if topic else set()
        withheld = ("Unrated source" if not rated else
                    (TAKEN if topics else "No VERIFIED topic") if topic is None else
                    "Fewer than 10 negative members" if cid == "C2" and len(scope) < MIN_NEGATIVES else
                    "No positive members" if cid == "C3" and not scope else None)
        numbers = {"members": len(scope), "all_polarity_reviews": len(selected),
                   "share_of_all_polarity": _ratio(len(scope), len(selected)),
                   "topic_reviews": len(members[topic.theme_id]) if topic else 0,
                   "topic_negative_share": _ratio(len(members[topic.theme_id] & negatives),
                                                  len(members[topic.theme_id])) if topic else None}
        show(_card(cid, title, "most_negative_members" if cid == "C2" else "most_positive_members",
                   window, scope, numbers, records, topic=topic, embeddings=embeddings,
                   withheld=withheld, exclude=used_reviews,
                   parameters={"min_records": MIN_NEGATIVES if cid == "C2" else 1,
                               "eligible_verdict": "VERIFIED"}))
    kind, period, share = _break_period(records, ids, negatives, window)
    period_ids = period[1] if period else set()
    period_negative = period_ids & negatives
    excess = len(period_negative) - share * len(period_ids)
    period_share = _ratio(len(period_negative), len(period_ids))
    driver = min(unused(), key=lambda t: (-(len(members[t.theme_id] & period_negative)
                 - len(members[t.theme_id] & negatives) / max(len(ids), 1) * len(period_ids)), t.theme_id), default=None)
    scope = members[driver.theme_id] & period_negative if driver else set()
    versions = Counter(metadata.get(rid, {}).get("app_version") for rid in period_negative
                       if metadata.get(rid, {}).get("app_version"))
    version = min(versions, key=lambda v: (-versions[v], v)) if versions else None
    nominal_start = period[0] if period else None
    nominal_end = (nominal_start if kind == "day" else nominal_start + timedelta(days=6) if kind == "week"
                   else (nominal_start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
                   ) if period else None
    withheld = ("Unrated source" if not rated else
                "Nothing broke this window: no negative reviews above the usual rate" if excess < MIN_EXCESS else "Nothing broke this window: negative share not above baseline"
                if period_share <= MIN_NEGATIVE_LIFT * share else
                (TAKEN if topics else "No VERIFIED driver topic") if driver is None else None)
    show(_card("C4", "Nothing broke this window" if withheld and rated else
               f"The {kind} everything broke", "excess_negatives", window, scope, {
        "period_kind": kind, "period_start": str(max(nominal_start, window.start)) if period else None,
        "period_end": str(min(nominal_end, window.end)) if period else None,
        "reviews": len(period_ids), "negative": len(period_negative), "negative_share": period_share,
        "window_negative_share": share, "excess_negative": excess,
        "negative_share_lift": _ratio(period_share, share) if period_share is not None else None,
        "driver_negative": len(scope),
        "driver_excess": (len(scope) - len(members[driver.theme_id] & negatives) / max(len(ids), 1)
                          * len(period_ids)) if driver else None,
        "app_version": version, "app_version_negative": versions.get(version, 0),
    }, records, topic=driver, embeddings=embeddings, withheld=withheld, exclude=used_reviews,
        parameters={"min_excess": MIN_EXCESS, "min_negative_share_lift": MIN_NEGATIVE_LIFT,
                    "dominant_excess_share": 0.5, "month_min_window_days": 180, "timezone": "UTC"}))
    candidates = sorted(rid for rid in negatives & set(run_ids)
                        if any(rid in values for values in members.values()) and not private_review(records[rid]))
    for cid, title, field in (("C5", "Most dramatic review", "helpful_votes"),
                              ("C6", "The longest goodbye", "playtime_hours")):
        available = sorted((rid for rid in candidates if metadata.get(rid, {}).get(field) is not None
                            and (cid != "C6" or records[rid].source_type == "steam")
                            and rid not in used_reviews),
                           key=lambda rid: (-metadata[rid][field], -len(records[rid].content_raw), rid))
        # The top review whose topic no earlier card has shown.
        rid, topic, pool = None, None, unused()
        for candidate in available:
            topic = _review_topic(candidate, pool, records)
            if topic:
                rid = candidate
                break
        steam = any(records[rid].source_type == "steam" for rid in ids)
        withheld = ("Not Steam" if cid == "C6" and not steam else "Unrated source" if not rated else
                    TAKEN if rid is None and available else
                    "No eligible negative review with helpful votes" if cid == "C5" and
                    (rid is None or metadata[rid][field] < 1) else
                    "No eligible negative review with known playtime" if rid is None else None)
        show(_card(cid, title, "most_helpful_negative_review" if cid == "C5" else
                   "most_played_negative_review", window, {rid} if rid else set(),
                   {field: metadata[rid][field] if rid else None}, records, topic=topic,
                   embeddings=embeddings, withheld=withheld, longest=True,
                   parameters={"min_votes": 1 if cid == "C5" else None,
                               "privacy_filter": "email, phone, URL, @handle, Steam profile URI",
                               "ties": "longer raw review, then record ID"}))
    third = window.days // 3
    first_ids = {rid for rid in ids if third and _day(records[rid]) < window.start + timedelta(days=third)}
    last_ids = {rid for rid in ids if third and _day(records[rid]) > window.end - timedelta(days=third)}
    risers = []
    for topic in unused():
        first, last = len(members[topic.theme_id] & first_ids), len(members[topic.theme_id] & last_ids)
        if last < MIN_RISER_RECORDS or not first_ids or not last_ids:
            continue
        before, after = first / len(first_ids), last / len(last_ids)
        growth = after / before if before else None
        risers.append((-(growth if growth is not None else float("inf")), -(after - before),
                       topic.theme_id, topic, first, last, before, after, growth))
    best = min(risers, key=lambda r: r[:3]) if risers else None
    topic = best[3] if best else None
    scope = members[topic.theme_id] & last_ids if topic else set()
    numbers = {"first_reviews": len(first_ids), "last_reviews": len(last_ids), "third_days": third,
               "first_members": best[4] if best else None, "last_members": best[5] if best else None,
               "first_share": best[6] if best else None, "last_share": best[7] if best else None,
               "growth_ratio": best[8] if best else None, "baseline_zero": bool(best and best[6] == 0)}
    withheld = (TAKEN if topics and not unused() else
                "No VERIFIED topic with 20 last-third reviews and traffic in both thirds" if not best else
                "No topic grew from the first third to the last" if best[8] is not None and best[8] <= MIN_GROWTH else None)
    show(_card("C7", "Fastest riser", "last_to_first_third_share_growth", window, scope, numbers,
               records, topic=topic, embeddings=embeddings, withheld=withheld, exclude=used_reviews,
               parameters={"min_last_third_records": MIN_RISER_RECORDS, "min_growth": MIN_GROWTH,
                           "thirds": "equal calendar-day outer thirds; remainder in middle"}))
    cards.append(_card("C8", "A note from your users", "fixed_question_verified_rehearsal", window,
                       [], {}, records, parameters={"question": FIXED_QUESTION},
                       withheld="Filled at serve time from a VERIFIED rehearsal of the fixed question"))
    # One quote from each of the three largest topics that still have an unused one.
    citations, spans, quote_topics = [], {}, {}
    for topic in sorted(topics, key=lambda t: (-len(members[t.theme_id]), t.theme_id)):
        if len(citations) == 3:
            break
        topic_spans = build_member_spans(topic, records)
        for rid, values in topic_spans.items():
            spans.setdefault(rid, []).extend(values)
        first = next((c for c in _passing(topic, records, ids, topic_spans, used_reviews)
                      if c.record_id not in quote_topics), None)
        if first:
            citations.append(first)
            quote_topics[first.record_id] = topic.theme_id
    cards.insert(0, _card("C1", "Your feedback in numbers", "countable_feedback", window, ids, {
        "reviews": len(ids), "negative": len(negatives), "positive": len(positives),
        "neutral": sum(value == "neutral" for value in classes.values()),
        "unrated": sum(value == "unrated" for value in classes.values()),
        "negative_share": _ratio(len(negatives), len(ids)), "positive_share": _ratio(len(positives), len(ids)),
        "busiest_day": str(busiest) if busiest else None, "busiest_day_reviews": day_counts.get(busiest, 0),
        "window_days": window.days,
    }, records, quotes=citations, spans=spans, quote_topics=quote_topics,
        parameters={"polarity": "app_store: <=2 negative, >=4 positive, 3 neutral; steam: voted_up"}))
    return cards


def build_unwrapped(directory: str | Path, *, review_meta_path: str | Path | None = None) -> Unwrapped:
    """Build without writing. An explicit sidecar path supports read-only input datasets."""
    directory = Path(directory)
    pins = input_pins(directory, review_meta_path=review_meta_path)
    records, metadata, _, topics, run, embeddings, _, fallbacks = _load(directory, review_meta_path)
    window = observed_window(records)
    cards = compute_cards(records, metadata, topics, embeddings, run["records"], window)
    fallbacks.append("FALLBACK: unwrapped C8: filled at serve time from a VERIFIED rehearsal of the fixed question")
    if pins != input_pins(directory, review_meta_path=review_meta_path):
        raise ValueError("Unwrapped inputs changed during build; discard and rebuild")
    return Unwrapped(dataset=run["dataset"], window=window, cards=cards,
                     inputs_sha256=pins, fallbacks=fallbacks)


def build_fragment_pool(directory: str | Path) -> FragmentPool:
    directory = Path(directory)
    pins = input_pins(directory)
    records, _, themes, _, run, _, rows, fallbacks = _load(directory, None)
    index = {}
    for tid, theme in sorted(themes.items()):
        if (not theme.label or not theme.verification or theme.verification.verdict not in
                {Verdict.VERIFIED, Verdict.PARTIAL} or not theme.verification.passed):
            continue
        spans = build_member_spans(theme, records)
        members = set(theme.member_block_ids)
        entries = {}
        for rid in sorted(set(theme.member_record_ids)):
            if rid not in records or rid not in run["records"]:
                continue
            record = records[rid]
            bids = [b.block_id for b in sorted(record.blocks, key=lambda b: (b.char_start, b.block_id))
                    if b.block_id in members and b.block_id in rows and block_raw_span(record, b) is not None]
            by_id = {b.block_id: b for b in record.blocks}
            entries[rid] = FragmentRecord(member_spans=spans.get(rid, []),
                                           timestamp_source=record.timestamp_source, date=_day(record),
                                           block_rows=[rows[bid] for bid in bids], block_ids=bids,
                                           block_spans=[block_raw_span(record, by_id[bid]) for bid in bids])
        index[tid] = FragmentTheme(parent_theme_id=theme.parent_theme_id,
                                   verification=theme.verification, records=entries)
    if pins != input_pins(directory):
        raise ValueError("Fragment inputs changed during build; discard and rebuild")
    return FragmentPool(dataset=run["dataset"], embedding_sha256=pins["embedding_sha256"],
                        themes_sha256=pins["themes.jsonl"], run_sha256=pins["run.json"],
                        inputs_sha256=pins, themes=index, fallbacks=fallbacks)


def _write(artifact, path):
    payload = (json.dumps(artifact.model_dump(mode="json"), sort_keys=True, ensure_ascii=False,
                          allow_nan=False) + "\n").encode("utf-8")
    write_bytes_atomic(path, lambda stream: stream.write(payload))


def write_unwrapped(artifact: Unwrapped, path: str | Path) -> None:
    _write(artifact, path)


def write_fragment_pool(pool: FragmentPool, path: str | Path) -> None:
    _write(pool, path)


def load_unwrapped(path: str | Path, directory: str | Path, *,
                   review_meta_path: str | Path | None = None) -> tuple[Unwrapped | None, list[str]]:
    """Startup seam for A6: caller appends fallbacks to meta and serves 404 on None."""
    try:
        artifact = Unwrapped.model_validate_json(Path(path).read_text(encoding="utf-8"))
        if artifact.inputs_sha256 != input_pins(directory, review_meta_path=review_meta_path):
            return None, ["FALLBACK: unwrapped: stale input pin; artifact dropped, rebuild Unwrapped"]
    except (OSError, ValueError, KeyError, TypeError):
        return None, ["FALLBACK: unwrapped: missing or invalid artifact/input; artifact dropped"]
    return artifact, []


def load_fragment_pool(path: str | Path, directory: str | Path, *,
                       allow_embedding_fallback: bool = False) -> tuple[FragmentPool | None, list[str]]:
    try:
        pool = FragmentPool.model_validate_json(Path(path).read_text(encoding="utf-8"))
        pins = input_pins(directory)
        optional = {"block_embeddings.npy", "block_ids.txt", "embed_stats.json"} if allow_embedding_fallback else set()
        content_pins = {k: v for k, v in pins.items() if k not in optional}
        saved_pins = {k: v for k, v in pool.inputs_sha256.items() if k not in optional}
        if (saved_pins != content_pins or pool.embedding_sha256 != pins["embedding_sha256"]
                or pool.themes_sha256 != pins["themes.jsonl"] or pool.run_sha256 != pins["run.json"]):
            return None, ["FALLBACK: fragments: stale input pin; pool dropped, rebuild fragments"]
    except (OSError, ValueError, KeyError, TypeError):
        return None, ["FALLBACK: fragments: missing or invalid artifact/input; pool dropped"]
    if any(pool.inputs_sha256.get(k) != pins.get(k) for k in optional):
        return pool, ["FALLBACK: fragments: embedding files changed; member spans retained, recheck ranking"]
    return pool, []
