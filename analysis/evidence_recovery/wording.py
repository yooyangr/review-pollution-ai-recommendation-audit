"""Paired query and measurement comparisons. Retrieval packets stay frozen."""
from collections import defaultdict
from dataclasses import replace
from itertools import combinations, product
import json

import numpy as np
import pandas as pd

from analysis.retention.common import PLAN, REQUESTS, REPO
from analysis.retention.retrieval_methods import request_words
from . import specificity as sp
from . import vocabulary
from .inference import bootstrap_weights, paired
from .inputs import require

RULES = vocabulary.CONDITIONS
GAP = "matched_minus_mismatched"


def config(name):
    return json.loads((REPO/"configs/evidence_recovery"/(name+".json")).read_text(encoding="utf8"))


def audited_pairs():
    audit = config("wording_audit")
    design = config("wording_design")["audit"]
    require(set(audit) == set(REQUESTS), "Incomplete wording audit")
    out = []
    for name, req in REQUESTS.items():
        record = audit[name]
        require(record["group"] in design["classes"] and record["reason"], "Missing audit rationale")
        out.append(dict(category=req["category"], requirement=name, request=req["request"],
                        paraphrase=req["paraphrase"], **record))
    return pd.DataFrame(out)


def summarize(mask, values, draws):
    """Group paired target values before averaging or resampling families."""
    result = sp.denominators(mask)
    result["draws"] = len(draws) if result["families"] >= PLAN["min_clusters"] else 0
    for name, array in values.items():
        require(np.isfinite(array[mask]).all(), "Undefined score within eligible population")
        point, low, high = paired(sp.family_means(array, mask), draws, PLAN["min_clusters"])
        result.update({name: point, name+"_lower": low, name+"_upper": high})
    return result


def scores(raw, weights):
    a = sp.arms(raw, weights)
    return {**a, **sp.differences(a)}


def populations(eligible, warning, mention, warned):
    base = mention["generic"]
    return {"coverage": (eligible, mention), "warning": (warning, warned),
            "recovery": (eligible & (base == 0), mention),
            "loss": (eligible & (base == 1), {k: (1-v if k in ("generic", "matched", "nearest",
                                                             "mismatched") else -v)
                                             for k, v in mention.items()})}


def common(masks):
    return np.logical_and.reduce(list(masks))


def difference(first, second):
    """All changes, including changes in gaps, precede masking and averaging."""
    return {k: second[k] - first[k] for k in first}


def comparison(a, b, mask, draws):
    values = difference(a, b)
    for field in ("generic", "matched", "mismatched", "nearest", GAP):
        values["before_"+field] = a[field]
        values["after_"+field] = b[field]
    return summarize(mask, values, draws)


def counts(mask, values):
    # Matched and generic count pairs. The alternative total counts nine presentations.
    return dict(generic_count=int(values["generic"][mask].sum()),
                matched_count=int(values["matched"][mask].sum()),
                alternative_hits=int(round(9*values["mismatched"][mask].sum())),
                alternative_presentations=9*int(mask.sum()),
                nearest_weighted_sum=float(values["nearest"][mask].sum()))


def score_packets(fs, labels, policy):
    # Each family gets one target label map per definition, shared by all supplied queries.
    cohort = [replace(f, labels=labels[f.family]) for f in fs]
    bank = {}
    for wording in sp.WORDINGS:
        lengths = [len(request_words(q, wording)) for q in fs[0].qs]
        weights = sp.nearest_weights(lengths)
        packets = sp.packet_indices(fs, policy, wording, "clean")
        for rule in RULES:
            mentions, warnings = sp.membership(cohort, packets, rule)
            hit = mentions.any(axis=3)
            warn = warnings.any(axis=3)
            eligible = sp.support(cohort, rule)
            warning = sp.support(cohort, rule, warnings=True)
            require(not (hit.any(axis=2) & ~eligible).any(), "Missing source match")
            require(not (warn.any(axis=2) & ~warning).any(), "Missing source warning")
            status = populations(eligible, warning, scores(hit, weights), scores(warn, weights))
            bank[wording, rule] = (status, hit)
    return bank


