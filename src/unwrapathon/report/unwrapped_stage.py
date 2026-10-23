"""Optional, model-free recap sidecars after report; unavailable inputs fail soft."""

from unwrapathon.config import Settings
from unwrapathon.log import get_logger, log_fallback
from unwrapathon.paths import processed_dir
from unwrapathon.report.review_meta import build_review_meta, write_review_meta
from unwrapathon.report.unwrapped import (
    build_fragment_pool,
    build_unwrapped,
    write_fragment_pool,
    write_unwrapped,
)

logger = get_logger(__name__)


def run_stage(dataset: str, settings: Settings | None = None) -> dict:
    """Publish metadata, recap, then fragments using the existing deterministic writers.

    Metadata must succeed before either pinned artifact is built. A failed optional
    artifact does not prevent the other one or the already-published report serving.
    This stage never reads a rehearsal cache, loads a model or rewrites run.json.
    """
    directory = processed_dir(dataset)
    written, fallbacks = [], []

    def fallback(message):
        if message not in fallbacks:
            fallbacks.append(message)
            what, detail = message.removeprefix("FALLBACK: ").split(": ", 1)
            log_fallback(logger, what, detail)

    for name, build, write in (
        ("review_meta.json", build_review_meta, write_review_meta),
        ("unwrapped.json", build_unwrapped, write_unwrapped),
        ("fragments.json", build_fragment_pool, write_fragment_pool),
    ):
        try:
            artifact = build(directory)
            write(artifact, directory / name)
        except (OSError, ValueError, KeyError, TypeError, IndexError, EOFError) as exc:
            fallback(f"FALLBACK: unwrapped {name}: unavailable input or output ({type(exc).__name__}); not rebuilt")
            if name == "review_meta.json":
                break  # Do not pin old metadata after the source join failed.
            continue
        written.append(name)
        for message in getattr(artifact, "fallbacks", []):
            fallback(message)
    return {"written": written, "fallbacks": fallbacks}
