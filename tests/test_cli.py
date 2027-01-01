import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from speedup_toolkit.cli import main


class Commands(unittest.TestCase):
    def test_analyze(self):
        example = Path(__file__).parents[1] / "examples" / "paired.json"
        result = subprocess.run([sys.executable, "-B", "-m", "speedup_toolkit", "analyze", example],
                                cwd=example.parents[1], capture_output=True, text=True)
        self.assertEqual(result.returncode, 3)
        self.assertEqual(json.loads(result.stdout)["status"], "inconclusive")

    def test_describe(self):
        from speedup_toolkit import describe_pairs

        request = dict(baseline=[1, 2], candidate=[None, 0])
        with patch("sys.stdin", io.StringIO(json.dumps(request))), patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(main(["describe"]), 0)
        self.assertEqual(json.loads(out.getvalue()), describe_pairs(**request))

    def test_rank_saved_case(self):
        from speedup_toolkit import profile

        request = dict(cases={"task": profile(wall_seconds=[4, 6], stages={"io": [2, 3]})},
                       proposals=[dict(id="p", stage="io", method="combine", stage_speedup=2)])
        with patch("sys.stdin", io.StringIO(json.dumps(request))), patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(main(["rank"]), 0)
        self.assertEqual(json.loads(out.getvalue())["next_candidate"], "p")

    def test_duplicate_keys(self):
        with patch("sys.stdin", io.StringIO('{"a":1,"a":2}')), patch("sys.stderr", io.StringIO()):
            with self.assertRaises(SystemExit) as error:
                main(["analyze"])
            self.assertEqual(error.exception.code, 2)

    def test_commands_do_not_execute_json(self):
        with patch("sys.stdin", io.StringIO('{"baseline":["bad"],"candidate":["bad"]}')), \
                patch("sys.stderr", io.StringIO()), patch("subprocess.Popen") as popen:
            with self.assertRaises(SystemExit):
                main(["analyze"])
            popen.assert_not_called()

    def test_cli_search_rejects_wrong_answers(self):
        with tempfile.TemporaryDirectory() as folder:
            programs = []
            for name, text in (("before", "x"), ("after", "y")):
                path = Path(folder) / name
                path.write_text("#!/bin/sh\necho " + text + "\n")
                path.chmod(0o700)
                programs.append(str(path))
            with patch("sys.stdout", io.StringIO()) as out:
                code = main(["optimize", "--baseline", programs[0], "--candidate", "wrong", programs[1],
                             "--output", str(Path(folder) / "data"), "--repeats", "2", "--warmups", "0",
                             "--first-measured", "baseline", "--wall-limit", "1.1", "--policy", "paired",
                             "--exact-stdout", "--min-speedup", "1.05"])
            self.assertEqual(code, 3)
            self.assertEqual(json.loads(out.getvalue())["selected"], "baseline")

    def test_record_commands(self):
        examples = Path(__file__).parents[1] / "examples"
        with tempfile.TemporaryDirectory() as folder:
            html = Path(folder) / "index.html"
            for command, key in (("profile", "next_candidate"), ("rounds", "observations"),
                                 ("history", "counts")):
                args = [command, str(examples / f"{command}.json")]
                if command == "history":
                    args.extend(["--html", str(html)])
                with patch("sys.stdout", io.StringIO()) as out:
                    self.assertEqual(main(args), 0)
                self.assertIn(key, json.loads(out.getvalue()))
            self.assertIn("<table>", html.read_text())
            with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
                main(args)

    def test_pin_review_exit(self):
        with patch("sys.stdin", io.StringIO('{"pins":{"new":null,"old":{}}}')), \
                patch("sys.stdout", io.StringIO()) as out:
            self.assertEqual(main(["pins"]), 1)
        self.assertEqual(json.loads(out.getvalue())["pins"], {"new": "pending", "old": "review"})
