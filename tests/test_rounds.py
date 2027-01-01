import json
from pathlib import Path
import unittest

from speedup_toolkit.rounds import assess_rounds


class AdapterRounds(unittest.TestCase):
    def setUp(self):
        example = Path(__file__).parents[1] / "examples" / "rounds.json"
        self.record = json.loads(example.read_text(encoding="utf-8"))
        self.rounds = self.record["rounds"]

    def check(self, **changes):
        return assess_rounds(**{**self.record, **changes})

    def test_scored_costs_and_host_scope(self):
        result = self.check()
        self.assertEqual(result["status"], "within_budget")
        self.assertEqual(result["speedup"], 11 / 8.5)
        self.assertEqual(result["observations"]["candidate"]["wall_seconds"], [8, 9])
        self.assertAlmostEqual(result["rss_change_fraction"], -0.1)
        self.assertEqual(result["rss_scope"], "max_rank")
        self.assertEqual(result["work"], 128)

    def test_warmup_validation_carries_forward(self):
        self.rounds[0]["validation"] = "unresolved"
        self.assertEqual(self.check()["status"], "inconclusive")
        self.rounds[0]["validation"] = "failed"
        result = self.check()
        self.assertEqual(result["failed_round"], -1)
        self.assertEqual(result["status"], "invalid")
        self.assertNotIn("speedup", result)

    def test_stopped_at_first_failed_pair(self):
        for size in (1, 2):
            prefix = self.rounds[:size]
            for verdict in ("passed", "unresolved"):
                prefix[-1]["validation"] = verdict
                with self.assertRaises(ValueError):
                    self.check(rounds=prefix)
            prefix[-1]["validation"] = "failed"
            result = self.check(rounds=prefix)
            self.assertEqual(result, self.check())
            self.assertEqual(result["status"], "invalid")
            self.assertEqual(result["failed_round"], size - 2)
            self.assertNotIn("speedup", result)
            prefix[-1]["validation"] = "passed"

    def test_failed_prefix_still_checks_evidence(self):
        self.rounds[0]["validation"] = "failed"
        with self.assertRaises(ValueError):
            self.check(rounds=self.rounds[:2])
        self.rounds[0]["candidate"]["work"] -= 1
        with self.assertRaises(ValueError):
            self.check(rounds=self.rounds[:1])
        for invalid in ([], self.rounds * 2):
            with self.assertRaises(ValueError):
                self.check(rounds=invalid)

    def test_single_process_and_distributed_scope(self):
        for scope, ranks in (("direct_child", 1), ("job", 4)):
            layout = dict(ranks=ranks, threads=8, gpus=0, rss_scope=scope)
            for pair in self.rounds:
                pair["order"] = tuple(pair["order"])
                for side in pair["order"]:
                    pair[side]["layout"] = layout
            self.assertEqual(self.check(layout=layout, policy="median")["status"], "within_budget")
            if ranks > 1:
                layout["rss_scope"] = "direct_child"
                with self.assertRaises(ValueError):
                    self.check(layout=layout)

    def test_incomplete_or_unpaired(self):
        for fields in (dict(rounds=self.rounds[1:]), dict(rounds=self.rounds[::-1]),
                       dict(first_measured="candidate"), dict(policy="historical"), dict(rss_limit=None)):
            with self.subTest(keys=fields.keys()), self.assertRaises(ValueError):
                self.check(**fields)

    def test_observation_contract(self):
        warmup, scored, last = self.rounds
        for item, key, invalid in (
            (scored, "index", False), (last, "order", ["baseline", "candidate"]),
            (warmup, "validation", "skipped"), (scored["candidate"], "work", 127),
            (warmup["baseline"], "wall_seconds", 0), (last["candidate"], "peak_rss_bytes", 1.5),
            (scored["baseline"]["layout"], "threads", 4.0), (last["candidate"]["layout"], "gpus", 0),
            (last["baseline"]["layout"], "rss_scope", "job"), (warmup["candidate"]["layout"], "ranks", 1),
        ):
            with self.subTest(key=key, value=invalid):
                original = item[key]
                item[key] = invalid
                with self.assertRaises(ValueError):
                    self.check()
                item[key] = original
        del scored["candidate"]["layout"]
        with self.assertRaises(ValueError):
            self.check()
