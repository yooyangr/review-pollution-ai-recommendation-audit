import pandas as pd

from analysis.core import exaggeration_score, lexical_similarity, pollution_reviews, sentiment
from analysis.run_local_model import parse_json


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
