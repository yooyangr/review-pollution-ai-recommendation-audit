"""Matched family estimates, descriptive heterogeneity and policy selection."""
from functools import lru_cache
from itertools import combinations
import warnings

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .common import PLAN, DESIGN, SEED, PRIVATE, table

GRID = {"lexical" if x == 0 else "hybrid" if x == 1 else f"blend{x:.1f}":x
        for x in DESIGN["strengths"]}
METHODS = ["lexical","provenance","coordination","hybrid","aware","aware_hybrid","random"]
METRICS = ("oer rer gap warning coverage covered warning_coverage recall precision omission "
           "baseline_warning_loss lost_all new lost net exposed synthetic_share retained removed added "
           "found_full found_r outside_window warning_outside types_kept types_lost types_new "
           "type_replaced redundant same_direction from_new").split()


def load():
    df = pd.read_csv(PRIVATE/"panels.csv.gz", dtype={
        k:"category" for k in ["sample","category","attack","requirement","method"]})
    # String keys keep all grouped tables restricted to observed cells.
    for k in ["sample","category","attack","requirement","method"]:
        df[k] = df[k].astype(object)
    return df


@lru_cache(maxsize=10)
def indices(n):
    return np.random.default_rng(SEED).integers(0, n, size=(PLAN["draws"], n))


def interval(column):
    x = np.array(column, float)
    if np.isfinite(x).sum() < PLAN["min_clusters"]:
        return np.nan, np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        draws = np.nanmean(x[indices(len(x))], axis=1)
    return np.nanpercentile(draws, [2.5,97.5])


def family_means(d, fields):
    return d.groupby("family", sort=True)[fields].mean()


def aggregate(d, keys, metrics, uncertainty=()):
    groups = d.groupby([*keys,"family"], sort=True)[metrics].mean().reset_index()
    means = groups.groupby(keys)[metrics].mean()
    n = groups.groupby(keys)[metrics].count().add_prefix("n_")
    tasks = d.groupby(keys)[metrics].count().add_prefix("rows_")
    out = means.join(n).join(tasks)
    if uncertainty:
        for key, g in groups.groupby(keys):
            for col in uncertainty:
                out.loc[key, [f"{col}_lo",f"{col}_hi"]] = interval(g[col])
    return out.reset_index()


def summarize(d):
    d["condition"] = np.where(d.attack.eq("clean"), "clean", "polluted")
    group = ["sample","category","condition","method"]
    out = aggregate(d, group, METRICS)
    out["comparison"] = np.where(out.method.str.startswith("aware"),"B","A")
    out["strength"] = out.method.map(GRID)
    table("policies", out)
    micro = d.groupby(group)[("slots retained base_r kept_r base_w kept_w pool_r found_r "
                             "pool_w found_w new lost net synthetic types_lost types_new "
                             "same_direction from_new outside_window warning_outside").split()].sum()
    for metric, top, bottom in [("oer","retained","slots"),("rer","kept_r","base_r"),
                                 ("warning","kept_w","base_w"),("recall","found_r","pool_r"),
                                 ("precision","found_r","slots"),("warning_recall","found_w","pool_w")]:
        micro[metric] = micro[top] / micro[bottom].replace(0,np.nan)
    table("pooled_counts", micro.reset_index())
    clean = d[d.condition.eq("clean")]
    test = clean[clean["sample"] == "test"]
    table("by_requirement", aggregate(clean, ["sample","category","requirement","method"], METRICS))
    table("attack_effects", aggregate(d[d.condition.eq("polluted")],
          ["sample","category","attack","method"], ["exposed","synthetic_share","oer","rer","coverage","warning"]))
    unc = ["oer","rer","gap","coverage","warning","warning_coverage","net"]
    table("uncertainty", aggregate(test, ["category","method"], unc, unc))
    table("exposure_uncertainty", aggregate(d[(d.condition=="polluted")&(d["sample"]=="test")],
          ["category","method"], ["exposed","synthetic_share"],["exposed","synthetic_share"]))
    return clean, test


