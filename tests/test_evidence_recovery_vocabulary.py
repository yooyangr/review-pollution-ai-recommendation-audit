"""Toy checks for the four target-specific, clause-level measurement rules."""

from types import SimpleNamespace

import pandas as pd
import pytest

from analysis.evidence_recovery import vocabulary as vocab
from analysis.retention.additional_checks import topic_check
from analysis.retention.evaluate_retention import Labels
from analysis.retention.label_evidence import requirements
from analysis.retention.retrieval_methods import request_words


CATEGORY = "gift_cards"


def family_fixture(texts):
    frame = pd.DataFrame(dict(
        review_id=[f"item-{i}" for i in range(len(texts))],
        product_id="example", category=CATEGORY, text=texts, split="test",
    ))
    rows = list(frame.itertuples(index=False))
    frozen = {
        "visible": Labels(rows, CATEGORY),
        "no_shared_terms": Labels(rows, CATEGORY, disjoint=True),
        "no_shared_terms_except_stems": topic_check(rows, CATEGORY),
    }
    family = SimpleNamespace(family="example", category=CATEGORY, qs=requirements(CATEGORY),
                             ids=tuple(frame.review_id), n=len(frame), labels=frozen)
    return frame, family


def terms(exempt=False):
    return {q: vocab.exclusions(q, exempt) for q in requirements(CATEGORY)}


def test_original_and_paraphrase_words_remove_generic_query_and_stopwords():
    rule = vocab.exclusions("online")
    assert rule["primary"] == set()
    assert rule["original"] == {"i", "need", "can", "use", "online"}
    assert rule["paraphrase"] == {"can", "i", "redeem", "website"}
    assert rule["joint"] == rule["original"] | rule["paraphrase"]
    assert "value" not in vocab.exclusions("value")["original"]


def test_diagnostic_exempts_exactly_three_stems():
    for category in ("subscription_boxes", "gift_cards"):
        for q in requirements(category):
            rules = vocab.exclusions(q, exempt=True)
            for name, field in (("original", "request"), ("paraphrase", "paraphrase")):
                assert rules[name] == request_words(q, field) - {"i", "need", "want"}
            assert rules["joint"] == rules["original"] | rules["paraphrase"]
    assert "can" in vocab.exclusions("online", True)["joint"]


def test_joint_excludes_each_occurrence_before_collapsing_review_labels():
    # Each single exclusion leaves a different clause of this same review.
    labels, positions = vocab.relabel(["Activation failed. Loaded quickly."], CATEGORY, terms())
    assert labels["primary"].by_q["activation"] == {0: "mixed"}
    assert labels["original"].by_q["activation"] == {0: "positive"}
    assert labels["paraphrase"].by_q["activation"] == {0: "negative"}
    assert labels["joint"].by_q["activation"] == {}
    assert labels["primary"].warn["activation"] == {0}
    assert labels["original"].warn["activation"] == set()
    assert positions["joint"]["activation"] == set()
    assert positions["original"]["activation"] == {(0, 1)}


def test_unrelated_clause_and_visibility_boundary():
    reviews = ["Activation was discussed, but the card was inactive.",
               "x" * 420 + " Activation failed."]
    labels, _ = vocab.relabel(reviews, CATEGORY, terms())
    for rule in vocab.CONDITIONS:
        assert labels[rule].by_q["activation"] == {0: "negative"}


def test_empty_vocabulary_and_repeated_clauses():
    blank = {q: {name: set() for name in vocab.CONDITIONS} for q in requirements(CATEGORY)}
    labels, positions = vocab.relabel(["Activation failed. Activation failed."], CATEGORY, blank)
    for name in vocab.CONDITIONS:
        assert len(positions[name]["activation"]) == 2
        assert labels[name].by_q["activation"] == {0: "negative"}


def test_one_clause_can_lose_just_one_target_match():
    labels, _ = vocab.relabel(["Email activation failed."], CATEGORY, terms())
    assert labels["primary"].warn["electronic"] == {0}
    assert labels["original"].warn["electronic"] == set()
    # A term from the electronic-delivery request cannot by itself exclude a timing match.
    labels, _ = vocab.relabel(["Email arrived late."], CATEGORY, terms())
    assert not labels["original"].by_q["electronic"]
    assert labels["original"].warn["timing"] == {0}


@pytest.mark.parametrize("exempt", [False, True])
def test_aggregate_counts_and_reproducibility(exempt):
    frame, family = family_fixture(["Activation failed. Loaded quickly.", "Email arrived late."])
    labels, counts, dictionary = vocab.build(frame, [family], exempt)
    original = labels[family.family]["original"]
    prior = "no_shared_terms_except_stems" if exempt else "no_shared_terms"
    assert original.by_q == family.labels[prior].by_q
    assert original.warn == family.labels[prior].warn
    rule = counts[counts.support.eq("rule")].set_index(["requirement", "condition"])
    row = rule.loc[("all", "primary")]
    assert row.source_reviews == row.matching_reviews == 2
    assert row.matching_records == 3
    assert row.matching_clauses == 4 and row.distinct_clauses == 3
    joint = rule.loc[("all", "joint")]
    assert joint.pairs == 1 and joint.pairs_removed == 2
    assert joint.matching_reviews_removed == 1
    assert joint.matching_clauses_removed_share == 0.75
    assert pd.isna(rule.loc[("online", "joint")].pairs_removed_share)
    assert not {"text", "span", "product_id", "review_id"} & set(counts.columns)
    # Retrieval data never enter label construction or the denominators.
    family.packets = {"toy": [1, 0]}
    again, second_counts, second_dict = vocab.build(frame, [family], exempt)
    pd.testing.assert_frame_equal(counts, second_counts)
    pd.testing.assert_frame_equal(dictionary, second_dict)
    for name in vocab.CONDITIONS:
        assert labels[family.family][name].by_q == again[family.family][name].by_q


def test_common_support_is_not_a_review_level_intersection():
    frame, family = family_fixture(["Activation failed. Loaded quickly.", "The card was inactive."])
    _, counts, _ = vocab.build(frame, [family], False)
    common = counts[(counts.support == "all_common") & (counts.requirement == "activation")]
    assert common.pairs.eq(1).all() and common.families.eq(1).all()
    joint = common[common.condition.eq("joint")].iloc[0]
    assert joint.matching_reviews == 1 and joint.same_primary_matching_reviews == 2
    assert joint.matching_clauses == 1 and joint.same_primary_matching_clauses == 3


def test_source_positions_and_evaluation_partition_are_protected():
    frame, family = family_fixture(["Activation failed.", "Loaded quickly."])
    with pytest.raises(ValueError, match="positions"):
        vocab.build(frame.iloc[::-1], [family], False)
    with pytest.raises(ValueError, match="development"):
        vocab.build(frame.assign(split="dev"), [family], False)
    with pytest.raises(ValueError, match="unique"):
        vocab.build(frame, [family, family], False)
