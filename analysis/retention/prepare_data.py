"""Prepare anonymous family pools, retaining flags for duplicate sensitivity checks."""

from __future__ import annotations

from hashlib import sha256

import pandas as pd

from .audit_data import (
    CATEGORIES, PRIVATE, RESULTS, load, near_key, normalized, usable, write_table,
)
from .reconstruct_sample import family_key, row_key


def split_for(product_id, historical, seed=6323):
    """Reserve all previously studied families for development, then hash the rest."""
    value = int(sha256(f"{seed}|{product_id}".encode()).hexdigest()[:16], 16)
    return "dev" if historical or value < 2**62 else "test"


def mark_duplicates(frame):
    # Prefer the sampled occurrence for continuity, then the earliest raw file position.
    data = frame.sort_values("original", ascending=False, kind="stable").copy()
    data["_norm"] = data.text.map(normalized)
    data["_near"] = data._norm.map(near_key)
    data["keep"] = ~data.duplicated(["product_id", "_norm"])
    data["near_keep"] = data.keep & ~data.duplicated(["product_id", "_near"])
    return data.sort_index()


def flag_overlap(data):
    """Flag shared wordings across *all* development and evaluation categories."""
    out = data.copy()
    out["shared"] = out.groupby("_norm").split.transform("nunique") > 1
    out["near_shared"] = out.groupby("_near").split.transform("nunique") > 1
    return out


def prepare(category, mapping):
    raw, meta = load(category)
    filtered = usable(raw)
    counts = []

    def stage(label, df):
        counts.append(dict(category=category, stage=label, rows=len(df),
                           parents=df.parent_asin.nunique(), children=df.asin.nunique()))
        return df

    stage("raw", raw)
    stage("length_screen", filtered)
    valid = stage("valid_fields", filtered.loc[
        filtered.parent_asin.notna() & filtered.rating.between(1, 5)
        & filtered.verified_purchase.notna() & filtered.helpful_vote.notna()
        & filtered.text.str.strip().ne("")
    ])
    top = meta.drop_duplicates("parent_asin").set_index("parent_asin")
    top = top.loc[top.title.fillna("").str.len() > 3]
    product_text = (top.title + " " + top.features.map(
        lambda v: " ".join(v) if isinstance(v, list) else ""
    )).str.strip()
    valid = stage("metadata_title", valid.loc[valid.parent_asin.isin(top.index)])
    valid = stage("min_3_raw", valid[valid.groupby("parent_asin").text.transform("size") >= 3]).copy()
    valid["category"] = category
    valid["product_id"] = valid.parent_asin.map({
        p: family_key(category, p) for p in valid.parent_asin.unique()
    })
    if valid.product_id.nunique() != valid.parent_asin.nunique():
        raise ValueError("Product key collision")
    valid["review_id"] = [row_key(category, i) for i in valid.index]
    valid["product_text"] = valid.parent_asin.map(product_text)
    valid["original"] = valid.review_id.isin(mapping.review_id)
    observed = valid.loc[valid.original].set_index("review_id").product_id.sort_index()
    expected = mapping.set_index("review_id").product_id.sort_index()
    if not observed.equals(expected):
        raise ValueError("Original sample membership mismatch. Rerun reconstruction.")
    valid["split"] = valid.product_id.map({
        key: split_for(key, old) for key, old in valid.groupby("product_id").original.any().items()
    })
    data = mark_duplicates(valid)
    stage("deduplicated", data[data.keep])
    return data[[
        "category", "product_id", "review_id", "text", "rating", "helpful_vote",
        "verified_purchase", "product_text", "original", "keep", "near_keep", "split",
        "_norm", "_near", "user_id", "asin",
    ]], counts


def partition_counts(data):
    """Give denominators before and after the cross-partition wording exclusion."""
    for (category, split), frame in data.groupby(["category", "split"]):
        clean = frame.loc[frame.keep]
        decontaminated = clean[~clean.shared] if split == "dev" else clean
        for label, rows in (
            ("all", frame), ("original", frame[frame.original]),
            ("original_deduplicated", frame[frame.original & frame.keep]),
            ("deduplicated", clean), ("deduplicated_no_dev_overlap", decontaminated),
        ):
            for minimum in (1, 3, 8, 10, 20):
                group = rows[rows.groupby("product_id").text.transform("size") >= minimum]
                yield dict(
                    category=category, split=split, population=label, minimum=minimum,
                    families=group.product_id.nunique(), children=group.asin.nunique(),
                    rows=len(group), rows_over_420=group.text.str.len().gt(420).sum(),
                    verified=group.verified_purchase.eq(True).sum(),
                    original=group.original.sum(), shared_rows=group.shared.sum(),
                    shared_keys=group.loc[group.shared, "_norm"].nunique(),
                    shared_near_rows=group.near_shared.sum(),
                    shared_near_keys=group.loc[group.near_shared, "_near"].nunique(),
                )


def overlap_counts(data):
    """Inspect linked units across the two parts of the primary sample."""
    kept = data[data.keep & (~data.shared | data.split.eq("test"))]
    primary = kept[kept.groupby("product_id").text.transform("size") >= 8]
    for category in (*CATEGORIES, "both"):
        for label, rows in (("all", data), ("primary", primary)):
            part = rows if category == "both" else rows[rows.category == category]
            dev = part[part.split == "dev"]
            test = part[part.split == "test"]
            for key in ("product_id", "review_id", "asin", "user_id", "text", "_norm", "_near"):
                common = set(dev[key].dropna()) & set(test[key].dropna())
                if (key in ("product_id", "review_id", "asin") or
                        (label == "primary" and key in ("text", "_norm"))) and common:
                    raise ValueError(f"Partition overlap for {key}")
                yield dict(
                    category=category, population=label, key=key.lstrip("_"),
                    distinct_dev=dev[key].nunique(), distinct_test=test[key].nunique(),
                    common=len(common), dev_rows=dev[key].isin(common).sum(),
                    test_rows=test[key].isin(common).sum(),
                )


def run():
    links = pd.read_csv(PRIVATE / "sample_links.csv", dtype={"review_id": str, "product_id": str})
    frames, flow = [], []
    for category in CATEGORIES:
        part, counts = prepare(category, links[links.category == category])
        frames.append(part)
        flow.extend(counts)
    pools = flag_overlap(pd.concat(frames, ignore_index=True))
    if pools.review_id.duplicated().any() or pools.loc[pools.original, "split"].ne("dev").any():
        raise ValueError("Invalid row IDs or historical family in the evaluation split")
    write_table(flow, RESULTS / "audit_eligibility.csv")
    write_table(list(partition_counts(pools)), RESULTS / "audit_partitions.csv")
    write_table(list(overlap_counts(pools)), RESULTS / "audit_overlap.csv")
    release = pools.drop(columns=["_norm", "_near", "user_id", "asin"])
    write_table(release, PRIVATE / "pools.csv.gz")
    return flow
