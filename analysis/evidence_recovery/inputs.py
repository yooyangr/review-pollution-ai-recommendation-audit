"""Read frozen inputs without opening any previous output for writing."""
from dataclasses import dataclass
import json
from pathlib import Path
from statistics import mean

import pandas as pd
from analysis.retention.additional_checks import topic_check
from analysis.retention.common import DESIGN, PLAN, REPO, RESULTS, SEED, digest
from analysis.retention.evaluate_retention import Labels
from analysis.retention.label_evidence import requirements
from analysis.retention.prepare_data import normalized, split_for
from analysis.retention.retrieval_methods import (
    ATTACKS, Ranking, attributes, injections, request_words, scaled, words,
)
from analysis.retention.run_experiment import select
from analysis.retention.validate_results import checksum, verify_freeze

PRIVATE_FILES = ("pools", "selection", "claims", "panels")
POLICIES = ("lexical", "hybrid")
WORDINGS = ("request", "paraphrase")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_row(check, detail, passed=True):
    return dict(check=check, passed=bool(passed), detail=str(detail))


def check_partition(frame):
    require(frame.review_id.is_unique, "Repeated review key")
    groups = frame.groupby("product_id")
    require(groups.split.nunique().eq(1).all(), "Family leakage")
    require(groups.category.nunique().eq(1).all(), "Mixed category")
    require(set(frame.split) == {"dev", "test"}, "Unknown partition")
    require(not (frame.original & frame.split.eq("test")).any(), "Historical overlap")
    expected = {key: split_for(key, old, SEED) for key, old in groups.original.any().items()}
    require(frame.product_id.map(expected).eq(frame.split).all(), "Partition changed")
    norm = frame.text.map(normalized)
    keys = frame.assign(norm=norm).sort_values("original", ascending=False, kind="stable")
    kept = ~keys.duplicated(["product_id", "norm"])
    require(kept.sort_index().equals(frame.keep), "Deduplication changed")
    shared = frame.groupby(norm).split.transform("nunique") > 1
    require(shared.equals(frame.shared), "Cross-partition text flags changed")
    require(frame.text.str.len().between(15, max(PLAN["budgets"])).all(), "Screen exceeded")


def read_inputs(private):
    verify_freeze()
    spec = json.loads((RESULTS / "manifest.json").read_text(encoding="utf8"))
    require((spec["design"], spec["analysis"], spec["seed"]) == (DESIGN, PLAN, SEED),
            "Configuration changed")
    for folder, key in [(REPO, "lf_sha256"), (RESULTS, "outputs")]:
        for path, expected in spec[key].items():
            require(checksum(folder / path) == expected, f"Published hash mismatch for {path}")
    hashes = {f"{s}.csv.gz": digest(private / f"{s}.csv.gz") for s in PRIVATE_FILES}
    frame = pd.read_csv(private / "pools.csv.gz", keep_default_na=False)
    check_partition(frame)
    selected = select(frame, "test", DESIGN["min_reviews"])
    dev = select(frame, "dev", DESIGN["min_reviews"])
    require(not set(dev.product_id).intersection(selected.product_id), "Development overlap")
    for sample, split in [("dev", dev), ("test", selected)]:
        for row in spec["sampling"]:
            if row["sample"] == sample:
                part = split[split.category == row["category"]]
                require(len(part) == row["reviews"] and part.product_id.nunique() == row["families"],
                        "Sample reconstruction differs from manifest")
    checks = [check_row("published_manifest", f"{len(spec['lf_sha256'])} code/config hashes, "
                        f"{len(spec['outputs'])} CSV hashes and design freeze"),
              check_row("input_partitions", f"{len(frame)} rows, {len(dev)} development and "
                        f"{len(selected)} evaluation reviews after exclusions")]
    return selected, hashes, checks


@dataclass
class Family:
    family: str
    category: str
    ids: tuple
    avg_length: float
    qs: tuple
    generic: dict
    packets: dict
    labels: dict

    @property
    def n(self):
        return len(self.ids)


def rank_packets(rows, category, qs, attacks):
    """One ranking per distinct query. Inputs have no claim or warning fields."""
    product = words(rows[0].product_text)
    features = [attributes(r, product) for r in rows]
    packets, generic = {}, {}
    k = DESIGN["k"]
    for attack in attacks:
        extras = [] if attack == "clean" else injections(category, attack)
        require(len(extras) == (0 if attack == "clean" else DESIGN["n_injected"]),
                "Incorrect number of added records")
        rank = Ranking(features + [attributes(row, product) for row in extras], category)
        depth = min(len(rows), max(PLAN["depths"])) if attack == "clean" else k
        fixed = {p: rank.top(scaled(rank.base if p == 'lexical' else rank.hybrid), depth) for p in POLICIES}
        if attack == "clean":
            generic = fixed
        cache = {}
        packet = {p: {} for p in POLICIES}
        for wording in WORDINGS:
            for policy in POLICIES:
                packet[policy][wording] = {"generic": fixed[policy][:k]}
            for q in qs:
                terms = frozenset(request_words(q, wording))
                if terms not in cache:
                    score = rank.base + rank.lexical(terms)
                    cache[terms] = (rank.top(score, k), rank.top((score + .02) * rank.cred, k))
                for policy, packet_ids in zip(POLICIES, cache[terms]):
                    require(len(set(packet_ids)) == k, "Repeated slot")
                    packet[policy][wording][q] = packet_ids
        packets[attack] = packet
    return generic, packets


def compute_family(group, extended=True, attacks=True):
    rows = list(group.itertuples(index=False))
    cat = rows[0].category
    qs = requirements(cat)
    require(len(qs) == 10 and len(rows) >= DESIGN["min_reviews"], "Invalid family")
    generic, packets = rank_packets(rows, cat, qs, ["clean", *ATTACKS] if attacks else ["clean"])
    # Measure only source reviews after ranking. Re-run the rules at each prefix.
    labels = dict(visible=Labels(rows, cat, DESIGN["budget"]), full=Labels(rows, cat, 2000))
    if extended:
        labels.update(short=Labels(rows, cat, 200), broad=Labels(rows, cat, broad=True),
                      no_shared_terms=Labels(rows, cat, disjoint=True),
                      no_shared_terms_except_stems=topic_check(rows, cat))
    return Family(rows[0].product_id, cat, tuple(r.review_id for r in rows),
                  round(mean(len(r.text) for r in rows), 3), qs, generic, packets, labels)


def families_from(frame, extended=True, attacks=True, progress=print):
    families = []
    for _, group in frame.groupby(["category", "product_id"], sort=True):
        families.append(compute_family(group, extended, attacks))
        if len(families) % 100 == 0:
            progress(f"Ranked and labelled {len(families)} families")
    return families