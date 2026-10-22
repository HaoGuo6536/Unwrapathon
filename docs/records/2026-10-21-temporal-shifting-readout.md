# PLAN-013 change 9 — real Shifting readout

## Pre-registration (before real-data execution)

Registered on 2026-10-21 after discovery at 13:30 UTC, before running any
new readout on real data. Authority: owner's change-9 task; PLAN-013 changes
6–9, section 4 steps 5 and 7; SPEC-001 S6–S8 and S10.
Discovery HEAD: `108593c4959c15cfc34ac10de7ac84719ef04a52`, branch main.

### Fixed design

- Reuse frozen `centroids.build_centroid_series` and `vector_gate.run_vector_gate`
  without editing their sources. Select top-level themes only, slice the stage's
  existing bucket grid to those rows, and retain all countable dataset traffic.
  This is the E10 real export's pooled, equal-theme-bucket burn-in centring:
  first 14 calendar buckets, distinct countable n >= 5, raw normalised mean of
  countable member-block embeddings, then subtract the shared centre. Children
  never influence the reference. No centroid export or embedding is rewritten.
- Load only `data/cache/drift/v2/vector_params.json`, verifying exact bytes against
  E10 attempt 2's recorded SHA-256
  `3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf`.
  Use `models.vector.params`; no training, threshold changes or fallback model.
- Read at each theme's latest defined **scored** bucket (the gate's active mask).
  Burn-in and first-observation initialisation have no finite score. Trailing
  undefined buckets do not erase the last defined readout; no scored bucket
  yields null. Shifting is the frozen gate's p >= .5 on two consecutive defined
  observations, ending at that bucket; gaps carry qualification, not flags.
  Include delta, p, shifting, all shifting_buckets, bucket, model_sha256,
  threshold_source=`synthetic_e10`, and quotes. Children always get null.
- Quotes: from countable member blocks in the readout bucket only; rank descending
  by cos(block-centre, c_t) minus cos(block-centre, m_{t-1}), with block_id as
  deterministic tie-break. Use the carried pre-update memory, never m_t.
  Ordinary cosine is zero for a zero-norm pair. Take up to three eligible blocks.
  **Superseded on 2026-10-21:** since the owner's report of off-topic quotes, only members at or
  above the theme's 25th-percentile closeness to its centre are eligible, and each entry counts
  `day_blocks` / `loose_blocks`. The quote lists below predate that fix; see
  `docs/records/2026-10-21-shifting-quote-regression.md` and the regenerated
  `docs/records/2026-10-21-shifting-examples.md`.
