from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
import unittest

from speedup_toolkit import batch


class BatchTests(unittest.TestCase):
    def test_failure_keeps_next_task_and_its_scientific_decision(self):
        order = []

        def fail():
            order.append("a")
            raise RuntimeError("local diagnostics")

        def compare():
            order.append("b")
            return {"status": "invalid"}

        report = batch(tasks=[("a", "one", fail), ("b", "one", compare),
                              ("c", "two", lambda: order.append("c"))])
        self.assertEqual(order, ["a", "b", "c"])
        self.assertEqual(report["counts"], {"completed": 2, "failed": 1})
        self.assertEqual(report["results"][0], dict(name="a", lane="one", status="failed",
                                                    error_type="RuntimeError"))
        self.assertEqual(report["results"][1]["result"], {"status": "invalid"})

    def test_only_independent_lanes_overlap(self):
        meeting = Barrier(2)
        events = []

        def first():
            meeting.wait()
            events.append("first finished")

        def next_task():
            events.append("next started")

        report = batch(tasks=[("a", "one", first), ("b", "one", next_task),
                              ("c", "two", meeting.wait)], workers=2)
        self.assertEqual(events, ["first finished", "next started"])
        self.assertEqual([row["name"] for row in report["results"]], ["a", "b", "c"])
        self.assertEqual(report["counts"], {"completed": 3, "failed": 0})

    def test_validate_entire_plan_before_launch(self):
        seen = []
        first = ("a", "one", lambda: seen.append("started"))
        for invalid in (first, ("b", "", first[2]), ("b", "two", None),
                        ("b", "two", seen.append), ("b", "two")):
            with self.subTest(task=invalid), self.assertRaises(ValueError):
                batch(tasks=iter([first, invalid]))
        with self.assertRaises(ValueError):
            batch(tasks=[first], workers=True)
        with self.assertRaises(ValueError):
            batch(tasks=[])
        self.assertEqual(seen, [])


class BatchRecovery(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "receipts"
        self.calls = []
        self.context = dict(input="inputs-a", environment="cpu", work=2,
                            validator="accuracy-v1", session="test")
        self.options = dict(checkpoint=self.root, context=self.context)

    def test_interruption_preserves_a_failed_comparison(self):
        def slow():
            self.calls.append("slow")
            if self.calls.count("slow") == 1:
                raise KeyboardInterrupt
            return 2

        tasks = [("fast", "a", lambda: self.calls.append("fast") or {"valid": False}), ("slow", "a", slow)]
        with self.assertRaises(KeyboardInterrupt):
            batch(tasks=tasks, **self.options)
        with self.assertRaises(ValueError):
            batch(tasks=tasks, **self.options)
        with self.assertRaises(ValueError):
            batch(tasks=tasks, **self.options, resume=True)
        resumed = dict(self.options, tasks=tasks, resume=True)
        for wrong in (False, 1, None):
            with self.assertRaises(ValueError):
                batch(**resumed, verify=lambda name, result: wrong)
        self.assertEqual(self.calls, ["fast", "slow"])
        report = batch(**resumed, verify=lambda name, result: name == "fast" and not result["valid"])
        self.assertEqual(self.calls, ["fast", "slow", "slow"])
        self.assertEqual(report["reused"], ["fast"])
        self.assertIs(report["results"][0]["result"]["valid"], False)
        self.assertEqual(report["results"][1]["result"], 2)

    def test_verifies_all_saved_slots_before_filling_a_gap(self):
        # An interrupt on one lane must not discard a completed peer.
        meeting = Barrier(2)

        def interrupt():
            meeting.wait()
            raise KeyboardInterrupt

        tasks = [("slow", "a", interrupt), ("fast", "b", meeting.wait)]
        with self.assertRaises(KeyboardInterrupt):
            batch(tasks=tasks, workers=2, **self.options)
        tasks[0] = ("slow", "a", lambda: self.calls.append("resumed"))
        with self.assertRaises(ValueError):
            batch(tasks=tasks, workers=2, **self.options, resume=True, verify=lambda name, result: False)
        self.assertFalse(self.calls)
        report = batch(tasks=tasks, workers=2, **self.options, resume=True,
                       verify=lambda name, result: name == "fast")
        self.assertEqual(report["reused"], ["fast"])
        self.assertEqual([row["name"] for row in report["results"]], ["slow", "fast"])
        self.assertEqual(self.calls, ["resumed"])

    def test_identity_and_evidence_are_checked(self):
        tasks = [("case", "cpu", lambda: self.calls.append(1) or {"n": 1})]
        batch(tasks=tasks, **self.options)
        args = dict(self.options, tasks=tasks, resume=True, verify=lambda name, result: True)
        for change in (dict(context=dict(self.context, work=3)), dict(workers=2),
                       dict(tasks=[("case", "other", tasks[0][2])])):
            with self.assertRaisesRegex(ValueError, "identity"):
                batch(**dict(args, **change))

        def mutate(name, evidence):
            evidence["n"] = True
            return True

        with self.assertRaises(ValueError):
            batch(**dict(args, verify=mutate))
        record = self.root / "task-0.json"
        record.write_bytes(record.read_bytes().replace(b'"n": 1', b'"n": 2'))
        with self.assertRaisesRegex(ValueError, "record changed"):
            batch(**args)
        self.assertEqual(self.calls, [1])

    def test_task_exceptions_are_retained_and_write_errors_propagate(self):
        def fail():
            self.calls.append(1)
            raise RuntimeError("local detail")

        tasks = [("case", "cpu", fail)]
        result = batch(tasks=tasks, **self.options)
        again = batch(tasks=tasks, **self.options, resume=True, verify=lambda name, result: False)
        self.assertEqual(again["results"], result["results"])
        self.assertEqual(again["counts"]["failed"], 1)
        self.assertEqual(self.calls, [1])
        with self.assertRaises(TypeError):
            batch(tasks=[("bad", "cpu", object)], checkpoint=self.root.parent / "other", context=self.context)
