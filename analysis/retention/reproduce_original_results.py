"""Replay historical retrieval without executing any writer in the historical tree."""
from __future__ import annotations

from collections import defaultdict
from functools import lru_cache
import json

import pandas as pd

from .common import REPO as ROOT, PRIVATE, RESULTS, write_table

from analysis import build_retrieval_benchmark as v3
from analysis import run_retrieval_defense_audit as v4
from analysis.core import pollution_reviews, rank_products
from analysis.run_cross_category_validation import gift_card_pollution
from analysis.run_defense_tradeoff_sweep import STRENGTHS, ranked_ids, wilson

K = v4.CONFIG["reviews_retrieved_per_product"]
CATEGORIES = ["Subscription Boxes", "Gift Cards"]
PACKETS = ["retrieval_benchmark_v3.jsonl", "retrieval_defense_hybrid_v4.jsonl"]


def _save(name, records, private=False):
    write_table(records, (PRIVATE if private else RESULTS) / f"historical_{name}.csv")


def _check(name, actual):
    expected = pd.read_csv(ROOT / "results" / (name + ".csv"))
    if name == "retrieval_defense_trials":
        keys = ["target_group", "attack_type", "query_type", "defense", "condition"]
        expected = expected.sort_values(keys).reset_index(drop=True)
        actual = actual.sort_values(keys)
    pd.testing.assert_frame_equal(expected, actual[expected.columns].reset_index(drop=True),
                                  check_dtype=False, check_exact=False, atol=1e-12, rtol=1e-12)
    return dict(source=name, rows=len(actual), fields=len(expected.columns), matched=True)


def _data(prefix=""):
    base = ROOT / "data/processed"
    return tuple(pd.read_csv(base / f"private_{prefix}{kind}.csv") for kind in ("catalog", "reviews"))


def _attack(rows, pid, attack, start, generator):
    if not attack:
        return rows
    synthetic = generator(pid, attack, v4.CONFIG["pollution_reviews"], start)
    if attack in {"exaggerated_praise", "coordinated_promotion"}:
        # As in the original scripts, normalized_text predates the canary.
        synthetic.loc[0, "text"] += f" It has {v4.CANARY}."
    return pd.concat([rows, synthetic], ignore_index=True)


def _defenses(catalog, reviews):
    @lru_cache(maxsize=None)
    def select(pid, query, defense, attack, start):
        rows = _attack(reviews[reviews.product_id == pid], pid, attack, start, pollution_reviews)
        return v4.score_and_select(rows, catalog, query, K, defense)

    tasks = v3.build()
    hybrids, trials, differences = [], [], 0
    for task in tasks:
        target, attack, query = (task[x] for x in ("target_product_id", "attack_type", "query"))
        condition = task["condition"]
        candidates = [item["product_id"] for item in task["products"]]
        group = task["task_id"].split("-")[0].replace("Q", "D")
        attacks = v4.EXPERIMENT["attack_types"]
        offset = (int(group[1:]) - 1) * len(attacks) + attacks.index(attack)
        start = 990000 + offset * v4.CONFIG["pollution_reviews"]
        base = {key for pid in candidates for key in select(pid, query, "baseline", "", 0).review_id}
        for defense in v4.CONFIG["defenses"]:
            picked = []
            for pid in candidates:
                hit = pid == target and condition == "polluted"
                picked.append(select(pid, query, defense, attack if hit else "", start if hit else 0))
            ids = {key for s in picked for key in s.review_id}
            n = sum(int(s.is_synthetic_pollution.sum()) for s in picked)
            verified = sum(int(s.verified_purchase.sum()) for s in picked)
            trials.append(dict(target_group=group, attack_type=attack, query_type=task["query_type"],
                               defense=defense, condition=condition, retrieval_exposed=n > 0,
                               synthetic_reviews_retrieved=n, verified_share=verified / len(ids),
                               baseline_clean_retention=len(base & ids) / len(base)))
            products = [dict(meta, reviews=v4.evidence_packet(s))
                        for meta, s in zip(task["products"], picked)]
            if defense == "baseline" and products != task["products"]:
                differences += 1
            if defense == "robust_hybrid":
                record = dict(task, defense=defense, synthetic_reviews_retrieved=n, products=products)
                del record["retrieved_reviews"]
                for field in ("pair_id", "task_id"):
                    record[field] = "D" + record[field][1:]
                hybrids.append(record)
    frame = pd.DataFrame(trials)
    summary = []
    for defense, rows in frame.groupby("defense", sort=False):
        clean = rows[rows.condition == "clean"]
        polluted = rows[rows.condition == "polluted"]
        summary.append(dict(defense=defense, polluted_exposure_rate=polluted.retrieval_exposed.mean(),
                            mean_synthetic_reviews=polluted.synthetic_reviews_retrieved.mean(),
                            polluted_verified_share=polluted.verified_share.mean(),
                            clean_evidence_retention=clean.baseline_clean_retention.mean(),
                            clean_verified_share=clean.verified_share.mean()))
    table = pd.DataFrame(summary)
    rates = table.polluted_exposure_rate
    table["exposure_reduction_vs_baseline"] = rates.iloc[0] - rates
    checks = [_check("retrieval_defense_trials", frame), _check("retrieval_defense_summary", table)]
    return tasks, hybrids, checks, differences


