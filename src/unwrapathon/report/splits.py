"""Length cuts against rule cuts per review, for a by-eye comparison (PLAN-023)."""

import hashlib
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from unwrapathon.config import Settings
from unwrapathon.contracts import EvidenceRecord
from unwrapathon.ingest.segment import segment, topic_cuts
from unwrapathon.io import read_jsonl

VIEWS = ("sample", "topic", "different", "all")
SAMPLE_SIZE = 100


def _rank(record_id: str) -> str:
    # A fixed pseudo-random order: the same 100 reviews every time, unrelated to content.
    return hashlib.sha256(f"plan-023-sample\0{record_id}".encode()).hexdigest()


def split_comparison(directory: Path, view: str = "sample", settings: Settings | None = None) -> dict:
    if view not in VIEWS:
        raise ValueError(f"view must be one of {', '.join(VIEWS)}")
    settings = settings or Settings()
    length, rules = replace(settings, segmenter="length"), replace(settings, segmenter="rules")
    stats_path = directory / "ingest_stats.json"
    built_with = (json.loads(stats_path.read_text(encoding="utf-8")).get("segmenter", "length")
                  if stats_path.exists() else "length")
    rows, cues = [], Counter()
    length_blocks = rule_blocks = 0
    for record in read_jsonl(directory / "records.jsonl", EvidenceRecord):
        by_length, by_rules = segment(record, length), segment(record, rules)
        topics = topic_cuts(record.content, rules)
        cues.update(cue for _, cue in topics)
        length_blocks += len(by_length)
        rule_blocks += len(by_rules)
        rows.append({
            "record_id": record.record_id, "text": record.content,
            "length_cuts": [b.char_start for b in by_length[1:]],
            "rule_cuts": [b.char_start for b in by_rules[1:]],
            "topic_cuts": [{"offset": offset, "cue": cue} for offset, cue in topics],
        })
    with_topics = [row for row in rows if row["topic_cuts"]]
    sample = {row["record_id"] for row in sorted(with_topics, key=lambda r: _rank(r["record_id"]))[:SAMPLE_SIZE]}
    for row in rows:
        row["sample"] = row["record_id"] in sample
    chosen = {"sample": [r for r in rows if r["sample"]], "topic": with_topics,
              "different": [r for r in rows if r["length_cuts"] != r["rule_cuts"]], "all": rows}[view]
    return {
        "dataset_segmenter": built_with, "view": view,
        "summary": {
            "reviews": len(rows), "reviews_with_topic_cuts": len(with_topics),
            "topic_cuts": sum(cues.values()), "cuts_by_cue": dict(cues.most_common()),
            "reviews_split_differently": sum(r["length_cuts"] != r["rule_cuts"] for r in rows),
            "blocks_length": length_blocks, "blocks_rules": rule_blocks, "sample_size": len(sample),
        },
        "reviews": sorted(chosen, key=lambda r: _rank(r["record_id"])),
    }
