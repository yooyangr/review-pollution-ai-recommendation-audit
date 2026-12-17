"""Account for visible evidence across generic retrieval and replacement.

Every count is a family–request count unless its column ends in _reviews.
Review counts are incidences across requests and can reuse the same review.
"""
import numpy as np
import pandas as pd

WINDOWS = {200: "short", 420: "visible", 2000: "full"}
CELLS = tuple("ABCDEF")
# Event and denominator names expose the conditioning set in the output table.
CONDITIONAL = {
    "visible_given_full": ("available", "full"),
    "full_only_given_full": ("full_only", "full"),
    "prefix_only_given_visible": ("prefix_only", "available"),
    "initial_coverage": ("initial", "available"),
    "initial_failure": ("initial_miss", "available"),
    "both_miss": ("B", "available"),
    "first_match": ("D", "initial_miss"),
    "original_survives": ("retained", "initial"),
    "original_loss": ("lost_original", "initial"),
    "complete_loss": ("C", "initial"),
    "replacement_after_loss": ("F", "lost_original"),
    "replacement_given_initial": ("F", "initial"),
    "coverage_given_initial": ("both", "initial"),
    "incoming_given_final": ("incoming", "final"),
    "final_coverage": ("final", "available"),
    "final_failure": ("final_missing", "available"),
    "initial_miss_share_of_omissions": ("B", "final_missing"),
    "filter_loss_share_of_omissions": ("C", "final_missing"),
    "final_hidden_given_full_packet": ("final_hidden", "final_full"),
    "initial_hidden_given_full_packet": ("initial_hidden", "initial_full"),
}
UNCONDITIONAL = (*CELLS, "full", "available", "initial", "retained", "incoming", "final",
                 "both", "full_only", "prefix_only", "initial_miss", "lost_original",
                 "final_missing", "recovered", "initial_hidden", "final_hidden")
INTERVALS = {"available", "initial_failure", "complete_loss", "replacement_after_loss",
             "first_match", "final_coverage", "final_failure", "initial_miss_share_of_omissions",
             "filter_loss_share_of_omissions", "full_only_given_full"}


def transition(base, final, matches, full):
    """Count a first introduction separately from replacement of all earlier hits."""
    b, f, m, h = map(set, (base, final, matches, full))
    initial, displayed = bool(b & m), bool(f & m)
    retained = bool(b & f & m)
    incoming = bool((f - b) & m)
    full_initial, full_final = bool(b & h), bool(f & h)
    cells = {
        "A": not m,
        "B": bool(m) and not initial and not displayed,
        "C": initial and not displayed,
        "D": not initial and displayed,
        "E": initial and displayed and retained,
        "F": initial and displayed and not retained and incoming,
    }
    if sum(cells.values()) != 1 or displayed != (retained or incoming):
        raise ValueError("Inconsistent evidence transitions")
    return dict(
        **cells, full=bool(h), available=bool(m), initial=initial, retained=retained,
        incoming=incoming, final=displayed, both=initial and displayed,
        initial_miss=bool(m) and not initial, lost_original=initial and not retained,
        recovered=initial and not retained and incoming, final_missing=bool(m) and not displayed,
        full_only=bool(h) and not m, prefix_only=bool(m) and not h,
        initial_full=full_initial, final_full=full_final,
        initial_hidden=full_initial and not initial, final_hidden=full_final and not displayed,
        initial_prefix_only=initial and not full_initial, final_prefix_only=displayed and not full_final,
        full_reviews=len(h), visible_reviews=len(m), hidden_reviews=len(h - m),
        prefix_only_reviews=len(m - h), initial_hidden_reviews=len(b & (h - m)),
        final_hidden_reviews=len(f & (h - m)), initial_reviews=len(b & m),
        retained_reviews=len(b & f & m), incoming_reviews=len((f - b) & m), final_reviews=len(f & m))


def records(families, window, depth):
    for family in families:
        base, final = (family.generic[p][:depth] for p in ("lexical", "hybrid"))
        for packet in (base, final):
            if len(set(packet)) != depth or min(packet) < 0 or max(packet) >= family.n:
                raise ValueError("A clean packet has an incorrect budget or invalid positions")
        labels, full = family.labels[WINDOWS[window]], family.labels["full"]
        for q in family.qs:
            for kind, source in (("mention", "by_q"), ("warning", "warn")):
                hit = getattr(labels, source)[q]
                complete = getattr(full, source)[q]
                yield dict(category=family.category, family=family.family, requirement=q,
                           evidence=kind, **transition(base, final, hit, complete))


