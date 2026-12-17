"""Deterministic checks for packet matching, tie order and mention counts in frozen packets."""
import unittest

import pandas as pd

from analysis.retention import reproduce_original_results as replay


def toy():
    catalog = pd.DataFrame([{"product_id": "p", "product_text": "sample product"}])
    reviews = pd.DataFrame([
        dict(product_id="p", review_id=str(i), text=f"review number {i}",
             normalized_text=f"review number {i}", verified_purchase=True, rating=4.0,
             helpful_vote=0, is_synthetic_pollution=False) for i in range(replay.K + 1)])
    return catalog, reviews


def packet(reviews):
    return [dict(condition="clean", target_product_id="p", query_type="generic", query="sample",
                 products=[dict(product_id="p", reviews=replay.v4.evidence_packet(reviews))])]


class ReplicationTests(unittest.TestCase):
    def test_lexical_tie_agreement(self):
        catalog, reviews = toy()
        k = replay.K
        v3, n = replay.v3.retrieve(reviews, "sample", k)
        v4 = replay.v4.score_and_select(reviews, catalog, "sample", k, "baseline")
        self.assertEqual(n, 0)
        self.assertEqual(v3, replay.v4.evidence_packet(v4))
        self.assertEqual(list(v4.review_id), [str(i) for i in range(k, 0, -1)])
        self.assertEqual(set(v4.review_id), set(replay.ranked_ids(reviews, catalog, "sample", k, 0)))
        alternate, _ = replay._rerank(reviews, catalog, "sample", reverse_id=True)
        self.assertEqual(alternate, {str(i) for i in range(k)})

    def test_repeated_packets_and_duplicate_rows(self):
        _, reviews = toy()
        doubled = pd.concat([reviews, reviews.iloc[[0]]], ignore_index=True)
        base = packet(reviews.iloc[:-1])
        hybrid = packet(reviews.iloc[1:])
        pairs = list(replay._pairs(doubled, [base * 4, hybrid * 4]))
        self.assertEqual(len(pairs), 1)
        b, h = pairs[0][-2:]
        self.assertEqual(b - h, {"0"})
        self.assertEqual(h - b, {str(replay.K)})
        self.assertEqual(len(b & h), replay.K - 1)

    def test_excerpts_must_resolve_uniquely(self):
        _, reviews = toy()
        reviews.loc[0, "text"] = "x" * 420 + " first"
        reviews.loc[1, "text"] = "x" * 420 + " second"
        tasks = packet(reviews.head(replay.K))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            list(replay._pairs(reviews, [tasks, tasks]))

    def test_directions_duplicate_and_replace(self):
        labels = {1: ["negative", "negative"], 2: ["negative", "positive"],
                  3: [], 4: ["positive", "neutral"]}
        result = replay._mentions({1, 2, 3}, {1, 3, 4}, labels)
        self.assertEqual(result["removed_warnings"], 1)
        self.assertEqual(result["retained_clauses"], 2)
        self.assertEqual(result["also_in_retained"], 1)
        self.assertEqual(result["only_in_replacements"], 1)
        self.assertEqual(result["directions_lost"], 0)
        self.assertEqual(result["directions_gained"], 1)

    def test_invisible_warning(self):
        text = {"r": "x" * 420 + ". The package was damaged."}
        views = replay._label_views(text, {"r"})
        self.assertEqual(views["full"]["damage"]["r"], ["negative"])
        self.assertEqual(views["visible"]["damage"]["r"], [])


if __name__ == "__main__":
    unittest.main()
