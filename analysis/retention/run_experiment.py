"""Matched family panels. Fixed requests and request expansion never share a score."""
import csv
import gzip
from contextlib import contextmanager, ExitStack
from collections import Counter
from statistics import mean

import pandas as pd

from .common import PRIVATE, DESIGN, table, atomic, write_table
from .evaluate_retention import Labels, DIRECTIONS, measures
from .label_evidence import requirements
from .retrieval_methods import Ranking, attributes, words, injections, ATTACKS


def pools():
    frame = pd.read_csv(PRIVATE / "pools.csv.gz", keep_default_na=False)
    assert frame.review_id.is_unique and frame.groupby("product_id").split.nunique().max() == 1
    assert not (frame.original & frame.split.eq("test")).any()
    return frame


def select(frame, sample, minimum=8):
    if sample == "original":
        d = frame[frame.original]
    else:
        d = frame[(frame.split == sample) & frame.keep]
        if sample == "dev":
            d = d[~d.shared]
    return d[d.groupby("product_id").text.transform("size") >= minimum]


@contextmanager
def writer(name):
    with atomic(PRIVATE / f"{name}.csv.gz") as path:
        with gzip.open(path, "wt", encoding="utf-8", compresslevel=2, newline="") as out:
            yield csv.writer(out, lineterminator="\n")


def describe(category, sample, pid, rows, q, labels, full):
    visible = labels.by_q[q]
    alltext = full.by_q[q]
    hits = Counter(visible.values())
    return dict(category=category, sample=sample, product_id=pid, requirement=q,
                pool=len(rows), full=len(alltext), visible=len(visible),
                full_w=len(full.warn[q]), visible_w=len(labels.warn[q]),
                hidden=len(alltext.keys() - visible.keys()),
                hidden_w=len(full.warn[q] - labels.warn[q]),
                new_after_cut=len(visible.keys() - alltext.keys()),
                control=len(labels.control),
                **{d: hits[d] for d in DIRECTIONS})


def family(group, sample, output, slots, log):
    rows = list(group.itertuples(index=False))
    n = len(rows)
    pid, category = rows[0].product_id, rows[0].category
    avg_len = round(mean(len(r.text) for r in rows), 3)
    qs = requirements(category)
    product = words(rows[0].product_text)
    features = [attributes(r, product) for r in rows]
    k = DESIGN["k"]
    labels = Labels(rows, category, DESIGN["budget"], log=log if sample != "original" else None)
    full = Labels(rows, category, 2000, log=log if sample != "original" else None)
    info, selections = [], []
    for attack in ["clean", *ATTACKS]:
        extra = [] if attack == "clean" else [
            attributes(r, product) for r in injections(category, attack)]
        rank = Ranking(features + extra, category)
        common, aware = rank.ranks(k, qs)
        if attack == "clean":
            base = common["lexical"]
            for q in qs:
                info.append(describe(category, sample, pid, rows, q, labels, full))
            if sample == "test":
                for i in sorted(set(base) | set(common["hybrid"])):
                    role = "added" if i not in base else "removed" if i not in common["hybrid"] else "retained"
                    selections.append((pid, rows[i].review_id, role))
        for q in qs:
            v, w = labels.by_q[q], labels.warn[q]
            for method, chosen in (common | aware[q]).items():
                m = measures(base, chosen, n, v, w)
                m["found_full"] = len(set(chosen) & full.by_q[q].keys())
                m["outside_window"] = sum(i in full.by_q[q] and i not in v for i in chosen)
                m["warning_outside"] = sum(i in full.warn[q] and i not in w for i in chosen)
                if not slots:
                    slots.extend(["sample", "category", "family", "n", "avg_length", "attack",
                                  "requirement", "method", *m])
                    output.writerow(slots)
                output.writerow([sample, category, pid, n, avg_len, attack, q, method, *m.values()])
    return info, selections


def run(pilot=False):
    data = pools()
    counts, info, selections, slots = [], [], [], []
    name = "pilot" if pilot else "panels"
    with ExitStack() as stack:
        out = stack.enter_context(writer(name))
        log = None if pilot else stack.enter_context(writer("claims"))
        if log:
            log.writerow(["family", "review", "budget", "requirement", "span", "direction",
                          "experience", "relevance", "uncertainty", "source"])
        for sample in (["dev"] if pilot else ["original", "dev", "test"]):
            d = select(data, sample, 3 if sample == "original" else DESIGN["min_reviews"])
            for cat, subset in d.groupby("category"):
                groups = subset.groupby("product_id")
                keys = sorted(groups.groups)
                if pilot:
                    keys = sorted(groups.size().loc[lambda x: x <= 100].index)[:12]
                print(name, sample, cat, len(keys), flush=True)
                for pid in keys:
                    group = groups.get_group(pid)
                    stats, membership = family(group, sample, out, slots, log)
                    info.extend(stats)
                    selections.extend(membership)
                counts.append(dict(sample=sample, category=cat, families=len(keys),
                                   reviews=int(groups.size().loc[keys].sum()),
                                   requests=len(requirements(cat)), tasks=len(keys)*len(requirements(cat))))
    if pilot:
        check = pd.read_csv(PRIVATE / "pilot.csv.gz")
        assert set(check["sample"]) == {"dev"}
        assert (check.kept_r + check.lost == check.base_r).all()
        assert (check.found_r + check.synthetic <= check.slots).all()
        assert (check.rer.isna() == check.base_r.eq(0)).all()
        assert not check.duplicated(["family", "requirement", "method", "attack"]).any()
        assert check.groupby(["family","requirement","attack"]).size().eq(16).all()
        base = check.query("attack=='clean' and method=='lexical'")
        assert base.oer.eq(1).all() and base.rer.dropna().eq(1).all()
        print(base.groupby("category")[["pool_r","base_r","base_w","outside_window"]].sum())
        return
    table("samples", counts)
    write_table(pd.DataFrame(selections, columns=["product_id","review_id","role"]), PRIVATE/"selection.csv.gz")
    df = pd.DataFrame(info).drop_duplicates(["product_id","requirement","sample"])
    df["available"] = df.visible.gt(0)
    df["warning_available"] = df.visible_w.gt(0)
    df["matched_two"] = df.groupby(["product_id","sample"]).available.transform("sum").ge(2)
    df["families"] = 1
    table("attributes", df.drop(columns="product_id").groupby(
        ["sample","category","requirement"], as_index=False).sum())
