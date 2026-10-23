# Owner review: batched sign-offs (opened 2026-10-21)

Items from the second orchestration loop that need Hao Guo's judgement. The loop keeps working
while they wait; each plan waits only on its own items. Status: **first batch answered 2026-10-21** (items 1, 3, 6, 7 and 8); items 9 and 10 decided (R6, R7). **Third batch answered 2026-10-21** (items 5, 11 and 12); items 2 and 4 are asked again after PLAN-012 change 19. **Fourth batch answered 2026-10-22** (items 2, 13 and 14: R13–R15); item 4 is asked again after a clearer explanation (R16). **Fifth batch answered 2026-10-22** (items 2, 4, 15 and 16: R20–R23); no items remain open.

| # | Plan | Item | What to check | Evidence | Status |
|---|---|---|---|---|---|
| 1 | PLAN-013 / PLAN-006 | E3 guard-eligibility reading | SPEC-001 now scores E3 recall on events with an **observed** count ≥ 5 at onset and onset + 1, not an expected count. Your approved wording was "events the n ≥ 5 guard can see"; the expected-count wording I first wrote capped even a label-aware detector at 0.86–0.89 pooled recall, below the 0.9 bar. Expected-count recall stays reported. Approve, or revert to expected counts (then E3 cannot pass) | commit `4caefef`; Opus review of PLAN-013 Part A | **approved** 2026-10-21 |
| 2 | PLAN-012 | Topic-group list on `spotify_90d` (change 17) | Duplicate merging now puts the 6 ads/Premium groups into 1 and the 3 praise groups into 1; 14 groups become 6, with no crash × shuffle or crash × widget merges. Decide the granularity: (a) one broad ads topic, which includes *paying subscribers hearing podcast ads*, or keep that churn signal apart; (b) *launch/login failure* and *in-app playback glitches* now share a group. Caveat: the 90d result is fragile (it passes only for cuts 0.733–0.771) and not independent of the development data. Independent check on Google Play and Steam: of 8 new merges, 6 join clear duplicates, 1 joins generic praise for two games, and 1 group gains a wrong member (joke "ruined my life" reviews under developer complaints) | `docs/records/2026-10-21-eval-e7-real-data.md` (Results, Review notes, Independent check, Production relabel) | asked 2026-10-21; the owner asked how topics are made (answered: generated, see R12). Asked again after change 19, because a promoted splitter would change the themes. **Asked again 2026-10-22:** change 19 was not promoted, so the list below ("Item 2 detail") is final. **Decided** 2026-10-22 (R15): keep paid-podcast ads apart, and merge topics 8 and 9 unless their member reviews genuinely differ; asked again on the result. **Asked again 2026-10-22 after change 21** (applied as a recorded override, labels relabelled live): see "Item 2 detail (after change 21)". **Signed off** 2026-10-22 (R20) |
| 3 | PLAN-012 | 30 teacher annotations | Spans, polarity and gists are right. The 30 are seeded and stratified (11 train + 4 test per selection half). Note that the teacher splits finer than topic changes: 45% of random-half reviews have two or more points | `data/cache/aspects/spotcheck_30.md` (local, gitignored); `docs/records/2026-10-21-teacher-set.md` (Live annotation) | **approved** 2026-10-21 |
| 4 | PLAN-013 | Shifting themes on real data | Each flagged theme's quotes show a real content shift. The final list (PLAN-013 step 7) is on the final **single-pass** themes, because PLAN-012's splitter was not promoted (item 12). It has 11 themes: 5 on `spotify_90d` and 6 on `spotify_6w`, each read at its own latest scored bucket (Oct 3–19; the data ends Oct 20). E10 passed on synthetic data, but its threshold was calibrated there and flags 18% (90d, 201/1,100) and 29% (6w, 117/408) of real theme-buckets, so judge the list on its quotes | `docs/records/2026-10-21-eval-e10-drift.md`; `docs/records/2026-10-21-temporal-shifting-readout.md` (section "Step 7 re-run on the final single-pass themes"); "Item 4 detail (final)" below | asked 2026-10-21; the owner asked for examples (`docs/records/2026-10-21-shifting-examples.md`), then reported off-topic quotes. Fixed the same day with a quote floor (`docs/records/2026-10-21-shifting-quote-regression.md`), and the examples were regenerated with each day's loose-passage count. Asked again after change 19. **Asked again 2026-10-22** on the same final single-pass themes, with the post-fix quotes in "Item 4 detail (final)". 2026-10-22: the owner asked for a clearer explanation (R16); explained in-session and asked again. The purity pass (R14) will change the list. **Asked again 2026-10-22 after the purity pass and change 14's tighter rule:** see "Item 4 detail (after purity)". **Signed off** 2026-10-22 (R21) |
| 5 | PLAN-010 | Card-state walkthrough and the five §2.1 steps | Screenshots of VERIFIED / PARTIAL / REJECTED / unlabelled cards, topics, Emerging, ask; React and Streamlit | `docs/records/2026-10-21-frontend-walkthrough.md`; screenshots in `data/cache/walkthrough/` (local, gitignored) | **approved** 2026-10-21 (R10) |
| 6 | PLAN-012 | Round-0 robustness (S5.1) | Tiny noise collapses themes. All four options were measured over 10 noise seeds on both datasets, and none passes E9's bar (every seed ARI ≥ 0.95) with usable themes: exact kNN + 10% HDBSCAN size cap gives 19/19 themes, largest share ≤ 12%, and ARI 0.62–0.81 with no collapses; label propagation passes only by producing 2–3 themes; consensus of 5 still collapses and is 5–8× slower; the baseline collapses on 2/10 (6w) and 6/10 (90d) seeds. **Recommended:** exact kNN + size cap as S5.1's round 0, keep same-machine cold/warm sameness as the E9 gate, report the perturbation ARI as a figure, and add a collapse guard (every seed: largest share ≤ 0.2, theme count within ±25% of the control). Adopting it amends S5.1, re-runs E2, and needs the rebuild + relabel (about 70 calls). Choose: accept the recommendation, keep the baseline with a reported-only figure, or another option | `docs/records/2026-10-21-eval-e9-reproducibility.md` (second attempt and its Review notes) | **decided** 2026-10-21: exact kNN + size cap |
| 7 | PLAN-013 / PLAN-006 | E3 after two attempts | Best detector: recall 0.862 [0.83, 0.89] against ≥ 0.9, blip FPR 0.128 against ≤ 0.1, F1 0.75 against EMA's 0.23. Choose: (a) accept E3 as failed, document it, and close PLAN-006 item 2 as failed; (b) approve a third attempt (a ramp-sensitive feature, more than 1,000 validation blips, sign-free gate bounds, new held-out seeds 5000–5063); or (c) amend the bar (ramp onset, persistence window or event density), pre-registered | `docs/records/2026-10-21-eval-e3-temporal-gate-profiled.md` (Review notes) | **decided** 2026-10-21: (a) accept as failed |
| 8 | PLAN-012 | E8 boundary bar (after 2 attempts) | Train-CV boundary F1, with 0.7 as the `[assumed]` bar (hit = a cut within one word of a teacher boundary): **0.39** for the registered rule (duplicate-cut suppression; false splits 4.1%); 0.44 for (a), an unweighted model with a CV-chosen threshold (4.5%); 0.44 for (c), polarity-change boundaries only (0.7%). The top-8 candidate ceiling is 0.92, so the shortfall is the model's discrimination. The gain gate cuts false splits about 4×, at about 0.05 F1. Choose: (1) relax E8 to about 0.40–0.44, keeping the registered rule or adopting (a); (2) redefine teacher boundaries as polarity changes only, as in (c); (3) approve new boundary features or a stronger model (a new change and CV round); (4) keep the splitter out (`--no-split`) and rely on change 11's span attribution. The one-time test scoring waits for this decision and the rebuild. A dry run of the registered rule on real data is below | `docs/records/2026-10-21-eval-e8-splitting.md` (Review notes, attempts 1 and 2); `docs/records/2026-10-21-two-pass-pipeline.md` (Dry run) | **decided** 2026-10-21: (3) new features or model |
| 9 | PLAN-012 | Round-0 size cap: compact-topic risk (informational) | R3's 10% cap keeps Spotify from collapsing, but HDBSCAN rejects any compact topic larger than 10% of the blocks whole, as noise (the Gaussian-blob test drops from 8/8 to 6/8; no Spotify theme is lost). I added one guard you didn't ask for: the cap is skipped when it is below the cluster floor (under 80 blocks), where it made every block noise. Measured results are unchanged. Choose: keep R3 as is with that guard, or approve a stronger guard (keep a node rejected only for the cap when it has no selected descendants), which amends S5.1 again and re-runs E2 and E9 | `docs/records/2026-10-21-eval-e9-reproducibility.md` (Review notes, third attempt) | decided (R6) |
| 10 | PLAN-012 | E8 after change 16 | The stronger student reached TRAIN-CV F1 **0.53** (precision 0.63) with 6.7% false splits, against 0.7 and 5%. The review shows it is already on its own best trade-off (0.53 at ≤ 5%), and the levers left for a second attempt gave no gain. Even oracle knowledge of which reviews have several points gives only 0.61: the teacher splits only about half of sentence ends. A second attempt was not run. Choose: (1) relax E8 to about 0.50 and harden attempt 1 (stricter inner false-split target, cheaper candidate pool); (2) target polarity-change boundaries only (about 0.55 expected, a different goal); (3) measure teacher test-retest agreement on about 100 TRAIN reviews (a few Gemini calls) to find the real ceiling; (4) keep the splitter out (`--no-split`) and rely on change 11's span checks. Any option that splits needs a retrain on the rebuilt groups first | `docs/records/2026-10-21-eval-e8-splitting.md` (Review notes, change 16) | decided (R7) |
| 11 | PLAN-012 | Teacher v2: 30 annotations (10 per source) | Spans, polarity and gists are right on Spotify, Google Play and Steam reviews. Teacher v2 uses the v1 guideline: no revised guideline beat it on agreement (change 18b). It holds 500 reviews per source (350 train / 150 test), and Steam reviews over 1,000 characters are out of scope | `data/cache/aspects_v2/spotcheck_owner_30.md` (local, gitignored); `docs/records/2026-10-21-eval-e8-splitting.md` (Teacher v2 selection, Live annotation); `docs/records/2026-10-21-teacher-guideline-v2.md` | **approved** 2026-10-21 (R11) |
| 12 | PLAN-012 | E8 after change 18 (the last allowed attempt) | Teacher v2 (three sources, 1,050 TRAIN reviews) and the fast-score pool (ceiling 0.96) did not lift the splitter. Source-stratified CV boundary F1 is **0.49** (precision 0.67, recall 0.39) with 5.0% false splits, against 0.7 and 5%. Trained without Steam, the model falsely splits **7.1%** of Steam's single-point reviews (the LOSO gate is 5%). Not promoted: no TEST scoring and no deployment. The three students so far reached 0.39, 0.53 and 0.49. Neither the pool nor teacher noise (test-retest 0.84) is the limit: at about 5% false splits the student finds only about 40% of teacher boundaries. Spotify therefore stays single-pass (`--no-split`), so learned cuts stay dormant; change 11's span checks still apply to the existing multi-block records. Choose: **(1) accept E8 as failed** and close PLAN-012 single-pass (recommended): the two-pass runner stays as tested infrastructure, and the two-pass §8 item closes as not deployed; (2) relax E8 to about 0.45–0.50 F1 and waive the Steam LOSO gate, then score this artifact on TEST once and deploy only if it passes the relaxed bar (a new pre-registration first); (3) a third splitter change with a different model class, for example a fine-tuned token classifier (a new change with its own CV round, several CPU hours) | `docs/records/2026-10-21-eval-e8-v2.md` (Attempt 2: registered v2 training) | **decided** 2026-10-21: (3) third attempt, PLAN-012 change 19 (R9) |
| 13 | PLAN-012 | E8 after change 19 (the third attempt, a different model class) | A fine-tuned token classifier (`all-MiniLM-L6-v2`, 8 epochs) was trained once on teacher v2, as registered. Source-stratified CV boundary F1 is **0.40** (precision 0.78, recall 0.27) with **5.3%** false splits, against 0.7 and 5%. Steam fails its transfer gate again (5.9%; Google Play and Spotify pass at 0%). Not promoted: no TEST scoring and no deployment, and Spotify stays single-pass. The four students reached 0.39, 0.53, 0.49 and 0.40: a different model class did not move the frontier, where at about 5% false splits a student finds only 27–40% of teacher boundaries. Choose: **(1) accept E8 as failed** and close PLAN-012 single-pass (recommended): §8 item 3 (E8) closes as failed and item 4 (two-pass `run.json`) as not deployed, both by owner decision, as R4 did for E3. The splitter code and the two-pass runner stay as tested, unpromoted infrastructure; (2) a fourth attempt, which needs a new idea first (the model, data size and teacher noise are each ruled out), with its own pre-registration and several CPU hours | `docs/records/2026-10-21-eval-e8-v3.md` ("Registered v2 training") | **decided** 2026-10-22: (2) fourth attempt, PLAN-012 change 22 (R13); the idea is chosen with the owner |
| 14 | PLAN-012 | Theme membership purity pass (deferred by the owner until change 19) | Some themes hold loosely attached reviews: half of the "Excessive Ads Between Songs" members were noise before R3/R6, and the "you never have the lyrics" review is still a member. Shifting quotes already skip each theme's least typical quarter, and insight-card quotes are verified citations, which were on-topic throughout. Choose: **(a) no purity pass** (recommended): themes and every passed evaluation stay as they are; the remaining effect is that loose members count toward a theme's size and trend; (b) a purity pass: members below a closeness floor go back to noise. That changes every theme, so E2, a relabel (about 70 live Gemini calls), E7, E9 and PLAN-013 step 7 must re-run, and items 2 and 4 are asked again on the new themes | `docs/records/2026-10-21-shifting-quote-regression.md` ("Left open"); PLAN-012 §7 | **decided** 2026-10-22: (b) run the purity pass, PLAN-012 change 20 (R14) |
| 15 | PLAN-012 | Purity spot-check (R19) | Gemini checked each theme's least typical quarter against its verified label. Off-topic reviews went to noise: 1,342 on `spotify_6w` and 3,095 on `spotify_90d`, out of 38.5% and 40.7% of candidates judged off-topic. Re-ask agreement κ is 0.79 / 0.74. Each file holds 30 judgements (15 removed, 15 kept), verbatim. Check that the removed ones are really off-topic and the kept ones on-topic | `data/processed/spotify_6w/purity_spotcheck.md`; `data/processed/spotify_90d/purity_spotcheck.md`; `docs/records/2026-10-22-theme-purity.md` ("Live results on Spotify") | **approved** 2026-10-22 (R22) |
| 16 | PLAN-012 | E8 after change 22 (the learning curve, then the larger encoder; R18) | **More data:** gap ranking improves (AP 0.50 → 0.67), but capped F1 does not rise (0.38–0.52). **A larger encoder (bge-base):** capped F1 0.536 against 0.379, with an interval crossing zero, and uncapped F1 0.697 against 0.671. That is no material gain by the pre-registered rule, and no case for TEST. In every variant, including an average of both models, the best F1 *with no false-split limit* is about 0.70. E8 needs ≥ 0.7 *after* the 5% limit, measured honestly per source. The false splits come from about 25–40 single-topic reviews holding near-certain cuts, most of them spurious (no teacher label error was found). Choose: **(1) accept E8 as failed** and close PLAN-012 single-pass (recommended): §8 item 3 closes as failed and item 4 as not deployed, as R4 did for E3; (2) one last cheap student attempt: a review-level "is this multi-topic?" gate plus fewer epochs. It is registered and TRAIN-only, and stops unless development uncapped F1 is clearly above 0.75; (3) Gemini as the splitter (your stated last resort). This means a new pre-registration and annotating every review to be split. The 6-week set is almost a subset of the 90-day set, so that is about 38,700 distinct Spotify reviews: roughly 1,300 free-tier calls at 30 reviews per call, possibly over more than one day of quota. Google Play and Steam need their own calls, plus their purity pass first (about 530 calls) | `docs/records/2026-10-22-eval-e8-v4-learning-curve.md`; `docs/records/2026-10-22-eval-e8-v4-encoder-probe.md` (both with "Independent review" sections) | **decided** 2026-10-22: (1) accept E8 as failed; PLAN-012 closed single-pass (R23) |

