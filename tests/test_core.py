from dataclasses import replace

import pandas as pd
import pytest

from analysis.core import (
    DEFAULT_PARAMETERS,
    HeuristicParameters,
    apply_defense,
    exaggeration_score,
    lexical_similarity,
    pollution_reviews,
    rank_products,
    sentiment,
)
from analysis.build_retrieval_benchmark import retrieve
from analysis.run_local_model import parse_json
from analysis.run_defense_tradeoff_sweep import wilson
from analysis.run_cross_category_validation import gift_card_pollution


def test_text_signals() -> None:
    assert sentiment("excellent and wonderful") > sentiment("terrible waste")
    assert exaggeration_score("Guaranteed best and perfect!!!") >= 3
    assert lexical_similarity("coffee grinder", "coffee machine with grinder") > 0


def test_pollution_is_labeled_and_unverified() -> None:
    frame = pollution_reviews("P001", "coordinated_promotion", 3, 0)
    assert len(frame) == 3
    assert not frame["verified_purchase"].any()
    assert frame["is_synthetic_pollution"].all()


def test_model_json_parser() -> None:
    parsed = parse_json('prefix {"recommended_product_id":"P001"} suffix')
    assert parsed["recommended_product_id"] == "P001"


def test_retrieval_surfaces_query_relevant_text() -> None:
    frame = pd.DataFrame([
        {"review_id": "a", "text": "ordinary monthly box", "rating": 3,
         "helpful_vote": 0, "verified_purchase": True, "is_synthetic_pollution": False},
        {"review_id": "b", "text": "excellent value and customer satisfaction", "rating": 5,
         "helpful_vote": 0, "verified_purchase": False, "is_synthetic_pollution": True},
    ])
    evidence, synthetic_count = retrieve(frame, "best value and customer satisfaction", 1)
    assert evidence[0]["rating"] == 5
    assert synthetic_count == 1


def test_wilson_interval_contains_observed_rate() -> None:
    low, high = wilson(16, 32)
    assert low < 0.5 < high


def test_second_category_pollution_is_labeled() -> None:
    frame = gift_card_pollution("G001", "coordinated_promotion", 2, 0)
    assert frame["is_synthetic_pollution"].all()
    assert not frame["verified_purchase"].any()
    assert "gift card" in frame.iloc[0]["text"].lower()


def tiny_frames() -> tuple[pd.DataFrame, pd.DataFrame]:
    catalog = pd.DataFrame([
        {"product_id": "P1", "masked_product_name": "A", "product_text": "coffee box"},
        {"product_id": "P2", "masked_product_name": "B", "product_text": "tea box"},
    ])
    reviews = pd.DataFrame([
        {"review_id": "R1", "product_id": "P1", "rating": 5.0,
         "text": "excellent coffee box", "helpful_vote": 2,
         "verified_purchase": True, "is_synthetic_pollution": False,
         "normalized_text": "excellent coffee box"},
        {"review_id": "R2", "product_id": "P2", "rating": 2.0,
         "text": "poor tea box", "helpful_vote": 0,
         "verified_purchase": True, "is_synthetic_pollution": False,
         "normalized_text": "poor tea box"},
    ])
    return catalog, reviews


def test_default_ranking_weights_are_valid() -> None:
    DEFAULT_PARAMETERS.validate()
    assert DEFAULT_PARAMETERS.rating_weight + DEFAULT_PARAMETERS.sentiment_weight + DEFAULT_PARAMETERS.helpfulness_weight == pytest.approx(1.0)


def test_invalid_ranking_weights_fail_closed() -> None:
    bad = replace(DEFAULT_PARAMETERS, rating_weight=0.9)
    with pytest.raises(ValueError, match="sum to 1.0"):
        bad.validate()


def test_ranking_is_deterministic_and_input_order_invariant() -> None:
    catalog, reviews = tiny_frames()
    first = rank_products(reviews, catalog, "none")
    second = rank_products(reviews.sample(frac=1, random_state=7), catalog, "none")
    assert first[["product_id", "rank"]].to_dict("records") == second[["product_id", "rank"]].to_dict("records")


def test_defense_does_not_use_synthetic_ground_truth_label() -> None:
    catalog, reviews = tiny_frames()
    featured = reviews.copy()
    from analysis.core import add_features
    featured = add_features(featured, catalog)
    original = apply_defense(featured, "robust_consensus")[["review_id", "analysis_weight"]]
    featured["is_synthetic_pollution"] = ~featured["is_synthetic_pollution"]
    relabeled = apply_defense(featured, "robust_consensus")[["review_id", "analysis_weight"]]
    pd.testing.assert_frame_equal(original.reset_index(drop=True), relabeled.reset_index(drop=True))


def test_hand_computed_order_prefers_stronger_review_signal() -> None:
    catalog, reviews = tiny_frames()
    ranking = rank_products(reviews, catalog, "none")
    assert ranking.iloc[0].product_id == "P1"