- Existing Block offsets address normalised `content`, not `content_raw`.
  Map the exact span to raw using non-whitespace canonical-decomposition character
  positions (excluding ingestion's stripped zero-width characters), validate the
  whole raw/content and raw-span/block normalisation matches, and fail closed on
  inconsistent offsets/text. This preserves repeated-span occurrence identity.
  Return only literal raw substrings, trimmed at a complete whitespace-delimited
  word at <= 240 characters, without ellipses or normalisation. Skip quotes
  failing the existing model-free verifier (including its 25-character minimum).
  No badge is inferred from a Shifting flag.
- Missing/hash-mismatched model or missing embeddings/IDs yields null for all
  themes and a FALLBACK. Malformed inputs also fail closed for this optional
  readout. Record verified model hash (null if unverified), threshold source,
  latest-readout shifting theme count and flagged/defined scored theme-bucket
  counts and share in `meta.drift`. A zero denominator yields null share.
- Add keys only to temporal theme rows/meta; keep `_build_states`, scalar
  detector/parameters, all state arrays and diagnostics unchanged. Runtime seconds
  necessarily varies; any new FALLBACK is appended to the existing fallback list.
- `RunTheme.drift` is optional with a typed ThemeDrift/quote payload; legacy
  temporal and run snapshots yield null. Existing API projections already carry
  this key unchanged; test all three endpoints rather than refactor them.
  Topics receive no drift fields. React and Streamlit detail views show
  “Why Shifting” with literal text quotes, IDs and a synthetic-threshold caveat.
- The six-record run fixture cannot satisfy the 14-bucket/n>=5 detector. Add an
  explicitly illustrative drift payload through `make_dataset`'s temporal stage
  fixture path, then regenerate via build_run/write_run, not by hand. Its quote
  comes from the fixture's countable member block. This is schema/UI test data,
  not a detector result.

### Real run and reporting protocol

Run `run_stage(dataset)` with defaults, no at or alternate scalar artifact, for
spotify_90d and spotify_6w. Hash dataset.json, records.jsonl, themes.jsonl,
block_embeddings.npy, block_ids.txt and labels.jsonl before/after; also preserve
hashes of the deployed scalar model, frozen E10 sources/model, and existing
run.json. Compare legacy temporal output against the pre-change stage at the
same inputs (excluding seconds), and inspect written temporal.json. Do NOT
rebuild either real run.json. Report every latest-readout shifting theme's label
from the final labels.jsonl attempt, delta/p, bucket and complete quote payload.

The synthetic-calibrated theta is NOT a validated real-data threshold: E10's
review measured 20–31% flagged defined real theme-buckets. These are exploratory
within-theme readouts on pre-PLAN-012-rebuild whole-window memberships, not
verified semantic change or migration across themes. No real-data tuning is
performed. Owner sign-off remains open. Re-run this step after PLAN-012's rebuild
as required by PLAN-013 section 4 step 7.

### Impact checks

Repository binding: Unwrapathon, root
`C:/Users/Hao Guo/Documents/CodingProjects/Unwrapathon`.
`.gitnexus/meta.json` index commit matches discovery HEAD. `gitnexus status -r`
rejects -r in this CLI; freshness was read directly from that metadata instead,
without a global/default-repository query or index write.

| Symbol | Graph risk / impacted | Effective risk and action |
|---|---|---|
| temporal.run_stage | LOW / 2 | Add optional readout only |
| _build_states | HIGH / 5 | Warned; leave untouched |
| build_run | LOW / 1 | HIGH schema path; warned before edit |
| RunTheme | LOW / 3 | HIGH schema contract; warned before edit |
| create_app | zero / 0 | UNKNOWN; AST confirms serve/tests; leave unchanged |
| Streamlit render_detail | LOW / 2 | Detail-only addition |
| React ThemeDetail | zero / 0 | UNKNOWN; AST confirms Shell and tests |
| TypeScript Theme | MEDIUM / 14 | Add backward-compatible optional fields |
| fixture make_dataset | zero / 0 | UNKNOWN; AST confirms dataset and group/embed tests |

AST searches confirmed definitions/usages including dynamic stage dispatch.
`head_features` is CRITICAL and untouched. Planning documents, the other agent's
FGDN files/cache, reference repos and verifier sources are outside edit scope.

## Execution results

Executed 2026-10-21T13:40:49.697199+00:00 to 2026-10-21T13:40:53.509761+00:00.
Actual execution HEAD (before and after):
`e3eb3a32f76252c59f38d2db45e40d5bd21794ce`. Another agent advanced HEAD;
this task made no commits. Original pre-registration bytes, before adding these
results, SHA-256: `8eb5bb063d1506b3f0625460504e531ced14bd5a57bf3557645dc3fc7c709dd4`.

The default `run_stage(dataset)` wrote and read back both temporal.json files.
The pre-change stage from discovery HEAD was also executed with its JSON writer
intercepted in memory. Both previous on-disk snapshots and both new snapshots,
after removing only drift additions and runtime seconds, equal that baseline.
Thus all legacy theme rows, scalar states, deployed gate parameters, diagnostics
and fallbacks were preserved. Neither snapshot contains meta.at. No real run.json
was rebuilt. All input/protected hashes below matched before and after execution.

| Dataset | Shifting at each theme's latest defined readout | Flagged / defined scored theme-buckets | Share | Verbatim quotes checked |
|---|---:|---:|---:|---:|
| spotify_90d | 5 | 229 / 1129 | 20.2834% | 15 |
| spotify_6w | 6 | 116 / 377 | 30.7692% | 18 |

The denominator is the vector gate's active/scored mask, excluding burn-in,
initialisation and n<5. History counts sum exactly to the numerator. Children
are null. All 33 quotes pass the existing model-free verifier, are literal raw
substrings <=240 characters and come from countable member blocks in their
readout bucket. No drift fallback occurred. Existing spotify_90d scalar
fallbacks remain: e out of training range and 56.1% memory frozen; spotify_6w
has no fallbacks. The deployed scalar source remains `trained` on both.

Important: latest **per-theme defined readout** is not necessarily the latest
calendar bucket (89 for spotify_90d, 42 for spotify_6w). The dates below make
staleness explicit. These flags do not claim “shifting today”. The synthetic
theta and pre-rebuild memberships remain unvalidated for real semantic change;
the ads-theme quotes in particular illustrate loose memberships. Do not infer
owner approval or a verified-change badge from these outputs. Re-run after
PLAN-012's rebuild (PLAN-013 section 4 step 7), then seek owner sign-off.

### spotify_90d — full shifting list

Each quote's block ID is its listed record ID plus `:0`, except where noted.
Quotes below are copied verbatim, without correcting spelling or punctuation.

1. `th_07c84b34afc85f2c` — App Crashing and Failing to Load
   - Bucket 88, 2026-10-19; delta=0.11264839932929283; p=0.563001212317839.
   - `22f35615-2a4d-5a2e-82db-c6c0baeb5c45`, score=0.11316348040190105:
     > Speed of App became super bad!
   - `fbb6093b-2d67-5263-a54a-4e21d067e343`, score=0.1108253186624929:
     > Awful optimization for android, customer service does not solve your issue
   - `2d5fc950-78d3-5a97-9ce8-b7d4d06b1116`, score=0.09324727582685888:
     > Super slow, buggy, often not working. stop vibe coding and actually fix this wreck
2. `th_0fd25c1635a510f4` — Excessive and Annoying Advertisements in App
   - Bucket 87, 2026-10-18; delta=0.19913353017477065; p=0.8792848584771724.
   - `c7c3be5d-f904-59c8-883b-509c63b51bea`, score=0.27027251960553117:
     > app is frustrating at times. good overall.
   - `7ef38ab1-a0ea-5a45-91d3-9513b4735c4f`, score=0.24687139856666607:
     > it's a good app at the Start but it gets to be boring coz if it's layout
   - `991bab10-b9df-5c22-9723-5f5430846382`, score=0.16151163074751546:
     > good but not fully satisfied
3. `th_4df2a40be5f93963` — AI DJ and AI Feature Feedback
   - Bucket 72, 2026-10-03; delta=0.25587479159999105; p=0.9578000663722598.
   - `cc2fd588-2b9f-5bcd-bdf1-a4d3a073f024`, score=0.2887565165384599:
     > it's really good I love the dj
   - `13e7f585-f940-5506-94d5-c088f1dc6bd7`, score=0.22842754141391514:
     > mus music no adds or djs how it should be Done
   - `b75fff38-49c6-5f9a-92b8-18c636d2a2b3`, block suffix `:1`, score=0.07769280458264755:
     > Cons: AI anything that shouldn't be on here, anytime I connect to Bluetooth it plays something completely different than the previous session I was on, and recommending AI things that I dont want to listen to, and still suggesting I should,
4. `th_61fca6078458a1b9` — Appreciation for Music App Despite Frequent Ads
   - Bucket 87, 2026-10-18; delta=0.19302814044770733; p=0.8656907189223392.
   - `4e52a119-111f-5973-b380-e208dc422b8c`, score=0.19077557295653996:
     > too many stupid adds but music by itself is great, quality of sound is good enough as expected and on more devices its very well working so ill give it a 4.5stars which is impossible so here u have 4
   - `725b26a9-f657-5040-bda7-9dae8e3a1688`, score=0.1615310635266859:
     > It plays music? There could be some improvements but its decent.
   - `490d375e-89b3-55e2-a006-4e3065431826`, score=0.14710066976458225:
     > Adds play more than music
5. `th_917400b34fb33c5d` — Best Music Streaming App Feedback
   - Bucket 82, 2026-10-13; delta=0.2724290457603109; p=0.9693444784461361.
   - `18a2f231-ccd8-5762-925b-6d26bcf925fc`, score=0.3397692268334937:
     > best music service EVERRR!!!
   - `26548614-1810-5f36-a68e-8ef72d5f1fd2`, score=0.3210667303568019:
     > my favorite music service
   - `5906d231-3490-5c93-b0a9-ebaeebc61cb6`, score=0.3103372780433333:
     > Amazing. Wish it were a dollar less so it was competitive with the other music services, but thats my only gripe. Great service, very intuitively built and feature rich

### spotify_6w — full shifting list

All listed block IDs are the record ID plus `:0`.

1. `th_15fc823da3204e8f` — Spotify Premium Value and Experience
   - Bucket 40, 2026-10-18; delta=0.20722254381099725; p=0.8954537297773305.
   - `1ac82c12-b62c-50f8-adb5-bf56ac3ae674`, score=0.26481248113410905:
     > great functionality and sound! would get 5 stars, but they don't pay artists much and the discovery playlist for finding new music sucks. 4 out of 5 tho
   - `7cbcef36-b2c4-5587-9471-33f24bf229eb`, score=0.16045442947922395:
     > it's AMAZING even without premium I can listen to a LOT of music!!! 😁
   - `64df1cb3-9886-5d3e-8ac9-4ac9bcdd73b3`, score=0.15645424056101648:
     > I've had Spotify for so many years I don't even know for how long but they really have a nice program as far as music goes and they seem to have everything that I've been interested in I did try their audio book ability and it was just too
2. `th_3a26bd0f1653e9cc` — Excessive and Annoying Ads
   - Bucket 40, 2026-10-18; delta=0.22609434654923932; p=0.9259245689909591.
   - `c7c3be5d-f904-59c8-883b-509c63b51bea`, score=0.30942328081242926:
     > app is frustrating at times. good overall.
   - `7ef38ab1-a0ea-5a45-91d3-9513b4735c4f`, score=0.2525429862721893:
     > it's a good app at the Start but it gets to be boring coz if it's layout
   - `991bab10-b9df-5c22-9723-5f5430846382`, score=0.14576414646571495:
     > good but not fully satisfied
3. `th_7c53004f6a3e5316` — Frustration with Podcast Ads and Playback
   - Bucket 40, 2026-10-18; delta=0.14540179778996898; p=0.7128798426670394.
   - `2972d7fe-2e02-584d-9a23-fae6c79f5575`, score=0.20050682242319756:
     > Paying premium member and I'm seeing adverts? Really? (Edit, spotify's own adverts placed at the beginning of a video podcast)
   - `82c44466-7283-51af-9e53-126f1437a8ea`, score=0.13269682281644724:
     > No, I do not want a quiz. Please stop the spam!
   - `1c4cf9a9-d329-5b09-82ce-f35353b9d1fd`, score=0.09172114695162253:
     > would get five stars but I pay for premium and I still have to pay for more listening time for the audio books? what's the point of paying for premium?