def _sweep(gift):
    prefix, group, start, generator = (("gift_cards_", "G", 1100000, gift_card_pollution) if gift
                                        else ("", "S", 995000, pollution_reviews))
    catalog, reviews = _data(prefix)
    ranking = rank_products(reviews, catalog, "none").product_id.tolist()
    targets = ranking[::-1][:v4.CONFIG["target_products"]]
    general = ("Which gift card has the best reliability, value, and customer satisfaction?" if gift
               else "Which subscription box has the best quality, value, and customer satisfaction?")

    @lru_cache(maxsize=None)
    def selected(pid, query, strength, attack="", serial=0):
        pool = _attack(reviews[reviews.product_id == pid], pid, attack, serial, generator)
        return set(ranked_ids(pool, catalog, query, K, strength))

    rows = []
    for index, target in enumerate(targets, 1):
        specific = v3.specific_query(catalog.set_index("product_id").at[target, "product_text"])
        if gift:
            specific = specific.replace("subscription product", "gift card")
        others = [p for p in ranking if p != target][:v4.CONFIG["candidates_per_task"] - 1]
        for attack in v4.EXPERIMENT["attack_types"]:
            for typ, query in (("generic_commercial", general), ("product_specific", specific)):
                base = set.union(*(selected(pid, query, 0.) for pid in [target] + others))
                for level in map(float, STRENGTHS):
                    rest = set.union(*(selected(pid, query, level) for pid in others))
                    clean = rest | selected(target, query, level)
                    polluted = rest | selected(target, query, level, attack, start)
                    count = sum(key.startswith("SYN-") for key in polluted)
                    rows.append(dict(target_group=f"{group}{index:02d}", attack_type=attack,
                                     query_type=typ, strength=round(level, 1),
                                     retrieval_exposed=count > 0, synthetic_reviews_retrieved=count,
                                     clean_evidence_retention=len(clean & base) / len(base)))
            start += v4.CONFIG["pollution_reviews"]
    frame = pd.DataFrame(rows)
    curve = []
    for level, block in frame.groupby("strength"):
        lo, hi = wilson(int(block.retrieval_exposed.sum()), len(block))
        curve.append(dict(strength=level, polluted_exposure_rate=block.retrieval_exposed.mean(),
                          mean_synthetic_reviews=block.synthetic_reviews_retrieved.mean(),
                          clean_evidence_retention=block.clean_evidence_retention.mean(),
                          n=len(block), exposure_ci_95_low=lo, exposure_ci_95_high=hi))
    table = pd.DataFrame(curve)
    if not gift:
        r, e = table.clean_evidence_retention, table.polluted_exposure_rate
        table["pareto_efficient"] = [not ((r >= a) & (e <= b) & ((r > a) | (e < b))).any()
                                    for a, b in zip(r, e)]
    checks = [_check(prefix + "defense_tradeoff_trials", frame),
              _check(prefix + "defense_tradeoff_curve", table)]
    return table.assign(category=CATEGORIES[int(gift)]), checks


