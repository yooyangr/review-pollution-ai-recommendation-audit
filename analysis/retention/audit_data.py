"""Audit source records and metadata without modifying historical files."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import tempfile
import unicodedata
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "data"
PRIVATE = DATA / "retention" / "private"
RESULTS = REPO / "results" / "retention"
CATEGORIES = ("subscription_boxes", "gift_cards")


def write_table(rows, target: Path):
    """Publish each complete CSV via an atomic rename in its destination directory."""
    target.parent.mkdir(parents=True, exist_ok=True)
    frame = rows if isinstance(rows, pd.DataFrame) else pd.DataFrame(rows)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False, suffix=".tmp") as tmp:
        path = Path(tmp.name)
    try:
        opts = dict(index=False, lineterminator="\n", float_format="%.10g")
        if target.suffix == ".gz":
            with path.open("wb") as handle, gzip.GzipFile(
                filename="", mode="wb", compresslevel=3, fileobj=handle, mtime=0
            ) as compressed:
                frame.to_csv(compressed, **opts)
        else:
            frame.to_csv(path, **opts)
        os.replace(path, target)
    finally:
        path.unlink(missing_ok=True)


def raw_path(category, kind):
    return DATA / "raw" / f"{category}_{kind}.jsonl"


def processed_path(category, kind):
    prefix = "" if category == "subscription_boxes" else "gift_cards_"
    return DATA / "processed" / f"private_{prefix}{kind}.csv"


def read_records(path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def load(category, *, fingerprints=False):
    """Keep the review index equal to the zero-based nonblank source row."""
    rows = list(read_records(raw_path(category, "reviews")))
    reviews = pd.DataFrame.from_records(rows)
    if fingerprints:
        reviews["_record"] = [
            hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":")).encode()).digest()
            for r in rows
        ]
    reviews["text"] = reviews["text"].fillna("").astype(str)
    for col in ("parent_asin", "asin", "user_id"):
        reviews[col] = reviews[col].replace("", None)
    meta = pd.DataFrame.from_records(list(read_records(raw_path(category, "meta"))))
    return reviews, meta


def usable(frame):
    return frame.loc[frame.text.str.len().between(15, 2000)].copy()


def normalized(text):
    """Only standardize case and whitespace. Keep punctuation in the primary analysis."""
    return " ".join(text.casefold().split())


def near_key(text):
    """Collapse typography and punctuation variants while preserving word order."""
    words = re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())
    return " ".join(words) if words else normalized(text)


def present(x):
    if isinstance(x, str):
        return bool(x.strip())
    if isinstance(x, (list, dict)):
        return bool(x)
    return not pd.isna(x)


def describe(category, stage, frame, meta):
    by_parent = frame.groupby("parent_asin")
    child = frame.groupby(["parent_asin", "asin"]).size()
    groups = frame.groupby(["parent_asin", "user_id", "timestamp"])
    lengths = frame.text.str.len()
    norm = frame.text.map(normalized)
    near = frame.text.map(near_key)
    return {
        "category": category, "population": stage, "rows": len(frame),
        "parents": frame.parent_asin.nunique(), "children": frame.asin.nunique(),
        "multiple_children": (by_parent.asin.nunique() >= 2).sum(),
        "multiple_children_ge3": ((child >= 3).groupby(level=0).sum() >= 2).sum(),
        "families_ge8": (by_parent.size() >= 8).sum(),
        "missing_parent": frame.parent_asin.isna().sum(), "missing_child": frame.asin.isna().sum(),
        "missing_user": frame.user_id.isna().sum(), "missing_timestamp": frame.timestamp.isna().sum(),
        "blank_text": frame.text.str.strip().eq("").sum(),
        "below_15": (lengths < 15).sum(), "above_2000": (lengths > 2000).sum(),
        "above_420": (lengths > 420).sum(), "truncation_rate": (lengths > 420).mean(),
        "missing_rating": frame.rating.isna().sum(),
        "invalid_rating": (~frame.rating.between(1, 5)).sum(),
        "missing_metadata_rows": (~frame.parent_asin.isin(meta.parent_asin)).sum(),
        "missing_metadata_parents": len(set(frame.parent_asin.dropna()) - set(meta.parent_asin)),
        "verified": frame.verified_purchase.eq(True).sum(),
        "unverified": frame.verified_purchase.eq(False).sum(),
        "verified_share": frame.verified_purchase.mean(),
        "missing_verified": frame.verified_purchase.isna().sum(),
        "zero_helpful": frame.helpful_vote.eq(0).sum(),
        "missing_helpful": frame.helpful_vote.isna().sum(),
        "duplicate_full_rows": frame._record.duplicated().sum(),
        "duplicate_parent_user_time": frame.duplicated(["parent_asin", "user_id", "timestamp"]).sum(),
        "parent_user_time_groups_multiple_children": (groups.asin.nunique() > 1).sum(),
        "parent_user_time_groups_conflicting_helpful": (groups.helpful_vote.nunique() > 1).sum(),
        "user_time_groups_multiple_parents": (frame.groupby(["user_id", "timestamp"]).parent_asin.nunique() > 1).sum(),
        "children_multiple_parents": (frame.groupby("asin").parent_asin.nunique() > 1).sum(),
        "repeat_text_rows": frame.text.duplicated().sum(),
        "repeat_text_within_parent": frame.duplicated(["parent_asin", "text"]).sum(),
        "repeat_normalized_within_parent": frame.assign(_key=norm).duplicated(["parent_asin", "_key"]).sum(),
        "repeat_near_within_parent": frame.assign(_key=near).duplicated(["parent_asin", "_key"]).sum(),
        "text_keys_multiple_parents": (frame.groupby("text").parent_asin.nunique() > 1).sum(),
        "text_keys_multiple_children": (frame.groupby("text").asin.nunique() > 1).sum(),
        "normalized_keys_multiple_parents": (frame.groupby(norm).parent_asin.nunique() > 1).sum(),
        "near_keys_multiple_parents": (frame.groupby(near).parent_asin.nunique() > 1).sum(),
    }


def distributions(category, stage, frame):
    for name, x in [
        ("characters", frame.text.str.len()),
        ("rating", frame.rating),
        ("helpful_vote", frame.helpful_vote),
        ("rows_per_family", frame.groupby("parent_asin").size()),
    ]:
        yield {
            "category": category, "population": stage, "variable": name,
            "n": x.count(), "mean": x.mean(),
            **{f"p{p}": x.quantile(p / 100) for p in (0, 10, 25, 50, 75, 90, 95, 99, 100)},
        }


def metadata(category, stage, frame):
    for field in ("title", "features", "description", "details", "price", "store",
                  "categories", "main_category", "average_rating", "rating_number"):
        n = int(frame[field].map(present).sum())
        yield dict(category=category, population=stage, field=field,
                   metadata_rows=len(frame), present=n, missing=len(frame) - n)


def run():
    counts, dist, fields, sources = [], [], [], []
    for category in CATEGORIES:
        for path in (raw_path(category, "reviews"), raw_path(category, "meta"),
                     processed_path(category, "catalog"), processed_path(category, "reviews")):
            with path.open("rb") as handle:
                sources.append(dict(category=category, file=path.name, size_bytes=path.stat().st_size,
                                    sha256=hashlib.file_digest(handle, "sha256").hexdigest()))
        review, meta = load(category, fingerprints=True)
        screen = usable(review)
        for stage, frame in (("raw", review), ("usable", screen)):
            counts.append(describe(category, stage, frame, meta))
            dist.extend(distributions(category, stage, frame))
        fields.extend(metadata(category, "all", meta))
        fields.extend(metadata(category, "usable", meta[meta.parent_asin.isin(screen.parent_asin)]))
    write_table(counts, RESULTS / "audit_counts.csv")
    write_table(dist, RESULTS / "audit_distributions.csv")
    write_table(fields, RESULTS / "audit_metadata.csv")
    write_table(sources, RESULTS / "audit_sources.csv")
    return counts
