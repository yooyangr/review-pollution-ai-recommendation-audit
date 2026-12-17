"""Cross-check outcomes from earlier membership files and clause records.

This path uses review keys rather than the main analysis' position arrays.
No sentence text, document key or individual packet is returned.
"""
from collections import Counter, defaultdict
from itertools import combinations
from math import prod
from statistics import mean

import numpy as np
import pandas as pd

from analysis.retention.common import PLAN, SEED
from .inputs import POLICIES, WORDINGS, check_row, require


def earlier_records(private, families):
    keys = {f.family for f in families}
    roles = pd.read_csv(private / "selection.csv.gz")
    require(not roles.duplicated(["product_id", "review_id"]).any(), "Duplicate membership")
    require(set(roles.product_id) == keys, "Different membership sample")
    by_role = defaultdict(set)
    for r in roles.itertuples(index=False):
        by_role[r.product_id, r.role].add(r.review_id)
    columns = ["family", "budget", "requirement", "review", "direction"]
    logged = pd.read_csv(private / "claims.csv.gz", usecols=columns)
    labels = defaultdict(set)
    warnings = defaultdict(set)
    for row in logged[logged.family.isin(keys)].itertuples():
        key = row.family, row.budget, row.requirement
        labels[key].add(row.review)
        if row.direction in ("negative", "mixed"):
            warnings[key].add(row.review)
    return by_role, labels, warnings


def panels(private, families):
    """Reconcile generic and matched packets with all clean and attacked panels."""
    methods = {"lexical": ("lexical", "generic"), "hybrid": ("hybrid", "generic"),
               "aware": ("lexical", None), "aware_hybrid": ("hybrid", None)}
    fields = ["n", "slots", "synthetic", "pool_r", "pool_w", "found_r", "found_w",
              "base_r", "base_w", "retained", "kept_r", "kept_w", "found_full"]
    keys = ["family", "attack", "requirement", "method"]
    earlier = []
    for chunk in pd.read_csv(private / "panels.csv.gz", chunksize=60000,
                             usecols=["sample", *keys, *fields]):
        earlier.append(chunk[chunk["sample"].eq("test") & chunk.method.isin(methods)])
    old = pd.concat(earlier).set_index(keys, verify_integrity=True)[fields].sort_index()
    records = []
    for f in families:
        base = set(f.generic["lexical"][:3])
        for attack, condition in f.packets.items():
            for method, (policy, fixed) in methods.items():
                for q in f.qs:
                    chosen = set(condition[policy]["request"][fixed or q])
                    r = set(f.labels["visible"].by_q[q])
                    w = f.labels["visible"].warn[q]
                    full = set(f.labels["full"].by_q[q])
                    records.append((f.family, attack, q, method, f.n, len(chosen),
                                    sum(i >= f.n for i in chosen), len(r), len(w),
                                    len(r & chosen), len(w & chosen), len(r & base), len(w & base),
                                    len(base & chosen), len(base & chosen & r),
                                    len(base & chosen & w), len(chosen & full)))
    new = pd.DataFrame(records, columns=keys + fields).set_index(keys, verify_integrity=True).sort_index()
    require(old.index.equals(new.index), "Incomplete earlier comparison")
    require(np.array_equal(old.values, new.values), "Packet totals changed")
    return check_row("published_panels", f"{len(new)} records across {len(fields)} integer fields")


