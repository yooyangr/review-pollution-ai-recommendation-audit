import pandas as pd

from analysis.core import exaggeration_score, lexical_similarity, pollution_reviews, sentiment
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
