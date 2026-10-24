"""Report stage: atomically publish the merged, validated run artifact."""

from unwrapathon.config import Settings
from unwrapathon.paths import processed_dir
from unwrapathon.report.run_artifact import build_run, write_run


def run_stage(dataset: str, settings: Settings | None = None, *,
              timings: dict[str, float | None] | None = None) -> dict:
    """Write once using known timings, including the previous report duration, if any.

    The runner records this build/write's duration in pipeline_timings.json after
    publication; the next report can include it without rewriting run.json.
    """
    run = build_run(dataset, timings=timings, settings=settings)
    write_run(run, processed_dir(dataset) / "run.json")
    return {"themes": run.meta.counts.themes, "fallbacks": run.meta.fallbacks}
