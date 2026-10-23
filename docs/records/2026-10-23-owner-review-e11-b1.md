# E11 B1 owner review pack

**Judged by Claude (Opus) at the owner's request, 2026-10-23.** Hao Guo asked Claude to score this pack; every filled cell says so. Results: B1 fails on all three datasets; purity agreement with Gemini is 26/30 (Hades), 27/30 (Monster Hunter Wilds) and 27/30 (YouTube). No override has been applied. The text below is the pack as frozen, with only its blank cells filled and rows added to the duplicate-pair tables.

Date: 2026-10-23. Please mark every needed merge or split in the blank “merge / split / OK” columns, noting the other topic/theme IDs for a merge. Also list duplicate theme pairs and complete the separate purity spot-check columns. B1 passes only if you would sign off with no override entry. No owner judgement has been filled in and no override has been applied.

Frozen protocol SHA-256: `c4c30344f43d0adfe2eb588cf5d72a3af59f7b528bf640397270371f6c9bbb3e`.

Companion measurement: [2026-10-23-eval-e11-generalization.md](2026-10-23-eval-e11-generalization.md).

## How to read the evidence

Topics and labels are the stored deployed output at τ_group = 0.53. Sizes count distinct countable records; a record may occur in multiple themes, so sizes are not additive. Child themes are shown under their root topic but are not additional grouping inputs. Verdicts are stored attribution badges, not an owner judgement. A non-VERIFIED theme would be explicitly marked NOT VERIFIED; all current themes in these snapshots are VERIFIED.

For B1, two distinct countable member records are ranked by their closest member block’s cosine to the stored raw theme centroid (then record/block ID for ties). Quotes are exact raw member-span prefixes, at most 200 characters, cut at a whitespace word boundary. No ellipsis or semantic filtering is inserted. Windows line breaks (CRLF) in six Hades quotes are shown as LF; character counts count the raw CRLF. Record/block IDs, cosine to three decimals, and raw character counts are shown. Two examples are not a claim that every member fits the theme.

Set-aside counts use the original provenance categories, not topic judgements: current members not displayed because of the two-example limit, excluded noncountable near-duplicates or unusable spans, records wholly removed by pre-existing purity, and records affected by removed blocks. Removed block, selected record, and ranked-record counts are also shown; these sets overlap and are not additive. Dissolved pre-purity themes and their member IDs remain in the full ledgers, not as current themes or proposed owner changes.

Full ledgers remain in the source run folder (SRC); the byte-exact full original pack is in this run folder (RUN). Nothing was moved or deleted. Absolute paths and SHA-256 hashes:
- Full ledger: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-e11-astra-1/steam_1145360.set-aside.json` — SHA-256 `2d8325b2d76f6be0f3583c8eac2551ff04f673965e4fee2d2185f915ab8923df`.
- Full ledger: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-e11-astra-1/steam_2246340.set-aside.json` — SHA-256 `07797463f18ab584a41f69eb6ae338f26e9120ab5cad98ba9966c1434d724534`.
- Full ledger: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-e11-astra-1/gplay_com_google_android_youtube.set-aside.json` — SHA-256 `3d16961a9c4c4672ac2e682397bd53d391ec9eafc58dc8a4cfd2319f4a04d75b`.
- Full original pack: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-b1pack-sol-1/owner-review-e11-b1.full.md` — SHA-256 `e2fc685d88acbcd2b6e5009b575c9f46ae5c8a6a3da6b6c91a988af057cec3e9`.
RUN: `C:/Users/Hao Guo/.claude/delegations/unwrap2-p016-b1pack-sol-1/`.

The mechanical non-prose screen flags any quote with fewer than half of its non-space characters being Unicode letters; it does not change quote selection or supply an owner judgement.

## B1 — Hades (steam_1145360)

21 topics; 29 top-level themes; 36 themes including children.

| Dataset | Owner sign-off with no override | Owner/date | Notes |
| --- | --- | --- | --- |
| Hades | No: B1 FAIL (override entries needed) | Claude (Opus) for Hao Guo, 2026-10-23 | Judged by Claude (Opus) at the owner's request, 2026-10-23. B1 FAIL. 4 override entries: split th_e329a859d854af6b (ASCII-art/junk theme); merge the two addictive topics; merge four overall-praise topics into one; merge the two death/return topics. |

| Duplicate theme pair(s), owner only | Needed merge / split | Owner notes |
| --- | --- | --- |
| th_11da6d4e641f26e0 ~ th_7065b9522ac3efeb | merge (grp_252be966162f8ef5 into grp_1b7204e84158f0f8) | Judged by Claude (Opus) at the owner's request, 2026-10-23. Addictive play, two topics. |
| th_11da6d4e641f26e0 ~ th_f6afc4d9995a1a1b | none (same topic) | Already grouped. |
| th_a12f5626d2cdc1d9 ~ th_8d71fcfce1879181 | merge (grp_da7a5fe8d7d83e02 into grp_7bc0dc5b111781fc) | "Favourite game of all time" in two topics. |
| th_7076ff80dcfa8285 ~ th_a12f5626d2cdc1d9 | merge (both into grp_7bc0dc5b111781fc) | Generic praise. |
| th_b71651c4a4737742 ~ th_1c95738ae59e96ab | merge (grp_7ecd8d90e710527b into grp_7bc0dc5b111781fc) | Multi-aspect praise lists. |
| th_333df0cfd3437215 ~ th_40571b2ecd220776 | merge (grp_f178913fe3f694c7 into grp_3547b1986d05299e) | Death/return as progression. |
| th_1c95738ae59e96ab ~ th_4288aee295c7feab | none (same topic) | Roguelike masterpiece, already grouped; also child pairs th_141b480aaf555511 ~ th_c50fd806aca8bdcd and th_4288aee295c7feab ~ th_9f9cce847d12239e. |
| th_b71651c4a4737742 ~ th_e2f0fd7e30fad11d | borderline, not required | Both multi-aspect praise; th_e2f0fd7e30fad11d is story-led. |
| th_157c2efeca3fdcb8 ~ th_5a47d982e1218b67 | borderline, not required | Both about difficulty; different angle (design vs hard-but-fun). |
| th_1b7a32527be238a2 ~ th_ee9a2f495d5f4adc | borderline, not required | Combat feel vs build variety overlap. |

| Topic ID | Stored topic label | Root member themes | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- |
| grp_0f579553eef65a6a | Appreciation for God Mode Accessibility Feature | th_35b7d482d2e95fb3 | OK | Judged by Claude (Opus) at the owner's request, 2026-10-23. Specific feature (God Mode); members on-topic. |
| grp_1b7204e84158f0f8 | Addictive and Highly Replayable Gameplay | th_11da6d4e641f26e0, th_77db51c5df604d1b, th_843eb5c27910aac1, th_e329a859d854af6b, th_f6afc4d9995a1a1b | split (th_e329a859d854af6b) | Split out th_e329a859d854af6b: its members are braille ASCII art, ?/10 checkbox templates, a YouTube link and mixed Georgian/Chinese/Russian/Arabic reviews, not replayability. Also receives grp_252be966162f8ef5 (merge). |
| grp_252be966162f8ef5 | Addictive "Just One More Run" Gameplay Loop | th_7065b9522ac3efeb | merge (grp_1b7204e84158f0f8) | "Just one more run" is the same subject as grp_1b7204e84158f0f8's addictive themes (th_11da6d4e641f26e0, th_f6afc4d9995a1a1b). |
| grp_3547b1986d05299e | Dying as Gameplay Progression and Growth | th_333df0cfd3437215 | OK | Coherent (death as progression). Receives grp_f178913fe3f694c7 (merge). |
| grp_3d32fd6137b3b6fb | High Praise Living Up to the Hype | th_7076ff80dcfa8285 | merge (grp_7bc0dc5b111781fc) | Generic overall praise ("This that good shit", "I like everything about it"); same subject as the overall-praise topic. Spotify R15 precedent: separate generic-praise topics get merged. |
| grp_414482a1e04298ae | Appreciation for Zagreus as Protagonist | th_6de0fa4815ed591c | OK | Zagreus/character writing; on-topic. |
| grp_41726d09ca49cbdb | Weapon and Build Variety Enhancing Gameplay | th_ee9a2f495d5f4adc | OK | Weapon/build variety; on-topic. Borderline overlap with grp_7733db98355b875c (combat feel), not required. |
| grp_4be8924723048e36 | Skill-based difficulty and customizable run modifiers | th_157c2efeca3fdcb8 | OK | Difficulty design, Heat, builds/RNG. Borderline overlap with grp_b51b238fc4c582fb (hard-but-fun), not required. |
| grp_584b0dc4b22672d1 | RNG and Grind In Dialogue and Questlines | th_1872c05dc8808cc2 | OK | Structure OK: the only criticism topic (repetitive, slow progression, grind, overhyped). Label too narrow: "In Dialogue and Questlines" fits a minority; quote 1 is about repetitive gameplay. Relabel, no override. |
| grp_58f9f81ac7cecaff | Petting Cerberus and the Dog | th_d2c5cdb6c4158541 | OK | Cerberus; on-topic. |
| grp_7733db98355b875c | Smooth and Responsive Combat Gameplay | th_1b7a32527be238a2 | OK | Combat feel; on-topic. |
| grp_7bc0dc5b111781fc | Praise for Hades as a Roguelike Masterpiece | th_1c95738ae59e96ab, th_4288aee295c7feab | OK | Overall/roguelike praise; near-duplicate roots already grouped. Receives grp_3d32fd6137b3b6fb, grp_da7a5fe8d7d83e02 and grp_7ecd8d90e710527b (merges). |
| grp_7ecd8d90e710527b | Praise for Art, Gameplay, and Engaging Design | th_415a24a1e8cdc12c, th_b71651c4a4737742 | merge (grp_7bc0dc5b111781fc) | Both themes are generic multi-aspect praise lists ("Great Story, Excellent Gameplay Loop, Beautiful Art"), not art-specific; th_415a24a1e8cdc12c is Spanish/Portuguese generic praise. Same subject as the overall-praise topic. |
| grp_7f504579e867a983 | Praise for Vast Dialogue and Storytelling | th_b66578417a9d5cad, th_bf3564cdd1c4016f, th_e2f0fd7e30fad11d | OK | Story/dialogue/voice praise; on-topic. th_e2f0fd7e30fad11d leans multi-aspect but its quotes are story-led. |
| grp_8627c0d973adebd9 | Exceptional Experience on Steam Deck and Linux | th_2359019d76f6d412 | OK | Steam Deck/platform; on-topic. |
| grp_b51b238fc4c582fb | Fun Despite High Difficulty and Personal Struggles | th_5a47d982e1218b67 | OK | Hard-but-fun; on-topic. |
| grp_bed258e6126b2e93 | Appreciation for Greek Mythology Portrayal | th_50cdafc51f8d602a | OK | Greek mythology; on-topic. |
| grp_d53b307d51b2a954 | Extensive Playtime and Replaying on Nintendo Switch | th_63283582eb1e3214 | OK | Switch playtime; on-topic. |
| grp_da7a5fe8d7d83e02 | One of the Best Games Ever | th_a12f5626d2cdc1d9 | merge (grp_7bc0dc5b111781fc) | "One of my favorite games of all time" is the same subject as th_8d71fcfce1879181 (child in grp_7bc0dc5b111781fc), whose quote is near-identical. |
| grp_e893483dcafecc6e | Attractive Characters and Peak Game Experience | th_4129245a2679934b | OK | Character attractiveness memes; quotes match label. |
| grp_f178913fe3f694c7 | Rewarding Story and Return to Hades' House | th_40571b2ecd220776 | merge (grp_3547b1986d05299e) | Members are about dying, returning to the House and death feeling meaningful: same subject as grp_3547b1986d05299e. |

**Topic grp_0f579553eef65a6a — Appreciation for God Mode Accessibility Feature** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_0f579553eef65a6a -->
| Theme ID <!-- B1_THEME steam_1145360 th_35b7d482d2e95fb3 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_35b7d482d2e95fb3 | Appreciation for God Mode Accessibility Feature | Top-level | VERIFIED | 10 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_35b7d482d2e95fb3 1 --> record `65baa51b-4938-5b36-84b6-b2226ac3826c`, block `65baa51b-4938-5b36-84b6-b2226ac3826c:1`; centroid cosine 0.959; 200 characters: `I did have to turn on God Mode because I was struggling, but not once was I ever made to feel lesser because of it. The gameplay is fun and addicting, feeling fresh each time. I do find myself leaning`
Quote 2: <!-- B1_QUOTE steam_1145360 th_35b7d482d2e95fb3 2 --> record `183eac33-c150-518a-b240-d472b5fe1420`, block `183eac33-c150-518a-b240-d472b5fe1420:1`; centroid cosine 0.941; 194 characters: `Also mann, without god mode I would probably still be dead meat (I played about the first 30-35 hours without it,and it was difficult as hell to progress,so definitely a usefull and neat future!`
Set-aside — Not displayed because only two examples are requested: 8; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 10.

**Topic grp_1b7204e84158f0f8 — Addictive and Highly Replayable Gameplay** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_1b7204e84158f0f8 -->
| Theme ID <!-- B1_THEME steam_1145360 th_11da6d4e641f26e0 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_11da6d4e641f26e0 | Highly addictive and engaging gameplay | Top-level | VERIFIED | 17 | OK | Near-duplicate of th_f6afc4d9995a1a1b and th_7065b9522ac3efeb. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_11da6d4e641f26e0 1 --> record `0ea454c5-ef3a-5908-bf93-0bc4f9f6affe`, block `0ea454c5-ef3a-5908-bf93-0bc4f9f6affe:0`; centroid cosine 0.907; 54 characters: `This game is highly addicting in the best way possible`
Quote 2: <!-- B1_QUOTE steam_1145360 th_11da6d4e641f26e0 2 --> record `98623c76-c3f6-5945-8e14-f70d5f68776f`, block `98623c76-c3f6-5945-8e14-f70d5f68776f:0`; centroid cosine 0.896; 72 characters: `This actually might be the best rouglike i've ever played. i cant stop..`
Set-aside — Not displayed because only two examples are requested: 15; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 17.

| Theme ID <!-- B1_THEME steam_1145360 th_77db51c5df604d1b --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_77db51c5df604d1b | Exceptional Replayability | Top-level | VERIFIED | 14 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_77db51c5df604d1b 1 --> record `8280ef6c-80f9-5661-85e0-e4388b5103f2`, block `8280ef6c-80f9-5661-85e0-e4388b5103f2:0`; centroid cosine 0.945; 53 characters: `One of the best and most replayable games of all time`
Quote 2: <!-- B1_QUOTE steam_1145360 th_77db51c5df604d1b 2 --> record `8dc121cb-a682-537f-855f-4775ba3fb1e7`, block `8dc121cb-a682-537f-855f-4775ba3fb1e7:0`; centroid cosine 0.936; 70 characters: `I love this game. It has amzing replayability and so much to discover.`
Set-aside — Not displayed because only two examples are requested: 12; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 14.

| Theme ID <!-- B1_THEME steam_1145360 th_843eb5c27910aac1 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_843eb5c27910aac1 | Fun and Entertaining Gameplay Enjoyment | Top-level | VERIFIED | 40 | OK | Generic "fun game" praise; borderline fit with "addictive". |

Quote 1: <!-- B1_QUOTE steam_1145360 th_843eb5c27910aac1 1 --> record `c92a94ad-f39a-5160-9e64-5c36c67801c6`, block `c92a94ad-f39a-5160-9e64-5c36c67801c6:0`; centroid cosine 0.940; 43 characters: `really really i enjoy this game . good game`
Quote 2: <!-- B1_QUOTE steam_1145360 th_843eb5c27910aac1 2 --> record `fc5d872f-c904-5bb4-ba83-445defc06b61`, block `fc5d872f-c904-5bb4-ba83-445defc06b61:0`; centroid cosine 0.933; 45 characters: `This game is very entertaining and enjoyable.`
Set-aside — Not displayed because only two examples are requested: 38; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 40.

| Theme ID <!-- B1_THEME steam_1145360 th_e329a859d854af6b --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e329a859d854af6b | High Replayability and Engaging Gameplay | Top-level | VERIFIED | 13 | split | Off-topic: braille ASCII art quotes; members are rating templates, links, mixed-language text. VERIFIED badge is unearned. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_e329a859d854af6b 1 --> record `d49f61f5-556e-56a9-b576-24761c40d46f`, block `d49f61f5-556e-56a9-b576-24761c40d46f:0`; centroid cosine 0.947; 184 characters: 
``````text
⣿⣿⣿⣿⣿⣿⣿⠟⠋⠴⠾⠃⣴⣾⣿⣿⠟⣩⣶⣿⣿⡿⣫⠣⡟⣷⣮⡳⣄⠪⡻⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⣿⡟⡁⡚⣴⡿⠃⣴⣿⣿⡿⢣⣾⣿⣿⣿⠟⣼⢃⢸⣧⢸⡹⢿⣌⢷⡝⣮⡻⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⢿⣿⣿⣿⣿⣿
⣿⣿⣿⣿⢋⢀⡌⠁⠋⣔⡻⢦⢻⡿⢱⣿⣿⣿⣿⡏⣼⡟⡼⣾⣿⠘⣧⢶⣏⢮⢻⣌⣷⡜⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿
``````
Quote 2: <!-- B1_QUOTE steam_1145360 th_e329a859d854af6b 2 --> record `296a9d59-254c-59aa-aacc-6328a74dbe24`, block `296a9d59-254c-59aa-aacc-6328a74dbe24:2`; centroid cosine 0.913; 41 characters: 
``````text
⠀⠀⠀⠀⠀⢸⣿⣿⡇⣿⣿⣿⠀⠀⠀⠀⠀⣾⣿⡏
⠀⠀⠀⠀⠀⢸⣿⣿⡇⣿⣿⣿⠀⠀⠀⠀⢰⣿⣿
``````
Mechanical non-prose screen — quote 1: 0 letters / 180 non-space characters; quote 2: 0 letters / 39 non-space characters (fewer than half are letters; selected by the closest-to-centroid rule).
Set-aside — Not displayed because only two examples are requested: 11; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 8; records with any removed member block: 10; pre-purity removed member blocks (purity_removed_block_ids): 10; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 16.

| Theme ID <!-- B1_THEME steam_1145360 th_f6afc4d9995a1a1b --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_f6afc4d9995a1a1b | Highly Addictive and Immersive Gameplay Experience | Top-level | VERIFIED | 18 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_f6afc4d9995a1a1b 1 --> record `42161dc8-541f-5281-a20f-30ffa0d31217`, block `42161dc8-541f-5281-a20f-30ffa0d31217:2`; centroid cosine 0.882; 190 characters: `I got this game when I was, well, unemployed, probably a very weird phase. I had just completed my graduation, no job, no college, nothing. I got this game, and it acted as an escape for me.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_f6afc4d9995a1a1b 2 --> record `87ad2f42-2518-5ffc-a9f4-7298cbae068a`, block `87ad2f42-2518-5ffc-a9f4-7298cbae068a:0`; centroid cosine 0.875; 200 characters: 
``````text
After putting this off forever certain I would be terrible at it while watching other people play the game, I finally pick it up.

I'm terrible at it.

It's fun enough to keep me coming back for a
``````
Set-aside — Not displayed because only two examples are requested: 16; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 18.

**Topic grp_252be966162f8ef5 — Addictive "Just One More Run" Gameplay Loop** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_252be966162f8ef5 -->
| Theme ID <!-- B1_THEME steam_1145360 th_7065b9522ac3efeb --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_7065b9522ac3efeb | Addictive "Just One More Run" Gameplay Loop | Top-level | VERIFIED | 15 | merge | With grp_1b7204e84158f0f8 (topic merge). |

Quote 1: <!-- B1_QUOTE steam_1145360 th_7065b9522ac3efeb 1 --> record `35541e46-32d8-5a3c-b9f6-2fd466f838d1`, block `35541e46-32d8-5a3c-b9f6-2fd466f838d1:4`; centroid cosine 0.926; 199 characters: `The game also does an amazing job of making you want to do “just one more run.” You can start playing for what feels like a few minutes, look at the clock, and somehow an entire hour has disappeared.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_7065b9522ac3efeb 2 --> record `79310af0-9ba1-5a57-abe1-2da19ac19980`, block `79310af0-9ba1-5a57-abe1-2da19ac19980:1`; centroid cosine 0.923; 197 characters: `The gameplay loop is based on repeated ~30 minute runs, so yeah it can feel like a bit of a grind at times, but it has enough variety to keep you hooked long after you'd think it should have become`
Set-aside — Not displayed because only two examples are requested: 13; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 15.

**Topic grp_3547b1986d05299e — Dying as Gameplay Progression and Growth** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_3547b1986d05299e -->
| Theme ID <!-- B1_THEME steam_1145360 th_333df0cfd3437215 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_333df0cfd3437215 | Dying as Gameplay Progression and Growth | Top-level | VERIFIED | 17 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_333df0cfd3437215 1 --> record `715cc06d-baba-5396-b168-b7dd0da649be`, block `715cc06d-baba-5396-b168-b7dd0da649be:1`; centroid cosine 0.901; 172 characters: `Death is part of the story. You start off weak and keep progressing through successive rooms slowly growing in power both in that attempt and permanently for next attempts.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_333df0cfd3437215 2 --> record `7f2a9e26-554a-5b2e-b8eb-50b1e2c697ac`, block `7f2a9e26-554a-5b2e-b8eb-50b1e2c697ac:1`; centroid cosine 0.900; 86 characters: `On the contrary: Dying is part of the gameplay loop and lets you progress in the game.`
Set-aside — Not displayed because only two examples are requested: 15; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 17.

**Topic grp_3d32fd6137b3b6fb — High Praise Living Up to the Hype** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_3d32fd6137b3b6fb -->
| Theme ID <!-- B1_THEME steam_1145360 th_7076ff80dcfa8285 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_7076ff80dcfa8285 | High Praise Living Up to the Hype | Top-level | VERIFIED | 14 | merge | Generic praise; with grp_7bc0dc5b111781fc (topic merge). |

Quote 1: <!-- B1_QUOTE steam_1145360 th_7076ff80dcfa8285 1 --> record `cd85b949-db99-5731-af87-fa91050032fb`, block `cd85b949-db99-5731-af87-fa91050032fb:0`; centroid cosine 0.867; 53 characters: `It's reputation exists for a reason. This is a blast!`
Quote 2: <!-- B1_QUOTE steam_1145360 th_7076ff80dcfa8285 2 --> record `69c8da37-9b56-5e00-9864-7e5402f5401d`, block `69c8da37-9b56-5e00-9864-7e5402f5401d:0`; centroid cosine 0.863; 20 characters: `This that good shit.`
Set-aside — Not displayed because only two examples are requested: 12; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 14.

**Topic grp_414482a1e04298ae — Appreciation for Zagreus as Protagonist** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_414482a1e04298ae -->
| Theme ID <!-- B1_THEME steam_1145360 th_6de0fa4815ed591c --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_6de0fa4815ed591c | Appreciation for Zagreus as Protagonist | Top-level | VERIFIED | 18 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_6de0fa4815ed591c 1 --> record `bc1341d4-a130-504f-8e24-80210c98e5f6`, block `bc1341d4-a130-504f-8e24-80210c98e5f6:6`; centroid cosine 0.908; 199 characters: `Zagreus has so many nuanced interactions with the countless entities he encounters, and it never feels like they're one-dimensional villains or heroes. Relationship building is arguably the strongest`
Quote 2: <!-- B1_QUOTE steam_1145360 th_6de0fa4815ed591c 2 --> record `ef555a40-47f6-57f1-86b6-85a4da17f2c5`, block `ef555a40-47f6-57f1-86b6-85a4da17f2c5:6`; centroid cosine 0.902; 197 characters: 
``````text
And Zagreus is a huge reason it works.

