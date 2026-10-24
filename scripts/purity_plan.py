"""Plan R19 judge/re-ask requests offline; export prompts without modifying a dataset."""

import argparse
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path

from unwrapathon.config import Settings
from unwrapathon.contracts import Theme
from unwrapathon.io import write_json_atomic
from unwrapathon.label.cache import cache_key, read_cached
from unwrapathon.label.prompt import SYSTEM_PROMPT, build_theme_prompt
from unwrapathon.label.purity_judge import batches, reask_sample, request_kwargs
from unwrapathon.label.run import resolve_model
from unwrapathon.themes.purity import (
    file_hash,
    labels_hash,
    load_inputs,
    parameters,
    select_candidates,
)


def plan(dataset, output, settings=None, model=None):
    settings = settings or Settings()
    directory, _, themes, emb, ids, records, settings, _ = load_inputs(dataset, settings)
    snapshot = directory / "purity_input.json"
    if snapshot.exists():
        # A started or published generation is judged from its frozen snapshot, never re-trimmed.
        themes = [Theme.model_validate(t) for t in
                  json.loads(snapshot.read_text(encoding="utf-8"))["labelled"]]
    candidates = select_candidates(themes, emb, ids, records, settings)
    by_id = {t.theme_id: t for t in themes}
    all_rows = [r for rows in candidates.values() for r in rows]
    sampled = reask_sample(all_rows, settings)
    reasks = defaultdict(list)
    for row in sampled:
        reasks[row["theme_id"]].append(row)
    requests = []
    for repeat, pools in ((False, candidates), (True, reasks)):
        for tid, rows in sorted(pools.items()):
            for batch in batches(rows, settings.theme_purity_batch_size):
                kwargs = request_kwargs(by_id[tid], batch, settings, model, reask=repeat)
                key = cache_key(**kwargs)
                requests.append({"theme_id": tid, "reask": repeat, "cache_key": key,
                                 "cache_hit": read_cached(key) is not None, "request": kwargs,
                                 "block_ids": [r["block_id"] for r in batch]})
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    for i, request in enumerate(requests):
        write_json_atomic(output / f"judge-{i:04d}.json", request)
    # Exact future label prompts depend on removals and new temporal counts. Export
    # the current prompts as explicitly labelled baselines, not fictitious predictions.
    temporal_path = directory / "temporal.json"
    temporal = json.loads(temporal_path.read_text(encoding="utf-8")) if temporal_path.exists() else {}
    by_record = {r.record_id: r for r in records}
    index = {bid: i for i, bid in enumerate(ids)}
    for i, theme in enumerate(themes):
        parent = by_id.get(theme.parent_theme_id)
        counts = temporal.get("themes", {}).get(theme.theme_id, {}).get("bucket_counts")
        prompt = build_theme_prompt(theme, by_record, emb, index, parent.label if parent else None, counts)
        write_json_atomic(output / f"label-baseline-{i:04d}.json", {
            "theme_id": theme.theme_id, "status": "baseline only; post-purity membership/counts unknown",
            "system": SYSTEM_PROMPT, "user": prompt})
    first_calls = sum(not r["reask"] for r in requests)
    reask_calls = sum(r["reask"] for r in requests)
    label_calls = len(themes)
    group_calls = sum(t.parent_theme_id is None for t in themes) // 2
    result = {"dataset": dataset, "model": resolve_model(settings, "gemini", model),
              "parameters": parameters(settings), "themes": len(themes),
              "labels_describe_current_themes": labels_hash(directory) == file_hash(directory / "themes.jsonl"),
              "eligible_themes": sum(bool(rows) for rows in candidates.values()),
              "candidates": len(all_rows), "judge_batches": first_calls,
              "reask_blocks": len(sampled), "reask_batches": reask_calls,
              "judge_cache_hits": sum(r["cache_hit"] for r in requests),
              "label_rerun_first_calls_budget": label_calls,
              "label_rerun_with_correction_budget": 2 * label_calls,
              "expected_calls_no_retries": first_calls + reask_calls + label_calls,
              "calls_with_label_corrections": first_calls + reask_calls + 2 * label_calls,
              "group_rerun_first_calls_upper": group_calls,
              "pipeline_calls_with_corrections_upper": first_calls + reask_calls + 2 * (label_calls + group_calls),
              "notes": ["Re-ask assumes all candidates yield valid first judgements; actual sample may differ.",
                        "Label rerun is a budget, not a paid-call forecast: dropped themes and cache hits reduce it.",
                        "Core totals exclude groups; the separate pipeline upper bound includes group corrections.",
                        "Initial labels excluded; transport may retry each Gemini call up to 5 times.",
                        "Excludes the prerun_ask.py refresh; a resume with more first answers may re-sample re-asks."],
              "prompt_directory": str(output.resolve())}
    write_json_atomic(output / "plan.json", result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--model")
    args = parser.parse_args(argv)
    output = args.output_dir or Path(tempfile.mkdtemp(prefix="purity-plan-", dir=os.environ.get("TMPDIR")))
    print(json.dumps(plan(args.dataset, output, model=args.model), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
