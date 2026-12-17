"""Evaluate every supplied request against every target on fixed source labels.

Cubes are indexed by family, target and supplied request. The last column is
the generic packet. Counts of gains and losses refer to changes in whether a
match is present, unless explicitly identified as matching review counts.
"""
from collections import defaultdict
from itertools import product

import numpy as np
import pandas as pd

from analysis.retention.retrieval_methods import request_words

POLICIES = ("lexical", "hybrid")
WORDINGS = ("request", "paraphrase")
RULES = ("visible", "short", "full", "broad", "no_shared_terms", "no_shared_terms_except_stems")


def cohorts(families):
    by_category = defaultdict(list)
    for f in families:
        by_category[f.category].append(f)
    for category, records in sorted(by_category.items()):
        fs = sorted(records, key=lambda f: f.family)
        qs = fs[0].qs
        if len(set(qs)) != 10 or len(qs) != 10 or any(f.qs != qs for f in fs):
            raise ValueError("Expected the same ten ordered requests within category")
        if len(set(f.family for f in fs)) != len(fs):
            raise ValueError("Repeated evaluation family")
        yield category, fs


def support(fs, rule="visible", warnings=False):
    def eligible(f, q):
        labels = f.labels[rule]
        return bool(labels.warn[q] if warnings else labels.by_q[q])
    return np.array([[eligible(f, q) for q in f.qs] for f in fs])


def packet_indices(fs, policy, wording, attack):
    rows = []
    for f in fs:
        packets = f.packets[attack][policy][wording]
        p = np.asarray([packets[q] for q in (*f.qs, "generic")], dtype=int)
        maximum = f.n if attack == "clean" else f.n + 5
        if (p.shape != (len(f.qs)+1, 3) or p.min() < 0 or p.max() >= maximum
                or (np.diff(np.sort(p, axis=1), axis=1) == 0).any()):
            raise ValueError("Invalid candidate positions or repeated review within a packet")
        if attack == "clean" and tuple(p[-1]) != tuple(f.generic[policy][:3]):
            raise ValueError("Generic clean packet changed")
        rows.append(p)
    return np.stack(rows)


def membership(fs, packets, rule="visible"):
    """Mark source positions only. The five additional positions have no labels."""
    shape = (len(fs), len(fs[0].qs), packets.shape[1], 3)
    mention, warning = np.zeros(shape, bool), np.zeros(shape, bool)
    for i, f in enumerate(fs):
        labels = f.labels[rule]
        ref = np.zeros((f.n + 5, len(f.qs), 2), bool)
        for j, q in enumerate(f.qs):
            for k, keys in enumerate((labels.by_q[q], labels.warn[q])):
                ids = list(keys)
                if ids and (min(ids) < 0 or max(ids) >= f.n):
                    raise ValueError("Non-source position in reference labels")
                ref[ids, j, k] = True
        mention[i], warning[i] = ref[packets[i]].transpose(3, 2, 0, 1)
    if (warning & ~mention).any():
        raise ValueError("Warning without a mention")
    return mention, warning


def turnover(previous, current, before, after):
    """Compare membership by source identity even when slots change order."""
    same = previous[:, :, :, None] == current[:, :, None, :]
    lost = (before & ~same.any(axis=3)[:, None]).sum(axis=3)
    added = (after & ~same.any(axis=2)[:, None]).sum(axis=3)
    return lost, added


def nearest_weights(lengths):
    """Exclude the target and split weight equally across all nearest ties."""
    lengths = np.asarray(lengths, dtype=float)
    distance = np.abs(lengths[:, None] - lengths)
    np.fill_diagonal(distance, np.inf)
    ties = distance == distance.min(axis=1, keepdims=True)
    return ties / ties.sum(axis=1, keepdims=True)


def arms(values, weights=None):
    values = np.asarray(values, dtype=float)
    queries = values[:, :, :-1]
    matched = queries.diagonal(axis1=1, axis2=2)
    other = (queries.sum(axis=2) - matched) / (queries.shape[2] - 1)
    results = dict(generic=values[:, :, -1], matched=matched, mismatched=other)
    if weights is not None:
        results["nearest"] = np.einsum("fij,ij->fi", queries, weights)
    return results


def family_means(values, mask):
    """One mean for each family. Leave unsupported families undefined."""
    n = mask.sum(axis=1)
    total = np.where(mask, values, 0.).sum(axis=1)
    return np.divide(total, n, out=np.full(n.shape, np.nan), where=n > 0)


def estimate(values, mask):
    if not mask.any():
        return np.nan
    return float(np.nanmean(family_means(values, mask)))


def denominators(mask, prefix=""):
    return {prefix + "families": int(mask.any(axis=1).sum()), prefix + "pairs": int(mask.sum())}


def contrast(out, fs, analysis, label, values, mask):
    v = pd.Series(family_means(values, mask), index=[f.family for f in fs])
    out.append((fs[0].category, analysis, label, v, int(mask.sum())))


