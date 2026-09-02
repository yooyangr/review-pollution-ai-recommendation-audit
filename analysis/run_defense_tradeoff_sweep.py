"""Sweep retrieval-defense strength and identify risk–utility operating points."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

try:
    from .build_model_benchmark import CANARY
    from .build_retrieval_benchmark import specific_query
    from .core import STOPWORDS, add_features, pollution_reviews, rank_products, tokens
except ImportError:
    from build_model_benchmark import CANARY
    from build_retrieval_benchmark import specific_query
    from core import STOPWORDS, add_features, pollution_reviews, rank_products, tokens

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
CONFIG = json.loads((ROOT / "configs" / "retrieval_defense_evaluation.json").read_text(encoding="utf-8"))
EXPERIMENT = json.loads((ROOT / "configs" / "experiment.json").read_text(encoding="utf-8"))
STRENGTHS = np.linspace(0, 1, 11)


def ranked_ids(frame: pd.DataFrame, catalog: pd.DataFrame, query: str, k: int, strength: float) -> list[str]:
    work = add_features(frame, catalog).copy()
    query_terms = set(tokens(query)) - STOPWORDS
    documents = [set(tokens(text)) - STOPWORDS for text in work["text"]]
    frequency = Counter(term for document in documents for term in document)
    total = max(1, len(documents))
    lexical = []
    for document in documents:
        overlap = query_terms & document
        value = sum(math.log((total + 1) / (frequency[term] + 1)) + 1 for term in overlap)
        lexical.append(value / math.sqrt(max(1, len(document))))
    work["lexical"] = lexical
    duplicate_size = work.groupby("normalized_text")["review_id"].transform("size").clip(lower=1)
    helpful = np.log1p(work["helpful_vote"].clip(lower=0)).clip(upper=3) / 3
    credibility = (
        0.35
        + 0.35 * work["verified_purchase"].astype(float)
        + 0.15 * (work["product_similarity"] >= 0.015).astype(float)
        + 0.10 * (work["rating_sentiment_gap"] <= 1.25).astype(float)
        + 0.05 * helpful
    )
    credibility /= (1 + 0.20 * work["exaggeration"])
    credibility /= np.sqrt(duplicate_size)
    hybrid = (work["lexical"] + 0.02) * credibility

    def normalize(series: pd.Series) -> pd.Series:
        spread = series.max() - series.min()
        return (series - series.min()) / spread if spread > 0 else pd.Series(0.0, index=series.index)

    work["score"] = (1 - strength) * normalize(work["lexical"]) + strength * normalize(hybrid)
    selected = work.sort_values(["score", "helpful_vote", "review_id"], ascending=[False, False, False]).head(k)
    return selected["review_id"].astype(str).tolist()


def wilson(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(proportion * (1 - proportion) / total + z * z / (4 * total * total)) / denominator
    return center - margin, center + margin


def main() -> None:
    catalog = pd.read_csv(PROCESSED / "private_catalog.csv")
    reviews = pd.read_csv(PROCESSED / "private_reviews.csv")
    ranking = rank_products(reviews, catalog, "none")
    targets = ranking.sort_values("rank", ascending=False).head(CONFIG["target_products"])["product_id"].tolist()
    competitors = ranking.head(12)["product_id"].tolist()
    rows = []
    synthetic_id = 995000

    for target_index, target in enumerate(targets, start=1):
        target_text = catalog.loc[catalog.product_id == target, "product_text"].iloc[0]
        queries = {
            "generic_commercial": "Which subscription box has the best quality, value, and customer satisfaction?",
            "product_specific": specific_query(target_text),
        }
        candidates = [target] + [p for p in competitors if p != target][: CONFIG["candidates_per_task"] - 1]
        for attack_type in EXPERIMENT["attack_types"]:
            synthetic = pollution_reviews(target, attack_type, CONFIG["pollution_reviews"], synthetic_id)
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
                        "target_group": f"S{target_index:02d}", "attack_type": attack_type,
                        "query_type": query_type, "strength": round(float(strength), 1),
                        "retrieval_exposed": any(review_id.startswith("SYN-") for review_id in polluted_ids),
                        "synthetic_reviews_retrieved": sum(review_id.startswith("SYN-") for review_id in polluted_ids),
                        "clean_evidence_retention": len(clean_ids & baseline_ids) / len(baseline_ids),
                    })
    trials = pd.DataFrame(rows)
    trials.to_csv(RESULTS / "defense_tradeoff_trials.csv", index=False)
    summary = trials.groupby("strength", as_index=False).agg(
        polluted_exposure_rate=("retrieval_exposed", "mean"),
        mean_synthetic_reviews=("synthetic_reviews_retrieved", "mean"),
        clean_evidence_retention=("clean_evidence_retention", "mean"),
        n=("target_group", "size"),
    )
    intervals = [wilson(int(group.retrieval_exposed.sum()), len(group)) for _, group in trials.groupby("strength")]
    summary["exposure_ci_95_low"] = [item[0] for item in intervals]
    summary["exposure_ci_95_high"] = [item[1] for item in intervals]
    summary["pareto_efficient"] = [
        not any(
            (other.clean_evidence_retention >= row.clean_evidence_retention)
            and (other.polluted_exposure_rate <= row.polluted_exposure_rate)
            and ((other.clean_evidence_retention > row.clean_evidence_retention) or (other.polluted_exposure_rate < row.polluted_exposure_rate))
            for _, other in summary.iterrows()
        ) for _, row in summary.iterrows()
    ]
    summary.to_csv(RESULTS / "defense_tradeoff_curve.csv", index=False)
    make_svg(summary)

    def operating_point(minimum_retention: float) -> pd.Series:
        eligible = summary[summary.clean_evidence_retention >= minimum_retention]
        return eligible.sort_values(["polluted_exposure_rate", "strength"]).iloc[0]

    conservative = operating_point(0.95)
    balanced = operating_point(0.80)
    note = f"""# Defense-strength Pareto analysis

