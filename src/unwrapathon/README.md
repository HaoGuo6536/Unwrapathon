# unwrapathon

The pipeline package. Each stage module's `stage.py` reads the previous stage's files under
`data/processed/<dataset>/` and writes its own; `scripts/run_pipeline.py` runs them in order
(ingest → embed → themes → temporal → label → purity → group → report). Design:
`PLANNING/specs/SPEC-001-attributable-theme-tracker.md`; plans: `PLANNING/index.md`.

| Module | What it holds |
|---|---|
| `contracts.py` | Shared records, blocks, themes, labels and verification results (SPEC D1–D6) |
| `config.py`, `paths.py`, `io.py`, `log.py` | `Settings` defaults and `.env` loading, data paths, atomic JSON/JSONL writes, stage logging and visible fallbacks |
| `ingest/` | Source adapters (Google Play, Steam, YouTube, Kaggle support tweets) feeding a write-once raw cache; normalisation, exact dedupe, near-duplicate marking, segmentation into blocks, and mapping block offsets back to the original text. The learned splitter (`split*.py`) is tested but not promoted |
| `embed/` | Sentence-embedding model with its fallback, an exact-text embedding cache, and the embed stage |
| `graph/` | Exact cosine kNN with optional mutual-edge pruning; sparse and NetworkX export |
| `themes/` | Round 0 (UMAP + HDBSCAN), merge rounds, stable IDs, the child hierarchy, the purity pass, topic grouping and owner overrides. `polarity.py` belongs to the unpromoted two-pass path |
| `temporal/` | Daily buckets, the gated memory and its EMA and z-score baselines, Emerging/Fading flags and ranking, the synthetic benchmark and gate trainer, the Shifting readout (centroid series, vector gate, drift rule) and the offline FGDN comparison |
| `label/` | Gemini and Anthropic clients, prompts, the structured output schema, a response cache, labelling with one verifier-driven retry, and the purity judge |
| `verify/` | The pure citation verifier and its three permitted normalisations; the only code that sets the ✓ badge, and it never calls a model |
| `group/` | Topic stage: topic labels, their verification and distinct-record counts per time bucket |
| `report/` | Hand-set trust formulas, the validated `run.json` snapshot, the FastAPI app and `/ask` |
