"""YouTube Data API v3 top-level comments."""

import os
import time
from collections.abc import Iterator
from datetime import datetime
from urllib.parse import urlencode

import httpx

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.base import hash_author


class YouTubeAdapter:
    source_type = SourceType.YOUTUBE
    adapter_version = "1"

    def __init__(self, salt: bytes, client: httpx.Client, key: str | None = None):
        self.salt = salt
        self.client = client
        self.key = os.environ.get("YOUTUBE_API_KEY", "") if key is None else key
        if not self.key.strip():
            raise ValueError("YOUTUBE_API_KEY must be non-empty")

    def fetch(self, video_ids: list[str], max_pages: int = 10) -> Iterator[RawItem]:
        if max_pages < 1:
            raise ValueError("max_pages must be positive")
        for video_id in video_ids:
            token = None
            for _ in range(max_pages):
                params = {"part": "snippet", "videoId": video_id,
                          "maxResults": 100, "textFormat": "plainText"}
                if token is not None:
                    params["pageToken"] = token
                try:
                    response = self.client.get(
                        "https://www.googleapis.com/youtube/v3/commentThreads", params=params,
                        headers={"X-Goog-Api-Key": self.key},
                    )
                    response.raise_for_status()
                except httpx.HTTPStatusError as e:
                    raise RuntimeError(
                        f"YouTube commentThreads HTTP {e.response.status_code} for video {video_id}"
                    ) from None
                except httpx.RequestError:
                    raise RuntimeError(
                        f"YouTube commentThreads request failed for video {video_id}"
                    ) from None
                page = response.json()
                for thread in page.get("items", []):
                    comment = thread["snippet"]["topLevelComment"]
                    snippet = comment["snippet"]
                    text = snippet["textOriginal"]
                    if not text.strip():
                        continue
                    at = datetime.fromisoformat(snippet["publishedAt"])
                    if at.tzinfo is None or at.utcoffset() is None:
                        raise ValueError("YouTube publishedAt must include a timezone")
                    yield RawItem(
                        source_type=self.source_type,
                        source_uri="https://www.youtube.com/watch?" + urlencode({
                            "v": video_id, "lc": comment["id"],
                        }),
                        external_id=comment["id"],
                        author_hash=hash_author(
                            snippet.get("authorChannelId", {}).get("value")
                            or snippet.get("authorDisplayName"), self.salt,
                        ),
                        text=text, source_timestamp=at.timestamp(),
                        metadata={"video_id": video_id, "likeCount": snippet.get("likeCount", 0),
                                  "fetched_at": time.time(),
                                  "adapter_version": self.adapter_version},
                    )
                token = page.get("nextPageToken")
                if not page.get("items") or not token:
                    break