He is sarcastic, stubborn, compassionate, reckless, charming, occasionally ridiculous, and somehow still feels grounded despite being a literal prince of the
``````
Set-aside — Not displayed because only two examples are requested: 16; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 3; pre-purity removed member blocks (purity_removed_block_ids): 3; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 18.

**Topic grp_41726d09ca49cbdb — Weapon and Build Variety Enhancing Gameplay** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_41726d09ca49cbdb -->
| Theme ID <!-- B1_THEME steam_1145360 th_ee9a2f495d5f4adc --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_ee9a2f495d5f4adc | Weapon and Build Variety Enhancing Gameplay | Top-level | VERIFIED | 44 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_ee9a2f495d5f4adc 1 --> record `0801a0ed-1fff-50ba-a5e9-33559d68deba`, block `0801a0ed-1fff-50ba-a5e9-33559d68deba:0`; centroid cosine 0.932; 200 characters: `It's great: This game has a lot of different weapons, weapon modifiers, artifacts, talents, difficulty modifiers, etc. Every run can feel unique because the combination of different factors change the`
Quote 2: <!-- B1_QUOTE steam_1145360 th_ee9a2f495d5f4adc 2 --> record `a01fcff9-3c4c-57e0-b3d0-b419b925a32d`, block `a01fcff9-3c4c-57e0-b3d0-b419b925a32d:1`; centroid cosine 0.927; 194 characters: `The characters are great, and there are 6 different weapons with different aspects, which adds a lot of variety to the gameplay. The same goes for the gods’ boons. each run never feels the same,`
Set-aside — Not displayed because only two examples are requested: 42; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 44.

**Topic grp_4be8924723048e36 — Skill-based difficulty and customizable run modifiers** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_4be8924723048e36 -->
| Theme ID <!-- B1_THEME steam_1145360 th_157c2efeca3fdcb8 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_157c2efeca3fdcb8 | Skill-based difficulty and customizable run modifiers | Top-level | VERIFIED | 30 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_157c2efeca3fdcb8 1 --> record `4bd96c68-8547-55d6-88e1-79557e8cff19`, block `4bd96c68-8547-55d6-88e1-79557e8cff19:0`; centroid cosine 0.918; 196 characters: `the learning curve is great in this game, using each weapons feels extremely different and then pairing each with multiple different god boon combos makes it so that each run is different from the`
Quote 2: <!-- B1_QUOTE steam_1145360 th_157c2efeca3fdcb8 2 --> record `846a8d34-8c06-592b-928f-47707fcc3514`, block `846a8d34-8c06-592b-928f-47707fcc3514:1`; centroid cosine 0.909; 198 characters: `Agreed that mix-and-matching boons would influence your playstyle greatly, but once you beat the game it starts to get hectic to try and beat it with another weapon, which feels lackluster, just for`
Set-aside — Not displayed because only two examples are requested: 28; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 9; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 30.

**Topic grp_584b0dc4b22672d1 — RNG and Grind In Dialogue and Questlines** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_584b0dc4b22672d1 -->
| Theme ID <!-- B1_THEME steam_1145360 th_1872c05dc8808cc2 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_1872c05dc8808cc2 | RNG and Grind In Dialogue and Questlines | Top-level | VERIFIED | 51 | OK | Label too narrow for members (general repetitiveness/grind criticism). |

Quote 1: <!-- B1_QUOTE steam_1145360 th_1872c05dc8808cc2 1 --> record `a1c56267-99ba-515d-9db7-75be7d2685e4`, block `a1c56267-99ba-515d-9db7-75be7d2685e4:0`; centroid cosine 0.915; 198 characters: 
``````text
Game looks quite colorful and stunning whoever the gameplay is very repetitive and monotonous.

You’ll find yourself dying over and over again I can’t deal with that cuz that’s a buzzkiller for me I
``````
Quote 2: <!-- B1_QUOTE steam_1145360 th_1872c05dc8808cc2 2 --> record `68210190-8c51-508f-9761-f319595b931b`, block `68210190-8c51-508f-9761-f319595b931b:0`; centroid cosine 0.913; 188 characters: `I don’t think this is a “bad” game, but the progression is just too slow for my liking personally. I’ve never really felt like I’ve had a strong, lucky run where everything comes together.`
Set-aside — Not displayed because only two examples are requested: 49; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 12; records with any removed member block: 14; pre-purity removed member blocks (purity_removed_block_ids): 16; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 51.

**Topic grp_58f9f81ac7cecaff — Petting Cerberus and the Dog** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_58f9f81ac7cecaff -->
| Theme ID <!-- B1_THEME steam_1145360 th_d2c5cdb6c4158541 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_d2c5cdb6c4158541 | Petting Cerberus and the Dog | Top-level | VERIFIED | 30 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_d2c5cdb6c4158541 1 --> record `d40c4b7f-e8bc-5dbb-bb63-ba225c47a667`, block `d40c4b7f-e8bc-5dbb-bb63-ba225c47a667:0`; centroid cosine 0.841; 52 characters: 
``````text
petting cerberus can cure cancer.

good game 10/10
``````
Quote 2: <!-- B1_QUOTE steam_1145360 th_d2c5cdb6c4158541 2 --> record `5211617c-f586-5de9-8469-a549ec7bbfa2`, block `5211617c-f586-5de9-8469-a549ec7bbfa2:0`; centroid cosine 0.832; 22 characters: `you can pet cerberus 🤤`
Set-aside — Not displayed because only two examples are requested: 28; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 5; records with any removed member block: 6; pre-purity removed member blocks (purity_removed_block_ids): 6; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 30.

**Topic grp_7733db98355b875c — Smooth and Responsive Combat Gameplay** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_7733db98355b875c -->
| Theme ID <!-- B1_THEME steam_1145360 th_1b7a32527be238a2 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_1b7a32527be238a2 | Smooth and Responsive Combat Gameplay | Top-level | VERIFIED | 14 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_1b7a32527be238a2 1 --> record `3e37d13a-4f29-5896-a56e-d70f4e0c16de`, block `3e37d13a-4f29-5896-a56e-d70f4e0c16de:2`; centroid cosine 0.933; 152 characters: `The gameplay itself is buttery smooth, the combat is just so responsive and there's so many custom builds that all feel good and unique and interesting.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_1b7a32527be238a2 2 --> record `75129fa0-9be8-59db-a399-867e58f5b4f4`, block `75129fa0-9be8-59db-a399-867e58f5b4f4:1`; centroid cosine 0.930; 143 characters: `Remarkably smooth movement and combat, with runs getting progressively longer as you power up.  Just an all-round satisfying gaming experience.`
Set-aside — Not displayed because only two examples are requested: 12; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 14.

**Topic grp_7bc0dc5b111781fc — Praise for Hades as a Roguelike Masterpiece** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_7bc0dc5b111781fc -->
| Theme ID <!-- B1_THEME steam_1145360 th_1c95738ae59e96ab --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_1c95738ae59e96ab | Praise for Hades as a Roguelike Masterpiece | Top-level | VERIFIED | 161 | OK | Near-duplicate of th_4288aee295c7feab (already grouped). |

Quote 1: <!-- B1_QUOTE steam_1145360 th_1c95738ae59e96ab 1 --> record `18ba1e98-f9d3-5588-a004-0ec29a23eccb`, block `18ba1e98-f9d3-5588-a004-0ec29a23eccb:0`; centroid cosine 0.955; 196 characters: `Hades is one of the most addictive games I've played. The combat is fast and fun, the story keeps getting better with every run, and the characters are incredibly memorable. Even dying never feels`
Quote 2: <!-- B1_QUOTE steam_1145360 th_1c95738ae59e96ab 2 --> record `6959e920-45c0-51f7-952e-5018c430aeb3`, block `6959e920-45c0-51f7-952e-5018c430aeb3:0`; centroid cosine 0.954; 175 characters: 
``````text
Hades is a roguelike. I love the story, characters, and dialogue.
Between the polished art direction and the amazing soundtrack, 
it's a game that leaves a lasting impression.
``````
Set-aside — Not displayed because only two examples are requested: 159; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 3; records with any removed member block: 3; pre-purity removed member blocks (purity_removed_block_ids): 3; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 161.

| Theme ID <!-- B1_THEME steam_1145360 th_141b480aaf555511 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_141b480aaf555511 | Praise for Hades as a Roguelike Masterpiece | Child of th_1c95738ae59e96ab | VERIFIED | 63 | OK | Child; same label as parent. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_141b480aaf555511 1 --> record `321a23fc-fe5a-50be-bc80-930764a758e9`, block `321a23fc-fe5a-50be-bc80-930764a758e9:0`; centroid cosine 0.977; 198 characters: `Hades is an incredible roguelike and the only one (so far) that I've fallen in love with. The mechanics are snappy and provide good feedback, the gameplay loop is continuously rewarding and lines up`
Quote 2: <!-- B1_QUOTE steam_1145360 th_141b480aaf555511 2 --> record `44b7ab81-4f6c-59f8-98e0-cb5c539cc1d5`, block `44b7ab81-4f6c-59f8-98e0-cb5c539cc1d5:0`; centroid cosine 0.976; 196 characters: `Hades is one of the best roguelike games I've ever played. Every time you die, you become stronger and gradually uncover more of the story. The combat feels smooth, and each weapon offers a unique`
Set-aside — Not displayed because only two examples are requested: 61; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 3; records with any removed member block: 3; pre-purity removed member blocks (purity_removed_block_ids): 3; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 63.

| Theme ID <!-- B1_THEME steam_1145360 th_1d20afa6f20dccfb --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_1d20afa6f20dccfb | Replayability and Variety in Gameplay Runs | Child of th_1c95738ae59e96ab | VERIFIED | 10 | OK | Child; includes negative "felt the same" members. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_1d20afa6f20dccfb 1 --> record `051e40f2-f3ae-555a-b4b0-2ce2f722ff91`, block `051e40f2-f3ae-555a-b4b0-2ce2f722ff91:8`; centroid cosine 0.947; 193 characters: `One of the reasons it was so hard to get tired of Hades was that the gameplay was incredibly varied: there were tons of weapons, boons with all kinds of different effects, and countless ways to`
Quote 2: <!-- B1_QUOTE steam_1145360 th_1d20afa6f20dccfb 2 --> record `b1106315-418c-5b6c-9c6b-d2c605ee100b`, block `b1106315-418c-5b6c-9c6b-d2c605ee100b:1`; centroid cosine 0.944; 198 characters: `The first few times I played it I was really enjoying the fast combat & grabbing different upgrades on different runs. After that, It just felt the same. There just isn't much Hades does to spice up`
Set-aside — Not displayed because only two examples are requested: 8; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 10.

| Theme ID <!-- B1_THEME steam_1145360 th_8d71fcfce1879181 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_8d71fcfce1879181 | Widespread Praise for Hades as a Masterpiece | Child of th_1c95738ae59e96ab | VERIFIED | 93 | OK | Child; duplicate of th_a12f5626d2cdc1d9's subject. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_8d71fcfce1879181 1 --> record `18ba1e98-f9d3-5588-a004-0ec29a23eccb`, block `18ba1e98-f9d3-5588-a004-0ec29a23eccb:0`; centroid cosine 0.955; 196 characters: `Hades is one of the most addictive games I've played. The combat is fast and fun, the story keeps getting better with every run, and the characters are incredibly memorable. Even dying never feels`
Quote 2: <!-- B1_QUOTE steam_1145360 th_8d71fcfce1879181 2 --> record `31fb744b-c182-5360-958d-9c3107f0bbfe`, block `31fb744b-c182-5360-958d-9c3107f0bbfe:0`; centroid cosine 0.952; 138 characters: `Hades is one of my favorite games of all time. Phenomenal artwork, compelling story, and fluid gameplay. I’m now on my third play through.`
Set-aside — Not displayed because only two examples are requested: 91; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 3; records with any removed member block: 3; pre-purity removed member blocks (purity_removed_block_ids): 3; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 93.

| Theme ID <!-- B1_THEME steam_1145360 th_4288aee295c7feab --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_4288aee295c7feab | Praise as an Outstanding Roguelike Game | Top-level | VERIFIED | 174 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_4288aee295c7feab 1 --> record `af54da08-9980-58fe-a1e9-6c29a399f3a3`, block `af54da08-9980-58fe-a1e9-6c29a399f3a3:0`; centroid cosine 0.949; 198 characters: 
``````text
A very good roguelike with satisfying combat, incredible music, beautiful visuals and good replayability. Truly a staple of the genre.
What surprised me a lot was the amazing story and writing. The
``````
Quote 2: <!-- B1_QUOTE steam_1145360 th_4288aee295c7feab 2 --> record `e8d0f311-0102-576b-b9fb-9c0f80a5f954`, block `e8d0f311-0102-576b-b9fb-9c0f80a5f954:0`; centroid cosine 0.947; 87 characters: `Amazing game. THE best roguelike(t) out here. Cool art style and gameplay is really fun`
Set-aside — Not displayed because only two examples are requested: 172; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 11; records with any removed member block: 12; pre-purity removed member blocks (purity_removed_block_ids): 12; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 174.

| Theme ID <!-- B1_THEME steam_1145360 th_9f9cce847d12239e --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_9f9cce847d12239e | Praise as an Outstanding Roguelite Game | Child of th_4288aee295c7feab | VERIFIED | 27 | OK | Child. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_9f9cce847d12239e 1 --> record `1f7c44c8-8bdf-5ca5-9620-f3c69b89d1d7`, block `1f7c44c8-8bdf-5ca5-9620-f3c69b89d1d7:0`; centroid cosine 0.964; 124 characters: `One of if not the best Roguelites I've played. Would Massively recommend it to anyone. Great gameplay, music, story and art.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_9f9cce847d12239e 2 --> record `687ca888-888f-56a4-ab59-7e150e5aa290`, block `687ca888-888f-56a4-ab59-7e150e5aa290:0`; centroid cosine 0.962; 196 characters: `Probably one of the best roguelites of all time. Very fast paced combat, excellent level design, enemy design, tons of fun easter eggs, dialogues and just overall a charming atmosphere, and not to`
Set-aside — Not displayed because only two examples are requested: 25; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 6; records with any removed member block: 6; pre-purity removed member blocks (purity_removed_block_ids): 6; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 27.

| Theme ID <!-- B1_THEME steam_1145360 th_c50fd806aca8bdcd --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_c50fd806aca8bdcd | Praise as an Exceptional Roguelike | Child of th_4288aee295c7feab | VERIFIED | 136 | OK | Child; shares quote 1 with parent. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_c50fd806aca8bdcd 1 --> record `af54da08-9980-58fe-a1e9-6c29a399f3a3`, block `af54da08-9980-58fe-a1e9-6c29a399f3a3:0`; centroid cosine 0.950; 198 characters: 
``````text
A very good roguelike with satisfying combat, incredible music, beautiful visuals and good replayability. Truly a staple of the genre.
What surprised me a lot was the amazing story and writing. The
``````
Quote 2: <!-- B1_QUOTE steam_1145360 th_c50fd806aca8bdcd 2 --> record `d3bd9c25-71d1-55c5-bb50-9bb03f56996a`, block `d3bd9c25-71d1-55c5-bb50-9bb03f56996a:0`; centroid cosine 0.948; 193 characters: `Absolute roguelike masterclass. Peak gameplay, voice acting, artstyle and story (not yet done with it). It took me a while to get considerably better at it but now I finally feel like I get the`
Set-aside — Not displayed because only two examples are requested: 134; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 8; records with any removed member block: 9; pre-purity removed member blocks (purity_removed_block_ids): 9; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 136.

**Topic grp_7ecd8d90e710527b — Praise for Art, Gameplay, and Engaging Design** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_7ecd8d90e710527b -->
| Theme ID <!-- B1_THEME steam_1145360 th_415a24a1e8cdc12c --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_415a24a1e8cdc12c | Widespread praise for gameplay, art, and addiction | Top-level | VERIFIED | 16 | merge | Spanish/Portuguese generic praise (language bucket); with grp_7bc0dc5b111781fc. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_415a24a1e8cdc12c 1 --> record `f157aee2-050f-5a46-ba2c-719c79cf1515`, block `f157aee2-050f-5a46-ba2c-719c79cf1515:4`; centroid cosine 0.909; 200 characters: `Por mais que tenha um foco grande no fator replay da gameplay, a narrativa do jogo não deixa nada a desejar, é muito boa, bem escrita e cativante — te faz querer saber como as coisas vão se desenrolar`
Quote 2: <!-- B1_QUOTE steam_1145360 th_415a24a1e8cdc12c 2 --> record `5e7a48e3-5efa-5fcd-95df-3bac8a92654d`, block `5e7a48e3-5efa-5fcd-95df-3bac8a92654d:0`; centroid cosine 0.901; 199 characters: `Jogo bem feito, alguns momentos pode ser repetitivo, mas sabendo dozar é possivel apreciar. A arte, dublagem, trilha sonora e gameplay são boas. O unico ponto negativo é a pouca variedade de inimigos`
Set-aside — Not displayed because only two examples are requested: 14; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 4; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 16.

| Theme ID <!-- B1_THEME steam_1145360 th_b71651c4a4737742 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_b71651c4a4737742 | Stunning Art and Visual Design Praise | Top-level | VERIFIED | 52 | merge | Multi-aspect praise, not art-specific; with grp_7bc0dc5b111781fc. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_b71651c4a4737742 1 --> record `9f4acaed-340e-5c86-a63d-ffa3944bdd57`, block `9f4acaed-340e-5c86-a63d-ffa3944bdd57:0`; centroid cosine 0.915; 38 characters: `Addictive gameplay, and beautiful art.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_b71651c4a4737742 2 --> record `c8a77289-01bd-5742-ae4d-b66c62ef63ff`, block `c8a77289-01bd-5742-ae4d-b66c62ef63ff:0`; centroid cosine 0.915; 104 characters: `Gameplay is smooth, story is well thought out and fits in with the mythos, the art is GORGEOUS. All plus`
Set-aside — Not displayed because only two examples are requested: 50; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 7; records with any removed member block: 7; pre-purity removed member blocks (purity_removed_block_ids): 8; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 52.

**Topic grp_7f504579e867a983 — Praise for Vast Dialogue and Storytelling** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_7f504579e867a983 -->
| Theme ID <!-- B1_THEME steam_1145360 th_b66578417a9d5cad --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_b66578417a9d5cad | Praise for Vast Unique Dialogue and Story | Top-level | VERIFIED | 14 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_b66578417a9d5cad 1 --> record `d85f1643-af75-5b40-9b96-4983d1105244`, block `d85f1643-af75-5b40-9b96-4983d1105244:0`; centroid cosine 0.935; 195 characters: `This game is amazing, I love the art style and the complex stories. When I finished the main story line I felt so happy and yet a little sad I’ll never be able to experience it for the first time`
Quote 2: <!-- B1_QUOTE steam_1145360 th_b66578417a9d5cad 2 --> record `10f13deb-2fa2-526c-93dc-832f3dc9dcda`, block `10f13deb-2fa2-526c-93dc-832f3dc9dcda:0`; centroid cosine 0.933; 187 characters: 
``````text
It was a really great experience, both the gameplay and the dialogues were perfect.  
Only the rng rooms were annoying when trying to get the achievement, but that was just my bad luck :D
``````
Set-aside — Not displayed because only two examples are requested: 12; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 14.

| Theme ID <!-- B1_THEME steam_1145360 th_bf3564cdd1c4016f --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_bf3564cdd1c4016f | Praise for Story, Characters, and Voice Acting | Top-level | VERIFIED | 18 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_bf3564cdd1c4016f 1 --> record `b6ff5f14-80b9-58b7-8462-c7835d54dc39`, block `b6ff5f14-80b9-58b7-8462-c7835d54dc39:4`; centroid cosine 0.904; 155 characters: `The voice acting is amazing as well, and it has countless dialogues you can enjoy. The characters are portrayed wonderfully, and their stories are amazing.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_bf3564cdd1c4016f 2 --> record `83178b84-785f-54f2-98c7-c1e22ff216b7`, block `83178b84-785f-54f2-98c7-c1e22ff216b7:5`; centroid cosine 0.902; 196 characters: `The dialogue is way more than I bargained for. It's deep, interesting, and written with real personality unlike a lot of robot-like dialogue some games have. The voice acting for each character is`
Set-aside — Not displayed because only two examples are requested: 16; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 18.

| Theme ID <!-- B1_THEME steam_1145360 th_e2f0fd7e30fad11d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e2f0fd7e30fad11d | Praise for Game Storytelling and Gameplay | Top-level | VERIFIED | 38 | OK | Leans multi-aspect praise; borderline duplicate of th_b71651c4a4737742. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_e2f0fd7e30fad11d 1 --> record `668dabd3-9360-53f8-b9d5-fe30067e0ec6`, block `668dabd3-9360-53f8-b9d5-fe30067e0ec6:0`; centroid cosine 0.938; 138 characters: `This game does an amazing job at telling its story. All gameplay elements are made to make sense storywise and it's very satisfying. 10/10`
Quote 2: <!-- B1_QUOTE steam_1145360 th_e2f0fd7e30fad11d 2 --> record `a2de37aa-65cd-5108-a20c-fbd4b5c22e41`, block `a2de37aa-65cd-5108-a20c-fbd4b5c22e41:0`; centroid cosine 0.935; 161 characters: `I definitely recommend this game. By far, what pleased me the most while playing it was the overall aesthetics and, surprisingly, the storytelling and narrative.`
Set-aside — Not displayed because only two examples are requested: 36; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 38.

| Theme ID <!-- B1_THEME steam_1145360 th_8a6325d5316b2190 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_8a6325d5316b2190 | Praise for Game Story and Gameplay | Child of th_e2f0fd7e30fad11d | VERIFIED | 12 | OK | Child. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_8a6325d5316b2190 1 --> record `d8ae58b8-e8d1-5ea5-bdb2-e856d89cd962`, block `d8ae58b8-e8d1-5ea5-bdb2-e856d89cd962:0`; centroid cosine 0.937; 27 characters: `Great story, great gameplay`
Quote 2: <!-- B1_QUOTE steam_1145360 th_8a6325d5316b2190 2 --> record `f72d6756-fb75-55ab-897f-ba40c0682c42`, block `f72d6756-fb75-55ab-897f-ba40c0682c42:0`; centroid cosine 0.935; 62 characters: `this game has amazing combat and a great story, would recomend`
Set-aside — Not displayed because only two examples are requested: 10; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 12.

