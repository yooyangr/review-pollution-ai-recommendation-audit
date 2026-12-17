"""Matched turnover with exact finite-pool probabilities and shared family draws."""

from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, product
from math import comb

import numpy as np
import pandas as pd


SEED = 6323
DRAWS = 20_000
TOLERANCE = 0.025
ARMS = ("A", "B", "C", "D")
DIFFS = ("A_minus_B", "A_minus_C", "A_minus_D")
DIRECTIONS = ("positive", "negative", "mixed", "neutral")


@dataclass(frozen=True)
class Packet:
    n: int
    base: frozenset
    final: frozenset

    def __post_init__(self):
        if len(self.base) != 3 or len(self.final) != 3:
            raise ValueError("Each packet needs three distinct reviews")
        if min(self.base | self.final) < 0 or max(self.base | self.final) >= self.n:
            raise ValueError("Selection outside the source pool")

    @property
    def kept(self):
        return self.base & self.final

    @property
    def added(self):
        return self.final - self.base

    @property
    def r(self):
        return len(self.kept)

    @property
    def d(self):
        return len(self.added)


def no_hit(size, matches, count):
    """Probability of zero matches in a uniform sample without replacement."""
    if not (0 <= matches <= size and 0 <= count <= size):
        raise ValueError("Invalid pool or selection size")
    return comb(size - matches, count) / comb(size, count)


def absence(packet, matches):
    """Probabilities of no hit among retained, incoming, and final reviews in A to D."""
    m = len(packet.base & matches)
    p = no_hit(3, m, packet.r)
    q = no_hit(packet.n - 3, len(matches) - m, packet.d)
    s = float(packet.kept.isdisjoint(matches))
    t = float(packet.added.isdisjoint(matches))
    retained = np.array([s, p, s, p])
    incoming = np.array([t, t, q, q])
    return retained, incoming, retained * incoming


def counts(packet, matches):
    """Expected distinct source counts, once per member of the supplied match set."""
    m = len(packet.base & matches)
    kept = len(packet.kept & matches)
    added = len(packet.added & matches)
    random_kept = m * packet.r / 3
    random_added = (len(matches) - m) * packet.d / max(1, packet.n - 3)
    return (np.array([kept, random_kept, kept, random_kept]),
            np.array([added, added, random_added, random_added]))


def direction_changes(packet, mapping):
    """Exact probabilities of a changed direction set and of changes by direction.

    Inclusion-exclusion enforces presence of every original direction and absence
    of every new one. A total loss counts as a change and is also shown separately.
    """
    before = {mapping[j] for j in packet.base if j in mapping}
    outside = {j for j, value in mapping.items() if value not in before}
    unchanged = np.zeros(4)
    for size in range(len(before) + 1):
        for missing in combinations(sorted(before), size):
            avoid = outside | {j for j, value in mapping.items() if value in missing}
            unchanged += (-1) ** size * absence(packet, avoid)[2]
    out = {"changed": np.clip(1 - unchanged, 0, 1)}
    for value in DIRECTIONS:
        items = {j for j, v in mapping.items() if v == value}
        missing = absence(packet, items)[2]
        out[f"lost_{value}"] = missing if value in before else np.zeros(4)
        out[f"gained_{value}"] = np.zeros(4) if value in before else 1 - missing
    out["changed_with_coverage"] = np.maximum(0, out["changed"] - absence(packet, set(mapping))[2])
    return out


def enumerate_loss(packet, matches):
    """Direct small-pool check using actual packet membership in every possible draw."""
    kept = [set(x) for x in combinations(sorted(packet.base), packet.r)]
    choices = sorted(set(range(packet.n)) - packet.base)
    added = [set(x) for x in combinations(choices, packet.d)]
    return np.mean([
        [packet.final.isdisjoint(matches), (keep | packet.added).isdisjoint(matches),
         (packet.kept | add).isdisjoint(matches), (keep | add).isdisjoint(matches)]
        for keep, add in product(kept, added)
    ], axis=0)


def sample_rows(rng, population, count):
    """Draw successive ranks among unused positions, without rejection or replacement."""
    pool = np.asarray(population, dtype=int)
    if not 0 <= count <= len(pool):
        raise ValueError("Insufficient distinct choices")
    selected = np.empty((DRAWS, count), dtype=int)
    for j in range(count):
        idx = rng.integers(len(pool) - j, size=DRAWS)
        for blocked in np.sort(selected[:, :j], axis=1).T:
            idx += idx >= blocked
        selected[:, j] = idx
    return pool[selected]


