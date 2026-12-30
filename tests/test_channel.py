import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from speedup_toolkit import Channel, load_json, release, require_pin
from speedup_toolkit.cli import main


class Coordination(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.store = self.root / "updates"
        self.channel = Channel(self.store)
        self.first = self.register("first")
        self.second = self.register("second")
        self.old = dict(release(), revision="a" * 40, version="0.2.0", digest="b" * 64)
        self.first.write_text(json.dumps(self.old))
        self.revision = "c" * 40

    def register(self, project):
        directory = self.root / project
        directory.mkdir()
        pin = directory / "speedup-toolkit.json"
        self.channel.register(project, pin)
        return pin

    def test_feedback_across_restarts(self):
        self.channel.feedback("second", "warmup")
        self.channel.feedback("first", "warmup")
        other = Channel(self.store)
        self.assertEqual(other.feedback("first", "warmup")["reporters"], ["first", "second"])
        self.assertEqual(other.updates()["projects"]["first"], "waiting")
        with self.assertRaises(ValueError):
            other.stable(self.revision, resolves=["warmup", "unknown"])
        self.assertIsNone(self.channel.updates()["feedback"]["warmup"]["fixed_in"])
        stable = other.stable(self.revision, resolves=["warmup"])
        other.stable("d" * 40, resolves=["warmup"])
        result = self.channel.updates()
        self.assertEqual(result["feedback"]["warmup"]["fixed_in"], stable)
        self.assertEqual(result["projects"], dict(first="update", second="missing"))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_independent_validation_and_reuse(self):
        target = self.channel.stable(self.revision)
        for response in (False, None, 1, "passed"):
            self.assertEqual(self.channel.adopt("first", lambda pin: response)["status"], "failed")
            self.assertEqual(load_json(self.first.read_bytes()), self.old)
        check = Mock(return_value=True)
        self.assertEqual(self.channel.adopt("second", check)["status"], "updated")
        require_pin(load_json(self.second.read_bytes()))
        self.channel.stable("e" * 40)
        self.assertEqual(self.channel.adopt("second", check)["status"], "current")
        check.assert_called_once_with(target)
        self.assertEqual(self.channel.updates()["projects"], dict(first="update", second="current"))

    def test_stale_and_concurrent_changes(self):
        self.channel.stable(self.revision)

        def edit(pin):
            with self.assertRaises(BlockingIOError):
                self.channel.adopt("first", self.fail)
            self.assertEqual(self.channel.adopt("second", lambda p: True)["status"], "updated")
            self.first.write_text("{}")
            return True

        self.assertEqual(self.channel.adopt("first", edit)["status"], "stale")
        self.assertEqual(self.first.read_text(), "{}")
        self.first.write_text(json.dumps(self.old))
        self.assertEqual(self.channel.adopt("first", lambda p: self.channel.stable("d" * 40) is not None)["status"],
                         "stale")
        self.assertEqual(load_json(self.first.read_bytes()), self.old)

    def test_review_and_no_rollback(self):
        stable = self.channel.stable(self.revision)
        for record in (None, dict(stable, contract=2), dict(stable, digest="f" * 64),
                       dict(stable, version="0.10.0", revision="f" * 40), dict(stable, version="unexpected")):
            self.first.write_text(json.dumps(record))
            self.assertEqual(self.channel.adopt("first", self.fail)["status"], "review")
        self.first.write_text('{"invalid"')
        self.assertEqual(self.channel.updates()["projects"], dict(first="review", second="missing"))
        for other in (dict(release(), digest="f" * 64), dict(release(), version="0.2.9")):
            with patch("speedup_toolkit.channel.release", return_value=other), self.assertRaises(ValueError):
                self.channel.stable("e" * 40)
        self.assertEqual(self.channel.updates()["stable"], stable)

    def test_binding_and_invalid_inputs(self):
        self.channel.register("first", self.first)
        for project, path in (("second", self.first), ("third", self.first), ("new", self.root / "other")):
            with self.assertRaises(ValueError):
                self.channel.register(project, path)
        with self.assertRaises(ValueError):
            self.channel.feedback("first", "invalid/case")
        with self.assertRaises(ValueError):
            self.channel.stable("0" * 40)
        with self.assertRaises(ValueError):
            self.channel.adopt("first", self.fail)
        self.channel.stable(self.revision)
        self.second.symlink_to(self.first)
        self.assertEqual(self.channel.adopt("second", self.fail)["status"], "review")

    def test_cli_checkpoint(self):
        def command(*args, expected=0):
            with patch("sys.stdout", io.StringIO()) as out:
                self.assertEqual(main(["channel", str(self.store), *args]), expected)
            return json.loads(out.getvalue())

        command("register", "first", str(self.first))
        command("feedback", "first", "restart")
        command("stable", self.revision, "--resolves", "restart")
        self.assertEqual(command("updates"), self.channel.updates())
        args = ["adopt", "first", "--check", sys.executable, "-IB", "-c"]
        command(*args, "raise SystemExit(1)", expected=1)
        code = "import json, sys\nassert json.load(sys.stdin)['revision'] == sys.argv[1]"
        self.assertEqual(command(*args, code, self.revision)["status"], "updated")
        self.assertEqual(command("updates")["projects"]["first"], "current")
