"""Validated offline run snapshot assembled from stage-owned artifacts."""

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from unwrapathon.contracts import EvidenceRecord, SourceType, Theme, TrustBreakdown
from unwrapathon.ingest.near_dupe import is_countable
from unwrapathon.io import read_jsonl, write_json_atomic
from unwrapathon.label.models import LabelAttempt
from unwrapathon.paths import processed_dir
from unwrapathon.report.trust import (
    TRUST_FORMULAS,
    TRUST_LABEL,
    TRUST_WEIGHTS,
    trust_breakdown,
)
from unwrapathon.verify.verifier import verify


class Counts(BaseModel):
    raw_items: int | None
    records: int | None
    exact_duplicates: int | None
    near_duplicates: int | None
    blocks: int | None
    noise_blocks: int | None
    themes: int


class Timings(BaseModel):
    ingest: float | None = None
    embed: float | None = None
    themes: float | None = None
    temporal: float | None = None
    label: float | None = None
    report: float | None = None


class RunMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")
    commit: str
    commit_dirty: bool | None
    embedding_model: str | None
    embedding_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    round0_path: str | None
    hdbscan_impl: str | None
    gate_source: str | None
    label_models_served: list[str] | None
    bucket_seconds: int | None
    bucket_origin: float | None
    latest_bucket: int | None
    counts: Counts
    timings_s: Timings
    fallbacks: list[str]
    trust_label: str
    trust_formulas: dict[str, str]
    trust_weights: dict[str, float]


class RunTheme(Theme):
    child_theme_ids: list[str] = Field(default_factory=list)
    record_count: int
    trust: TrustBreakdown
    label_attempts: list[LabelAttempt] = Field(default_factory=list)


class RunRecord(BaseModel):
    source_type: SourceType
    source_uri: str
    content_raw: str
    timestamp_source: float


class RunArtifact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1] = 1
    dataset: str
    source_type: SourceType
    generated_at: datetime
    meta: RunMeta
    themes: list[RunTheme]
    records: dict[str, RunRecord]

    @model_validator(mode="after")
    def check_indexes(self):
        themes = {theme.theme_id: theme for theme in self.themes}
        if len(themes) != len(self.themes):
            raise ValueError("Duplicate theme IDs in run artifact")
        children: dict[str, list[str]] = {}
        for theme in self.themes:
            if theme.parent_theme_id is not None:
                children.setdefault(theme.parent_theme_id, []).append(theme.theme_id)
        for theme in self.themes:
            if not set(theme.member_record_ids) <= self.records.keys():
                raise ValueError(f"Unknown member record in {theme.theme_id}")
            expected = children.get(theme.theme_id, [])
            if theme.child_theme_ids != expected:
                raise ValueError(f"Child index mismatch for {theme.theme_id}")
            ancestors = {theme.theme_id}
            parent = theme.parent_theme_id
            while parent is not None:
                if parent not in themes or parent in ancestors:
                    raise ValueError("Invalid theme hierarchy")
                ancestors.add(parent)
                parent = themes[parent].parent_theme_id
        return self


