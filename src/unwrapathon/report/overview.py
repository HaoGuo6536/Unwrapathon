"""A bounded, model-free review dashboard over one immutable loaded dataset."""

import json
import math
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from unwrapathon.contracts import EvidenceRecord
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.io import read_jsonl
from unwrapathon.paths import cache_dir
from unwrapathon.report.review_meta import polarity
from unwrapathon.report.run_artifact import RunArtifact
from unwrapathon.report.source_links import load_source_links, review_source_uri

SENTIMENTS = ("positive", "neutral", "negative", "unrated")
_WORD = re.compile(r"[^\W\d_]+(?:['’][^\W\d_]+)?", re.UNICODE)
_STOP_WORDS = frozenset("""
a about above after again against all am an and any are aren't as at be because been before
being below between both but by can can't cannot could couldn't did didn't do does doesn't
doing don't down during each few for from further had hadn't has hasn't have haven't having
he he'd he'll he's her here here's hers herself him himself his how how's i i'd i'll i'm i've
if in into is isn't it it's its itself just me more most mustn't my myself no nor not of off
on once only or other ought our ours ourselves out over own same shan't she she'd she'll
she's should shouldn't so some such than that that's the their theirs them themselves then
there there's these they they'd they'll they're they've this those through to too under
until up very was wasn't we we'd we'll we're we've were weren't what what's when when's
where where's which while who who's whom why why's with won't would wouldn't you you'd
you'll you're you've your yours yourself yourselves also really even still much get got
one like game games play played playing good great review reviews
will ever every any anything something everything nothing thing things lot lots way ways make
makes made want wants need needs know think see use used using say said well back now
many always since though yet actually literally definitely pretty quite bit little keep
keeps try trying going gonna wanna please pls plz app apps time times overall
""".split())


# Everyday review words that say how someone felt, not what about (user brief, 2026-10-25):
# kept out of the top-keywords ranking so it surfaces what reviews are about (cybergrind,
# servers, chat), never out of the keyword filter. A fixed list: ranking costs no build time.
_EVERYDAY_WORDS = frozenset("""
fun love loved loves loving peak best better good great bad worse worst nice cool awesome
amazing amazingly incredible fantastic excellent perfect perfectly wonderful beautiful solid
decent okay fine masterpiece gem goat recommend recommended recommending worth enjoy enjoyed
enjoying enjoyable favorite favourite liked likes hate hated terrible awful horrible trash
garbage boring addictive addicting cute lol lmao wow omg yes yeah thanks thank super
absolutely totally highly honestly truly simply kinda stuff everyone anyone someone people
guys man bro dude hours hour minutes years year days day first last long big new old right
sure buy bought fuck fucking shit damn ass hell crap
""".split())


def _title_words(title):
    """The product's own name never ranks as a keyword: every review of Minecraft says it."""
    return frozenset(_WORD.findall(title.casefold())) if isinstance(title, str) else frozenset()