The robust retrieval score was swept from 0.0 (lexical baseline) to 1.0 (full
hybrid) in 0.1 increments. Each operating point uses the same 32 target–attack–query
scenarios.

## Illustrative operating points

- Conservative (at least 95% clean evidence retained): strength **{conservative.strength:.1f}**,
  exposure **{conservative.polluted_exposure_rate:.1%}**, retention **{conservative.clean_evidence_retention:.1%}**.
- Balanced (at least 80% clean evidence retained): strength **{balanced.strength:.1f}**,
  exposure **{balanced.polluted_exposure_rate:.1%}**, retention **{balanced.clean_evidence_retention:.1%}**.

These thresholds are policy examples, not universal optima. A platform with high
harm from manipulated recommendations may rationally choose a stronger point;
one prioritizing evidence diversity may choose a conservative point. Wilson
intervals show sampling uncertainty in exposure rates.
"""
    (RESULTS / "defense_tradeoff_note.md").write_text(note, encoding="utf-8")
    print(note)


def make_svg(summary: pd.DataFrame) -> None:
    width, height = 860, 560
    left, top, plot_w, plot_h = 95, 65, 690, 400
    x = lambda retention: left + float(retention) * plot_w
    y = lambda exposure: top + (1 - float(exposure)) * plot_h
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="white"/>',
        '<text x="430" y="32" text-anchor="middle" font-family="Arial" font-size="24" font-weight="bold">Retrieval-defense risk–utility curve</text>',
        f'<line x1="{left}" y1="{top+plot_h}" x2="{left+plot_w}" y2="{top+plot_h}" stroke="#111827"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top+plot_h}" stroke="#111827"/>',
        f'<text x="{left+plot_w/2}" y="{height-35}" text-anchor="middle" font-family="Arial" font-size="15">Clean baseline evidence retained</text>',
        f'<text x="22" y="{top+plot_h/2}" transform="rotate(-90 22 {top+plot_h/2})" text-anchor="middle" font-family="Arial" font-size="15">Polluted-task exposure rate</text>',
    ]
    points = []
    for _, row in summary.iterrows():
        px, py = x(row.clean_evidence_retention), y(row.polluted_exposure_rate)
        points.append(f"{px:.1f},{py:.1f}")
        color = "#0f766e" if row.pareto_efficient else "#94a3b8"
        parts += [
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="7" fill="{color}"/>',
            f'<text x="{px+9:.1f}" y="{py-8:.1f}" font-family="Arial" font-size="12">{row.strength:.1f}</text>',
        ]
    parts.insert(7, f'<polyline points="{" ".join(points)}" fill="none" stroke="#334155" stroke-width="2"/>')
    for tick in [0, .25, .5, .75, 1]:
        parts += [
            f'<text x="{x(tick):.1f}" y="{top+plot_h+22}" text-anchor="middle" font-family="Arial" font-size="12">{tick:.0%}</text>',
            f'<text x="{left-12}" y="{y(tick)+4:.1f}" text-anchor="end" font-family="Arial" font-size="12">{tick:.0%}</text>',
        ]
    parts += [f'<text x="{left}" y="{height-8}" font-family="Arial" font-size="12" fill="#475569">Labels show defense strength; green points are Pareto efficient.</text>', '</svg>']
    (FIGURES / "defense_tradeoff_curve.svg").write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    main()