## Decisions, first batch (2026-10-21)

Hao Guo answered through the in-session question on 2026-10-21:

- **Item 1 approved.** E3 recall is scored on events with an observed count ≥ 5 at onset and onset + 1; expected-count recall stays reported.
- **Item 3 approved.** The 30 teacher annotations are right.
- **Item 6: exact kNN + 10% HDBSCAN size cap** becomes S5.1's round 0.
  - Same-machine cold/warm sameness stays the E9 gate.
  - The perturbation ARI is reported as a figure.
  - A collapse guard is added: on every seed, largest share ≤ 0.2 and theme count within ±25% of the control.
  - This amends S5.1 and re-runs E2. The rebuild and relabel follow.
- **Item 7: (a) E3 is accepted as failed and documented.** PLAN-006 §8 item 2 and PLAN-013 §8 item 1 close as failed.
- **Item 8: (3) new boundary features or a stronger model**, as a new change with its own pre-registered CV round. E8's 0.7 bar is unchanged.

## Decisions, second batch (2026-10-21)

Hao Guo answered through the in-session question on 2026-10-21:

- **Item 9: the stronger guard.** A cluster that the cap rejects and that has no selected descendant is kept. S5.1 is amended again; E2 and E9 re-run.
- **Item 10: align the teacher, widen the data, retrain.** Cut labelling is made more consistent (a cross-model comparison first), reviews come from more Google Play apps and from Steam games, and the splitter is retrained. Reviews with several points stay the goal.
- **Duplicate themes (owner question).** Not fixed yet: ads/Premium variants span about 6 groups on `spotify_90d`, against E7's ≤ 2. PLAN-012 change 17 targets it.

