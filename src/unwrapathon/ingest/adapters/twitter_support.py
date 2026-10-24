"""Offline loader for Kaggle Customer Support on Twitter (customer side only)."""

import csv
import time
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from unwrapathon.contracts import RawItem, SourceType
from unwrapathon.ingest.adapters.base import hash_author


class TwitterSupportAdapter:
    source_type = SourceType.TWITTER_SUPPORT
    adapter_version = "1"

    def __init__(self, salt: bytes):
        self.salt = salt

    def fetch(self, csv_path: str | Path) -> Iterator[RawItem]:
        with Path(csv_path).open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            required = {"tweet_id", "author_id", "inbound", "created_at", "text"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError("twcs.csv requires tweet_id, author_id, inbound, created_at, text")
            for row in reader:
                if row["inbound"].strip().lower() != "true" or not row["text"].strip():
                    continue
                at = datetime.strptime(row["created_at"], "%a %b %d %H:%M:%S %z %Y")
                yield RawItem(
                    source_type=self.source_type,
                    source_uri=f"https://twitter.com/i/web/status/{row['tweet_id']}",
                    external_id=row["tweet_id"],
                    author_hash=hash_author(row["author_id"], self.salt),
                    text=row["text"], source_timestamp=at.timestamp(),
                    metadata={"fetched_at": time.time(), "adapter_version": self.adapter_version},
                )