| Theme ID <!-- B1_THEME steam_1145360 th_dc60c096fc1672b9 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_dc60c096fc1672b9 | Praise for Engaging Storytelling and Addictive Gameplay | Child of th_e2f0fd7e30fad11d | VERIFIED | 26 | OK | Child; shares a quote with parent. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_dc60c096fc1672b9 1 --> record `a2de37aa-65cd-5108-a20c-fbd4b5c22e41`, block `a2de37aa-65cd-5108-a20c-fbd4b5c22e41:0`; centroid cosine 0.940; 161 characters: `I definitely recommend this game. By far, what pleased me the most while playing it was the overall aesthetics and, surprisingly, the storytelling and narrative.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_dc60c096fc1672b9 2 --> record `7e1ac239-9a76-5679-b3ef-5b0c5dacf1bc`, block `7e1ac239-9a76-5679-b3ef-5b0c5dacf1bc:0`; centroid cosine 0.939; 198 characters: `Genuinely amazing gameplay, its one of the most addicting games ive played till date, its got an intruiging storyline, excellent gameplay(combat) and just a really well made game overall. Oh and the`
Set-aside — Not displayed because only two examples are requested: 24; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 26.

**Topic grp_8627c0d973adebd9 — Exceptional Experience on Steam Deck and Linux** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_8627c0d973adebd9 -->
| Theme ID <!-- B1_THEME steam_1145360 th_2359019d76f6d412 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_2359019d76f6d412 | Exceptional Experience on Steam Deck and Linux | Top-level | VERIFIED | 18 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_2359019d76f6d412 1 --> record `f8ebd8bf-b6df-5b06-8dd4-b99b5c98a789`, block `f8ebd8bf-b6df-5b06-8dd4-b99b5c98a789:1`; centroid cosine 0.930; 197 characters: `Played probably 50+ hours on PlayStation and still came back to play it Steam Deck. Just had my first successful run at 19 hours on Steam. It took a little longer the first time. The gameplay is so`
Quote 2: <!-- B1_QUOTE steam_1145360 th_2359019d76f6d412 2 --> record `d2d8bed3-c79f-5f17-a7c6-6fa28d8b9fcc`, block `d2d8bed3-c79f-5f17-a7c6-6fa28d8b9fcc:2`; centroid cosine 0.923; 198 characters: `Firstly, I played this on my Steam deck, it runs beautifully, and is a very bug free game, good start. I got this due to its highly recommendation on both steam and other sites as one of the best in`
Set-aside — Not displayed because only two examples are requested: 16; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 4; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 18.

**Topic grp_b51b238fc4c582fb — Fun Despite High Difficulty and Personal Struggles** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_b51b238fc4c582fb -->
| Theme ID <!-- B1_THEME steam_1145360 th_5a47d982e1218b67 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_5a47d982e1218b67 | Fun Despite High Difficulty and Personal Struggles | Top-level | VERIFIED | 26 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_5a47d982e1218b67 1 --> record `d19fc4c2-9af7-5e40-8fd0-3da01999af9b`, block `d19fc4c2-9af7-5e40-8fd0-3da01999af9b:0`; centroid cosine 0.898; 26 characters: `not good at it but its fun`
Quote 2: <!-- B1_QUOTE steam_1145360 th_5a47d982e1218b67 2 --> record `ffa8245a-d103-5d64-8a50-7466075949e4`, block `ffa8245a-d103-5d64-8a50-7466075949e4:0`; centroid cosine 0.894; 32 characters: `Really really hard but super fun`
Set-aside — Not displayed because only two examples are requested: 24; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 4; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 26.

**Topic grp_bed258e6126b2e93 — Appreciation for Greek Mythology Portrayal** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_bed258e6126b2e93 -->
| Theme ID <!-- B1_THEME steam_1145360 th_50cdafc51f8d602a --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_50cdafc51f8d602a | Appreciation for Greek Mythology Portrayal | Top-level | VERIFIED | 40 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_50cdafc51f8d602a 1 --> record `cfc36226-5f99-5edd-a6b1-ef3e1f3b64cf`, block `cfc36226-5f99-5edd-a6b1-ef3e1f3b64cf:0`; centroid cosine 0.927; 174 characters: `I personally love this game as a Greek mythology fan. It's so different compared to other games about Greek myths and I'd 100% recommend this to anyone needing something new.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_50cdafc51f8d602a 2 --> record `ae0d316d-ecb0-53e1-b598-90e03d3a7557`, block `ae0d316d-ecb0-53e1-b598-90e03d3a7557:0`; centroid cosine 0.925; 44 characters: `Any Greek mythology fan will love this game.`
Set-aside — Not displayed because only two examples are requested: 38; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 40.

**Topic grp_d53b307d51b2a954 — Extensive Playtime and Replaying on Nintendo Switch** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_d53b307d51b2a954 -->
| Theme ID <!-- B1_THEME steam_1145360 th_63283582eb1e3214 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_63283582eb1e3214 | Extensive Playtime and Replaying on Nintendo Switch | Top-level | VERIFIED | 10 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_63283582eb1e3214 1 --> record `dcab54c7-2e25-5ade-93fb-56914018be46`, block `dcab54c7-2e25-5ade-93fb-56914018be46:0`; centroid cosine 0.944; 96 characters: `I originally played this on the switch. I have over 300 hours for it on my switch account LOOOOL`
Quote 2: <!-- B1_QUOTE steam_1145360 th_63283582eb1e3214 2 --> record `097b97ed-a643-53cc-9e15-842cc5521dd1`, block `097b97ed-a643-53cc-9e15-842cc5521dd1:0`; centroid cosine 0.939; 132 characters: `I highly recommend, I have like 360 ish hours for the switch version and around 80 hours for the steam and loved every second of it.`
Set-aside — Not displayed because only two examples are requested: 8; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 10.

**Topic grp_da7a5fe8d7d83e02 — One of the Best Games Ever** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_da7a5fe8d7d83e02 -->
| Theme ID <!-- B1_THEME steam_1145360 th_a12f5626d2cdc1d9 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_a12f5626d2cdc1d9 | One of the Best Games Ever | Top-level | VERIFIED | 42 | merge | Generic praise; with grp_7bc0dc5b111781fc. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_a12f5626d2cdc1d9 1 --> record `22598432-74fd-526a-a46d-1292b3aa3b84`, block `22598432-74fd-526a-a46d-1292b3aa3b84:0`; centroid cosine 0.945; 37 characters: `One of my favorite games of all time.`
Quote 2: <!-- B1_QUOTE steam_1145360 th_a12f5626d2cdc1d9 2 --> record `1e05c1cb-726b-5484-b82f-bd68c619feb9`, block `1e05c1cb-726b-5484-b82f-bd68c619feb9:0`; centroid cosine 0.931; 39 characters: `one of the best games i've ever played!`
Set-aside — Not displayed because only two examples are requested: 40; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 7; records with any removed member block: 7; pre-purity removed member blocks (purity_removed_block_ids): 7; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 43.

**Topic grp_e893483dcafecc6e — Attractive Characters and Peak Game Experience** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_e893483dcafecc6e -->
| Theme ID <!-- B1_THEME steam_1145360 th_4129245a2679934b --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_4129245a2679934b | Attractive Characters and Peak Game Experience | Top-level | VERIFIED | 18 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_4129245a2679934b 1 --> record `ad5b6313-bda5-59ad-82d5-2c6c9398e0e8`, block `ad5b6313-bda5-59ad-82d5-2c6c9398e0e8:0`; centroid cosine 0.882; 23 characters: `This game made me horny`
Quote 2: <!-- B1_QUOTE steam_1145360 th_4129245a2679934b 2 --> record `d2173a97-72d3-5ce3-82a5-d8457ea5e966`, block `d2173a97-72d3-5ce3-82a5-d8457ea5e966:0`; centroid cosine 0.874; 50 characters: `holy friggin peak dude and everyones so hot zoo we`
Set-aside — Not displayed because only two examples are requested: 16; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 19.

**Topic grp_f178913fe3f694c7 — Rewarding Story and Return to Hades' House** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_1145360 grp_f178913fe3f694c7 -->
| Theme ID <!-- B1_THEME steam_1145360 th_40571b2ecd220776 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_40571b2ecd220776 | Rewarding Story and Return to Hades' House | Top-level | VERIFIED | 14 | merge | Death/return loop; with grp_3547b1986d05299e. |

Quote 1: <!-- B1_QUOTE steam_1145360 th_40571b2ecd220776 1 --> record `28db454f-48af-5443-a79b-b1dd117f3680`, block `28db454f-48af-5443-a79b-b1dd117f3680:0`; centroid cosine 0.911; 194 characters: `Hades makes dying and starting over feel like part of the adventure. Every escape attempt gives you another chance to experiment with weapons and abilities, while returning to the House of Hades`
Quote 2: <!-- B1_QUOTE steam_1145360 th_40571b2ecd220776 2 --> record `841b5bf9-9a7b-5ede-b4bc-37acce2229e1`, block `841b5bf9-9a7b-5ede-b4bc-37acce2229e1:1`; centroid cosine 0.897; 197 characters: `Hades makes every death meaningful, as if every return is another chance to understand what was broken. By the end, the Underworld no longer felt like somewhere I needed to escape. Somehow, it felt`
Set-aside — Not displayed because only two examples are requested: 12; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 5; records with any removed member block: 5; pre-purity removed member blocks (purity_removed_block_ids): 5; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 14.

Dissolved pre-purity themes: 0; full record/block ledger at the dataset’s absolute ledger path above.

## Part C — Hades purity spot-check

Removed 102 / 1234 previously assigned root blocks (8.265802%). The existing 15 false + 15 true judgements are model answers, not owner answers. Mark your decision and notes in the blank columns.
Original file SHA-256: `df4a712c5233d3972f718593c5831213373a6e830f0727f5112bf840c132c129`.
Embedded source headings are demoted to table fields; text is verbatim.

<!-- PURITY_SAMPLE_BEGIN steam_1145360 -->
| Sample | Theme | Pre-purity label | Current label | Block | Stored belongs | Text | Owner belongs / does not belong | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `th_415a24a1e8cdc12c` | Praise for Hades Gameplay, Art, and Replayability | Widespread praise for gameplay, art, and addiction | `f2f217dc-58f7-5ec9-b822-3540115b60a2:0` | false | `berjaya membantai game dengan mudah game ni dalam tangan tapi bukan tangan Pude` | does not belong (agree) | Judged by Claude (Opus) at the owner's request, 2026-10-23. Malay brag about beating the game; not praise of gameplay/art. |
| 2 | `th_141b480aaf555511` | Acclaimed Roguelike Experience and Genre Introduction | Praise for Hades as a Roguelike Masterpiece | `8267d611-71df-5941-91c3-865f2b6f3432:4` | false | `WHAT PLAYERS CAN ENJOY Hades is a game that you will enjoy if you like the replay of a complicated board game with randomized draws, and variation of approaches.` | belongs (disagree) | Recommends Hades by describing its roguelike nature; fits the pre-purity "genre introduction" scope. Low-moderate confidence. |
| 3 | `th_157c2efeca3fdcb8` | Difficulty Progression and Customizable Challenge | Skill-based difficulty and customizable run modifiers | `8267d611-71df-5941-91c3-865f2b6f3432:20` | false | `It felt amazing to have extra speed, a powerful bomb gun, super powerful Cast Crystals, and luckily I had full health and full lives upon reaching the final confrontation.` | does not belong (agree) | Recounts one run's build; not difficulty or run modifiers. |
| 4 | `th_9f9cce847d12239e` | Praise as One of the Best Roguelites | Praise as an Outstanding Roguelite Game | `af244e64-79ee-5e7a-9d48-7d1d41d669c6:1` | false | `-Industry best use of color (as with most SG games) -Excellent visual style -Great voice acting -Excellent incorporation of the roguelite elements directly into the plot -Numerous weapons and upgrade builds that play differently but are equally viable for success -Tons of secrets and side quests` | belongs (disagree) | A pros list praising the game, including its roguelite design; fits this generic-praise theme. Moderate confidence. |
| 5 | `th_ee9a2f495d5f4adc` | Weapon Variety and Combat Build Diversity | Weapon and Build Variety Enhancing Gameplay | `8267d611-71df-5941-91c3-865f2b6f3432:5` | false | `Additionally it also has super enjoyable, quick combat where the repetition can be satisfying as you find the best ways to flow and destroy rooms of enemies. There is a godlike mode to play the game at an easier level that I did not try, but may give you less struggle and quicker successes.` | does not belong (agree) | About combat feel and God Mode, not weapon/build variety. |
| 6 | `th_8d71fcfce1879181` | Praise for Hades and Anticipation for Sequel | Widespread Praise for Hades as a Masterpiece | `d3e514da-ba9d-54fa-869b-1d4673ec3a23:0` | false | `When does Odyssey show up?` | does not belong (agree) | Unrelated question. |
| 7 | `th_2359019d76f6d412` | Great Performance on Steam Deck and Handhelds | Exceptional Experience on Steam Deck and Linux | `1837093a-70e8-5470-9b3d-ea7117761158:0` | false | `Hey Steam, can i get a Musickit with a side of videogame?` | does not belong (agree) | Music joke; nothing about Steam Deck/Linux. |
| 8 | `th_6de0fa4815ed591c` | Appreciation for Protagonist Zagreus and His Relationships | Appreciation for Zagreus as Protagonist | `a83ee6ef-95e5-5315-ac60-25250aa866f9:2` | false | `I have fallen head over heels for Thanatos. I am in love with that little loser.` | does not belong (agree) | About Thanatos, not Zagreus. |
| 9 | `th_1c95738ae59e96ab` | Widespread Praise for Hades Roguelike Gameplay Experience | Praise for Hades as a Roguelike Masterpiece | `baa3605b-d26a-58b8-a10f-8df471d1718c:0` | false | `Yo can someone gift me hades 2 please 🥺🥺🥺` | does not belong (agree) | Gift request. |
| 10 | `th_5a47d982e1218b67` | Fun Despite High Difficulty and Skill Level | Fun Despite High Difficulty and Personal Struggles | `b5480379-eac6-5017-b288-fe1623cc020c:1` | false | `The only downside was the sound of me button mashing was keeping my wife awake.` | does not belong (agree) | Joke; not difficulty. |
| 11 | `th_1d20afa6f20dccfb` | Varied Perceptions of Replayability and Build Variety | Replayability and Variety in Gameplay Runs | `d7412785-96a6-5b89-8b83-e94b370ae861:7` | false | `- Personally I enjoy visiting Chaos and Charon here and now, but Erebus mostly isn't worth the time if you're playing with tight measures in the pact. but perhaps it is just my comfort speaking.` | does not belong (agree) | Route/Pact tip; only loosely about variety. |
| 12 | `th_e329a859d854af6b` | High Praise for Gameplay, Audio, and Replayability | High Replayability and Engaging Gameplay | `262f3c96-2b30-576f-becc-eef9f0b1dbd8:0` | false | `buss buss buss buss buss buss buss buss buss buss buss buss` | does not belong (agree) | Repeated-word spam. |
| 13 | `th_35b7d482d2e95fb3` | Appreciation for God Mode Accessibility | Appreciation for God Mode Accessibility Feature | `eb753226-afbf-53c9-b3f8-64bdba4e91ec:7` | false | `A small but nice QoL feature is when you open the "God" relationship menu, it opens automatically on whichever god you are standing in front of.` | does not belong (agree) | Relationship-menu QoL, not God Mode. |
| 14 | `th_b71651c4a4737742` | Praise for Art Style and Visual Direction | Stunning Art and Visual Design Praise | `63e91586-64dc-5760-a904-a3d52ef4696d:6` | false | `Darren Korb boasts an impressive vocal range in his role as Orpheus, and his score for the game overall is unforgettable. A key component of the game's beautiful ending is the theme played over the credits.` | does not belong (agree) | About music and voice, not art. |
| 15 | `th_7076ff80dcfa8285` | High Praise and Living Up to Hype | High Praise Living Up to the Hype | `45afece1-d599-5350-bf46-8ceb979f6918:0` | false | `As far as content made by and/or targeted at Tumblr gooners goes, this is pretty good.` | belongs (disagree) | Joking but still a "pretty good" verdict, like the theme's other generic-praise members. Low-moderate confidence. |
| 16 | `th_63283582eb1e3214` | Players Replaying After Nintendo Switch | Extensive Playtime and Replaying on Nintendo Switch | `e44df71e-7ff0-59f9-be23-f1c69ea40e4f:0` | true | `during the dark times of covid, this game was a beam of light. i bought it on the switch on a complete whim just because I heard good things online, and man.` | belongs (agree) | Bought on Switch. |
| 17 | `th_5a47d982e1218b67` | Fun Despite High Difficulty and Skill Level | Fun Despite High Difficulty and Personal Struggles | `5613aaf5-43e1-5149-bdbe-35232d0a2c9b:0` | true | `Challenging but rewarding` | belongs (agree) | Hard but rewarding. |
| 18 | `th_d2c5cdb6c4158541` | Appreciation for Petting Cerberus the Dog | Petting Cerberus and the Dog | `05c919c9-e19d-54da-9533-9463597adfd9:0` | true | `Good lore around characters, plus you can pet Cerberus.` | belongs (agree) | Pet Cerberus. |
| 19 | `th_e2f0fd7e30fad11d` | Praise for Game Storytelling and Gameplay | Praise for Game Storytelling and Gameplay | `8fb9a3c2-dfc9-5632-b72d-b5555880c715:0` | true | `Came in for the wreck and slash, stayed for the amazing voice lines, art style, and story. Developers payed superb attention to detail. 👍🏼` | belongs (agree) | Story and gameplay praise. |
| 20 | `th_b66578417a9d5cad` | Praise for Vast Unique Dialogue and Story | Praise for Vast Unique Dialogue and Story | `3456e36e-7eed-550b-ae5f-cc3845d7e36d:1` | true | `stories but its worth it. I laughed so hard on the characters conversations . Any one who played dead cells can easily complete this game too` | belongs (agree) | Character conversations. |
| 21 | `th_77db51c5df604d1b` | High Game Replayability | Exceptional Replayability | `ac594ed7-2e12-508b-bbd1-708d12bbecc8:0` | true | `Endlessly playable, highly recommended` | belongs (agree) | Replayability. |
| 22 | `th_40571b2ecd220776` | Rewarding Story Progression Through Repeated Deaths | Rewarding Story and Return to Hades' House | `3522b8f9-9e39-504a-b44a-bcf6a9f365cc:5` | true | `Every return to the House of Hades introduces new interactions and story developments that make continued play feel rewarding.` | belongs (agree) | Return to the House. |
| 23 | `th_1c95738ae59e96ab` | Widespread Praise for Hades Roguelike Gameplay Experience | Praise for Hades as a Roguelike Masterpiece | `f51a1c9a-0e44-5641-8b8c-6bc14770bcaf:1` | true | `After defeating Hades for the first time, the game quickly became boring and exhausting. All you do is continuously fight the same familiar enemies and bosses over and over again, and put together textbook combo builds. I just have no motivation left to get the ending for this game anymore.` | does not belong (disagree) | A negative review ("boring and exhausting", "no motivation left") kept under a praise theme. Clear disagreement. |
| 24 | `th_7076ff80dcfa8285` | High Praise and Living Up to Hype | High Praise Living Up to the Hype | `154ef34f-d3da-53e5-87c1-c5a1409a72b2:0` | true | `Very good, among my favourites` | belongs (agree) | Generic praise. |
| 25 | `th_11da6d4e641f26e0` | Highly addictive and engaging gameplay | Highly addictive and engaging gameplay | `59f9f65d-3c88-5859-8c9e-f55f55c6f1b9:0` | true | `The more you play it, the better it gets` | belongs (agree) | Engagement grows with play. |
| 26 | `th_9f9cce847d12239e` | Praise as One of the Best Roguelites | Praise as an Outstanding Roguelite Game | `f7e077f8-b44e-55da-ad9b-b5e8fb11f9c6:0` | true | `easily top 5 rougelites is a timeless masterpiece` | belongs (agree) | Top roguelite. |
| 27 | `th_50cdafc51f8d602a` | Appreciation for Greek Mythology Portrayal | Appreciation for Greek Mythology Portrayal | `e75d743c-0460-576b-8f68-6fa510600b9b:0` | true | `Realy good if you like mythologies` | belongs (agree) | Mythology. |
| 28 | `th_415a24a1e8cdc12c` | Praise for Hades Gameplay, Art, and Replayability | Widespread praise for gameplay, art, and addiction | `b85fe288-02d1-54e5-9663-ecaccdf9c853:0` | true | `maafkan ya, baru mainin game se goty ini` | belongs (agree) | Indonesian "GOTY-level game"; generic praise. |
| 29 | `th_dc60c096fc1672b9` | Praise for Engaging Storytelling and Addictive Gameplay | Praise for Engaging Storytelling and Addictive Gameplay | `fd20fb7d-70bf-55a0-b446-7fd898e1a6a1:0` | true | `love the story and mechanics, the graphics are just perfect, S tire game really` | belongs (agree) | Story and mechanics. |
| 30 | `th_7065b9522ac3efeb` | Addictive "Just One More Run" Gameplay Loop | Addictive "Just One More Run" Gameplay Loop | `d407d5d9-9903-5bab-91d2-e8143429b4eb:1` | true | `One of those rare games where "just one more run" actually means five more hours. Highly recommended.` | belongs (agree) | "Just one more run". |
<!-- PURITY_SAMPLE_END steam_1145360 -->

## Part C — Hades stored Shifting evidence

Historical flagged buckets: 4 / 6 scored buckets. Stored readouts marked Shifting: 2. A readout is the theme’s last defined day, not necessarily the dataset’s final day. Quotes are copied from temporal.json, not reselected B1 examples; the B1 200-character rule does not shorten this separate stored-evidence copy.

<!-- SHIFTING_THEME steam_1145360 th_1c95738ae59e96ab -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_1c95738ae59e96ab | Praise for Hades as a Roguelike Masterpiece | [35, 72] | 2026-08-28, 2026-10-04 | 72 | true | 6 | 3 | Judged by Claude (Opus) at the owner's request, 2026-10-23. Quotes on-topic (praise). Reported only. |

The snapshot records the quote-floor exclusion count, not the excluded block-ID list.
Stored quote: record `81efca63-3a43-5cd7-b1b0-5215e809ac9d`, block `81efca63-3a43-5cd7-b1b0-5215e809ac9d:0`: 
``````text
I bought this game on a discount and would happily buy it for double its original price. Can’t wait to press buy on hades 2. I would be absolutely rinsed of money if it was an arcade game.
9.5/10 (Wish I had seen it sooner)
``````
Stored quote: record `e9a79a04-d19f-5d79-9faf-37f835c573e5`, block `e9a79a04-d19f-5d79-9faf-37f835c573e5:0`: `I absolutely love Hades! The art and soundtrack are perfect. The voiceacting gives me goosebumps! I watched my parents play this when i was younger and now i get to play it.`
Stored quote: record `6959e920-45c0-51f7-952e-5018c430aeb3`, block `6959e920-45c0-51f7-952e-5018c430aeb3:0`: 
``````text
Hades is a roguelike. I love the story, characters, and dialogue.
Between the polished art direction and the amazing soundtrack, 
it's a game that leaves a lasting impression.
``````

<!-- SHIFTING_THEME steam_1145360 th_4288aee295c7feab -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_4288aee295c7feab | Praise as an Outstanding Roguelike Game | [50, 70] | 2026-09-12, 2026-10-02 | 70 | true | 7 | 1 | Quotes on-topic (roguelike praise). Reported only. |

The snapshot records the quote-floor exclusion count, not the excluded block-ID list.
Stored quote: record `6127f0f2-a0b1-5669-bf73-b8c0b9fa43bc`, block `6127f0f2-a0b1-5669-bf73-b8c0b9fa43bc:1`: `This is a beautifully well crafted game and I 100% recommend it if you play rogue-likes!`
Stored quote: record `d1e41a97-3cf2-5726-896a-424e13f2f597`, block `d1e41a97-3cf2-5726-896a-424e13f2f597:0`: 
``````text
The amount of times I’ve played this game over and over on both ps and pc is insane and I couldn’t recommend this game enough to anybody who love roguelikes.

If you like roguelike games then this is THE roguelike.
``````
Stored quote: record `a4d9d982-49f5-5383-a0d7-fe7beabe21ef`, block `a4d9d982-49f5-5383-a0d7-fe7beabe21ef:3`: `Never limit yourself to just any one singular weapons class, they all have there aspects that make each shine in their own regard. Cant recommend this game enough if you like roguelikes with great music and ambiance from beginning to end!`