4. `th_bcd00ad9221e0e98` — Best Music Streaming App Feedback
   - Bucket 28, 2026-10-06; delta=0.23251744793306783; p=0.9342795509578593.
   - `5ba42811-da7e-5e89-9159-0c7dc6f7b379`, score=0.2484353004456707:
     > Always great selections. AND tonight I found out how to stream to my television 📺 and it's AWESOMENESS ❤️
   - `0e67290a-e638-518f-86e3-b5b9e5306d0b`, score=0.22402427482974113:
     > This is one of the best streaming services, for all you're busy lifestyle has to throw out you. Enjoy the radio station feature for most artists you look up. make it easy to listening to your favorite jams. before the boss has time to get
   - `2aa5d375-a27e-569f-8882-971c7bdd88e7`, score=0.07039385261595688:
     > one of the best music streaming apps, with good recommendations... but it still needs some improvements in the Dj and offline music sector
5. `th_d12228223c77fce0` — Unable to Log In After Recent App Update
   - Bucket 40, 2026-10-18; delta=0.12064210765268746; p=0.6019191040720528.
   - `25b9bff7-f13d-57fc-9eec-ea27cbdfbf80`, score=0.1314084531114078:
     > It works for like 1-5 months then it stops working nothing loads in or even loads at all it takes you into the app but it shows a dark grey screen and nothing pops up even when I tried reinstalling it it still doesnt want to work
   - `c61ed532-9ef1-5853-a78f-2fdda767f65e`, score=0.10604794962570596:
     > Keeps kicking me out when I try to sign in and ive tried support and stuff and it won't work still...And ive Unstalled it and installed it multiple times and it won't work.
   - `6b2b0085-f962-5567-8b99-782843197653`, score=0.09170716715371152:
     > it doesnt let me open the app
6. `th_fe02cf340ee94c4b` — Great App for Music and Podcasts
   - Bucket 36, 2026-10-14; delta=0.15137977178483908; p=0.7367516078265036.
   - `e431310b-aba9-5cbf-8379-100b92a492f1`, score=0.1970127897549367:
     > music streaming is great,but books may cost more if you enjoy listening to books
   - `5c88073a-3a55-5dd2-bc81-bea8f7aee268`, score=0.11251598333195134:
     > best music and podcast listening app been using it from years now
   - `1d1325ad-f735-5d6d-8c96-3307296d2254`, score=0.09255877770940224:
     > can find all my music, audio books and podcasts in one app.

### SHA-256 provenance