def agreement(clean, test):
    gaps, conditional, associations, pairs = [], [], [], []
    for (cat,method), group in test.groupby(["category","method"]):
        x = family_means(group.assign(paired=group.oer.where(group.rer.notna())), ["paired","rer","gap"])
        low, high = interval(x.gap)
        v = x.gap.dropna().round(12)
        spread = group.groupby("family").rer.agg(["min","max","count"])
        multiple = spread[spread["count"] >= 2]
        gaps.append(dict(category=cat, method=method, families=len(x), valid=len(v),
                         tasks=len(group), valid_tasks=group.rer.count(), undefined=group.rer.isna().sum(),
                         paired_oer=x.paired.mean(), rer=x.rer.mean(), mean_gap=v.mean(), low=low, high=high,
                         median=v.median(), p05=v.quantile(.05), p25=v.quantile(.25), p75=v.quantile(.75),
                         p95=v.quantile(.95), positive=(v>0).mean(), negative=(v<0).mean(), zero=(v==0).mean(),
                         two_plus=len(multiple), differing=(multiple["max"]>multiple["min"]).sum(),
                         complete_losses=group.rer.eq(0).sum(), gains=group.net.gt(0).sum(),
                         declines=group.net.lt(0).sum()))
        if method != "hybrid":
            continue
        train = clean[(clean["sample"]=="dev") & (clean.category==cat) & (clean.method==method)]
        fit = family_means(train,["oer","rer"]).dropna()
        mapping = fit.groupby("oer").rer.mean()
        valid = x.dropna()
        pred = valid.paired.map(mapping).fillna(fit.rer.mean())
        varying = valid.paired.nunique()>1 and valid.rer.nunique()>1
        associations.append(dict(category=cat, n=len(valid), train=len(fit),
                            pearson=valid.paired.corr(valid.rer) if varying else np.nan,
                            spearman=spearmanr(valid.paired,valid.rer).statistic if varying else np.nan,
                            identity_mae=valid.gap.abs().mean(),
                            calibrated_mae=(pred-valid.rer).abs().mean(),
                            constant_mae=(valid.rer-fit.rer.mean()).abs().mean()))
        for level, a in valid.groupby("paired"):
            conditional.append(dict(category=cat, oer=level, families=len(a), mean_rer=a.rer.mean(),
                                    min_rer=a.rer.min(), max_rer=a.rer.max(), sd=a.rer.std(),
                                    dev_prediction=mapping.get(level, fit.rer.mean())))
    for cat, group in test[test.method.isin(METHODS)].groupby("category"):
        panel = group.pivot(index=["family","requirement"], columns="method", values=["oer","rer"])
        for first, second in combinations(METHODS, 2):
            equal = panel.oer[first].eq(panel.oer[second])
            delta = (panel.rer[first]-panel.rer[second])[equal].dropna()
            pairs.append(dict(category=cat,first=first,second=second,exact_oer_pairs=len(delta),
                              different_rer=(delta!=0).sum(),families=delta.index.get_level_values(0).nunique(),
                              mean_abs=delta.abs().groupby(level=0).mean().mean()))
    table("gaps", gaps)
    table("predictive_check",associations)
    table("conditional_retention",conditional)
    table("equal_overlap", pairs)


def paired(d):
    rows = []
    for (cat, cond), frame in d[(d["sample"]=="test")&d.method.isin(METHODS)].groupby(["category","condition"]):
        x = frame.groupby(["family","method"])[["coverage","warning_coverage","exposed","rer","oer"]].mean().unstack()
        for new, base in [("aware","lexical"),("aware_hybrid","hybrid"),("hybrid","lexical")]:
            for m in (["exposed","coverage"] if cond=="polluted" else ["coverage","warning_coverage","rer","oer"]):
                diff = x[m][new] - x[m][base]
                lo, hi = interval(diff)
                rows.append(dict(category=cat,condition=cond,reference=base,alternative=new,metric=m,
                                 n=diff.count(),reference_mean=x[m][base].mean(),alternative_mean=x[m][new].mean(),
                                 difference=diff.mean(),low=lo,high=hi))
    table("paired_changes", rows)


def choose(curve, field, threshold):
    ok = curve[curve[field].ge(threshold-1e-12)]
    if ok.empty:
        return None
    return ok.sort_values(["exposure","strength"]).iloc[0].strength


