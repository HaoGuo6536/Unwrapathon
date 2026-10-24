"""Curate rehearsed verified answers without changing the run snapshot."""

import argparse
from pathlib import Path

from unwrapathon.config import Settings, load_env
from unwrapathon.embed.model import Embedder
from unwrapathon.label.client import make_sync_client, resolve_provider
from unwrapathon.paths import processed_dir
from unwrapathon.report.ask import (
    answer_question,
    is_cacheable,
    load_ask_cache,
    normalise_question,
    save_ask_cache,
)
from unwrapathon.report.run_artifact import RunArtifact


def main(argv: list[str] | None = None) -> int:
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--question", action="append", default=[])
    parser.add_argument("--rehearsal", action="store_true",
                        help="re-run cached questions plus the last-week widget question")
    parser.add_argument("--run", type=Path)
    args = parser.parse_args(argv)
    if not args.question and not args.rehearsal:
        parser.error("provide --question or --rehearsal")
    if any(not q.strip() or len(q) > 500 for q in args.question):
        parser.error("each --question must contain 1–500 characters and not be blank")
    directory = processed_dir(args.dataset)
    target = args.run if args.run is not None else directory / "run.json"
    run = RunArtifact.model_validate_json(target.read_text(encoding="utf-8"))
    if run.meta.embedding_model is None:
        parser.error("run has no embedding model; cannot answer with matching embeddings")
    # serve.py reads the cache next to the run it serves, so write it there too.
    cache_path = target.parent / "ask_cache.json"
    try:
        cache = load_ask_cache(cache_path, strict=True)  # Never overwrite a cache we cannot read.
    except ValueError as exc:
        parser.error(str(exc))
    questions = []
    if args.rehearsal:
        if not cache:
            parser.error("--rehearsal needs existing questions in ask_cache.json")
        questions.extend(answer.question for answer in cache.values())
        questions.append("What went wrong with the new widget last week?")
    questions.extend(args.question)
    questions = list({normalise_question(q): q for q in questions}.values())
    if any(not q.strip() or len(q) > 500 for q in questions):
        parser.error("each rehearsal question must contain 1–500 characters and not be blank")
    settings = Settings()
    embedder = Embedder(run.meta.embedding_model, fallback=None)
    embedder.load()
    client = make_sync_client(resolve_provider(settings), settings)
    failed = 0
    for question in questions:
        answer = answer_question(question, run, embedder, client, settings)
        headline = answer.label.label if answer.label else answer.error
        if not is_cacheable(answer):
            # Provider failures and timeouts are not rehearsals; serving them would hide a 503.
            failed += 1
            print(f"FAILED (not cached): {headline}")
            continue
        cache[normalise_question(question)] = answer
        save_ask_cache(cache_path, cache)
        verdict = answer.verification.verdict.value if answer.verification else "NO ANSWER"
        print(f"{verdict}: {headline}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