| Input, under data/processed/DATASET | spotify_90d | spotify_6w |
|---|---|---|
| dataset.json | b789d5e91f807e12268fe11a190f06c5ab58b1197e74eb27f74c593537e75b7d | 7250b9ad5309bfcec2383fa7c06b4c443071ad54458d46f0ef40c8df743b7e3c |
| records.jsonl | 86b0c91e7c5dd191d4dc446c639d918d9386ffbe5ad8d997697b738d2614dd31 | 4a3ce21aa0b11ce6c0cab14fed5d99d005765784d5bd204b0ec23e302400c384 |
| themes.jsonl | c4b6c9a6a1274d416912ae309359ec9c4bb473cf15ac0ef433c19e13520f329c | 7206b3a3b9de0285136bfe311bda10650414da20b08237b4c45887630bf29040 |
| block_embeddings.npy | b4958471e168ea15a285b3c995a6a0b38c8c50e033539416efc1f6fcca41d08a | 6b07125932d9dcd0db6753ac6b5f4beb7497107bbfc20fde4861d03bad173d77 |
| block_ids.txt | c3a73a0a03936311b1a930aeb2e5786b47c4194017b42e28e8d2b92fc6c05c99 | 89d85ceba02de49f7e55e62da31c3b103542eda8c860e5dda7421678e773e3b8 |
| labels.jsonl | 0eda5b9e4e26bb835d67b65de7a6bcf0965ad30c00ea1647b16fdab47a1ff200 | 1541f34c383bcf88ce336562d0d102a9b12a3f59c8ffab38befb6e5012661a3e |
| run.json (unchanged) | 6ef520be2055068821eae886ebcb30d6bdd785c7bff65917d1715b6585e5872e | 42cc891b28d18ede7e0aeec1336c07b7c28a07acb5a16aebfad5516ba66b5d42 |
| temporal.json before | 19cc87debfe75a7f47a91a2981247d9a61406ac30836c9c760a46aa0525a41bf | 65c441b415fb04d684bf5d8f19c415825c643a78f3565ce467920cd48431abd3 |
| temporal.json after | ec2a9d5c790905a4ccaf912b3abba06c8335a8f928d79ef27f710a13e04d932b | f47551096e7afee04af1d64f7391a0cf53bb746dd9835c163173c14a3de068ec |

| Protected input | SHA-256, unchanged |
|---|---|
| data/cache/gate/gate_params.json | 485c73448c42d04111a8eadbfba9b1caad7c3861ab1f5ac0f952083a46a6a581 |
| temporal/centroids.py | 7514290aaa12598b7628bf1dae0b9b471d8ce791da26026658cc11cc35eb2d8a |
| temporal/vector_gate.py | 31e55e12c2f9ffd4cae9ec15abb3fa0c6265c88391925f736389297dce59e5c2 |
| temporal/drift_synthetic.py | 8e5f2461b403cd8d80a0a87f99f3943e94fd583490ecd713e3d45da342bce5f6 |
| temporal/detector.py (head_features) | 3e7e69fe8a738ae417e5c679426a6efb54b9ce01bd74d89b8ec5a97c0618a259 |
| scripts/train_vector_gate.py | 3febc1d337d1af770c863244ae4ee70602f8dd17baa4b84e4c1f9f674df887be |

The vector model hash is the pre-registered value above, verified before/after.
The run fixture was regenerated via make_dataset -> add_group_fixture -> build_run
-> write_run, with the explicitly illustrative temporal drift payload described
above (zero model-hash sentinel; not a frozen-model inference claim).

### Verification ledger

Initial targeted suite: 264 passed in 23.06s. Initial full Python suite:
855 passed, 1 skipped, 15 warnings in 145.56s. Initial Ruff found the new import
order and unused test variables; both fixed. It also reported SIM102 in another
agent's tests/test_split.py; that file was not edited here and a later global
Ruff run passed after the concurrent agent's update.

The first web build exposed InsightCard's older non-null drift type. GitNexus
`impact Insight -r Unwrapathon` returned MEDIUM / 8; AST confirmed its definition
and props usage. It now reuses Theme['drift'], without changing tag behaviour or
topics. The next build, all 68 Vitest tests, lint and browser smoke passed.
Smoke checked real fixture API responses, phone/tablet/desktop layouts in light
and dark mode, child drill-down, Emerging, expected offline /ask 503, no page
errors, and cleanup of both owned server processes.

Final verification (all exit 0):

```text
HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q tests/test_drift_readout.py
20 passed in 1.26s

HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q tests/test_temporal.py tests/test_drift.py tests/test_run_artifact.py tests/test_api.py tests/test_streamlit_app.py tests/test_groups.py
264 passed in 25.40s

HF_HUB_OFFLINE=1 .venv/Scripts/python -m pytest -q
903 passed, 1 skipped, 15 warnings in 180.13s (0:03:00)

.venv/Scripts/python -m ruff check src scripts tests
All checks passed!

cd web && npm run build && npm test && npm run lint && npm run test:smoke
vite v8.3.4: 30 modules transformed; built in 272ms
Test Files  4 passed (4)
Tests       68 passed (68)
oxlint: exit 0
PASS browser console: no uncaught page errors; no external requests allowed
PASS cleanup: both server PIDs stopped and ports released
```

The full suite grew while the other agent worked; no full-suite test failures
occurred. Warnings are 14 existing UMAP precomputed_knn warnings and one sklearn
HDBSCAN copy-default FutureWarning. A post-write audit matched all 33 recorded
quotes in order to the real output and rechecked every input, model, frozen
source, deployed scalar model, run.json and written temporal.json hash.

## Review notes (Opus, high effort; orchestrator fixes)

Verdict: **PASS WITH MINORS**. The reviewer independently:

- re-ran `run_vector_gate` with the frozen parameters on E10's own `centroid_series.npz`, and found 0 mismatches against both real `temporal.json` files (bucket, delta, p, shifting, `shifting_buckets`);
- checked all 33 quotes against `records.jsonl`: each is a substring, at most 240 characters, from a countable member block in its readout bucket, and passes `verify`;
- recomputed the counts: 5 themes and 229 / 1,129 theme-buckets on `spotify_90d`, 6 themes and 116 / 377 on `spotify_6w`;
- recomputed every SHA-256 in this record and E10's frozen-source table;
- confirmed that `t − 1` never wraps (scored buckets start at burn-in 14) and that `m[t−1]` is the memory that delta_t uses.

**Ranking sign (checked numerically).** For the ads theme `th_0fd25c1635a510f4` (bucket 87), generic-praise blocks score highest (cos to c_t ≈ 0.6, cos to m ≈ 0.33). Ad-complaint blocks score lowest ("less adds": 0.644 against 0.679, score −0.035). This is not a bug: the centroid moved because that bucket's members include generic praise, and the quotes show the loose membership.