def _object(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _words(text):
    return frozenset(word for word in _WORD.findall(text.casefold())
                     if 3 <= len(word) <= 28 and word not in _STOP_WORDS)


def _date(timestamp):
    if not math.isfinite(timestamp):
        raise ValueError("Review timestamp must be finite")
    return datetime.fromtimestamp(timestamp, UTC).date()


def _stars(value):
    return value if type(value) is int and 1 <= value <= 5 else None


class OverviewSnapshot:
    """Read local artifacts once; requests never load files, models, or networks."""

    def __init__(self, run: RunArtifact, directory: Path):
        self.source_links = load_source_links(directory, shared_directory=cache_dir("steam-review-links"))
        source_records = run.records
        coverage = "theme_members_only"
        coverage_note = "Only reviews attached to this run's themes are available; duplicate exclusion is unavailable."
        excluded = None
        stage_valid = False
        stage_path = directory / "records.jsonl"
        try:
            retained = read_jsonl(stage_path, EvidenceRecord)
            stage = {record.record_id: record for record in retained}
            if len(stage) != len(retained) or not run.records.keys() <= stage.keys():
                raise ValueError("Review index differs from the run")
            if run.meta.counts.records is not None and len(stage) != run.meta.counts.records:
                raise ValueError("Retained review count differs from the run")
            for rid, record in run.records.items():
                if any(getattr(stage[rid], field) != getattr(record, field)
                       for field in ("source_type", "source_uri", "content_raw", "timestamp_source")):
                    raise ValueError("Retained review differs from the run")
            if any(record.source_type != run.source_type for record in retained):
                raise ValueError("Retained review source differs from the run")
            source_records = {rid: record for rid, record in stage.items() if is_countable(record)}
            excluded = len(stage) - len(source_records)
            coverage = "all_retained"
            coverage_note = None
            stage_valid = True
        except (OSError, ValueError, TypeError):
            # Legacy standalone run.json files remain readable, but never imply full coverage.
            pass

        # Sidecar IDs belong to the loaded records. A stale records sidecar cannot
        # lend ratings to a fallback run; a standalone run may use its direct IDs.
        metadata_allowed = stage_valid or not stage_path.exists()
        metadata = _object(directory / "review_meta.json") if metadata_allowed else {}
        ratings = _object(directory / "ratings.json") if metadata_allowed else {}
        self.rows = []
        self.tokens = {}
        self.search_text = {}
        invalid_dates = 0
        for rid, record in source_records.items():
            try:
                _date(record.timestamp_source)
            except (ValueError, OverflowError, OSError):
                invalid_dates += 1
                continue
            values = metadata.get(rid, {})
            values = values if isinstance(values, dict) else {}
            stars = (_stars(values.get("stars", ratings.get(rid)))
                     if record.source_type == "app_store" else None)
            recommended = values.get("recommended") if record.source_type == "steam" else None
            recommended = recommended if type(recommended) is bool else None
            helpful = values.get("helpful_votes")
            helpful = helpful if type(helpful) is int and helpful >= 0 else None
            version = values.get("app_version") if record.source_type == "app_store" else None
            version = version if isinstance(version, str) and version.strip() else None
            playtime = values.get("playtime_hours") if record.source_type == "steam" else None
            playtime = (playtime if type(playtime) in (int, float) and math.isfinite(playtime)
                        and playtime >= 0 else None)
            self.rows.append({
                "record_id": rid, "source_type": record.source_type.value,
                "source_uri": review_source_uri(rid, record, self.source_links), "content_raw": record.content_raw,
                "timestamp_source": record.timestamp_source,
                "sentiment": polarity(record.source_type, {"stars": stars, "recommended": recommended}),
                "stars": stars, "recommended": recommended, "helpful_votes": helpful,
                "app_version": version, "playtime_hours": playtime,
            })
            self.tokens[rid] = _words(record.content_raw)
            self.search_text[rid] = record.content_raw.casefold()

        if invalid_dates:
            coverage_note = (coverage_note + " " if coverage_note else "") + f"{invalid_dates} reviews with invalid dates are excluded."
            excluded = excluded + invalid_dates if excluded is not None else None

        self.rows.sort(key=lambda row: (-row["timestamp_source"], row["record_id"]))
        days = [_date(row["timestamp_source"]) for row in self.rows]
        window = {"start": str(min(days)) if days else None, "end": str(max(days)) if days else None,
                  "days": (max(days) - min(days)).days + 1 if days else 0}
        counts = Counter(row["sentiment"] for row in self.rows)
        daily = {}
        if days:
            for offset in range(6, -1, -1):
                day = str(max(days) - timedelta(days=offset))
                daily[day] = {"date": day, "count": 0, **dict.fromkeys(SENTIMENTS, 0)}
            for row in self.rows:
                day = str(_date(row["timestamp_source"]))
                if day in daily:
                    daily[day]["count"] += 1
                    daily[day][row["sentiment"]] += 1
        display = _object(directory / "display.json")
        title = display.get("title")
        # Ranking only: the keyword filter still matches a review that names the product.
        named = _title_words(title) | _title_words(run.dataset.replace("_", " ")) | _EVERYDAY_WORDS
        keyword_counts = Counter(word for row in self.rows for word in self.tokens[row["record_id"]]
                                 if word not in named)
        self.summary = {
            "dataset": run.dataset, "source_type": run.source_type.value,
            "product": {"title": title if isinstance(title, str) and title.strip() else run.dataset,
                        "source_type": run.source_type.value,
                        "source_uri": self.rows[0]["source_uri"] if self.rows else None},
            "total_reviews": len(self.rows), "excluded_records": excluded,
            "coverage": coverage, "coverage_note": coverage_note, "window": window,
            "sentiment": {key: counts[key] for key in SENTIMENTS}, "activity": list(daily.values()),
            "keywords": [{"keyword": word, "count": count} for word, count in
                         sorted(keyword_counts.items(), key=lambda pair: (-pair[1], pair[0]))[:8]],
            "capabilities": {"ratings": any(row["stars"] is not None for row in self.rows),
                             "helpful_votes": any(row["helpful_votes"] is not None for row in self.rows)},
        }

    def query(self, *, sentiment="all", rating="all", keyword="", q="", sort="newest", offset=0, limit=6):
        keyword, q = keyword.strip().casefold(), q.strip().casefold()
        rows = [row for row in self.rows
                if (sentiment == "all" or row["sentiment"] == sentiment)
                and (rating == "all" or row["stars"] == int(rating))
                and (not keyword or keyword in self.tokens[row["record_id"]])
                and (not q or q in self.search_text[row["record_id"]])]
        if sort == "oldest":
            rows.sort(key=lambda row: (row["timestamp_source"], row["record_id"]))
        elif sort == "helpful":
            rows.sort(key=lambda row: (-(row["helpful_votes"] if row["helpful_votes"] is not None else -1),
                                       -row["timestamp_source"], row["record_id"]))
        return {**self.summary, "reviews": rows[offset:offset + limit], "matched_reviews": len(rows),
                "offset": offset, "limit": limit}
