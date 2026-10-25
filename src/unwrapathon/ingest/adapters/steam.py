"""Steam user reviews from Valve's keyless IUserReviewsService/GetAppReviews Web API."""

import re
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.base import hash_author
from unwrapathon.log import get_logger, log_fallback

# Replaces the deprecated store.steampowered.com/appreviews endpoint: same review fields,
# numeric enums, no `success` flag (the HTTP status says it instead).
_URL = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
_FILTER_RECENT = 1  # newest first by timestamp_created
_PURCHASE_ALL = 1  # the default (0) keeps only reviews of Steam purchases
_RETRY_STATUS = frozenset({429, 500, 502, 503, 504})
# Steam renders BBCode in reviews. Keep the text a reader sees on the page, with block tags
# as line breaks, so quotes cited from it still match what a click-through shows.
_INLINE_TAG = re.compile(r"\[/?(?:b|i|u|strike|spoiler|noparse|url(?:=[^\]]*)?)\]", re.IGNORECASE)
_BLOCK_TAG = re.compile(
    r"\[/?(?:h[1-6]|list|olist|\*|quote(?:=[^\]]*)?|code|table|tr|th|td|hr)\]", re.IGNORECASE,
)


def strip_markup(text: str) -> str:
    plain = _BLOCK_TAG.sub("\n", _INLINE_TAG.sub("", text))
    return plain.strip() if plain != text else text


