"""python -m unwrapathon.label --dataset SLUG (Gemini by default)."""

import argparse
import json

from unwrapathon.label.stage import run_stage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--provider", choices=("openai", "gemini", "anthropic"))
    parser.add_argument("--model")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--no-label-cache", action="store_true")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 0:
        parser.error("--limit must be nonnegative")
    print(json.dumps(run_stage(**vars(args)), ensure_ascii=False))


if __name__ == "__main__":
    main()
