"""Replay the published clean comparisons from cached ranks and review-level labels."""
from pathlib import Path

import numpy as np
import pandas as pd

from analysis.retention.common import DESIGN
from analysis.retention.evaluate_retention import measures
from analysis.retention.label_evidence import requirements

REFERENCE = Path(__file__).resolve().parents[2] / "results" / "retention"


def clean_rows(families):
    """Use the generic lexical packet as the same reference for all four policies."""
    for f in families:
        clean = f.packets["clean"]
        reference = f.generic["lexical"][:3]
        visible, full = f.labels["visible"], f.labels["full"]
        for q in f.qs:
            for policy in ("lexical", "hybrid"):
                supplied = clean[policy]["request"]
                if tuple(supplied["generic"]) != tuple(f.generic[policy][:3]):
                    raise ValueError("Generic packet differs from the ranking used for depth checks")
                expanded = "aware" if policy == "lexical" else "aware_hybrid"
                for method, request in ((policy, "generic"), (expanded, q)):
                    packet = supplied[request]
                    selected = set(packet)
                    if len(packet) != 3 or len(selected) != 3 or min(selected) < 0 or max(selected) >= f.n:
                        raise ValueError("Invalid source positions in a clean comparison")
                    metrics = measures(reference, packet, f.n, visible.by_q[q], visible.warn[q])
                    matched = selected & full.by_q[q].keys()
                    metrics.update(found_full=len(matched),
                                   outside_window=len(matched - visible.by_q[q].keys()),
                                   warning_outside=len((selected & full.warn[q]) - visible.warn[q]))
                    yield dict(category=f.category, family=f.family, requirement=q,
                               method=method, **metrics)


def run(families):
    families = list(families)
    keys = [(f.category, f.family) for f in families]
    if len(set(keys)) != len(keys):
        raise ValueError("Repeated evaluation family")
    if any(f.n < 8 or len(f.qs) != 10 or set(f.qs) != set(requirements(f.category))
           for f in families):
        raise ValueError("Unexpected pool size or request set in baseline replay")

    rows = pd.DataFrame(clean_rows(families))
    samples = pd.read_csv(REFERENCE / "samples.csv").query("sample == 'test'").set_index("category")
    attrs = pd.read_csv(REFERENCE / "attributes.csv").query("sample == 'test'")
    gaps = pd.read_csv(REFERENCE / "gaps.csv").set_index(["category", "method"])

    def clean_table(name):
        table = pd.read_csv(REFERENCE / (name + ".csv"))
        return table[(table["sample"] == "test") & (table.condition == "clean")].set_index(
            ["category", "method"]).drop(columns=["sample", "condition"])

    policies, counts = clean_table("policies"), clean_table("pooled_counts")
    validation, contrasts = [], []

    def check(cat, metric, observed, expected, source, method="sample", tolerance=0.0):
        passed = np.isclose(observed, expected, atol=tolerance, rtol=0, equal_nan=True)
        validation.append(dict(category=cat, method=method, metric=metric, observed=observed,
                               expected=expected, tolerance=tolerance, source=source, passed=bool(passed)))

    for key, expected in (("seed", 6323), ("min_reviews", 8), ("k", 3), ("budget", 420)):
        check("combined", key, DESIGN[key], expected, "design")

    generic = rows[rows.method == "hybrid"]
    for cat, panel in [*generic.groupby("category"), ("combined", generic)]:
        if cat == "combined":
            target = samples.sum()
            available = attrs.available.sum()
        else:
            target = samples.loc[cat]
            available = attrs.loc[attrs.category == cat, "available"].sum()
        members = [f for f in families if cat == "combined" or f.category == cat]
        check(cat, "families", len(members), target.families, "samples.csv")
        check(cat, "reviews", sum(f.n for f in members), target.reviews, "samples.csv")
        check(cat, "pairs", len(panel), target.tasks, "samples.csv")
        check(cat, "available", panel.pool_r.gt(0).sum(), available, "attributes.csv")
        target_rows = gaps.xs("hybrid", level="method")
        if cat != "combined":
            target_rows = target_rows.loc[[cat]]
        check(cat, "initial", panel.base_r.gt(0).sum(), target_rows.valid_tasks.sum(), "gaps.csv")
        check(cat, "lost_original", (panel.base_r.gt(0) & panel.kept_r.eq(0)).sum(),
              target_rows.complete_losses.sum(), "gaps.csv")
        # These are validation targets only. The published gap table counts lost
        # identities, so final absence after replacement needs a separate check.
        target_final = {"subscription_boxes": 42, "gift_cards": 79, "combined": 121}
        check(cat, "lost_final", (panel.base_r.gt(0) & panel.found_r.eq(0)).sum(),
              target_final[cat], "reported count")

    for (cat, method), panel in rows.groupby(["category", "method"]):
        key = cat, method
        original, pooled, matched = policies.loc[key], counts.loc[key], gaps.loc[key]
        fields = [col[2:] for col in original.index if col.startswith("n_")]
        family = panel.groupby("family")[fields].mean()
        # Published decimal rates use ten significant digits.
        for name in fields:
            check(cat, name, family[name].mean(), original[name], "policies.csv", method, 1e-8)
            check(cat, "n_" + name, family[name].count(), original["n_" + name], "policies.csv", method)
            check(cat, "rows_" + name, panel[name].count(), original["rows_" + name], "policies.csv", method)
        for name in pooled.index:
            if name not in {"oer", "rer", "warning", "recall", "precision", "warning_recall"}:
                check(cat, "total_" + name, panel[name].sum(), pooled[name], "pooled_counts.csv", method)
        eligible = panel[panel.base_r > 0]
        paired = eligible.groupby("family")[["oer", "rer", "gap"]].mean()
        check(cat, "valid", len(paired), matched.valid, "gaps.csv", method)
        check(cat, "valid_tasks", len(eligible), matched.valid_tasks, "gaps.csv", method)
        for field, target in (("oer", "paired_oer"), ("rer", "rer"), ("gap", "mean_gap")):
            check(cat, "matched_" + field, paired[field].mean(), matched[target], "gaps.csv", method, 1e-9)
            if method == "hybrid":
                contrasts.append((cat, "baseline", target, paired[field], len(eligible)))

    result = pd.DataFrame(validation)
    checks = []
    for (cat, method), group in result.groupby(["category", "method"]):
        failed = group.loc[~group.passed, "metric"].tolist()
        detail = f"{len(group)} comparisons with the published design and aggregates"
        if failed:
            detail += ". Discrepancies in " + ", ".join(failed)
        checks.append(dict(check=f"baseline_{cat}_{method}", passed=not failed, detail=detail))
    return {"baseline_validation": result}, contrasts, checks
