"""Recover exact Steam review permalinks into sidecars; never rewrite review evidence."""

import argparse
from collections import defaultdict

import httpx

from unwrapathon.contracts import EvidenceRecord
from unwrapathon.ingest.adapters.steam import SteamAdapter
from unwrapathon.io import read_jsonl, write_json_atomic
from unwrapathon.paths import cache_dir, data_dir, processed_dir
from unwrapathon.report.source_links import (
    SIDECAR,
    load_source_links,
    review_source_uri,
    steam_listing_app,
)


class LinkRepairAdapter(SteamAdapter):
    @staticmethod
    def _params(app_id, since, end, language):
        # A previously retained review may have been marked off-topic since the pull.
        return {**SteamAdapter._params(app_id, since, end, language), "filter_offtopic_activity": 0}


def repair(directories, client, *, language="english", sleep_s=1.0, shared_directory=None):
    targets = defaultdict(dict)
    links = {directory: load_source_links(directory) for directory in directories}
    for directory in directories:
        for record in read_jsonl(directory / "records.jsonl", EvidenceRecord):
            existing = links[directory].get(record.record_id)
            if (record.source_type != "steam" or existing
                    and review_source_uri(record.record_id, record, links[directory]) == existing):
                continue
            app_id = steam_listing_app(record.source_uri)
            external_id = record.provenance.external_id
            if app_id is not None and external_id.isascii() and external_id.isdigit():
                targets[app_id].setdefault(external_id, []).append((directory, record))
    # No author identities or text are cached from the refreshed response: keep only
    # permalinks matched to the exact stored review IDs. The salt is not persisted.
    adapter = LinkRepairAdapter(b"source-link-repair", client, sleep_s=sleep_s, profile_links=True)
    resolved = missing = 0
    for app_id, wanted in sorted(targets.items()):
        timestamps = [record.timestamp_source for rows in wanted.values() for _, record in rows]
        remaining = set(wanted)
        for item in adapter.fetch(app_id, min(timestamps) - 1, until=max(timestamps) + 1,
                                  language=language):
            if item.external_id not in remaining or steam_listing_app(item.source_uri) is not None:
                continue
            for directory, record in wanted[item.external_id]:
                links[directory][record.record_id] = item.source_uri
            remaining.remove(item.external_id)
            if not remaining:
                break
        # For records not found in the requested language, query only their exact
        # creation second across languages rather than refetching an entire app.
        for external_id in sorted(remaining.copy()):
            timestamp = wanted[external_id][0][1].timestamp_source
            for item in adapter.fetch(app_id, timestamp - 1, until=timestamp + 1, language="all"):
                if item.external_id != external_id or steam_listing_app(item.source_uri) is not None:
                    continue
                for directory, record in wanted[external_id]:
                    links[directory][record.record_id] = item.source_uri
                remaining.remove(external_id)
                break
        resolved += len(wanted) - len(remaining)
        missing += len(remaining)
        for directory, values in links.items():
            if values:
                write_json_atomic(directory / SIDECAR, values)
        print(f"Steam {app_id}: repaired {len(wanted) - len(remaining)}/{len(wanted)} source links", flush=True)
    if shared_directory is not None:
        shared = load_source_links(shared_directory)
        for values in links.values():
            shared.update(values)
        shared_directory.mkdir(parents=True, exist_ok=True)
        write_json_atomic(shared_directory / SIDECAR, shared)
    return {"resolved": resolved, "unavailable": missing}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument("--dataset", action="append")
    selection.add_argument("--all", action="store_true")
    parser.add_argument("--language", default="english")
    args = parser.parse_args(argv)
    directories = ([processed_dir(name) for name in args.dataset] if args.dataset else
                   sorted(path.parent for path in (data_dir() / "processed").glob("*/records.jsonl")))
    with httpx.Client(timeout=30) as client:
        summary = repair(directories, client, language=args.language,
                         shared_directory=cache_dir("steam-review-links"))
    print(f"Repaired {summary['resolved']} links; {summary['unavailable']} reviews unavailable in Steam's response.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
