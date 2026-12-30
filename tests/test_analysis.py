import json
from pathlib import Path
import unittest

from speedup_toolkit import analyze, schedule


class Analysis(unittest.TestCase):
    def setUp(self):
        self.params = json.loads((Path(__file__).parents[1] / "examples/paired.json").read_text())

    def check(self, **changes):
        return analyze(**{**self.params, **changes})

    def test_order(self):
        plan = list(schedule(2, 1, "candidate"))
        self.assertEqual(plan, [(-1, ("baseline", "candidate")), (0, ("candidate", "baseline")),
                                (1, ("baseline", "candidate"))])

    def test_verdict_is_separate_from_speedup(self):
        result = self.check()
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["speedup"], 10 / 9)
        self.assertTrue(result["metrics"]["wall_seconds"]["order_reversal"])
        self.assertEqual(result["rss_change_fraction"], -0.25)
        self.assertEqual(self.check(policy="median")["status"], "within_budget")

    def test_not_median_of_pairwise_speedups(self):
        self.params["baseline"]["wall_seconds"] = [8, 20, 28]
        self.params["candidate"]["wall_seconds"] = [4, 10, 7]
        self.assertEqual(self.check()["speedup"], 20 / 7)

    def test_exact_limit_and_regression(self):
        self.params["candidate"]["wall_seconds"] = [11] * 3
        self.assertEqual(self.check()["status"], "within_budget")
        result = self.check(wall_limit=1.09)
        self.assertEqual(result["status"], "regression")
        self.assertIn("speedup", result)

    def test_stored_control_uses_unpaired_range(self):
        self.params["baseline"]["wall_seconds"] = [5, 10, 20]
        self.params["candidate"]["wall_seconds"] = [4, 8, 16]
        result = self.check(policy="historical")
        self.assertTrue(result["diagnostic_only"])
        self.assertEqual(result["status"], "inconclusive")
        self.assertEqual(result["metrics"]["wall_seconds"]["decision_range"], [0.2, 3.2])

    def test_science_gate(self):
        self.assertNotIn("speedup", self.check(validation="failed"))
        result = self.check(validation="unresolved", policy="median")
        self.assertTrue(result["diagnostic_only"])
        self.assertEqual(result["status"], "inconclusive")

    def test_reject_missing_or_bad_samples(self):
        for values in ([1, 2], [1, 2, None], [1, 2, 0], [1, True, 2], [1, 2, float("inf")]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.params["candidate"]["wall_seconds"] = values
                self.check()
        with self.assertRaises(ValueError):
            self.check(repeats=False)
