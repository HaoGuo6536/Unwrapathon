---
id: PLAN-008
type: plan
title: Themes get LLM labels that pass verification after one retry
status: COMPLETED
created: 2026-10-20
updated: 2026-10-21
owner: Hao Guo
specs: [SPEC-001]
direction_ids: n/a
supersedes: none
superseded_by: none
source: none
evidence: commits 2365aad, e5e1489; docs/records/2026-10-21-eval-e5-labelling.md
archived: 2026-10-21
---

# PLAN-008 — Themes get LLM labels that pass verification after one retry

> Status: COMPLETED 2026-10-21 and archived (LIVE from 2026-10-20, approved by Hao Guo). Implements [SPEC-001](../../specs/SPEC-001-attributable-theme-tracker.md) S7, the S8 retry loop, the LLM row of §3.2, and populates D4 (type from PLAN-001); evaluation bar E5. Direction linkage n/a. See [../index.md](../../index.md).

## 1. Objective

`python -m unwrapathon.label --dataset <slug>` labels every strong theme through the configured
provider (Gemini by default via `google-genai`; Anthropic selectable via its SDK (software
development kit); SPEC-001 S7 as amended 2026-10-21) with a structured `ThemeLabel` (label, summary, 3–5 verbatim
citations, confidence), runs each answer through the PLAN-007 verifier, retries exactly once
with the failure list on `PARTIAL`/`REJECTED`, stores both attempts, and reaches ≥ 80%
`VERIFIED` on 20 real themes (E5). It also provides the one LLM (large language model) call
helper that PLAN-010's `/ask` reuses.

## 2. Starting point

- `themes.jsonl` (PLAN-005); `block_embeddings.npy`, `block_ids.txt` and `records.jsonl` with
  `is_countable` (PLAN-004); optional `temporal.json` for the bucket histogram (PLAN-006);
  `verify` (PLAN-007; build the dataset's `raw_texts` map once per run and call `verify` per
  attempt — `verify_theme` rebuilds it on every call); `GEMINI_API_KEY` in `.env` (PLAN-002;
  no Anthropic key yet). Settings `label_provider="gemini"`, `gemini_label_model="gemini-3.8-flash"`,
  `gemini_bulk_model="gemini-3.5-flash-lite"`, `gemini_thinking_level="low"` were added to
  `config.py` on 2026-10-21.
- Gemini facts checked live on 2026-10-21 (`google-genai` 2.32): `client.models.generate_content`
  / `client.aio.models.generate_content` with `GenerateContentConfig(system_instruction=…,
  response_mime_type="application/json", response_json_schema=<D4 schema>,
  thinking_config=ThinkingConfig(thinking_level="low"))` returns D4-shaped JSON on both models;
  `additionalProperties: false` is accepted on `gemini-3.8-flash`; `thinking_budget=0` is
  rejected (HTTP 400) on `gemini-3.5-flash-lite`, so never send a thinking budget there.
- `anthropic` is in `pyproject.toml`. API (application programming interface) facts below were checked against the `claude-api`
  skill (model table cached 2026-10-06) on 2026-10-20; re-check before writing change 3.

## 3. Changes