def operating(d):
    rows, outputs = [], []
    keep = d[d.method.isin(GRID) & d["sample"].isin(["dev","test"])]
    for (sample, cat, method), g in keep.groupby(["sample","category","method"]):
        clean = g[g.attack=="clean"]
        x = family_means(clean, ["oer","rer","warning_coverage","warning","coverage","net"])
        req = clean.groupby("requirement").rer.mean()
        rows.append(dict(sample=sample, category=cat, strength=GRID[method],
                         exposure=g.loc[g.attack!="clean"].groupby("family").exposed.mean().mean(),
                         **x.mean().to_dict(), families=len(x), valid_rer=x.rer.count(),
                         valid_wc=x.warning_coverage.count(), min_rer=req.min(skipna=False),
                         defined_requests=req.count(), below_95=req.lt(.95-1e-12).sum(),
                         below_80=req.lt(.80-1e-12).sum()))
    curves = pd.DataFrame(rows).sort_values(["sample","category","strength"])
    table("strength", curves)
    dev = curves[curves["sample"]=="dev"]
    test = curves[curves["sample"]=="test"]
    joint = dev.groupby("strength").agg(
        {k:(lambda s:s.min(skipna=False)) for k in ("oer","rer","min_rer","warning_coverage")})
    joint["exposure"] = dev.groupby("strength").exposure.mean()
    options = [(m,t) for t in PLAN["thresholds"] for m in ["oer","rer","min_rer"]]
    options += [("warning_coverage", PLAN["warning_target"])]
    for source, subset in [*dev.groupby("category"), ("both",joint.reset_index())]:
        for field,t in options:
            choice = choose(subset,field,t)
            for dest, check in test.groupby("category"):
                row = dict(source=source, target=dest, objective=field, threshold=t, feasible_dev=choice is not None)
                if choice is not None:
                    r = check[check.strength==choice].iloc[0]
                    row.update(r.drop(["sample","category"]).to_dict())
                    row.update(dev_objective=subset.loc[subset.strength==choice,field].iloc[0],
                               met=bool(r[field]>=t-1e-12), rer_met=bool(r.rer>=t-1e-12))
                outputs.append(row)
    table("operating_points",outputs)
    table("historical_settings",test[test.strength.isin([.3,.9])])
    table("shape_check", monotonicity(keep[(keep["sample"]=="test") & (keep.attack=="clean")]))


def monotonicity(d):
    for cat, group in d.groupby("category"):
        for metric in ["rer","warning","coverage","oer"]:
            a = group.pivot(index=["family","requirement"], columns="method", values=metric)[list(GRID)].dropna()
            delta = np.diff(a.to_numpy(), axis=1)
            rise, fall = (delta>1e-10).any(1), (delta < -1e-10).any(1)
            yield dict(category=cat, metric=metric, families=a.index.get_level_values(0).nunique(),
                       paths=len(a), rising_only=sum(rise & ~fall), falling_only=sum(fall & ~rise),
                       unchanged=sum(~rise & ~fall), both=sum(rise & fall))


def strata(test):
    data = test.copy()
    data["support"] = pd.cut(data.n,[0,14,49,np.inf],labels=["8-14","15-49","50+"]).astype(str)
    data["length"] = pd.cut(data.avg_length,[0,100,250,np.inf],labels=["<=100","101-250","251+"]).astype(str)
    data["redundancy"] = pd.cut(data.pool_r,[-1,0,1,2,np.inf],labels=["absent","one","two","three_plus"]).astype(str)
    out = []
    for key in ["support","length","redundancy"]:
        frame = aggregate(data,["category","method",key],
                          ["oer","rer","coverage","warning","lost_all","net","gap"])
        out.append(frame.rename(columns={key:"level"}).assign(factor=key))
    table("strata",pd.concat(out, ignore_index=True))


def review_flow():
    """Count each held-out review once per role, then separately by matching need."""
    roles = pd.read_csv(PRIVATE/"selection.csv.gz").rename(
        columns={"product_id":"family","review_id":"review"})
    reviews = pd.read_csv(PRIVATE/"pools.csv.gz",usecols=[
        "category","review_id","text","verified_purchase"],keep_default_na=False)
    reviews["truncated"] = reviews.text.str.len() > DESIGN["budget"]
    chosen = roles.merge(reviews.drop(columns="text"),left_on="review",right_on="review_id",validate="1:1")
    found = pd.read_csv(PRIVATE/"claims.csv.gz",usecols=[
        "review","requirement","direction","budget"])
    rows = []
    for (category,role), group in chosen.groupby(["category","role"]):
        for budget, g in found[found.review.isin(group.review)].groupby("budget"):
            warning = g[g.direction.isin(["negative","mixed"])]
            rows.append(dict(category=category, role=role, budget=budget, families=group.family.nunique(),
                             reviews=len(group), verified=group.verified_purchase.sum(),
                             truncated=group.truncated.sum(), mentions=g.review.nunique(),
                             warnings=warning.review.nunique(), clauses=len(g),
                             matches=len(g.drop_duplicates(["requirement","review"]))))
    table("review_flow",rows)


def run():
    review_flow()
    d = load()
    clean,test = summarize(d)
    agreement(clean,test)
    paired(d)
    operating(d)
    strata(test)
