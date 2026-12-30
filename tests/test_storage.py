from functools import partial
from pathlib import Path
import tempfile
import unittest

from speedup_toolkit import batch, cached_build, load_json


class Storage(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.created = []

        def build(folder):
            self.created.append(folder)
            program = folder / "program"
            program.write_text("#!/bin/sh\necho ready\n")
            program.chmod(0o700)

        self.prepare = partial(cached_build, cache=Path(temp.name), build=build,
                               source="s", recipe="r", toolchain="t", dependencies="d")

    def test_concurrent_build_and_reuse(self):
        result = batch(tasks=[(lane, lane, self.prepare) for lane in ("a", "b")], workers=2)
        rows = [item["result"] for item in result["results"]]
        self.assertEqual(sorted(row["reused"] for row in rows), [False, True])
        self.assertEqual(rows[0]["executable"], rows[1]["executable"])
        self.assertEqual(len(self.created), 1)
        rows[0]["executable"].write_text("changed")
        with self.assertRaisesRegex(ValueError, "executable changed"):
            self.prepare()

    def test_failure_and_invalidation(self):
        with self.assertRaisesRegex(ValueError, "must produce"):
            self.prepare(build=lambda folder: None)
        self.assertFalse(self.prepare()["reused"])
        self.assertTrue(self.prepare()["reused"])
        for key in ("source", "recipe", "toolchain", "dependencies"):
            self.assertFalse(self.prepare(**{key: "changed"})["reused"])
        self.assertEqual(len(self.created), 5)

    def test_record_data(self):
        for text in ('{"a":NaN}', '{"a":{"b":1,"b":1}}'):
            with self.assertRaises(ValueError):
                load_json(text)