def _optional(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def _git_state() -> tuple[str, bool | None]:
    root = Path(__file__).resolve().parents[3]
    def git(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                              check=True, timeout=5).stdout.strip()
    try:
        commit = git("rev-parse", "--short", "HEAD") or "unknown"
    except (OSError, subprocess.SubprocessError):
        commit = "unknown"
    try:
        dirty = bool(git("status", "--porcelain"))
    except (OSError, subprocess.SubprocessError):
        dirty = None
    return commit, dirty


def _embeddings(directory: Path) -> dict[str, np.ndarray]:
    matrix_path, ids_path = directory / "block_embeddings.npy", directory / "block_ids.txt"
    if not matrix_path.exists() and not ids_path.exists():
        return {}
    matrix = np.load(matrix_path, allow_pickle=False)
    ids = ids_path.read_text(encoding="utf-8").splitlines()
    if (matrix.ndim != 2 or len(ids) != len(matrix) or len(set(ids)) != len(ids)
            or not np.isfinite(matrix).all()):
        raise ValueError("Block embeddings must be finite, unique and row-aligned")
    return dict(zip(ids, matrix, strict=True))


def build_run(dataset: str, *, timings: dict[str, float | None] | None = None) -> RunArtifact:
    directory = processed_dir(dataset)
    for name in ("themes.jsonl", "records.jsonl"):
        if not (directory / name).is_file():
            raise FileNotFoundError(f"Cannot build run for {dataset}: missing {directory / name}")
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    records = {r.record_id: r for r in read_jsonl(directory / "records.jsonl", EvidenceRecord)}
    raw_texts = {rid: record.content_raw for rid, record in records.items()}
    manifest = _optional(directory / "dataset.json")
    source = manifest.get("source_type")
    if source is None:
        sources = {r.source_type for r in records.values()}
        if len(sources) != 1:
            raise ValueError("Cannot determine dataset source_type; supply dataset.json")
        source = sources.pop()
    ingest, embed, clustering, temporal, label = [
        _optional(directory / name) for name in (
            "ingest_stats.json", "embed_stats.json", "themes_meta.json", "temporal.json", "label_stats.json",
        )
    ]
    source_hash = embed.get("embedding_sha256")
    if source_hash != clustering.get("embedding_sha256"):
        raise ValueError("embedding_sha256 mismatch between embed and themes stages")
    attempts: dict[str, list[LabelAttempt]] = {}
    if (directory / "labels.jsonl").exists():
        for attempt in read_jsonl(directory / "labels.jsonl", LabelAttempt):
            attempts.setdefault(attempt.theme_id, []).append(attempt)
    latest = max((r.timestamp_source for r in records.values() if is_countable(r)), default=None)
    embeddings = _embeddings(directory)
    children: dict[str, list[str]] = {}
    for theme in themes:
        if theme.parent_theme_id is not None:
            children.setdefault(theme.parent_theme_id, []).append(theme.theme_id)
    merged = []
    verification_fallbacks = []
    for theme in themes:
        data = theme.model_dump()
        state = temporal.get("themes", {}).get(theme.theme_id)
        if state is not None:
            data.update(bucket_counts=state["bucket_counts"], state=state["state"])
        history = attempts.get(theme.theme_id, [])
        final = history[-1] if history else None
        verification = None
        if final is not None and final.label is not None and final.skipped_small_child:
            # A too-small child carries its parent's label without a call; its stored
            # checked=0 rejection is the honest result, so re-verifying would only add noise.
            verification = final.verification
        elif final is not None and final.label is not None:
            verification = verify(final.label, theme.member_record_ids, raw_texts)
            fields = {"verdict", "passed", "checked", "failures"}
            if verification.model_dump(include=fields) != final.verification.model_dump(include=fields):
                verification_fallbacks.append(
                    f"FALLBACK: label verification: stale label for {theme.theme_id} re-verified "
                    f"({final.verification.verdict.value} -> {verification.verdict.value})")
        data.update(label=final.label if final else None,
                    verification=verification)
        updated = Theme.model_validate(data)
        merged.append(RunTheme(
            **updated.model_dump(), child_theme_ids=children.get(theme.theme_id, []),
            record_count=sum(is_countable(records[rid]) for rid in set(theme.member_record_ids)),
            label_attempts=history,
            trust=trust_breakdown(updated, records, updated.verification, source, latest,
                                  block_embeddings=embeddings),
        ))
    fallback_union = list(dict.fromkeys(message for stats in (ingest, embed, clustering, temporal, label)
                                        for message in stats.get("fallbacks", [])))
    fallback_union.extend(verification_fallbacks)
    temporal_meta = temporal.get("meta", {})
    noise_frac, n_blocks = clustering.get("noise_frac"), clustering.get("n_blocks")
    commit, dirty = _git_state()
    meta = RunMeta(
        commit=commit, commit_dirty=dirty, embedding_model=embed.get("model_used"),
        embedding_sha256=source_hash,
        round0_path=clustering.get("round0_path"), hdbscan_impl=clustering.get("hdbscan_impl"),
        gate_source=temporal_meta.get("gate_source"),
        label_models_served=sorted(label["models_served"]) if "models_served" in label else None,
        bucket_seconds=temporal_meta.get("bucket_seconds"), bucket_origin=temporal_meta.get("origin"),
        latest_bucket=temporal_meta.get("latest_bucket"),
        counts=Counts(
            **{key: ingest.get(key) for key in ("raw_items", "records", "exact_duplicates")},
            near_duplicates=embed.get("near_duplicates"), blocks=embed.get("n_blocks"),
            noise_blocks=round(noise_frac * n_blocks) if noise_frac is not None and n_blocks is not None else None,
            themes=sum(t.parent_theme_id is None for t in themes),
        ),
        timings_s=Timings.model_validate(timings if timings is not None
                                         else _optional(directory / "pipeline_timings.json")),
        fallbacks=fallback_union, trust_label=TRUST_LABEL,
        trust_formulas=TRUST_FORMULAS, trust_weights=TRUST_WEIGHTS,
    )
    member_ids = {rid for theme in themes for rid in theme.member_record_ids}
    return RunArtifact(
        dataset=dataset, source_type=source, generated_at=datetime.now(UTC), meta=meta, themes=merged,
        records={rid: RunRecord.model_validate(records[rid].model_dump()) for rid in sorted(member_ids)},
    )


def write_run(run: RunArtifact, path: str | Path) -> None:
    write_json_atomic(path, run)
