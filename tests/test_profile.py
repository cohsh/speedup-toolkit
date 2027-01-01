import json
from pathlib import Path
import unittest

from speedup_toolkit import profile, rank_profiles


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

    def test_replan_without_raw_samples(self):
        short = profile(wall_seconds=[4, 4], stages={"copy": [2, 2]})
        long = profile(wall_seconds=[12, 12], stages={"solve": [4, 4]})
        cases = dict(short=short, long=long, skipped=dict(reason="unequal work"))
        plans = [dict(id=k, stage=k, method="batch", stage_speedup=2)
                 for k in ("copy", "solve", "write")]
        first = rank_profiles(cases=cases, proposals=plans)
        self.assertEqual(first["next_candidate"], "solve")
        self.assertEqual(first["unmeasured"], ["write"])
        self.assertEqual(first["cases"]["skipped"], cases["skipped"])
        self.assertEqual(first["cases"]["short"]["unmeasured"], ["solve", "write"])
        self.assertAlmostEqual(first["ranked"][0]["estimated_speedup"], 16/14)
        second = rank_profiles(cases=first["cases"], proposals=plans, attempted=["solve"])
        self.assertEqual(second["next_candidate"], "copy")
        self.assertEqual(second["ranked"][0]["cases"], {"short": 4/3})
        self.assertEqual(short["ranked"], [])
        self.assertEqual(first["cases"]["long"]["next_candidate"], "solve")
        self.assertIsNone(second["cases"]["long"]["next_candidate"])
        empty = rank_profiles(cases={"only": cases["skipped"]}, proposals=plans)
        self.assertIsNone(empty["next_candidate"])

    def test_cached_reports_and_unmeasured_plans_are_checked(self):
        case = profile(wall_seconds=[1, 2], stages={"read": [1, 1]})
        for invalid in (dict(case, diagnostic_only=False), dict(case, repeats=1),
                        dict(case, reason="both"), dict(case, wall_seconds={}),
                        dict(case, stages=dict(read={})), dict(case, stages={})):
            with self.subTest(case=invalid), self.assertRaises(ValueError):
                rank_profiles(cases={"test": invalid}, proposals=[])
        proposal = dict(id="p", stage="absent", method="cache", stage_speedup=2)
        for plan in ([proposal, proposal], [dict(proposal, stage_speedup=1)]):
            with self.assertRaises(ValueError):
                rank_profiles(cases={"test": case}, proposals=plan, attempted=["p"])
        case["stages"]["read"]["wall_fraction"]["max"] = 2
        with self.assertRaises(ValueError):
            rank_profiles(cases={"test": case}, proposals=[])
