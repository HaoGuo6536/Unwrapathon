"""Pipeline defaults and explicit repository environment loading."""

import hashlib
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

import dotenv

SEED = 42


@dataclass(frozen=True)
class Settings:
    min_record_chars: int = 20
    single_block_max_chars: int = 280
    block_min_chars: int = 40
    block_max_chars: int = 300
    near_dupe_cosine: float = 0.97
    near_dupe_non_latin_max: float = 0.5
    embedding_grid: float = 1e-4
    embed_model: str = "text-embedding-3-small"
    embed_fallback: str = "sentence-transformers/all-MiniLM-L6-v2"
    knn_k: int = 15
    knn_min_sim: float = 0.5
    knn_mutual: bool = False
    umap_n_components: int = 10
    umap_n_neighbors: int = 15
    umap_metric: str = "cosine"
    # Owner decision R3 (2026-10-21): exact kNN + 10% HDBSCAN cap, together.
    # False / None retains the old internal-kNN, uncapped measurement path; exact
    # kNN without the cap is a measurement setting only. Exact kNN needs the cosine
    # metric. The cap is skipped when it is below min_cluster_size (round0._hdbscan).
    round0_exact_knn: bool = True
    round0_max_cluster_share: float | None = 0.1
    min_cluster_floor: int = 8
    min_cluster_frac: float = 0.005
    min_samples: int = 5
    labelprop_sample_frac: float = 0.20
    tau_merge: float = 0.85
    tau_adopt: float = 0.6
    # Proposed SPEC-001 S5.2 amendment (2026-10-21): merge and adopt in the mean-centred space
    # (bge-small is anisotropic), with one similarity bar for both: centred τ_merge = τ_adopt.
    # The pre-registered 1/√2 failed E2 (3/8); 0.6 is the single post-hoc alternative tried
    # (8/8 on the E2 corpus and on a second seed, which shares its topic sentences) — see
    # docs/records/2026-10-21-eval-e2-clustering.md.
    consolidation_space: str = "centered"
    centered_tau_merge: float = 0.6
    max_rounds: int = 5
    churn_stop: float = 0.01
    min_records: int = 10
    # R19: judge the least typical quarter after labelling; uncertainty keeps evidence.
    theme_purity_rule: str = "llm_judge"
    theme_purity_percent: float = 25.0  # [assumed] candidate share, not a removal quota
    theme_purity_batch_size: int = 40
    # PLAN-020 A: the re-ask only measures κ; evaluation runs pass --purity-reask-percent 10.
    theme_purity_reask_percent: float = 0.0
    theme_purity_seed: int = 42
    theme_purity_min_interval: float = 0.0  # Shared request-start spacing; 0 adds no delay.
    # Judge batches are independent: a typical build (about 50) sends them in one round. Still
    # bounded, so the hub's answer cap overshoot and the request burst stay limited.
    theme_purity_concurrency: int | None = 64
    # app_store is daily since 2026-10-21 (PLAN-006 §9; was 7): ~400 countable reviews a day,
    # 75% of theme-days reach n >= 5, and it matches the gate's daily training series.
    bucket_days: dict[str, int] = field(default_factory=lambda: {
        "reddit": 1, "youtube": 1, "app_store": 1, "twitter_support": 1, "steam": 1,
    })
    gate_bias_init: float = 2.0
    ema_alpha: float = 0.12
    emerging_threshold: float = 1.0
    emerging_min_n: int = 5
    emerging_persist: int = 2
    fading_frac: float = 0.25
    readout_lambda: float = 0.5
    eps: float = 1e-3
    label_model: str = "claude-opus-5-5"
    label_bulk_model: str = "claude-haiku-5-5"
    label_effort: str = "medium"
    label_top_n: int = 25
    label_prompt_tokens: int = 6000
    # PLAN-020 A: bounded, so the hub's answer cap and provider rate limits stay meaningful.
    # None sends every independent request at once.
    label_concurrency: int | None = 32
    # OpenAI label/judge calls are short structured answers; Q&A keeps its own budget.
    label_max_output_tokens: int = 4096
    theme_purity_max_output_tokens: int = 4096
    citations_min: int = 3
    citations_max: int = 5
    quote_min_chars: int = 25
    label_max_words: int = 8
    summary_max_words: int = 60
    # Provider switch (SPEC-001 S7, amended 2026-10-24 by PLAN-020 D1): OpenAI by default, with
    # Gemini used when no OPENAI_API_KEY is set (label.client.resolve_provider); Anthropic selectable.
    label_provider: str = "openai"
    openai_label_model: str = "gpt-6-luna"
    openai_reasoning_effort: str = "low"  # Matches Gemini's thinking level.
    gemini_label_model: str = "gemini-3.8-flash"
    gemini_bulk_model: str = "gemini-3.5-flash-lite"
    gemini_thinking_level: str = "low"
    # PLAN-020 D2: topics above the cap merge (no model call) or are set aside, never erased.
    topic_cap: int = 10
    topic_merge_floor: float = 0.40  # [assumed] centred dual-view cosine; below it, no merge.
    # steam matches app_store: both are store reviews from account holders (Steam adds
    # ownership and playtime), offset by Steam's joke reviews and review bombs (SPEC-001 S9).
    source_reliability: dict[str, float] = field(default_factory=lambda: {
        "twitter_support": 0.8, "app_store": 0.7, "steam": 0.7, "reddit": 0.6, "youtube": 0.5,
    })
    freshness_days: int = 30
    corroboration_scale: int = 20
    trust_weights: tuple[float, ...] = (0.15, 0.15, 0.2, 0.3, 0.1, 0.1)
    e6_budget_s: int = 60
    e6_blocks: int = 20000


def settings_sha256(settings: Settings, policy: dict | None) -> str:
    # All Settings values plus the temporal policy; excludes data, timings and git state.
    # PLAN-016 §5: confirmatory runs must record the same hash as the frozen selection.
    payload = {"settings": asdict(settings), "temporal_policy": policy}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def load_env() -> None:
    dotenv.load_dotenv(Path(__file__).resolve().parents[2] / ".env", override=False)


# Embeddings have no local fallback (PLAN-021): a missing key stops the run instead.
MISSING_OPENAI_KEY = ("OPENAI_API_KEY is not set. Add it to .env (see .env.example); "
                      "embeddings use OpenAI text-embedding-3-small with no local fallback.")


def require_openai_key() -> None:
    """Exit before a live backend or build starts without the key (--offline runs are exempt)."""
    load_env()
    if not os.environ.get("OPENAI_API_KEY"):
        raise SystemExit("ERROR: " + MISSING_OPENAI_KEY)
