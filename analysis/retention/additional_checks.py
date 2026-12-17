"""Diagnostics after the main evaluation. No changes to the fitted policies or labels."""
from collections import Counter, defaultdict

from .audit_data import load, usable, CATEGORIES
from .common import table, DESIGN
from .evaluate_retention import review_labels, Labels
from .label_evidence import claims, requirements
from .retrieval_methods import request_words, words


def topic_check(rows, category):
    """Repeat the term exclusion without penalizing first-person wording alone."""
    obj = Labels([], category)
    terms = {q:request_words(q)-{"i","need","want"} for q in requirements(category)}
    for i, row in enumerate(rows):
        clauses = claims(row.text[:DESIGN["budget"]], category)
        kept = [c for c in clauses if not terms[c["requirement"]] & words(c["span"])]
        for q, val in review_labels(kept).items():
            obj.by_q[q][i] = val
            if val in ("mixed","negative"):
                obj.warn[q].add(i)
    return obj


def full_population():
    """All length-screened records, including duplicates and small families. Descriptive only."""
    out = []
    for cat in CATEGORIES:
        raw, _ = load(cat)
        frame = usable(raw)
        tally = defaultdict(Counter)
        families = defaultdict(set)
        for r in frame.itertuples():
            full = review_labels(claims(r.text, cat))
            visible = full if len(r.text) <= 420 else review_labels(claims(r.text[:420],cat))
            for q in full.keys() | visible.keys():
                c = tally[q]
                for kind, labels in [("full",full),("visible",visible)]:
                    if q in labels:
                        c[kind] += 1
                        c[kind+"_"+labels[q]] += 1
                        families[q,kind].add(r.parent_asin)
                c["hidden"] += int(q in full and q not in visible)
                c["hidden_warning"] += int(full.get(q) in {"negative","mixed"}
                                          and visible.get(q) not in {"negative","mixed"})
        for q in requirements(cat):
            out.append(dict(category=cat, requirement=q, rows=len(frame),
                            families=frame.parent_asin.nunique(), full_families=len(families[q,"full"]),
                            visible_families=len(families[q,"visible"]),**tally[q]))
    import pandas as pd
    table("screened_attributes",pd.DataFrame(out).fillna(0))
