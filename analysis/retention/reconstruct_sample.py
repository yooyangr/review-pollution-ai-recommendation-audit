"""Link historical sampled rows to source records and independently replay the draw."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
import sys

import pandas as pd

from .audit_data import (
    CATEGORIES, PRIVATE, REPO, RESULTS, describe, distributions, load, metadata,
    processed_path, usable, write_table,
)

if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
from analysis.prepare_data import prepare as prepare_boxes, stable_review_id
from analysis.prepare_second_category import prepare as prepare_cards


def family_key(category, parent):
    if not parent or pd.isna(parent):
        raise ValueError("Missing parent identifier")
    return sha256(f"{category}|{parent}".encode()).hexdigest()[:20]


def row_key(category, ordinal):
    # Distinct occurrences may share a historical review ID and even an identical record.
    return sha256(f"row|{category}|{ordinal}".encode()).hexdigest()[:20]


def rebuild_catalog(category, reviews, meta):
    sizes = reviews.groupby("parent_asin").size()
    eligible = meta.loc[meta.parent_asin.isin(sizes[sizes >= 8].index)].drop_duplicates("parent_asin")
    top = eligible[eligible.title.fillna("").str.len() > 3].sort_values(
        ["rating_number", "parent_asin"], ascending=[False, True]
    ).head(60).copy()
    prefix = {"subscription_boxes": "P", "gift_cards": "G"}[category]
    top["product_id"] = [f"{prefix}{i:03d}" for i in range(1, len(top) + 1)]
    return top


def index_candidates(frame):
    index = defaultdict(list)
    for r in frame.itertuples():
        identifier = stable_review_id(r.product_id, r.user_id, r.timestamp)
        index[r.product_id, identifier].append(r)
    return index


def match(row, index):
    """Resolve the child only when *all* compatible source rows agree."""
    possible = index.get((row.product_id, row.review_id), [])
    strict = [r for r in possible
              if (r.text, r.rating, r.helpful_vote, r.verified_purchase) ==
              (row.text, row.rating, row.helpful_vote, row.verified_purchase)]
    children = {r.asin for r in strict}
    if not strict:
        status = "unmatched"
    elif any(pd.isna(c) or not c for c in children):
        status = "missing_child"
    elif len(children) > 1 or len({r.parent_asin for r in strict}) > 1:
        status = "ambiguous"
    else:
        status = "resolved"
    return status, len(possible), [r.Index for r in strict]


def reconstruct(category):
    raw, meta = load(category, fingerprints=True)
    reviews = usable(raw)
    top = rebuild_catalog(category, reviews, meta)
    masking = dict(zip(top.parent_asin, top.product_id))
    pool = reviews[reviews.parent_asin.isin(masking)].copy()
    pool["product_id"] = pool.parent_asin.map(masking)
    index = index_candidates(pool)
    sample = pd.read_csv(processed_path(category, "reviews"), keep_default_na=False)
    catalog = pd.read_csv(processed_path(category, "catalog"), keep_default_na=False)
    # Keep original source indexes so we can identify the sampled occurrence of a repeated row.
    draws = [i for _, g in pool.groupby("product_id", sort=True)
             for i in g.sample(min(20, len(g)), random_state=6323).index]
    if len(draws) != len(sample):
        raise ValueError("Sample size differs from independent replay")
    records = []
    for j, (row, i) in enumerate(zip(sample.itertuples(), draws)):
        status, n, strict = match(row, index)
        records.append(dict(
            category=category, sample_row=j, product_id=family_key(category, pool.at[i, "parent_asin"]),
            review_id=row_key(category, i), historic_review_id=row.review_id,
            child_key=sha256(f"child|{category}|{pool.at[i, 'asin']}".encode()).hexdigest()[:20]
            if status == "resolved" and i in strict else "",
            status=status, candidate_rows=n, strict_rows=len(strict), replay_agrees=i in strict,
        ))
    links = pd.DataFrame(records)
    replay = prepare_boxes if category == "subscription_boxes" else prepare_cards
    computed_catalog, computed_sample = replay()
    for actual, expected in ((catalog, computed_catalog), (sample, computed_sample)):
        pd.testing.assert_frame_equal(
            actual.reset_index(drop=True), expected.reset_index(drop=True),
            check_dtype=False, check_exact=True,
        )
    counts = dict(
        category=category, products=sample.product_id.nunique(), rows=len(sample),
        distinct_historic_ids=sample.review_id.nunique(),
        duplicate_historic_id_rows=sample.review_id.duplicated().sum(),
        duplicate_historic_id_groups=(sample.groupby("review_id").size() > 1).sum(),
        ids_multiple_products=(sample.groupby("review_id").product_id.nunique() > 1).sum(),
        ids_multiple_children=(links.groupby("historic_review_id").child_key.nunique() > 1).sum(),
        multiple_candidates=links.candidate_rows.gt(1).sum(),
        multiple_strict_matches=links.strict_rows.gt(1).sum(),
        resolved_children=links.status.eq("resolved").sum(),
        unique_children=links.loc[links.status.eq("resolved"), "child_key"].nunique(),
        unmatched=links.status.eq("unmatched").sum(),
        ambiguous=links.status.eq("ambiguous").sum(),
        missing_child=links.status.eq("missing_child").sum(),
        replay_agrees=links.replay_agrees.sum(), original_prepare_matches=True,
    )
    return counts, links, pool.loc[draws], top


def run():
    counts, links, diagnostics, dist, fields = [], [], [], [], []
    for category in CATEGORIES:
        stats, rows, sample, meta = reconstruct(category)
        counts.append(stats)
        links.append(rows)
        diagnostics.append(describe(category, "historical", sample, meta))
        dist.extend(distributions(category, "historical", sample))
        fields.extend(metadata(category, "historical", meta))
    write_table(counts, RESULTS / "audit_reconstruction.csv")
    write_table(diagnostics, RESULTS / "audit_original_counts.csv")
    write_table(dist, RESULTS / "audit_original_distributions.csv")
    write_table(fields, RESULTS / "audit_original_metadata.csv")
    mapping = pd.concat(links, ignore_index=True)
    if (mapping.status.ne("resolved").any() or not mapping.replay_agrees.all()
            or mapping.review_id.duplicated().any()):
        raise ValueError("Unresolved source link or replay disagreement. Check audit_reconstruction.csv.")
    write_table(mapping, PRIVATE / "sample_links.csv")
    return counts