Findings and what was done:

1. **MAJOR: stale readouts carried a plain "Shifting" tag.** Each theme is read at its own latest scored bucket. On `spotify_90d` (latest bucket 89) two readouts are at buckets 72 and 82; on `spotify_6w` (latest 42) two are at 28 and 36. The plan's rule says only "p ≥ 0.5 in two consecutive defined buckets with n ≥ 5"; the brief's "ending at the latest defined bucket" was ambiguous.
   - **Fixed in the UI.** The tag and the "Why Shifting" note now read "Shifting · as of <readout bucket date>", from `drift.bucket` and the run's `bucket_origin` / `bucket_seconds`. The date is omitted when the grid is unknown.
   - The helpers are `web/src/api/drift.ts` `shiftingText` and Streamlit `shifting_text`, each with tests.
2. **MINOR: no grid guard for the daily model.** A weekly grid, such as `--bucket week`, would have run the daily-trained model. **Fixed:** `load_readout` now gives a null drift with a FALLBACK when `bucket_seconds` is not 86,400 (test case `weekly_grid`).
3. **MINOR: drift ignores `--at`.** With `--at`, `meta.at` shows the past emerging state, while drift, like the theme states, is read over the full series. **Documented here; no code change.** Drift is not an as-of-`at` readout.
4. **NIT: the fixture's drift payload is illustrative.** It is supplied through the generator, and its model hash is `"0"*64`, so it cannot be mistaken for a real one. Accepted.
5. **NIT: one fixture test read without an encoding.** **Fixed:** `tests/test_run_artifact.py` now reads with UTF-8, as do the three reads in `tests/test_drift_readout.py`, which failed under cp1252.
6. **NIT: a new threshold source will need a schema change.** `ThemeDrift.threshold_source` is `Literal["synthetic_e10"]`, so a recalibrated θ must add its value. Accepted, as intended.
7. **NIT: runtime excludes the readout.** `meta.seconds` is computed before the readout runs. Accepted: `meta.seconds` stays the scalar stage's runtime.

After the fixes:

- `pytest` on `test_drift_readout`, `test_run_artifact`, `test_streamlit_app` and `test_api`: 163 passed.
- The full suite, run before the fixes: 903 passed and 1 skipped.
- `ruff`: clean.
- Web: build passes, vitest 69 passed, oxlint shows 0 warnings, and smoke plus browser smoke all PASS.

The real `temporal.json` outputs are unchanged by these fixes: both datasets are daily, and the UI change is display only.

## Step 7 re-run on the final single-pass themes

Run folder: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p013s7-sol-1/`.
Execution: 2026-10-22T04:39:21.992791+00:00 to 2026-10-22T04:39:32.170396+00:00 (2026-10-21 Pacific).
HEAD before/after: `ff274ab035b49de0deb5baab94330954aab70b15`. No commits or pushes.

These are **final single-pass themes**, not two-pass themes: PLAN-012's splitter
was not promoted after its final E8 attempt. Both unchanged `run.json` files
contain `FALLBACK: split: --no-split requested; single-pass`; both embed metadata
files say `single_text_v1`. The owner's R3/R6 round 0 and change-17 attempt-2
groups are the supplied final rebuild population. No splitter or group was run.

### Unchanged protocol and measured comparison

Used the current `temporal.json` drift and each theme's final non-null saved
`labels.jsonl` attempt, not a new label call. The scalar real-check rerun's
write guard established temporal content equality except `meta.seconds`.
Kept the original pre-registration: top-level-only pooled first-14-calendar-
bucket reference, n>=5, frozen E10 attempt-2 vector parameters (theta=0.1),
p>=0.5 at two consecutive defined observations, and each theme's own latest
scored readout. Dates use UTC bucket origin plus bucket index * 86400, matching
"Shifting · as of <date>" in the UI. Undefined gaps carry qualification, not
flags; burn-in/initialisation/undefined buckets are not in the denominator.

The synthetic-calibrated threshold is NOT validated for real semantic shift.
These are exploratory within-theme results on whole-window memberships, not
migration across themes, a verified-change badge, or an owner's sign-off.
No semantic judgements or real-data recalibration were added. Owner-review
item 4 now has the final single-pass evidence below; approval remains open.

| Dataset | Latest-readout Shifting: first -> final | Flagged / defined scored theme-buckets: first -> final | Share: first -> final | Quotes checked: final |
|---|---:|---|---|---:|
| spotify_90d | 5 -> 5 | 229/1129 -> 201/1100 | 20.2834% -> 18.2727% | 15 |
| spotify_6w | 6 -> 6 | 116/377 -> 117/408 | 30.7692% -> 28.6765% | 18 |

Final grids: 90d has 19 top-level themes, 9 children and 90 buckets; 6w has
19 top-level themes, 18 children and 43 buckets. Children have null drift.
History totals equal both numerators. No drift fallback occurred.

Exact-label persistence on spotify_90d: "Excessive and Annoying Advertisements in App".
First-run labels no longer in the flagged list under that exact spelling: "AI DJ and AI Feature Feedback"; "App Crashing and Failing to Load"; "Appreciation for Music App Despite Frequent Ads"; "Best Music Streaming App Feedback".

Exact-label persistence on spotify_6w: "Best Music Streaming App Feedback"; "Great App for Music and Podcasts".
First-run labels no longer in the flagged list under that exact spelling: "Excessive and Annoying Ads"; "Frustration with Podcast Ads and Playback"; "Spotify Premium Value and Experience"; "Unable to Log In After Recent App Update".

Labels and memberships were rebuilt. This is a literal-label comparison only;
renamed labels are not automatically matched and no semantic continuity is
inferred. For reference only (record-ID overlap, not continuity): quoted record IDs repeat from
first-run payloads for 90d `th_7c69c1a38619724c` and `th_e2234406960bd775` (3/3),
`th_308039fbb6f0fe0a` and `th_5fa3b6be5604fc15` (2/3), and 6w `th_87ff40743145d36a` and
`th_9215ad48411a72c9` (3/3) and `th_977db01bc90fc940` (1/3); the other four final themes
share none. The full final lists below identify every newly spelled label too.

### spotify_90d — complete final Shifting list

1. `th_308039fbb6f0fe0a` — Mixed Feedback on AI Features and DJ (final label attempt 1).
   Bucket 72; Shifting · as of 2026-10-03; delta=0.24246697863006927; p=0.9455074492427809.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "13e7f585-f940-5506-94d5-c088f1dc6bd7", "block_id": "13e7f585-f940-5506-94d5-c088f1dc6bd7:0", "quote": "mus music no adds or djs how it should be Done", "score": 0.2354841334873985},
     {"record_id": "cc2fd588-2b9f-5bcd-bdf1-a4d3a073f024", "block_id": "cc2fd588-2b9f-5bcd-bdf1-a4d3a073f024:0", "quote": "it's really good I love the dj", "score": 0.2232492689840188},
     {"record_id": "a858b692-3df4-50da-b512-f0a79ccc28af", "block_id": "a858b692-3df4-50da-b512-f0a79ccc28af:0", "quote": "hi good afternoon I'm not gonna change from spotify will definitely stay with spotify you must just help with music from Dj funky that do all cover version please, you were there for me and still will always be 🎵 songs like Ernie Smith Do", "score": 0.1805772675124393}
   ]
   ```