## B1 — Monster Hunter Wilds (steam_2246340)

18 topics; 23 top-level themes; 26 themes including children.

| Dataset | Owner sign-off with no override | Owner/date | Notes |
| --- | --- | --- | --- |
| Monster Hunter Wilds | No: B1 FAIL (override entries needed) | Claude (Opus) for Hao Guo, 2026-10-23 | Judged by Claude (Opus) at the owner's request, 2026-10-23. B1 FAIL. 3 override entries: split th_e6a017343aaa0866 (non-English catch-all); merge the two general-praise topics; regroup the World/Rise comparisons with the disappointment topic. |

| Duplicate theme pair(s), owner only | Needed merge / split | Owner notes |
| --- | --- | --- |
| th_bd28c0953c912e7b ~ th_648918607690ab3c | merge (grp_f077721645923d10 into grp_351a24e095336ab5) | Judged by Claude (Opus) at the owner's request, 2026-10-23. General enjoyment, two topics. |
| th_8253076d6ce90e9d ~ th_6dd43a38be5ab403 | merge (th_8253076d6ce90e9d with the comparison themes) | Near-identical labels in two topics (one a child). |
| th_8253076d6ce90e9d ~ th_a8afc4443419e94e | merge | Comparison with earlier titles. |
| th_05d27c611ea4b9f6 ~ th_a8afc4443419e94e | none (same topic now; move together) | World comparisons. |
| th_66acf6ae537a27cf ~ th_969d92674e7629a5 | none (same topic) | PC performance, already grouped. |
| th_648918607690ab3c ~ th_9b58ca4ac822c7de ~ th_d4a3946746b2a8d1 | none (parent/children) | Overlapping praise children. |
| th_cc469476e92c70c4 ~ th_bd28c0953c912e7b | borderline, not required | Meme-style generic love. |
| th_e7eab3b04d4a233a ~ th_7ed396678721dd1e | borderline, not required | Combat vs weapon enjoyment. |

| Topic ID | Stored topic label | Root member themes | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- |
| grp_27d1735d905bca27 | Mixed Feedback on Focus and Wound Mechanics | th_6fa7e84c27b0bac2 | OK | Judged by Claude (Opus) at the owner's request, 2026-10-23. Focus/wound plus wider gear-system feedback (talismans, Artian); broader than label but coherent; quotes on-topic. |
| grp_310d61f16fa3172a | Gold Edition Backlash from Early Buyers | th_e7b911232fe46816 | OK | Gold Edition backlash; on-topic. |
| grp_3259211c0f21ecad | Capcom PC Optimization and Performance | th_66acf6ae537a27cf, th_969d92674e7629a5 | OK | Two near-duplicate PC performance themes, already grouped. |
| grp_337dc15fdcdf4829 | Confusing and Frustrating Co-Op Multiplayer System | th_0cb8dae943849af7 | OK | Co-op friction; on-topic. |
| grp_351a24e095336ab5 | Monster Hunter Wilds Reception and Series Comparisons | th_05d27c611ea4b9f6, th_648918607690ab3c, th_a8afc4443419e94e, th_ca4e8237e4a6b220 | split (th_05d27c611ea4b9f6, th_a8afc4443419e94e) | Mixes two subjects: overall enjoyment/praise (th_648918607690ab3c, th_ca4e8237e4a6b220) and comparisons with World/Rise (th_05d27c611ea4b9f6, th_a8afc4443419e94e). Move the comparison themes to grp_3bdffa0a7b19a6b9; the praise part receives grp_f077721645923d10. |
| grp_3bdffa0a7b19a6b9 | Disappointment Relative to Previous Monster Hunter Titles | th_8253076d6ce90e9d | merge (grp_351a24e095336ab5) | Disappointment relative to previous titles is the comparison subject; merge with th_05d27c611ea4b9f6 and th_a8afc4443419e94e. Its label also duplicates child th_6dd43a38be5ab403. |
| grp_423c465aa69cbf1b | Enjoyment of Hunting and Fighting Monsters | th_cc469476e92c70c4 | OK | Mostly meme-style generic love ("HUNT BIG MONSTER"). Borderline duplicate of general praise, not required. |
| grp_4b8f66c352c6f2b4 | Praise for Smooth and Satisfying Combat Gameplay | th_e7eab3b04d4a233a | OK | Combat praise; on-topic. Borderline overlap with grp_fee633c20f04255e, not required. |
| grp_4c4627369f6ca02b | Seikret Auto-Navigation and Tracking Automation | th_8b663c4759d308cc | OK | Seikret autopilot; on-topic. |
| grp_7c58f8232110715e | Disappointment with Story and Narrative Focus | th_114476ecad5efc8f | OK | Story/handler chatter; on-topic. |
| grp_8061e38d3d2e9278 | Combat Difficulty and Monster Mechanics Balance | th_ff154cf7eea83d08 | OK | Combat difficulty/monster mechanics; on-topic. |
| grp_879c31fa8c9e5140 | Gogmazios Endgame Weapon and RNG Grind Frustrations | th_f2b238e6521b438d | OK | Gogma RNG grind; on-topic. |
| grp_9843be7dee894060 | Frequent Game Crashes and Graphics Errors | th_af6a3a4dbfedd02f | OK | Crashes; on-topic. |
| grp_a0935d1053121bf1 | Excitement and Anticipation for Upcoming Expansion | th_e6a017343aaa0866, th_eb712aa653b7e6ed | split (th_e6a017343aaa0866) | Split out th_e6a017343aaa0866: a non-English catch-all (Portuguese, Thai, Russian, Turkish, Indonesian, Finnish) with no expansion content; its label is unsupported. th_eb712aa653b7e6ed (Ascendance) is coherent. |
| grp_bf7d8528fce4d326 | Praise for New Monsters and Roster Diversity | th_08a5364e1da4ad3d | OK | New monsters; on-topic. |
| grp_f077721645923d10 | High Player Enjoyment and Praise | th_bd28c0953c912e7b | merge (grp_351a24e095336ab5) | "High Player Enjoyment and Praise" is the same subject as th_648918607690ab3c ("Enjoyment and Recommendations"). Spotify R15 precedent. |
| grp_fe26a9e864a7b921 | Disputed Steam Deck Verified Status and Performance | th_1419b31124039260 | OK | Steam Deck verified dispute; specific and on-topic. |
| grp_fee633c20f04255e | Enjoyment and Satisfaction Across Diverse Weapon Types | th_7ed396678721dd1e | OK | Weapon mains; on-topic. |

**Topic grp_27d1735d905bca27 — Mixed Feedback on Focus and Wound Mechanics** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_27d1735d905bca27 -->
| Theme ID <!-- B1_THEME steam_2246340 th_6fa7e84c27b0bac2 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_6fa7e84c27b0bac2 | Mixed Feedback on Focus and Wound Mechanics | Top-level | VERIFIED | 52 | OK | Broader than label (talismans, decorations, Artian, dodges). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_6fa7e84c27b0bac2 1 --> record `faa3c4ed-108b-5123-93dc-b21078993b6b`, block `faa3c4ed-108b-5123-93dc-b21078993b6b:1`; centroid cosine 0.912; 158 characters: `Focus mode in Wilds really a great help for me that has a aiming issues in MH World, wound mechanic is cool mechanic with difference effects on every weapons.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_6fa7e84c27b0bac2 2 --> record `f2d53acc-4c7e-5098-9165-50021eaad6ca`, block `f2d53acc-4c7e-5098-9165-50021eaad6ca:12`; centroid cosine 0.912; 200 characters: `Sometimes I can deal more than 1000+ dmg in one hit, if the monsters have 3 close wounds etc. I didn't know that melee had special wound attacks for example. And I play on PC so first activating focus`
Set-aside — Not displayed because only two examples are requested: 50; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 8; records with any removed member block: 18; pre-purity removed member blocks (purity_removed_block_ids): 22; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 52.

**Topic grp_310d61f16fa3172a — Gold Edition Backlash from Early Buyers** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_310d61f16fa3172a -->
| Theme ID <!-- B1_THEME steam_2246340 th_e7b911232fe46816 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e7b911232fe46816 | Gold Edition Backlash from Early Buyers | Top-level | VERIFIED | 148 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_e7b911232fe46816 1 --> record `efe78846-3d85-5f17-9b90-141572c0b492`, block `efe78846-3d85-5f17-9b90-141572c0b492:2`; centroid cosine 0.920; 197 characters: `That's why the new Gold Edition feels like a slap in the face to early supporters. New players can now buy the base game and all the DLC for a much better price, while those of us who supported the`
Quote 2: <!-- B1_QUOTE steam_2246340 th_e7b911232fe46816 2 --> record `cc01651c-98a8-5bee-8067-683ee78ce8db`, block `cc01651c-98a8-5bee-8067-683ee78ce8db:1`; centroid cosine 0.919; 198 characters: `I'm extremely grateful for the dip in base game price, but its how they are handling the dlc. People (like myself) who pre-ordered this game's Premium Deluxe edition should not feel as though we are`
Set-aside — Not displayed because only two examples are requested: 146; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 46; records with any removed member block: 60; pre-purity removed member blocks (purity_removed_block_ids): 66; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 148.

**Topic grp_3259211c0f21ecad — Capcom PC Optimization and Performance** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_3259211c0f21ecad -->
| Theme ID <!-- B1_THEME steam_2246340 th_66acf6ae537a27cf --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_66acf6ae537a27cf | Capcom PC Optimization and Technical Issues | Top-level | VERIFIED | 44 | OK | Near-duplicate of th_969d92674e7629a5 (already grouped). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_66acf6ae537a27cf 1 --> record `b13ee47e-a5b0-5da0-b825-a16cf13ce521`, block `b13ee47e-a5b0-5da0-b825-a16cf13ce521:1`; centroid cosine 0.939; 198 characters: `capcom's consistency in care and quality when it comes to this franchise is seldom shown in other areas of the market. it was horrible with performance at the start but its amazing now from what ive`
Quote 2: <!-- B1_QUOTE steam_2246340 th_66acf6ae537a27cf 2 --> record `87a8f4b6-a37e-5f4b-983e-dc9ad836b523`, block `87a8f4b6-a37e-5f4b-983e-dc9ad836b523:2`; centroid cosine 0.933; 196 characters: `It shouldn't be ignored that the state the game launched in was pretty unacceptable. I don't know why Capcom keeps insisting on using an engine designed for horror games set in single buildings to`
Set-aside — Not displayed because only two examples are requested: 42; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 11; records with any removed member block: 12; pre-purity removed member blocks (purity_removed_block_ids): 14; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 44.

| Theme ID <!-- B1_THEME steam_2246340 th_969d92674e7629a5 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_969d92674e7629a5 | Mixed Perspectives on PC Optimization and Performance | Top-level | VERIFIED | 373 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_969d92674e7629a5 1 --> record `8b55cce7-9cf3-5a9a-927a-ad2e9e4e5bf1`, block `8b55cce7-9cf3-5a9a-927a-ad2e9e4e5bf1:21`; centroid cosine 0.936; 133 characters: `The game generally runs well for me today (~60 fps, 1080p), all things aside. It could be better, considering how low fidelity it is.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_969d92674e7629a5 2 --> record `f2c74223-4b5f-5c4a-b8e3-5a127db87e35`, block `f2c74223-4b5f-5c4a-b8e3-5a127db87e35:10`; centroid cosine 0.928; 198 characters: `Performance has gotten better since launch, but the game does not look THAT nice for how intensive it is. I don’t own one, but I do not believe that this game would run above 20 FPS on a Steam Deck.`
Set-aside — Not displayed because only two examples are requested: 371; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 12; records with any removed member block: 17; pre-purity removed member blocks (purity_removed_block_ids): 17; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 374.

**Topic grp_337dc15fdcdf4829 — Confusing and Frustrating Co-Op Multiplayer System** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_337dc15fdcdf4829 -->
| Theme ID <!-- B1_THEME steam_2246340 th_0cb8dae943849af7 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_0cb8dae943849af7 | Confusing and Frustrating Co-Op Multiplayer System | Top-level | VERIFIED | 39 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_0cb8dae943849af7 1 --> record `35a357ed-fd15-5c61-b1e1-5b5874b96f6e`, block `35a357ed-fd15-5c61-b1e1-5b5874b96f6e:3`; centroid cosine 0.907; 198 characters: `Onto the actual rest of the game, this feels like an overall downgrade compared to previous MH entries from the short time I tested it out. They somehow managed to make playing co-op a complete pain`
Quote 2: <!-- B1_QUOTE steam_2246340 th_0cb8dae943849af7 2 --> record `ff107e4e-f85f-5f69-aea3-a5c4289b5b55`, block `ff107e4e-f85f-5f69-aea3-a5c4289b5b55:0`; centroid cosine 0.903; 196 characters: `Trying to join your friends is a pain and we continually have issues with someone dropping. The quests scenes where you are supposed to run are railroaded and it kills the immersion of playing the`
Set-aside — Not displayed because only two examples are requested: 37; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 4; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 39.

**Topic grp_351a24e095336ab5 — Monster Hunter Wilds Reception and Series Comparisons** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_351a24e095336ab5 -->
| Theme ID <!-- B1_THEME steam_2246340 th_05d27c611ea4b9f6 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_05d27c611ea4b9f6 | Monster Hunter Wilds Gameplay and World Comparison | Top-level | VERIFIED | 92 | split | Comparisons/mixed opinions vs World; move to the comparison topic (grp_3bdffa0a7b19a6b9). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_05d27c611ea4b9f6 1 --> record `fcfc5bee-9091-5502-a869-6819469e9fe4`, block `fcfc5bee-9091-5502-a869-6819469e9fe4:3`; centroid cosine 0.939; 197 characters: `really the only negative thing i have to say about wilds is the performance and the graphics. everyone states that even with more modern hardware they still struggle to run the game at a consistent`
Quote 2: <!-- B1_QUOTE steam_2246340 th_05d27c611ea4b9f6 2 --> record `4335db53-c12d-5f19-b5cc-4a8cebafce04`, block `4335db53-c12d-5f19-b5cc-4a8cebafce04:5`; centroid cosine 0.934; 194 characters: `Overall, I'm really enjoying Wilds. Great combat, unique monsters, beautiful environments and the addition of the Seikret mounts make exploring and hunting feel like a great step forward for the`
Set-aside — Not displayed because only two examples are requested: 90; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 92.

| Theme ID <!-- B1_THEME steam_2246340 th_648918607690ab3c --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_648918607690ab3c | Monster Hunter Wilds Enjoyment and Recommendations | Top-level | VERIFIED | 366 | OK | General enjoyment; stays as the praise topic, receives th_bd28c0953c912e7b. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_648918607690ab3c 1 --> record `8a075922-85bd-5abd-b68d-46ca3ce6a5a1`, block `8a075922-85bd-5abd-b68d-46ca3ce6a5a1:0`; centroid cosine 0.952; 195 characters: `Monster Hunter Wilds has easily become one of my favorite games. I’ve put a ridiculous amount of time into it and somehow I still don’t get bored of hunting the same monsters over and over again.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_648918607690ab3c 2 --> record `4335db53-c12d-5f19-b5cc-4a8cebafce04`, block `4335db53-c12d-5f19-b5cc-4a8cebafce04:0`; centroid cosine 0.950; 198 characters: `Monster Hunter Wilds has been a really enjoyable experience for me. The combat is easily one of my favourite parts it feels satisfying, weighty and responsive, and there’s a great variety of weapons`
Set-aside — Not displayed because only two examples are requested: 364; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 15; records with any removed member block: 22; pre-purity removed member blocks (purity_removed_block_ids): 23; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 369.

| Theme ID <!-- B1_THEME steam_2246340 th_6dd43a38be5ab403 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_6dd43a38be5ab403 | Disappointment Compared to Previous Monster Hunter Titles | Child of th_648918607690ab3c | VERIFIED | 29 | OK | Child; disappointment under an enjoyment parent; label duplicates th_8253076d6ce90e9d. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_6dd43a38be5ab403 1 --> record `2b68a736-a081-56dc-8a39-b12dea30c963`, block `2b68a736-a081-56dc-8a39-b12dea30c963:7`; centroid cosine 0.959; 199 characters: `In the end, though, Monster Hunter Wilds is still a disappointment to me. I hope Capcom remembers what made this series so beloved over the years instead of chasing trends that don't improve the core`
Quote 2: <!-- B1_QUOTE steam_2246340 th_6dd43a38be5ab403 2 --> record `c18d7d72-1631-50dd-803f-a5ff742b013d`, block `c18d7d72-1631-50dd-803f-a5ff742b013d:0`; centroid cosine 0.952; 188 characters: `I'm coming into this as a massive fan of Monster Hunter: World, with hundreds of hours played. Unfortunately, Wilds has several design choices that completely killed the experience for me.`
Set-aside — Not displayed because only two examples are requested: 27; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 29.

| Theme ID <!-- B1_THEME steam_2246340 th_9b58ca4ac822c7de --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_9b58ca4ac822c7de | Enjoyment and Praise for Monster Hunter Experience | Child of th_648918607690ab3c | VERIFIED | 230 | OK | Child. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_9b58ca4ac822c7de 1 --> record `17721a2f-ca6e-5ca3-a797-b7f80d79810d`, block `17721a2f-ca6e-5ca3-a797-b7f80d79810d:0`; centroid cosine 0.959; 69 characters: `love the game, probably one of the best monster hunter games to date.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_9b58ca4ac822c7de 2 --> record `a5d9c3b2-13c4-5084-9a48-c8512aea1571`, block `a5d9c3b2-13c4-5084-9a48-c8512aea1571:0`; centroid cosine 0.952; 114 characters: `I love Monster Hunter.  This game is great, the weapons feel good to use, and there is good variety in play style.`
Set-aside — Not displayed because only two examples are requested: 228; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 26; records with any removed member block: 31; pre-purity removed member blocks (purity_removed_block_ids): 33; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 233.

| Theme ID <!-- B1_THEME steam_2246340 th_d4a3946746b2a8d1 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_d4a3946746b2a8d1 | Praise for Monster Hunter Wilds Series Evolution | Child of th_648918607690ab3c | VERIFIED | 79 | OK | Child; shares a quote with parent th_648918607690ab3c. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_d4a3946746b2a8d1 1 --> record `65ba5558-05bc-5702-a213-54a8177f9774`, block `65ba5558-05bc-5702-a213-54a8177f9774:0`; centroid cosine 0.968; 196 characters: `Monster Hunter is my favorite franchise of all time, and I personally think Wilds is as good as most other MH titles. I love that you are bringing back a lot more diversity in monster types, and I`
Quote 2: <!-- B1_QUOTE steam_2246340 th_d4a3946746b2a8d1 2 --> record `4335db53-c12d-5f19-b5cc-4a8cebafce04`, block `4335db53-c12d-5f19-b5cc-4a8cebafce04:0`; centroid cosine 0.967; 198 characters: `Monster Hunter Wilds has been a really enjoyable experience for me. The combat is easily one of my favourite parts it feels satisfying, weighty and responsive, and there’s a great variety of weapons`
Set-aside — Not displayed because only two examples are requested: 77; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 14; records with any removed member block: 18; pre-purity removed member blocks (purity_removed_block_ids): 19; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 80.

| Theme ID <!-- B1_THEME steam_2246340 th_a8afc4443419e94e --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_a8afc4443419e94e | Comparisons to Monster Hunter World and Rise | Top-level | VERIFIED | 40 | split | Comparisons to World/Rise; move to the comparison topic (grp_3bdffa0a7b19a6b9). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_a8afc4443419e94e 1 --> record `8bc5f19d-6af9-571b-afb5-4b6c135686f0`, block `8bc5f19d-6af9-571b-afb5-4b6c135686f0:0`; centroid cosine 0.927; 46 characters: `I love this game, but World is much better IMO`
Quote 2: <!-- B1_QUOTE steam_2246340 th_a8afc4443419e94e 2 --> record `e7a4bccc-a9ff-55d5-9929-0b8e1538b9c8`, block `e7a4bccc-a9ff-55d5-9929-0b8e1538b9c8:0`; centroid cosine 0.919; 90 characters: `recent updates make this game enjoyable. its still not world. but its better than rise IMO`
Set-aside — Not displayed because only two examples are requested: 38; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 41.

| Theme ID <!-- B1_THEME steam_2246340 th_ca4e8237e4a6b220 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_ca4e8237e4a6b220 | Praise for Monster Hunter Series Installment | Top-level | VERIFIED | 101 | OK | Series-fan praise; stays with general praise. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_ca4e8237e4a6b220 1 --> record `bd0c963d-c0c0-5d08-985f-26db2b808339`, block `bd0c963d-c0c0-5d08-985f-26db2b808339:4`; centroid cosine 0.941; 182 characters: `Overall it’s a nice game. Would recommend to people who wanna start their first MH game, IF you have the required specifications. Otherwise, just get Worldborne or Risebreak instead.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_ca4e8237e4a6b220 2 --> record `c9a6f890-288c-5c54-a0e4-1948c79f5ab4`, block `c9a6f890-288c-5c54-a0e4-1948c79f5ab4:1`; centroid cosine 0.940; 198 characters: `It feels really accessible compared to MH World, which makes it a lot more enjoyable for me. I really like the addition of Support Hunters and the Seikret. There's a lot more monster variety in this`
Set-aside — Not displayed because only two examples are requested: 99; Noncountable or unusable-span exclusions: 2; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 103.

**Topic grp_3bdffa0a7b19a6b9 — Disappointment Relative to Previous Monster Hunter Titles** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_3bdffa0a7b19a6b9 -->
| Theme ID <!-- B1_THEME steam_2246340 th_8253076d6ce90e9d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_8253076d6ce90e9d | Disappointment Relative to Previous Monster Hunter Titles | Top-level | VERIFIED | 61 | merge | With th_05d27c611ea4b9f6 and th_a8afc4443419e94e (comparison topic). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_8253076d6ce90e9d 1 --> record `b7a0c46f-6723-5f36-91ba-b421fc96d7ad`, block `b7a0c46f-6723-5f36-91ba-b421fc96d7ad:0`; centroid cosine 0.934; 161 characters: `Monster Hunter stands to be one of my favorite franchises to date. In being so, this game does not deserve to run this badly given how long it has been released.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_8253076d6ce90e9d 2 --> record `e1b39384-b00c-5268-94e3-7dda28ed9b38`, block `e1b39384-b00c-5268-94e3-7dda28ed9b38:9`; centroid cosine 0.932; 116 characters: `I'm sorry, but this is the first Monster Hunter title that has let me down. Genuinely. I hope the next one's better.`
Set-aside — Not displayed because only two examples are requested: 59; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 12; records with any removed member block: 13; pre-purity removed member blocks (purity_removed_block_ids): 13; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 62.

**Topic grp_423c465aa69cbf1b — Enjoyment of Hunting and Fighting Monsters** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_423c465aa69cbf1b -->
| Theme ID <!-- B1_THEME steam_2246340 th_cc469476e92c70c4 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_cc469476e92c70c4 | Enjoyment of Hunting and Fighting Monsters | Top-level | VERIFIED | 195 | OK | Meme-style generic love; borderline duplicate of general praise. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_cc469476e92c70c4 1 --> record `b2a8d96c-073c-57f7-a3cd-1ee14747bd3a`, block `b2a8d96c-073c-57f7-a3cd-1ee14747bd3a:0`; centroid cosine 0.922; 27 characters: `You can hunt big monster :]`
Quote 2: <!-- B1_QUOTE steam_2246340 th_cc469476e92c70c4 2 --> record `e9369d73-f2c3-5032-874c-f06b9215bb67`, block `e9369d73-f2c3-5032-874c-f06b9215bb67:0`; centroid cosine 0.915; 39 characters: `HUNT BIG MONSTER WITH BIG SWORD RAHHHHH`
Set-aside — Not displayed because only two examples are requested: 193; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 29; records with any removed member block: 33; pre-purity removed member blocks (purity_removed_block_ids): 33; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 196.

**Topic grp_4b8f66c352c6f2b4 — Praise for Smooth and Satisfying Combat Gameplay** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_4b8f66c352c6f2b4 -->
| Theme ID <!-- B1_THEME steam_2246340 th_e7eab3b04d4a233a --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e7eab3b04d4a233a | Praise for Smooth and Satisfying Combat Gameplay | Top-level | VERIFIED | 148 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_e7eab3b04d4a233a 1 --> record `9dba1513-d5e2-5843-b5c1-2a3f61f41fd5`, block `9dba1513-d5e2-5843-b5c1-2a3f61f41fd5:1`; centroid cosine 0.933; 200 characters: `The game is visually stunning and offers a gameplay loop that feels almost endless. There's a lot to dive into with all of the weapons, and the various amount of builds you can make with each of them.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_e7eab3b04d4a233a 2 --> record `0968df54-a035-5821-9cca-630dbe0edbed`, block `0968df54-a035-5821-9cca-630dbe0edbed:1`; centroid cosine 0.932; 186 characters: 
``````text
first, ill start with this;
the combat is very smooth, and it flows with every weapon no matter what one you choose. the movement and lock on, "focus" mechanic, is also done really well.
``````
Set-aside — Not displayed because only two examples are requested: 146; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 26; records with any removed member block: 29; pre-purity removed member blocks (purity_removed_block_ids): 29; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 148.

