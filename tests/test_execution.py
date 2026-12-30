from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from speedup_toolkit import Trial, exact_stdout, explore, optimize, run


def simulated(argv, directory):
    directory.mkdir()
    observation = Trial(directory, int(argv[-1]), 8192, 0)
    observation.stdout.write_text(argv[-2])
    return observation


def command(answer, cost):
    return [sys.executable, answer, str(cost)]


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
        self.args.update(baseline=command("correct", 10), rss_limit=1.05)
        candidates = [("wrong", command("wrong", 1)), ("better", command("correct", 5)),
                      ("slower", command("correct", 7))]
        with patch("speedup_toolkit.runner._measure", simulated):
            result = optimize(candidates=candidates, min_speedup=1.1, **self.args)
        self.assertEqual(result["selected"], "better")
        self.assertEqual([a["promote"] for a in result["attempts"]], [False, True, False])
        self.assertEqual(result["attempts"][-1]["baseline"], "better")

    def resumable(self):
        self.args.update(candidate=self.good, context=dict(input="fixed", environment="cpu",
                         work=1, validator="stdout-v1", session="trial"))

    def test_restart_partial_pair_and_replay(self):
        from speedup_toolkit.runner import _measure

        self.resumable()
        calls = []

        def interrupted(argv, directory):
            calls.append(directory.name)
            if len(calls) == 4:
                raise KeyboardInterrupt
            return _measure(argv, directory)

        with patch("speedup_toolkit.runner._measure", interrupted), self.assertRaises(KeyboardInterrupt):
            run(**self.args)
        self.assertEqual(calls[-2:], ["round-0-candidate", "round-0-baseline"])
        result = run(**self.args)
        self.assertEqual((result["reused_pairs"], result["measured_pairs"]), (1, 2))
        self.assertEqual(len(list(self.args["output"].glob("attempt-*"))), 4)
        with patch("speedup_toolkit.runner._measure") as measure:
            self.args["validate"] = exact_stdout()
            replay = run(**self.args)
            self.assertEqual(replay["observations"], result["observations"])
            self.assertEqual(replay["reused_pairs"], 3)
            with self.assertRaisesRegex(ValueError, "identity"):
                run(**dict(self.args, first_measured="baseline"))
            self.args["context"]["work"] = 2
            with self.assertRaisesRegex(ValueError, "identity"):
                run(**self.args)
            measure.assert_not_called()

    def test_failed_check_is_not_retried_or_overridden(self):
        self.resumable()
        self.args["validate"] = lambda a, b: "failed"
        self.assertEqual(run(**self.args)["status"], "invalid")
        self.assertEqual(run(**self.args)["measured_pairs"], 0)
        with self.assertRaisesRegex(ValueError, "validation"):
            run(**dict(self.args, validate=exact_stdout()))
        path = next(self.args["output"].glob("attempt-*/round-*/stdout"))
        path.write_text("altered")
        with self.assertRaisesRegex(ValueError, "files changed"):
            run(**self.args)

    def test_interrupted_command_keeps_exit_record(self):
        self.resumable()
        self.args["candidate"] = [sys.executable, "-c", "raise SystemExit(9)"]
        with self.assertRaisesRegex(RuntimeError, "exited with 9"):
            run(**self.args)
        self.assertTrue(list(self.args["output"].glob("attempt-*/failure.json")))

    def test_resumed_search_checks_promotion_policy(self):
        self.resumable()
        candidates = [("test", self.args.pop("candidate"))]
        self.args.update(candidates=candidates, min_speedup=100)
        optimize(**self.args)
        self.assertEqual(optimize(**self.args)["attempts"][0]["result"]["reused_pairs"], 3)
        with self.assertRaisesRegex(ValueError, "identity"):
            optimize(**dict(self.args, min_speedup=1.1))

    def test_concurrent_writer_and_damaged_state(self):
        from speedup_toolkit.storage import _locked

        self.resumable()
        with _locked(self.args["output"]), self.assertRaises(BlockingIOError):
            run(**self.args)
        run(**self.args)
        path = self.args["output"] / "study.json"
        path.write_text(path.read_text().replace("passed", "unresolved"))
        with self.assertRaisesRegex(ValueError, "record changed"):
            run(**self.args)

    def test_adaptive_search(self):
        inspected = []

        def inspect_stages(name, argv):
            inspected.append(name)
            ids = ["already", "bad", "better"] if name == "baseline" else ["slower"]
            return dict(wall_seconds=[10, 10], stages={"step": [8, 8]}, attempted=["already"],
                        proposals=[dict(id=i, stage="step", stage_speedup=2, method="Block") for i in ids])

        def implement(name, argv, proposal):
            return {"bad": command("wrong", 1), "better": command("x", 5),
                    "slower": command("x", 6)}[proposal["id"]]

        self.args["baseline"] = command("x", 10)
        with patch("speedup_toolkit.runner._measure", simulated):
            result = explore(inspect_stages=inspect_stages, implement=implement,
                             min_speedup=1.1, max_attempts=5, **self.args)
        self.assertEqual(inspected, ["baseline", "better"])
        self.assertEqual(result["selected"], "better")
        self.assertEqual([a["proposal"]["id"] for a in result["attempts"]], ["bad", "better", "slower"])
