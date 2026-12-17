import random
import unittest
from types import SimpleNamespace
import pandas as pd

from analysis.retention.common import DESIGN, REQUESTS
from analysis.retention.label_evidence import claims, requirements, direction
from analysis.retention.evaluate_retention import Labels, measures
from analysis.retention.retrieval_methods import Ranking, attributes, words
from analysis.run_retrieval_defense_audit import score_and_select


class EvidenceTests(unittest.TestCase):
    def test_mixed_statement(self):
        items = claims("It arrived quickly, but I could not use it in the store.", "gift_cards")
        signs = {c["requirement"]: c["direction"] for c in items}
        self.assertEqual(signs["store"], "negative")
        self.assertEqual(signs["timing"], "positive")

    def test_negation(self):
        for s in ("not hard to use", "no damage", "nothing was missing", "no problems"):
            self.assertEqual(direction(s), "positive")
        for s in ("never arrived", "not easy to cancel", "couldn't be activated"):
            self.assertEqual(direction(s), "negative")

    def test_truncation_and_control(self):
        rows = [SimpleNamespace(text="x " * 210 + "The packaging was damaged.")]
        self.assertFalse(Labels(rows, "subscription_boxes").warn["damage"])
        self.assertEqual(Labels(rows, "subscription_boxes", 2000).warn["damage"], {0})
        self.assertFalse(Labels(rows, "subscription_boxes").control)
        self.assertEqual(Labels([SimpleNamespace(text="battery life")], "gift_cards").control, {0})

    def test_taxonomy(self):
        self.assertEqual(len(REQUESTS), 20)
        for cat in DESIGN["generic"]:
            self.assertEqual(len(requirements(cat)), 10)
            for q in requirements(cat):
                self.assertNotEqual(REQUESTS[q]["request"], REQUESTS[q]["paraphrase"])
        self.assertEqual({c["requirement"] for c in claims("Hard to cancel", "subscription_boxes")}, {"cancel"})

    def test_loss_and_replacement(self):
        out = measures(range(10), range(1, 11), 11, {0:"negative", 10:"negative"}, {0, 10})
        self.assertEqual((out["oer"], out["rer"], out["coverage"], out["warning"]), (.9, 0, 1, 0))
        self.assertEqual((out["recall"], out["precision"], out["net"]), (.5, .1, 0))
        self.assertEqual((out["type_replaced"], out["same_direction"], out["types_lost"]), (1, 1, 0))
        self.assertEqual((out["omission"], out["baseline_warning_loss"]), (.5, 1))

    def test_low_overlap_gain(self):
        x = measures(range(5), range(4, 9), 9, {4:"positive", 6:"positive"}, set())
        self.assertEqual((x["oer"], x["rer"], x["new"], x["lost"], x["redundant"]), (.2, 1, 1, 0, 1))
        self.assertEqual(x["gap"], -.8)

    def test_missing_and_synthetic(self):
        x = measures([0,1,2], [1,3,4], 4, {3:"mixed"}, {3})
        self.assertEqual((x["retained"],x["removed"],x["added"],x["synthetic"]), (1,2,2,1))
        self.assertEqual((x["recall"], x["precision"]), (1, 1/3))
        self.assertTrue(all(x[k] is None for k in ("warning", "rer", "gap")))
        self.assertIsNone(measures([0], [1], 1, {}, set())["recall"])
        with self.assertRaises(ValueError):
            measures([0], [1,2], 3, {}, set())

    def test_compatibility(self):
        cat = "subscription_boxes"
        text = ["very good quality", "best value", "best value", "arrived on time",
                "unrelated", "great subscription box for children", "quality gift"]
        frame = pd.DataFrame([dict(text=t, rating=4, review_id=str(i), helpful_vote=i%2,
                                   verified_purchase=i%3!=0, product_id="p", normalized_text=t,
                                   is_synthetic_pollution=False) for i, t in enumerate(text)])
        desc = "gift subscription"
        catalog = pd.DataFrame([dict(product_id="p", product_text=desc)])
        for seed in [123, 456]:
            rows = list(frame.itertuples())
            random.Random(seed).shuffle(rows)
            rank = Ranking([attributes(r, words(desc)) for r in rows], cat)
            common, aware = rank.ranks(3, requirements(cat))
            for name, historical in [("lexical","baseline"), ("provenance","provenance"),
                                     ("coordination","coordination"), ("hybrid","robust_hybrid")]:
                ref = score_and_select(frame, catalog, DESIGN["generic"][cat], 3, historical)
                self.assertEqual([rows[i].review_id for i in common[name]], list(ref.review_id))
            self.assertTrue(all(len(set(ids)) == 3 for d in [common, *aware.values()] for ids in d.values()))
            if seed == 123:
                first = {m: [rows[i].review_id for i in ix] for m, ix in common.items()}
            else:
                self.assertEqual(first, {m: [rows[i].review_id for i in ix] for m, ix in common.items()})