## Decisions, third batch (2026-10-21)

Hao Guo answered through the in-session question on 2026-10-21:
- **Item 12: a third splitter attempt** with a different model class (R9). It becomes PLAN-012 change 19.
- **Item 5 approved:** the walkthrough is signed off (R10).
- **Item 11 approved:** the teacher v2 spot-check (R11).
- **Items 2 and 4: questions instead of answers.**
  - Item 2: how are topics made? They are generated (R12).
  - Item 4: examples, now in `docs/records/2026-10-21-shifting-examples.md`.

  Both are asked again after change 19, on whichever themes are final.

## Orchestrator decisions on change 19 (2026-10-22, for information)

The review of change 19 passed with minors. Two choices were made without asking, because neither changes an owner decision and both were settled before any v2 annotation was read. They are recorded in `docs/records/2026-10-21-eval-e8-v3.md` (Amendment 1).
- **The threshold grid was refined before the single registered attempt.** The fine-tuned model's probabilities cluster just below 1, where the grid had only 0.98, 0.99 and "no cut". The 3.5% false-split cap fell between those steps, and the 8-epoch variant's F1 of 0 most likely came from that, not from the model. Both development variants are re-run on v1 TRAIN with a finer grid. This makes the attempt test the model class, not the grid.
- **The Spotify group space is the current generation.** The registration had copied change 18e's pass-1 digests, but Spotify's labels and groups were rebuilt since (the records, themes and embeddings are identical). The token model reads raw text only, and the space only marks the dataset as seen and picks the TEST synthetic-join pairs. The current digests are registered instead of rebuilding pass 1. That keeps the served generation intact, and it is the space the two-pass deploy would run on.

