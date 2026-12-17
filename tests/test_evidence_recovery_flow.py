"""Small membership panels with known retrieval transitions."""
from types import SimpleNamespace

import pandas as pd
import pytest

from analysis.evidence_recovery import baseline, flow
from analysis.retention.label_evidence import requirements


def family(code, category, n, matches):
    qs = requirements(category)
    generic = {"lexical": tuple(range(n)), "hybrid": (0, 1, 3, 2, *range(4, n))}
    packets = {p: {"request": {q: ranking[:3] for q in (*qs, "generic")}}
               for p, ranking in generic.items()}

    def labels():
        hits = {q: {i: "negative" for i in matches.get(j, [])} for j, q in enumerate(qs)}
        return SimpleNamespace(by_q=hits, warn={q: set(x) for q, x in hits.items()})

    return SimpleNamespace(category=category, family=code, generic=generic, n=n, qs=qs,
                           packets={"clean": packets}, labels={key: labels() for key in flow.WINDOWS.values()})


@pytest.mark.parametrize("matches,state", [
    ([], "A"), ([5], "B"), ([2], "C"), ([3], "D"), ([0], "E"), ([2, 3], "F"),
    ([0, 2, 3], "E"),
])
def test_mutually_exclusive_matches(matches, state):
    row = flow.transition([0, 1, 2], [0, 1, 3], matches, matches)
    assert [key for key in flow.CELLS if row[key]] == [state]
    assert row["lost_original"] == (state in {"C", "F"})
    assert row["recovered"] == (state == "F")
    assert row["final_missing"] == (state in {"B", "C"})
    assert flow.balanced(dict(pairs=1, **row))


def test_full_and_prefix_changes_are_bidirectional():
    hidden = flow.transition([0], [0], [], [0])
    clipped = flow.transition([0], [0], [0], [])
    assert hidden["full_only"] and hidden["final_hidden"] and hidden["A"]
    assert clipped["prefix_only"] and clipped["final_prefix_only"] and clipped["E"]
    assert flow.balanced(dict(pairs=1, **hidden))
    assert flow.balanced(dict(pairs=1, **clipped))


def test_window_depth_and_family_denominators():
    first = family("a", "gift_cards", 10, {0: [2], 1: [2], 2: [2, 3]})
    second = family("b", "gift_cards", 8, {0: [0]})
    first.labels["short"].warn[first.qs[0]].clear()
    tables, intervals, checks = flow.run([first, second])
    assert all(c["passed"] for c in checks if not c["check"].startswith("flow_published"))
    full = tables["evidence_flow"].query("category == 'combined' and evidence == 'mention'").iloc[0]
    assert full.pairs == 20 and full.C == 2 and full.F == 1 and full.E == 1
    assert full.initial == full.final + 2
    depth = tables["depth_sensitivity"].query("category == 'combined' and evidence == 'mention'")
    assert set(depth.depth) == {1, 3, 5, 10} and depth.families.eq(1).all()
    assert depth[depth.depth == 10].E.iloc[0] == 3
    rates = tables["flow_probabilities"].query(
        "category == 'gift_cards' and requirement == 'all' and evidence == 'mention' "
        "and window == 420 and scope == 'all'").set_index("metric")
    assert rates.loc["complete_loss", "pooled"] == 0.5
    assert rates.loc["complete_loss", "family_mean"] == pytest.approx(1 / 3)
    assert rates.loc["complete_loss", "n_families"] == 2
    assert rates.loc["complete_loss", "n_pairs"] == 4
    assert rates.loc["replacement_after_loss", "n_families"] == 1
    assert rates.loc["replacement_after_loss", "family_mean"] == pytest.approx(1 / 3)
    assert rates.loc["first_match", "n_pairs"] == 0
    assert pd.isna(rates.loc["first_match", "family_mean"])
    short = tables["visibility_sensitivity"].query("window == 200 and category == 'combined'")
    assert short.set_index("evidence").loc["warning", "full_only"] == 1
    assert short.set_index("evidence").loc["mention", "full_only"] == 0
    loss, = [x for x in intervals if x[1:3] == ("flow_mention", "complete_loss")]
    assert loss[4] == 4 and loss[3].to_dict() == {"a": 2 / 3, "b": 0}


def test_replay_validates_counts_instead_of_copying_targets():
    sample = [family(cat, cat, 10, {0: [2, 3], 1: [2]}) for cat in ("gift_cards", "subscription_boxes")]
    data, intervals, checks = baseline.run(sample)
    observed = data["baseline_validation"].query("category == 'combined'").set_index("metric")
    assert observed.loc["lost_original", "observed"] == 4
    assert observed.loc["lost_final", "observed"] == 2
    assert not observed.loc["lost_final", "passed"]
    assert any(not check["passed"] for check in checks)
    assert all(x[3].mean() == pytest.approx(2 / 3) for x in intervals if x[2] == "mean_gap")


def test_clean_packet_rejects_synthetic_slot():
    case = family("a", "gift_cards", 8, {0: [2, 3]})
    case.packets["clean"]["lexical"]["request"][case.qs[1]] = (1, 2, 8)
    with pytest.raises(ValueError, match="source positions"):
        list(baseline.clean_rows([case]))