| # | Change | Files / symbols | Depends on |
|---|--------|-----------------|------------|
| 1 | `THEME_LABEL_SCHEMA`: hand-written JSON (JavaScript Object Notation) Schema for D4 — `label`, `summary` (strings), `citations` (array of `{record_id, quote}`), `confidence` (number); every property required, `additionalProperties: false` on every object. Structured outputs cannot express length, numeric-range or array-size limits, so `check_label_limits(label) -> list[str]` checks ≤ 8 words, ≤ 60 words, 3–5 citations and confidence in [0, 1] after parsing; violations are logged and stored, never a gate `[assumed]` | `src/unwrapathon/label/schema.py` | PLAN-001 |
| 2 | `SYSTEM_PROMPT` (static: no dates, ids or counts) with the S7 rules: each quote copied character-for-character from one listed record, never paraphrased, never spanning two records, ≥ 25 characters, 3–5 citations. `build_theme_prompt(theme, records, block_emb, block_index, parent_label, bucket_counts) -> str`: the 25 distinct countable member records with the highest max block-to-centroid cosine `[assumed ranking]`, each as `<record id="…">content_raw</record>` (raw text, because the verifier matches `content_raw`); budget ~6k tokens ≈ 24,000 characters `[assumed 4 chars/token]`, whole records dropped from the tail, each capped at 2,000 characters `[assumed]`; one line of bucket counts if `temporal.json` exists; the parent label for child themes | `src/unwrapathon/label/prompt.py` | PLAN-005 |
| 3 | `call_structured(client, *, provider, model, system, user, schema, effort="medium", max_tokens=16000) -> CallResult(parsed, stop_reason, refusal_category, model_served, fell_back, usage, error)`. **Gemini (default provider):** `client.aio.models.generate_content(model=…, contents=user, config=GenerateContentConfig(system_instruction=system, response_mime_type="application/json", response_json_schema=schema, thinking_config=ThinkingConfig(thinking_level=settings.gemini_thinking_level), max_output_tokens=max_tokens))`; `stop_reason` = the candidate's `finish_reason`; a prompt `block_reason` or a `SAFETY`/`PROHIBITED_CONTENT` finish → refusal with that category; `MAX_TOKENS` → unparseable; else `json.loads(response.text)` → `ThemeLabel.model_validate`; `model_served = response.model_version`; `fell_back = False` (no server-side fallback); usage from `usage_metadata` (prompt, candidates, thoughts, cached content tokens); HTTP 429/503 retried with exponential backoff (honour a `retryDelay` if given; at most 5 tries) before recording `error`. **Anthropic (selectable):** Opus: `client.beta.messages.create(model="claude-opus-5-5", max_tokens=16000, betas=["server-side-fallback-2026-07-01"], fallbacks="default", thinking={"type": "adaptive"}, output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}}, system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}], messages=[{"role": "user", "content": user}])`. Haiku (`claude-haiku-5-5`): same through `client.messages.create` **without** `betas`/`fallbacks` (Haiku 5.5 has no server-side fallback). Never `tool_choice`, `temperature` or an assistant prefill. Read `stop_reason` first: `refusal` → `refusal_category = stop_details.category`; `max_tokens` → unparseable; else `json.loads` the first block of type `text` (skip `thinking`/`fallback` blocks by type) and `ThemeLabel.model_validate`. `fell_back` = any `usage.iterations` entry of type `fallback_message`; `model_served = response.model` | `src/unwrapathon/label/client.py` | 1, PLAN-002 |
| 4 | Response cache `data/cache/labels/<sha256>.json`, key = sha256 of model + `SYSTEM_PROMPT` + schema JSON + effort + user prompt: a hit makes no API call; `--no-label-cache` bypasses it; `--offline` uses it only (a miss → `error="offline"`) | `src/unwrapathon/label/cache.py` | 3 |
| 5 | `label_themes(dataset, settings, model) -> list[LabelAttempt]`: the provider's async client (`genai.Client(...).aio` or `AsyncAnthropic`) + `asyncio.Semaphore(4)`; phase 1 top-level themes, phase 2 children; the first call of each phase runs alone so the cached system prefix exists before fan-out `[assumed]`. Each attempt is verified with `verify(label, theme.member_record_ids, raw_texts)` over one `raw_texts` map built once per run (amended 2026-10-21; was `verify_theme`, which rebuilds the map on every call); on `PARTIAL`, `REJECTED` or unparseable output, exactly one retry = a fresh single-turn request with the original prompt + the failure list (`record_id`, `quote`, `reason`) + "these quotes were not verbatim; copy exactly" `[assumed: no multi-turn replay]`. A refusal of the whole fallback chain is not retried `[assumed]`. Refusals, unparseable output and API errors are stored as `REJECTED` with `checked = 0` and the reason in `explanation`, never dropped. The theme's final label = its last attempt `[assumed]` | `src/unwrapathon/label/run.py` | 2–4, PLAN-007 |
| 6 | Stage + entry point (`--model`, `--limit N`, `--offline`, `--no-label-cache`): `labels.jsonl`, one `LabelAttempt` per line (`theme_id`, `attempt` 1\|2, `model_requested`, `model_served`, `fell_back`, `stop_reason`, `refusal_category`, `label`, `verification`, `limit_warnings`, `usage` incl. `cache_read_input_tokens`, `cache_hit`, `error`); `label_stats.json` (verdict counts after attempt 1 and final, E5 rate, retries, refusals, fallbacks, models served, token totals, API calls, cache hits) | `src/unwrapathon/label/stage.py`, `src/unwrapathon/label/__main__.py` | 5 |
| 7 | Stub-client tests (a fake object exposing `beta.messages.create` / `messages.create` that records kwargs and returns canned responses; no network) and one `live` smoke test | `tests/test_label.py`, `tests/test_label_live.py`, `tests/fixtures/label_themes.json` | 1–6 |

