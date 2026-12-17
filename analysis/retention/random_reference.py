"""Diagnostic for repeated attack IDs. Preserve the frozen draw and check it analytically."""
from hashlib import sha256
from math import comb

import pandas as pd

from .common import SEED, DESIGN, table
from .retrieval_methods import ATTACKS
from .run_experiment import select, pools


def run():
    k = DESIGN["k"]
    m = DESIGN["n_injected"]
    result = []
    frame = pools()
    for sample in ("dev","test","original"):
        data = select(frame, sample, 3 if sample=="original" else DESIGN["min_reviews"])
        for (cat, pid), group in data.groupby(["category","product_id"]):
            n = len(group)
            clean = [(sha256(f"{SEED}|{rid}".encode()).digest(),0) for rid in group.review_id]
            for attack in ATTACKS:
                added = [(sha256(f"{SEED}|{pid}|{attack}|{j}".encode()).digest(),1) for j in range(m)]
                selected = sorted(clean + added)[:k]
                count = sum(v for _,v in selected)
                result.append(dict(category=cat,sample=sample,attack=attack,
                                   expected_exposure=1-comb(n,k)/comb(n+m,k),
                                   expected_share=m/(n+m), observed_exposure=int(count>0),
                                   observed_share=count/k))
    df = pd.DataFrame(result)
    table("random_reference", df.drop(columns="attack").groupby(["sample","category"], as_index=False).mean())