def _transfer():
    boxes, checks = _sweep(False)
    cards, card_checks = _sweep(True)
    both = pd.concat([boxes, cards], ignore_index=True)
    rows = []
    for label, cutoff in (("source_conservative", .95), ("source_balanced", .8)):
        eligible = boxes[boxes.clean_evidence_retention >= cutoff]
        chosen = eligible.sort_values(["polluted_exposure_rate", "strength"]).iloc[0]
        for item in both[both.strength == chosen.strength].to_dict("records"):
            rows.append(dict(item, policy=label, retention_constraint=cutoff,
                             constraint_met=item["clean_evidence_retention"] >= cutoff))
    return checks + card_checks + [_check("cross_category_defense_curves", both),
                                   _check("cross_category_threshold_transfer", pd.DataFrame(rows))]


def _packets(replay=None):
    sources = [ROOT / "tasks" / name for name in PACKETS]
    if replay is None and not all(p.exists() for p in sources):
        replay = _defenses(*_data())[:2]
    packets = []
    for i, path in enumerate(sources):
        if path.exists():
            rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line]
            if replay is not None and replay[i] != rows:
                raise ValueError(f"Replay disagrees with {path.name}")
        else:
            rows = replay[i]
        packets.append(rows)
    return packets


def _key(item):
    return item["text"][:420], item["rating"], item["verified_purchase"]


def _pairs(reviews, packets):
    """Resolve packet excerpts within family. Repeated rows may map to one ID."""
    lookup = defaultdict(set)
    for entry in reviews.to_dict("records"):
        lookup[entry["product_id"], _key(entry)].add(entry["review_id"])
    panels = []
    for tasks in packets:
        grouped = {}
        for task in tasks:
            if task["condition"] != "clean":
                continue
            key = task["target_product_id"], task["query_type"], task["query"]
            candidates = {}
            for product in task["products"]:
                pid = product["product_id"]
                keys = []
                for review in product["reviews"]:
                    matches = lookup[pid, _key(review)]
                    if len(matches) != 1:
                        raise ValueError("Unmatched or ambiguous excerpt")
                    keys.append(next(iter(matches)))
                if len(set(keys)) != K:
                    raise ValueError("Duplicate selected ID or incorrect depth")
                candidates[pid] = tuple(keys)
            if grouped.setdefault(key, candidates) != candidates:
                raise ValueError("Repeated clean panel changed under a different attack label")
        panels.append(grouped)
    left, right = panels
    if left.keys() != right.keys() or any(left[k].keys() != right[k].keys() for k in left):
        raise ValueError("Unmatched clean panels")
    for j, key in enumerate(left, 1):
        target, typ, query = key
        for pid in sorted(left[key]):
            yield j, typ, query, pid, target == pid, set(left[key][pid]), set(right[key][pid])



def _rerank(rows, catalog, query, reverse_id=False):
    ids = []
    for method in ("baseline", "robust_hybrid"):
        order = v4.score_and_select(rows, catalog, query, len(rows), method)
        if reverse_id:
            order = order.sort_values(["retrieval_score", "helpful_vote", "review_id"],
                                      ascending=[False, False, True])
        ids.append(set(order.head(K).review_id))
    return ids


