"""Mathematical checks using artificial review positions only."""

from itertools import combinations, product
from types import SimpleNamespace

import numpy as np
import pytest

from analysis.evidence_recovery import replacement as rp


def packet(r):
    return rp.Packet(8, frozenset(range(3)), frozenset(range(3 - r, 6 - r)))


def toy(name, labels, final=(0, 1, 3)):
    warnings = {q: {j for j, v in m.items() if v in {"mixed", "negative"}}
                for q, m in labels.items()}
    visible = SimpleNamespace(by_q=labels, warn=warnings)
    return SimpleNamespace(
        category="subscription_boxes", family=name, n=8, qs=tuple(labels), avg_length=150,
        labels={"visible": visible}, generic={"lexical": (0, 1, 2), "hybrid": final},
    )


def test_hypergeometric_edges():
    assert rp.no_hit(0, 0, 0) == 1
    assert rp.no_hit(5, 5, 0) == 1
    assert rp.no_hit(3, 2, 2) == 0
    assert rp.no_hit(3, 1, 2) == pytest.approx(1 / 3)
    with pytest.raises(ValueError):
        rp.no_hit(3, 4, 1)
    with pytest.raises(ValueError):
        rp.no_hit(2, 1, 3)


@pytest.mark.parametrize("r", range(4))
def test_all_small_pool_match_configurations(r):
    p = packet(r)
    for flags in product([False, True], repeat=8):
        matches = {i for i, flag in enumerate(flags) if flag}
        keep, add, loss = rp.absence(p, matches)
        np.testing.assert_allclose(loss, rp.enumerate_loss(p, matches), atol=1e-14)
        if r == 3:
            np.testing.assert_array_equal(loss, np.repeat(not bool(matches & p.base), 4))
        if r == 0:
            np.testing.assert_array_equal(keep, np.ones(4))
            np.testing.assert_array_equal(loss, add)


def test_distinct_review_and_matching_need():
    p = rp.Packet(8, frozenset({0, 1, 2}), frozenset({0, 1, 3}))
    left, right, loss = rp.absence(p, {2, 3})
    np.testing.assert_allclose(left, [1, 1 / 3, 1, 1 / 3])
    np.testing.assert_allclose(right, [0, 0, 4 / 5, 4 / 5])
    np.testing.assert_allclose(loss, [0, 0, 4 / 5, 4 / 15])
    assert rp.absence(p, {2})[2][0] == 1
    assert rp.absence(p, {0, 2})[2][0] == 0
    assert rp.absence(p, {0, 2})[2][1] == 0


@pytest.mark.parametrize("r", range(4))
def test_shared_selection_and_reproducibility(r):
    p = packet(r)
    first = rp.shared_draws(p, "sample", "family")
    second = rp.shared_draws(p, "sample", "family")
    for x, y in zip(first, second):
        np.testing.assert_array_equal(x, y)
    keep, add = first
    assert keep.shape == (20_000, r)
    assert add.shape == (20_000, 3 - r)
    assert (keep < 3).all() and (add >= 3).all()
    assert (np.diff(np.sort(np.column_stack(first), axis=1), axis=1) > 0).all()
    for matches in ({2}, {0, 3, 4}, {1, 2, 5, 6}, set()):
        left, right, loss = rp.absence(p, matches)
        np.testing.assert_allclose(rp.simulate(p, first, matches), [left[1], right[2], *loss[1:]],
                                   atol=rp.TOLERANCE, rtol=0)


@pytest.mark.parametrize("r", range(4))
def test_direction_change_probability(r):
    p = packet(r)
    labels = {0: "positive", 1: "mixed", 2: "negative", 3: "negative", 6: "neutral"}
    result = rp.direction_changes(p, labels)
    before = {labels[i] for i in p.base}
    packets = [(set(a) | set(b)) for a in combinations(range(3), r)
               for b in combinations(range(3, 8), 3 - r)]
    after = [{labels[i] for i in x if i in labels} for x in packets]
    assert result["changed"][3] == pytest.approx(np.mean([x != before for x in after]))
    assert result["changed_with_coverage"][3] == pytest.approx(
        np.mean([bool(x) and x != before for x in after])
    )


def test_initial_zero_excluded_and_family_weighting():
    f = toy("a", {"q1": {2: "mixed"}, "q2": {1: "positive"}, "q3": {3: "negative"}})
    g = toy("b", {"q1": {2: "negative"}, "q2": {}, "q3": {}})
    tables, contrasts, checks = rp.run([f, g])
    row = tables["matched_replacement"].iloc[0]
    assert row.pairs == 3 and row.families == 2
    assert row.pooled_losses_A == 2
    assert row.A == pytest.approx(0.75)
    assert row.A_minus_B == pytest.approx(0.75 - 1 / 3)
    assert row.A_minus_B_pp == pytest.approx((0.75 - 1 / 3) * 100)
    assert all(x["passed"] for x in checks)
    assert all(n == 3 and len(series) == 2 for _, _, _, series, n in contrasts)
    empty = tables["replacement_by_requirement"].query("requirement == 'q3'").iloc[0]
    assert empty.pairs == 0 and np.isnan(empty.A)
    warnings = tables["warning_recovery"].set_index("condition")
    assert warnings.loc["A", "pairs"] == 2
    assert warnings.loc["A", "available_pairs"] == 3


def test_recovery_and_conditional_denominator():
    family = toy("a", {"q": {2: "mixed", 3: "negative"}, "s": {2: "negative", 3: "mixed"}})
    tables, _, _ = rp.run([family])
    rec = tables["replacement_recovery"].set_index("condition").loc["A"]
    assert rec.original_loss == rec.recovered == rec.conditional_recovery == 1
    assert rec.coverage == 1 and rec.final_loss == 0
    distinct = tables["replacement_distinct_reviews"].query("condition == 'A'")
    assert distinct.baseline_reviews.eq(1).all() and distinct.final_reviews.eq(1).all()
    family.generic["hybrid"] = family.generic["lexical"]
    tables, _, _ = rp.run([family])
    assert tables["replacement_recovery"].conditional_recovery.isna().all()
    assert tables["warning_recovery"].pooled_conditional_recovery.isna().all()


def test_no_source_mentions_and_duplicate_families():
    f = toy("empty", {"q": {}})
    tables, contrasts, _ = rp.run([f])
    assert tables["matched_replacement"].A.isna().all()
    assert not contrasts
    with pytest.raises(ValueError, match="Repeated family"):
        rp.run([f, f])


def test_subgroup_counts_reviews_once():
    family = toy("trial", {"q1": {2: "positive", 3: "neutral"}, "q2": {2: "negative"}})
    family.category = "gift_cards"
    p = rp.Packet(8, frozenset(range(3)), frozenset((0, 1, 3)))
    visible = family.labels["visible"]
    row = rp.family_rows(family, p, visible.by_q, visible.warn)[-1]
    assert row["status"] == "none"
    assert row["distinct_original"] == row["distinct_restoring_reviews"] == 1
    assert row["original_loss"] == 2 and row["recovered"] == row["final_loss"] == 1
