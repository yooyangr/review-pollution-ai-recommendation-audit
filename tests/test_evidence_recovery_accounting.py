"""Independent checks of the relationship between review overlap and recovery."""
from itertools import combinations
from types import SimpleNamespace

import pandas as pd
import pytest

from analysis.evidence_recovery import accounting
from analysis.evidence_recovery.inputs import ATTACKS, POLICIES, WORDINGS


def family(key, hybrid, hits, requests):
    qs = tuple(range(10))
    generic = {"lexical": (0, 1, 2), "hybrid": hybrid}
    matched = {q: requests.get(q, hybrid) for q in qs}
    packets = {"clean": {"hybrid": {"request": {**matched, "generic": hybrid}}}}
    for attack in ATTACKS:
        packets[attack] = {p: {w: {q: (0, 1, 8) if q == 0 else (2, 3, 4) for q in qs}
                               for w in WORDINGS} for p in POLICIES}
    return SimpleNamespace(category="gift_cards", family=key, qs=qs, n=8, generic=generic,
                           ids=tuple(range(8)), packets=packets, labels={
                               "visible": SimpleNamespace(by_q={q: hits.get(q, set()) for q in qs})})


def test_one_original_match_and_incoming_rescue():
    before, after = {0, 1, 2}, {0, 1, 3}
    missing = accounting.compare(before, after, {2})
    assert missing["equal"] and missing["gap"] == missing["excess_loss"] == 2/3
    recovered = accounting.compare(before, after, {2, 3})
    assert recovered["gap"] == 2/3 and not recovered["equal"]
    assert recovered["restored"] == 1 and recovered["excess_loss"] == 0
    retained = accounting.compare(before, after, {0, 3})
    assert retained["incoming_hit"] and not retained["restored"] and not retained["equal"]


def test_multiple_matches_change_the_estimand():
    row = accounting.compare({0, 1, 2}, {0, 3, 4}, {0, 1})
    assert row["gap"] == -1/6 and row["excess_loss"] == -1/3
    assert row["equal"] == 0


def test_turnover_endpoints_always_have_zero_excess_loss():
    for k in range(1, 4):
        for selected in combinations(range(3), k):
            for packet in ({0, 1, 2}, {3, 4, 5}):
                row = accounting.compare({0, 1, 2}, packet, set(selected))
                assert row["equal"] and row["excess_loss"] == 0


def test_recovery_breakdown_weights_and_reproducibility():
    cases = [family("one", (0, 1, 3), {0: {2}, 1: {4}, 2: {3}},
                    {0: (2, 4, 5), 1: (2, 4, 5), 2: (0, 1, 2)}),
             family("two", (0, 1, 2), {0: {2}, 1: {5}, 2: {5}}, {})]
    data = accounting.run(cases)
    for key, frame in accounting.run(cases).items():
        pd.testing.assert_frame_equal(data[key], frame)
    r = data["retention_relationship"].set_index("stratum")
    assert r.loc["partial", "family_excess_loss"] == 2/3
    assert r.loc["all", "family_excess_loss"] == 1/3
    assert pd.isna(r.loc["full", "family_excess_loss"])
    assert sum(r.loc[["none", "partial", "full"], "excess_contribution"]) == 1/3
    by_status = data["request_accounting"].query("category == 'gift_cards'").set_index("stratum")
    assert by_status.loc["both_missed", "gained"] == by_status.loc["filter_loss", "gained"] == 1
    assert by_status.loc["hybrid_first", "lost"] == 1
    assert by_status.loc["omitted", "pooled_missed_by_both"] == 3/4
    assert by_status.loc["both_missed", "pooled_gained"] == 1/3
    assert by_status.loc["both_missed", "family_gained"] == 1/2
    assert data["accounting_intervals"].lower.isna().all()
    rotation = data["rotation_balance"]
    assert rotation.exposure_matched.eq(.1).all() and rotation.exposure_mismatched.eq(.1).all()
    assert rotation.synthetic_slots_alternatives.eq(18).all()


def test_contaminated_clean_packet_rejected():
    case = family("one", (0, 1, 2), {0: {2}}, {0: (0, 1, 8)})
    with pytest.raises(ValueError, match="source packet"):
        accounting.run([case])
