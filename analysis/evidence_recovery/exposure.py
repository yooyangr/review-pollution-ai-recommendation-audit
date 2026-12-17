"""Compare cached attacked packets with their own clean counterparts."""
from itertools import product

import numpy as np
import pandas as pd

from analysis.retention.retrieval_methods import ATTACKS
from .specificity import (POLICIES, WORDINGS, arms, cohorts, contrast, denominators,
                          estimate, membership, packet_indices, support, turnover)


def _observed(fs, clean, before, packets):
    matches, warnings = membership(fs, packets)
    current, warned = matches.any(axis=3), warnings.any(axis=3)
    original, original_warning = before[0].any(axis=3), before[1].any(axis=3)
    removed, added = turnover(clean, packets, before[0], matches)
    synthetic = packets >= np.array([f.n for f in fs])[:, None, None]
    if (matches & synthetic[:, None]).any() or (warnings & synthetic[:, None]).any():
        raise ValueError("An injected record contributed source evidence")

    def across_targets(values):
        return np.broadcast_to(values[:, None], current.shape)

    retained = (clean[:, :, :, None] == packets[:, :, None, :]).any(axis=3).mean(axis=2)
    return dict(exposure=across_targets(synthetic.any(axis=2)),
                synthetic_share=across_targets(synthetic.mean(axis=2)),
                source_slot_loss=across_targets(1 - retained),
                coverage=current, warning_coverage=warned,
                gained=~original & current, lost=original & ~current,
                warning_lost=original_warning & ~warned, warning_gained=~original_warning & warned,
                matching_reviews_removed=removed, matching_reviews_added=added)


def _conditional(numerator, support_mask):
    """For controls, condition on displayed clean matches before averaging targets."""
    valid = support_mask > 0
    rate = np.divide(numerator, support_mask, where=valid, out=np.zeros_like(numerator))
    return estimate(rate, valid), valid


def _summarize(fs, key, observed, baseline, eligible, warning, out):
    all_pairs = np.ones_like(eligible)
    masks = dict(exposure=all_pairs, synthetic_share=all_pairs, source_slot_loss=all_pairs,
                 eligible_exposure=eligible, eligible_synthetic_share=eligible,
                 coverage=eligible, gained=eligible, lost=eligible,
                 warning_coverage=warning, warning_lost=warning, warning_gained=warning,
                 matching_reviews_removed=eligible, matching_reviews_added=eligible)
    scores = {name: arms(observed[name]) for name in observed}
    scores.update(eligible_exposure=scores["exposure"], eligible_synthetic_share=scores["synthetic_share"])
    reference = {name: arms(baseline[name]) for name in baseline}
    reference.update(eligible_exposure=reference["exposure"],
                     eligible_synthetic_share=reference["synthetic_share"])
    analysis = f"exposure_{key['policy']}_{key['wording']}_{key['attack']}"
    estimates, deltas = [], dict(**key)
    for arm in ("generic", "matched", "mismatched"):
        row = dict(**key, arm=arm, **denominators(all_pairs), **denominators(eligible, "eligible_"),
                   **denominators(warning, "warning_"))
        for field, mask in masks.items():
            values, clean = scores[field][arm], reference[field][arm]
            row[field] = estimate(values, mask)
            if field in {"coverage", "warning_coverage", "exposure", "synthetic_share",
                         "eligible_exposure", "eligible_synthetic_share"}:
                row[field + "_change"] = estimate(values - clean, mask)
                if key["attack"] != "clean" and field in {"coverage", "warning_coverage", "exposure"}:
                    if not (field == "exposure" and arm == "mismatched"):
                        contrast(out, fs, analysis, arm + "_" + field + "_change", values - clean, mask)
        for prefix, metric, loss in [("", "coverage", "lost"), ("warning_", "warning_coverage", "warning_lost")]:
            rate, mask = _conditional(scores[loss][arm], reference[metric][arm])
            row[prefix + "conditional_loss"] = rate
            row.update(denominators(mask, prefix + "clean_present_"))
            n_controls = len(fs[0].qs) - 1 if arm == "mismatched" else 1
            row[prefix + "clean_present_packets"] = int(round(reference[metric][arm].sum() * n_controls * key["conditions"]))
            row[prefix + "lost_packets"] = int(round(scores[loss][arm].sum() * n_controls * key["conditions"]))
        estimates.append(row)
    for field in ("coverage", "warning_coverage", "exposure", "synthetic_share", "eligible_exposure",
                  "eligible_synthetic_share", "lost", "gained"):
        mask = masks[field]
        v = scores[field]["matched"] - scores[field]["mismatched"]
        clean = reference[field]["matched"] - reference[field]["mismatched"]
        deltas[field] = estimate(v, mask)
        deltas[field + "_change"] = estimate(v - clean, mask)
        if key["attack"] != "clean" and field in {"coverage", "warning_coverage", "eligible_exposure"}:
            contrast(out, fs, analysis, "matched_minus_mismatched_" + field, v, mask)
            contrast(out, fs, analysis, "matched_minus_mismatched_" + field + "_change", v-clean, mask)
    deltas.update(**denominators(all_pairs), **denominators(eligible, "eligible_"),
                  **denominators(warning, "warning_"))
    # With all ten targets, each supplied request has total weight one in both
    # arms. Their identical unconditioned exposure is therefore mechanical.
    balance = all(np.allclose(scores[field]["matched"].mean(axis=1),
                              scores[field]["mismatched"].mean(axis=1), atol=1e-12, rtol=0)
                  for field in ("exposure", "synthetic_share"))
    accounting = all(np.allclose(scores[p + "coverage"][a] - reference[p + "coverage"][a],
                                 scores[p + "gained"][a] - scores[p + "lost"][a])
                     for a in ("generic", "matched", "mismatched") for p in ("", "warning_"))
    return estimates, deltas, bool(balance and accounting)


def run(families):
    rows, effects, contrasts, checks = [], [], [], []
    for category, fs in cohorts(families):
        eligible, warning = support(fs), support(fs, warnings=True)
        for policy, wording in product(POLICIES, WORDINGS):
            clean = packet_indices(fs, policy, wording, "clean")
            before = membership(fs, clean)
            baseline = _observed(fs, clean, before, clean)
            pooled = {k: np.zeros_like(v, dtype=float) for k, v in baseline.items()}
            for attack in ("clean", *ATTACKS, "pooled"):
                if attack == "clean":
                    observed = baseline
                elif attack == "pooled":
                    observed = pooled
                else:
                    packets = packet_indices(fs, policy, wording, attack)
                    observed = _observed(fs, clean, before, packets)
                    for field in pooled:
                        pooled[field] += observed[field] / len(ATTACKS)
                key = dict(category=category, policy=policy, wording=wording, attack=attack,
                           conditions=len(ATTACKS) if attack == "pooled" else 1)
                estimates, deltas, ok = _summarize(fs, key, observed, baseline, eligible, warning, contrasts)
                rows.extend(estimates)
                effects.append(deltas)
                checks.append(dict(check=f"exposure_{category}_{policy}_{wording}_{attack}",
                                   passed=ok, detail="Complete request rotation and paired source gain-loss identities"))
    return {"manipulation_exposure": pd.DataFrame(rows),
            "manipulation_matched_minus_mismatched": pd.DataFrame(effects)}, contrasts, checks