2. `th_5fa3b6be5604fc15` — Excessive Ads Between Songs (final label attempt 1).
   Bucket 87; Shifting · as of 2026-10-18; delta=0.21403705011147256; p=0.9075597969551606.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "725b26a9-f657-5040-bda7-9dae8e3a1688", "block_id": "725b26a9-f657-5040-bda7-9dae8e3a1688:0", "quote": "It plays music? There could be some improvements but its decent.", "score": 0.22256164485555768},
     {"record_id": "490d375e-89b3-55e2-a006-4e3065431826", "block_id": "490d375e-89b3-55e2-a006-4e3065431826:0", "quote": "Adds play more than music", "score": 0.1615019872003381},
     {"record_id": "516e960e-5c0f-590d-bf25-f90b33c52388", "block_id": "516e960e-5c0f-590d-bf25-f90b33c52388:0", "quote": "you never have the lyrics because you suck", "score": 0.1404661057331733}
   ]
   ```
3. `th_7c69c1a38619724c` — Excessive and Annoying Advertisements in App (final label attempt 1).
   Bucket 87; Shifting · as of 2026-10-18; delta=0.2112819881904966; p=0.9028247780390974.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "c7c3be5d-f904-59c8-883b-509c63b51bea", "block_id": "c7c3be5d-f904-59c8-883b-509c63b51bea:0", "quote": "app is frustrating at times. good overall.", "score": 0.29346586075805303},
     {"record_id": "7ef38ab1-a0ea-5a45-91d3-9513b4735c4f", "block_id": "7ef38ab1-a0ea-5a45-91d3-9513b4735c4f:0", "quote": "it's a good app at the Start but it gets to be boring coz if it's layout", "score": 0.25472646574018604},
     {"record_id": "991bab10-b9df-5c22-9723-5f5430846382", "block_id": "991bab10-b9df-5c22-9723-5f5430846382:0", "quote": "good but not fully satisfied", "score": 0.18555487179167457}
   ]
   ```
4. `th_aee8b42572598c0c` — Discontent with New Widget Update (final label attempt 1).
   Bucket 88; Shifting · as of 2026-10-19; delta=0.13013749639776362; p=0.6464939859881924.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "35fbcfb4-592e-50f8-9827-4d7cd4c1e50d", "block_id": "35fbcfb4-592e-50f8-9827-4d7cd4c1e50d:0", "quote": "Bring back 4x1 widget. Resize not working. Android 13", "score": 0.19827923043625706},
     {"record_id": "f57dcca1-2300-5edc-a01d-6ad8f09441df", "block_id": "f57dcca1-2300-5edc-a01d-6ad8f09441df:1", "quote": "widget doesn't work without opening the app first clicking on it does nothing open the app play then go to the home screen then it works cancelling my subscription and moving my lists asap it's that bad", "score": 0.15324183524173296},
     {"record_id": "98ce696c-b18e-5a20-b53e-227a10da2fe2", "block_id": "98ce696c-b18e-5a20-b53e-227a10da2fe2:0", "quote": "if Im forced to use the new widget, at least make it work, constantly says offline", "score": 0.1392625354798147}
   ]
   ```
5. `th_e2234406960bd775` — Best Music Streaming App (final label attempt 1).
   Bucket 82; Shifting · as of 2026-10-13; delta=0.30605251626209373; p=0.9841295052925443.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "18a2f231-ccd8-5762-925b-6d26bcf925fc", "block_id": "18a2f231-ccd8-5762-925b-6d26bcf925fc:0", "quote": "best music service EVERRR!!!", "score": 0.32987100528646485},
     {"record_id": "26548614-1810-5f36-a68e-8ef72d5f1fd2", "block_id": "26548614-1810-5f36-a68e-8ef72d5f1fd2:0", "quote": "my favorite music service", "score": 0.3249275151919736},
     {"record_id": "5906d231-3490-5c93-b0a9-ebaeebc61cb6", "block_id": "5906d231-3490-5c93-b0a9-ebaeebc61cb6:0", "quote": "Amazing. Wish it were a dollar less so it was competitive with the other music services, but thats my only gripe. Great service, very intuitively built and feature rich", "score": 0.3137657010367403}
   ]
   ```

### spotify_6w — complete final Shifting list

