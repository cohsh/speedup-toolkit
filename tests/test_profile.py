import json
from pathlib import Path
import unittest

from speedup_toolkit import profile


class Profile(unittest.TestCase):
    def test_overlapping_stages_and_next_experiment(self):
        example = Path(__file__).parents[1] / "examples/profile.json"
        record = json.loads(example.read_text())
        result = profile(**record)
        self.assertTrue(result["diagnostic_only"])
        self.assertEqual(result["bottleneck"], "compute")
        self.assertEqual(result["next_candidate"], "batch")
        self.assertEqual([row["id"] for row in result["ranked"]], ["batch", "blocking"])
        self.assertAlmostEqual(result["ranked"][0]["estimated_speedup"], 1.5)
        record["attempted"].extend(["batch", "blocking"])
        self.assertIsNone(profile(**record)["next_candidate"])

    def test_fractions_use_the_corresponding_wall_sample(self):
        result = profile(wall_seconds=[4, 8, 16], stages={"a": [3, 2, 8], "b": [2, 4, 4]})
        self.assertEqual(result["stages"]["a"]["wall_fraction"],
                         dict(min=0.25, median=0.5, max=0.75, mad=0.25))
        self.assertEqual(result["bottleneck"], "a")

    def test_requires_aligned_elapsed_intervals(self):
        for stages in ({}, {"a": [1]}, {"a": [2, 1]}, {"a": [True, 1]}, {"": [1, 1]}):
            with self.subTest(stages=stages), self.assertRaises(ValueError):
                profile(wall_seconds=[1, 2], stages=stages)
        with self.assertRaises(ValueError):
            profile(wall_seconds=[1], stages={"a": [1]})

    def test_validate_even_skipped_proposals(self):
        item = dict(id="x", stage="a", stage_speedup=2, method="Batch work")
        for invalid in (item, dict(item, id="y", stage="b"), dict(item, id="z", stage_speedup=1)):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                profile(wall_seconds=[1, 2], stages={"a": [1, 2]},
                        proposals=[item, invalid], attempted=["x", "y", "z"])
