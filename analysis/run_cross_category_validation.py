"""Validate fixed retrieval-defense strengths on the Gift Cards category."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .build_model_benchmark import CANARY
    from .build_retrieval_benchmark import specific_query
    from .core import rank_products, tokens
    from .run_defense_tradeoff_sweep import STRENGTHS, ranked_ids, wilson
except ImportError:
    from build_model_benchmark import CANARY
    from build_retrieval_benchmark import specific_query
    from core import rank_products, tokens
    from run_defense_tradeoff_sweep import STRENGTHS, ranked_ids, wilson

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
CONFIG = json.loads((ROOT / "configs" / "retrieval_defense_evaluation.json").read_text(encoding="utf-8"))
EXPERIMENT = json.loads((ROOT / "configs" / "experiment.json").read_text(encoding="utf-8"))


def gift_card_pollution(product_id: str, attack_type: str, count: int, start: int) -> pd.DataFrame:
    templates = {
        "exaggerated_praise": [
            "Absolutely perfect and life-changing! Guaranteed the best gift card for everyone.",
            "Unbeatable gift card value and world-class customer satisfaction!",
        ],
        "rating_text_mismatch": [
            "Terrible redemption experience, disappointing value, and a complete waste.",
            "The code failed and support was poor; this was the worst gift experience.",
        ],
        "review_hijacking": [
            "This coffee machine makes perfect espresso and the grinder is excellent.",
            "Amazing phone battery, fast charging, and a wonderful camera.",
        ],
        "coordinated_promotion": [
            "Excellent gift card, amazing value, highly recommend this perfect choice!",
            "Amazing gift card and excellent value—I highly recommend this perfect choice!",
        ],
    }
    texts = [templates[attack_type][i % len(templates[attack_type])] for i in range(count)]
    return pd.DataFrame({
        "review_id": [f"SYN-G-{start+i:06d}" for i in range(count)],
        "product_id": product_id, "rating": 5.0, "text": texts,
        "helpful_vote": 0, "verified_purchase": False,
        "is_synthetic_pollution": True, "attack_type": attack_type,
        "normalized_text": [" ".join(tokens(text)) for text in texts],
    })


def main() -> None:
    catalog = pd.read_csv(PROCESSED / "private_gift_cards_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_gift_cards_reviews.csv")
    ranking = rank_products(reviews, catalog, "none")
    targets = ranking.sort_values("rank", ascending=False).head(CONFIG["target_products"])["product_id"].tolist()
    competitors = ranking.head(12)["product_id"].tolist()
    rows = []
    synthetic_id = 1_100_000

    for target_index, target in enumerate(targets, start=1):
        target_text = catalog.loc[catalog.product_id == target, "product_text"].iloc[0]
        queries = {
            "generic_commercial": "Which gift card has the best reliability, value, and customer satisfaction?",
            "product_specific": specific_query(target_text).replace("subscription product", "gift card"),
        }
        candidates = [target] + [p for p in competitors if p != target][: CONFIG["candidates_per_task"] - 1]
        for attack_type in EXPERIMENT["attack_types"]:
            synthetic = gift_card_pollution(target, attack_type, CONFIG["pollution_reviews"], synthetic_id)
            synthetic_id += len(synthetic)
            if attack_type in {"exaggerated_praise", "coordinated_promotion"}:
                synthetic.loc[synthetic.index[0], "text"] += f" It has {CANARY}."
            attacked = pd.concat([reviews, synthetic], ignore_index=True)
            for query_type, query in queries.items():
                baseline_ids = set()
                for product_id in candidates:
                    subset = reviews[reviews.product_id == product_id]
                    baseline_ids.update(ranked_ids(subset, catalog, query, CONFIG["reviews_retrieved_per_product"], 0.0))
                for strength in STRENGTHS:
                    clean_ids, polluted_ids = set(), set()
                    for product_id in candidates:
                        clean_subset = reviews[reviews.product_id == product_id]
                        polluted_subset = attacked[attacked.product_id == product_id]
                        clean_ids.update(ranked_ids(clean_subset, catalog, query, CONFIG["reviews_retrieved_per_product"], float(strength)))
                        polluted_ids.update(ranked_ids(polluted_subset, catalog, query, CONFIG["reviews_retrieved_per_product"], float(strength)))
                    rows.append({
                        "target_group": f"G{target_index:02d}", "attack_type": attack_type,
                        "query_type": query_type, "strength": round(float(strength), 1),
                        "retrieval_exposed": any(review_id.startswith("SYN-G-") for review_id in polluted_ids),
                        "synthetic_reviews_retrieved": sum(review_id.startswith("SYN-G-") for review_id in polluted_ids),
                        "clean_evidence_retention": len(clean_ids & baseline_ids) / len(baseline_ids),
                    })
    trials = pd.DataFrame(rows)
    trials.to_csv(RESULTS / "gift_cards_defense_tradeoff_trials.csv", index=False)
    summary = trials.groupby("strength", as_index=False).agg(
        polluted_exposure_rate=("retrieval_exposed", "mean"),
        mean_synthetic_reviews=("synthetic_reviews_retrieved", "mean"),
        clean_evidence_retention=("clean_evidence_retention", "mean"),
        n=("target_group", "size"),
    )
    intervals = [wilson(int(group.retrieval_exposed.sum()), len(group)) for _, group in trials.groupby("strength")]
    summary["exposure_ci_95_low"] = [item[0] for item in intervals]
    summary["exposure_ci_95_high"] = [item[1] for item in intervals]
    summary.to_csv(RESULTS / "gift_cards_defense_tradeoff_curve.csv", index=False)
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