**Topic grp_4c4627369f6ca02b — Seikret Auto-Navigation and Tracking Automation** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_4c4627369f6ca02b -->
| Theme ID <!-- B1_THEME steam_2246340 th_8b663c4759d308cc --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_8b663c4759d308cc | Seikret Auto-Navigation and Tracking Automation | Top-level | VERIFIED | 87 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_8b663c4759d308cc 1 --> record `98b83bcc-bba8-58ac-912b-ce7421fbecab`, block `98b83bcc-bba8-58ac-912b-ce7421fbecab:1`; centroid cosine 0.905; 199 characters: `Exploration and learning the map? These pesky gameplay mechanics are no longer needed. Just auto-walk on the seikret to get from point A to point B. Gathering resources? Another waste of time. Capcom`
Quote 2: <!-- B1_QUOTE steam_2246340 th_8b663c4759d308cc 2 --> record `0242fc6d-02c9-5699-81a4-847c60b956f3`, block `0242fc6d-02c9-5699-81a4-847c60b956f3:2`; centroid cosine 0.905; 197 characters: `Actually, most of the time it also feels like a cutscene because you are always on a mount with an autopilot that follows the monster and any objective. This makes "hunting" irrelevant, There is no`
Set-aside — Not displayed because only two examples are requested: 85; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 13; records with any removed member block: 25; pre-purity removed member blocks (purity_removed_block_ids): 26; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 87.

**Topic grp_7c58f8232110715e — Disappointment with Story and Narrative Focus** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_7c58f8232110715e -->
| Theme ID <!-- B1_THEME steam_2246340 th_114476ecad5efc8f --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_114476ecad5efc8f | Disappointment with Story and Narrative Focus | Top-level | VERIFIED | 141 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_114476ecad5efc8f 1 --> record `f75d2d4a-071e-5861-9528-07a8fae9ecd8`, block `f75d2d4a-071e-5861-9528-07a8fae9ecd8:12`; centroid cosine 0.921; 198 characters: `This game's story leaves much to be desired, and honestly if this title didn't have any story at all I wouldn't complain in the slightest. I did listen to it all and watch every cutscene on my prior`
Quote 2: <!-- B1_QUOTE steam_2246340 th_114476ecad5efc8f 2 --> record `488afd77-9da3-5f75-8a17-faab0d90cd1c`, block `488afd77-9da3-5f75-8a17-faab0d90cd1c:0`; centroid cosine 0.919; 200 characters: `TL;DR It's just bad. From being extremely dumbed down (and not just from previous games, but in general) to having a disappointing story, it just sucks. At least the monsters are neat and the armor is`
Set-aside — Not displayed because only two examples are requested: 139; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 25; records with any removed member block: 29; pre-purity removed member blocks (purity_removed_block_ids): 29; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 141.

**Topic grp_8061e38d3d2e9278 — Combat Difficulty and Monster Mechanics Balance** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_8061e38d3d2e9278 -->
| Theme ID <!-- B1_THEME steam_2246340 th_ff154cf7eea83d08 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_ff154cf7eea83d08 | Combat Difficulty and Monster Mechanics Balance | Top-level | VERIFIED | 19 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_ff154cf7eea83d08 1 --> record `fed0e3a5-131b-5368-b171-781832ce29cf`, block `fed0e3a5-131b-5368-b171-781832ce29cf:6`; centroid cosine 0.922; 198 characters: 
``````text
And then there is the actual combat.

There is almost no challenge. Monsters spend huge amounts of time knocked down or locked into wound-break animations. You don't really have to learn their moves
``````
Quote 2: <!-- B1_QUOTE steam_2246340 th_ff154cf7eea83d08 2 --> record `89da6704-71f9-5898-95c8-9fad61d4522b`, block `89da6704-71f9-5898-95c8-9fad61d4522b:4`; centroid cosine 0.904; 199 characters: `Since the player characters tend to be quite slow, this is another spot where attacks often become unavoidable.  These design choices are to the game's detriment.  I'm not a fan of unavoidable deaths`
Set-aside — Not displayed because only two examples are requested: 17; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 19.

**Topic grp_879c31fa8c9e5140 — Gogmazios Endgame Weapon and RNG Grind Frustrations** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_879c31fa8c9e5140 -->
| Theme ID <!-- B1_THEME steam_2246340 th_f2b238e6521b438d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_f2b238e6521b438d | Gogmazios Endgame Weapon and RNG Grind Frustrations | Top-level | VERIFIED | 25 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_f2b238e6521b438d 1 --> record `510dea0d-c8a3-5d3b-857f-1f02f7ac213d`, block `510dea0d-c8a3-5d3b-857f-1f02f7ac213d:1`; centroid cosine 0.925; 199 characters: `The only downside I would say, but it's quite a personal taste, it's the endgame Gogmazios weapon grind. Talismans are already enough RNG grind to me and GoG weapons were a little bit over the top to`
Quote 2: <!-- B1_QUOTE steam_2246340 th_f2b238e6521b438d 2 --> record `657cc80c-3020-5440-9de8-1b75df32276b`, block `657cc80c-3020-5440-9de8-1b75df32276b:7`; centroid cosine 0.923; 170 characters: `The end game RNG is not that bad compared to other games, if you approach it with some strategy. I got all the meta gogma weapons for 4 different weapons within 60 kills.`
Set-aside — Not displayed because only two examples are requested: 23; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 4; records with any removed member block: 5; pre-purity removed member blocks (purity_removed_block_ids): 5; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 25.

**Topic grp_9843be7dee894060 — Frequent Game Crashes and Graphics Errors** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_9843be7dee894060 -->
| Theme ID <!-- B1_THEME steam_2246340 th_af6a3a4dbfedd02f --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_af6a3a4dbfedd02f | Frequent Game Crashes and Graphics Errors | Top-level | VERIFIED | 182 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_af6a3a4dbfedd02f 1 --> record `96b5c8bb-dfa4-564f-acf1-07952aae3a5d`, block `96b5c8bb-dfa4-564f-acf1-07952aae3a5d:0`; centroid cosine 0.936; 198 characters: `Frequent crashes render this amazing game nearly unplayable. I have tried so many potential fixes, from in-game settings adjustments to installing various driver versions and playing around with GPU`
Quote 2: <!-- B1_QUOTE steam_2246340 th_af6a3a4dbfedd02f 2 --> record `083d9a4e-0791-5f6c-82b7-92fabf356349`, block `083d9a4e-0791-5f6c-82b7-92fabf356349:0`; centroid cosine 0.932; 199 characters: `Even after the numerous updates, the game still crashes with AMD cards (Direct3D error) It's frustrating when you're almost done with a monster, only for the game to crash AGAIN and all that progress`
Set-aside — Not displayed because only two examples are requested: 180; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 14; records with any removed member block: 17; pre-purity removed member blocks (purity_removed_block_ids): 22; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 182.

**Topic grp_a0935d1053121bf1 — Excitement and Anticipation for Upcoming Expansion** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_a0935d1053121bf1 -->
| Theme ID <!-- B1_THEME steam_2246340 th_e6a017343aaa0866 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e6a017343aaa0866 | Anticipation for Future Expansion DLC | Top-level | VERIFIED | 64 | split | Off-topic: Turkish/Finnish quotes; members are a non-English catch-all with no expansion content. VERIFIED badge is unearned. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_e6a017343aaa0866 1 --> record `55c1f0c7-ec9f-5a4e-b1da-389764533b65`, block `55c1f0c7-ec9f-5a4e-b1da-389764533b65:0`; centroid cosine 0.863; 198 characters: `Millatan önce 131 de çıkan dark souls 2 daha iyi optimize edilmiş dark souls 2 nin pc portundan tek daha iyi yaptığı şey keyboard simgeleri eklemesi olmuş onun harici baya eğlenceli MH:WORLDun Devil`
Quote 2: <!-- B1_QUOTE steam_2246340 th_e6a017343aaa0866 2 --> record `44abe21d-3c27-5937-872b-9170e1e2d8c4`, block `44abe21d-3c27-5937-872b-9170e1e2d8c4:1`; centroid cosine 0.858; 196 characters: `Monster Hunter Wilds tarjoaa uskomattoman laajan ja monipuolisen maailman tutkittavaksi. Pelissä on tuskin lainkaan lataustaukoja, ja moninpeliominaisuus on toteutettu hyvin ja toimii loistavasti!`
Set-aside — Not displayed because only two examples are requested: 62; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 23; records with any removed member block: 28; pre-purity removed member blocks (purity_removed_block_ids): 29; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 64.

| Theme ID <!-- B1_THEME steam_2246340 th_eb712aa653b7e6ed --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_eb712aa653b7e6ed | Excitement and Anticipation for Ascendance Expansion | Top-level | VERIFIED | 46 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_eb712aa653b7e6ed 1 --> record `34e0f35d-f2d3-5adf-8d3b-ff326b9623f3`, block `34e0f35d-f2d3-5adf-8d3b-ff326b9623f3:0`; centroid cosine 0.943; 65 characters: `gud game, gonna sink more hours into this. excited for Ascendance`
Quote 2: <!-- B1_QUOTE steam_2246340 th_eb712aa653b7e6ed 2 --> record `05aa22d0-b0b5-57ef-acc7-e3ef92606a11`, block `05aa22d0-b0b5-57ef-acc7-e3ef92606a11:0`; centroid cosine 0.933; 122 characters: `Super fun game, and despite some initial performance bugs its been a pretty smooth ride so far. Super hyped for Ascendance`
Set-aside — Not displayed because only two examples are requested: 44; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 1; records with any removed member block: 1; pre-purity removed member blocks (purity_removed_block_ids): 1; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 46.

**Topic grp_bf7d8528fce4d326 — Praise for New Monsters and Roster Diversity** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_bf7d8528fce4d326 -->
| Theme ID <!-- B1_THEME steam_2246340 th_08a5364e1da4ad3d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_08a5364e1da4ad3d | Praise for New Monsters and Roster Diversity | Top-level | VERIFIED | 50 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_08a5364e1da4ad3d 1 --> record `71979692-72f7-5cd6-9abb-c5a3e131e233`, block `71979692-72f7-5cd6-9abb-c5a3e131e233:2`; centroid cosine 0.920; 183 characters: `Arkveld and Rey Dau are genuinely some of the best fights the series has come up with, and I especially love watching monster interactions. Theirs showcase just how powerful they are.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_08a5364e1da4ad3d 2 --> record `164feafb-c7ce-5c72-b551-d4b3101414d1`, block `164feafb-c7ce-5c72-b551-d4b3101414d1:1`; centroid cosine 0.913; 199 characters: `What I enjoyed most, however, were the new monsters added in, (but especially Zoh Shia and Rey Dau. They quickly became two of my favourite Monsters in the entire series). The level of detail and all`
Set-aside — Not displayed because only two examples are requested: 48; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 1; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 51.

**Topic grp_f077721645923d10 — High Player Enjoyment and Praise** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_f077721645923d10 -->
| Theme ID <!-- B1_THEME steam_2246340 th_bd28c0953c912e7b --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_bd28c0953c912e7b | High Player Enjoyment and Praise | Top-level | VERIFIED | 141 | merge | Generic praise; with th_648918607690ab3c (grp_351a24e095336ab5). |

Quote 1: <!-- B1_QUOTE steam_2246340 th_bd28c0953c912e7b 1 --> record `06c26dd1-0a64-5c57-938f-ababbd5d1bd3`, block `06c26dd1-0a64-5c57-938f-ababbd5d1bd3:0`; centroid cosine 0.928; 23 characters: `this game is really fun`
Quote 2: <!-- B1_QUOTE steam_2246340 th_bd28c0953c912e7b 2 --> record `1cb27b76-17d5-53b5-9d64-940918401c70`, block `1cb27b76-17d5-53b5-9d64-940918401c70:0`; centroid cosine 0.909; 49 characters: `most fun ive had from a game in a couple of years`
Set-aside — Not displayed because only two examples are requested: 139; Noncountable or unusable-span exclusions: 2; Pre-purity records no longer in this theme: 3; records with any removed member block: 4; pre-purity removed member blocks (purity_removed_block_ids): 4; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 143.

**Topic grp_fe26a9e864a7b921 — Disputed Steam Deck Verified Status and Performance** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_fe26a9e864a7b921 -->
| Theme ID <!-- B1_THEME steam_2246340 th_1419b31124039260 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_1419b31124039260 | Disputed Steam Deck Verified Status and Performance | Top-level | VERIFIED | 30 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_1419b31124039260 1 --> record `08433634-e69a-5a57-a62b-125f91c708a5`, block `08433634-e69a-5a57-a62b-125f91c708a5:0`; centroid cosine 0.951; 168 characters: `Steam Deck verified is a joke when it can't even keep a stable 30fps with minimum graphics settings and ultra-performance upscaling.  Looks awful and runs ever worse...`
Quote 2: <!-- B1_QUOTE steam_2246340 th_1419b31124039260 2 --> record `136340eb-1ccf-5e2d-9cff-689bf8dd3e5f`, block `136340eb-1ccf-5e2d-9cff-689bf8dd3e5f:10`; centroid cosine 0.930; 77 characters: `B: Steam deck supported!!! what a JoKE, it looks AwuFull and plays even WorSe`
Set-aside — Not displayed because only two examples are requested: 28; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 0; records with any removed member block: 0; pre-purity removed member blocks (purity_removed_block_ids): 0; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 30.

**Topic grp_fee633c20f04255e — Enjoyment and Satisfaction Across Diverse Weapon Types** (stored topic verdict: VERIFIED). <!-- B1_TOPIC steam_2246340 grp_fee633c20f04255e -->
| Theme ID <!-- B1_THEME steam_2246340 th_7ed396678721dd1e --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_7ed396678721dd1e | Enjoyment and Satisfaction Across Diverse Weapon Types | Top-level | VERIFIED | 34 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE steam_2246340 th_7ed396678721dd1e 1 --> record `b35b0d09-ef52-541a-809a-aa7aee2f1b10`, block `b35b0d09-ef52-541a-809a-aa7aee2f1b10:0`; centroid cosine 0.927; 164 characters: `Great gameplay, I play Greatsword and Hammer and they are both a lot of fun, being able to change direction while charging with the Greatsword makes it so powerful.`
Quote 2: <!-- B1_QUOTE steam_2246340 th_7ed396678721dd1e 2 --> record `5e26ae3a-3fc3-5831-b2e8-0b69052057c0`, block `5e26ae3a-3fc3-5831-b2e8-0b69052057c0:8`; centroid cosine 0.922; 199 characters: `I've used a bit of every weapon and i've got to say that everything feels rather satisfying. Before Wilds I was never a fan of the ranged weapons available but in this game? They feel great to use to`
Set-aside — Not displayed because only two examples are requested: 32; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 2; records with any removed member block: 2; pre-purity removed member blocks (purity_removed_block_ids): 2; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 34.

Dissolved pre-purity themes: 0; full record/block ledger at the dataset’s absolute ledger path above.

## Part C — Monster Hunter Wilds purity spot-check

Removed 347 / 3348 previously assigned root blocks (10.364397%). The existing 15 false + 15 true judgements are model answers, not owner answers. Mark your decision and notes in the blank columns.
Original file SHA-256: `e6ad5bec647d3787668163287f545cc292c263be2ba023fd6006c3220f314697`.
Embedded source headings are demoted to table fields; text is verbatim.

<!-- PURITY_SAMPLE_BEGIN steam_2246340 -->
| Sample | Theme | Pre-purity label | Current label | Block | Stored belongs | Text | Owner belongs / does not belong | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `th_114476ecad5efc8f` | Disappointment with Story and Forced Walking Sequences | Disappointment with Story and Narrative Focus | `6a4887f1-7e64-5598-8427-0312ff2f9e0a:0` | false | `im sry i refunded this game Ubisoft i want it back now` | does not belong (agree) | Judged by Claude (Opus) at the owner's request, 2026-10-23. Refund joke; not story. |
| 2 | `th_cc469476e92c70c4` | Enjoyment of Hunting and Fighting Monsters | Enjoyment of Hunting and Fighting Monsters | `b55a849e-6c29-5c83-8f06-27e222428ba3:0` | false | `beware of the demon with no eyes.` | does not belong (agree) | Cryptic monster reference; no enjoyment expressed. |
| 3 | `th_f2b238e6521b438d` | Gogmazios Endgame RNG Weapon Grind Frustrations | Gogmazios Endgame Weapon and RNG Grind Frustrations | `a46cb287-f37e-59e5-9c42-a824b7345728:0` | false | `Alright, between Fabius and Gogmazios, both naked and oiled up, who would win the twerk off?` | does not belong (agree) | Joke; not grind. |
| 4 | `th_66acf6ae537a27cf` | Capcom PC Performance and Optimization Issues | Capcom PC Optimization and Technical Issues | `f2d53acc-4c7e-5098-9165-50021eaad6ca:8` | false | `Also, CAPCOM could make the game single player based, add easy/medium/hard and hard hardcore mode, where you lose your character if you chart one time.` | does not belong (agree) | Difficulty-mode suggestion; not optimization. |
| 5 | `th_969d92674e7629a5` | PC Optimization and Hardware Performance Issues | Mixed Perspectives on PC Optimization and Performance | `27cfa243-a0f7-52eb-bec4-35397afd36b1:16` | false | `Textures are sometimes low-res or blocky, and using the high-res texture pack does nothing to change that (best not to use it).` | belongs (disagree) | Low-res textures and an ineffective HD pack are a graphics/technical complaint this theme covers (its members discuss graphics and the HD pack). |
| 6 | `th_0cb8dae943849af7` | Confusing and Frustrating Co-op Multiplayer Setup | Confusing and Frustrating Co-Op Multiplayer System | `32bf1d9d-b2ee-5dce-b5b5-86aeeb1e915d:2` | false | `Okay wait, WHAT am I supposed to do? Who are all these people? What am I supposed to do here?!"` | does not belong (agree) | No co-op content without context. |
| 7 | `th_6fa7e84c27b0bac2` | Focus Mode and Wound System Mechanics Feedback | Mixed Feedback on Focus and Wound Mechanics | `51aba959-bfe7-56ae-89c5-7e77b77ce4ae:28` | false | `Moving on, we can no longer craft decorations. This is what I really loved about the old games as well as Rise. I don't know why they decided to go against this as well as having very limited options when crafting talismans.` | does not belong (agree) | Decorations/talismans, not focus or wounds. |
| 8 | `th_9b58ca4ac822c7de` | Strong Reception Across New and Returning Players | Enjoyment and Praise for Monster Hunter Experience | `5e27f6ae-b5fd-510f-9197-e76304a4fa0c:0` | false | `its amazing how they took the monster hunter formula I liked so much and turned it into the single most hand-holding bottle-feeding garbage story on earth` | does not belong (agree) | Negative, under a praise theme. |
| 9 | `th_648918607690ab3c` | Monster Hunter Wilds Series Reception and Recommendation | Monster Hunter Wilds Enjoyment and Recommendations | `ff13ee8e-8127-5941-b20a-e0bbbd462e69:0` | false | `The preface of Monster Hunter Games (IMO):` | does not belong (agree) | Fragment heading. |
| 10 | `th_eb712aa653b7e6ed` | Excitement and Anticipation for Ascendance Expansion | Excitement and Anticipation for Ascendance Expansion | `052be3a6-1089-5353-a4cd-d815fda37897:0` | false | `Great game, my PC blew up when Lagiacrus used his nuke! But seriously its a great game that I would recommend to anyone.` | does not belong (agree) | No expansion anticipation. |
| 11 | `th_e7b911232fe46816` | Gold Edition Pricing Hurts Early Buyers | Gold Edition Backlash from Early Buyers | `2b171819-3dcd-5ad0-a1af-e24189b0460d:3` | false | `now would be a good time to dive in a give it go because it seems quite stable.` | does not belong (agree) | Positive stability remark; not backlash. |
| 12 | `th_08a5364e1da4ad3d` | Praise for New Monsters and Roster Diversity | Praise for New Monsters and Roster Diversity | `03012af3-0061-5c89-b090-4e1a3286a130:6` | false | `I am a huge fan of the wishlist system being reworked so I am spending more actual time playing rather than having to look up a wiki page about which monster part I need and how to get it. That alone made this experience much better for me, and was a frustration in World.` | does not belong (agree) | Wishlist system, not monsters. |
| 13 | `th_05d27c611ea4b9f6` | Player Opinions on Monster Hunter Wilds | Monster Hunter Wilds Gameplay and World Comparison | `276cdc87-fd8f-5186-9c50-5998b5cd51f0:1` | false | `I deeply reccomend for fiction and fantasy lovers, as well as wildlife and ecology lovers like me.` | does not belong (agree) | General recommendation, no comparison. Weak: fits the pre-purity label. |
| 14 | `th_a8afc4443419e94e` | Comparisons to Monster Hunter World and Rise | Comparisons to Monster Hunter World and Rise | `f8f29e97-6ecf-55c7-88b8-504c34c27f8a:14` | false | `During that brief moment, options that are normally grayed out suddenly become bright like the selectable ones. Then everything goes back to normal again.` | does not belong (agree) | UI glitch, not a comparison. |
| 15 | `th_af6a3a4dbfedd02f` | Frequent Game and GPU Driver Crashes | Frequent Game Crashes and Graphics Errors | `e3cccd23-c562-50be-af80-737d5be6df25:0` | false | `Seem like a fun game if the servers were somewhere in our Solar system. One day I can play online, another day I can't. One day I'm doing quests with other players, the next time: "Unable to connect to server. R1152-TAD-W79J:10002".` | does not belong (agree) | Server connection errors, not crashes/graphics errors. |
| 16 | `th_8253076d6ce90e9d` | Disappointment Compared to Previous Monster Hunter Titles | Disappointment Relative to Previous Monster Hunter Titles | `7379f84e-db9f-542a-a68b-0cf62076847a:16` | true | `it just happens to be one of the most ambitious and polished monster hunter we've gotten, yet people are still hating on every new thing a long surviving franchise has ever did.` | does not belong (disagree) | Defends Wilds as "most ambitious and polished"; the opposite of disappointment. |
| 17 | `th_eb712aa653b7e6ed` | Excitement and Anticipation for Ascendance Expansion | Excitement and Anticipation for Ascendance Expansion | `50a42994-2c19-5f18-9369-0a81e5d2c906:1` | true | `With the DLC now on the horizon, I recommend picking it up and reaching the endgame before the expansion releases. Overall, I highly recommend it. Very enjoyable game.` | belongs (agree) | DLC on the horizon. |
| 18 | `th_e7eab3b04d4a233a` | Smooth and Satisfying Combat and Weapons | Praise for Smooth and Satisfying Combat Gameplay | `adfd9d5c-4052-5487-bed3-087c408d0e8d:1` | true | `However, the monsters are well designed and it's the most responsive gameplay they've made to date.` | belongs (agree) | Responsive gameplay. |
| 19 | `th_e7b911232fe46816` | Gold Edition Pricing Hurts Early Buyers | Gold Edition Backlash from Early Buyers | `bbaf57b2-5c40-5a7b-ac2a-28bcd42c44e7:1` | true | `Instead, it seems like they're more focused on attracting new customers than rewarding the players who supported the game from day one. Fuck me I guess, thank you Capcom` | belongs (agree) | Day-one buyers unrewarded. |
| 20 | `th_ca4e8237e4a6b220` | Monster Hunter Series Comparisons and Entry Point | Praise for Monster Hunter Series Installment | `4a812784-f046-5c20-be3f-5ad1822e1a55:3` | true | `My first MH game was 4U.` | does not belong (disagree) | "My first MH game was 4U" is a context fragment with no praise. Low-moderate confidence (fits the pre-purity "entry point" label). |
| 21 | `th_05d27c611ea4b9f6` | Player Opinions on Monster Hunter Wilds | Monster Hunter Wilds Gameplay and World Comparison | `7865924a-b291-5eab-bc08-3ee85f0237d7:6` | true | `I would give Wilds a point for getting the fluff out of the way and getting to the good fights, low rank even ends with a spattering of great monsters.` | belongs (agree) | Opinion on Wilds' structure. |
| 22 | `th_af6a3a4dbfedd02f` | Frequent Game and GPU Driver Crashes | Frequent Game Crashes and Graphics Errors | `f778badf-ffab-56d9-be1f-318b4f34aca2:2` | true | `Cross-Platform Instability To ensure this wasn't an OS conflict, I thoroughly tested the game across both Windows and Linux. The results are identical. Even using a 9070 XT, the engine fundamentally refuses to run reliably.` | belongs (agree) | Instability across OSes. |
| 23 | `th_bd28c0953c912e7b` | High Player Enjoyment and Praise for Game | High Player Enjoyment and Praise | `84732fdb-9048-5685-9f79-86ca1b35938a:0` | true | `idk what im doing but its pretty yummy` | belongs (agree) | Enjoyment. |
| 24 | `th_ff154cf7eea83d08` | Monster Combat Difficulty and Mechanics Concerns | Combat Difficulty and Monster Mechanics Balance | `f64f5bc1-36d7-52cb-bc78-3e653d1cb5fb:7` | true | `It's honestly a game breaking mechanic that's still in the MH series, even up to Wilds. Another ridiculous aspect is that other players can HIT YOU if you don't have shockproof or w/e that gem is called. wtf? Are the devs on drugs? Of course people will troll doing that!` | belongs (agree) | Friendly-fire mechanic. |
| 25 | `th_969d92674e7629a5` | PC Optimization and Hardware Performance Issues | Mixed Perspectives on PC Optimization and Performance | `5f47f192-0a96-5ddf-b2a9-328dff660ab3:0` | true | `Man, I was so hyped for this at launch and immediately dropped it after 10rs of playtime due to the performace issues. But Fast forward a year later, I absolutely love it, they have addressed all the issues and it runs smoothly on linux. Ahh I missed my Guiding Moolight Great Sword.` | belongs (agree) | Performance then and now. |
| 26 | `th_66acf6ae537a27cf` | Capcom PC Performance and Optimization Issues | Capcom PC Optimization and Technical Issues | `8220c181-a74d-59b9-8182-05dd1925569f:0` | true | Verbatim text immediately below | belongs (agree) | Asks Capcom to fix optimization. |

