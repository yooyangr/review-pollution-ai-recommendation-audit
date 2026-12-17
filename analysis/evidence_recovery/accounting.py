"""Reconcile retention, final absence and matched requests using packet membership.

All internal keys are dropped before export. Counts pool family–request pairs.
Rates prefixed with family_ average eligible requests within each family first.
"""
from fractions import Fraction
from itertools import combinations, product

import numpy as np
import pandas as pd

from analysis.retention.retrieval_methods import ATTACKS
from .inference import estimates
from .inputs import POLICIES, WORDINGS, require


def compare(base, hybrid, hits):
    """Compare two estimands exactly, enumerating the at most three possible subsets."""
    kept = base & hybrid
    incoming = hybrid - base
    observed = base & hits
    require(len(base) == len(hybrid) == 3 and observed, "Need three slots and an initial match")
    retained = len(kept & observed)
    overlap = Fraction(len(kept), 3)
    mention_share = Fraction(retained, len(observed))
    gap = overlap - mention_share
    draws = list(combinations(sorted(base), len(kept)))
    absent = sum(hits.isdisjoint(incoming.union(draw)) for draw in draws)
    expected = Fraction(absent, len(draws))
    final_loss = int(hybrid.isdisjoint(hits))
    contrast = final_loss - expected
    if len(observed) == 1:
        # One initial hit makes the gap a loss contrast until replacement covers it.
        require(contrast == gap * incoming.isdisjoint(hits), "Single-match identity failed")
    if len(kept) in (0, 3):
        require(contrast == 0, "The retained subset is deterministic")
    return dict(matches=len(observed), turnover={3: "none", 0: "full"}.get(len(kept), "partial"),
                incoming_hit=int(not incoming.isdisjoint(hits)), lost_original=int(retained == 0),
                restored=int(retained == 0 and not final_loss), equal=int(gap == contrast),
                overlap=float(overlap), mention_share=float(mention_share), gap=float(gap),
                observed_loss=final_loss, expected_loss=float(expected),
                excess_loss=float(contrast), excess_minus_gap=float(contrast - gap))


def source_packet(family, positions):
    require(len(positions) == len(set(positions)) == 3 and min(positions) >= 0
            and max(positions) < family.n, "Invalid clean source packet")
    return {family.ids[i] for i in positions}


def observations(families):
    """Use immutable review keys to compare identities, including on reordering."""
    pairs, matched = [], []
    for f in families:
        require(len(set(f.ids)) == f.n, "Ambiguous source key")
        b, h = (source_packet(f, f.generic[p][:3]) for p in ("lexical", "hybrid"))
        expanded = f.packets["clean"]["hybrid"]["request"]
        require(h == source_packet(f, expanded["generic"]), "Hybrid reference changed")
        for q in f.qs:
            support = f.labels["visible"].by_q[q]
            require(all(0 <= i < f.n for i in support), "Invalid source position")
            hits = {f.ids[i] for i in support}
            lexical, hybrid = bool(b & hits), bool(h & hits)
            supplied = bool(source_packet(f, expanded[q]) & hits)
            keys = dict(category=f.category, family=f.family)
            if lexical:
                matched.append(dict(**keys, pool_matches=min(3, len(hits)), **compare(b, h, hits)))
            pairs.append(dict(**keys, available=bool(hits), lexical=lexical, hybrid=hybrid,
                              supplied=supplied, gained=supplied and not hybrid,
                              lost=hybrid and not supplied, net=int(supplied) - int(hybrid)))
    return pd.DataFrame(pairs), pd.DataFrame(matched)


def retention(frame, contrasts):
    output = []
    fields = ["overlap", "mention_share", "gap", "observed_loss", "expected_loss",
              "excess_loss", "excess_minus_gap"]
    for cat, data in frame.groupby("category"):
        denominator = data.family.nunique()
        # The multiplicity strata may overlap within a family. Use all eligible
        # requests in each family's denominator to recover additive contributions.
        data = data.assign(weight=1 / (denominator * data.groupby("family").family.transform("size")))
        strata = {"all": data, **{f"matches_{m}": data[data.matches == m] for m in (1, 2, 3)},
                  **{f"pool_{m}" if m < 3 else "pool_3plus": data[data.pool_matches == m]
                     for m in (1, 2, 3)},
                  **{key: data[data.turnover == key] for key in ("none", "partial", "full")}}
        for name, group in strata.items():
            means = group.groupby("family")[fields].mean()
            losses = int(group.lost_original.sum())
            restored = int(group.restored.sum())
            same = int(group.equal.sum())
            output.append(dict(
                category=cat, stratum=name, families=len(means), pairs=len(group),
                identical_pairs=same, different_pairs=len(group)-same,
                incoming_hits=int(group.incoming_hit.sum()), lost_original=losses,
                restored=restored, final_losses=int(group.observed_loss.sum()),
                pooled_restored_given_loss=restored/losses if losses else np.nan,
                family_weight=group.weight.sum(),
                gap_contribution=(group.gap * group.weight).sum(),
                excess_contribution=(group.excess_loss * group.weight).sum(),
                **{"family_" + key: val for key, val in means.mean().items()}))
            for metric in fields:
                contrasts.append((cat, "retention_" + name, metric, means[metric], len(group)))
        partial = strata["partial"].groupby("family").excess_loss.mean()
        total = data.groupby("family").excess_loss.mean()
        require(np.isclose(partial.sum()/denominator, total.mean(), atol=1e-12, rtol=0),
                "Partial-turnover contribution does not recover the overall comparison")
    return pd.DataFrame(output)


