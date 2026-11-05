"""Review and explicitly promote an admissible controlled community recollection."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from opportunity_engine.evidence_promotion import (
    EvidencePromotionError,
    perform_explicit_promotion,
    prepare_promotion_review,
)

ROOT = Path(__file__).resolve().parent


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    review = sub.add_parser("review")
    review.add_argument("--collection-run", required=True, type=Path)
    review.add_argument("--review-id")

    promote = sub.add_parser("promote")
    promote.add_argument("--review-packet", required=True, type=Path)
    promote.add_argument("--confirm-promotion", action="store_true")
    promote.add_argument("--promotion-id")

    args = parser.parse_args(argv)
    try:
        if args.command == "review":
            result = prepare_promotion_review(
                project_root=ROOT,
                collection_run=args.collection_run,
                review_id=args.review_id,
            )
            print(json.dumps(result["review"], ensure_ascii=False, indent=2, sort_keys=True))
            print("REVIEW_PACKET=" + result["review_packet"])
            return 0
        result = perform_explicit_promotion(
            project_root=ROOT,
            review_packet=args.review_packet,
            confirm_promotion=args.confirm_promotion,
            promotion_id=args.promotion_id,
        )
        print(json.dumps(result["promotion"], ensure_ascii=False, indent=2, sort_keys=True))
        print("PROMOTION_MANIFEST=" + result["promotion_manifest"])
        return 0
    except (EvidencePromotionError, OSError, ValueError) as exc:
        print("CONTROLLED_PROMOTION_ERROR: " + str(exc))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
