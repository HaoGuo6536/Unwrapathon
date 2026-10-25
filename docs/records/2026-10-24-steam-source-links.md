# Steam Source links open the exact review

User-requested fix, 2026-10-24. Steam ingestion previously saved the game's general
review list unless `--profile-links` was explicitly enabled. The UI faithfully used
that URL, so Source did not identify the displayed review.

Steam pulls now default to `/profiles/<public-steamid>/recommended/<app-id>/`.
`--no-profile-links` retains the explicit identity-minimizing option. This changes
the source URL only; it does not add author names or author metadata fields.

`scripts/repair_steam_links.py --all` matched stored review IDs against Steam's
public review API. It recovered **14,613 of 14,614** retained Steam review links
across 13 datasets. One Stardew Valley review was not returned, including an
exact-time, all-language retry with off-topic reviews included. Its source is
shown as unavailable rather than being misrepresented by the game's review list.

Repaired URLs are in per-dataset `steam_review_links.json` sidecars and the shared
`data/cache/steam-review-links/` cache, allowing reuse by datasets built from old
raw caches. The report API reads them at snapshot load and validates their host,
scheme and app ID. Both Overview and `/records/{id}` use the resolved source.
Requests remain local, model-free and network-free. New review URLs need no repair.

All 28 original `run.json` and `records.jsonl` SHA-256 hashes remained unchanged.
The repair did not relabel, re-embed, rebuild, or rewrite evidence artifacts.

Validation:

- 143 focused backend tests passed: repair joins, shared cache, invalid URLs,
  unavailable links, explicit privacy opt-out, Overview, record API and pull CLI.
- 12 Overview frontend tests and the production build passed.
- Direct Steam pages for Ultimate Chicken Horse, Hollow Knight and Terraria
  contained the exact stored review ID and matching review text.
- A live browser click on Overview's Source opened the specific Steam review and
  contained the displayed review text. The shared record API also returned the
  repaired permalink used by quote cards.
- GitNexus and ast-grep were unavailable on this host; impact checks used Python
  and TypeScript AST inspection instead. No reference repository was accessed.
- Lint found an existing SIM905 diagnostic on the unchanged stop-word literal in
  `report/overview.py`; the changed code passed with that pre-existing rule excluded.

The idle hub and UI were restarted to load the corrected API and local sidecars.
Steam API reference: https://partner.steamgames.com/doc/webapi/IUserReviewsService
