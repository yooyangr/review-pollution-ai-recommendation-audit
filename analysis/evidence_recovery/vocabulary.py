"""Vary target vocabulary exclusions independently of every retrieval decision."""

from collections import Counter, defaultdict

import pandas as pd

from analysis.retention.common import DESIGN
from analysis.retention.evaluate_retention import Labels, review_labels
from analysis.retention.label_evidence import CLAUSE, claims, requirements
from analysis.retention.retrieval_methods import request_words, words


CONDITIONS = ("primary", "original", "paraphrase", "joint")
EXEMPT = frozenset({"i", "need", "want"})


def exclusions(target, exempt=False):
    """Construct only the extra query terms for the target, never the supplied query."""
    allowed = EXEMPT if exempt else frozenset()
    original = request_words(target, "request") - allowed
    paraphrase = request_words(target, "paraphrase") - allowed
    return dict(primary=set(), original=original, paraphrase=paraphrase,
                joint=original | paraphrase)


def vocabulary_table(category, terms):
    for target, rules in terms.items():
        original, paraphrase = rules["original"], rules["paraphrase"]
        yield dict(category=category, requirement=target,
                   original_terms=" ".join(sorted(original)),
                   paraphrase_terms=" ".join(sorted(paraphrase)),
                   original_count=len(original), paraphrase_count=len(paraphrase),
                   common_count=len(original & paraphrase), joint_count=len(rules["joint"]))


def relabel(texts, category, terms):
    """Return one sparse label map per rule plus clause positions for counting.

    Keep separate occurrences of identical clauses. A single clause can match
    multiple requirements and lose its label for only one of them.
    """
    labels = {name: Labels([], category) for name in CONDITIONS}
    positions = {name: {q: set() for q in terms} for name in CONDITIONS}
    for i, text in enumerate(texts):
        found = {name: [] for name in CONDITIONS}
        for j, span in enumerate(CLAUSE.split(text[:DESIGN["budget"]])):
            matched = claims(span, category)
            if not matched:
                continue
            tokens = words(span)
            for claim in matched:
                q = claim["requirement"]
                for name, forbidden in terms[q].items():
                    if forbidden.isdisjoint(tokens):
                        found[name].append(claim)
                        positions[name][q].add((i, j))
        for name, kept in found.items():
            for q, direction in review_labels(kept).items():
                labels[name].by_q[q][i] = direction
                if direction in ("mixed", "negative"):
                    labels[name].warn[q].add(i)
    return labels, positions


def _verify(family, labels, positions, exempt):
    original = "no_shared_terms_except_stems" if exempt else "no_shared_terms"
    for name, reference in (("primary", "visible"), ("original", original)):
        expected = family.labels[reference]
        if labels[name].by_q != expected.by_q or labels[name].warn != expected.warn:
            raise ValueError(f"Clause labels differ from the frozen {reference} rule")
    for q in family.qs:
        # Intersection holds for occurrences. Two distinct surviving clauses in
        # the same review need not leave any common occurrence for the joint rule.
        if positions["joint"][q] != positions["original"][q] & positions["paraphrase"][q]:
            raise ValueError("Joint exclusion changed the wrong clauses")
        for name in ("original", "paraphrase"):
            for key in ("by_q", "warn"):
                joint = set(getattr(labels["joint"], key)[q])
                single = set(getattr(labels[name], key)[q])
                primary = set(getattr(labels["primary"], key)[q])
                if not joint <= single <= primary:
                    raise ValueError("An exclusion added a matching review")


def _counts(label, positions, qs):
    """Deduplicate source reviews and physical clause positions within family."""
    active = [q for q in qs if label.by_q[q]]
    warning = [q for q in active if label.warn[q]]
    return dict(
        pairs=len(active), families=int(bool(active)),
        matching_reviews=len(set().union(*(label.by_q[q] for q in active))),
        matching_records=sum(len(label.by_q[q]) for q in active),
        matching_clauses=sum(len(positions[q]) for q in active),
        distinct_clauses=len(set().union(*(positions[q] for q in active))),
        warning_pairs=len(warning), warning_families=int(bool(warning)),
        warning_records=sum(len(label.warn[q]) for q in warning),
    )


def _tally(totals, family, labels, positions):
    common = {q for q in family.qs if all(data.by_q[q] for data in labels.values())}
    for target in ("all", *family.qs):
        qs = family.qs if target == "all" else (target,)
        for name, label in labels.items():
            eligible = [q for q in qs if label.by_q[q]]
            populations = dict(rule=eligible,
                               primary_common=[q for q in eligible if labels["primary"].by_q[q]],
                               all_common=[q for q in qs if q in common])
            for support, selected in populations.items():
                group = totals[family.category, target, name, support]
                group.update(source_reviews=family.n, all_families=1, all_pairs=len(qs),
                             contributing_source_reviews=family.n if selected else 0)
                group.update(_counts(label, positions[name], selected))
                # Compare exclusions both to the full primary sample and within
                # the exact family-requirement cells supplying this estimate.
                same = _counts(labels["primary"], positions["primary"], selected)
                group.update({f"same_primary_{k}": same[k] for k in
                              ("matching_reviews", "matching_records", "matching_clauses")})


def _attrition(totals):
    for (category, target, name, support), group in totals.items():
        ref = totals[category, target, "primary", "rule"]
        row = dict(category=category, requirement=target, condition=name, support=support,
                   **group, no_evidence_pairs=group["all_pairs"] - group["pairs"])
        for field in ("pairs", "families", "matching_reviews", "matching_records",
                      "matching_clauses", "distinct_clauses", "warning_pairs", "warning_records"):
            excluded = ref[field] - group[field]
            row[f"{field}_removed"] = excluded
            row[f"{field}_removed_share"] = excluded / ref[field] if ref[field] else float("nan")
        yield row


def build(frame, families, exempt=False):
    """Relabel existing source positions without inspecting any ranked packet.

    The support columns refer to detectable mentions. Warning counts describe
    these same cells. Exclusions are relative to the unrestricted primary rule.
    The word table contains only terms from the public shopping prompts.
    """
    families = list(families)
    if (not families or len({f.family for f in families}) != len(families)
            or not frame.review_id.is_unique or set(frame.product_id) != {f.family for f in families}):
        raise ValueError("Expected the same unique evaluation families and reviews")
    if "split" in frame and not frame.split.eq("test").all():
        raise ValueError("Unexpected development row in evaluation")
    groups = frame.groupby("product_id", sort=False)
    labels, totals, vocabulary = {}, defaultdict(Counter), []
    terms = {}
    for category in sorted({f.category for f in families}):
        terms[category] = {q: exclusions(q, exempt) for q in requirements(category)}
        vocabulary.extend(vocabulary_table(category, terms[category]))
    for family in sorted(families, key=lambda f: (f.category, f.family)):
        group = groups.get_group(family.family)
        if (not group.category.eq(family.category).all() or tuple(group.review_id) != family.ids
                or tuple(terms[family.category]) != family.qs):
            raise ValueError("Family review positions or target requirements changed")
        mappings, positions = relabel(group.text, family.category, terms[family.category])
        _verify(family, mappings, positions, exempt)
        labels[family.family] = mappings
        _tally(totals, family, mappings, positions)
    return labels, pd.DataFrame(_attrition(totals)), pd.DataFrame(vocabulary)
