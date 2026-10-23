"""Read endpoints and verified Q&A over a validated in-memory snapshot."""

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from unwrapathon.config import Settings
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.report.ask import (
    NO_EVIDENCE,
    answer_question,
    is_cacheable,
    load_ask_cache,
    normalise_question,
    still_valid,
)
from unwrapathon.report.run_artifact import RunArtifact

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
               settings=None) -> FastAPI:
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
    rank_by_id = {theme.theme_id: (theme.state.rank_score or 0) if theme.state else 0 for theme in roots}
    ranked_topics = sorted(run.topics, key=lambda topic: (
        -((topic.state.rank_score or 0) if topic.state is not None
          else max((rank_by_id[tid] for tid in topic.theme_ids), default=0)), topic.topic_id))
    app.state.run = run
    app.state.ask_embedder = embedder
    app.state.ask_client = client
    app.state.ask_model_loading = False
    app.state.ask_settings = settings if settings is not None else Settings()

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
        return {"record_id": record_id, **payload["records"][record_id]}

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
