"""Run clustering without touching the upstream stage artifacts."""

import argparse
import sys

from unwrapathon.config import Settings
from unwrapathon.themes.stage import inspect_themes, run_stage


def main() -> None:
    # Piped Windows stdout otherwise defaults to cp1252 and crashes on reviews.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--round0", choices=("umap_hdbscan", "labelprop"), default="umap_hdbscan")
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--inspect-only", action="store_true",
                        help="inspect existing themes.jsonl without re-clustering")
    args = parser.parse_args()
    if not args.inspect_only:
        run_stage(args.dataset, Settings(), round0=args.round0)
    if args.inspect or args.inspect_only:
        inspect_themes(args.dataset)


if __name__ == "__main__":
    main()