1. `th_1158f69440b0e2e7` — Best Music Streaming App Feedback (final label attempt 1).
   Bucket 35; Shifting · as of 2026-10-13; delta=0.4172335985054717; p=0.9982637455630914.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "26548614-1810-5f36-a68e-8ef72d5f1fd2", "block_id": "26548614-1810-5f36-a68e-8ef72d5f1fd2:0", "quote": "my favorite music service", "score": 0.478052437762564},
     {"record_id": "18a2f231-ccd8-5762-925b-6d26bcf925fc", "block_id": "18a2f231-ccd8-5762-925b-6d26bcf925fc:0", "quote": "best music service EVERRR!!!", "score": 0.4613718475388882},
     {"record_id": "5906d231-3490-5c93-b0a9-ebaeebc61cb6", "block_id": "5906d231-3490-5c93-b0a9-ebaeebc61cb6:0", "quote": "Amazing. Wish it were a dollar less so it was competitive with the other music services, but thats my only gripe. Great service, very intuitively built and feature rich", "score": 0.40358264010109746}
   ]
   ```
2. `th_7bfca425c12527fc` — AI Music and Recommendation Dissatisfaction (final label attempt 1).
   Bucket 41; Shifting · as of 2026-10-19; delta=0.37882304271790745; p=0.9962599603030003.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "72a2014c-e359-50d3-8573-77abc22642f8", "block_id": "72a2014c-e359-50d3-8573-77abc22642f8:0", "quote": "Liked Songs should be at the top of the Saved in list, not bottom. Recents missing some playlists. Dropouts in music lately. Videos menu missing Add to other playlist. Video playlist is missing other playlist indicators.", "score": 0.4535470286747635},
     {"record_id": "3a4f1cb9-d4c3-5612-951a-5250080f1188", "block_id": "3a4f1cb9-d4c3-5612-951a-5250080f1188:0", "quote": "I tried to add queen to my favorite list and so far I've heard 5 song's and I can't get it to play when I request a song or add it to my playlist that's the only thing that bothers me. this makes number 7.no queen 👑", "score": 0.32608084998505465},
     {"record_id": "5710c930-d0a9-5a79-a2f7-91665fd92c9e", "block_id": "5710c930-d0a9-5a79-a2f7-91665fd92c9e:0", "quote": "Fix your \"Recent\" tab. It's so bad. What idiot decided to make it so when you play liked songs from an artist, it doesn't show the artist in Recent, it just shows liked songs. How incompetent can you be. Also, make it so we can always have", "score": 0.2892011382933937}
   ]
   ```
3. `th_87ff40743145d36a` — Great App for Music and Podcasts (final label attempt 1).
   Bucket 36; Shifting · as of 2026-10-14; delta=0.1537291539096528; p=0.7457763970335084.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "e431310b-aba9-5cbf-8379-100b92a492f1", "block_id": "e431310b-aba9-5cbf-8379-100b92a492f1:0", "quote": "music streaming is great,but books may cost more if you enjoy listening to books", "score": 0.1927936101284286},
     {"record_id": "5c88073a-3a55-5dd2-bc81-bea8f7aee268", "block_id": "5c88073a-3a55-5dd2-bc81-bea8f7aee268:0", "quote": "best music and podcast listening app been using it from years now", "score": 0.11471108548783981},
     {"record_id": "1d1325ad-f735-5d6d-8c96-3307296d2254", "block_id": "1d1325ad-f735-5d6d-8c96-3307296d2254:0", "quote": "can find all my music, audio books and podcasts in one app.", "score": 0.10116378031182671}
   ]
   ```
4. `th_9215ad48411a72c9` — Ads and Playback Issues During Podcast Listening (final label attempt 1).
   Bucket 40; Shifting · as of 2026-10-18; delta=0.1340625760936074; p=0.6642482630910179.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "2972d7fe-2e02-584d-9a23-fae6c79f5575", "block_id": "2972d7fe-2e02-584d-9a23-fae6c79f5575:0", "quote": "Paying premium member and I'm seeing adverts? Really? (Edit, spotify's own adverts placed at the beginning of a video podcast)", "score": 0.18107496258316347},
     {"record_id": "82c44466-7283-51af-9e53-126f1437a8ea", "block_id": "82c44466-7283-51af-9e53-126f1437a8ea:0", "quote": "No, I do not want a quiz. Please stop the spam!", "score": 0.13221576947612185},
     {"record_id": "1c4cf9a9-d329-5b09-82ce-f35353b9d1fd", "block_id": "1c4cf9a9-d329-5b09-82ce-f35353b9d1fd:0", "quote": "would get five stars but I pay for premium and I still have to pay for more listening time for the audio books? what's the point of paying for premium?", "score": 0.08486357083773916}
   ]
   ```