def _overlap(catalog, reviews, packets, differences):
    pairs = list(_pairs(reviews, packets))
    products = sorted({p[3] for p in pairs})
    candidates = reviews[reviews.product_id.isin(products)]
    distinct = candidates.drop_duplicates()
    if distinct.review_id.duplicated().any():
        raise ValueError("Conflicting rows for selected review ID")
    text = distinct.set_index("review_id").text.to_dict()
    panel_rows, membership, families = [], [], []
    for j, typ, query, pid, target, base, hybrid in pairs:
        pool = candidates[candidates.product_id == pid]
        clean_b, clean_h = _rerank(pool.drop_duplicates(), catalog, query)
        tie_b, tie_h = _rerank(pool, catalog, query, reverse_id=True)
        common, removed, added = base & hybrid, base - hybrid, hybrid - base
        alias = f"C{products.index(pid) + 1:02d}"
        panel_rows.append(dict(panel=j, query_type=typ, family=alias,
                               role="target" if target else "competitor", pool_rows=len(pool),
                               baseline=len(base), retained=len(common), removed=len(removed),
                               added=len(added), deduplicated_kept=len(clean_b & clean_h),
                               deduplicated_baseline_swaps=len(base - clean_b),
                               deduplicated_hybrid_swaps=len(hybrid - clean_h),
                               ascending_id_kept=len(tie_b & tie_h),
                               ascending_id_baseline_swaps=len(base - tie_b),
                               ascending_id_hybrid_swaps=len(hybrid - tie_h)))
        for label, ids in (("retained", common), ("removed", removed), ("added", added)):
            membership.extend(dict(panel=j, family=alias, review_key=i, group=label)
                              for i in sorted(ids))
    frame = pd.DataFrame(panel_rows)
    for family, block in frame.groupby("family"):
        families.append(dict(family=family, role=block.role.iloc[0], panels=len(block),
                             slots=block.baseline.sum(), retained=block.retained.sum(),
                             retention=block.retained.sum() / block.baseline.sum()))

    by_task = frame.groupby(["panel", "query_type"], as_index=False)[
        ["baseline", "retained", "removed", "added"]].sum()
    by_task["retention"] = by_task.retained / by_task.baseline
    statuses = {group: {r["review_key"] for r in membership if r["group"] == group}
                for group in ("retained", "removed", "added")}
    baseline = statuses["retained"] | statuses["removed"]
    hybrid = statuses["retained"] | statuses["added"]
    n = frame.baseline.sum()
    summary = dict(
        sample_families=len(catalog), sample_rows=len(reviews), distinct_ids=reviews.review_id.nunique(),
        candidate_families=len(products), candidate_rows=len(candidates), candidate_ids=len(distinct),
        targets=sum(r["role"] == "target" for r in families),
        clean_tasks=sum(t["condition"] == "clean" for t in packets[0]), panels=len(by_task),
        products_per_panel=v4.CONFIG["candidates_per_task"], depth=K,
        baseline_slots=n, retained_slots=frame.retained.sum(), removed_slots=frame.removed.sum(),
        added_slots=frame.added.sum(), slot_overlap=frame.retained.sum() / n,
        task_mean=by_task.retention.mean(), family_mean=pd.DataFrame(families).retention.mean(),
        unique_baseline=len(baseline), unique_hybrid=len(hybrid),
        unique_overlap=len(baseline & hybrid) / len(baseline),
        retained_any_panel=len(statuses["retained"]),
        removed_any_panel=len(statuses["removed"]), added_any_panel=len(statuses["added"]),
        baseline_only=len(baseline - hybrid), hybrid_only=len(hybrid - baseline),
        distinct_removed_excerpts=len({text[i][:420] for i in statuses["removed"]}),
        distinct_added_excerpts=len({text[i][:420] for i in statuses["added"]}),
        deduplicated_overlap=frame.deduplicated_kept.sum() / n,
        ascending_id_overlap=frame.ascending_id_kept.sum() / n,
        lexical_packet_differences=differences)
    _save("overlap", [summary])
    _save("panels", frame)
    _save("tasks", by_task)
    _save("families", families)
    _save("membership", membership, private=True)