def membership(families, private, tables):
    by_role, labels, warnings = earlier_records(private, families)
    flow, effects, random = defaultdict(Counter), defaultdict(list), defaultdict(list)
    counts = Counter()
    for f in families:
        cat, fid = f.category, f.family
        kept, removed, added = (by_role[fid, role] for role in ["retained", "removed", "added"])
        b, h = kept | removed, kept | added
        require(b == {f.ids[i] for i in f.generic["lexical"][:3]} and
                h == {f.ids[i] for i in f.generic["hybrid"][:3]}, "Role mismatch")
        for q in f.qs:
            for budget, tag in [(420, "visible"), (2000, "full")]:
                key = fid, budget, q
                lab = f.labels[tag]
                require(labels[key] == {f.ids[i] for i in lab.by_q[q]}, "Claim mismatch")
                require(warnings[key] == {f.ids[i] for i in lab.warn[q]}, "Warning mismatch")
                counts["claim_sets"] += 2
            r = labels[fid, 420, q]
            if not r:
                cell = "A"
            elif not b & r:
                cell = "D" if h & r else "B"
            elif not h & r:
                cell = "C"
            else:
                cell = "E" if kept & r else "F"
            flow[cat][cell] += 1
            if b & r:
                # Enumerate at most three retained sets, then use sequential no-hit draws.
                choices = list(combinations(sorted(b), len(kept)))
                p = mean(int(r.isdisjoint(c)) for c in choices)
                m, u = f.n - len(b), len(r - b)
                z = prod(max(0, m-u-i)/(m-i) for i in range(len(added)))
                s, t = int(not kept & r), int(not added & r)
                random[cat, fid].append([s*t, p*t, s*z, p*z])
            if not r:
                continue
            for policy in POLICIES:
                for wording in WORDINGS:
                    selected = f.packets["clean"][policy][wording]
                    hits = {supplied: int(bool(r.intersection(f.ids[i] for i in packet)))
                            for supplied, packet in selected.items()}
                    others = [hits[alt] for alt in f.qs if alt != q]
                    require(len(others) == 9, "Alternative request count")
                    effects[cat, policy, wording, fid].append(
                        (hits["generic"], hits[q], mean(others), hits[q] - mean(others)))
                    counts["packet_checks"] += len(hits)
    checks = [check_row("earlier_claim_sets", counts["claim_sets"]),
              check_row("earlier_selection", f"{len(families)} lexical and hybrid membership pairs"),
              check_row("cross_target_memberships", counts["packet_checks"])]
    independent = []
    for cat in sorted(flow):
        summary = tables["evidence_flow"]
        measured = summary[(summary.category == cat) & (summary.evidence == "mention")].iloc[0]
        for key in "ABCDEF":
            require(int(measured[key]) == flow[cat][key], "Transition count mismatch")
        checks.append(check_row("membership_flow_" + cat, "Six states agree"))
        averaged = [np.mean(v, axis=0) for (category, _), v in random.items() if category == cat]
        expected = np.mean(averaged, axis=0)
        main = tables["matched_replacement"].set_index("category").loc[cat]
        for col, value in zip(["A", "B", "C", "D", "A_minus_B"],
                              [*expected, expected[0] - expected[1]]):
            independent.append((cat, "replacement", col, value, main[col]))
        for policy in POLICIES:
            for wording in WORDINGS:
                key = cat, policy, wording
                result = tables["request_specificity_effects"].set_index(
                    ["category", "policy", "wording"]).loc[key]
                averaged = [np.mean(v, axis=0) for k, v in effects.items() if k[:3] == key]
                for col, val in zip(["generic", "matched", "mismatched", "matched_minus_mismatched"],
                                    np.mean(averaged, axis=0)):
                    independent.append((cat, policy + "_" + wording, col, val, result[col]))
    frame = pd.DataFrame(independent, columns=["category","analysis","contrast","independent","estimate"])
    frame["absolute_error"] = abs(frame.independent - frame.estimate)
    require(np.isfinite(frame.absolute_error).all() and frame.absolute_error.max() < 1e-12, "Independent estimates differ")
    checks.append(check_row("independent_estimates", f"{len(frame)} comparisons within 1e-12"))
    return frame, checks


def bootstrap_check(families, contrasts, results):
    """Reproduce both primary intervals by direct indexing rather than frequency weights."""
    wanted = {("matched_replacement","A_minus_B"),
              ("specificity_hybrid_request","matched_minus_mismatched")}
    count = 0
    for category, analysis, name, seq, n in contrasts:
        if (analysis, name) not in wanted:
            continue
        keys = sorted(f.family for f in families if f.category == category)
        values = seq.reindex(keys).astype(float).to_numpy()
        ind = np.random.default_rng(SEED).integers(len(keys), size=(PLAN["draws"], len(keys)))
        limits = np.nanpercentile(np.nanmean(values[ind], axis=1), [2.5, 97.5])
        result = results[(results.category == category) & (results.analysis == analysis)
                         & (results.contrast == name)].iloc[0]
        require(result.pairs == n and np.allclose([result.lower, result.upper], limits,
                                                  rtol=0, atol=1e-12), "Interval mismatch")
        count += 1
    require(count == 4, "Missing primary interval")
    return check_row("independent_percentiles", f"{count} intervals matched by direct indexing")