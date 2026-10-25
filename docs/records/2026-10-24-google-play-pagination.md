# Google Play pagination and parallel fetching

The live scraper's public `reviews()` function fills a requested count using internal
requests and converts request failures into an absent continuation token. The adapter
previously tried to distinguish exhaustion by re-requesting that result and comparing
page lengths. A changing final-page count could therefore be mistaken for a failed pull.

Live pulls now read one source page through a small, lazy wrapper around the scraper's
page transport and record extractors. They follow continuation tokens regardless of page
length. A successful terminal page, including an empty one, establishes exhaustion;
transport and parsing errors retry the same cursor and fail if retries are exhausted.
Repeated cursors fail instead of looping. Legacy injected `reviews()` callbacks retain
the conservative confirmation policy because those callbacks can still swallow errors.

Five rating feeds still run through the thread pool. A genuinely empty rating feed no
longer forces an unfiltered retry. A failed feed still discards the filtered batches and
falls back to the unfiltered source. Results are deduplicated, sorted newest first, and
limited once after merging. Individual feeds can fetch up to the global cap to preserve
the newest global selection when rating frequencies differ.

Validation:

- 132 adapter, native-page, concurrent-feed and raw-cache tests passed.
- 152 build, selection, progress and window tests passed.
- The native concurrency test uses a five-party barrier, includes an empty rating,
  and verifies the exact newest 250 unique results.
- A live `com.ubercab` pull with five workers returned exactly 1,000 unique reviews
  inside the selected 90-day window in 5.48 seconds, ordered newest first, with all
  five ratings represented. No raw reviews were saved by this validation.

The wrapper uses private scraper transport/extractor interfaces; their wire mapping is
exercised by the native-page tests. Recheck compatibility when upgrading the scraper.
