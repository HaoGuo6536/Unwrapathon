"""Command-line entry point for offline temporal detection."""

import argparse
import json
import sys
from datetime import date

from unwrapathon.temporal.stage import run_stage


def main() -> None:
    # Piped Windows stdout defaults to cp1252, which cannot print emoji in review text.
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--bucket", choices=("day", "week"), default=None)
    parser.add_argument("--at", type=date.fromisoformat, default=None, metavar="YYYY-MM-DD")
    args = parser.parse_args()
    try:
        stats = run_stage(args.dataset, bucket=args.bucket, at=args.at)
    except (ValueError, OSError, KeyError) as error:
        parser.error(str(error))
    print(f"n_buckets={stats['n_buckets']} bucket_seconds={stats['bucket_seconds']} "
          f"median_N={stats['volume']['median_N']:g} gate_source={stats['gate_source']} "
          f"emerging={len(stats['emerging'])} fallbacks={len(stats['fallbacks'])}")
    for fallback in stats["fallbacks"]:
        print(fallback)
    if args.at is not None:
        readout = stats["at"]
        print(f"at={readout['date']} bucket={readout['bucket']}")
        print("theme_id  flagged  n  x  s  e  display_multiple")
        for row in readout["themes"]:
            print(f"{row['theme_id']}  flagged: {str(row['flagged']).lower()}  n={row['n']} "
                  f"x={row['x']:.6g} s={row['s']:.6g} e={row['e']:.6g} "
                  f"display_multiple={row['display_multiple']:.6g}")
            for content in row["contents"]:
                print("  " + json.dumps(content, ensure_ascii=False))


if __name__ == "__main__":
    main()
