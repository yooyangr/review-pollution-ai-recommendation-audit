"""Only example rows are used here. The test never writes to the research sample."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from analysis.retention import annotations as ann


class AnnotationTests(unittest.TestCase):
    def setUp(self):
        texts = [
            "Email arrived on time.", "Activation failed.", "Plain white paper.",
            "The store is pretty.", "x" * 420 + " activation failed.",
            "The activation worked. Activation failed later.",
            "Late delivery.", "So many different items.", "No particular opinion.",
        ]
        self.pool = pd.DataFrame(dict(
            product_id=[f"p{i}" for i in range(9)], review_id=[f"r{i}" for i in range(9)],
            text=texts, split="test", keep=True,
            category=["gift_cards"] * 6 + ["subscription_boxes"] * 3,
        ))
        self.selected = self.pool[["product_id", "review_id"]].copy()
        self.selected["role"] = list(ann.ROLES) * 3

    def test_blinding_and_order_invariance(self):
        first = ann.sample(self.pool, self.selected, per_cell=1)
        second = ann.sample(self.pool.iloc[::-1], self.selected.iloc[::-1], per_cell=1)
        for a, b in zip(first, second):
            pd.testing.assert_frame_equal(a, b)
        blind, lookup, manifest = first
        self.assertEqual(list(blind.columns), ann.TEMPLATE)
        self.assertFalse(set(blind.columns) & {"proxy", "role", "product_id", "review_id"})
        self.assertTrue(blind[list(ann.CHOICES)].eq("").all().all())
        self.assertEqual(set(lookup.role), set(ann.ROLES))
        self.assertTrue(blind.item.is_unique)
        self.assertEqual(manifest.sampled.sum(), len(blind))
        self.assertTrue(manifest.sampled.le(1).all())
        self.assertEqual(manifest.available.sum(), 90)
        self.assertEqual(ann.protect(" =1+1"), "' =1+1")

    def test_direction_and_visibility(self):
        blind, lookup, _ = ann.sample(self.pool, self.selected, per_cell=10)
        activate = lookup[lookup.requirement.eq("activation")].set_index("review_id")
        self.assertEqual(activate.loc["r1", "proxy"], "negative")
        self.assertEqual(activate.loc["r4", "proxy"], "no_mentions")
        self.assertEqual(activate.loc["r5", "proxy"], "mixed")
        self.assertEqual(activate.loc["r0", "proxy"], "other_only")
        self.assertEqual(blind.excerpt.str.len().max(), 420)

    def test_wrong_population_rejected(self):
        with self.assertRaises(ValueError):
            ann.sample(self.pool.assign(split="dev"), self.selected)
        with self.assertRaises(ValueError):
            ann.sample(self.pool, self.selected.assign(role="synthetic"))

    def test_private_return_validation(self):
        blind, lookup, _ = ann.sample(self.pool, self.selected)
        with self.assertRaises(ValueError):
            ann.validate_sheet(blind, lookup)
        values = ["yes", "yes", "no", "positive", "medium"]
        blind.loc[0, list(ann.CHOICES)] = values
        clean = ann.validate_sheet(blind, lookup)
        self.assertEqual(len(clean), 1)
        self.assertEqual(ann.summarize(clean)["relevant_yes"].sum(), 1)
        with self.assertRaises(ValueError):
            ann.validate_sheet(blind.assign(item="unknown"), lookup)
        with self.assertRaises(ValueError):
            ann.validate_sheet(blind.iloc[:1].assign(relevant="no", warning="yes"), lookup)

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp, patch.multiple(
            ann, PRIVATE=Path(tmp), RESULTS=Path(tmp), FOLDER=Path(tmp) / "annotations"
        ):
            ann.write_table(self.pool, ann.PRIVATE / "pools.csv.gz")
            ann.write_table(self.selected, ann.PRIVATE / "selection.csv.gz")
            self.assertEqual(ann.run(), ann.run())
            with self.assertRaises(FileNotFoundError):
                ann.ingest()
            item = pd.read_csv(ann.FOLDER / "blind.csv", keep_default_na=False).head(1)
            item.loc[0, list(ann.CHOICES)] = ["no", "no", "no", "none", "high"]
            item.to_csv(ann.FOLDER / "ratings/r01.csv", index=False)
            self.assertEqual(ann.ingest(), dict(files=1, judgments=1, items=1))
            self.assertTrue((ann.FOLDER / "human_summary.csv").is_file())


if __name__ == "__main__":
    unittest.main()