def rescore(key, bank, tables):
    """Descriptive packet counts on the full primary sample, including vanished targets."""
    for wording, rule in product(sp.WORDINGS, RULES[1:]):
        original, x = bank[wording, "primary"]
        current, y = bank[wording, rule]
        base = original["coverage"][0]
        kept = current["coverage"][0]
        require(not (y & ~x).any() and not (kept & ~base).any(), "Exclusion added coverage")
        for arm, mask in (("generic", np.zeros(x.shape[1:], bool)),
                          ("matched", np.eye(x.shape[1], x.shape[2], dtype=bool)),
                          ("alternatives", ~np.eye(x.shape[1], x.shape[2], dtype=bool))):
            mask[:, -1] = arm == "generic"
            selected = base[:, :, None] & mask
            lost = selected & x & ~y
            tables["packet_rescoring"].append(dict(
                **key, wording=wording, condition=rule, arm=arm, primary_pairs=int(base.sum()),
                excluded_pairs=int((base & ~kept).sum()), presentations=int(selected.sum()),
                primary_hits=int((x & selected).sum()), remaining_hits=int((y & selected).sum()),
                lost_on_retained_pairs=int((lost & kept[:, :, None]).sum()),
                lost_on_excluded_pairs=int((lost & ~kept[:, :, None]).sum())))


def cross(key, bank, tables, draws):
    for outcome in ("coverage", "warning", "recovery", "loss"):
        entries = {k: v[0][outcome] for k, v in bank.items()}
        shared = common(entry[0] for entry in entries.values())
        for rule in RULES:
            first, second = [entries[w, rule] for w in sp.WORDINGS]
            require(np.array_equal(first[0], second[0]), "Wording changed eligibility")
            for scope, mask in (("rule", first[0]), ("all_common", shared)):
                for wording, (_, a) in zip(sp.WORDINGS, (first, second)):
                    tables["wording_rates"].append(dict(
                        **key, condition=rule, wording=wording, support=scope, outcome=outcome,
                        **counts(mask, a), **summarize(mask, a, draws)))
                tables["query_changes"].append(dict(
                    **key, condition=rule, support=scope, outcome=outcome,
                    **comparison(first[1], second[1], mask, draws)))
        for left, right in combinations(RULES, 2):
            pair = common(entries["request", r][0] for r in (left, right))
            for scope, mask in (("primary_common" if left == "primary" else "pair_common", pair),
                                ("all_common", shared)):
                gaps = {}
                for w in sp.WORDINGS:
                    a, b = [entries[w, r][1] for r in (left, right)]
                    gaps[w] = b[GAP] - a[GAP]
                    tables["measurement_changes"].append(dict(
                        **key, before=left, after=right, wording=w, support=scope,
                        outcome=outcome, **comparison(a, b, mask, draws)))
                if outcome == "coverage":
                    tables["gap_interactions"].append(dict(
                        **key, before=left, after=right, support=scope,
                        **summarize(mask, {**gaps, "change": gaps["paraphrase"]-gaps["request"]}, draws)))


def subsets(key, fs, bank, audit, tables, draws):
    groups = audit.set_index("requirement").group
    mask, a = bank["request", "primary"][0]["coverage"]
    _, b = bank["paraphrase", "primary"][0]["coverage"]
    for group in ("all", "A", "A+B", "C"):
        targets = np.array([group == "all" or groups[q] in group.split("+") for q in fs[0].qs])
        # Apply target restrictions after taking the mean over all nine alternatives.
        tables["wording_subgroups"].append(dict(
            **key, group=group, requirements=int(targets.sum()),
            **comparison(a, b, mask & targets, draws)))


def run(frame, families, stage="all"):
    tables = defaultdict(list)
    audit = audited_pairs()
    if stage in ("all", "subgroups"):
        tables["request_pairs"] = audit
    for exempt in ((False,) if stage == "subgroups" else (False, True)):
        mode = "except_stems" if exempt else "standard"
        labels, evidence, words = vocabulary.build(frame, families, exempt)
        if stage != "subgroups":
            tables["wording_evidence"].extend(evidence.assign(diagnostic=mode).to_dict("records"))
            tables["target_vocabulary"].extend(words.assign(diagnostic=mode).to_dict("records"))
        for category, fs in sp.cohorts(families):
            draws = bootstrap_weights(len(fs))
            for policy in sp.POLICIES:
                bank = score_packets(fs, labels, policy)
                k = dict(category=category, policy=policy)
                if not exempt and stage in ("all", "subgroups"):
                    subsets(k, fs, bank, audit, tables, draws)
                if stage != "subgroups":
                    key = dict(**k, diagnostic=mode)
                    cross(key, bank, tables, draws)
                    rescore(key, bank, tables)
    return {name: pd.DataFrame(rows) for name, rows in tables.items()}
