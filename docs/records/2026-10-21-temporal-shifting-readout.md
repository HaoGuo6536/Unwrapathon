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
