"""Independent arithmetic on membership and clause records, plus release checks."""
import datetime
import hashlib
import json
import platform
from importlib.metadata import version
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

from .common import (RESULTS, PRIVATE, REPO, PLAN, DESIGN, SEED, REQUESTS,
                     digest, save_json, table)
from .analyze_results import load, GRID, METHODS
from .retrieval_methods import ATTACKS


def checksum(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def verify_freeze():
    saved = json.loads((RESULTS/"design_freeze.json").read_text())
    for path, record in saved.items():
        if checksum(REPO/path) != record.get("current_lf_sha256", record["lf_sha256"]):
            raise ValueError(f"File differs from the recorded design or documented layout revision: {path}")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def csv(name):
    return pd.read_csv(RESULTS/f"{name}.csv")


def verify_counts(d):
    unique = ["sample","family","requirement","attack","method"]
    check(not d.duplicated(unique).any(),"Duplicate panel")
    check(set(d.method)==set(GRID)|set(METHODS), "Missing method")
    check(set(d.attack)==set(ATTACKS)|{"clean"}, "Missing condition")
    expected = csv("samples").tasks.sum()*d.method.nunique()*d.attack.nunique()
    check(len(d)==expected,"Incomplete panel")
    check(d.rer.isna().equals(d.base_r.eq(0)), "RER denominator")
    check(d.warning.isna().equals(d.base_w.eq(0)), "Warning denominator")
    check((d.found_r + d.synthetic <= d.slots).all(), "Synthetic contamination")
    check((d.kept_r+d.lost==d.base_r).all() and (d.net==d.found_r-d.base_r).all(), "Flow")
    check((d.slots==DESIGN["k"]).all() and (d.synthetic[d.attack=="clean"]==0).all(),"Budget")
    check((d.loc[d["sample"].eq("test"),"family"].isin(
        d.loc[d["sample"]!="test","family"])).sum()==0, "Family leakage")
    overlap = csv("audit_overlap")
    cross = overlap[(overlap.population=="primary") & overlap.key.isin(["product_id","review_id","asin","norm"])]
    check(not cross.empty and cross.common.sum()==0, "Exclusion not applied")
    check(all(x in {"True","reconstructed_only"} for x in csv("historical_checks").matched.astype(str)),
          "Historical checks")
    clean = d[(d["sample"]=="test") & (d.attack=="clean") & (d.method=="hybrid")]
    roles = pd.read_csv(PRIVATE/"selection.csv.gz").rename(columns={"product_id":"family","review_id":"review"})
    claims = pd.read_csv(PRIVATE/"claims.csv.gz",usecols=["family","review","budget","requirement","direction"])
    labels = claims[claims.budget==DESIGN["budget"]].copy()
    labels["warning"] = labels.direction.isin(["mixed","negative"])
    ids = ["family","review","requirement"]
    hit = labels.groupby(ids, as_index=False).warning.max().merge(roles,on=["family","review"])
    key = ["family","requirement"]
    a = clean.set_index(key).sort_index()
    def count_by_role(x):
        return x.groupby([*key,"role"]).size().unstack("role").reindex(
            index=a.index,columns=["added","removed","retained"]).fillna(0)
    r = count_by_role(hit)
    w = count_by_role(hit[hit.warning])
    slots = roles.groupby("family").role.value_counts().unstack(fill_value=0)
    oer = a.index.get_level_values(0).map(slots.retained/DESIGN["k"]).to_numpy()
    rer = r.retained/(r.retained + r.removed)
    denominator = labels.drop_duplicates(ids).groupby(key).size().reindex(a.index)
    checks = dict(oer=oer,rer=rer,gap=oer-rer,warning=w.retained/(w.retained+w.removed),
                  precision=(r.retained+r.added)/DESIGN["k"],recall=(r.retained+r.added)/denominator,
                  lost=r.removed,new=r.added,net=r.added-r.removed)
    for name, expected_values in checks.items():
        np.testing.assert_allclose(a[name],expected_values,atol=1e-12,equal_nan=True)
    for category, frame in clean.groupby("category"):
        result = csv("gaps").query("method=='hybrid' and category==@category").iloc[0]
        avg = frame.groupby("family").gap.mean()
        np.testing.assert_allclose(result.mean_gap,avg.mean(),atol=1e-9)
        check(result.valid==avg.count(),"Paired sample mismatch")
    for name in ["strength","coverage","replacement","retention_gap","truncation"]:
        ET.parse(REPO/"figures"/"retention"/(name+".svg"))
    return len(a)*len(checks)


def run():
    verify_freeze()
    data=load()
    checks=verify_counts(data)
    fields = [col for col in data if col not in
              {"category","family","attack","requirement","sample","method","n","avg_length"}]
    counts=data.groupby(["sample","category","attack","method"])[fields].count().reset_index()
    table("valid_rows", counts)
    summary=csv("samples")
    main=summary[summary["sample"]!="original"]
    held=summary[summary["sample"]=="test"]
    sources=csv("audit_sources")
    raw=int(csv("audit_counts").query("population=='raw'").rows.sum())
    code=[REPO/"analysis/run_evidence_retention.py", *sorted((REPO/"analysis/retention").glob("*.py"))]
    config=sorted((REPO/"configs/retention").glob("*.json"))
    hashes={f.relative_to(REPO).as_posix():checksum(f) for f in [*code,*config]}
    totals={k:int(v) for k,v in data.groupby("sample").size().items()}
    manifest=dict(date_utc=datetime.datetime.now(datetime.timezone.utc).date().isoformat(),
         dataset="Amazon Reviews 2023",inputs=dict(zip(sources.file,sources.sha256)),
         tasks={p.name:digest(p) for p in (REPO/"tasks").glob("retrieval*.jsonl")},
         historical_base="2f715329addc3d8ce55d9246b8797792cc7ef254",
         script_version=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest(),
         lf_sha256=hashes,seed=SEED,design=DESIGN,analysis=PLAN,
         packages={k:version(k) for k in ["pandas","numpy","matplotlib","scipy"]},
         python=platform.python_version(),sampling=summary.to_dict("records"),
         eligible_families=int(main.families.sum()),evaluation_clusters=int(held.families.sum()),
         requests=len(REQUESTS),excluded_raw_rows=raw-int(main.reviews.sum()),
         excluded_detail=["audit_eligibility.csv","audit_partitions.csv"],
         scoring_rows=totals, policy_settings=int(data.method.nunique()),
         conditions_per_setting=int(data.attack.nunique()),independent_unit="parent product family",
         review_measure="visible rule matches and clause polarity proxies",
         inference="paired within-family means, family percentile bootstrap, descriptive strata",
         denominators=["valid_rows.csv","policies.csv","by_requirement.csv","gaps.csv"],
         independent_numeric_checks=checks, completed=["frozen packet replay", "fixed retrieval", "request expansion",
             "filter strength", "sensitivity", "blind sample"],
         unavailable=["human validation","substantive equivalence","shopper outcomes"],
         random_diagnostic="For polluted random exposure use random_reference.csv, not the shared-ID draw.",
         outputs={p.name:checksum(p) for p in sorted(RESULTS.glob("*.csv"))})
    save_json(RESULTS/"manifest.json",manifest)
    print("Independent values checked:",checks,"Scoring rows:",totals)
