import json
from pathlib import Path
import unittest

from speedup_toolkit import analyze, history, html_report


class HistoryTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).parents[1] / "examples/history.json"
        self.records = json.loads(source.read_text(encoding="utf-8"))["records"]

    def test_keeps_failed_and_diagnostic_attempts(self):
        report = history(records=self.records)
        self.assertEqual(report["counts"], dict(invalid=1, within_budget=1, regression=1, inconclusive=1))
        for row, original in zip(report["records"], reversed(self.records), strict=True):
            self.assertEqual(row["result"], analyze(**original["observations"]))
        page = html_report(report)
        self.assertIn("historical · diagnostic", page)
        self.assertIn("invalid", page)
        self.assertIn("direct_child", page)
        self.assertEqual(page.count("1.25×"), 1)
        self.assertEqual(page.count('class="axis"'), 2)
        self.assertIn('class="slow"', page)

    def test_tied_dates_and_no_claimable_comparisons(self):
        failed, held = self.records[:2]
        held["date"] = failed["date"]
        held["observations"]["validation"] = "unresolved"
        report = history(records=[failed, held])
        first, second = report["records"]
        self.assertNotIn("speedup", first["result"])
        self.assertEqual(second["result"]["status"], "regression")
        self.assertNotIn('class="axis"', html_report(report))

    def test_strict_metadata_and_recomputed_decisions(self):
        row = self.records[-1]
        for change in (dict(speedup=99), dict(date="2026-04-31"), dict(case="unknown/case"),
                       dict(environment="two words"), dict(candidate_revision="branch"),
                       dict(rss_scope="unspecified")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                history(records=[dict(row, **change)])
        del row["rss_scope"]
        with self.assertRaises(ValueError):
            history(records=[row])
