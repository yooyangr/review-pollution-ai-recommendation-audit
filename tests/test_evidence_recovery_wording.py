"""Tests for condition contrasts on fixed targets and common risk sets."""
import numpy as np
import pytest

from analysis.evidence_recovery import wording as w
from analysis.evidence_recovery.inference import bootstrap_weights
from analysis.run_wording_checks import execute


def test_design_covers_existing_requests_only():
    table = w.audited_pairs()
    assert len(table) == 20 and table.requirement.is_unique
    assert table.groupby("category").size().eq(10).all()
    assert list(w.RULES) == w.config("wording_design")["exclusions"]


def test_other_nine_before_target_filter():
    values = np.zeros((1, 10, 11), bool)
    values[0, 4, [4, 8, 7]] = True
    weights = w.sp.nearest_weights([3]*10)
    rates = w.scores(values, weights)
    assert rates[w.GAP][0, 4] == pytest.approx(7/9)
    assert rates["nearest"][0, 4] == pytest.approx(2/9)
    assert rates["generic"][0, 4] == 0


def test_common_support_is_intersection():
    masks = [np.array([[1, 1, 1, 1], [1, 1, 1, 1]], bool) for _ in w.RULES]
    for i, mask in enumerate(masks):
        mask[1, i] = False
    assert w.common(masks).tolist() == [[True]*4, [False]*4]


def test_family_means_precede_averaging_and_paired_subtraction():
    mask = np.array([[True, True], [False, True]])
    a = np.array([[1., 1.], [1., 0.]])
    b = np.array([[0., 1.], [0., 1.]])
    val = lambda x: {"matched": x, "mismatched": 0*x, "generic": x, "nearest": 0*x, w.GAP: x}
    r = w.comparison(val(a), val(b), mask, bootstrap_weights(2))
    assert (r["pairs"], r["families"], r["draws"]) == (3, 2, 0)
    assert r["before_matched"] == .5 and r["after_matched"] == .75
    assert r["before_generic"] == .5 and r["after_nearest"] == 0
    assert r[w.GAP] == .25 and np.isnan(r[w.GAP+"_upper"])


def test_percentiles_use_the_same_family_draws():
    a = np.arange(24)[:, None]/25
    b = a + .04
    val = lambda x: {"matched": x, "mismatched": 0*x, "generic": 0*x, "nearest": x, w.GAP: x}
    def trial():
        return w.comparison(val(a), val(b), a >= 0, bootstrap_weights(len(a)))
    one = trial()
    assert one == trial()
    assert one["draws"] == 4000
    assert one["before_nearest"] == one["before_matched"]
    np.testing.assert_allclose([one[w.GAP+x] for x in ("", "_lower", "_upper")], .04)


def test_no_eligible_cells():
    m = np.zeros((2, 3), bool)
    r = w.summarize(m, {"matched": np.ones(m.shape)}, bootstrap_weights(2))
    assert r["families"] == r["pairs"] == r["draws"] == 0
    assert np.isnan([r[x] for x in ("matched", "matched_lower", "matched_upper")]).all()


def test_changed_generic_status_changes_risk_set():
    m = np.array([[1, 1, 1]], bool)
    v = dict(generic=np.array([[1., 0., 1.]]), matched=np.array([[0., 1., 1.]]))
    a = w.populations(m, m, v, v)
    b = w.populations(m, m, dict(v, generic=np.array([[0., 0., 1.]])), v)
    assert a["loss"][1]["matched"].tolist() == [[1., 0., 0.]]
    assert (a["loss"][0] & b["loss"][0]).sum() == 1
    assert (a["recovery"][0] & b["recovery"][0]).sum() == 1


def test_original_directories_cannot_be_reused(tmp_path):
    before = tmp_path/"run"
    before.mkdir()
    old = before/"summary.csv"
    old.write_bytes(b"retain")
    with pytest.raises(FileExistsError):
        execute(tmp_path/"inputs", before)
    assert old.read_bytes() == b"retain"
    with pytest.raises(ValueError):
        execute(tmp_path/"inputs", w.REPO/"outputs")


def test_command_line_passes_the_private_directory(tmp_path, monkeypatch):
    from analysis import run_wording_checks as cli
    monkeypatch.setattr("sys.argv", ["checks", "--private-dir", str(tmp_path/"inputs"),
                                    "--output-dir", str(tmp_path), "--stage", "subgroups"])
    with pytest.raises(FileExistsError):
        cli.main()
