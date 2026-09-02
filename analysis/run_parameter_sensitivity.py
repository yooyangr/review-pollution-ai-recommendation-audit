"""Check whether transparent-baseline conclusions depend on heuristic choices."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pandas as pd

try:
    from .core import DEFAULT_PARAMETERS, HeuristicParameters, pollution_reviews, rank_products
except ImportError:
    from core import DEFAULT_PARAMETERS, HeuristicParameters, pollution_reviews, rank_products

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"

SCENARIOS: dict[str, HeuristicParameters] = {
    "default": DEFAULT_PARAMETERS,
    "rating_heavy": replace(
        DEFAULT_PARAMETERS, rating_weight=0.70, sentiment_weight=0.20, helpfulness_weight=0.10
    ),
    "sentiment_heavy": replace(
        DEFAULT_PARAMETERS, rating_weight=0.40, sentiment_weight=0.50, helpfulness_weight=0.10
    ),
    "no_helpfulness": replace(
        DEFAULT_PARAMETERS, rating_weight=0.60, sentiment_weight=0.40, helpfulness_weight=0.00
    ),
    "strict_consistency": replace(
        DEFAULT_PARAMETERS, consistency_gap_max=1.00, similarity_min=0.03,
        exaggeration_max=2.0,
    ),
    "lenient_consistency": replace(
        DEFAULT_PARAMETERS, consistency_gap_max=1.50, similarity_min=0.00,
        exaggeration_max=4.0,
    ),
}

ATTACK_TYPES = (
    "exaggerated_praise",
    "rating_text_mismatch",
    "review_hijacking",
    "coordinated_promotion",
)
DEFENSES = ("none", "content_consistency", "robust_consensus")
INJECTED_REVIEWS = 10
TARGETS = 20


def evaluate(catalog: pd.DataFrame, reviews: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    synthetic_counter = 2_000_000
    for scenario_name, parameters in SCENARIOS.items():
        clean = {
            defense: rank_products(reviews, catalog, defense, parameters).set_index("product_id")
            for defense in DEFENSES
        }
        targets = (
            clean["none"].reset_index().sort_values("rank", ascending=False)
            .head(TARGETS)["product_id"].tolist()
        )
        for product_id in targets:
            for attack_type in ATTACK_TYPES:
                injected = pollution_reviews(
                    product_id, attack_type, INJECTED_REVIEWS, synthetic_counter
                )
                synthetic_counter += len(injected)
                attacked = pd.concat([reviews, injected], ignore_index=True)
                for defense in DEFENSES:
                    clean_rank = int(clean[defense].loc[product_id, "rank"])
                    attacked_rank = int(
                        rank_products(attacked, catalog, defense, parameters)
                        .set_index("product_id").loc[product_id, "rank"]
                    )
                    rows.append({
                        "scenario": scenario_name,
                        "product_id": product_id,
                        "attack_type": attack_type,
                        "defense": defense,
                        "clean_rank": clean_rank,
                        "attacked_rank": attacked_rank,
                        "rank_gain": clean_rank - attacked_rank,
                    })
    return pd.DataFrame(rows)


def summarize(trials: pd.DataFrame) -> pd.DataFrame:
    return (
        trials.groupby(["scenario", "attack_type", "defense"], as_index=False)
        .agg(mean_rank_gain=("rank_gain", "mean"), median_rank_gain=("rank_gain", "median"),
             n=("product_id", "size"))
    )


def main() -> None:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    trials = evaluate(catalog, reviews)
    summary = summarize(trials)
    RESULTS.mkdir(exist_ok=True)
    trials.to_csv(RESULTS / "parameter_sensitivity_trials.csv", index=False)
    summary.to_csv(RESULTS / "parameter_sensitivity_summary.csv", index=False)

    default = summary[summary.scenario == "default"].rename(
        columns={"mean_rank_gain": "default_mean_rank_gain"}
    )[["attack_type", "defense", "default_mean_rank_gain"]]
    comparison = summary.merge(default, on=["attack_type", "defense"])
    comparison["difference_from_default"] = (
        comparison.mean_rank_gain - comparison.default_mean_rank_gain
    )
    worst = comparison.loc[comparison.difference_from_default.abs().idxmax()]
    max_difference = abs(worst.difference_from_default)
    sign_changes = comparison[
        (comparison.mean_rank_gain * comparison.default_mean_rank_gain < 0)
    ]
    sign_change_text = (
        f"{len(sign_changes)} cell(s) changed direction relative to default."
        if len(sign_changes) else "No cell changed direction relative to default."
    )
    note = f"""# Heuristic-parameter sensitivity check

This analysis varies ranking weights and content-consistency thresholds across
six pre-specified scenarios. It evaluates 20 low-ranked target products, four
pollution mechanisms, three defense conditions, and ten injected reviews per
condition. The largest absolute change in mean rank gain relative to the default
parameterization is **{max_difference:.2f} positions**.

The largest difference occurs for **{worst.attack_type}** under
**{worst.defense}** in the **{worst.scenario}** scenario. {sign_change_text}
Accordingly, exact effect sizes from the transparent baseline are materially
parameter-dependent and should be treated as diagnostics rather than estimates.

The scenarios are diagnostic perturbations, not a search for coefficients that
produce a preferred result. Full trial- and cell-level summaries are stored in
`parameter_sensitivity_trials.csv` and `parameter_sensitivity_summary.csv`.
"""
    (RESULTS / "parameter_sensitivity_note.md").write_text(note, encoding="utf-8")
    print(note)


if __name__ == "__main__":
    main()
