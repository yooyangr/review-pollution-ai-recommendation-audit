"""Common family bootstrap draws for pointwise intervals on paired rates."""
import numpy as np
import pandas as pd

from analysis.retention.common import PLAN, SEED


def paired(series, draws, minimum):
    x = np.asarray(series, dtype=float)
    valid = np.isfinite(x)
    n = int(valid.sum())
    center = float(x[valid].mean()) if n else np.nan
    if n < minimum:
        return center, np.nan, np.nan
    # A draw carries the entire family. Its weight is zero for an undefined target.
    weights = draws @ valid.astype(float)
    total = draws @ np.where(valid, x, 0.)
    values = np.divide(total, weights, out=np.full_like(total, np.nan), where=weights > 0)
    return center, *np.nanpercentile(values, [2.5, 97.5])


def bootstrap_weights(n, seed=SEED, samples=PLAN["draws"]):
    if not n:
        raise ValueError("Empty family frame")
    indices = np.random.default_rng(seed).integers(0, n, (samples, n))
    offset = np.arange(samples)[:, None] * n
    return np.bincount((indices + offset).ravel(), minlength=samples*n).reshape(samples, n).astype(float)


def estimates(families, contrasts):
    rows = []
    for category in sorted({f.category for f in families}):
        keys = sorted(f.family for f in families if f.category == category)
        weights = bootstrap_weights(len(keys))
        for cat, analysis, contrast, series, pairs in contrasts:
            if cat != category:
                continue
            if not series.index.is_unique or not set(series.index) <= set(keys):
                raise ValueError("Family outside resampling frame")
            sample = series.reindex(keys).astype(float)
            n = int(sample.count())
            estimate, lower, upper = paired(sample, weights, PLAN["min_clusters"])
            rows.append(dict(category=cat, analysis=analysis, contrast=contrast,
                             families=n, pairs=pairs, category_families=len(keys),
                             estimate=estimate, lower=lower, upper=upper,
                             estimate_pp=100*estimate, lower_pp=100*lower, upper_pp=100*upper,
                             draws=PLAN["draws"] if n >= PLAN["min_clusters"] else 0,
                             seed=SEED))
    table = pd.DataFrame(rows)
    if len(rows) != len(contrasts) or table.duplicated(["category","analysis","contrast"]).any():
        raise ValueError("Incomplete or repeated statistical comparison")
    return table