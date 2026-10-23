"""S5 file stage; records and embedding artifacts are read-only inputs."""

import json
from time import perf_counter

import numpy as np

from unwrapathon.config import SEED, Settings
from unwrapathon.contracts import EvidenceRecord, Theme
from unwrapathon.embed.stage import embedding_sha256
from unwrapathon.graph.export import load_graph
from unwrapathon.io import read_jsonl, write_json_atomic, write_jsonl_atomic
from unwrapathon.log import drain_fallbacks, get_logger
from unwrapathon.paths import processed_dir
from unwrapathon.themes.build import block_records, build_themes
from unwrapathon.themes.round0 import round0 as cluster_round0
from unwrapathon.themes.round0 import round0_labelprop
from unwrapathon.themes.rounds import consolidate, unit_embeddings


def run_stage(dataset: str, settings: Settings, round0: str = "umap_hdbscan", *,
              polarity_postpass: bool = False) -> dict:
    started = perf_counter()
    if round0 not in {"umap_hdbscan", "labelprop"}:
        raise ValueError(f"Unknown round0 path: {round0}")
    directory = processed_dir(dataset)
    # Each numerical stage normalizes once; avoid repeated float32 renormalizing.
    emb = np.load(directory / "block_embeddings.npy", allow_pickle=False)
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    mapping = block_records(records)
    if len(ids) != len(emb) or len(set(ids)) != len(ids) or set(ids) != set(mapping):
        raise ValueError("Block ids, embeddings and records are not row-aligned")
    stats_path = directory / "embed_stats.json"
    embed_stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    source_hash = embed_stats.get("embedding_sha256")
    if source_hash is not None and source_hash != embedding_sha256(emb, ids):
        raise ValueError("embedding_sha256 mismatch: embed stats and theme inputs")
    graph = None
    if (directory / "knn.npz").exists():
        graph, graph_ids = load_graph(dataset)
        if graph_ids != ids:
            raise ValueError("Graph block ids changed while loading stage inputs")
    # Canonicalize BEFORE round 0: a seeded UMAP is still sensitive to row order.
    # Keep both graph axes aligned for explicit and import-triggered labelprop.
    order = np.argsort(ids, kind="stable")
    ids = [ids[i] for i in order]
    emb = emb[order]
    if graph is not None:
        graph = graph[order][:, order].tocsr()
    meta = {"embedding_sha256": source_hash}
    start = perf_counter()
    if round0 == "labelprop":
        if graph is None:
            raise ValueError("label propagation requires knn.npz")
        labels0 = round0_labelprop(emb, graph, settings, meta=meta)
    else:
        labels0 = cluster_round0(emb, settings, graph, meta=meta)
    meta["round0_seconds"] = perf_counter() - start
    meta.update(round0_n_clusters=len(np.unique(labels0[labels0 >= 0])),
                round0_noise_frac=float(np.mean(labels0 == -1)) if len(labels0) else 0.0,
                consolidation_space=settings.consolidation_space,
                tau_merge=(settings.centered_tau_merge
                           if settings.consolidation_space == "centered" else settings.tau_merge),
                tau_adopt=settings.tau_adopt)
    result = consolidate(emb, labels0, settings)
    themes = build_themes(emb, ids, records, labels0, result, settings)
    if polarity_postpass:
        from unwrapathon.themes.polarity import enforce_polarity, run_postpass
        predictions, split_ids, polarity_meta = run_postpass(directory, themes, emb, ids, records)
        themes, correction = enforce_polarity(themes, emb, ids, records, predictions, split_ids, settings)
        meta["polarity"] = {**polarity_meta, **correction}
    meta["purity"] = {"rule": settings.theme_purity_rule,
                      "status": "off" if settings.theme_purity_rule == "off" else "awaiting_labels"}
    parents = [theme for theme in themes if theme.parent_theme_id is None]
    assigned = {block for theme in parents for block in theme.member_block_ids}
    meta.update(seed=SEED, n_blocks=len(ids), rounds=result.history,
                noise_frac=1 - len(assigned) / len(ids) if ids else 0.0,
                n_themes=len(parents), n_children=len(themes) - len(parents))
    write_jsonl_atomic(directory / "themes.jsonl", themes)
    # A rebuild starts a new frozen purity generation, even if founding IDs recur.
    for name in ("purity_input.json", "purity.json", "purity_spotcheck.md"):
        (directory / name).unlink(missing_ok=True)
    # [assumed] total includes input/output except the metadata write itself.
    meta["total_seconds"] = perf_counter() - started
    meta["fallbacks"] = drain_fallbacks()
    write_json_atomic(directory / "themes_meta.json", meta)
    get_logger(__name__).info("%d themes, %d children; round0 %.3fs, total %.3fs",
                              meta["n_themes"], meta["n_children"],
                              meta["round0_seconds"], meta["total_seconds"])
    return meta


def inspect_themes(dataset: str) -> None:
    """Print the five nearest member blocks, breaking cosine ties by block id."""
    directory = processed_dir(dataset)
    themes = read_jsonl(directory / "themes.jsonl", Theme)
    records = read_jsonl(directory / "records.jsonl", EvidenceRecord)
    texts = {b.block_id: b.text for r in records for b in r.blocks}
    ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    emb = unit_embeddings(np.load(directory / "block_embeddings.npy", allow_pickle=False))
    index = {block: i for i, block in enumerate(ids)}
    for theme in themes:
        print(f"{theme.theme_id} parent={theme.parent_theme_id}")
        members = sorted(theme.member_block_ids)
        scores = emb[[index[b] for b in members]] @ np.asarray(theme.centroid)
        for i in np.argsort(-scores, kind="stable")[:5]:
            print(f"  {members[i]} ({scores[i]:.4f}) {texts[members[i]]}")