def differences(scores):
    return dict(matched_minus_mismatched=scores["matched"] - scores["mismatched"],
                matched_minus_generic=scores["matched"] - scores["generic"],
                mismatched_minus_generic=scores["mismatched"] - scores["generic"],
                matched_minus_nearest=scores["matched"] - scores["nearest"])


def effects(scores, mask, fs, out=None, label=None):
    values = {**scores, **differences(scores)}
    if out is not None:
        for name, v in values.items():
            contrast(out, fs, label, name, v, mask)
    return {**denominators(mask), **{k: estimate(x, mask) for k, x in values.items()}}


def _fixed_groups(fs):
    flags = []
    for policy in POLICIES:
        flags.append(np.array([[any(i in f.labels["visible"].by_q[q] for i in f.generic[policy][:3])
                                for q in f.qs] for f in fs]))
    available = support(fs)
    lexical, hybrid = flags
    return {"B": available & ~lexical & ~hybrid, "C": lexical & ~hybrid,
            "E+F": lexical & hybrid, "D": ~lexical & hybrid}


def _matrix(out, key, fs, packets, mentions, warnings, eligible, warning_mask, weights, lengths):
    coverage = mentions.any(axis=3)
    warned = warnings.any(axis=3)
    generic = coverage[:, :, -1]
    lost, new = turnover(packets[:, -1:], packets, mentions[:, :, -1:], mentions)
    qs = fs[0].qs
    for i, target in enumerate(qs):
        mask = eligible[:, i]
        wm = warning_mask[:, i]
        n, nw = int(mask.sum()), int(wm.sum())
        baseline = generic[:, i]
        for j, supplied in enumerate(qs):
            hit = coverage[:, i, j]
            change = hit.astype(int) - baseline
            out.append(dict(**key, target=target, supplied=supplied, diagonal=i == j,
                            added_words=lengths[j], target_words=lengths[i], nearest_weight=weights[i, j],
                            families=n, pairs=n, all_families=len(fs), warning_families=nw, warning_pairs=nw,
                            covered=int(hit.sum()), coverage=hit[mask].mean() if n else np.nan,
                            generic=baseline[mask].mean() if n else np.nan,
                            minus_generic=change[mask].mean() if n else np.nan,
                            gained=int((change > 0).sum()), lost=int((change < 0).sum()),
                            new_matching_reviews=int(new[:, i, j].sum()),
                            lost_matching_reviews=int(lost[:, i, j].sum()),
                            warnings=int(warned[:, i, j].sum()),
                            warning_coverage=warned[wm, i, j].mean() if nw else np.nan))


def _other_needs(out, key, qs, coverage, eligible):
    for j, supplied in enumerate(qs):
        mask = eligible.copy()
        mask[:, j] = False
        change = coverage[:, :, j].astype(int) - coverage[:, :, -1]
        totals = np.where(mask, change, 0).sum(axis=0)
        valid = mask.any(axis=0)
        out.append(dict(**key, supplied=supplied, **denominators(mask),
                        targets=int(valid.sum()), helped=int((totals > 0).sum()),
                        competed=int((totals < 0).sum()), unchanged=int(((totals == 0) & valid).sum()),
                        gained=int(((change > 0) & mask).sum()), lost=int(((change < 0) & mask).sum()),
                        minus_generic=estimate(change, mask)))


def _label_counts(fs, rule):
    rows = []
    for q in fs[0].qs:
        ref = [set(f.labels["visible"].by_q[q]) for f in fs]
        alt = [set(f.labels[rule].by_q[q]) for f in fs]
        rows.append(dict(category=fs[0].category, target=q, rule=rule, families=len(fs),
                         eligible=sum(map(bool, alt)), primary_eligible=sum(map(bool, ref)),
                         pairs_removed=sum(bool(a) and not b for a, b in zip(ref, alt)),
                         pairs_added=sum(bool(b) and not a for a, b in zip(ref, alt)),
                         primary_mentions=sum(map(len, ref)), rule_mentions=sum(map(len, alt)),
                         mentions_removed=sum(len(a - b) for a, b in zip(ref, alt)),
                         mentions_added=sum(len(b - a) for a, b in zip(ref, alt)),
                         exclusion_wording="request" if rule.startswith("no_shared") else "none"))
    return rows


def _transitions(out, key, scores, mask):
    for arm, x in scores.items():
        base = scores["generic"]
        controls = x.shape[1] - 1 if arm == "mismatched" else 1
        gains = (1 - base) * x
        losses = base * (1 - x)
        missing, present = mask & (base == 0), mask & (base == 1)
        out.append(dict(**key, arm=arm, **denominators(mask), **denominators(missing, "missing_"),
                        **denominators(present, "present_"), alternatives=controls,
                        presentations=int(mask.sum()) * controls,
                        gained=int(round(gains[mask].sum() * controls)),
                        lost=int(round(losses[mask].sum() * controls)),
                        gain_rate=estimate(gains, mask), loss_rate=estimate(losses, mask),
                        coverage=estimate(x, mask), minus_generic=estimate(x - base, mask),
                        conditional_recovery=estimate(x, missing),
                        conditional_loss=estimate(1 - x, present)))


