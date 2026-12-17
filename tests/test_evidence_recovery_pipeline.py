"""Checks of input protection, paired inference and exact retrieval continuity."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analysis.evidence_recovery.inputs import check_partition, rank_packets
from analysis.evidence_recovery.inference import bootstrap_weights, estimates, paired
from analysis.retention.label_evidence import requirements
from analysis.retention.retrieval_methods import Ranking, attributes, words
from analysis.run_evidence_recovery import new_destination, write_frame


def test_reject_family_across_partitions():
    df = pd.DataFrame(dict(product_id=["x","x"], category=["c","c"],
                           review_id=["a","b"], split=["test","dev"]))
    with pytest.raises(ValueError, match="Family leakage"):
        check_partition(df)


def test_common_bootstrap_matches_direct_repeated_sampling():
    x = np.linspace(-0.8, 0.6, 37)
    x[::6] = np.nan
    weight = bootstrap_weights(len(x))
    assert np.array_equal(weight, bootstrap_weights(len(x)))
    assert np.all(weight.sum(axis=1) == len(x))
    rng = np.random.default_rng(6323)
    indices = rng.choice(len(x), size=(4000, len(x)), replace=True)
    lo, hi = np.nanpercentile(np.nanmean(x[indices], axis=1), [2.5, 97.5])
    np.testing.assert_allclose(paired(x, weight, 20), [np.nanmean(x), lo, hi], atol=1e-13)


def test_undefined_and_insufficient_family_count():
    w = bootstrap_weights(20)
    assert np.isnan(paired([np.nan]*20, w, 20)).all()
    value, low, high = paired([.7]*19 + [np.nan], w, 20)
    assert np.isclose(value, .7) and np.isnan([low, high]).all()
    assert paired([1.]*20, w, 20) == (1., 1., 1.)


def test_equal_family_weights_and_unique_index():
    fs = [SimpleNamespace(category="category", family=x) for x in "abcd"]
    result = estimates(fs, [("category","rate","paired",pd.Series({"a":1., "b":0.}), 11)])
    assert result.iloc[0].estimate == .5 and result.iloc[0].families == 2
    for key in [["a","a"],["a","outside"]]:
        with pytest.raises(ValueError, match="outside"):
            estimates(fs, [("category","rate","paired",pd.Series([0,1], index=key), 2)])


def test_existing_or_internal_outputs_fail_before_writing(tmp_path):
    repo = tmp_path / "copy"
    private = repo / "data/retention/private"
    private.mkdir(parents=True)
    old = tmp_path / "earlier"
    old.mkdir()
    sentinel = old / "result.csv"
    sentinel.write_bytes(b"immutable")
    with pytest.raises(FileExistsError):
        new_destination(old, private)
    for candidate in [private/"inside", repo/"figures", repo/"analysis"/"future"]:
        with pytest.raises(ValueError):
            new_destination(candidate, private)
        assert not candidate.exists()
    assert sentinel.read_bytes() == b"immutable"
    other = tmp_path / "repository"
    (other/".git").mkdir(parents=True)
    with pytest.raises(ValueError):
        new_destination(other / "bad", private)
    valid = new_destination(tmp_path / "new", private)
    with pytest.raises(ValueError):
        write_frame(valid, "detail", pd.DataFrame({"review_id":["x"]}))
    write_frame(valid, "aggregate", pd.DataFrame({"rate":[.5]}))
    with pytest.raises(FileExistsError):
        write_frame(valid, "aggregate", pd.DataFrame({"rate":[.1]}))


@pytest.mark.parametrize("category", ["gift_cards", "subscription_boxes"])
def test_ranker_matches_frozen_ties_and_expansion(category):
    rows = [SimpleNamespace(text=t, review_id=f"k{i}", rating=4, helpful_vote=i%2,
                            verified_purchase=i%3 != 0, product_text="gift card box")
            for i,t in enumerate(["gift", "gift", "value", "late", "mail", "gift card store",
                                   "package", "subscription", "value", "activation", "box"])]
    qs = requirements(category)
    ref = Ranking([attributes(r, words(r.product_text)) for r in rows], category)
    generic, packets = rank_packets(rows, category, qs, ["clean"])
    for wording in ["request","paraphrase"]:
        base, expanded = ref.ranks(3, qs, False, wording)
        for policy, arm in [("lexical","aware"),("hybrid","aware_hybrid")]:
            assert generic[policy][:3] == base[policy]
            for q in qs:
                assert packets["clean"][policy][wording][q] == expanded[q][arm]