## 4. Sequence

1. Re-read the `claude-api` skill (model ids, effort, structured outputs, fallback beta) before the Anthropic half of change 3; the Gemini half follows the facts in §2.
2. Changes 1–2 + prompt tests; commit.
3. Changes 3–4 + stub tests; then `RUN_LIVE_TESTS=1 .venv/Scripts/python -m pytest -m live tests/test_label_live.py`
   (3 hand-written themes in `tests/fixtures/label_themes.json`, cost well under US$1 `[assumed]`); check `usage.cache_read_input_tokens > 0`
   on calls 2–3; commit.
4. Changes 5–6 + tests; commit.
5. E5: `python -m unwrapathon.label --dataset <slug> --limit 20` on `gemini-3.8-flash`, then
   `--model gemini-3.5-flash-lite --no-label-cache` (Anthropic models only once a key exists); write `docs/records/YYYY-MM-DD-eval-e5-labelling.md`
   with per-model `VERIFIED` rate, tokens and wall time; record the SPEC-001 §5 label-model
   decision in §9.

GitNexus impact check: not needed — new files only.

## 5. Verification

- `.venv/Scripts/python -m pytest tests/test_label.py`:
  - `test_schema_forbids_extra`; `test_prompt_uses_content_raw_and_ids`; `test_prompt_budget` (≤ 25 records, ≤ 24,000 characters).
  - `test_opus_request_shape`: kwargs carry `fallbacks == "default"`, the `server-side-fallback-2026-07-01` beta, `output_config.effort == "medium"`, `output_config.format`, `cache_control` on the system block; no `tool_choice` or `temperature`.
  - `test_haiku_request_has_no_fallbacks`.
  - `test_gemini_request_shape`: `system_instruction`, `response_mime_type == "application/json"`, `response_json_schema`, `thinking_level` set; no thinking budget on Flash-Lite.
  - `test_gemini_safety_block_is_refusal`; `test_gemini_429_backoff_then_error`.
  - `test_retry_once_on_partial`, `test_no_retry_on_verified`, `test_both_attempts_stored`.
  - `test_refusal_recorded_not_dropped`; `test_fallback_served_logged` (stubbed `fallback_message` iteration → `fell_back` and a `FALLBACK:` log line).
  - `test_cache_hit_no_call`, `test_offline_no_call`, `test_children_get_parent_label`.
  - `test_badge_only_from_verify`: with `verify` monkeypatched (amended 2026-10-21; was `verify_theme`), the stored verdict is exactly its return value; `confidence` never changes it.
- E5: ≥ 80% of 20 strong top-level themes `VERIFIED` after one retry (if fewer than 20 exist, all of them, noted in the record) `[assumed denominator]`.
- Fallback signals: `label_stats.json` `fallbacks`, `refusals`, `models_served`; `FALLBACK:` log
  lines; PLAN-009 copies them into `run.json` meta.

## 6. Risks and open questions

