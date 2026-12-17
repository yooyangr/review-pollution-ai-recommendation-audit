"""Sensitivity on clean evaluation families. Only one dimension changes per row."""

import pandas as pd

from .common import DESIGN, PLAN, table
from .analyze_results import aggregate
from .additional_checks import topic_check, full_population
from .evaluate_retention import Labels, DIRECTIONS, measures
from .label_evidence import requirements
from .retrieval_methods import Ranking, attributes, words
from .run_experiment import pools

POLICIES = ("lexical","hybrid","aware","aware_hybrid")
FIELDS = "oer rer gap coverage warning warning_coverage recall precision lost_all net new lost".split()


def score(scenario, data, ranks, labels, rows, cat, family, subset=None):
    fixed, aware = ranks
    for q, by_id in labels.by_q.items():
        matches = by_id if subset is None else {i:v for i,v in by_id.items() if subset(rows[i], v)}
        warnings = labels.warn[q] & matches.keys()
        for name in POLICIES:
            chosen = (aware[q] if name.startswith("aware") else fixed)[name]
            m = measures(fixed["lexical"],chosen,len(rows),matches,warnings)
            data.append([cat,family,scenario,name,q,len(rows),*(m[key] for key in FIELDS)])


def run():
    full_population()
    frame = pools().query("split == 'test'")
    data, controls = [], []
    for family, group in frame.groupby("product_id"):
        cat = group.category.iloc[0]
        qs = requirements(cat)
        description = words(group.product_text.iloc[0])
        cache = {}
        def build(g, reverse=False):
            rows = list(g.itertuples(index=False))
            for r in rows:
                if r.review_id not in cache:
                    cache[r.review_id] = attributes(r,description)
            return rows, Ranking([cache[r.review_id] for r in rows],cat,reverse)
        main = group[group.keep]
        if len(main) < min(PLAN["minima"]):
            continue
        rows, ranking = build(main)
        labels = Labels(rows,cat)
        fixed = ranking.ranks(DESIGN["k"],qs,False)
        def compare(tag, ranks=fixed, lab=labels, subset=None, records=rows):
            score(tag,data,ranks,lab,records,cat,family,subset)
        for minimum in PLAN["minima"]:
            if len(rows) >= minimum:
                compare(f"min_{minimum}")
        if len(rows) < DESIGN["min_reviews"]:
            continue
        controls.append(dict(category=cat, reviews=len(rows), hits=len(labels.control),
                             families_with_hit=int(bool(labels.control)),families=1))
        if len(rows) >= max(PLAN["depths"]):
            for k in PLAN["depths"]:
                compare(f"depth_{k}", ranking.ranks(k,qs,False))
        for window in PLAN["budgets"]:
            compare(f"window_{window}",lab=labels if window==420 else Labels(rows, cat, window))
        compare("broad", lab=Labels(rows,cat,broad=True))
        compare("no_negation", lab=Labels(rows,cat,negate=False))
        compare("no_shared_terms", lab=Labels(rows,cat,disjoint=True))
        compare("no_shared_terms_except_stems",lab=topic_check(rows,cat))
        compare("paraphrase",ranking.ranks(3,qs,False,"paraphrase"))
        for direction in DIRECTIONS:
            compare(direction,subset=lambda r,v: v==direction)
        for flag in [True, False]:
            compare("verified" if flag else "unverified",subset=lambda r,v: r.verified_purchase==flag)
        _, reverse = build(main,True)
        compare("reverse_tie",reverse.ranks(3,qs,False))
        for name, subset in [("duplicates",group),("near",group[group.near_keep]),
                             ("no_cross_split",main[~main.near_shared])]:
            if len(subset)<8:
                continue
            compare(name+"_matched", fixed)
            other, order = build(subset)
            compare(name,order.ranks(3,qs,False),Labels(other,cat),records=other)
    df = pd.DataFrame(data,columns=["category","family","scenario","method","requirement","pool",*FIELDS])
    columns = ["category","scenario","method"]
    result = aggregate(df,columns,FIELDS)
    counts = df.drop_duplicates([*columns,"family"]).groupby(columns).pool.sum().rename("reviews")
    table("robustness",result.join(counts,on=columns))
    table("negative_control", pd.DataFrame(controls).groupby("category",as_index=False).sum())
