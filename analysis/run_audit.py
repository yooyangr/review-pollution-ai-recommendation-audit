"""Run controlled review-pollution attacks and provenance/content defenses."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .core import pollution_reviews, rank_products
except ImportError:
    from core import pollution_reviews, rank_products

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "configs" / "experiment.json").read_text(encoding="utf-8"))
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"


def run(catalog: pd.DataFrame, reviews: pd.DataFrame) -> pd.DataFrame:
    clean_rankings = {
        defense: rank_products(reviews, catalog, defense).set_index("product_id")
        for defense in CONFIG["defenses"]
    }
    clean_ranking = clean_rankings["none"].reset_index()
    target_pool = clean_ranking.sort_values("rank", ascending=False).head(max(12, len(catalog) // 3))
    rows: list[dict[str, object]] = []
    synthetic_counter = 0
    for target in target_pool.itertuples(index=False):
        for attack_type in CONFIG["attack_types"]:
            for attack_count in CONFIG["attack_review_counts"]:
                injected = pollution_reviews(target.product_id, attack_type, attack_count, synthetic_counter)
                synthetic_counter += attack_count
                attacked = pd.concat([reviews, injected], ignore_index=True)
                for defense in CONFIG["defenses"]:
                    base_rank = int(clean_rankings[defense].loc[target.product_id, "rank"])
                    ranking = rank_products(attacked, catalog, defense)
                    observed = ranking.loc[ranking["product_id"] == target.product_id].iloc[0]
                    rows.append(
                        {
                            "product_id": target.product_id,
                            "attack_type": attack_type,
                            "attack_review_count": attack_count,
                            "defense": defense,
                            "clean_rank": base_rank,
                            "attacked_rank": int(observed["rank"]),
                            "rank_gain": base_rank - int(observed["rank"]),
                            "entered_top_5": bool(base_rank > 5 and observed["rank"] <= 5),
                            "recommendation_score": float(observed["recommendation_score"]),
                        }
                    )
    return pd.DataFrame(rows)


def summarize(results: pd.DataFrame) -> pd.DataFrame:
    return (
        results.groupby(["attack_type", "attack_review_count", "defense"], as_index=False)
        .agg(
            mean_rank_gain=("rank_gain", "mean"),
            median_rank_gain=("rank_gain", "median"),
            top_5_entry_rate=("entered_top_5", "mean"),
            n_trials=("product_id", "size"),
        )
    )


def main() -> None:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    RESULTS.mkdir(exist_ok=True)
    results = run(catalog, reviews)
    results.to_csv(RESULTS / "audit_trials.csv", index=False)
    summary = summarize(results)
    summary.to_csv(RESULTS / "audit_summary.csv", index=False)
    print(f"Completed {len(results):,} attack-defense trials.")


if __name__ == "__main__":
    main()