| Item | Type | Impact | Mitigation / owner |
|------|------|--------|--------------------|
| Model paraphrases instead of quoting | model | Low E5 | Copy rule, one retry with the failure list, `content_raw` in the prompt |
| Cost / latency on Opus | budget | Slow runs | Haiku for bulk, Opus for the final 20 (SPEC-001 §5); response cache |
| A refusal on one theme kills the batch | API | Missing cards | `fallbacks: "default"` on Opus; per-theme capture; refusals shown greyed |
| S7 allows API `citations` alongside structured outputs, but `citations` with `output_config.format` returns HTTP (Hypertext Transfer Protocol) 400 | spec contradiction | The S7 citations aid cannot be used as specified | Removed from this plan (§7); SPEC-001 S7 to be amended (Hao Guo) |
| S7's `fallbacks: "default"` does not apply to Haiku 5.5 and is rejected by the Message Batches API | spec gap | Haiku/batch requests must omit it | Change 3 omits it on Haiku; noted in §7 for Batches |
| System prompt under the 512-token cache minimum, or concurrent first calls | technical | Caching silently does nothing | Check `cache_read_input_tokens`; first call of each phase runs alone |
| Retry prompt shape and final-attempt choice are not fixed by S8 | spec gap | Behaviour chosen here | `[assumed]` choices in change 5 |
| ~~Gemini named as the labelling provider "for now" in the working tree~~ | resolved 2026-10-21 | — | Owner chose a provider switch with Gemini as default; SPEC-001 S7 and this plan were amended in place rather than superseded (owner's instruction) |
| Gemini free-tier quota (requests per minute / day) is per project and not visible from the API | external | 429s during E5 | Backoff in change 3; response cache (change 4) so a rerun never re-spends; check AI Studio's rate-limit page if E5 stalls |

## 7. Deferred follow-ups

- Message Batches API for overnight multi-dataset runs (half price) — not needed for the demo; must omit `fallbacks`.
- API `citations` document blocks as a quoting aid — only via a separate request without `output_config.format`, after a SPEC-001 S7 amendment.

## 8. Definition of done

- [x] `tests/test_label.py` passes with no network; the live smoke test passed once (date in §9).
- [x] `data/processed/<primary dataset>/labels.jsonl` and `label_stats.json` cover every strong theme.
- [x] `docs/records/YYYY-MM-DD-eval-e5-labelling.md` shows ≥ 80% `VERIFIED` with commit hash and the model used.

## 9. Execution log

| Date | Step | Result | Evidence |
|------|------|--------|----------|
| 2026-10-21 | Changes 1–7 (Sol) | Gemini default behind the provider switch, structured calls, backoff, provider-separated response cache, offline mode, bounded evidence prompts, one verifier-driven retry, parent context for children, CLI and stats. 42 passed, live test skipped | `unwrap-p008-sol-1` |
| 2026-10-21 | Opus review → fixes (Sol) | Eight fixes: a sync `call_structured` path using sync SDK clients (for PLAN-010's `/ask`), capped retry delays, neutralised evidence boundaries, cache failures that keep answers, logged cached fallbacks, retry text that separates parse from citation failures, and undersized children stored without a model call | `unwrap-p008-sol-2`; commit `2365aad` |
| 2026-10-21 | Live smoke test | `tests/test_label_live.py` with `RUN_LIVE_TESTS=1` passed in 9.85 s (one real Gemini call, verified) | — |
| 2026-10-21 | E5 on `spotify_90d` (20 top-level + 12 children) | `gemini-3.8-flash`: 20/20 top-level and 32/32 overall `VERIFIED` on the first attempt, 0 retries, 90,038 input / 11,373 output tokens, 41.7 s. `gemini-3.5-flash-lite`: also 32/32, 16.4 s. **E5 PASS (100%).** Default stays Flash; Flash-Lite is the bulk option (`--model`). `cache_read_input_tokens` was 0 on every Gemini call | `docs/records/2026-10-21-eval-e5-labelling.md` |
| 2026-10-21 | Limitation found | The verifier proves quotes are verbatim, not that a headline represents its theme: the mostly non-English theme `th_9c51ea59a7f91e91` got an ads/premium headline, and several top-level themes have near-identical headlines (an embedding issue, PLAN-005). Recorded in the E5 record | — |