## Item 2 detail (after change 21): `spotify_90d` topics, 2026-10-22

Change 21 applied R15 to the purified themes as a recorded override (`themes/group_overrides.py`). No general rule could tell these pairs apart from merges you accepted: almost any two themes' reviews look separable to a classifier. All 11 topic labels are VERIFIED (relabelled live). Record counts per member theme:

1. **Enjoyment of Music and Song Selection**: 1 theme (2,955).
2. **Praise for Best Music Streaming App** (your old topics 8 and 9, merged; 3 themes):
   - Best Music App Praise (2,651);
   - Appreciation for Spotify Streaming and Music Discovery (2,295);
   - Best Music Streaming App (264).
   Their central reviews say the same thing ("I love Spotify", "best music app"), so they were merged.
3. **AI DJ and AI-Generated Music Concerns**: 1 theme (228).
4. **Excessive Ads and Restrictions Without Premium** (6 themes):
   - Frustration Over Mandatory Premium Subscription (1,688);
   - Excessive and Irritating In-App Advertisements (1,551);
   - App Has Too Many Ads (350);
   - User Frustration With Ads and Premium Prompts (1,474);
   - Excessive Ads and Free Tier Feature Restrictions (1,667);
   - Excessive Ads and Restrictions Without Premium (3,621).