class SteamAdapter:
    source_type = SourceType.STEAM
    adapter_version = "1"

    def __init__(self, salt: bytes, client: httpx.Client, sleep_s: float = 1.0,
                 sleep_fn: Callable[[float], None] = time.sleep, allow_partial: bool = False,
                 profile_links: bool = False):
        if sleep_s < 0:
            raise ValueError("sleep_s must be non-negative")
        self.salt = salt
        self.client = client
        self.sleep_s = sleep_s
        self.sleep_fn = sleep_fn
        self.allow_partial = allow_partial
        self.profile_links = profile_links

    def _uri(self, app_id: int, steamid: str) -> str:
        if self.profile_links and steamid.isdigit():
            # Opens this one review, but puts the author's public account id in the record.
            return f"https://steamcommunity.com/profiles/{steamid}/recommended/{app_id}/"
        return f"https://steamcommunity.com/app/{app_id}/reviews/?browsefilter=mostrecent"

    def _item(self, review: dict[str, Any], app_id: int, timestamp: float, text: str) -> RawItem:
        author = review.get("author") or {}
        steamid = str(author.get("steamid") or "")
        return RawItem(
            source_type=self.source_type, source_uri=self._uri(app_id, steamid),
            external_id=str(review["recommendationid"]),
            author_hash=hash_author(steamid, self.salt), text=text, source_timestamp=timestamp,
            metadata={"app_id": app_id, "voted_up": bool(review.get("voted_up")),
                      "votes_up": int(review.get("votes_up") or 0),
                      "playtime_at_review": int(author.get("playtime_at_review") or 0),
                      "steam_purchase": bool(review.get("steam_purchase")),
                      "received_for_free": bool(review.get("received_for_free")),
                      "written_during_early_access": bool(review.get("written_during_early_access")),
                      "timestamp_updated": float(review.get("timestamp_updated") or timestamp),
                      "fetched_at": time.time(), "adapter_version": self.adapter_version},
        )

    def _page(self, params: dict[str, Any], app_id: int) -> tuple[dict[str, Any] | None, str]:
        """One page, retried on throttling, server and network errors; None once retries run out."""
        failure = ""
        for delay in (0, 5, 15, 45):
            if delay:
                self.sleep_fn(delay)
            try:
                response = self.client.get(_URL, params=params)
            except httpx.RequestError:
                failure = "request failed"
                continue
            if response.status_code in _RETRY_STATUS:
                failure = f"HTTP {response.status_code}"
                continue
            if response.is_error:
                raise RuntimeError(f"Steam GetAppReviews HTTP {response.status_code} for app {app_id}")
            return response.json().get("response") or {}, ""
        return None, failure

    @staticmethod
    def _params(app_id: int, since: float, end: int, language: str) -> dict[str, Any]:
        return {"appid": app_id, "filter": _FILTER_RECENT, "languages[0]": language,
                "purchase_type": _PURCHASE_ALL, "num_per_page": 100,
                "date_range_start": int(since), "date_range_end": end}

    def count(self, app_id: int, since: float, until: float, language: str = "english") -> int:
        """Matching reviews in [since, until], from one single-review request."""
        params = dict(self._params(app_id, since, int(until), language), num_per_page=1, cursor="*")
        page, failure = self._page(params, app_id)
        if page is None:
            raise RuntimeError(f"Steam GetAppReviews {failure} for app {app_id} while counting")
        return int(page.get("total_matching") or 0)

    def fetch(self, app_id: int, since: float, until: float | None = None,
              language: str = "english", max_items: int | None = None,
              on_total: Callable[[int], int | None] | None = None) -> Iterator[RawItem]:
        """on_total gets the window's total_matching once the first page arrives."""
        if max_items is not None and max_items < 0:
            raise ValueError("max_items must be non-negative")
        if max_items == 0:
            return
        # Freeze the window; Steam's count can still include reviews it does not return.
        end = int(time.time() if until is None else until)
        params = self._params(app_id, since, end, language)
        logger = get_logger(__name__)
        cursor = "*"
        seen: set[str] = set()
        visited: set[str] = set()
        items: list[RawItem] = []
        first_seen: set[str] | None = None
        first_expected: int | None = None
        emitted = pages = 0
        expected = None
        totals: set[int] = set()
        while True:
            page, failure = self._page(dict(params, cursor=cursor), app_id)
            if page is None:
                detail = (f"Steam GetAppReviews {failure} for app {app_id} after {pages} pages "
                          f"({len(seen)} reviews)")
                if self.allow_partial:
                    log_fallback(logger, "Steam partial pull", detail)
                    yield from items
                    return
                raise RuntimeError(detail)
            pages += 1
            if expected is None:
                expected = int(page.get("total_matching") or 0)
                if on_total is not None:
                    quota = on_total(expected)
                    if quota is not None:
                        max_items = quota if max_items is None else min(max_items, quota)
                        if max_items <= 0:
                            return
            totals.add(int(page.get("total_matching") or 0))
            reviews = page.get("reviews") or []
            for review in reviews:
                review_id = str(review["recommendationid"])
                if review_id in seen:
                    continue
                seen.add(review_id)
                timestamp = float(review["timestamp_created"])
                if timestamp < since:
                    yield from items
                    return  # newest first: everything after this is older too
                if timestamp > end:
                    continue
                text = strip_markup(review.get("review") or "")
                if not text.strip():
                    continue
                items.append(self._item(review, app_id, timestamp, text))
                emitted += 1
                if max_items is not None and emitted >= max_items:
                    logger.info("Steam fetch window %d:%d: %d reviews; %d pages",
                                int(since), end, emitted, pages)
                    yield from items
                    return
            if pages == 1 or pages % 10 == 0 or not reviews:
                logger.info("Steam fetch window %d:%d: %d reviews; %d pages",
                            int(since), end, emitted, pages)
            next_cursor = page.get("cursor")
            visited.add(cursor)
            # The Recent filter ends with an empty page that echoes the cursor back.
            ended = not reviews or not next_cursor or next_cursor in visited
            if not ended:
                cursor = next_cursor
                self.sleep_fn(self.sleep_s)
                continue
            if len(seen) >= expected:
                break
            detail = (f"Steam pull for app {app_id} ended at {len(seen)} of {expected} "
                      f"matching reviews after {pages} pages")
            # Do not equate the advertised count with deliverable reviews. Only tolerate
            # <=0.5% missing after two identical, naturally exhausted enumerations with
            # a stable total on every page. A stalled cursor is never a natural end.
            small_gap = expected > 0 and 0 < expected - len(seen) <= expected // 200
            natural_end = not reviews and next_cursor == cursor
            if small_gap and natural_end and totals == {expected}:
                if first_seen is None:
                    logger.warning("%s; checking the same window again", detail)
                    first_seen, first_expected = seen, expected
                    cursor, seen, visited, items = "*", set(), set(), []
                    emitted = 0
                    expected = None
                    totals = set()
                    self.sleep_fn(self.sleep_s)
                    continue
                if seen == first_seen and expected == first_expected:
                    log_fallback(logger, "Steam count discrepancy", detail +
                                 "; same IDs and total on two complete traversals")
                    quality = {"status": "count_discrepancy", "reported": expected,
                               "retrieved": len(seen), "missing": expected - len(seen),
                               "since": int(since), "until": end, "verified_passes": 2}
                    for item in items:
                        item.metadata["pull_quality"] = quality.copy()
                    break
            if self.allow_partial:
                log_fallback(logger, "Steam partial pull", detail)
                yield from items
                return
            raise RuntimeError(detail)
        yield from items
