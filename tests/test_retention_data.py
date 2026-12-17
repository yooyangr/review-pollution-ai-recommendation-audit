"""Deterministic linkage and sampling checks using artificial fixtures."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from analysis.retention import audit_data as audit
from analysis.retention.prepare_data import flag_overlap, mark_duplicates, overlap_counts, split_for
from analysis.retention.reconstruct_sample import family_key, index_candidates, match, rebuild_catalog, row_key


class LoadTests(unittest.TestCase):
    def test_jsonl_and_inclusive_length(self):
        with TemporaryDirectory() as folder, patch.object(audit, "DATA", Path(folder)):
            raw = Path(folder) / "raw"
            raw.mkdir()
            examples = [dict(text=text, parent_asin="x", asin="y", user_id="z")
                        for text in [None, "a" * 14, "é" * 15, "b" * 2000, "c" * 2001]]
            (raw / "demo_reviews.jsonl").write_text(
                "\n\n".join(map(json.dumps, examples)), encoding="utf-8"
            )
            (raw / "demo_meta.jsonl").write_text('{"title": "Demo"}', encoding="utf-8")
            df, meta = audit.load("demo", fingerprints=True)
            self.assertEqual(df.text[0], "")
            self.assertEqual(audit.usable(df).index.tolist(), [2, 3])
            self.assertEqual(meta.title.tolist(), ["Demo"])

    def test_invalid_parent_and_tie_break(self):
        with self.assertRaises(ValueError):
            family_key("gift_cards", "")
        df = pd.DataFrame({"parent_asin": ["b"] * 8 + ["a"] * 8 + [None] * 8 + ["z"] * 7})
        meta = pd.DataFrame({"parent_asin": ["b", "a", None, "z"],
                             "title": ["long title"] * 4, "rating_number": [7, 7, 9, 20]})
        top = rebuild_catalog("gift_cards", df, meta)
        self.assertEqual(top.parent_asin.tolist(), ["a", "b"])
        self.assertEqual(top.product_id.tolist(), ["G001", "G002"])

    def test_atomic_stable_gzip(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "pairs.csv.gz"
            audit.write_table([dict(row=1, text="élan")], path)
            first = path.read_bytes()
            audit.write_table([dict(row=1, text="élan")], path)
            self.assertEqual(first, path.read_bytes())
            with patch.object(pd.DataFrame, "to_csv", side_effect=OSError):
                with self.assertRaises(OSError):
                    audit.write_table([dict(row=2)], path)
            self.assertEqual(first, path.read_bytes())
            self.assertEqual(list(path.parent.glob("*.tmp")), [])


class MappingTests(unittest.TestCase):
    def setUp(self):
        self.raw = dict(product_id="P007", parent_asin="p", asin="child", user_id="visitor",
                        timestamp=167, rating=4, text="Test evidence.", helpful_vote=2,
                        verified_purchase=False)
        self.observed = SimpleNamespace(**self.raw, review_id="ff27477f9ee562f3")

    def check_rows(self, *rows):
        return match(self.observed, index_candidates(pd.DataFrame(rows)))

    def test_duplicate_ids_same_child(self):
        self.assertEqual(self.check_rows(self.raw, self.raw), ("resolved", 2, [0, 1]))
        self.assertNotEqual(row_key("test", 0), row_key("test", 1))

    def test_missing_cross_product_and_ambiguous_children(self):
        other = dict(self.raw, asin="another")
        self.assertEqual(self.check_rows(self.raw, other)[0], "ambiguous")
        self.assertEqual(self.check_rows(dict(self.raw, asin=None))[0], "missing_child")
        self.assertEqual(self.check_rows(dict(self.raw, product_id="P008"))[0], "unmatched")
        self.assertEqual(self.check_rows(dict(self.raw, helpful_vote=4))[0], "unmatched")
        self.assertEqual(self.check_rows(self.raw, dict(other, helpful_vote=4)), ("resolved", 2, [0]))


class PartitionTests(unittest.TestCase):
    def test_family_assignment(self):
        keys = [family_key("test", str(i)) for i in range(40)]
        assigned = {k: split_for(k, False) for k in keys}
        self.assertEqual({k: split_for(k, False) for k in reversed(keys)}, assigned)
        self.assertEqual(set(assigned.values()), {"dev", "test"})
        self.assertEqual({split_for(k, True) for k in keys}, {"dev"})

    def test_duplicate_and_shared_wording(self):
        frame = pd.DataFrame(dict(
            original=[False, True, False, False], product_id=["a", "a", "a", "b"],
            text=["fine   copy", "FINE COPY", "fine copy!", "Fine copy"],
            split=["dev", "dev", "dev", "test"],
        ))
        flagged = flag_overlap(mark_duplicates(frame))
        self.assertEqual(flagged.keep.tolist(), [False, True, True, True])
        self.assertEqual(flagged.near_keep.tolist(), [False, True, False, True])
        self.assertEqual(flagged.shared.tolist(), [True, True, False, True])
        self.assertTrue(flagged.near_shared.all())

    def test_leakage_rejected(self):
        frame = pd.DataFrame(dict(
            category=["subscription_boxes"] * 2, product_id=["a", "a"], split=["test", "dev"],
            keep=[True, True], shared=[False, False], text=["one", "two"],
        ))
        with self.assertRaisesRegex(ValueError, "Partition overlap"):
            list(overlap_counts(frame))


if __name__ == "__main__":
    unittest.main()
