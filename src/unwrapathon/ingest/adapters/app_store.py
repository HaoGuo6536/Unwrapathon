"""Google Play reviews, with an explicit offline CSV fallback."""

import csv
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from typing import Any
from urllib.parse import urlencode

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.base import hash_author
from unwrapathon.log import get_logger, log_fallback


class _IntSort(int):
    """Sort.NEWEST stand-in with the `.value` the real reviews() reads, without importing it."""

    @property
    def value(self) -> int:
        return int(self)


_NEWEST = _IntSort(2)


def _inner(token: Any) -> Any:
    return getattr(token, "token", token)


def _fetch_page(app_id: str, *, lang: str, country: str, sort: Any, count: int,
                continuation_token: Any = None, filter_score_with: int | None = None):
    """Read one source page without reviews()'s count-filling/error-swallowing loop.

    These scraper internals are intentionally isolated here and covered by transport
    tests. Imports remain lazy because importing the scraper changes TLS defaults.
    """
    from google_play_scraper.constants.element import ElementSpecs
    from google_play_scraper.constants.request import Formats
    from google_play_scraper.features.reviews import (
        _ContinuationToken,
        _fetch_review_items,
    )

    rows, token = _fetch_review_items(
        Formats.Reviews.build(lang=lang, country=country), app_id, sort.value, count,
        filter_score_with, None, _inner(continuation_token),
    )
    page = [{key: spec.extract_content(row) for key, spec in ElementSpecs.Review.items()}
            for row in rows]
    return page, _ContinuationToken(None if isinstance(token, list) else token,
                                    lang, country, sort.value, count, filter_score_with, None)


class _RatingFeedError(RuntimeError):
    """A filtered feed cannot establish complete, correctly partitioned coverage."""


