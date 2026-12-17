"""Draw a blinded review/request sample. Human data enter only on explicit ingestion."""

from __future__ import annotations

import argparse
import hashlib
from collections import defaultdict
from itertools import product

import pandas as pd

from .audit_data import PRIVATE, RESULTS, write_table
from .common import DESIGN, REQUESTS, SEED
from .evaluate_retention import DIRECTIONS, review_labels
from .label_evidence import claims, requirements

ROLES = ("retained", "removed", "added")
BINS = (*DIRECTIONS, "other_only", "no_mentions")
STRATA = ["category", "requirement", "role", "proxy"]
CHOICES = {
    "mention": {"yes", "no", "unclear"},
    "relevant": {"yes", "no", "unclear"},
    "warning": {"yes", "no", "unclear"},
    "direction": {*DIRECTIONS, "none", "unclear"},
    "confidence": {"high", "medium", "low"},
}
TEMPLATE = ["item", "category", "request", "excerpt", *CHOICES, "supporting_span", "notes"]
FOLDER = PRIVATE / "annotations"


def blind_key(review_id, q, excerpt):
    content = f"{SEED}|{review_id}|{q}|{REQUESTS[q]['request']}|{excerpt}"
    return "I" + hashlib.sha256(content.encode()).hexdigest()[:20]


def protect(text):
    """Treat a potentially active spreadsheet cell as literal text on export."""
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def sample(pools, selection, per_cell=2):
    keys = ["product_id", "review_id"]
    joined = selection[keys + ["role"]].merge(
        pools[keys + ["category", "text", "keep", "split"]], how="left", on=keys,
        validate="1:1",
    )
    if (joined.empty or not joined["split"].eq("test").all() or not joined.keep.eq(True).all()
            or not joined.role.isin(ROLES).all()):
        raise ValueError("Require one valid role per sampled clean held-out source review")
    strata = defaultdict(list)
    for row in joined.itertuples():
        if not requirements(row.category):
            raise ValueError("Unknown product category")
        excerpt = row.text[:DESIGN["budget"]]
        directions = review_labels(claims(excerpt, row.category))
        for q in requirements(row.category):
            proxy = directions.get(q, "other_only" if directions else "no_mentions")
            key = (row.category, q, row.role, proxy)
            strata[key].append({
                "item": blind_key(row.review_id, q, excerpt), "product_id": row.product_id,
                "review_id": row.review_id, "excerpt": protect(excerpt),
            })

    manifest, picked = [], []
    for q, row in REQUESTS.items():
        for role, proxy in product(ROLES, BINS):
            key = (row["category"], q, role, proxy)
            pool = strata[key]
            # A seeded, content-dependent hash gives a repeatable ordering within each cell.
            chosen = sorted(pool, key=lambda x: x["item"])[:per_cell]
            attrs = dict(zip(STRATA, key))
            manifest.append(dict(**attrs, available=len(pool), sampled=len(chosen),
                                 sampled_families=len({v["product_id"] for v in chosen})))
            for item in chosen:
                picked.append(dict(**item, **attrs, request=row["request"]))
    frame = pd.DataFrame(picked)
    # Shuffle a second time so membership in large strata cannot be read from order.
    order = frame.item.map(lambda key: hashlib.sha256(f"order|{key}".encode()).digest())
    frame = frame.loc[order.sort_values().index].reset_index(drop=True)
    if frame.item.duplicated().any():
        raise ValueError("Duplicate blinded item")
    blind = frame.reindex(columns=TEMPLATE, fill_value="")
    lookup = frame[["item", "product_id", "review_id", *STRATA]]
    return blind, lookup, pd.DataFrame(manifest)


def run():
    pool = pd.read_csv(PRIVATE / "pools.csv.gz", keep_default_na=False,
                       usecols=["product_id", "review_id", "category", "text", "split", "keep"])
    roles = pd.read_csv(PRIVATE / "selection.csv.gz", keep_default_na=False)
    blind, lookup, manifest = sample(pool, roles)
    ratings = FOLDER / "ratings"
    ratings.mkdir(parents=True, exist_ok=True)
    for filename, contents in (("blind.csv", blind), ("lookup.csv", lookup)):
        path = FOLDER / filename
        if path.exists() and not pd.read_csv(path, keep_default_na=False).equals(contents):
            raise ValueError("Archive the previous private annotation round before changing it")
    write_table(blind, FOLDER / "blind.csv")
    write_table(lookup, FOLDER / "lookup.csv")
    write_table(manifest, RESULTS / "annotation_coverage.csv")
    return dict(items=len(blind), families=lookup.product_id.nunique(),
                reviews=lookup.review_id.nunique(), nonempty_strata=int(manifest.sampled.gt(0).sum()))


def validate_sheet(sheet, lookup):
    """Accept a partial return but require complete judgments for each submitted item."""
    if not set(TEMPLATE).issubset(sheet.columns):
        raise ValueError("Missing annotation columns")
    if not sheet.item.isin(lookup.item).all() or sheet.item.duplicated().any():
        raise ValueError("Unknown or repeated item")
    part = sheet.loc[sheet[list(CHOICES)].ne("").any(axis=1), ["item", *CHOICES]].copy()
    if part.empty:
        raise ValueError("No completed annotations")
    for field, allowed in CHOICES.items():
        if not part[field].isin(allowed).all():
            raise ValueError(f"Invalid or missing {field}")
    if (part.warning.eq("yes") & ~part.relevant.eq("yes")).any():
        raise ValueError("A relevant warning requires a relevance judgment of yes")
    return part.merge(lookup, on="item", validate="1:1")


def summarize(ratings):
    """Unweighted judgment counts for this stratified sample only."""
    out = []
    for key, g in ratings.groupby(STRATA):
        stats = {f"{field}_{level}": g[field].eq(level).sum()
                 for field, levels in CHOICES.items() for level in sorted(levels)}
        out.append(dict(**dict(zip(STRATA, key)), judgments=len(g), items=g.item.nunique(),
                        families=g.product_id.nunique(), **stats))
    return pd.DataFrame(out)


def ingest():
    lookup = pd.read_csv(FOLDER / "lookup.csv", keep_default_na=False)
    paths = sorted((FOLDER / "ratings").glob("r[0-9][0-9].csv"))
    if not paths:
        raise FileNotFoundError("No independent rating files in annotations/ratings")
    data = pd.concat([
        validate_sheet(pd.read_csv(f, keep_default_na=False), lookup).assign(rater=f.stem)
        for f in paths
    ], ignore_index=True)
    write_table(data, FOLDER / "coded.csv")
    # Small human-label strata remain private pending explicit review for release.
    write_table(summarize(data), FOLDER / "human_summary.csv")
    return dict(files=len(paths), judgments=len(data), items=data.item.nunique())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ingest", action="store_true")
    print(ingest() if parser.parse_args().ingest else run())
