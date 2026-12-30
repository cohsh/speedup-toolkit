import json
from pathlib import Path
import unittest

from speedup_toolkit import analyze, compare_metric, describe_pairs, schedule, summarize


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

    def test_metric_adapter_and_all_pairs(self):
        from speedup_toolkit import combine

        single = compare_metric([2, 4], [1, 3], policy="historical", limit=1, all_pairs=True)
        self.assertEqual(single["historical_candidate_over_baseline"], [0.5, 1.5, 0.25, 0.75])
        self.assertEqual(single["decision_range"], [0.25, 1.5])
        self.assertEqual(single["baseline"], summarize([2, 4]))
        self.assertEqual(combine([single["status"], "regression"]), "regression")
        self.assertEqual(combine(["invalid", "regression"]), "invalid")
        for a, b in (([], []), ([1], [1, 2]), ([1], [False])):
            with self.assertRaises(ValueError):
                compare_metric(a, b, policy="paired", limit=1)
        with self.assertRaises(ValueError):
            combine(["unknown"])

    def test_descriptive_pairs(self):
        base, trial = [6, 2, 10, 4], [2, 4, 5, 4]
        result = describe_pairs(base, trial)
        self.assertEqual(result, dict(
            baseline=dict(min=2, max=10, median=5, mad=2),
            candidate=dict(min=2, max=5, median=4, mad=0.5),
            candidate_over_baseline=0.8, baseline_over_candidate=1.25, order_reversal=True,
            paired_baseline_over_candidate=dict(min=0.5, max=3, median=1.5, mad=0.75)))
        scored = compare_metric(base, trial, policy="median", limit=0.8)
        self.assertEqual(scored["status"], "within_budget")
        self.assertEqual(scored["paired_candidate_over_baseline"], [1 / 3, 2, 0.5, 1])
        self.assertNotIn("paired_baseline_over_candidate", scored)
        for key in result.keys() & scored.keys():
            self.assertEqual(result[key], scored[key])
        self.assertFalse(describe_pairs([2], [2])["order_reversal"])

    def test_missing_and_zero_are_descriptive_only(self):
        self.assertEqual(summarize([0], allow_missing=True), dict(min=0, max=0, median=0, mad=0))
        for value in (None, 0):
            data = [value, 2, 3]
            result = describe_pairs(data, [1, 2, 3])
            if value is None:
                self.assertIsNone(result["baseline"])
            else:
                self.assertEqual(result["baseline"], dict(min=0, max=3, median=2, mad=1))
            self.assertEqual(result["candidate"], summarize([1, 2, 3]))
            self.assertEqual(describe_pairs([1, 2, 3], data)["candidate"], result["baseline"])
            for key in ("baseline_over_candidate", "candidate_over_baseline",
                        "paired_baseline_over_candidate", "order_reversal"):
                self.assertIsNone(result[key])
            with self.assertRaises(ValueError):
                summarize(data)
            with self.assertRaises(ValueError):
                compare_metric(data, [1, 2, 3], policy="median", limit=1)

    def test_descriptive_input_validation(self):
        for value in (False, -1, float("inf"), float("nan"), "1"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                describe_pairs([None, 1], [0, value])
        for a, b in (([], []), ([None], [0, 1])):
            with self.assertRaises(ValueError):
                describe_pairs(a, b)
