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
