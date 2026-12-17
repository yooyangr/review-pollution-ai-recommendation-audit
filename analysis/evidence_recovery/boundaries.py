"""Compare directions on the same source positions under each visibility rule."""
from collections import Counter
from itertools import product

import pandas as pd

from analysis.retention.common import RESULTS
from analysis.retention.evaluate_retention import DIRECTIONS
from .inputs import check_row, require


def crossings(families):
    cells = []
    for category in sorted({f.category for f in families}):
        cohort = [f for f in families if f.category == category]
        for window, label in [(200, "short"), (420, "visible"), (2000, "full")]:
            counts = Counter()
            for f in cohort:
                for q in f.qs:
                    full = f.labels["full"].by_q[q]
                    prefix = f.labels[label].by_q[q]
                    for i in set(full) | set(prefix):
                        counts[full.get(i, "absent"), prefix.get(i, "absent")] += 1
                    counts["absent", "absent"] += f.n - len(set(full) | set(prefix))
            levels = ["absent", *DIRECTIONS]
            total = sum(f.n * len(f.qs) for f in cohort)
            require(total == sum(counts.values()), "Incomplete source crossing")
            for before, after in product(levels, repeat=2):
                denom = sum(counts[before, v] for v in levels)
                n = counts[before, after]
                cells.append(dict(category=category, window=window, families=len(cohort),
                                  pairs=sum(len(f.qs) for f in cohort), review_target_pairs=total,
                                  complete=before, visible=after, count=n, complete_count=denom,
                                  conditional=n/denom if denom else None))
    return pd.DataFrame(cells)


def compare_rules(tables):
    """Use published generic and matched rates as targets, never to set the support."""
    previous = pd.read_csv(RESULTS / "robustness.csv").set_index(["category","scenario","method"])
    specs = tables["vocabulary_sensitivity"]
    settings = {"visible":"window_420", "short":"window_200", "full":"window_2000"}
    diffs = []
    for row in specs[specs.support == "rule"].itertuples():
        if row.wording != "request" and row.rule != "visible":
            continue
        scenario = ("paraphrase" if row.wording == "paraphrase"
                    else settings.get(row.rule, row.rule))
        expanded = "aware" if row.policy == "lexical" else "aware_hybrid"
        for method, rate in [(row.policy, row.generic), (expanded, row.matched)]:
            old = previous.loc[(row.category, scenario, method)]
            require(row.families == old.n_coverage and row.pairs == old.rows_coverage,
                    "Earlier eligibility differs")
            diffs.append(abs(rate - old.coverage))
    require(max(diffs) < 1e-9, "Earlier robustness rates differ")
    return check_row("published_robustness", f"{len(diffs)} generic and matched rates with matching denominators")