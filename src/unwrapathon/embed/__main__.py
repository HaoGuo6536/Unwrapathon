"""Standalone offline-cache embedding and graph stage."""

import argparse
import json

from unwrapathon.config import Settings
from unwrapathon.embed.stage import run_stage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True)
    parser.add_argument("--embed-model", default=None)
    parser.add_argument("--offline", action="store_true", help="Require cached OpenAI embeddings")
    args = parser.parse_args()
    print(json.dumps(run_stage(args.dataset, Settings(), embed_model=args.embed_model,
                               offline=args.offline)))


if __name__ == "__main__":
    main()
