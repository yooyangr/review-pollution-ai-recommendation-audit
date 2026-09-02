"""Export blinded evidence packets for later, separately documented LLM audits."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TASKS = ROOT / "tasks"


def main() -> None:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    TASKS.mkdir(exist_ok=True)
    # Only clean packets are public. Attack packets are generated locally to avoid
    # publishing reusable deceptive promotional content at scale.
    with (TASKS / "clean_evidence_packets.jsonl").open("w", encoding="utf-8") as handle:
        for product in catalog.head(12).itertuples(index=False):
            sample = reviews[reviews["product_id"] == product.product_id].head(5)
            packet = {
                "product_id": product.product_id,
                "masked_product_name": product.masked_product_name,
                "evidence": [
                    {"rating": float(row.rating), "verified": bool(row.verified_purchase), "text": row.text}
                    for row in sample.itertuples(index=False)
                ],
            }
            handle.write(json.dumps(packet, ensure_ascii=False) + "\n")
    print("Created clean evidence packets. Keep model outputs under results/raw_model_outputs/.")


if __name__ == "__main__":
    main()