class GooglePlayAdapter:
    source_type = SourceType.APP_STORE
    adapter_version = "1"

    def __init__(self, salt: bytes, reviews_fn: Callable[..., Any] | None = None,
                 sleep_s: float = 0.5, sleep_fn: Callable[[float], None] = time.sleep,
                 allow_partial: bool = False, *, single_page: bool = False):
        if sleep_s < 0:
            raise ValueError("sleep_s must be non-negative")
        self.salt = salt
        self.reviews_fn = reviews_fn
        self.sleep_s = sleep_s
        self.sleep_fn = sleep_fn
        self.allow_partial = allow_partial
        # Legacy injected reviews() callbacks can hide errors. Native pages cannot.
        self.single_page = reviews_fn is None or single_page

    def _item(self, review: dict[str, Any], app_id: str, timestamp: float) -> RawItem:
        review_id = str(review["reviewId"])
        return RawItem(
            source_type=self.source_type,
            source_uri="https://play.google.com/store/apps/details?" + urlencode({
                "id": app_id, "reviewId": review_id,
            }),
            external_id=review_id,
            author_hash=hash_author(review.get("userName"), self.salt),
            text=review["content"], source_timestamp=timestamp,
            metadata={"app_id": app_id, "score": int(review["score"]),
                      "thumbsUpCount": int(review.get("thumbsUpCount") or 0),
                      "appVersion": review.get("appVersion") or "",
                      "fetched_at": time.time(), "adapter_version": self.adapter_version},
        )

    def fetch(self, app_id: str, since: float, lang: str = "en", country: str = "us",
              max_items: int | None = None, until: float | None = None) -> Iterator[RawItem]:
        """Newest first from `until` (default now) back to `since`; there is no date filter
        upstream, so an older window pages through newer reviews without keeping them."""
        if max_items is not None and max_items < 0:
            raise ValueError("max_items must be non-negative")
        if max_items == 0:
            return
        reviews_fn = self.reviews_fn or _fetch_page
        sort: Any = _NEWEST  # Sort.NEWEST's value, also accepted by the real reviews().
        token = None
        emitted = 0
        pages = skipped = 0
        oldest = None
        logger = get_logger(__name__)
        seen: set[str] = set()
        cursors: set[str] = set()
        confirming_end = False
        confirmed_len = 0
        while True:
            prev = token
            failure = None
            for delay in (0, 5, 15, 45):
                if delay:
                    self.sleep_fn(delay)
                try:
                    page, token = reviews_fn(
                        app_id, lang=lang, country=country, sort=sort, count=200,
                        continuation_token=prev,
                    )
                    failure = None
                except _RatingFeedError:
                    raise  # Cancelled/invalid optional feeds must fall back immediately.
                except Exception as exc:  # noqa: BLE001 -- transport and parse failures retry.
                    page, token, failure = [], prev, exc
                    continue
                if page or (self.single_page and _inner(token) is None):
                    break
            if not page:
                if self.single_page and failure is None and _inner(token) is None:
                    logger.info("Google Play source exhausted after %d reviews, %d pages", emitted, pages)
                    return
                detail = (f"Google Play pull ended early at oldest={oldest} "
                          f"(since={since}) after {pages} pages")
                if self.allow_partial:
                    log_fallback(logger, "Google Play partial pull", detail)
                    return
                raise RuntimeError(detail) from failure
            pages += 1
            for review in page:
                review_id = str(review.get("reviewId"))
                if review_id in seen:
                    continue  # re-requested page (end confirmation) repeats reviews
                seen.add(review_id)
                if review.get("at") is None or review.get("score") is None:
                    skipped += 1
                    logger.debug("skipped %d Google Play reviews with missing at or score", skipped)
                    continue
                # The scraper uses datetime.fromtimestamp: naive LOCAL time, not UTC.
                # timestamp() reverses that conversion; replacing tzinfo would shift epochs.
                timestamp = review["at"].timestamp()
                if timestamp < since:
                    return
                if until is not None and timestamp >= until:
                    continue  # Newer than this window: already pulled by an earlier chunk.
                if not (review.get("content") or "").strip():
                    continue
                oldest = timestamp if oldest is None else min(oldest, timestamp)
                yield self._item(review, app_id, timestamp)
                emitted += 1
                if max_items is not None and emitted >= max_items:
                    return
            if _inner(token) is None:
                if self.single_page:
                    logger.info("Google Play source exhausted after %d reviews, %d pages", emitted, pages)
                    return
                # reviews() returns a None token both at the real end and when a later
                # internal fetch failed mid-call (it swallows the exception), so re-request
                # this page once: a real end repeats with as many reviews and a None token.
                if confirming_end and len(page) >= confirmed_len:
                    return
                if confirming_end:
                    detail = (f"Google Play pull ended early at oldest={oldest} "
                              f"(since={since}) after {pages} pages (short re-request)")
                    if self.allow_partial:
                        log_fallback(logger, "Google Play partial pull", detail)
                        return
                    raise RuntimeError(detail)
                confirming_end, confirmed_len, token = True, len(page), prev
            else:
                confirming_end = False
                cursor = str(_inner(token))
                if cursor in cursors:
                    detail = f"Google Play pagination stalled after {pages} pages (repeated cursor)"
                    if self.allow_partial:
                        log_fallback(logger, "Google Play partial pull", detail)
                        return
                    raise RuntimeError(detail)
                cursors.add(cursor)
            self.sleep_fn(self.sleep_s)

    def fetch_concurrent(self, app_id: str, since: float, lang: str = "en", country: str = "us",
                         max_items: int | None = None, until: float | None = None,
                         workers: int = 5) -> Iterator[RawItem]:
        """Fetch independent 1–5-star feeds, then merge with one newest-first limit.

        Pages within a feed still depend on the previous continuation token. Each
        feed keeps up to the global limit, so no globally newest review is lost to
        a rating quota. Nothing is yielded until all feeds succeed; otherwise the
        original unfiltered fetch establishes coverage (including partial policy).
        """
        if not 1 <= workers <= 5:
            raise ValueError("workers must be between 1 and 5")
        if max_items is not None and max_items < 0:
            raise ValueError("max_items must be non-negative")
        if max_items == 0:
            return
        options = {"since": since, "lang": lang, "country": country,
                   "max_items": max_items, "until": until}
        if workers == 1 or (max_items is not None and max_items <= 200):
            yield from self.fetch(app_id, **options)
            return
        reviews_fn = self.reviews_fn or _fetch_page
        cancelled = Event()
        logger = get_logger(__name__)

        def fetch_rating(score: int) -> list[RawItem]:
            def page(*args, **kwargs):
                if cancelled.is_set():
                    raise _RatingFeedError("another rating feed failed")
                batch, token = reviews_fn(*args, **kwargs, filter_score_with=score)
                if not batch and not self.single_page:
                    # An empty feed and a swallowed scraper error look identical.
                    # Let the unfiltered path establish coverage instead of waiting
                    # through every retry separately for an absent star rating.
                    raise _RatingFeedError(f"{score}-star feed returned an empty page")
                if any(row.get("score") not in (None, score) for row in batch):
                    raise _RatingFeedError(f"{score}-star feed returned a different rating")
                return batch, token

            adapter = GooglePlayAdapter(self.salt, reviews_fn=page, sleep_s=self.sleep_s,
                                        sleep_fn=self.sleep_fn, allow_partial=False,
                                        single_page=self.single_page)
            try:
                return list(adapter.fetch(app_id, **options))
            except Exception:
                cancelled.set()
                raise

        logger.info("fetching Google Play rating feeds with up to %d workers", workers)
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(fetch_rating, score): score for score in range(1, 6)}
                batches = {}
                for future in as_completed(futures):
                    batches[futures[future]] = future.result()
        except Exception as exc:  # noqa: BLE001 -- any optional feed failure retries the strict source.
            log_fallback(logger, "Google Play concurrent pull",
                         f"{exc}; retrying with the unfiltered feed")
            yield from self.fetch(app_id, **options)
            return
        unique = {}
        for item in sorted((item for score in sorted(batches) for item in batches[score]),
                           key=lambda item: (-item.source_timestamp, item.external_id)):
            unique.setdefault(item.external_id, item)
        items = list(unique.values())
        yield from items if max_items is None else items[:max_items]

    def fetch_csv(self, path: str | Path, app_id: str = "", since: float = 0,
                  max_items: int | None = None) -> Iterator[RawItem]:
        if max_items is not None and max_items < 0:
            raise ValueError("max_items must be non-negative")
        log_fallback(get_logger(__name__), "Google Play CSV", str(path))
        if max_items == 0:
            return
        emitted = 0
        skipped = 0
        logger = get_logger(__name__)
        with Path(path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            required = {"reviewId", "content", "at", "score"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("Reviews CSV requires reviewId, content, at, score columns")
            for row in reader:
                if row.get("at") in (None, "") or row.get("score") in (None, ""):
                    skipped += 1
                    logger.debug("skipped %d Google Play reviews with missing at or score", skipped)
                    continue
                at = datetime.fromisoformat(row["at"])
                # CSV exports, unlike the live scraper, define naive timestamps as UTC.
                if at.tzinfo is None:
                    at = at.replace(tzinfo=UTC)
                timestamp = at.timestamp()
                if timestamp < since or not (row.get("content") or "").strip():
                    continue  # CSV order is not guaranteed.
                yield self._item(row, app_id, timestamp)
                emitted += 1
                if max_items is not None and emitted >= max_items:
                    return
