"""Rehearse cut-out notes and preserve both attempts, including failed responses."""

import argparse
import json
from pathlib import Path

from unwrapathon.config import Settings, load_env
from unwrapathon.embed.model import Embedder
from unwrapathon.label.client import make_sync_client, resolve_provider
from unwrapathon.paths import processed_dir
from unwrapathon.report.ask import normalise_question
from unwrapathon.report.ransom import (
    is_cacheable,
    load_block_embeddings,
    load_ransom_cache,
    rehearse_question,
    save_ransom_cache,
)
from unwrapathon.report.run_artifact import RunArtifact
from unwrapathon.report.unwrapped import load_fragment_pool


def frozen_questions(path: Path, dataset: str) -> list[str]:
    """Use the frozen R2 wording unchanged; C8 is an explicit --question, not R2."""
    protocol = json.loads(path.read_text(encoding="utf-8"))
    return [row["question"] for row in protocol["datasets"][dataset]["questions"]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--question", action="append", default=[])
    parser.add_argument("--frozen-set", type=Path, help="E13 protocol JSON; selects this dataset's R2 questions")
    parser.add_argument("--run", type=Path)
    args = parser.parse_args(argv)
    if not args.question and args.frozen_set is None:
        parser.error("provide --question or --frozen-set")
    try:
        questions = (frozen_questions(args.frozen_set, args.dataset) if args.frozen_set else []) + args.question
    except (OSError, ValueError, TypeError, KeyError):
        parser.error("invalid frozen question set for this dataset")
    if not questions or any(not isinstance(q, str) or not q.strip() or len(q) > 500 for q in questions):
        parser.error("each question must contain 1–500 characters and not be blank")
    questions = list({normalise_question(q): q for q in questions}.values())
    target = args.run if args.run is not None else processed_dir(args.dataset) / "run.json"
    run = RunArtifact.model_validate_json(target.read_text(encoding="utf-8"))
    if run.dataset != args.dataset or run.meta.embedding_model is None:
        parser.error("run dataset/model does not match the rehearsal")
    cache_path = target.parent / "ransom_cache.json"
    try:
        cache = load_ransom_cache(cache_path, strict=True)
    except ValueError as exc:
        parser.error(str(exc))
    pool, fallbacks = load_fragment_pool(target.parent / "fragments.json", target.parent,
                                         allow_embedding_fallback=True)
    if pool is None:
        parser.error("fragment pool unavailable; rebuild before rehearsing")
    matrix, embedding_fallbacks = load_block_embeddings(target.parent, run, pool)
    for message in [*fallbacks, *embedding_fallbacks]:
        print(message)
    load_env()
    settings = Settings()
    embedder = Embedder(run.meta.embedding_model, fallback=None)
    embedder.load()
    client = make_sync_client(resolve_provider(settings), settings)
    failed = 0
    for question in questions:
        entry = rehearse_question(question, run, pool, matrix, embedder, client, settings)
        key = normalise_question(question)
        previous = cache.get(key)
        # A failed re-rehearsal never replaces a servable one; the audit file keeps both.
        if previous is None or is_cacheable(entry) or not is_cacheable(previous):
            cache[key] = entry
        save_ransom_cache(cache_path, cache)
        # Preserve earlier invocations too; every attempt is audit data, not a served answer.
        with (target.parent / "ransom_rehearsals.jsonl").open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(entry.model_dump_json() + "\n")
        failed += not is_cacheable(entry)
        answer = entry.answer
        print(f"{answer.verification.verdict.value}: {answer.error or 'FRAGMENTS'}; "
              f"attempts={len(entry.attempts)}; ranking={entry.ranking}; "
              f"latency_s={sum(a.latency_s for a in entry.attempts):.3f}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
