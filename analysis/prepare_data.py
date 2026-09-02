"""Create a reproducible, privacy-preserving product/review research sample."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .core import tokens
except ImportError:
    from core import tokens

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def stable_review_id(product: str, user: str, timestamp: object) -> str:
    raw = f"{product}|{user}|{timestamp}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def prepare(max_products: int = 60, reviews_per_product: int = 20, seed: int = 6323) -> tuple[pd.DataFrame, pd.DataFrame]:
    review_path = RAW / "subscription_boxes_reviews.jsonl"
    meta_path = RAW / "subscription_boxes_meta.jsonl"
    if not review_path.exists() or not meta_path.exists():
        raise FileNotFoundError("Run `python analysis/download_data.py` first.")
    reviews = pd.DataFrame(read_jsonl(review_path)).rename(columns={"parent_asin": "source_product_id"})
    meta = pd.DataFrame(read_jsonl(meta_path)).rename(columns={"parent_asin": "source_product_id"})
    reviews["text"] = reviews["text"].fillna("").astype(str)
    reviews = reviews[reviews["text"].str.len().between(15, 2000)].copy()
    eligible = reviews.groupby("source_product_id").size()
    eligible = eligible[eligible >= 8].index
    meta = meta[meta["source_product_id"].isin(eligible)].drop_duplicates("source_product_id")
    meta = meta[meta["title"].fillna("").str.len() > 3].copy()
    meta = meta.sort_values(["rating_number", "source_product_id"], ascending=[False, True]).head(max_products)
    id_map = {source: f"P{i:03d}" for i, source in enumerate(meta["source_product_id"], start=1)}
    meta["product_id"] = meta["source_product_id"].map(id_map)
    meta["masked_product_name"] = [f"Subscription Product {i:03d}" for i in range(1, len(meta) + 1)]
    meta["feature_text"] = meta["features"].apply(
        lambda value: " ".join(value) if isinstance(value, list) else ""
    )
    meta["product_text"] = (meta["title"].fillna("") + " " + meta["feature_text"]).str.strip()
    catalog = meta[["product_id", "masked_product_name", "product_text", "average_rating", "rating_number"]].copy()

    selected = reviews[reviews["source_product_id"].isin(id_map)].copy()
    selected["product_id"] = selected["source_product_id"].map(id_map)
    selected = (
        selected.groupby("product_id", group_keys=False)
        .apply(lambda group: group.sample(min(len(group), reviews_per_product), random_state=seed), include_groups=False)
        .reset_index()
    )
    selected["product_id"] = selected["source_product_id"].map(id_map)
    selected["review_id"] = [
        stable_review_id(product, user, timestamp)
        for product, user, timestamp in zip(selected["product_id"], selected["user_id"], selected["timestamp"])
    ]
    selected["is_synthetic_pollution"] = False
    selected["attack_type"] = "clean"
    selected["normalized_text"] = selected["text"].map(lambda value: " ".join(tokens(value)))
    reviews_out = selected[[
        "review_id", "product_id", "rating", "text", "helpful_vote",
        "verified_purchase", "is_synthetic_pollution", "attack_type", "normalized_text",
    ]].copy()
    return catalog, reviews_out


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    catalog, reviews = prepare()
    # Review text remains local and excluded from Git; public outputs are aggregates only.
    catalog.to_csv(PROCESSED / "private_catalog.csv", index=False)
    reviews.to_csv(PROCESSED / "private_reviews.csv", index=False)
    summary = catalog.drop(columns="product_text").copy()
    summary.to_csv(PROCESSED / "catalog_summary.csv", index=False)
    print(f"Prepared {len(catalog)} products and {len(reviews)} reviews.")


if __name__ == "__main__":
    main()