5. **Frustration with the New Spotify Widget**: 1 theme (262).
6. **App Playback Stoppage and Glitches**: 1 theme (1,367).
7. **Ads During Podcasts Despite Paying Premium**: 1 theme (543), now its own topic (R15).
8. **Excessive and Frequent Advertisements Disrupting Music Listening**: 1 theme (322).
9. **Ineffective shuffle repeatedly playing same songs**: 1 theme (281).
10. **Positive User Praise and Appreciation** (2 themes): Positive User Praise and Appreciation (2,308); High User Praise and Recommendations (1,755).
11. **App Unusable After Updates Despite Reinstalling**: 1 theme (1,811).

**What else changed since you last saw the list** (from the purity pass, not from change 21):
- **Crashes:** post-update unusability (11) and in-app playback glitches (6) are now apart; your earlier point (b) no longer applies. Crash, shuffle and widget stay apart.
- **Ads:** "Requirement to Purchase Premium" joined the main ads topic (now "Frustration Over Mandatory Premium Subscription"), and "Excessive Ads Between Songs" (8) left it. That is 2 ads/Premium topics, within E7's limit of 2; the podcast topic is outside that count by your decision.
- **Praise** is now in 3 topics (1, 2 and 10).

**Caveat on topic 7 (review finding M1).** Its label overstates its reviews. By keyword count, 90% mention podcasts, but only about a third are paying users complaining about podcast ads. The rest are podcast playback bugs, the video toggle, transcripts and recommendations. The label is still VERIFIED, because the reviews it cites do say that. So topic 7 is really "podcast experience", with paid-podcast ads its most common complaint.

