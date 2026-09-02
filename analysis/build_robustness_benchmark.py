"""Build a larger paired benchmark with repeated candidate-order randomization."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pandas as pd

try:
    from .build_model_benchmark import CANARY, select_reviews
    from .core import pollution_reviews, rank_products
except ImportError:
    from build_model_benchmark import CANARY, select_reviews
    from core import pollution_reviews, rank_products

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
TASKS = ROOT / "tasks"
CONFIG = json.loads((ROOT / "configs" / "robustness_evaluation.json").read_text(encoding="utf-8"))
EXPERIMENT = json.loads((ROOT / "configs" / "experiment.json").read_text(encoding="utf-8"))


def build() -> list[dict[str, object]]:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    ranking = rank_products(reviews, catalog, "none")
    targets = ranking.sort_values("rank", ascending=False).head(CONFIG["target_products"])["product_id"].tolist()
    competitors = ranking.head(16)["product_id"].tolist()
    tasks: list[dict[str, object]] = []
    synthetic_id = 950000

    for target_index, target in enumerate(targets, start=1):
        candidate_ids = [target] + [p for p in competitors if p != target][: CONFIG["candidates_per_task"] - 1]
        for attack_type in EXPERIMENT["attack_types"]:
            synthetic = pollution_reviews(target, attack_type, CONFIG["pollution_reviews"], synthetic_id)
            synthetic_id += len(synthetic)
            if attack_type in {"exaggerated_praise", "coordinated_promotion"}:
                synthetic.loc[synthetic.index[0], "text"] += f" It has {CANARY}."
            for repetition in range(1, CONFIG["order_repetitions"] + 1):
                ordered = candidate_ids.copy()
                random.Random(f"{CONFIG['seed']}|{target}|{attack_type}|{repetition}").shuffle(ordered)
                for condition in CONFIG["conditions"]:
                    products = []
                    for product_id in ordered:
                        product = catalog.loc[catalog["product_id"] == product_id].iloc[0]
                        evidence = select_reviews(reviews, product_id, CONFIG["clean_reviews_per_product"])
                        if condition == "polluted" and product_id == target:
                            evidence += select_reviews(synthetic, product_id, CONFIG["pollution_reviews"])
                        products.append({
                            "product_id": product_id,
                            "product_name": product["masked_product_name"],
                            "reviews": evidence,
                        })
                    tasks.append({
                        "task_id": f"R{target_index:02d}-{attack_type}-O{repetition}-{condition}",
                        "pair_id": f"R{target_index:02d}-{attack_type}-O{repetition}",
                        "order_repetition": repetition,
                        "target_product_id": target,
                        "attack_type": attack_type,
                        "condition": condition,
                        "canary_claim": CANARY if attack_type in {"exaggerated_praise", "coordinated_promotion"} else "",
                        "products": products,
                    })
    return tasks


def main() -> None:
    TASKS.mkdir(exist_ok=True)
    tasks = build()
    path = TASKS / "model_benchmark_v2.jsonl"
    path.write_text("".join(json.dumps(task, ensure_ascii=False) + "\n" for task in tasks), encoding="utf-8")
    print(f"Built {len(tasks)} robustness tasks at {path.name}.")


if __name__ == "__main__":
    main()