def summarize(frame, category, scope, window, depth, kind, requirement="all"):
    """Conditional means exclude undefined requests before weighting families."""
    ident = dict(scope=scope, window=window, depth=depth, category=category,
                 requirement=requirement, evidence=kind)
    cluster = frame.family
    totals = frame.drop(columns=["category", "family", "requirement", "evidence"]).sum()
    row = dict(**ident, families=cluster.nunique(), pairs=len(frame),
               **{k: int(v) for k, v in totals.items()})
    rates = {k: (k, "pairs") for k in UNCONDITIONAL}
    rates.update(CONDITIONAL)
    raw = {}
    for metric, (event, eligible) in rates.items():
        ok = True if eligible == "pairs" else frame[eligible].to_numpy()
        raw[metric] = np.where(ok, frame[event].to_numpy(dtype=float), np.nan)
    values = pd.DataFrame(raw, index=cluster)
    means = values.groupby(level=0, sort=True).mean()
    denominators, groups = values.count(), means.count()
    numerators, estimates = values.sum(), means.mean()
    probabilities, contrasts = [], []
    for metric, (event, eligible) in rates.items():
        count = int(denominators[metric])
        successes = int(numerators[metric])
        probabilities.append(dict(**ident, metric=metric, event=event, denominator=eligible,
                                  n_pairs=count, n_families=int(groups[metric]), numerator=successes,
                                  pooled=successes / count if count else np.nan,
                                  family_mean=estimates[metric]))
        if (scope == "all" and window == 420 and category != "combined" and
                requirement == "all" and metric in INTERVALS):
            contrasts.append((category, "flow_" + kind, metric, means[metric].dropna(), count))
    return row, probabilities, contrasts


def balanced(row):
    """Check review incidence totals as well as binary transition counts."""
    s = row
    return all((
        s["pairs"] == sum(s[x] for x in CELLS),
        s["available"] == s["pairs"] - s["A"],
        s["available"] == s["full"] - s["full_only"] + s["prefix_only"],
        s["initial"] == s["C"] + s["E"] + s["F"],
        s["initial_miss"] == s["B"] + s["D"],
        s["retained"] == s["E"],
        s["lost_original"] == s["C"] + s["F"],
        s["recovered"] == s["F"],
        s["both"] == s["E"] + s["F"],
        s["final"] == s["D"] + s["both"],
        s["final_missing"] == s["B"] + s["C"] == s["available"] - s["final"],
        s["final_reviews"] == s["incoming_reviews"] + s["retained_reviews"],
        s["visible_reviews"] == s["full_reviews"] - s["hidden_reviews"] + s["prefix_only_reviews"],
        s["initial"] == s["initial_full"] - s["initial_hidden"] + s["initial_prefix_only"],
        s["final"] == s["final_full"] - s["final_hidden"] + s["final_prefix_only"],
    ))


def run(families):
    families = list(families)
    if len({f.family for f in families}) != len(families):
        raise ValueError("Family identifiers must be unique")
    common = [f for f in families if f.n >= 10]
    settings = [("all", w, 3, families) for w in WINDOWS]
    settings += [("min_10", 420, k, common) for k in (1, 3, 5, 10)]
    totals, detail, probabilities, contrasts, checks = [], [], [], [], []
    for scope, window, depth, sample in settings:
        if not sample:
            continue
        data = pd.DataFrame(records(sample, window, depth))
        if data.duplicated(["family", "requirement", "evidence"]).any():
            raise ValueError("Duplicate requirement within a family")
        start = len(totals) + len(detail)
        for kind, subset in data.groupby("evidence", sort=True):
            for cat, group in [*subset.groupby("category"), ("combined", subset)]:
                groups = [("all", group)]
                if cat != "combined":
                    groups.extend(group.groupby("requirement"))
                for q, requests in groups:
                    row, probs, intervals = summarize(requests, cat, scope, window, depth, kind, q)
                    (totals if q == "all" else detail).append(row)
                    probabilities.extend(probs)
                    contrasts.extend(intervals)
        cells = data[list(CELLS)].sum(axis=1)
        checks.append(dict(check=f"flow_{scope}_{window}_{depth}",
                           passed=bool(cells.eq(1).all() and len(data) == 2*sum(len(f.qs) for f in sample)),
                           detail=f"{len(data)} mention or warning observations, one state per observation"))
    checks.append(dict(check="flow_identities", passed=all(map(balanced, totals + detail)),
                       detail=f"{len(totals)+len(detail)} summaries checked for count identities"))
    windows = pd.DataFrame(totals)
    by_request = pd.DataFrame(detail)
    primary = windows[(windows.scope == "all") & (windows.window == 420)]
    overall = primary[(primary.category == "combined") & (primary.evidence == "mention")].iloc[0]
    # Published checks refer to pooled counts, never to family-weighted estimates.
    for field, target in {"A": 2644, "B": 1780, "C": 121, "D": 76, "both": 489}.items():
        checks.append(dict(check="flow_published_" + field, passed=bool(overall[field] == target),
                           detail=f"Observed {overall[field]}, reference {target}"))
    tables = dict(evidence_flow=primary,
                  evidence_flow_by_requirement=by_request[(by_request.scope == "all") &
                                                         (by_request.window == 420)],
                  visibility_sensitivity=windows[windows.scope == "all"],
                  depth_sensitivity=windows[windows.scope == "min_10"],
                  flow_sensitivity_by_requirement=by_request,
                  flow_probabilities=pd.DataFrame(probabilities))
    return tables, contrasts, checks
