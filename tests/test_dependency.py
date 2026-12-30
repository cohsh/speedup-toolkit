from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from speedup_toolkit import check_pins, release, require_pin


class Dependency(unittest.TestCase):
    def test_independent_consumers(self):
        current = dict(release(), revision="a" * 40)
        pins = dict(first=current, docs=dict(current, revision="b" * 40), new=None,
                    previous=dict(current, version="0.1.0"), changed=dict(current, digest="0" * 64),
                    unknown=dict(current, contract=2), malformed=dict(current, revision="short"),
                    partial=release(), boolean=dict(current, contract=True))
        result = check_pins(pins=pins)
        self.assertEqual(result["release"], release())
        self.assertEqual(result["pins"], dict(first="current", docs="current", new="pending",
                                               previous="pending", changed="pending", unknown="review",
                                               malformed="review", partial="review", boolean="review"))
        require_pin(current)
        for name in ("previous", "changed", "unknown", "malformed", "new"):
            with self.subTest(name=name), self.assertRaises(ImportError):
                require_pin(pins[name])

    def test_source_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            module = root / "__init__.py"
            module.touch()
            with patch("speedup_toolkit.dependency.__file__", str(module)):
                original = release()
                (root / "notes.md").write_text("Documentation")
                self.assertEqual(release(), original)
                other = root / "other.py"
                other.write_bytes(b"a = 1\n")
                added = release()
                self.assertNotEqual(added, original)
                other.write_bytes(b"a = 2\n")
                edited = release()
                self.assertNotEqual(edited, added)
                other.rename(root / "different.py")
                self.assertNotEqual(release(), edited)