Sample 26 text: 
``````text
this game is wild

(capcom please fix the dogwater optimization please please please)
``````

| Sample | Theme | Pre-purity label | Current label | Block | Stored belongs | Text | Owner belongs / does not belong | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 27 | `th_9b58ca4ac822c7de` | Strong Reception Across New and Returning Players | Enjoyment and Praise for Monster Hunter Experience | `e1cf84c3-6940-5b38-8868-e98f2046622b:0` | true | Verbatim text immediately below | belongs (agree) | Praise. |

Sample 27 text: 
``````text
one of the best games to play with friends and with support hunters

Happy Hunting
``````

| Sample | Theme | Pre-purity label | Current label | Block | Stored belongs | Text | Owner belongs / does not belong | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 28 | `th_f2b238e6521b438d` | Gogmazios Endgame RNG Weapon Grind Frustrations | Gogmazios Endgame Weapon and RNG Grind Frustrations | `657cc80c-3020-5440-9de8-1b75df32276b:8` | true | `Even if that's not your jam, the absolute best hypothetical weapons and charms are only around 10% better than the non RNG craftables, and the gap closes even more with 'good enough' RNG weapons, which are statistically very easy to get.` | belongs (agree) | RNG weapon gap. |
| 29 | `th_8b663c4759d308cc` | Criticism of Mount Autopilot and Diminished Tracking | Seikret Auto-Navigation and Tracking Automation | `aa3beffe-444d-5d04-999e-92b541e9ff9c:0` | true | `Okay game. I don't understand why monsters still run away when the Seikret dumb down the game mechanic. If you want a brainless action game this is an Okay game.` | belongs (agree) | Seikret dumbing down. |
| 30 | `th_6dd43a38be5ab403` | Disappointment Compared to Previous Series Entries | Disappointment Compared to Previous Monster Hunter Titles | `6d214791-95a8-5579-a681-f58c7330076b:4` | true | `In general MH Wilds add a lot of meaningless or overpowered mechanics, oversimplifies things that never needed to be simplified, and removes a lot of what made MH games a MH game.` | belongs (agree) | Worse than earlier MH. |
<!-- PURITY_SAMPLE_END steam_2246340 -->

## Part C — Monster Hunter Wilds stored Shifting evidence

Historical flagged buckets: 8 / 83 scored buckets. Stored readouts marked Shifting: 0. A readout is the theme’s last defined day, not necessarily the dataset’s final day. Quotes are copied from temporal.json, not reselected B1 examples; the B1 200-character rule does not shorten this separate stored-evidence copy.

<!-- SHIFTING_THEME steam_2246340 th_648918607690ab3c -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_648918607690ab3c | Monster Hunter Wilds Enjoyment and Recommendations | [15, 17, 47] | 2026-08-09, 2026-08-11, 2026-09-10 | 89 | false | not retained | not retained | Judged by Claude (Opus) at the owner's request, 2026-10-23. No stored quotes; nothing to judge. Reported only. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME steam_2246340 th_969d92674e7629a5 -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_969d92674e7629a5 | Mixed Perspectives on PC Optimization and Performance | [15, 50, 51, 54, 55] | 2026-08-09, 2026-09-13, 2026-09-14, 2026-09-17, 2026-09-18 | 78 | false | not retained | not retained | No stored quotes; nothing to judge. Reported only. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

## B1 — YouTube (gplay_com_google_android_youtube)

22 topics; 24 top-level themes; 34 themes including children.

| Dataset | Owner sign-off with no override | Owner/date | Notes |
| --- | --- | --- | --- |
| YouTube | No: B1 FAIL (override entries needed) | Claude (Opus) for Hao Guo, 2026-10-23 | Judged by Claude (Opus) at the owner's request, 2026-10-23. B1 FAIL. 3 merge entries (generic praise, 2 topics; app not working/opening/updating, 4 topics plus th_8c007010feaa3013; GIF comments, 2 topics) and 1 needed split no override can express (th_88ec2314adb358ba, a language bucket). |

| Duplicate theme pair(s), owner only | Needed merge / split | Owner notes |
| --- | --- | --- |
| th_f0c71d43266d926d ~ th_30728d6d152550d4 ~ th_bf5451aa2d1b3489 | merge (grp_865b0c2a00895416 into grp_919b6f8f6e4e2269) | Judged by Claude (Opus) at the owner's request, 2026-10-23. Generic app praise, two topics. |
| th_872c02478a2d7da3 ~ th_fb8312fddf6792e7 (and child th_b014637bc04b0be1) | merge (grp_b4b97d27c31b1ece into grp_c132bffe85281d4e) | App not working. |
| th_7ac6a3456afaff63 ~ th_fb8312fddf6792e7 | merge (grp_df23efbb290d6e1c into grp_c132bffe85281d4e) | Not working, in Hindi. |
| th_9571375c76a1f475 ~ th_fb8312fddf6792e7 | merge (grp_1932483c74ba1920 into grp_c132bffe85281d4e) | "Please open YouTube". |
| th_8c007010feaa3013 ~ th_89c0c008a1d20d10 | split th_8c007010feaa3013 from grp_92bf5bef67dc7918, merge into grp_c132bffe85281d4e | Update failures/prompts. |
| th_e33a137cbdef1b57 ~ th_211992e1568c829d | merge (grp_5d2c002d6463f9a1 into grp_8cec2e21f78c43db) | GIF comments feature. |
| th_47f357b49aef6093 ~ th_d2469a641fe94abf ~ th_85080890404cca07 | none (parent/children) | Ads, already grouped. |
| th_935f917faf239a78 ~ th_fb8312fddf6792e7 | needs re-clustering | Bengali not-working reports sit in a language bucket. |

| Topic ID | Stored topic label | Root member themes | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- |
| grp_0079c0264bf1c672 | Excessive and frequent video advertisements | th_85080890404cca07 | OK | Judged by Claude (Opus) at the owner's request, 2026-10-23. Ads; near-duplicate children already grouped. |
| grp_0ed40fee58397179 | Shorts Autoplaying Upon Opening the App | th_0633ade24f1828db | OK | Shorts on launch; on-topic. (Its stored Shifting quotes are off-topic; see Part C.) |
| grp_1932483c74ba1920 | Requests to Open YouTube | th_9571375c76a1f475 | merge (grp_c132bffe85281d4e) | "Please open YouTube for me" is the app-not-opening complaint; also contains channel self-promotion noise. |
| grp_50359ee93fec3bf0 | Videos Freezing or Stopping Playback | th_06cd8fd341b82e9f | OK | Playback freezing; on-topic. |
| grp_5d2c002d6463f9a1 | Opposition to GIF comments copying TikTok | th_211992e1568c829d | merge (grp_8cec2e21f78c43db) | Same feature (GIF comments). Stance does not separate cleanly: this theme holds requests ("I don't have one?") and the other's typical quote 2 is opposition. |
| grp_6f349e57472cda7a | Removal of Subscriptions Tab From Bottom Bar | th_082244fdd4007697 | OK | Subscriptions tab; on-topic. |
| grp_7aa0dd20e2d8d53d | Oversized and Dynamically Resizing Video Thumbnails | th_e63473495627a1ea | OK | Thumbnails; on-topic. |
| grp_865b0c2a00895416 | Appreciation for YouTube App and Content | th_f0c71d43266d926d | merge (grp_919b6f8f6e4e2269) | Generic app praise ("YouTube is very good app") identical in kind to grp_919b6f8f6e4e2269 ("this app is very good and useful"). Spotify R15 precedent. |
| grp_88b86b14753761be | YouTube Channel Deletions and Termination Appeals | th_282775be52e41541 | OK | Channel termination; on-topic. |
| grp_8cec2e21f78c43db | Requests for GIF Feature Access in Comments | th_e33a137cbdef1b57 | OK | GIF comments; receives grp_5d2c002d6463f9a1 (merge). Quote 2 contradicts the "requests" label. |
| grp_8ed9ebac1494a732 | Playlists looping instead of advancing to next | th_745cf08a5571b87c | OK | Playlist looping; on-topic. |
| grp_919b6f8f6e4e2269 | General App Praise and Positive Feedback | th_30728d6d152550d4, th_bf5451aa2d1b3489 | OK | Generic praise; receives grp_865b0c2a00895416 (merge). |
| grp_92bf5bef67dc7918 | App Update Problems and Negative UI Changes | th_8c007010feaa3013, th_9ed0a905b96fb7ef | split (th_8c007010feaa3013) | Mixes forced/failed update prompts (th_8c007010feaa3013) with UI-redesign dislike (th_9ed0a905b96fb7ef). Move th_8c007010feaa3013 to the app-not-working topic, where child th_89c0c008a1d20d10 already covers update failures. |
| grp_9471e45a92a7e70a | YouTube Premium Subscription Dissatisfaction and Ad Aggressiveness | th_a69d7441755915f7 | OK | Premium dissatisfaction; distinct from general ads. |
| grp_b4b97d27c31b1ece | App Not Working on Devices | th_872c02478a2d7da3 | merge (grp_c132bffe85281d4e) | "App Not Working on Devices" is the same complaint as "YouTube App Not Working or Opening". |
| grp_c132bffe85281d4e | YouTube App Not Working or Opening | th_fb8312fddf6792e7 | OK | App not working; receives grp_b4b97d27c31b1ece, grp_df23efbb290d6e1c, grp_1932483c74ba1920 and th_8c007010feaa3013. |
| grp_ca11003521fe12ee | Inability to Download Videos and Content | th_6b0080550b15d50e | OK | Downloads; on-topic. |
| grp_df23efbb290d6e1c | Hindi Reports of YouTube Not Working | th_7ac6a3456afaff63 | merge (grp_c132bffe85281d4e) | Language is not a topic: the Hindi not-working reports are the same complaint. The theme is also a Hindi grab-bag (ads, views, praise) that wants re-clustering. |
| grp_e1746ef68a734ed3 | Inappropriate sexual content, ads, and bots | th_acb05196122b085d | OK | Inappropriate ads/content; distinct. |
| grp_e8391dd9d63d4e95 | Forced AI Auto-Dubbing and Translation | th_d945061d760f5df9 | OK | AI dubbing/auto-translation; on-topic. |
| grp_f2ed64d70d435949 | Broken TV and Chromecast Casting Experience | th_0703eca3d8206ecd | OK | Casting; on-topic. |
| grp_f359e9acaaff4a93 | User Feedback and Issues in Bengali | th_88ec2314adb358ba | split (th_88ec2314adb358ba) | A script/language bucket (Bengali, Hindi, Devanagari and Latin gibberish, emoji strings) mixing every subject; quote 2 is emoji only. A theme-level override cannot fix it (one root theme); needs re-clustering or exclusion. |

**Topic grp_0079c0264bf1c672 — Excessive and frequent video advertisements** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_0079c0264bf1c672 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_85080890404cca07 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_85080890404cca07 | Excessive and frequent video advertisements | Top-level | VERIFIED | 1279 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_85080890404cca07 1 --> record `144dcae1-ed5d-5aa6-afdc-c90c3aefb19e`, block `144dcae1-ed5d-5aa6-afdc-c90c3aefb19e:0`; centroid cosine 0.953; 180 characters: `The amount of ads is INSANE. I genuinely can't watch a video for 5 minutes and another ad pops up. A few ad here and there is fine to me but every 5 or 10 minutes is just annoying.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_85080890404cca07 2 --> record `41681788-2d2a-5d7a-b493-5448430fd2f3`, block `41681788-2d2a-5d7a-b493-5448430fd2f3:0`; centroid cosine 0.949; 65 characters: `too much ads, literally every time I watch a video. That's awful!`
Set-aside — Not displayed because only two examples are requested: 1277; Noncountable or unusable-span exclusions: 19; Pre-purity records no longer in this theme: 42; records with any removed member block: 44; pre-purity removed member blocks (purity_removed_block_ids): 44; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 1298.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_32516dbf09db9ebf --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_32516dbf09db9ebf | Video Freezing or Lagging After Advertisements | Child of th_85080890404cca07 | VERIFIED | 109 | OK | Child. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_32516dbf09db9ebf 1 --> record `1c75a3cf-1b85-5153-8908-4174535c425d`, block `1c75a3cf-1b85-5153-8908-4174535c425d:0`; centroid cosine 0.936; 174 characters: `Now, for some reason when vids go to ads it just freezes on a black screen. You have to skip forward to force the ad and then jump back afterwards to get back where you were.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_32516dbf09db9ebf 2 --> record `103bb488-9598-51e8-a052-2925747868f3`, block `103bb488-9598-51e8-a052-2925747868f3:0`; centroid cosine 0.935; 198 characters: `If you're going to keep forking with new ways to show me more ads, at least test your changes. Gosh darn. Every time the video gets interrupted with an ad while in full screen mode, the screen turns`
Set-aside — Not displayed because only two examples are requested: 107; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 46; records with any removed member block: 47; pre-purity removed member blocks (purity_removed_block_ids): 47; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 109.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_47f357b49aef6093 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_47f357b49aef6093 | Excessive and Frequent Video Advertisements | Child of th_85080890404cca07 | VERIFIED | 398 | OK | Child; near-duplicate of th_d2469a641fe94abf and parent. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_47f357b49aef6093 1 --> record `17401059-54fd-590d-951a-b126e8b85fe0`, block `17401059-54fd-590d-951a-b126e8b85fe0:0`; centroid cosine 0.963; 193 characters: `YouTube ads have become excessive. I'm seeing ads almost every 5 minutes on both regular videos and Shorts, making the viewing experience frustrating. I understand ads support creators, but the`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_47f357b49aef6093 2 --> record `9404aa50-74c9-54bd-9d37-260ad716e43b`, block `9404aa50-74c9-54bd-9d37-260ad716e43b:0`; centroid cosine 0.954; 116 characters: `youtube have become extremely frustrating. so many ads in a minute. atleast 2 or 3 ads coming together in one video.`
Set-aside — Not displayed because only two examples are requested: 396; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 7; records with any removed member block: 8; pre-purity removed member blocks (purity_removed_block_ids): 8; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 398.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_d2469a641fe94abf --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_d2469a641fe94abf | Excessive and Annoying Advertisements | Child of th_85080890404cca07 | VERIFIED | 455 | OK | Child. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_d2469a641fe94abf 1 --> record `53d67bdf-beb9-5571-aec3-5d6c33416172`, block `53d67bdf-beb9-5571-aec3-5d6c33416172:0`; centroid cosine 0.956; 20 characters: `the ads are too much`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_d2469a641fe94abf 2 --> record `7021b6fc-cbb2-5df4-9db0-24224d8eda61`, block `7021b6fc-cbb2-5df4-9db0-24224d8eda61:0`; centroid cosine 0.953; 25 characters: `too much ads, it annoying`
Set-aside — Not displayed because only two examples are requested: 453; Noncountable or unusable-span exclusions: 17; Pre-purity records no longer in this theme: 8; records with any removed member block: 8; pre-purity removed member blocks (purity_removed_block_ids): 8; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 472.

**Topic grp_0ed40fee58397179 — Shorts Autoplaying Upon Opening the App** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_0ed40fee58397179 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_0633ade24f1828db --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_0633ade24f1828db | Shorts Autoplaying Upon Opening the App | Top-level | VERIFIED | 456 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_0633ade24f1828db 1 --> record `d178e94a-b06c-50ed-9c68-2cd10dadf380`, block `d178e94a-b06c-50ed-9c68-2cd10dadf380:0`; centroid cosine 0.950; 194 characters: `Every time I open the app it automatically launches shorts even though I don't want it to. When I watch long form videos I get so many ads that it ruins my viewing experience. Also, searching up`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_0633ade24f1828db 2 --> record `af1c5d40-e47f-5408-bf58-da579dc8b0c2`, block `af1c5d40-e47f-5408-bf58-da579dc8b0c2:0`; centroid cosine 0.949; 167 characters: `YouTube, please let us turn off Shorts from playing every time we open the app. I absolutely hated it. It is incredibly annoying, especially if I've never selected it.`
Set-aside — Not displayed because only two examples are requested: 454; Noncountable or unusable-span exclusions: 2; Pre-purity records no longer in this theme: 122; records with any removed member block: 128; pre-purity removed member blocks (purity_removed_block_ids): 129; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 458.

**Topic grp_1932483c74ba1920 — Requests to Open YouTube** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_1932483c74ba1920 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_9571375c76a1f475 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_9571375c76a1f475 | Requests to Open YouTube | Top-level | VERIFIED | 282 | merge | With the app-not-working topic; includes channel self-promotion noise. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_9571375c76a1f475 1 --> record `e8b72259-3f3c-5af8-9aba-68be88af0f75`, block `e8b72259-3f3c-5af8-9aba-68be88af0f75:0`; centroid cosine 0.946; 38 characters: `Please sir open the my youtube channel`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_9571375c76a1f475 2 --> record `44c5386f-4d1e-5e02-82a7-a2429960e19c`, block `44c5386f-4d1e-5e02-82a7-a2429960e19c:0`; centroid cosine 0.937; 20 characters: `Please on my YouTube`
Set-aside — Not displayed because only two examples are requested: 280; Noncountable or unusable-span exclusions: 33; Pre-purity records no longer in this theme: 81; records with any removed member block: 81; pre-purity removed member blocks (purity_removed_block_ids): 83; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 315.

**Topic grp_50359ee93fec3bf0 — Videos Freezing or Stopping Playback** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_50359ee93fec3bf0 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_06cd8fd341b82e9f --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_06cd8fd341b82e9f | Videos Freezing or Stopping Playback | Top-level | VERIFIED | 367 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_06cd8fd341b82e9f 1 --> record `92de9c5f-d25c-5c7a-ba3b-1241b6364b91`, block `92de9c5f-d25c-5c7a-ba3b-1241b6364b91:0`; centroid cosine 0.924; 100 characters: `No video is playing, it only plays for 5 seconds and then stops. It's playing very poorly. Fix it. 💩`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_06cd8fd341b82e9f 2 --> record `a2e1355f-5b93-53f3-b013-3f1a25d03d21`, block `a2e1355f-5b93-53f3-b013-3f1a25d03d21:0`; centroid cosine 0.924; 135 characters: `Videos keep freezing while the audio continues playing. I have to close the entire app to *hopefully* get it back on track for a while.`
Set-aside — Not displayed because only two examples are requested: 365; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 54; records with any removed member block: 54; pre-purity removed member blocks (purity_removed_block_ids): 55; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 370.

