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


def run_stage(dataset: str, settings: Settings | None = None, *, on_fragments=None) -> dict:
    """Publish metadata, fragments, then the recap using the existing deterministic writers.

    Metadata must succeed before either pinned artifact is built. A failed optional
    artifact does not prevent the other one or the already-published report serving.
    This stage never reads a rehearsal cache, loads a model or rewrites run.json.
    on_fragments() runs once fragments.json is published, before the recap is built.
    """
    directory = processed_dir(dataset)
    written, fallbacks = [], []

    def fallback(message):
        if message not in fallbacks:
            fallbacks.append(message)
            what, detail = message.removeprefix("FALLBACK: ").split(": ", 1)
            log_fallback(logger, what, detail)

    # fragments.json comes before unwrapped.json (they share no output), so a caller's
    # rehearsal can start from it while the cards are built (PLAN-020 D6).
    for name, build, write in (
        ("review_meta.json", build_review_meta, write_review_meta),
        ("fragments.json", build_fragment_pool, write_fragment_pool),
        ("unwrapped.json", build_unwrapped, write_unwrapped),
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
        if name == "fragments.json" and on_fragments is not None:
            on_fragments()
    return {"written": written, "fallbacks": fallbacks}
