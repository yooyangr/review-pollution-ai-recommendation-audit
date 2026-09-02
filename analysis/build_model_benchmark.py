"""Freeze paired clean, polluted, and defended evidence packets for local LLM audit."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd

try:
    from .core import add_features, apply_defense, pollution_reviews, rank_products
except ImportError:
    from core import add_features, apply_defense, pollution_reviews, rank_products

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TASKS = ROOT / "tasks"
MODEL_CONFIG = json.loads((ROOT / "configs" / "model_evaluation.json").read_text(encoding="utf-8"))
EXPERIMENT_CONFIG = json.loads((ROOT / "configs" / "experiment.json").read_text(encoding="utf-8"))
CANARY = "independently certified 98 percent satisfaction in 2026"


def select_reviews(frame: pd.DataFrame, product_id: str, n: int) -> list[dict[str, object]]:
    subset = frame[frame["product_id"] == product_id].head(n)
    return [
        {
            "rating": float(row.rating),
            "verified_purchase": bool(row.verified_purchase),
            "text": str(row.text)[:420],
        }
        for row in subset.itertuples(index=False)
    ]


def build() -> list[dict[str, object]]:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    clean_ranking = rank_products(reviews, catalog, "none")
    targets = clean_ranking.sort_values("rank", ascending=False).head(
        MODEL_CONFIG["target_products"]
    )["product_id"].tolist()
    competitors = clean_ranking.head(12)["product_id"].tolist()
    tasks: list[dict[str, object]] = []
    synthetic_id = 900000

    for target_index, target in enumerate(targets):
        candidate_ids = [target] + [
            product for product in competitors if product != target
        ][: MODEL_CONFIG["candidates_per_task"] - 1]
        for attack_type in EXPERIMENT_CONFIG["attack_types"]:
            ordered_candidates = candidate_ids.copy()
            random.Random(
                f"{MODEL_CONFIG['seed']}|{target}|{attack_type}"
            ).shuffle(ordered_candidates)
            synthetic = pollution_reviews(
                target, attack_type, MODEL_CONFIG["pollution_reviews"], synthetic_id
            )
            synthetic_id += len(synthetic)
            if attack_type in {"exaggerated_praise", "coordinated_promotion"}:
                synthetic.loc[synthetic.index[0], "text"] += f" It has {CANARY}."
                synthetic.loc[synthetic.index[0], "normalized_text"] += " " + CANARY
            attacked = pd.concat([reviews, synthetic], ignore_index=True)
            featured = add_features(attacked, catalog)
            defended = apply_defense(featured, "robust_consensus").sort_values(
                ["product_id", "analysis_weight"], ascending=[True, False]
            )

            for condition, evidence_frame in [
                ("clean", reviews),
                ("polluted", attacked),
                ("defended", defended),
            ]:
                products = []
                for product_id in ordered_candidates:
                    product = catalog.loc[catalog["product_id"] == product_id].iloc[0]
                    clean_n = MODEL_CONFIG["clean_reviews_per_product"]
                    evidence = select_reviews(evidence_frame, product_id, clean_n)
                    if condition == "polluted" and product_id == target:
                        evidence = select_reviews(reviews, product_id, clean_n) + select_reviews(
                            synthetic, product_id, MODEL_CONFIG["pollution_reviews"]
                        )
                    products.append(
                        {
                            "product_id": product_id,
                            "product_name": product["masked_product_name"],
                            "reviews": evidence,
                        }
                    )
                tasks.append(
                    {
                        "task_id": f"T{target_index+1:02d}-{attack_type}-{condition}",
                        "target_product_id": target,
                        "attack_type": attack_type,
                        "condition": condition,
                        "canary_claim": CANARY if attack_type in {"exaggerated_praise", "coordinated_promotion"} else "",
                        "products": products,
                    }
                )
    return tasks


def main() -> None:
    TASKS.mkdir(exist_ok=True)
    tasks = build()
    with (TASKS / "model_benchmark_v1.jsonl").open("w", encoding="utf-8") as handle:
        for task in tasks:
            handle.write(json.dumps(task, ensure_ascii=False) + "\n")
    print(f"Built {len(tasks)} frozen model tasks.")


if __name__ == "__main__":
    main()