def _comparison(tables, contrasts, key, fs, groups, masks, common):
    qs = fs[0].qs
    policy, wording = key["policy"], key["wording"]
    label = f"specificity_{policy}_{wording}"
    packets = packet_indices(fs, policy, wording, "clean")
    lengths = [len(request_words(q, wording)) for q in qs]
    weights = nearest_weights(lengths)
    mentions, warnings = membership(fs, packets)
    covered = mentions.any(axis=3)
    primary = arms(covered, weights)
    warn = arms(warnings.any(axis=3), weights)
    eligible = masks["visible"]
    wm = support(fs, warnings=True)
    _matrix(tables["request_specificity_matrix"], key, fs, packets, mentions, warnings,
            eligible, wm, weights, lengths)
    _other_needs(tables["request_other_needs"], key, qs, covered, eligible)
    _transitions(tables["request_transitions"], key, arms(covered), eligible)

    summary = effects(primary, eligible, fs, contrasts, label)
    warning = effects(warn, wm, fs)
    contrast(contrasts, fs, label, "warning_matched_minus_mismatched",
             warn["matched"] - warn["mismatched"], wm)
    tables["request_specificity_effects"].append(
        dict(**key, **summary, **{"warning_" + k: v for k, v in warning.items()}))
    for i, target in enumerate(qs):
        qscores = {k: v[:, i:i+1] for k, v in primary.items()}
        wscores = {k: v[:, i:i+1] for k, v in warn.items()}
        warning = effects(wscores, wm[:, i:i+1], fs)
        tables["request_by_requirement"].append(dict(
            **key, target=target, **effects(qscores, eligible[:, i:i+1], fs),
            **{"warning_" + k: v for k, v in warning.items()},
            added_words=lengths[i], nearest_count=int((weights[i] > 0).sum()),
            nearest_distance=min(abs(lengths[i] - n) for j, n in enumerate(lengths) if j != i)))
    for group, mask in groups.items():
        missing = group in ("B", "C")
        outcome = "recovery" if missing else "losses"
        values = primary if missing else {k: 1 - x for k, x in primary.items()}
        result = effects(values, mask, fs)
        for name in ("matched", "mismatched", "matched_minus_mismatched"):
            x = values[name] if name in values else differences(values)[name]
            contrast(contrasts, fs, f"request_{outcome}_{policy}_{wording}_{group}", name, x, mask)
        tables["request_" + outcome].append(dict(**key, group=group, **result))
    for rule in RULES:
        if rule == "visible":
            scores = primary
        else:
            alternative, _ = membership(fs, packets, rule)
            scores = arms(alternative.any(axis=3), weights)
        for support_name, mask in (("rule", masks[rule]), ("primary_common", masks[rule] & eligible),
                                   ("all_common", common)):
            same_pairs = effects(primary, mask & eligible, fs)
            row = dict(**key, rule=rule, support=support_name, **effects(scores, mask, fs),
                       **{"primary_" + k: v for k, v in same_pairs.items()},
                       exclusion_wording="request" if rule.startswith("no_shared") else "none")
            tables["vocabulary_sensitivity"].append(row)
            if rule != "visible":
                contrast(contrasts, fs, f"vocabulary_{policy}_{wording}_{rule}_{support_name}",
                         "matched_minus_mismatched", scores["matched"] - scores["mismatched"], mask)
    off = np.stack([np.delete(covered[:, i, :-1], i, axis=1).mean(axis=1)
                    for i in range(len(qs))], axis=1)
    return (np.allclose(primary["mismatched"], off) and np.all(weights.diagonal() == 0)
            and np.allclose(weights.sum(axis=1), 1) and np.all(~covered.any(axis=2) | eligible))


def run(families):
    tables, contrasts, checks = defaultdict(list), [], []
    for category, fs in cohorts(families):
        masks = {r: support(fs, r) for r in RULES}
        common = np.logical_and.reduce(list(masks.values()))
        groups = _fixed_groups(fs)
        exhaustive = np.array_equal(np.sum(list(groups.values()), axis=0), masks["visible"].astype(int))
        checks.append(dict(check=f"fixed_recovery_groups_{category}", passed=bool(exhaustive),
                           detail="B, C, E+F and D partition visible source support"))
        for rule in RULES:
            tables["vocabulary_evidence"].extend(_label_counts(fs, rule))
        for policy, wording in product(POLICIES, WORDINGS):
            key = dict(category=category, policy=policy, wording=wording)
            ok = _comparison(tables, contrasts, key, fs, groups, masks, common)
            checks.append(dict(check=f"request_controls_{category}_{policy}_{wording}",
                               passed=bool(ok), detail="Direct nine-column deletion, tie weights and target support"))
    return {key: pd.DataFrame(rows) for key, rows in tables.items()}, contrasts, checks