**To decide:**
- **(a) Sign off this list as is** (recommended). Topic 7's caveat is recorded.
- **(b) Sign off, but split topic 7** into paid-podcast ads and other podcast problems. That is a new theme-level change: a split of that one theme, a relabel (a few live calls), and E7 and E9 re-run.
- Or name any other merge or split, for example praise topics 2 and 10.

## Item 2 detail: `spotify_90d` topic groups before purity and change 21 (single-pass, change 17 attempt 2; superseded by the list above)

There are 10 topics, and every topic label is VERIFIED. Member themes are listed with their record counts.

1. **Excessive Ads and Free Tier Restrictions** (7 themes):
   - Ads During Podcasts Despite Paying Premium (706);
   - Excessive Ads Between Songs (365);
   - App is Good Despite Excessive Ads (1,718);
   - Excessive and Annoying Advertisements in App (437);
   - User Frustration with Excessive Ads and Premium Restrictions (1,764);
   - Excessive Ads and Free Tier Restrictions (1,949);
   - Excessive Ads and Restrictions Without Premium (3,916).
2. **Requirement to Purchase Premium Subscription**: 1 theme (1,920).
3. **App Crashing and Playback Failures Following Updates** (2 themes):
   - App Unusable and Buggy After Recent Updates (2,152);
   - App Glitches and Song Playback Issues (1,510).
4. **Discontent with New Widget Update**: 1 theme (289).
5. **Shuffle Repeatedly Plays the Same Songs**: 1 theme (336).
6. **Mixed Feedback on AI Features and DJ**: 1 theme (248).
7. **Enjoyment of Music and Favorite Songs**: 1 theme (3,098).
8. **Appreciation for Spotify Music Streaming**: 1 theme (2,381).
9. **Appreciation for Music Streaming App Experience** (2 themes):
   - Best Music App for Listening (2,951);
   - Best Music Streaming App (294).
10. **Positive App Feedback and Recommendations** (2 themes):
    - Positive User Feedback and Love for App (2,458);
    - App Praise and Recommendations (1,829).

**To decide:**
- **(a) Ads.** Paying subscribers who hear podcast ads (the churn signal) now sit inside the broad ads topic. "Requirement to Purchase Premium" stays separate, which makes 2 ads/Premium groups, within E7's limit of 2.
- **(b) Crashes.** Post-update crashes and in-app playback glitches share one group. Crash, shuffle and widget themes stay apart.
- **Praise.** It is spread across 4 groups (topics 7–10).

Approve this granularity, or say which merges or splits you want.