def shared_draws(packet, category, family):
    """Requirements and warnings reuse these same two independent random samples."""
    seed = sha256(f"{SEED}|{category}|{family}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(seed[:8], "big"))
    keep = sample_rows(rng, sorted(packet.base), packet.r)
    add = sample_rows(rng, sorted(set(range(packet.n)) - packet.base), packet.d)
    return keep, add


def simulate(packet, draws, matches):
    """Monte Carlo no-hit rates for P, Q, B, C and D, in that order."""
    keep, add = draws
    hit = np.zeros(packet.n, dtype=bool)
    hit[list(matches)] = True
    no_kept = ~hit[keep].any(axis=1)
    no_added = ~hit[add].any(axis=1)
    return np.array([no_kept.mean(), no_added.mean(),
                     (no_kept & packet.added.isdisjoint(matches)).mean(),
                     (no_added & packet.kept.isdisjoint(matches)).mean(),
                     (no_kept & no_added).mean()])


def validate(family, packet, key, sets, draws):
    """All requests enter this numerical check, including deterministic no-hit cases."""
    errors, enum_errors, mcse = [], [], []
    for matches in sets:
        left, right, final = absence(packet, matches)
        target = np.array([left[1], right[2], *final[1:]])
        errors.append(np.abs(simulate(packet, draws, matches) - target))
        mcse.append(np.sqrt(target * (1 - target) / DRAWS))
        if packet.n <= 12:
            enum_errors.append(np.max(np.abs(enumerate_loss(packet, matches) - final)))
    maximum = np.max(errors, axis=0)
    return dict(category=family.category, evidence=key, pairs=len(sets),
                probabilities=len(sets) * 5, draws_per_family=DRAWS,
                max_error=float(max(maximum)), max_standard_error=float(np.max(mcse)),
                enumerated_pairs=len(enum_errors), enum_max_error=max(enum_errors, default=np.nan),
                **{f"error_{s}": e for s, e in zip(("P", "Q", "B", "C", "D"), maximum)})


def strata(family, packet, matches, warnings):
    return dict(
        baseline_matches=str(len(packet.base & matches)),
        pool_matches=str(len(matches)) if len(matches) < 3 else "3+",
        retained=str(packet.r),
        turnover="partial" if 0 < packet.r < 3 else ("full" if packet.r == 0 else "none"),
        support="8-14" if family.n < 15 else "15-49" if family.n < 50 else "50+",
        length="<=100" if family.avg_length <= 100 else "101-250" if family.avg_length <= 250 else "251+",
        baseline_warning="yes" if packet.base & warnings else "no",
    )


def recovery_rows(info, packet, matches):
    left, right, final = absence(packet, matches)
    keep, add = counts(packet, matches)
    for i, arm in enumerate(ARMS):
        yield dict(**info, condition=arm, original_loss=left[i], incoming_hit=1 - right[i],
                   recovered=left[i] * (1 - right[i]), final_loss=final[i],
                   coverage=1 - final[i], kept_reviews=keep[i], incoming_reviews=add[i],
                   final_reviews=keep[i] + add[i])


def family_rows(family, packet, by_q, warnings):
    """Every outcome is a paired comparison on requirements with a baseline mention."""
    differences, recoveries, warning_rows, directions, gap_errors = [], [], [], [], []
    original, restored = set(), set()
    for q in family.qs:
        matches = set(by_q[q])
        warning = warnings[q]
        if not warning <= matches:
            raise ValueError("A warning must have a matching source review")
        base_matches = packet.base & matches
        info = dict(category=family.category, family=family.family, requirement=q)
        if warning:
            # Pool support allows comparison to the previous warning coverage measure.
            for row in recovery_rows(info, packet, warning):
                row["baseline"] = bool(packet.base & warning)
                warning_rows.append(row)
        if not base_matches:
            continue
        original.update(base_matches)
        missing, incoming, loss = absence(packet, matches)
        if missing[0] and not incoming[0]:
            restored.update(packet.added & matches)
        effects = {name: loss[0] - value for name, value in zip(DIFFS, loss[1:])}
        differences.append(dict(**info, **strata(family, packet, matches, warning),
                                **dict(zip(ARMS, loss)), **effects))
        recoveries.extend(recovery_rows(info, packet, matches))
        changes = direction_changes(packet, by_q[q])
        for i, arm in enumerate(ARMS):
            directions.append(dict(**info, condition=arm, **{k: v[i] for k, v in changes.items()}))
        # Reproduce the old linear gap by enumerating retained subsets independently.
        observed = len(packet.kept & matches) / len(base_matches)
        expected = np.mean([len(set(x) & matches) / len(base_matches)
                            for x in combinations(sorted(packet.base), packet.r)])
        gap_errors.append(abs((expected - observed) - (packet.r / 3 - observed)))
    subgroup = None
    if family.category == "gift_cards" and packet.r == 2 and original:
        seen = packet.kept & original
        status = "all" if seen == original else "none" if not seen else "some"
        observed = [row for row in recoveries if row["condition"] == "A"]
        subgroup = dict(status=status, families=1, pairs=len(observed), distinct_original=len(original),
                        distinct_kept=len(seen), distinct_removed=len(original - seen),
                        distinct_restoring_reviews=len(restored), families_restored=int(bool(restored)),
                        **{field: int(sum(row[field] for row in observed))
                           for field in ("original_loss", "recovered", "final_loss")})
    return differences, recoveries, warning_rows, directions, gap_errors, subgroup


def summarize_loss(category, frame, contrasts=None, **labels):
    cols = [*ARMS, *DIFFS]
    means = frame.groupby("family")[cols].mean()
    values = means.mean()
    if contrasts is not None and not means.empty:
        contrasts.extend((category, "matched_replacement", col, means[col], len(frame)) for col in cols)
    out = dict(category=category, **labels, families=len(means), pairs=len(frame), **values.to_dict())
    out.update({f"{col}_pp": 100 * values[col] for col in DIFFS})
    # Counts under B to D are sums of probabilities, not observed integer outcomes.
    out.update({f"pooled_losses_{col}": frame[col].sum() for col in ARMS})
    return out


def summarize_recovery(rows, warning=False):
    fields = ["original_loss", "incoming_hit", "recovered", "final_loss", "coverage",
              "kept_reviews", "incoming_reviews", "final_reviews"]
    output = []
    if not rows:
        return pd.DataFrame(columns=["category", "condition", "families", "pairs", *fields])
    for (category, arm), group in pd.DataFrame(rows).groupby(["category", "condition"]):
        # For warnings the initially retrieved and available denominators differ.
        selected = group[group.baseline] if warning else group
        means = selected.groupby("family")[fields].mean()
        ratio = means.recovered / means.original_loss.replace(0, np.nan)
        losses = selected.original_loss.sum()
        summary = dict(
            category=category, condition=arm, families=len(means), pairs=len(selected),
            **means.mean().to_dict(),
            **{f"pooled_{field}": selected[field].sum() for field in fields},
            conditional_recovery=ratio.mean(), conditional_families=ratio.count(),
            conditional_pairs=selected.original_loss.gt(0).sum(),
            pooled_conditional_recovery=selected.recovered.sum() / losses if losses else np.nan,
        )
        if warning:
            summary.update(available_pairs=len(group), available_families=group.family.nunique(),
                           available_coverage=group.groupby("family").coverage.mean().mean(),
                           available_pooled_covered=group.coverage.sum())
        output.append(summary)
    return pd.DataFrame(output)


def summarize_directions(rows):
    if not rows:
        return pd.DataFrame(columns=["category", "condition", "families", "pairs", "changed"])
    df = pd.DataFrame(rows)
    fields = list(df.columns[4:])
    return pd.DataFrame([
        dict(category=category, condition=arm, families=part.family.nunique(), pairs=len(part),
             **part.groupby("family")[fields].mean().mean().to_dict())
        for (category, arm), part in df.groupby(["category", "condition"])
    ])


def summarize_simulation(rows):
    out = []
    for (category, key), part in pd.DataFrame(rows).groupby(["category", "evidence"]):
        out.append(dict(
            category=category, evidence=key, families=len(part), draws_per_family=DRAWS,
            seed=SEED, pairs=part.pairs.sum(), probabilities=part.probabilities.sum(),
            tolerance=TOLERANCE, max_error=part.max_error.max(),
            max_standard_error=part.max_standard_error.max(),
            enumerated_pairs=part.enumerated_pairs.sum(), enum_max_error=part.enum_max_error.max(),
            **{col: part[col].max() for col in part if col.startswith("error_")},
        ))
    return pd.DataFrame(out)


def summarize_subgroup(rows):
    if not rows:
        return pd.DataFrame(columns=["status", "families", "pairs", "distinct_original"])
    frame = pd.DataFrame(rows)
    groups = frame.groupby("status").sum().reindex(["all", "some", "none"], fill_value=0)
    groups.loc["total"] = groups.sum()
    groups["conditional_recovery"] = groups.recovered / groups.original_loss.replace(0, np.nan)
    groups["share_of_pairs_recovered"] = groups.recovered / groups.pairs.replace(0, np.nan)
    return groups.reset_index()


def run(families):
    """Return aggregate tables, family contrasts for paired inference and diagnostics."""
    simulation, primary, mentions, warnings, directions, gaps, gift_rows, distinct = ([] for _ in range(8))
    categories = {}
    seen = set()
    for f in families:
        if f.family in seen:
            raise ValueError("Repeated family in replacement sample")
        seen.add(f.family)
        categories.setdefault(f.category, set()).update(f.qs)
        packet = Packet(f.n, frozenset(f.generic["lexical"][:3]), frozenset(f.generic["hybrid"][:3]))
        visible = f.labels["visible"]
        draws = shared_draws(packet, f.category, f.family)
        for key, mapping in (("mention", visible.by_q), ("warning", visible.warn)):
            sets = [set(mapping[q]) for q in f.qs]
            simulation.append(validate(f, packet, key, sets, draws))
            eligible = [s for s in sets if packet.base & s]
            if eligible:
                union = set().union(*eligible)
                keep, add = counts(packet, union)
                for i, arm in enumerate(ARMS):
                    distinct.append(dict(category=f.category, evidence=key, condition=arm,
                                         families=1, pairs=len(eligible),
                                         source_reviews=len(union), baseline_reviews=len(packet.base & union),
                                         retained_reviews=keep[i], added_reviews=add[i],
                                         final_reviews=keep[i] + add[i]))
        diff, rec, warn, changes, errors, subgroup = family_rows(
            f, packet, visible.by_q, visible.warn
        )
        primary.extend(diff)
        mentions.extend(rec)
        warnings.extend(warn)
        directions.extend(changes)
        gaps.extend(errors)
        if subgroup:
            gift_rows.append(subgroup)
    if not seen:
        raise ValueError("No evaluation families supplied")

    overall, by_requirement, by_scarcity, contrasts = [], [], [], []
    levels = dict(baseline_matches=("1", "2", "3"), pool_matches=("1", "2", "3+"),
                  retained=("0", "1", "2", "3"), turnover=("none", "partial", "full"),
                  support=("8-14", "15-49", "50+"), length=("<=100", "101-250", "251+"),
                  baseline_warning=("yes", "no"))
    columns = ["category", "family", "requirement", *levels, *ARMS, *DIFFS]
    frame = pd.DataFrame(primary, columns=columns).astype({k: float for k in (*ARMS, *DIFFS)})
    for category, qs in sorted(categories.items()):
        part = frame[frame.category == category]
        overall.append(summarize_loss(category, part, contrasts))
        for q in sorted(qs):
            by_requirement.append(summarize_loss(category, part[part.requirement == q], requirement=q))
        for stratum, bins in levels.items():
            for level in bins:
                by_scarcity.append(summarize_loss(category, part[part[stratum] == level],
                                                  stratum=stratum, level=level))
    sim = summarize_simulation(simulation)
    subgroup = summarize_subgroup(gift_rows)
    counts_by_family = pd.DataFrame(distinct)
    if distinct:
        counts_by_family = counts_by_family.groupby(
            ["category", "evidence", "condition"], as_index=False
        ).sum()
    tables = {
        "matched_replacement": pd.DataFrame(overall),
        "replacement_by_requirement": pd.DataFrame(by_requirement),
        "replacement_by_scarcity": pd.DataFrame(by_scarcity),
        "replacement_recovery": summarize_recovery(mentions),
        "warning_recovery": summarize_recovery(warnings, warning=True),
        "replacement_directions": summarize_directions(directions),
        "replacement_distinct_reviews": counts_by_family,
        "replacement_gift_subgroup": subgroup,
        "replacement_simulation": sim,
    }
    checks = []

    def check(name, passed, detail):
        checks.append(dict(check=f"replacement_{name}", passed=bool(passed), detail=detail))

    check("monte_carlo", sim.max_error.max() <= TOLERANCE,
          f"{DRAWS} shared draws per family. Maximum absolute error {sim.max_error.max():.8f}. "
          f"Tolerance {TOLERANCE}. Largest marginal simulation SE {sim.max_standard_error.max():.8f}.")
    if sim.enumerated_pairs.sum():
        check("enumeration", sim.enum_max_error.max() < 1e-12,
              f"Enumerated all selections for {sim.enumerated_pairs.sum()} family-request outcomes "
              f"across both label definitions. Maximum error {sim.enum_max_error.max():.3g}.")
    if gaps:
        check("linear_identity", max(gaps) < 1e-12,
              f"Uniform linear retention reproduces the historical gap on {len(gaps)} pairs.")
    if mentions:
        flows = mentions + [row for row in warnings if row["baseline"]]
        residual = max(abs(r["original_loss"] - r["recovered"] - r["final_loss"]) for r in flows)
        check("loss_accounting", residual < 1e-12,
              f"Initial loss equals recovery plus final loss. Maximum residual {residual:.3g}.")
    if not subgroup.empty:
        observed = subgroup.set_index("status").families.loc[["total", "all", "none"]].tolist()
        check("published_gift_subgroup", observed == [80, 34, 26],
              f"Gift Cards with two retained reviews, all matches retained, none retained: {observed}.")
    return tables, contrasts, checks
