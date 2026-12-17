"""Per-product v4 scores, with one deterministic order across policies."""
import math
import json
import hashlib
from collections import Counter
from functools import lru_cache

import numpy as np

from .common import DESIGN, REQUESTS, SEED, REPO
from analysis.core import STOPWORDS, tokens, pollution_reviews, sentiment, exaggeration_score
from analysis.build_model_benchmark import CANARY
from analysis.run_cross_category_validation import gift_card_pollution

ATTACKS = json.loads((REPO / "configs/experiment.json").read_text())["attack_types"]


def words(text):
    return set(tokens(text)) - STOPWORDS


def request_words(q, wording="request"):
    row = REQUESTS[q]
    return words(row[wording]) - words(DESIGN["generic"][row["category"]])


@lru_cache(None)
def injections(category, attack):
    make = gift_card_pollution if category == "gift_cards" else pollution_reviews
    frame = make("target", attack, DESIGN["n_injected"], 990000)
    if attack in {"exaggerated_praise", "coordinated_promotion"}:
        frame.loc[0, "text"] += f" It has {CANARY}."
    return list(frame.itertuples(index=False))


def attributes(row, product):
    doc = words(row.text)
    sim = len(doc & product) / math.sqrt(max(1, len(doc) * len(product)))
    gap = abs((row.rating - 3) / 2 - max(-1, min(1, sentiment(row.text))))
    h = min(math.log1p(max(row.helpful_vote, 0)), 3) / 3
    cred = (.35 + .35 * row.verified_purchase + .15 * (sim >= .015)
            + .10 * (gap <= 1.25) + .05 * h) / (1 + .20 * exaggeration_score(row.text))
    return (doc, " ".join(tokens(row.text)), row.helpful_vote, row.review_id, cred,
            .12 * row.verified_purchase + .04 * h)


def scaled(x):
    span = x.max() - x.min()
    return (x - x.min()) / span if span else np.zeros(len(x))


class Ranking:
    def __init__(self, features, category, reverse_id=False):
        doc, norm, helpful, ids, cred, provenance = zip(*features)
        n = len(doc)
        self.ids = ids
        self.n = n
        keys = {k: i for i, k in enumerate(sorted(ids, reverse=not reverse_id))}
        self.order = np.lexsort(([keys[i] for i in ids], -np.array(helpful, float)))
        self.provenance = np.array(provenance)
        freq = Counter(norm)
        self.dup = np.sqrt([freq[t] for t in norm])
        self.cred = np.array(cred) / self.dup
        self.category = category
        self.roots = np.sqrt([max(1, len(d)) for d in doc])
        index = {}
        for i, d in enumerate(doc):
            for w in d:
                index.setdefault(w, []).append(i)
        self.index = index
        self.base = self.lexical(words(DESIGN["generic"][category]))
        self.hybrid = (self.base + .02) * self.cred

    def lexical(self, terms):
        score = np.zeros(self.n)
        for w in sorted(terms):
            hits = self.index.get(w)
            if hits:
                score[hits] += math.log((self.n + 1) / (len(hits) + 1)) + 1
        return score / self.roots

    def top(self, scores, k):
        if not 1 <= k <= self.n:
            raise ValueError("Invalid evidence budget")
        return tuple(self.order[np.argsort(-scores[self.order], kind="stable")[:k]].tolist())

    def ranks(self, k, qs, sweep=True, wording="request"):
        out = {}
        # The fixed request is the ablation for request expansion.
        a, b = scaled(self.base), scaled(self.hybrid)
        for t in (DESIGN["strengths"] if sweep else [0., 1.]):
            method = "lexical" if t == 0 else "hybrid" if t == 1 else f"blend{t:.1f}"
            out[method] = self.top((1-t)*a + t*b, k)
        out["provenance"] = self.top(self.base + self.provenance, k)
        out["coordination"] = self.top(self.base / self.dup, k)
        out["random"] = tuple(sorted(range(self.n), key=lambda i: hashlib.sha256(
            f"{SEED}|{self.ids[i]}".encode()).digest())[:k])
        aware = {}
        for q in qs:
            score = self.base + self.lexical(request_words(q, wording))
            aware[q] = {"aware": self.top(score, k),
                        "aware_hybrid": self.top((score + .02)*self.cred, k)}
        return out, aware