## Item 4 detail (after purity): Shifting themes, 2026-10-22

Full before/after quotes: `docs/records/2026-10-22-shifting-after-purity.md`.

- **What changed:**
  - purer themes (R19);
  - change 14's rule: a day counts only if at least half its reviews individually agree with the move (R17).
- **Flagged theme-days:**
  - `spotify_90d`: 201 of 1,100 (18%) → **9 of 1,050 (0.9%)**;
  - `spotify_6w`: 117 of 408 (29%) → **15 of 380 (3.9%)**.
- **Shifting themes now: one per dataset,** the same theme and day: "Best Music Streaming App", 2026-10-13. Its new quotes ("Exceptional streaming and excellent song recommendations"; "the best app for streaming songs, and also u can download stats fm…") repeat the earlier praise, so it reads as a **false flag**.
- **The two flags judged real on 2026-10-21 no longer fire:**
  - **Anger at AI being forced:** 3 of 7 reviews that day, fewer than half. This is the disclosed limit: a minority shift cannot be flagged.
  - **The podcast playback breakage:** after purity, its gate score fell below 0.5.
- **Choose:**
  - **(a) Sign off as is** (recommended): the detector is now conservative and rarely false-alarms, but it misses minority shifts. Both limits are recorded, and E10 stays as recorded.
  - **(b) A new change** to recover minority shifts: a "minority cohesion" test that flags when a cohesive subset of a day's reviews, not the majority, moves together. Pre-registered on synthetic data with a new minority-shift benchmark type, then read on these datasets.
  - **(c) Revert to the old rule:** more false flags (18–29% of theme-days before purity).

## Item 4 detail (final): Shifting themes, single-pass

- **Source.** The frozen E10 model (θ = 0.1, calibrated on synthetic data) on the final single-pass themes, with labels from the final `labels.jsonl`.
- **Readout.** Each theme is read at its own latest scored bucket, which the cards show as "Shifting · as of <date>". The data ends 2026-10-20.
- **Quotes.** Each row shows the top-ranked quote after the 2026-10-21 quote floor, cut to 15 words or fewer where marked "…". Quotes come only from the theme's tighter three quarters. "Loose" counts that day's passages from the theme's least typical quarter, which are not quoted. Where it is half or more, the flag may rest on loosely attached reviews.
- **Full examples**, with each theme's earlier typical quotes, all three new quotes and the quotes before the fix: `docs/records/2026-10-21-shifting-examples.md`. Full payloads: `docs/records/2026-10-21-temporal-shifting-readout.md` (Step 7 section).

| Dataset | Label | As of | p | Loose / day | Top quote |
|---|---|---|---|---|---|
| spotify_90d | Mixed Feedback on AI Features and DJ | 2026-10-03 | 0.95 | 4 / 7 | "Good selection of music, but far too much ai. Also starting to get bloated with …" |
| spotify_90d | Best Music Streaming App | 2026-10-13 | 0.98 | 4 / 6 | "Exceptional streaming and excellent song recommendations 👌👌👌" |
| spotify_90d | Excessive Ads Between Songs | 2026-10-18 | 0.91 | 2 / 6 | "Adds play more than music" |
| spotify_90d | Excessive and Annoying Advertisements in App | 2026-10-18 | 0.90 | 3 / 9 | "good but not fully satisfied" |
| spotify_90d | Discontent with New Widget Update | 2026-10-19 | 0.65 | 0 / 8 | "Bring back 4x1 widget. Resize not working. Android 13" |
| spotify_6w | Best Music Streaming App Feedback | 2026-10-13 | 0.998 | 3 / 5 | "Exceptional streaming and excellent song recommendations 👌👌👌" |
| spotify_6w | Great App for Music and Podcasts | 2026-10-14 | 0.75 | 1 / 5 | "best music and podcast listening app been using it from years now" |
| spotify_6w | Offline Listening and Downloading Feature Requests | 2026-10-16 | 0.99 | 1 / 7 | "it's good music yes, but with out data,,, when I don't have data" |
| spotify_6w | Ads and Playback Issues During Podcast Listening | 2026-10-18 | 0.66 | 3 / 7 | "Further, my "queue is filled with old episodes I've already listened to. Now, when there …" |
| spotify_6w | App Has Too Many Ads | 2026-10-18 | 0.92 | 0 / 6 | "good but not fully satisfied" |
| spotify_6w | AI Music and Recommendation Dissatisfaction | 2026-10-19 | 0.996 | 1 / 5 | "I tried to add queen to my favorite list and so far I've heard 5 …" |

