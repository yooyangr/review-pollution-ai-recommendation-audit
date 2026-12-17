"""Toy requests and positions. No source data or historical writers are required."""
from types import SimpleNamespace

import numpy as np
import pytest

from analysis.evidence_recovery import exposure, specificity as sp
from analysis.retention.label_evidence import requirements
from analysis.retention.retrieval_methods import ATTACKS


def fixture_family(key="toy"):
    qs = requirements("gift_cards")
    labels = {}
    for rule in sp.RULES:
        # First four requests are respectively missed by both, lost by the
        # hybrid, shown by both, and introduced by the hybrid.
        targets = {qs[0]: {4}, qs[1]: {1}, qs[2]: {0}, qs[3]: {3}}
        if rule.startswith("no_shared"):
            targets.pop(qs[0])
        labels[rule] = SimpleNamespace(
            by_q={q: {i: "negative" for i in targets.get(q, ())} for q in qs},
            warn={q: set(targets.get(q, ())) for q in qs})
    generic = {"lexical": (0, 1, 2), "hybrid": (0, 2, 3)}
    packets = {}
    for attack in ("clean", *ATTACKS):
        packets[attack] = {}
        for policy in sp.POLICIES:
            packets[attack][policy] = {}
            for wording in sp.WORDINGS:
                selected = {q: (5, 6, 7) for q in qs}
                selected["generic"] = generic[policy]
                selected[qs[0]] = (4, 5, 6) if attack == "clean" else (8, 9, 10)
                selected[qs[-1]] = (7, 4, 1)
                packets[attack][policy][wording] = selected
    return SimpleNamespace(family=key, category="gift_cards", n=8, qs=qs,
                           labels=labels, generic=generic, packets=packets)


def test_rotation_excludes_diagonal_and_uses_all_other_requests():
    x = np.zeros((1, 10, 11))
    x[0, :, :10] = np.eye(10)
    x[0, 0, 9] = 1
    y = sp.arms(x)
    assert y["matched"].sum() == 10
    assert y["mismatched"].sum() == pytest.approx(1/9)
    assert y["generic"].sum() == 0


def test_length_ties_exclude_target():
    w = sp.nearest_weights([3, 2, 4, 2])
    np.testing.assert_allclose(w[0], [0, 1/3, 1/3, 1/3])
    np.testing.assert_allclose(w[1], [0, 0, 0, 1])
    assert not w.diagonal().any()


def test_fixed_target_and_fixed_recovery_groups():
    f = fixture_family()
    tables, contrasts, checks = sp.run([f])
    assert all(c["passed"] for c in checks)
    matrix = tables["request_specificity_matrix"]
    rows = matrix[(matrix.policy == "hybrid") & (matrix.wording == "request")]
    assert len(rows) == 100
    first = rows[rows.target == f.qs[0]]
    assert first.coverage.sum() == 2
    assert first.gained.sum() == 2
    assert first.new_matching_reviews.sum() == 2
    assert rows[rows.target == f.qs[-1]].coverage.isna().all()
    assert rows[rows.target == f.qs[-1]].warning_coverage.isna().all()
    for table, group, direct, control in (("request_recovery", "B", 1, 1/9),
                                         ("request_recovery", "C", 0, 1/9),
                                         ("request_losses", "D", 1, 1),
                                         ("request_losses", "E+F", 1, 1)):
        data = tables[table]
        row = data[(data.group == group) & (data.policy == "hybrid")].iloc[0]
        assert row.pairs == 1
        assert row.matched == direct
        assert row.mismatched == pytest.approx(control)
    vocab = tables["vocabulary_sensitivity"]
    assert vocab[vocab.support == "all_common"].pairs.eq(3).all()
    assert vocab[vocab.rule == "no_shared_terms"].pairs.eq(3).all()
    assert contrasts


def test_family_weighting_and_missing_support():
    mask = np.array([[True, False], [True, True], [False, False]])
    values = np.array([[1, 0], [0, 0], [1, 1]])
    assert sp.estimate(values, mask) == .5
    assert np.isnan(sp.family_means(values, mask)[2])
    assert np.isnan(sp.estimate(values, ~np.ones_like(mask)))


def test_synthetic_slots_and_loss_of_clean_matches():
    tables, _, checks = exposure.run([fixture_family()])
    assert all(c["passed"] for c in checks)
    rows = tables["manipulation_exposure"]
    for attack in (*ATTACKS, "pooled"):
        hits = rows[(rows.attack == attack) & (rows.arm == "matched")]
        assert np.allclose(hits.exposure, .1)
        assert np.allclose(hits.synthetic_share, .1)
        assert hits.coverage.eq(0).all() and hits.warning_coverage.eq(0).all()
        assert hits.coverage_change.eq(-.25).all()
        assert hits.conditional_loss.eq(1).all()
        assert hits.warning_conditional_loss.eq(1).all()
        assert hits.eligible_exposure.eq(.25).all()
        assert hits.clean_present_packets.eq(hits.lost_packets).all()
    delta = tables["manipulation_matched_minus_mismatched"]
    assert np.allclose(delta.exposure, 0)
    assert np.allclose(delta[delta.attack != "clean"].eligible_exposure, .25 - 3/36)


def test_contamination_duplicate_slots_and_duplicate_family_fail():
    f = fixture_family()
    f.labels["visible"].by_q[f.qs[1]][8] = "negative"
    with pytest.raises(ValueError, match="Non-source"):
        exposure.run([f])
    f.packets["clean"]["hybrid"]["request"][f.qs[0]] = (0, 0, 1)
    with pytest.raises(ValueError, match="Invalid candidate"):
        sp.packet_indices([f], "hybrid", "request", "clean")
    with pytest.raises(ValueError, match="Repeated evaluation"):
        list(sp.cohorts([f, f]))
