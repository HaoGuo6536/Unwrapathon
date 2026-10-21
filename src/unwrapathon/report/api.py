"""Read-only FastAPI endpoints over a single validated in-memory snapshot."""

from pathlib import Path

from fastapi import FastAPI, HTTPException

from unwrapathon.report.run_artifact import RunArtifact


def create_app(run_path: Path) -> FastAPI:
    run = RunArtifact.model_validate_json(Path(run_path).read_text(encoding="utf-8"))
    app = FastAPI(title="Attributable Theme Tracker")
    payload = run.model_dump(mode="json")
    meta = payload["meta"]
    full = {theme["theme_id"]: theme for theme in payload["themes"]}
    summaries = {}
    for key, theme in full.items():
        summary = {k: v for k, v in theme.items()
                   if k not in {"centroid", "member_block_ids", "label_attempts"}}
        if theme["state"] is not None:
            summary["state"] = {k: v for k, v in theme["state"].items() if k not in {"n", "x", "a", "e"}}
        summaries[key] = summary
    roots = [theme for theme in run.themes if theme.parent_theme_id is None]
    # rank_score is a softmax value (never negative); missing scores sort as zero.
    ranked = sorted(roots, key=lambda t: (-(t.state.rank_score or 0) if t.state else 0, t.theme_id))
    by_emergence = sorted(roots,
                          key=lambda t: (-t.state.emerging_score if t.state else 0, t.theme_id))
    app.state.run = run

    @app.get("/themes")
    def themes():
        return {"meta": meta, "themes": [summaries[t.theme_id] for t in ranked]}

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
    def ask():
        raise HTTPException(501, "not implemented until PLAN-010")

    return app
