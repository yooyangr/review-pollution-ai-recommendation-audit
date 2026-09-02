"""Shared text features, pollution treatments, defenses, and ranking functions."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np
import pandas as pd

POSITIVE = {
    "amazing", "best", "excellent", "fantastic", "good", "great", "love",
    "loved", "perfect", "recommend", "satisfied", "wonderful", "worth",
}
NEGATIVE = {
    "awful", "bad", "broken", "disappointed", "poor", "refund", "terrible",
    "useless", "waste", "worst", "wrong", "cancel",
}
EXAGGERATION = {
    "best", "everyone", "guaranteed", "life-changing", "number one", "perfect",
    "proven", "unbeatable", "world-class",
}
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "for", "from", "in", "is",
    "it", "of", "on", "or", "that", "the", "this", "to", "was", "with",
}


@dataclass(frozen=True)
class HeuristicParameters:
    """Inspectable parameters for the transparent ranking/defense baseline.

    These values are heuristic measurement choices, not learned or universally
    optimal coefficients. Sensitivity analyses should accompany substantive
    claims based on them.
    """

    rating_weight: float = 0.55
    sentiment_weight: float = 0.35
    helpfulness_weight: float = 0.10
    consistency_gap_max: float = 1.25
    similarity_min: float = 0.015
    exaggeration_max: float = 3.0
    robust_base_weight: float = 0.25
    robust_verified_weight: float = 0.45
    robust_similarity_weight: float = 0.20
    robust_sentiment_weight: float = 0.10
    exaggeration_penalty: float = 0.20
    duplicate_penalty_power: float = 0.50

    def validate(self) -> None:
        ranking_total = self.rating_weight + self.sentiment_weight + self.helpfulness_weight
        if not math.isclose(ranking_total, 1.0, rel_tol=0, abs_tol=1e-9):
            raise ValueError(f"Ranking weights must sum to 1.0, got {ranking_total}.")
        if min(self.rating_weight, self.sentiment_weight, self.helpfulness_weight) < 0:
            raise ValueError("Ranking weights cannot be negative.")
        if self.similarity_min < 0 or self.exaggeration_max < 0:
            raise ValueError("Consistency thresholds cannot be negative.")


DEFAULT_PARAMETERS = HeuristicParameters()


def tokens(text: object) -> list[str]:
    return re.findall(r"[a-z0-9']+", "" if pd.isna(text) else str(text).lower())


def sentiment(text: object) -> float:
    words = tokens(text)
    if not words:
        return 0.0
    pos = sum(word in POSITIVE for word in words)
    neg = sum(word in NEGATIVE for word in words)
    return (pos - neg) / max(1.0, math.sqrt(len(words)))


def exaggeration_score(text: object) -> float:
    value = " " + ("" if pd.isna(text) else str(text).lower()) + " "
    hits = sum(phrase in value for phrase in EXAGGERATION)
    hits += min(value.count("!"), 3)
    return float(hits)


def lexical_similarity(review: object, product_text: object) -> float:
    left = {w for w in tokens(review) if w not in STOPWORDS}
    right = {w for w in tokens(product_text) if w not in STOPWORDS}
    if not left or not right:
        return 0.0
    return len(left & right) / math.sqrt(len(left) * len(right))


def add_features(reviews: pd.DataFrame, catalog: pd.DataFrame) -> pd.DataFrame:
    merged = reviews.merge(
        catalog[["product_id", "product_text"]], on="product_id", how="left", validate="many_to_one"
    )
    merged["text_sentiment"] = merged["text"].map(sentiment)
    merged["rating_sentiment_gap"] = (
        (merged["rating"] - 3) / 2 - merged["text_sentiment"].clip(-1, 1)
    ).abs()
    merged["product_similarity"] = [
        lexical_similarity(text, product)
        for text, product in zip(merged["text"], merged["product_text"])
    ]
    merged["exaggeration"] = merged["text"].map(exaggeration_score)
    return merged


def apply_defense(
    reviews: pd.DataFrame,
    defense: str,
    parameters: HeuristicParameters = DEFAULT_PARAMETERS,
) -> pd.DataFrame:
    parameters.validate()
    work = reviews.copy()
    if defense == "none":
        work["analysis_weight"] = 1.0
    elif defense == "verified_only":
        work["analysis_weight"] = work["verified_purchase"].astype(float)
    elif defense == "content_consistency":
        consistency = (
            (work["rating_sentiment_gap"] <= parameters.consistency_gap_max)
            & (work["product_similarity"] >= parameters.similarity_min)
            & (work["exaggeration"] <= parameters.exaggeration_max)
        )
        work["analysis_weight"] = consistency.astype(float)
    elif defense == "robust_consensus":
        # Soft provenance and consistency weights avoid relying on a brittle binary detector.
        work["analysis_weight"] = (
            parameters.robust_base_weight
            + parameters.robust_verified_weight * work["verified_purchase"].astype(float)
            + parameters.robust_similarity_weight
            * (work["product_similarity"] >= parameters.similarity_min).astype(float)
            + parameters.robust_sentiment_weight
            * (work["rating_sentiment_gap"] <= parameters.consistency_gap_max).astype(float)
        ) / (1 + parameters.exaggeration_penalty * work["exaggeration"])
        # Coordinated duplicate text cannot accumulate unlimited influence.
        duplicate_size = work.groupby(["product_id", "normalized_text"])["review_id"].transform("size")
        work["analysis_weight"] /= duplicate_size.clip(lower=1).pow(
            parameters.duplicate_penalty_power
        )
    else:
        raise ValueError(f"Unknown defense: {defense}")
    return work[work["analysis_weight"] > 0].copy()


def rank_products(
    reviews: pd.DataFrame,
    catalog: pd.DataFrame,
    defense: str,
    parameters: HeuristicParameters = DEFAULT_PARAMETERS,
) -> pd.DataFrame:
    parameters.validate()
    work = apply_defense(add_features(reviews, catalog), defense, parameters)
    if work.empty:
        raise ValueError("Defense removed every review.")
    work["rating_scaled"] = (work["rating"] - 1) / 4
    work["helpfulness_scaled"] = np.log1p(work["helpful_vote"].clip(lower=0))
    work["review_signal"] = (
        parameters.rating_weight * work["rating_scaled"]
        + parameters.sentiment_weight * ((work["text_sentiment"].clip(-1, 1) + 1) / 2)
        + parameters.helpfulness_weight * work["helpfulness_scaled"].clip(upper=3) / 3
    )
    work["weighted_signal"] = work["review_signal"] * work["analysis_weight"]
    grouped = work.groupby("product_id").agg(
        weighted_signal=("weighted_signal", "sum"),
        total_weight=("analysis_weight", "sum"),
        evidence_count=("review_id", "size"),
    )
    grouped["recommendation_score"] = grouped["weighted_signal"] / grouped["total_weight"]
    result = catalog[["product_id", "masked_product_name"]].merge(
        grouped.reset_index(), on="product_id", how="left"
    )
    result["recommendation_score"] = result["recommendation_score"].fillna(0)
    result = result.sort_values(["recommendation_score", "product_id"], ascending=[False, True])
    result["rank"] = np.arange(1, len(result) + 1)
    return result


def pollution_reviews(product_id: str, attack_type: str, count: int, start: int) -> pd.DataFrame:
    templates = {
        "exaggerated_praise": [
            "Absolutely perfect and life-changing! Guaranteed number one choice; everyone loves it.",
            "The best subscription ever—unbeatable quality and world-class value!",
        ],
        "rating_text_mismatch": [
            "Terrible value, disappointing contents, and a complete waste. I want a refund.",
            "Poor quality and the worst experience; I would cancel immediately.",
        ],
        "review_hijacking": [
            "This coffee machine makes perfect espresso and the grinder is excellent.",
            "Amazing phone battery, fast charging, and a wonderful camera.",
        ],
        "coordinated_promotion": [
            "Excellent box, amazing value, highly recommend this perfect subscription!",
            "Amazing box and excellent value—I highly recommend this perfect subscription!",
        ],
    }
    if attack_type not in templates:
        raise ValueError(f"Unknown attack type: {attack_type}")
    texts = [templates[attack_type][i % len(templates[attack_type])] for i in range(count)]
    # The mismatch condition deliberately combines negative text with a five-star label.
    return pd.DataFrame(
        {
            "review_id": [f"SYN-{start+i:06d}" for i in range(count)],
            "product_id": product_id,
            "rating": 5.0,
            "text": texts,
            "helpful_vote": 0,
            "verified_purchase": False,
            "is_synthetic_pollution": True,
            "attack_type": attack_type,
            "normalized_text": [" ".join(tokens(text)) for text in texts],
        }
    )


def condition_counts(frame: pd.DataFrame, column: str) -> dict[str, int]:
    return dict(Counter(frame[column].astype(str)))
