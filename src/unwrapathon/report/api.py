"""Read endpoints and verified Q&A over a validated in-memory snapshot."""

import math
from collections import Counter
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from unwrapathon.config import Settings
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.report import ransom
from unwrapathon.report.ask import (
    NO_EVIDENCE,
    answer_question,
    is_cacheable,
    load_ask_cache,
    normalise_question,
    still_valid,
)
from unwrapathon.report.overview import OverviewSnapshot
from unwrapathon.report.product_icon import install_product_icon
from unwrapathon.report.run_artifact import RunArtifact
from unwrapathon.report.source_links import review_source_uri
from unwrapathon.report.unwrapped import load_fragment_pool, load_unwrapped

logger = get_logger(__name__)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)

    @field_validator("question")
    @classmethod
    def nonempty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be empty")
        return value


def create_app(run_path: Path, *, embedder=None, client=None, ask_cache_path=None,
               settings=None, ransom_cache_path=None, offline=True) -> FastAPI:
    run = RunArtifact.model_validate_json(Path(run_path).read_text(encoding="utf-8"))
    loaded = load_ask_cache(ask_cache_path if ask_cache_path is not None
                            else Path(run_path).parent / "ask_cache.json")
    # Serve only rehearsals that still hold for this run: no provider failures, and
    # every theme, evidence record and verdict unchanged since prerun_ask.py.
    raw_texts = {rid: r.content_raw for rid, r in run.records.items()}
    cache = {q: a for q, a in loaded.items() if is_cacheable(a) and still_valid(a, run, raw_texts)}
    if len(cache) < len(loaded):
        log_fallback(logger, "ask cache", f"dropped {len(loaded) - len(cache)} rehearsed answers "
                     "that failed or no longer match this run")
    app = FastAPI(title="Attributable Theme Tracker")
    payload = run.model_dump(mode="json")
    meta = {**payload["meta"], "dataset": run.dataset}
    directory = Path(run_path).parent
    overview = OverviewSnapshot(run, directory)
    install_product_icon(app, run, offline=offline)
    # The Overview's per-review polarity, so a single record can say whether it was a good review.
    sentiments = {row["record_id"]: row["sentiment"] for row in overview.rows}
    unwrapped, unwrapped_fallbacks = load_unwrapped(directory / "unwrapped.json", directory)
    fragment_pool, fragment_fallbacks = load_fragment_pool(
        directory / "fragments.json", directory, allow_embedding_fallback=True)
    matrix, embedding_fallbacks = (ransom.load_block_embeddings(directory, run, fragment_pool)
                                   if fragment_pool is not None else (None, []))
    ransom_cache, cache_fallbacks = ransom.validated_cache(
        ransom_cache_path if ransom_cache_path is not None else directory / "ransom_cache.json",
        run, fragment_pool, matrix)
    unwrapped = ransom.compose_c8(unwrapped, ransom_cache)
    meta["fallbacks"] = [*meta["fallbacks"], *unwrapped_fallbacks, *fragment_fallbacks,
                         *embedding_fallbacks, *cache_fallbacks]
    full = {theme["theme_id"]: theme for theme in payload["themes"]}
    summaries = {}
    for key, theme in full.items():
        summary = {k: v for k, v in theme.items()
                   if k not in {"centroid", "member_block_ids", "label_attempts"}}
        if theme["state"] is not None:
            # n and x stay so list cards can show the observed daily share beside s.
            summary["state"] = {k: v for k, v in theme["state"].items() if k not in {"a", "e"}}
        summaries[key] = summary
    roots = [theme for theme in run.themes if theme.parent_theme_id is None]
    # rank_score is a softmax value (never negative); missing scores sort as zero.
    ranked = sorted(roots, key=lambda t: (-(t.state.rank_score or 0) if t.state else 0, t.theme_id))
    by_emergence = sorted(roots,
                          key=lambda t: (-t.state.emerging_score if t.state else 0, t.theme_id))
    topics_by_id = {topic["topic_id"]: topic for topic in payload["topics"]}
    # Each topic's reviews by the Overview's per-review polarity (stars, or a Steam
    # recommendation), over the union of its themes' members, as Unwrapped's C2/C3 count
    # them. The Topics page colours a topic's charts by its majority.
    members_by_theme = {theme.theme_id: theme.member_record_ids for theme in run.themes}
    for topic in run.topics:
        members = set().union(*(members_by_theme.get(tid, ()) for tid in topic.theme_ids))
        counts = Counter(sentiments.get(rid, "unrated") for rid in members)
        topics_by_id[topic.topic_id]["sentiment"] = {
            key: counts.get(key, 0) for key in ("positive", "neutral", "negative", "unrated")}
    rank_by_id = {theme.theme_id: (theme.state.rank_score or 0) if theme.state else 0 for theme in roots}

    # Topics rank by how many reviews support them (user brief, 2026-10-25), the same count
    # each topic card shows (its daily counts, else its bucket counts, else its members);
    # the temporal rank score only breaks ties.
    def supporting_reviews(topic):
        if topic.state is not None and topic.state.n:
            return sum(value for value in topic.state.n if math.isfinite(value))
        if topic.bucket_counts:
            return sum(topic.bucket_counts.values())
        return len(set().union(*(members_by_theme.get(tid, ()) for tid in topic.theme_ids)))

    ranked_topics = sorted(run.topics, key=lambda topic: (
        -supporting_reviews(topic),
        -((topic.state.rank_score or 0) if topic.state is not None
          else max((rank_by_id[tid] for tid in topic.theme_ids), default=0)), topic.topic_id))
    app.state.run = run
    app.state.ask_embedder = embedder
    app.state.ask_client = client
    app.state.ask_model_loading = False
    app.state.ask_settings = settings if settings is not None else Settings()
    app.state.ransom_embedder = None

    @app.get("/unwrapped")
    def unwrapped_snapshot():
        if unwrapped is None:
            raise HTTPException(404, "Unwrapped unavailable; use Topics or rebuild Unwrapped")
        return unwrapped

    class RansomRequest(AskRequest):
        mode: Literal["live", "lucky_dip"] = "live"

    @app.post("/ransom")
    def ransom_note(request: RansomRequest):
        lucky = request.mode == "lucky_dip"
        cached = ransom_cache.get(normalise_question(request.question))
        if not lucky and cached is not None:
            return cached.model_copy(update={"source": "cache"})
        if not lucky and app.state.ask_client is None:
            return JSONResponse({"error": "live questions need the network; try a rehearsed question"},
                                status_code=503)
        question_embedder = app.state.ask_embedder or app.state.ransom_embedder
        if question_embedder is None and app.state.ask_model_loading:
            return JSONResponse({"error": "question model still loading"}, status_code=503)
        if question_embedder is None and lucky:
            try:
                question_embedder = ransom.load_local_embedder(run.meta.embedding_model)
                app.state.ransom_embedder = question_embedder
            except Exception:  # noqa: BLE001 -- no download or exception body on the offline path.
                return JSONResponse({"error": "lucky dip needs a cached question model; try a rehearsed question"},
                                    status_code=503)
        if question_embedder is None:
            return JSONResponse({"error": "live questions are disabled (no question model); "
                                          "try a rehearsed question"}, status_code=503)
        answer = ransom.answer_ransom(request.question, run, fragment_pool, matrix,
                                       question_embedder, app.state.ask_client, app.state.ask_settings,
                                       lucky_dip=lucky)
        if answer.error not in {None, ransom.NO_FRAGMENTS}:
            return JSONResponse({"error": answer.error}, status_code=503)
        return answer

    @app.get("/overview")
    def overview_snapshot(
        sentiment: Literal["all", "positive", "neutral", "negative", "unrated"] = "all",
        rating: Literal["all", "1", "2", "3", "4", "5"] = "all",
        keyword: str = "", q: str = "",
        sort: Literal["newest", "oldest", "helpful"] = "newest",
        offset: int = 0, limit: int = 6,
    ):
        if offset < 0 or not 1 <= limit <= 100 or len(q) > 500 or len(keyword) > 28:
            raise HTTPException(422, "Invalid review pagination or search")
        return overview.query(sentiment=sentiment, rating=rating, keyword=keyword, q=q,
                              sort=sort, offset=offset, limit=limit)

    @app.get("/themes")
    def themes():
        return {"meta": meta, "themes": [summaries[t.theme_id] for t in ranked]}

    @app.get("/topics")
    def topics():
        if not run.topics and roots:
            # Keep the existing React /themes fallback working for pre-group runs.
            raise HTTPException(404, "Topics unavailable; rerun the group and report stages")
        return {"meta": meta, "topics": [topics_by_id[topic.topic_id] for topic in ranked_topics]}

    @app.get("/topics/{topic_id}")
    def topic_detail(topic_id: str):
        if topic_id not in topics_by_id:
            raise HTTPException(404, "Unknown topic")
        return topics_by_id[topic_id]

    @app.get("/themes/{theme_id}")
    def theme_detail(theme_id: str):
        if theme_id not in full:
            raise HTTPException(404, "Unknown theme")
        theme = full[theme_id]
        return {**theme, "children": [summaries[cid] for cid in theme["child_theme_ids"]]}

    @app.get("/emerging")
    def emerging(all: bool = False):
        return {"meta": meta, "themes": [summaries[t.theme_id] for t in by_emergence
                                         if all or (t.state is not None and t.state.emerging)]}

    @app.get("/records/{record_id}")
    def record_detail(record_id: str):
        if record_id not in payload["records"]:
            raise HTTPException(404, "Unknown record")
        return {"record_id": record_id, **payload["records"][record_id],
                "source_uri": review_source_uri(record_id, run.records[record_id], overview.source_links),
                "sentiment": sentiments.get(record_id, "unrated")}

    @app.post("/ask")
    def ask(request: AskRequest):
        cached = cache.get(normalise_question(request.question))
        if cached is not None:
            return cached.model_copy(update={"source": "cache"})
        offline = JSONResponse({"error": "live questions need the network; try a rehearsed question"},
                               status_code=503)
        if app.state.ask_client is None:
            return offline
        if app.state.ask_model_loading:
            return JSONResponse({"error": "question model still loading"}, status_code=503)
        if app.state.ask_embedder is None:
            return JSONResponse({"error": "live questions are disabled (no question model); "
                                          "try a rehearsed question"}, status_code=503)
        answer = answer_question(request.question, run, app.state.ask_embedder,
                                 app.state.ask_client, app.state.ask_settings)
        if answer.error is not None and answer.error != NO_EVIDENCE:
            return JSONResponse({"error": answer.error}, status_code=503)
        return answer

    return app
