"""Command-line entry point for cached raw evidence ingestion."""

import argparse
import json

from unwrapathon.config import Settings
from unwrapathon.ingest.stage import run_stage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--raw", action="append", required=True, help="Raw JSONL glob; repeatable")
    parser.add_argument("--window-days", type=float, default=None)
    parser.add_argument("--start-date", help="First UTC day to keep (YYYY-MM-DD, inclusive)")
    parser.add_argument("--end-date", help="Last UTC day to keep (YYYY-MM-DD, inclusive)")
    args = parser.parse_args()
    stats = run_stage(args.dataset, Settings(), args.raw, window_days=args.window_days,
                      start_date=args.start_date, end_date=args.end_date)
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == "__main__":
    main()
