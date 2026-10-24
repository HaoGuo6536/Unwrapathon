# Theme overlap, mixed reviews and embedding determinism: probes (2026-10-21)

These are exploratory measurements that motivated PLAN-012 and PLAN-013. The probe scripts ran
from the session scratchpad and are not committed. Nothing here is an evaluation bar.
- **Data:** `spotify_90d` (42,578 blocks, 20 top-level and 12 child themes, all labels
  `VERIFIED`), at commit `e3921ba`, unless noted.
- **Embedder:** `BAAI/bge-small-en-v1.5`, loaded offline.

## 1. Overlapping top-level themes

- **The overlap.** About six top-level themes are ads/Premium variants, for example "Excessive
  Ads and Restrictions Without Premium" and "Excessive and Irritating In-App Advertisements".
  About six are praise variants, for example "App Praise and Recommendations" and "Positive User
  Love and Praise for App".
- **What separates the variants:**
  - review length (median 8–9 words vs 26–35);
  - framing ("good but too much ads");
  - spelling ("too many adds" forms its own theme);
  - language. One theme, `th_9c51ea59a7f91e91` (1,629 blocks), is about 17% English by a crude
    stopword-share heuristic. It mixes romanised Hindi, Malay/Indonesian and Portuguese, yet its
    label is "User Frustration With Ads and Premium Prompts".
- **Centroid similarity cannot separate them.** In the mean-centred space, ads/Premium variant
  pairs score 0.35–0.57 (e.g. 0.570, 0.423, 0.414, 0.345). Pairs that should not merge score as
  high or higher: crashes × shuffle 0.570, crashes × widget 0.512. No τ_merge merges the variants
  without also making those merges.
- **Label text separates them well.** Average linkage on the mean-centred embeddings of each
  theme's `label + ". " + summary`:

  | Cut (cosine similarity) | Groups | Multi-member groups |
  |---|---|---|
  | 0.5 and 0.4 (identical) | 12 | 4 ads/Premium variants; 3 music-praise variants; 2 crash themes; 2 "too many ads"; 2 app-praise |
  | 0.3 | 9 | 6 praise variants incl. "Appreciation … Despite Frequent Ads"; 5 ads/Premium incl. podcast ads |

  Crashes never joined shuffle or widget. These cut values were explored on this dataset.

## 2. Mixed praise-then-complaint reviews

- **Most reviews are one block.** 37,084 countable records give 1 block for 33,449 (90.2%),
  2 for 3,352 and 3 for 283, because reviews of 280 characters or fewer stay whole.
- **How many are mixed.** 4,096 records (11.0%) open with praise and then turn. This was found
  with a scratch regex, used for measurement only and not proposed for the pipeline.
  - 1,488 of them have at least one unassigned block.
  - Most land in ads/Premium themes, e.g. 725 in "Excessive Ads and Restrictions Without Premium".
  - 306 land in the two largest praise themes.
- **Prototype split, with no word lists.** At each word gap, embed both halves; keep the best
  cut if the halves fit different themes better than the whole review does, by a margin.
  Results on 400 random reviews of ≤ 280 characters:

  | Scored against | Margin | Split share |
  |---|---|---|
  | the 20 themes | 0.05 | 35.2% (many praise-vs-praise splits) |
  | the 12 label groups | 0.15 | 6.2% |

  - **Clean:** "IT'S ONE OF THE BEST MUSIC STREAMING APP, | BUT THE AD'S ARE QUITE ANNOYING…".
  - **Wrong:** "thank you to the devs for the | help. app is working once again" is one positive
    statement. It was cut mid-phrase, and its second half matched a crash theme, because the
    embedding barely registers negation.
  - **Kept whole:** "nice songs but too much adds", because the mixed "Appreciation for Music App
    Despite Frequent Ads" theme fits the whole review best.

## 3. Embedding determinism

512 block texts from `spotify_6w`, encoded with `Embedder.encode` (batch size 64):

| Comparison | Max abs difference | Rows differing |
|---|---|---|
| same call, twice | 0 | 0% |
| shuffled order, so batches have different members | 1.8e-7 | 2% |
| one text per call vs batched | 1.8e-7 | 90% |
| one text per call, twice | 0 | 0% |

- **At full scale** (E6 record), a cold encode of all of `spotify_6w` differed from the cache by
  ≤ 3e-7 in 3,852 of 19,923 rows (19%), and gave a different theme set.
- **Rounding the same 512 rows to a grid, after shuffling:**

  | Grid | Coordinates flipped (of 196,608) | Rows |
  |---|---|---|
  | 1e-6 | 80 | 1.6% |
  | 1e-5 | 8 | 1.2% |
  | 1e-4 | 0 | 0% |

- **Rounding is not robustness.** The plan reviewer's probe on `spotify_90d` at a 1e-4 grid
  found that Gaussian noise of σ = 1e-6 still changes 130,834 coordinates (95.5% of rows), and
  σ = 1.8e-7 on every coordinate changes 42% of rows. Reproducibility therefore has to come from
  encoding each text independently of its batch. Rounding only reduces the number of flips.