**Topic grp_5d2c002d6463f9a1 — Opposition to GIF comments copying TikTok** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_5d2c002d6463f9a1 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_211992e1568c829d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_211992e1568c829d | Opposition to GIF comments copying TikTok | Top-level | VERIFIED | 127 | merge | With th_e33a137cbdef1b57 (GIF comments). |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_211992e1568c829d 1 --> record `ac8f9221-0dad-5ef9-ab0f-01de0f48acb4`, block `ac8f9221-0dad-5ef9-ab0f-01de0f48acb4:0`; centroid cosine 0.941; 103 characters: `why is no one talking about the GIFs? YouTube is becoming TikTok and Instagram. this isn't good at all.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_211992e1568c829d 2 --> record `9c56f0cb-7340-5131-add1-d9fb51f467f1`, block `9c56f0cb-7340-5131-add1-d9fb51f467f1:0`; centroid cosine 0.939; 177 characters: `its a good app overrall, im just sad that they added gifs. :( youtube wont be a great place to share your opinions anymore if those tiktok comments are migrating there or smth..`
Set-aside — Not displayed because only two examples are requested: 125; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 14; records with any removed member block: 14; pre-purity removed member blocks (purity_removed_block_ids): 14; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 127.

**Topic grp_6f349e57472cda7a — Removal of Subscriptions Tab From Bottom Bar** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_6f349e57472cda7a -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_082244fdd4007697 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_082244fdd4007697 | Removal of Subscriptions Tab From Bottom Bar | Top-level | VERIFIED | 155 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_082244fdd4007697 1 --> record `9b00f28d-f488-5fc3-9fa2-aa067be52a2d`, block `9b00f28d-f488-5fc3-9fa2-aa067be52a2d:0`; centroid cosine 0.938; 62 characters: `why did you take away the subscriptions tab? I dont like this.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_082244fdd4007697 2 --> record `88104edd-f638-5b11-b733-4ed467bb6e46`, block `88104edd-f638-5b11-b733-4ed467bb6e46:0`; centroid cosine 0.937; 197 characters: `terrible UI changes lately. the subscriptions tab being moved to the top of the screen and now the "upload content" being where subs used to be is an awful move. this might benefit content creators`
Set-aside — Not displayed because only two examples are requested: 153; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 41; records with any removed member block: 43; pre-purity removed member blocks (purity_removed_block_ids): 43; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 155.

**Topic grp_7aa0dd20e2d8d53d — Oversized and Dynamically Resizing Video Thumbnails** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_7aa0dd20e2d8d53d -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_e63473495627a1ea --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e63473495627a1ea | Oversized and Dynamically Resizing Video Thumbnails | Top-level | VERIFIED | 411 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_e63473495627a1ea 1 --> record `013f641b-2a22-5d72-8210-4fa1abf8b813`, block `013f641b-2a22-5d72-8210-4fa1abf8b813:0`; centroid cosine 0.933; 200 characters: `Go back to the old video grid style. this new style on android tablets is annoying. I will be scrolling and the thumbnails switch to huge tablet filled thumbnails randomly. Who thought this was a good`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_e63473495627a1ea 2 --> record `8cf8e5ff-286b-5b99-97ca-30d7f0e5bc7e`, block `8cf8e5ff-286b-5b99-97ca-30d7f0e5bc7e:0`; centroid cosine 0.931; 167 characters: `The new update is suck. Why is the video thumbnail so big af on the tablet??? It's not just big, but abnormally big wth youtube? It's annoying me all the time, FIX IT!`
Set-aside — Not displayed because only two examples are requested: 409; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 101; records with any removed member block: 109; pre-purity removed member blocks (purity_removed_block_ids): 110; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 412.

**Topic grp_865b0c2a00895416 — Appreciation for YouTube App and Content** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_865b0c2a00895416 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_f0c71d43266d926d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_f0c71d43266d926d | Appreciation for YouTube App and Content | Top-level | VERIFIED | 1299 | merge | Generic praise; with grp_919b6f8f6e4e2269. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_f0c71d43266d926d 1 --> record `5bdea7f2-0214-514d-bbef-2d8c3b843756`, block `5bdea7f2-0214-514d-bbef-2d8c3b843756:0`; centroid cosine 0.947; 29 characters: `YouTube is very good app 😁😁😁😁`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_f0c71d43266d926d 2 --> record `c3c40072-3092-524e-902a-4d0d6ae375fa`, block `c3c40072-3092-524e-902a-4d0d6ae375fa:0`; centroid cosine 0.942; 43 characters: `this is Very Important app 👏 i love YouTube`
Set-aside — Not displayed because only two examples are requested: 1297; Noncountable or unusable-span exclusions: 55; Pre-purity records no longer in this theme: 111; records with any removed member block: 112; pre-purity removed member blocks (purity_removed_block_ids): 112; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 1354.

**Topic grp_88b86b14753761be — YouTube Channel Deletions and Termination Appeals** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_88b86b14753761be -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_282775be52e41541 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_282775be52e41541 | YouTube Channel Deletions and Termination Appeals | Top-level | VERIFIED | 143 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_282775be52e41541 1 --> record `d09316ea-0026-5ace-88f7-bd795ecf9173`, block `d09316ea-0026-5ace-88f7-bd795ecf9173:0`; centroid cosine 0.939; 82 characters: `you tube removed my channel 😒 this is so bad for me please don't give 5 stars ✨️ 🙏`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_282775be52e41541 2 --> record `099ab3c7-156d-5469-87b4-8238d8e7e23b`, block `099ab3c7-156d-5469-87b4-8238d8e7e23b:0`; centroid cosine 0.932; 132 characters: `the channel was no reason for the my channel deleted but this YouTube was delete this my channel please not support this YouTube 😭😭😭`
Set-aside — Not displayed because only two examples are requested: 141; Noncountable or unusable-span exclusions: 1; Pre-purity records no longer in this theme: 34; records with any removed member block: 37; pre-purity removed member blocks (purity_removed_block_ids): 39; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 144.

**Topic grp_8cec2e21f78c43db — Requests for GIF Feature Access in Comments** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_8cec2e21f78c43db -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_e33a137cbdef1b57 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_e33a137cbdef1b57 | Requests for GIF Feature Access in Comments | Top-level | VERIFIED | 444 | OK | Quote 2 ("why they added gifs") is opposition, off-label; members mix stances. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_e33a137cbdef1b57 1 --> record `42c4737e-5c5f-51ac-8c73-885255791fa7`, block `42c4737e-5c5f-51ac-8c73-885255791fa7:0`; centroid cosine 0.932; 33 characters: `10/10 😭 please give me Gif access`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_e33a137cbdef1b57 2 --> record `b90b4199-2994-5e0c-8e53-01f5122288b0`, block `b90b4199-2994-5e0c-8e53-01f5122288b0:0`; centroid cosine 0.932; 38 characters: `good app but why they added gifs bro 😭`
Set-aside — Not displayed because only two examples are requested: 442; Noncountable or unusable-span exclusions: 7; Pre-purity records no longer in this theme: 31; records with any removed member block: 31; pre-purity removed member blocks (purity_removed_block_ids): 31; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 451.

**Topic grp_8ed9ebac1494a732 — Playlists looping instead of advancing to next** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_8ed9ebac1494a732 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_745cf08a5571b87c --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_745cf08a5571b87c | Playlists looping instead of advancing to next | Top-level | VERIFIED | 136 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_745cf08a5571b87c 1 --> record `6b83f710-6f03-5224-adf1-45d4228c2fcd`, block `6b83f710-6f03-5224-adf1-45d4228c2fcd:0`; centroid cosine 0.943; 124 characters: `i would love it if playlists didnt play the same video regardless of if repeat is on. such a sad buggy mess of a website/app`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_745cf08a5571b87c 2 --> record `4e0fc8ee-ea43-5eec-92ea-948aaafa5a32`, block `4e0fc8ee-ea43-5eec-92ea-948aaafa5a32:1`; centroid cosine 0.934; 191 characters: `this is frustrating because the original playlist was automatic and played all videos, and now this playlist is manually needing to scroll and stuck in small loops. YouTube please patch this.`
Set-aside — Not displayed because only two examples are requested: 134; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 40; records with any removed member block: 43; pre-purity removed member blocks (purity_removed_block_ids): 44; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 136.

**Topic grp_919b6f8f6e4e2269 — General App Praise and Positive Feedback** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_919b6f8f6e4e2269 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_30728d6d152550d4 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_30728d6d152550d4 | App Praise and Positive Feedback | Top-level | VERIFIED | 1036 | OK | Near-duplicate of th_bf5451aa2d1b3489 (already grouped) and th_f0c71d43266d926d. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_30728d6d152550d4 1 --> record `f79633de-2d2e-52ad-b631-7b619fa1edb8`, block `f79633de-2d2e-52ad-b631-7b619fa1edb8:0`; centroid cosine 0.964; 34 characters: `this app is very good and useful 👍`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_30728d6d152550d4 2 --> record `a24a9669-59ba-53db-9301-06d594cabfc7`, block `a24a9669-59ba-53db-9301-06d594cabfc7:0`; centroid cosine 0.962; 21 characters: `This app is very good`
Set-aside — Not displayed because only two examples are requested: 1034; Noncountable or unusable-span exclusions: 106; Pre-purity records no longer in this theme: 41; records with any removed member block: 42; pre-purity removed member blocks (purity_removed_block_ids): 42; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 1142.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_bf5451aa2d1b3489 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_bf5451aa2d1b3489 | Positive App Praise and Encouragement | Top-level | VERIFIED | 1077 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_bf5451aa2d1b3489 1 --> record `9c436cef-b443-5f77-b621-024cee6da628`, block `9c436cef-b443-5f77-b621-024cee6da628:0`; centroid cosine 0.901; 31 characters: `very good 👍👍👌 love it 😍❤️♥️❤️❤️`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_bf5451aa2d1b3489 2 --> record `88cb6d5c-0299-507e-ae12-edc2dd3d3ae3`, block `88cb6d5c-0299-507e-ae12-edc2dd3d3ae3:0`; centroid cosine 0.898; 21 characters: `very nice and good 💙😉`
Set-aside — Not displayed because only two examples are requested: 1075; Noncountable or unusable-span exclusions: 22; Pre-purity records no longer in this theme: 162; records with any removed member block: 190; pre-purity removed member blocks (purity_removed_block_ids): 201; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 1099.

**Topic grp_92bf5bef67dc7918 — App Update Problems and Negative UI Changes** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_92bf5bef67dc7918 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_8c007010feaa3013 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_8c007010feaa3013 | App Update Difficulties and Constant Update Prompts | Top-level | VERIFIED | 234 | split | Update prompts/failures; move to the app-not-working topic (duplicate of child th_89c0c008a1d20d10). |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_8c007010feaa3013 1 --> record `0ce092f9-ce99-5616-bba8-2de39ce5a9ec`, block `0ce092f9-ce99-5616-bba8-2de39ce5a9ec:0`; centroid cosine 0.913; 22 characters: `Repeatedly need update`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_8c007010feaa3013 2 --> record `500ae0e3-cfb9-5a57-9fba-4613d72334ec`, block `500ae0e3-cfb9-5a57-9fba-4613d72334ec:0`; centroid cosine 0.912; 26 characters: `it is telling me to update`
Set-aside — Not displayed because only two examples are requested: 232; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 15; records with any removed member block: 15; pre-purity removed member blocks (purity_removed_block_ids): 15; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 237.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_9ed0a905b96fb7ef --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_9ed0a905b96fb7ef | App UI Updates Make Experience Worse | Top-level | VERIFIED | 393 | OK | Mostly general "app got worse" negativity plus UI. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_9ed0a905b96fb7ef 1 --> record `578223dc-9e10-5dd8-9a97-7d1093ae7fdb`, block `578223dc-9e10-5dd8-9a97-7d1093ae7fdb:0`; centroid cosine 0.939; 114 characters: `the new UI is absolutely awful. makes me wonder if anyone even tries to use it before sending it out in an update.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_9ed0a905b96fb7ef 2 --> record `4e713e4b-889e-50b7-95db-fb407c4e9340`, block `4e713e4b-889e-50b7-95db-fb407c4e9340:0`; centroid cosine 0.928; 107 characters: `Every update to the app is worse than the last. Excessive ads and aweful UI changes make it painful to use.`
Set-aside — Not displayed because only two examples are requested: 391; Noncountable or unusable-span exclusions: 14; Pre-purity records no longer in this theme: 80; records with any removed member block: 80; pre-purity removed member blocks (purity_removed_block_ids): 80; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 407.

**Topic grp_9471e45a92a7e70a — YouTube Premium Subscription Dissatisfaction and Ad Aggressiveness** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_9471e45a92a7e70a -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_a69d7441755915f7 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_a69d7441755915f7 | YouTube Premium Subscription Dissatisfaction and Ad Aggressiveness | Top-level | VERIFIED | 378 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_a69d7441755915f7 1 --> record `6522355d-c5e8-541f-a461-2f5158016aa9`, block `6522355d-c5e8-541f-a461-2f5158016aa9:1`; centroid cosine 0.925; 164 characters: `I pay a lot for the dumb premium stop making the app worse. p.s. why do downloaded videos play the next video automatically even though that is turned off. annoying`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_a69d7441755915f7 2 --> record `dcc6ab4c-0d1c-51ed-94b4-a1c6c2f5eddb`, block `dcc6ab4c-0d1c-51ed-94b4-a1c6c2f5eddb:0`; centroid cosine 0.924; 199 characters: `everything was good until they had the premium option. I'm not able to do normal things as a non premium user, even downloads i can't install them because I'm not premium. the premium subscription is`
Set-aside — Not displayed because only two examples are requested: 376; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 35; records with any removed member block: 38; pre-purity removed member blocks (purity_removed_block_ids): 40; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 378.

**Topic grp_b4b97d27c31b1ece — App Not Working on Devices** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_b4b97d27c31b1ece -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_872c02478a2d7da3 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_872c02478a2d7da3 | App Not Working on Devices | Top-level | VERIFIED | 491 | merge | Same complaint as th_fb8312fddf6792e7. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_872c02478a2d7da3 1 --> record `4fa6802b-a18a-53a0-8c27-d30de9705375`, block `4fa6802b-a18a-53a0-8c27-d30de9705375:0`; centroid cosine 0.920; 33 characters: `my app does not want to work.....`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_872c02478a2d7da3 2 --> record `9c3d243d-784e-55c4-9f73-e6c03b9008c5`, block `9c3d243d-784e-55c4-9f73-e6c03b9008c5:0`; centroid cosine 0.917; 31 characters: `App not working on this device.`
Set-aside — Not displayed because only two examples are requested: 489; Noncountable or unusable-span exclusions: 28; Pre-purity records no longer in this theme: 27; records with any removed member block: 27; pre-purity removed member blocks (purity_removed_block_ids): 27; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 519.

**Topic grp_c132bffe85281d4e — YouTube App Not Working or Opening** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_c132bffe85281d4e -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_fb8312fddf6792e7 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_fb8312fddf6792e7 | YouTube App Not Working or Opening | Top-level | VERIFIED | 640 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_fb8312fddf6792e7 1 --> record `47444632-7988-5250-822e-f33124ca29f4`, block `47444632-7988-5250-822e-f33124ca29f4:0`; centroid cosine 0.944; 32 characters: `Please my YouTube is not working`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_fb8312fddf6792e7 2 --> record `46562cee-9cb8-5b37-97e9-7c0e6f56145e`, block `46562cee-9cb8-5b37-97e9-7c0e6f56145e:0`; centroid cosine 0.942; 41 characters: `My YouTube is not working please solve it`
Set-aside — Not displayed because only two examples are requested: 638; Noncountable or unusable-span exclusions: 72; Pre-purity records no longer in this theme: 51; records with any removed member block: 51; pre-purity removed member blocks (purity_removed_block_ids): 51; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 712.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_3f90560f14570fd9 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_3f90560f14570fd9 | YouTube App Not Working Properly | Child of th_fb8312fddf6792e7 | VERIFIED | 107 | OK | Child. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_3f90560f14570fd9 1 --> record `d4192c59-b4e8-556f-9c02-2977e5980a12`, block `d4192c59-b4e8-556f-9c02-2977e5980a12:0`; centroid cosine 0.968; 25 characters: `My you tube is not workin`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_3f90560f14570fd9 2 --> record `9c6e5eac-ad42-53ab-848a-3a53843b87a4`, block `9c6e5eac-ad42-53ab-848a-3a53843b87a4:0`; centroid cosine 0.968; 23 characters: `You Tube is not working`
Set-aside — Not displayed because only two examples are requested: 105; Noncountable or unusable-span exclusions: 16; Pre-purity records no longer in this theme: 11; records with any removed member block: 11; pre-purity removed member blocks (purity_removed_block_ids): 11; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 123.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_89c0c008a1d20d10 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_89c0c008a1d20d10 | YouTube App Update and Compatibility Issues | Child of th_fb8312fddf6792e7 | VERIFIED | 217 | OK | Child; duplicate of th_8c007010feaa3013. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_89c0c008a1d20d10 1 --> record `b25e973b-70f0-50b3-a348-3fb28127dd81`, block `b25e973b-70f0-50b3-a348-3fb28127dd81:0`; centroid cosine 0.933; 46 characters: `My youtube not updated so pls solve my problem`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_89c0c008a1d20d10 2 --> record `cc344866-bfd4-5b60-abdc-44726db3da19`, block `cc344866-bfd4-5b60-abdc-44726db3da19:0`; centroid cosine 0.930; 55 characters: `youtube not update not working please solved my problem`
Set-aside — Not displayed because only two examples are requested: 215; Noncountable or unusable-span exclusions: 22; Pre-purity records no longer in this theme: 42; records with any removed member block: 43; pre-purity removed member blocks (purity_removed_block_ids): 43; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 239.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_b014637bc04b0be1 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_b014637bc04b0be1 | YouTube App Not Working or Functioning | Child of th_fb8312fddf6792e7 | VERIFIED | 249 | OK | Child; shares a quote with parent. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_b014637bc04b0be1 1 --> record `d26186f5-6d31-51ff-9843-331c84a4b760`, block `d26186f5-6d31-51ff-9843-331c84a4b760:0`; centroid cosine 0.955; 22 characters: `my YouTube not working`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_b014637bc04b0be1 2 --> record `47444632-7988-5250-822e-f33124ca29f4`, block `47444632-7988-5250-822e-f33124ca29f4:0`; centroid cosine 0.953; 32 characters: `Please my YouTube is not working`
Set-aside — Not displayed because only two examples are requested: 247; Noncountable or unusable-span exclusions: 34; Pre-purity records no longer in this theme: 24; records with any removed member block: 24; pre-purity removed member blocks (purity_removed_block_ids): 24; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 283.

**Topic grp_ca11003521fe12ee — Inability to Download Videos and Content** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_ca11003521fe12ee -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_6b0080550b15d50e --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_6b0080550b15d50e | Inability to Download Videos and Content | Top-level | VERIFIED | 141 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_6b0080550b15d50e 1 --> record `9871f3d1-ba39-5c32-8689-ea2eeb36c7b6`, block `9871f3d1-ba39-5c32-8689-ea2eeb36c7b6:0`; centroid cosine 0.915; 44 characters: `I can't download any video why please fix it`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_6b0080550b15d50e 2 --> record `57570dfa-bbbb-536d-b5fe-82c6737282aa`, block `57570dfa-bbbb-536d-b5fe-82c6737282aa:0`; centroid cosine 0.914; 40 characters: `not good it doesn't allow me to download`
Set-aside — Not displayed because only two examples are requested: 139; Noncountable or unusable-span exclusions: 2; Pre-purity records no longer in this theme: 15; records with any removed member block: 15; pre-purity removed member blocks (purity_removed_block_ids): 15; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 143.

**Topic grp_df23efbb290d6e1c — Hindi Reports of YouTube Not Working** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_df23efbb290d6e1c -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_7ac6a3456afaff63 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_7ac6a3456afaff63 | Hindi Reports of YouTube Not Working | Top-level | VERIFIED | 398 | merge | Hindi not-working reports; with th_fb8312fddf6792e7. Members are a Hindi grab-bag. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_7ac6a3456afaff63 1 --> record `17e9d889-be8f-5bc3-95cb-c04cf81dfb8f`, block `17e9d889-be8f-5bc3-95cb-c04cf81dfb8f:0`; centroid cosine 0.953; 31 characters: `Mera YouTube naichal Raha hai k`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_7ac6a3456afaff63 2 --> record `34dc9510-8294-5092-84c5-e04746ca5f02`, block `34dc9510-8294-5092-84c5-e04746ca5f02:0`; centroid cosine 0.952; 81 characters: `YouTube kahe nahin chal raha hai mera YouTube chala dijiye please nahin chal raha`
Set-aside — Not displayed because only two examples are requested: 396; Noncountable or unusable-span exclusions: 29; Pre-purity records no longer in this theme: 118; records with any removed member block: 120; pre-purity removed member blocks (purity_removed_block_ids): 121; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 427.

**Topic grp_e1746ef68a734ed3 — Inappropriate sexual content, ads, and bots** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_e1746ef68a734ed3 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_acb05196122b085d --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_acb05196122b085d | Inappropriate sexual content, ads, and bots | Top-level | VERIFIED | 144 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_acb05196122b085d 1 --> record `e8650182-9c60-5260-b899-408997501c57`, block `e8650182-9c60-5260-b899-408997501c57:0`; centroid cosine 0.920; 182 characters: `I don't know what is wrong with youtube they are promoting too much of useless Adult Ads even though we are blocking it. Youtube is worst filled with Adult content. shameless youtube`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_acb05196122b085d 2 --> record `2d8c0c93-ae71-5424-a556-7afe554b0b36`, block `2d8c0c93-ae71-5424-a556-7afe554b0b36:0`; centroid cosine 0.918; 196 characters: `CONSTANT sexually inappropriate AI ads are getting put in my algorithm. insane that this is constantly happening. youtube needs to look into what they've done recently concerning their ads. and it`
Set-aside — Not displayed because only two examples are requested: 142; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 24; records with any removed member block: 24; pre-purity removed member blocks (purity_removed_block_ids): 24; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 144.

**Topic grp_e8391dd9d63d4e95 — Forced AI Auto-Dubbing and Translation** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_e8391dd9d63d4e95 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_d945061d760f5df9 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_d945061d760f5df9 | Forced AI Auto-Dubbing and Translation | Top-level | VERIFIED | 187 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_d945061d760f5df9 1 --> record `012b5246-9401-57b2-9e62-b0132ab7646f`, block `012b5246-9401-57b2-9e62-b0132ab7646f:0`; centroid cosine 0.926; 144 characters: `why the hell that i have you change subtitle to english everytime i watch video... please do not touch you code again if only make a stulid bug.`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_d945061d760f5df9 2 --> record `8195973c-bf4b-562c-91c7-0378fc116de9`, block `8195973c-bf4b-562c-91c7-0378fc116de9:0`; centroid cosine 0.926; 108 characters: `please remove those ai generated auto English dubbed videos I am facing very problem related to those videos`
Set-aside — Not displayed because only two examples are requested: 185; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 48; records with any removed member block: 53; pre-purity removed member blocks (purity_removed_block_ids): 55; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 187.

**Topic grp_f2ed64d70d435949 — Broken TV and Chromecast Casting Experience** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_f2ed64d70d435949 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_0703eca3d8206ecd --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_0703eca3d8206ecd | Broken TV and Chromecast Casting Experience | Top-level | VERIFIED | 143 | OK | Quotes on-topic; no change. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_0703eca3d8206ecd 1 --> record `8214d5f6-9441-551c-8d65-faf2afec8287`, block `8214d5f6-9441-551c-8d65-faf2afec8287:0`; centroid cosine 0.932; 194 characters: `This app has become almost impossible to play while casting to my Google chromecast. You have to essentially start a video before the option becomes available and adding videos to the queue is a`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_0703eca3d8206ecd 2 --> record `14fbd004-a0b8-5c85-bab5-450483b8f866`, block `14fbd004-a0b8-5c85-bab5-450483b8f866:0`; centroid cosine 0.928; 186 characters: `It keeps getting worse. The recent casting update is an absolute disaster. Just roll the whole app back a full year at this point, it worked perfectly before you started messing with it!`
Set-aside — Not displayed because only two examples are requested: 141; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 3; records with any removed member block: 3; pre-purity removed member blocks (purity_removed_block_ids): 3; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 143.

**Topic grp_f359e9acaaff4a93 — User Feedback and Issues in Bengali** (stored topic verdict: VERIFIED). <!-- B1_TOPIC gplay_com_google_android_youtube grp_f359e9acaaff4a93 -->
| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_88ec2314adb358ba --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_88ec2314adb358ba | User Feedback and Issues in Bengali | Top-level | VERIFIED | 859 | split | Off-topic: language/script bucket; quote 2 is emoji only. Needs re-clustering, not expressible as a theme override. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_88ec2314adb358ba 1 --> record `a293db70-2a4f-529c-83b3-3b9b4dd86c32`, block `a293db70-2a4f-529c-83b3-3b9b4dd86c32:0`; centroid cosine 0.899; 33 characters: `প্লিজ এটা সমস্যাটা সমাধান করে দিন`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_88ec2314adb358ba 2 --> record `44b50e06-a202-5cd0-a0d7-301a4c62a20c`, block `44b50e06-a202-5cd0-a0d7-301a4c62a20c:0`; centroid cosine 0.897; 21 characters: `#💸💸 =====💸♥️=====🫰🫰..`
Mechanical non-prose screen — quote 2: 0 letters / 20 non-space characters (fewer than half are letters; selected by the closest-to-centroid rule).
Set-aside — Not displayed because only two examples are requested: 857; Noncountable or unusable-span exclusions: 5; Pre-purity records no longer in this theme: 267; records with any removed member block: 277; pre-purity removed member blocks (purity_removed_block_ids): 290; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 864.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_16d45f10e80539a2 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_16d45f10e80539a2 | Informal Hindi and Hinglish App Feedback | Child of th_88ec2314adb358ba | VERIFIED | 368 | OK | Child; language bucket. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_16d45f10e80539a2 1 --> record `3865315a-88c5-5702-b304-d820e74aedbb`, block `3865315a-88c5-5702-b304-d820e74aedbb:0`; centroid cosine 0.874; 29 characters: `bhai iske liye kya hi bolun 🤣`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_16d45f10e80539a2 2 --> record `d053959f-c32c-501f-888c-6192091a8d04`, block `d053959f-c32c-501f-888c-6192091a8d04:0`; centroid cosine 0.869; 43 characters: `bahut pasand aaya bahut achcha bhi Laga 😘🥰💟`
Set-aside — Not displayed because only two examples are requested: 366; Noncountable or unusable-span exclusions: 3; Pre-purity records no longer in this theme: 117; records with any removed member block: 117; pre-purity removed member blocks (purity_removed_block_ids): 117; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 371.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_935f917faf239a78 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_935f917faf239a78 | Bengali Feedback on YouTube Issues and Features | Child of th_88ec2314adb358ba | VERIFIED | 104 | OK | Child; Bengali not-working reports (same subject as th_fb8312fddf6792e7). |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_935f917faf239a78 1 --> record `a293db70-2a4f-529c-83b3-3b9b4dd86c32`, block `a293db70-2a4f-529c-83b3-3b9b4dd86c32:0`; centroid cosine 0.975; 33 characters: `প্লিজ এটা সমস্যাটা সমাধান করে দিন`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_935f917faf239a78 2 --> record `7576ebb0-7d15-509e-846d-4795a6614cc4`, block `7576ebb0-7d15-509e-846d-4795a6614cc4:0`; centroid cosine 0.973; 47 characters: `আমার ইউটিউব টা চলছে না দয়া করে একটু হেল্প করুন`
Set-aside — Not displayed because only two examples are requested: 102; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 17; records with any removed member block: 17; pre-purity removed member blocks (purity_removed_block_ids): 18; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 104.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_f836320304e24a3a --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_f836320304e24a3a | Stylized Text and Non-Bengali Reviews | Child of th_88ec2314adb358ba | VERIFIED | 158 | OK | Child; gibberish/stylized-text bucket, should be excluded rather than shown as a theme. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_f836320304e24a3a 1 --> record `6ef4902d-0733-5e0a-8bf5-13c3a7b49be8`, block `6ef4902d-0733-5e0a-8bf5-13c3a7b49be8:0`; centroid cosine 0.917; 169 characters: `ယသ ဘ၄င၄ျ၄ဴျ၄ဘိုဘိညိဴဘိူဘိယ့္မဘ၂ာတငနည၃ယနျႏဘန.ႏုနညနယမညမယ္ျမသမညမက၄ကျမညမူမဘမာမဘ္ယမဘတယနဘနယနညနညနယိဘိူာ္ဘိယိညိယ္ည ည်ညန ညိ့ ထိညိဳ္ည နညိဴာ္ခၚႏု္ည်ဳညိဴညခိာညခလိဘိလထဘညိညဘိညိဳ္ျပ္မပမ`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_f836320304e24a3a 2 --> record `071865b1-b5b6-5d1e-967a-f83fde3df003`, block `071865b1-b5b6-5d1e-967a-f83fde3df003:0`; centroid cosine 0.914; 72 characters: `⭐⭐⭐⭐⭐ 𝟻 𝚜𝚝𝚊𝚛 𝚋𝚞𝚝 𝚒𝚝𝚜 𝚝𝚘 𝚕𝚊𝚐𝚐𝚢 𝚏𝚘𝚛 𝚖𝚎 𝚈𝚘𝚞𝚝𝚞𝚋𝚎 𝚒𝚜 𝚊 "𝚐𝚘𝚘𝚍" 𝚊𝚙𝚙 𝚋𝚞𝚝 𝟺 𝚜𝚝𝚊𝚛𝚜`
Set-aside — Not displayed because only two examples are requested: 156; Noncountable or unusable-span exclusions: 2; Pre-purity records no longer in this theme: 174; records with any removed member block: 180; pre-purity removed member blocks (purity_removed_block_ids): 193; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 159.

| Theme ID <!-- B1_THEME gplay_com_google_android_youtube th_fa49f5b7eff33623 --> | Stored label | Role | Stored verdict | Countable size | merge / split / OK | Owner notes |
| --- | --- | --- | --- | --- | --- | --- |
| th_fa49f5b7eff33623 | Hindi Feedback on App and Content Issues | Child of th_88ec2314adb358ba | VERIFIED | 86 | OK | Child; Hindi app issues, language bucket. |

Quote 1: <!-- B1_QUOTE gplay_com_google_android_youtube th_fa49f5b7eff33623 1 --> record `b0c785a3-1a4c-5fd7-8127-4b35cae3ca54`, block `b0c785a3-1a4c-5fd7-8127-4b35cae3ca54:0`; centroid cosine 0.981; 91 characters: `पिछले 1 महीने से यूट्यूब पर वाहियात कंटेंट आ रहे हैं और ज्यादातर वीडियो तो चलते ही नहीं है।`
Quote 2: <!-- B1_QUOTE gplay_com_google_android_youtube th_fa49f5b7eff33623 2 --> record `1df664a1-06fd-5e02-91dd-50c3c81f4651`, block `1df664a1-06fd-5e02-91dd-50c3c81f4651:0`; centroid cosine 0.979; 120 characters: `ये ऐप बार बार अपडेट मांगता है कल शाम को ही अपडेट किया आज फिर मांग लिया । इसकी वजह से डाटा और समय दोनों बर्बाद हो रहा है।`
Set-aside — Not displayed because only two examples are requested: 84; Noncountable or unusable-span exclusions: 0; Pre-purity records no longer in this theme: 25; records with any removed member block: 29; pre-purity removed member blocks (purity_removed_block_ids): 31; selected record IDs (selected_record_ids): 2; full ranked records (ranked_records): 86.

Dissolved pre-purity themes: 0; full record/block ledger at the dataset’s absolute ledger path above.

## Part C — YouTube purity spot-check

Removed 1668 / 13572 previously assigned root blocks (12.290009%). The existing 15 false + 15 true judgements are model answers, not owner answers. Mark your decision and notes in the blank columns.
Original file SHA-256: `29eefe03aefd782b371111c878eee0d581990fec02d63e3381285b22cceb24c2`.
Embedded source headings are demoted to table fields; text is verbatim.

<!-- PURITY_SAMPLE_BEGIN gplay_com_google_android_youtube -->
| Sample | Theme | Pre-purity label | Current label | Block | Stored belongs | Text | Owner belongs / does not belong | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `th_6b0080550b15d50e` | Issues Downloading Content and Offline Access | Inability to Download Videos and Content | `f12b9517-be2a-57ec-9f50-727980745676:0` | false | `Keep network stable not unstable` | does not belong (agree) | Judged by Claude (Opus) at the owner's request, 2026-10-23. Network remark; no downloads. |
| 2 | `th_211992e1568c829d` | Opposition to Adding GIFs in Comments | Opposition to GIF comments copying TikTok | `96b03808-a1c2-54e2-867b-953e55f529da:0` | false | `block all pron video sexy women on TikTok` | does not belong (agree) | TikTok content, not GIFs. |
| 3 | `th_e63473495627a1ea` | Oversized and randomly enlarging video thumbnails | Oversized and Dynamically Resizing Video Thumbnails | `be360bcc-2170-540a-af68-29818f6d1850:0` | false | `the new update of 10s, touching on video not removing interphase is hard to use, we need to press cross button is not good` | does not belong (agree) | Player overlay controls, not thumbnails. |
| 4 | `th_85080890404cca07` | Excessive and Frequent Video Advertisements | Excessive and frequent video advertisements | `8d1a8e40-c5cf-529a-9e65-b20d5346782b:0` | false | `The app started hanging on an Android Zfold 7. cache clear and battery save disable did not help. The cause appears to be a specific ad maker with a mushroom-head ad, now ad patterns being blocked. YouTube, you are responsible to check ads before distribution.` | belongs (disagree) | An ad causing the app to hang; the root theme includes the child "Video Freezing or Lagging After Advertisements", so it belongs. Moderate confidence. |
| 5 | `th_bf5451aa2d1b3489` | Positive Feedback and General Praise | Positive App Praise and Encouragement | `e4ed470d-39e7-5496-9414-f5b986c8109c:0` | false | `Ra me know if I need me know what you need and what time you need to get a few more things need me for anything else I should get my message that I have to go if I need anything you know when I'm on my way now I have no clue me know if you want me for shake and I need to know if you can help me out` | does not belong (agree) | Dictated rambling; not praise. |
| 6 | `th_9571375c76a1f475` | Requests to Open or Enable YouTube | Requests to Open YouTube | `4aec5448-2e18-57ae-a972-4e19751f49d2:0` | false | `7yeager 7yyssihw5 7yyssihw5 3 YouTube YouTube YouTube 7yyssihw5 YouTube` | does not belong (agree) | Gibberish. |
| 7 | `th_745cf08a5571b87c` | Playlist Video Looping Bug | Playlists looping instead of advancing to next | `113c5e84-58e9-5def-a237-c73b8be26f94:1` | false | `There are 2 things that need to be fixed/changed however- 1) I listen to ASMR mukbang videos but YouTube made them unavailable on my playlists to watch, even though it ISN'T INAPPROPRIATE 😡 2) There are people on the platform that like to stalk and harrass people, and call them the rudest of names` | does not belong (agree) | Unavailable videos and harassment, not looping. |
| 8 | `th_d945061d760f5df9` | Forced AI auto-dubbing and automatic translation issues | Forced AI Auto-Dubbing and Translation | `f2116525-2a28-5c4a-9e36-ce63165505cf:1` | false | `No matter how many times I shut off the captions they keep turning themselves back on!` | belongs (disagree) | Captions re-enabling themselves is the forced auto-subtitle/translation complaint this theme covers (its quote 1 is about subtitles forced to English). Moderate confidence. |
| 9 | `th_06cd8fd341b82e9f` | Video Playback Freezing and Stopping Issues | Videos Freezing or Stopping Playback | `7b00f39b-8f23-50fd-b661-3c70a28f3f9e:0` | false | `it is god funny but l can not tlex os videos and embody can and l can not ..` | does not belong (agree) | Unintelligible. |
| 10 | `th_b014637bc04b0be1` | YouTube App Not Working or Functioning | YouTube App Not Working or Functioning | `1eb432e0-1e86-5985-abb5-a4fe7d77de9a:0` | false | `when some of the YouTubers post videos I don't see them` | does not belong (agree) | Feed/subscription visibility, not the app failing. |
| 11 | `th_9ed0a905b96fb7ef` | Negative Reaction to Recent UI Updates | App UI Updates Make Experience Worse | `7431508a-1ab6-5183-a3ba-493dd36edc4c:0` | false | `most of the glitches are not fixed yet` | does not belong (agree) | Glitches, not UI updates. |
| 12 | `th_47f357b49aef6093` | Excessive and Frequent Video Advertisements | Excessive and Frequent Video Advertisements | `08cbfb9c-52cd-5a0b-a61e-a8ee196d7de1:0` | false | `There are very few worthwhile channels on YouTube. Most have a limited perspective and merely keep repeating the most asinine and foolish ideas ever conceived by humanity. I dislike YouTube immensely.` | does not belong (agree) | Content quality, not ads. |
| 13 | `th_d2469a641fe94abf` | Annoying and Excessive Advertisements | Excessive and Annoying Advertisements | `22def53d-79b0-5694-b8b7-c64e4fdc696b:0` | false | `i hate paying in apps that's why gave 3 ★ but otherwise i love this` | does not belong (agree) | Paying in apps, not ads. |
| 14 | `th_872c02478a2d7da3` | App Not Working on User Devices | App Not Working on Devices | `e77d3b42-f96c-5480-8bf7-938c20fd157d:0` | false | `It cause battery 🔋 draining because it opens itself` | does not belong (agree) | Battery drain/self-launch, not "not working". Weak. |
| 15 | `th_f0c71d43266d926d` | Appreciation for YouTube App and Content | Appreciation for YouTube App and Content | `20dc38fb-bb11-5c87-b4ad-d10dec70e71d:0` | false | `how to describe someone movies` | does not belong (agree) | Unrelated query. |
| 16 | `th_47f357b49aef6093` | Excessive and Frequent Video Advertisements | Excessive and Frequent Video Advertisements | `baab9e34-2c6b-54ad-8607-649b0b4d0feb:0` | true | `i was watching ads on YouTube, but in between it's also showing a movie.` | belongs (agree) | Sarcasm about ad volume. |
| 17 | `th_e63473495627a1ea` | Oversized and randomly enlarging video thumbnails | Oversized and Dynamically Resizing Video Thumbnails | `320f837b-667d-59cb-91cd-e00853073220:0` | true | `Recently and several times over the years YouTube makes a dog poop re-design that makes everything worse, and this time, all the thumbnails are 4x the size they used to be. That means you can see one and a half videos on the screen at a time, in your feed or the home page.` | belongs (agree) | Thumbnails 4x size. |
| 18 | `th_fa49f5b7eff33623` | Hindi Feedback on YouTube Issues and Updates | Hindi Feedback on App and Content Issues | `a60c15cc-e8da-516e-93bb-3d4576e7e671:0` | true | `इतनी advertisement तो TV पर भी नहीं आती जितनी Youtube पर आने लगी हैं।` | belongs (agree) | Hindi ad complaint (an app issue). |
| 19 | `th_3f90560f14570fd9` | YouTube App Not Working or Opening Issues | YouTube App Not Working Properly | `683dc0dc-df44-5bcd-8bc6-2cb554fece05:0` | true | `I can't open youtude app` | belongs (agree) | Can't open app. |
| 20 | `th_d2469a641fe94abf` | Annoying and Excessive Advertisements | Excessive and Annoying Advertisements | `68dd746b-da80-5deb-a384-dd4ea081e5ff:0` | true | `this app is full of entertainment and I love it but there is a problem this app have too many ads 🩷` | belongs (agree) | Too many ads. |
| 21 | `th_acb05196122b085d` | Inappropriate Sexual Content, Ads, and Bots | Inappropriate sexual content, ads, and bots | `43499b64-b458-5318-aa32-bbbb4714e3f8:0` | true | `it just needs the dating apps adds not there since young people watches` | belongs (agree) | Dating-app ads for young viewers. |
| 22 | `th_282775be52e41541` | Channel Termination and Removal Complaints | YouTube Channel Deletions and Termination Appeals | `670c0718-1ca1-5e9d-83e7-b67032bfe08f:0` | true | `I like it it's just they banned me for no reason 😕` | belongs (agree) | Banned for no reason. |
| 23 | `th_f836320304e24a3a` | Gibberish, Non-Bengali, and Stylized Feedback | Stylized Text and Non-Bengali Reviews | `187faa0e-ff7b-58df-9d4a-6acd16d74e3f:0` | true | `Anaheim sew njssnsns` | belongs (agree) | Gibberish matches this gibberish bucket (the bucket itself should not be a theme). |
| 24 | `th_0633ade24f1828db` | Shorts Autoplaying When Opening App | Shorts Autoplaying Upon Opening the App | `9adeb307-8289-5d48-8fde-bc9bf51f0926:0` | true | `is there a way to disable reels on app startup? its annoying that it redirects to reels rather than normal video.` | belongs (agree) | Shorts on startup. |
| 25 | `th_8c007010feaa3013` | App Update Issues and Frequency | App Update Difficulties and Constant Update Prompts | `78ed8882-1a24-58ad-9d34-4f96a71bde8c:0` | true | `it's very good but if it will let me do a update it would be better but it's still very fire` | belongs (agree) | Can't update. |
| 26 | `th_082244fdd4007697` | Removal and relocation of Subscriptions tab | Removal of Subscriptions Tab From Bottom Bar | `4ea9d46b-73e3-5692-845a-d2e9578c3471:0` | true | `Oh joy, the Subscriptions button is back where it's been for ages and my muscle-memory no longer has me accidentally starting the process to upload a new video.` | belongs (agree) | Subscriptions button placement. |
| 27 | `th_88ec2314adb358ba` | User Feedback in Bengali | User Feedback and Issues in Bengali | `92ecc3dd-55a9-5e53-ab8e-e0fdab3c380c:0` | true | `love for YouTube my channel ইসলাম জীবনের পথ - iam Islamic shorts, video creator please my channel viral video and monetization give me please Love fom You Tube,❤️😇🥰...` | does not belong (disagree) | English channel-promotion/monetization plea; only the channel name is Bengali, and it is not app feedback. Low confidence: the theme is a script bucket. |
| 28 | `th_7ac6a3456afaff63` | Hindi Users Reporting YouTube Not Working | Hindi Reports of YouTube Not Working | `f4d7e2c1-557f-594c-b40f-a8a201952948:0` | true | `full screen nahi ho raha` | belongs (agree) | Hinglish "full screen not working". |
| 29 | `th_fb8312fddf6792e7` | YouTube App Not Working or Opening Issues | YouTube App Not Working or Opening | `50738552-80be-5c6c-9717-1aeae27588ae:0` | true | `why not open youtube` | belongs (agree) | Not opening. |
| 30 | `th_16d45f10e80539a2` | Informal Hindi and Indic User Feedback | Informal Hindi and Hinglish App Feedback | `3c7daed1-5501-572c-ab91-d77bbb2c2939:0` | true | `You tube ravadamledu` | belongs (agree) | Telugu transliteration ("YouTube isn't coming"); fits the pre-purity Indic label, not strictly Hindi. |
<!-- PURITY_SAMPLE_END gplay_com_google_android_youtube -->

## Part C — YouTube stored Shifting evidence

Historical flagged buckets: 14 / 307 scored buckets. Stored readouts marked Shifting: 2. A readout is the theme’s last defined day, not necessarily the dataset’s final day. Quotes are copied from temporal.json, not reselected B1 examples; the B1 200-character rule does not shorten this separate stored-evidence copy.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_0633ade24f1828db -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_0633ade24f1828db | Shorts Autoplaying Upon Opening the App | [29] | 2026-10-22 | 29 | true | 12 | 3 | Judged by Claude (Opus) at the owner's request, 2026-10-23. All three stored quotes are off-topic: removing Shorts from Watch History and a Shorts seek bar, not Shorts autoplaying on launch. The Shifting readout is not supported by its evidence. |

The snapshot records the quote-floor exclusion count, not the excluded block-ID list.
Stored quote: record `19a30b75-98b7-5520-8a9b-40601787c71c`, block `19a30b75-98b7-5520-8a9b-40601787c71c:1`: `Also, from Watch History, when one removes a YouTube short, this shouldn't remove from view all YouTube shorts (until refresh when other shorts come back to view), but only that particular YouTube short.`
Stored quote: record `19a30b75-98b7-5520-8a9b-40601787c71c`, block `19a30b75-98b7-5520-8a9b-40601787c71c:2`: `Removing a YouTube short from Watch History should only remove that short, like how removing a long video removes only that long video.`
Stored quote: record `89726812-14d1-5db6-b4b4-993ff556416c`, block `89726812-14d1-5db6-b4b4-993ff556416c:0`: `it used to a 5 stars but after the next update when you're watching YouTube shorts you can't move the time it just stays there so if you accidentally scroll down you can't go back to the same time.`

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_06cd8fd341b82e9f -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_06cd8fd341b82e9f | Videos Freezing or Stopping Playback | [22] | 2026-10-15 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_082244fdd4007697 -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_082244fdd4007697 | Removal of Subscriptions Tab From Bottom Bar | [29] | 2026-10-22 | 29 | true | 10 | 2 | Quotes on-topic (subscriptions tab moved/hidden). |

The snapshot records the quote-floor exclusion count, not the excluded block-ID list.
Stored quote: record `cbe0fb55-73a5-5a64-bbc3-6a949d1c6da5`, block `cbe0fb55-73a5-5a64-bbc3-6a949d1c6da5:0`: `dislike the change on my android app, removed subscription icon from bottom and now another menu bar at the top. like we need two different menus showing top and bottom of the screen.`
Stored quote: record `bc882c88-8d46-5753-8670-6ea918dd255c`, block `bc882c88-8d46-5753-8670-6ea918dd255c:0`: `The new version is horrible. The home page with my subscription is the only page I need on mobile, and now you have hidden it!`
Stored quote: record `d84f4c91-a9b1-5971-a981-f675eb177421`, block `d84f4c91-a9b1-5971-a981-f675eb177421:0`: `once again making it difficult to access content you actually want. removed dedicated subscription menu item and replaced it with a "Create" option. I can no longer remove Shorts or the Create option from my app. Genuinely ruining the app`

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_282775be52e41541 -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_282775be52e41541 | YouTube Channel Deletions and Termination Appeals | [17, 18] | 2026-10-10, 2026-10-11 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_6b0080550b15d50e -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_6b0080550b15d50e | Inability to Download Videos and Content | [22] | 2026-10-15 | 29 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_9571375c76a1f475 -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_9571375c76a1f475 | Requests to Open YouTube | [15, 16, 17, 21] | 2026-10-08, 2026-10-09, 2026-10-10, 2026-10-14 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_acb05196122b085d -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_acb05196122b085d | Inappropriate sexual content, ads, and bots | [17] | 2026-10-10 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_d945061d760f5df9 -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_d945061d760f5df9 | Forced AI Auto-Dubbing and Translation | [21] | 2026-10-14 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

<!-- SHIFTING_THEME gplay_com_google_android_youtube th_e63473495627a1ea -->
| Theme | Stored label | Historical bucket indices | UTC dates | Stored readout bucket | Stored shifting | Readout-day member blocks | Blocks set aside by stored quote floor | Owner notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| th_e63473495627a1ea | Oversized and Dynamically Resizing Video Thumbnails | [24, 26] | 2026-10-17, 2026-10-19 | 28 | false | not retained | not retained | No stored quotes; nothing to judge. |

Stored quotes: none (empty array). Historical flag-day quotes are not retained by this snapshot; no substitute evidence was generated.