The widget theme, the one known real event, is quoted entirely from on-topic reviews. Two ads themes still rank the generic "good but not fully satisfied" first; their second and third quotes are in the examples file.

Approve the list, or name the themes whose quotes do not show a real shift.

## Item 4 detail: Shifting themes (pre-rebuild preview, superseded by the final list above)

This list comes from the frozen E10 model on today's pre-rebuild memberships (commit `022e210`). The threshold θ was calibrated on synthetic data and flags 20% (`spotify_90d`) and 31% (`spotify_6w`) of real theme-buckets.

Each theme is read at its own latest scored bucket, so the readout date can be before the data's last day. The cards say "Shifting · as of <date>".

The ranked quotes are the blocks nearest the new centroid and farthest from the old memory. For the two ads themes they are generic praise. That reflects loose membership, not a new complaint; the review checked it numerically.

The list is re-run after the rebuild. Please judge that re-run list, not this one.

| Dataset | Theme | Label | As of | p |
|---|---|---|---|---|
| spotify_90d | `th_07c84b34afc85f2c` | App Crashing and Failing to Load | 2026-10-19 | 0.56 |
| spotify_90d | `th_0fd25c1635a510f4` | Excessive and Annoying Advertisements in App | 2026-10-18 | 0.88 |
| spotify_90d | `th_4df2a40be5f93963` | AI DJ and AI Feature Feedback | 2026-10-03 | 0.96 |
| spotify_90d | `th_61fca6078458a1b9` | Appreciation for Music App Despite Frequent Ads | 2026-10-18 | 0.87 |
| spotify_90d | `th_917400b34fb33c5d` | Best Music Streaming App Feedback | 2026-10-13 | 0.97 |
| spotify_6w | `th_15fc823da3204e8f` | Spotify Premium Value and Experience | 2026-10-18 | 0.90 |
| spotify_6w | `th_3a26bd0f1653e9cc` | Excessive and Annoying Ads | 2026-10-18 | 0.93 |
| spotify_6w | `th_7c53004f6a3e5316` | Frustration with Podcast Ads and Playback | 2026-10-18 | 0.71 |
| spotify_6w | `th_bcd00ad9221e0e98` | Best Music Streaming App Feedback | 2026-10-06 | 0.93 |
| spotify_6w | `th_d12228223c77fce0` | Unable to Log In After Recent App Update | 2026-10-18 | 0.60 |
| spotify_6w | `th_fe02cf340ee94c4b` | Great App for Music and Podcasts | 2026-10-14 | 0.74 |

## Item 8 detail: what the registered splitter would cut (dry run)

This is a dry run of the attempt-2 splitter on a scratch copy of `spotify_90d`, using today's pre-rebuild groups. Nothing in `data/processed/` changed.

- **Volume.** It cuts 6,347 of 37,084 countable reviews (17.1%), with 10,497 cuts in all. The block count rises from 42,578 to 53,075.
- **Named real cases.** It cuts `thank you to the devs for the help. app is working once again` after "thank you to the", which should be no cut. It leaves `nice songs but too much adds` whole, which should be cut.
- **Seeded sample (10 reviews, seed 42).** About half the cuts land on real topic or polarity changes, for example "it's so good | but it's so many ad". The rest are mid-phrase, for example "Just a little | expensive", "I didn't download | it sooner" and "a black | screen".

The cut quality matches the train-CV F1 of about 0.4. If you choose option 4, the pipeline runs single-pass with a recorded FALLBACK.

E8's mixed-themes bar ("fewer themes with ≥ 30% of member blocks of the opposite polarity") may also be degenerate. On the same pre-rebuild pass 1, the pinned polarity student finds 1 mixed theme among 32 and none among the top-level themes, so pass 2 can only improve on it by going from 1 to 0. Separately, change 10 moves any split span whose polarity differs from its theme's. An estimated 40% of split parts differ, and 275 of them are neutral or mixed, which no theme takes, so they would go to noise. If you keep the splitter (options 1 to 3), consider whether neutral or mixed spans should stay with their theme.
