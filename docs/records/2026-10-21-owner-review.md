# Owner review: batched sign-offs (opened 2026-10-21)

Items from the second orchestration loop that need Hao Guo's judgement. The loop keeps working
while they wait; each plan waits only on its own items. Status: **collecting** (not yet sent).

| # | Plan | Item | What to check | Evidence | Status |
|---|---|---|---|---|---|
| 1 | PLAN-013 / PLAN-006 | E3 guard-eligibility reading | SPEC-001 now scores E3 recall on events with an **observed** count ≥ 5 at onset and onset + 1, not an expected count. Your approved wording was "events the n ≥ 5 guard can see"; the expected-count wording I first wrote capped even a label-aware detector at 0.86–0.89 pooled recall, below the 0.9 bar. Expected-count recall stays reported. Approve, or revert to expected counts (then E3 cannot pass) | commit `4caefef`; Opus review of PLAN-013 Part A | pending |
| 2 | PLAN-012 | Topic-group list on `spotify_90d` | Each group is one real topic; no crash × shuffle or crash × widget merges | `docs/records/…-eval-e7-grouping.md` (to come) | not ready |
| 3 | PLAN-012 | 30 teacher annotations | Spans, polarity and gists are right | `docs/records/…` (to come) | not ready |
| 4 | PLAN-013 | Shifting themes on real data | Each flagged theme's quotes show a real content shift | E10 record (to come) | not ready |
| 5 | PLAN-010 | Card-state walkthrough and the five §2.1 steps | Screenshots of VERIFIED / PARTIAL / REJECTED / unlabelled cards, topics, Emerging, ask; React and Streamlit | `docs/records/…-frontend-walkthrough.md` (to come) | not ready |
| 6 | PLAN-012 | Round-0 robustness (S5.1) | Tiny noise collapses themes (6/10 seeds on `spotify_90d` → 3 themes). Pick one or more: an HDBSCAN size cap of about 10% of blocks; label-propagation round 0 as the default; consensus over several UMAP seeds; or keep UMAP and make E9's perturbation half a reported figure, with exact same-machine reproducibility as the gate. Each changes S5.1 and needs an E2 re-run | `docs/records/2026-10-21-eval-e9-reproducibility.md` (Review notes) | pending |
| 7 | PLAN-013 / PLAN-006 | E3 after two attempts | Best detector: recall 0.862 [0.83, 0.89] against ≥ 0.9, blip FPR 0.128 against ≤ 0.1, F1 0.75 against EMA's 0.23. Choose: (a) accept E3 as failed, document it, and close PLAN-006 item 2 as failed; (b) approve a third attempt (a ramp-sensitive feature, more than 1,000 validation blips, sign-free gate bounds, new held-out seeds 5000–5063); or (c) amend the bar (ramp onset, persistence window or event density), pre-registered | `docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md` (Review notes) | pending |