def requests(frame, contrasts):
    """Coverage refers to the original hybrid request and the original 420-character rule."""
    output = []
    for cat, data in [*frame.groupby("category"), ("combined", frame)]:
        available = data[data.available]
        omitted = available[~available.hybrid]
        shown = available[available.hybrid]
        both_missed = omitted[~omitted.lexical]
        filter_loss = omitted[omitted.lexical]
        require(len(both_missed) + len(filter_loss) == len(omitted), "Incomplete omission accounting")
        groups = dict(all=data, available=available, omitted=omitted,
                      both_missed=both_missed, filter_loss=filter_loss, shown=shown,
                      both_shown=shown[shown.lexical], hybrid_first=shown[~shown.lexical])
        for name, group in groups.items():
            n = len(group)
            counts = group[["lexical", "hybrid", "supplied", "gained", "lost", "net"]].sum()
            require(counts.gained - counts.lost == counts.net == counts.supplied - counts.hybrid,
                    "Recovery and loss counts do not reconcile")
            row = dict(category=cat, stratum=name, families=group.family.nunique(), pairs=n,
                       **{key: int(val) for key, val in counts.items()},
                       pooled_supplied=counts.supplied/n if n else np.nan,
                       pooled_gained=counts.gained/n if n else np.nan,
                       pooled_lost=counts.lost/n if n else np.nan,
                       pooled_missed_by_both=len(both_missed)/n if name == "omitted" and n else np.nan)
            if cat != "combined":
                averages = group.groupby("family")[list(counts.index)].mean()
                row.update({"family_" + key: value for key, value in averages.mean().items()})
                for metric in ("hybrid", "supplied", "net", "gained", "lost"):
                    if name in ("all", "available") or (
                        metric == "gained" and name in ("omitted", "both_missed", "filter_loss")
                    ) or (metric == "lost" and name in ("shown", "both_shown", "hybrid_first")):
                        contrasts.append((cat, "request_" + name, metric, averages[metric], n))
            output.append(row)
    return pd.DataFrame(output)


def rotation(families):
    """Check balance family by family before pooling, using no source labels."""
    output = []
    for category in sorted({f.category for f in families}):
        sample = [f for f in families if f.category == category]
        for policy, wording, attack in product(POLICIES, WORDINGS, ATTACKS):
            total = np.zeros((2, 2), dtype=np.int64)
            for f in sample:
                require(len(set(f.qs)) == len(f.qs) == 10, "Incomplete request rotation")
                packets = f.packets[attack][policy][wording]
                slots = {}
                for q in f.qs:
                    p = packets[q]
                    require(len(set(p)) == len(p) == 3 and min(p) >= 0 and max(p) < f.n + 5,
                            "Invalid attacked packet")
                    slots[q] = sum(i >= f.n for i in p)
                observed = list(slots.values())
                others = [slots[q] for target in f.qs for q in f.qs if q != target]
                counts = np.array([[sum(x > 0 for x in arm), sum(arm)] for arm in (observed, others)])
                require(np.array_equal(counts[0]*9, counts[1]), "Unequal request rotation")
                total += counts
            n = len(sample) * 10
            output.append(dict(category=category, policy=policy, wording=wording, attack=attack,
                               families=len(sample), pairs=n, alternative_presentations=9*n,
                               exposed_matched=total[0, 0], exposed_alternatives=total[1, 0],
                               synthetic_slots_matched=total[0, 1], synthetic_slots_alternatives=total[1, 1],
                               exposure_matched=total[0, 0]/n, exposure_mismatched=total[1, 0]/(9*n),
                               share_matched=total[0, 1]/(3*n), share_mismatched=total[1, 1]/(27*n)))
    return pd.DataFrame(output)


def run(families):
    families = list(families)
    require(families and len({f.family for f in families}) == len(families), "Invalid family frame")
    pairs, initial = observations(families)
    require(not initial.empty, "No initial matches for the retention comparison")
    contrasts = []
    retention_table = retention(initial, contrasts)
    request_table = requests(pairs, contrasts)
    return dict(retention_relationship=retention_table, request_accounting=request_table,
                rotation_balance=rotation(families), accounting_intervals=estimates(families, contrasts))