5. `th_977db01bc90fc940` — App Has Too Many Ads (final label attempt 1).
   Bucket 40; Shifting · as of 2026-10-18; delta=0.2223051315647857; p=0.920547534109638.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "991bab10-b9df-5c22-9723-5f5430846382", "block_id": "991bab10-b9df-5c22-9723-5f5430846382:0", "quote": "good but not fully satisfied", "score": 0.22118031176094077},
     {"record_id": "f8d69311-629c-52ae-9810-58a1e2b6cc84", "block_id": "f8d69311-629c-52ae-9810-58a1e2b6cc84:0", "quote": "Hella good app but the adds just pop up out of nowhere where so not always the best experience but other than that its a really good app", "score": 0.1481841764004611},
     {"record_id": "d507ca1f-2679-52b4-b8fd-8dfd666a5376", "block_id": "d507ca1f-2679-52b4-b8fd-8dfd666a5376:0", "quote": "it is very good app but you can reduce the add length", "score": 0.14549618351971416}
   ]
   ```
6. `th_aea46a0e662653fc` — Offline Listening and Downloading Feature Requests (final label attempt 1).
   Bucket 38; Shifting · as of 2026-10-16; delta=0.3207829212764852; p=0.9881364529501961.
   Complete verbatim quote payload (all fields, saved order):
   ```json
   [
     {"record_id": "b3b75c73-f7d5-5b8b-90bc-20aceb3ada12", "block_id": "b3b75c73-f7d5-5b8b-90bc-20aceb3ada12:0", "quote": "it's good music yes, but with out data,,, when I don't have data", "score": 0.3192707715659565},
     {"record_id": "629b3f32-865e-5870-aef9-a51a7ba38886", "block_id": "629b3f32-865e-5870-aef9-a51a7ba38886:0", "quote": "beautiful and fantastic but it wants to be offline 🙏🏻💗🌸", "score": 0.25892687546703835},
     {"record_id": "bf1dff9b-53fa-5d49-abf4-af1e9e7a9789", "block_id": "bf1dff9b-53fa-5d49-abf4-af1e9e7a9789:0", "quote": "Too good to being share music with friends....", "score": 0.24782433527930556}
   ]
   ```

All 33 quotes are literal `content_raw` substrings, <=240 characters, from
countable member blocks in their stated readout bucket, and pass the existing
model-free citation checks. `step7_audit.py` independently reran the frozen
vector gate on the exported final centroid series, matched every theme's
latest bucket/delta/p/flag/history exactly, and recomputed the quote ranking
against carried pre-update memory. It matched every complete quote payload,
not only text snippets. Existing `run.json` drift matches the temporal drift;
neither run artifact was rewritten. The latest calendar bucket is 2026-10-20 on both
datasets; every readout above is earlier (Oct 3 to Oct 19), so each flag is "as of"
its date, not a claim of "shifting today".

### SHA-256 provenance and verification

The real-check companion's Step 7 section records the unchanged-script CACHE
redirect, full before/after output hashes, non-writing prefix replays and test
findings. No source edit or tuning occurred. The script's "Pre-rebuild old
embeddings" stdout is stale; the measured input hashes below identify the
final single-pass `single_text_v1` population.

| Input under data/processed/DATASET (unchanged) | spotify_90d SHA-256 | spotify_6w SHA-256 |
|---|---|---|
| dataset.json | b789d5e91f807e12268fe11a190f06c5ab58b1197e74eb27f74c593537e75b7d | 7250b9ad5309bfcec2383fa7c06b4c443071ad54458d46f0ef40c8df743b7e3c |
| records.jsonl | 70d7dbbd5cd08583be030aacbff8ddfaa2cd259809f6c68db12a7b6771388521 | d1c5020a5c4b4bdc60584552ccb0b1c9c6f7f55b542d7cc635e613abe0f5435a |
| themes.jsonl | 880a34fdadb86e5fb8cebd7bbb6a81bda3413aa76db69ef9b4052951337475fe | 6cc1963f56d0c608f41983379ce8c504691427e3874b896b324912038535dda7 |
| block_embeddings.npy | ddcf6599592a855345a0dbfc8678d7b2273f4958f63cfdb4f24777ad89dafd64 | 5fcd4f83ddc0e623dc6192cc942610285a2ade153b54baa240649fe314ac9185 |
| block_ids.txt | c3a73a0a03936311b1a930aeb2e5786b47c4194017b42e28e8d2b92fc6c05c99 | 89d85ceba02de49f7e55e62da31c3b103542eda8c860e5dda7421678e773e3b8 |
| labels.jsonl | 4a6a37ef84c172f4be22da4832906caab4173981eba7f4f522609e8f26334fd6 | 8e440b8ee19d3f09bf214c1ae2da2055828da020389c36fb0481a6f0788b5df2 |
| run.json | 45fb56cab93cb623b7230fc6267b78fe43d1cdc088834230af0e3172b6a3a07f | 7451f123ef7334f6b11fb6b4a932c7d14010b6e21b4c591ef7696f84da89376a |
| embed_stats.json | 562bf5cd0af709b5b8f08def6f9ee78377c9a22457b0039ed9e4e24a67f98c89 | 127bbc4481aed1bd8e7ce7b9e9b69a98ecfd1c13dea194e3d7f4d047b791a811 |

| Readout provenance | SHA-256 |
|---|---|
| data/processed/spotify_90d/temporal.json (after) | 46fa24cb2da42afda20ddcfb615a878955a9a8524cb970324c9f227887d8d5ab |
| data/processed/spotify_90d/centroid_series.npz (after) | 6abaf70317a0cdf8f2efb0ecfa9eea0b0ad77f61872e7590e1e2cb602b2c8cd6 |
| data/processed/spotify_6w/temporal.json (after) | cd5b42148a4adb885780ad6c3aeedb0106568ea13be389f5185174ebee997b5f |
| data/processed/spotify_6w/centroid_series.npz (after) | 4d53f028fb23f5572b8358faf9c2ed24bb1adccf7b949310feda580e1f3e9bfc |
| data/cache/drift/v2/vector_params.json (unchanged) | 3359e2e42724101914c386610445f1a3bc3a17c6911462858fb88d4fab2aaeaf |
| src/unwrapathon/temporal/centroids.py (unchanged) | 7514290aaa12598b7628bf1dae0b9b471d8ce791da26026658cc11cc35eb2d8a |
| src/unwrapathon/temporal/vector_gate.py (unchanged) | 31e55e12c2f9ffd4cae9ec15abb3fa0c6265c88391925f736389297dce59e5c2 |
| src/unwrapathon/temporal/drift_readout.py (unchanged) | d33b61552424de30d5504736b1415eb1dd88b979e10b90e5703945dd9c8b14a5 |
| Run-folder before.json | 686913e1e89deb4d3403f417031169c5b8bcdebc8756ba26c5158d7a9b1ba38e |
| Run-folder after.json | f6cc1c1417b771ecb980eead8b0d1e5c3553939692c0193effcaa998e700f451 |
| Run-folder readout_audit.json | 0e12effd8cbb0e22fd4b8c95be324b9d163a274baaee05e1ab3e843d8141b1d8 |

Protected inputs re-hashed unchanged after tests and reconstruction. Tests, Ruff,
GitNexus and the shared-checkout follow-up (final full suite 1277 passed, 1 skipped)
are in the companion record's Step 7 section. No acceptance bar, threshold, evidence
payload or owner-sign-off status changed.

### Review notes (Opus, high effort; orchestrator fixes)

Verdict: **PASS WITH FIXES.**
- Re-running the vector gate gives 201/1,100 and 117/408 flagged theme-buckets, with 0 mismatches in bucket, delta, p or flag history.
- `run.json` drift equals `temporal.json` drift, and the UTC dates match the UI's "Shifting · as of".
- All 33 quotes are verbatim substrings of their records, and the 11 payloads equal `temporal.json`.

**Fixed by the orchestrator:**
- the last calendar day (Oct 20) is stated, and every readout is "as of" its date;
- a record-ID overlap note sits beside the label-only comparison;
- the duplicated verification text is shortened.

The final list goes to the owner as review item 4.

