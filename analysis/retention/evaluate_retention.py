"""Counts first. Undefined rates are left missing throughout aggregation."""
from collections import defaultdict

from .label_evidence import claims, requirements, normalize, CONTROL
from .retrieval_methods import words, request_words

DIRECTIONS = ("positive", "negative", "mixed", "neutral")


def ratio(x, n):
    return x / n if n else None


def review_labels(found):
    grouped = defaultdict(set)
    for c in found:
        grouped[c["requirement"]].add(c["direction"])
    return {q: ("mixed" if "mixed" in s or {"negative", "positive"} <= s else
                "negative" if "negative" in s else "positive" if "positive" in s else "neutral")
            for q, s in grouped.items()}


class Labels:
    """Sparse mapping of requirement -> review position -> review direction."""
    def __init__(self, rows, category, budget=420, broad=False, negate=True,
                 disjoint=False, log=None):
        self.by_q = {q: {} for q in requirements(category)}
        self.warn = {q: set() for q in self.by_q}
        self.control = set()
        exclude = {q: request_words(q) for q in self.by_q} if disjoint else {}
        for i, row in enumerate(rows):
            text = row.text[:budget]
            if CONTROL.search(normalize(text)):
                self.control.add(i)
            found = claims(text, category, broad, negate)
            if disjoint:
                found = [c for c in found if not (words(c["span"]) & exclude[c["requirement"]])]
            if log is not None:
                for c in found:
                    log.writerow((row.product_id, row.review_id, budget, c["requirement"], c["span"],
                                  c["direction"], "reviewer report", "candidate", "unverified", "rules-v1"))
            for q, val in review_labels(found).items():
                self.by_q[q][i] = val
                if val in {"negative", "mixed"}:
                    self.warn[q].add(i)


def measures(base, chosen, n, labels, warnings):
    """Indices >= n identify added attack records. They cannot be reference positives."""
    b, f = set(base), set(chosen)
    k = len(b)
    if len(f) != k or not k or max(b) >= n:
        raise ValueError("Mismatched budgets or contaminated reference")
    synthetics = sum(i >= n for i in f)
    r = labels.keys()
    rb, rf = b & r, f & r
    wb, wf = b & warnings, f & warnings
    kept, gone, new = rb & rf, rb - rf, rf - rb
    db, df, dk = ({labels[i] for i in group} for group in (rb, rf, kept))
    oer = len(b & f) / k
    rer = ratio(len(kept), len(rb))
    wr = ratio(len(wb & wf), len(wb))
    return dict(
        slots=k, retained=len(b & f), removed=len(b - f), added=len(f - b),
        exposed=int(synthetics > 0), synthetic=synthetics, synthetic_share=synthetics/k,
        oer=oer, rer=rer, gap=None if rer is None else oer-rer,
        pool_r=len(r), base_r=len(rb), found_r=len(rf), kept_r=len(kept),
        lost=len(gone), new=len(new), net=len(new)-len(gone),
        recall=ratio(len(rf), len(r)), precision=len(rf)/k,
        covered=int(bool(rf)), coverage=int(bool(rf)) if r else None,
        lost_all=int(not rf) if rb else None,
        pool_w=len(warnings), base_w=len(wb), kept_w=len(wb & wf), found_w=len(wf),
        warning=wr, baseline_warning_loss=None if wr is None else 1-wr,
        omission=ratio(len(warnings-wf), len(warnings)),
        warning_coverage=int(bool(wf)) if warnings else None,
        types_kept=len(db & df), types_lost=len(db-df), types_new=len(df-db),
        type_replaced=len((db & df)-dk), redundant=len(rf)-len(df),
        same_direction=sum(labels[i] in df for i in gone),
        from_new=sum(labels[i] in (df-dk) for i in gone))