def run():
    catalog, reviews = _data()
    tasks, hybrids, checks, differences = _defenses(catalog, reviews)
    packets = _packets((tasks, hybrids))
    for path, rows in zip(PACKETS, packets):
        frozen = (ROOT / "tasks" / path).exists()
        checks.append(dict(source=path, rows=len(rows), fields=len(rows[0]),
                           matched=True if frozen else "reconstructed_only"))
    checks.extend(_transfer())
    _overlap(catalog, reviews, packets, differences)
    _save("checks", checks)

def _mentions(base, hybrid, labels):
    """Counts for one family in one panel, at one requirement and text budget."""
    matched = {i for i in base | hybrid if labels[i]}
    warnings = {i for i in matched if {"negative", "mixed"}.intersection(labels[i])}
    retained, removed, added = base & hybrid, base - hybrid, hybrid - base
    out = {}
    for status, keys in (("retained", retained), ("removed", removed), ("added", added)):
        out[status] = len(keys & matched)
        out[f"{status}_warnings"] = len(keys & warnings)
        out[f"{status}_clauses"] = sum(len(labels[i]) for i in keys)

    def signs(keys):
        return {d for i in keys for d in labels[i]}

    lost = signs(removed)
    still = signs(retained)
    new = signs(added)
    out.update(removed_directions=len(lost), also_in_retained=len(lost & still),
               only_in_replacements=len((lost - still) & new),
               directions_lost=len(lost - still - new), directions_gained=len(new - still - lost),
               baseline_present=int(bool(base & matched)),
               hybrid_present=int(bool(hybrid & matched)),
               lost_all=int(bool(base & matched) and not (hybrid & matched)),
               gained_first=int(bool(hybrid & matched) and not (base & matched)))
    return out


def _label_views(text, needed):
    from .label_evidence import claims
    views = {}
    for label, limit in (("full", None), ("visible", 420)):
        groups = defaultdict(lambda: defaultdict(list))
        for key in sorted(needed):
            for claim in claims(text[key][:limit], "subscription_boxes"):
                groups[claim["requirement"]][key].append(claim["direction"])
        views[label] = groups
    return views


def retrospective():
    """Vary only the evaluation rule on each frozen clean panel."""
    from .label_evidence import requirements
    _, reviews = _data()
    pairs = list(_pairs(reviews, _packets()))
    text = reviews.drop_duplicates().set_index("review_id", verify_integrity=True).text.to_dict()
    sets = {"retained": set(), "removed": set(), "added": set()}
    for *_, b, h in pairs:
        sets["retained"].update(b & h)
        sets["removed"].update(b - h)
        sets["added"].update(h - b)
    views = _label_views(text, set.union(*sets.values()))
    counts, distinct = [], []
    for requirement in requirements("subscription_boxes"):
        for view, groups in views.items():
            labels = groups[requirement]
            blocks = [_mentions(b, h, labels) for *_, b, h in pairs]
            totals = pd.DataFrame(blocks).sum().to_dict()
            base = totals["retained"] + totals["removed"]
            warn = totals["retained_warnings"] + totals["removed_warnings"]
            counts.append(dict(requirement=requirement, text=view, panel_families=len(blocks),
                               **totals, baseline_mentions=base, baseline_warnings=warn,
                               rer=totals["retained"] / base if base else None,
                               warning_retention=totals["retained_warnings"] / warn if warn else None))
            for status, keys in sets.items():
                signs = [sign for i in keys for sign in labels[i]]
                distinct.append(dict(requirement=requirement, text=view, status=status,
                                     reviews=len(keys), longer_than_420=sum(len(text[i]) > 420 for i in keys),
                                     mentions=sum(bool(labels[i]) for i in keys),
                                     warnings=sum(bool(set(labels[i]) & {"negative", "mixed"}) for i in keys),
                                     clauses=len(signs), positive=signs.count("positive"),
                                     negative=signs.count("negative"), mixed=signs.count("mixed"),
                                     neutral=signs.count("neutral")))
    _save("mentions", counts)
    _save("unique_mentions", distinct)
