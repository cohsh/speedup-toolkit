from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from speedup_toolkit import Trial, exact_stdout, optimize, run


class Study(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.good = [sys.executable, "-c", "print(42)"]
        self.args = dict(baseline=self.good, output=self.path / "study", first_measured="candidate",
                         repeats=2, warmups=1, policy="median", wall_limit=2, validate=exact_stdout())

    def test_real_child(self):
        result = run(candidate=self.good, **self.args)
        self.assertEqual(len(result["observations"]["baseline"]["wall_seconds"]), 2)
        self.assertEqual(result["validation"], "passed")
        self.assertEqual(len(list(self.args["output"].iterdir())), 6)
        with self.assertRaises(FileExistsError):
            run(candidate=self.good, **self.args)

    def test_bad_warmup(self):
        result = run(candidate=[sys.executable, "-c", "print(41)"], **self.args)
        self.assertEqual(result["failed_round"], -1)
        self.assertNotIn("speedup", result)

    def test_failed_command(self):
        with self.assertRaisesRegex(RuntimeError, "exited with 7"):
            run(candidate=[sys.executable, "-c", "raise SystemExit(7)"], **self.args)

    def test_empty_stdout_is_not_a_result(self):
        self.args["baseline"] = [sys.executable, "-c", "pass"]
        self.assertEqual(run(candidate=self.args["baseline"], **self.args)["status"], "invalid")

    def test_search_uses_current_incumbent_and_preserves_rejections(self):
        def simulated(argv, directory):
            directory.mkdir()
            observation = Trial(directory, int(argv[-1]), 8192, 0)
            observation.stdout.write_text(argv[-2])
            return observation

        def command(answer, cost):
            return [sys.executable, answer, str(cost)]

        self.args.update(baseline=command("correct", 10), rss_limit=1.05)
        candidates = [("wrong", command("wrong", 1)), ("better", command("correct", 5)),
                      ("slower", command("correct", 7))]
        with patch("speedup_toolkit.runner._measure", simulated):
            result = optimize(candidates=candidates, min_speedup=1.1, **self.args)
        self.assertEqual(result["selected"], "better")
        self.assertEqual([a["promote"] for a in result["attempts"]], [False, True, False])
        self.assertEqual(result["attempts"][-1]["baseline"], "better")
