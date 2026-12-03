"""Test Delta's packaged Notes schemas for https://github.com/nightly-labs/openbot."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


class ProtobufCompatibilityTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        with ZipFile(BUNDLE) as archive:
            roster = json.loads(archive.read("openbot-import.json"))["agents"]
            delta = next(agent for agent in roster if agent["key"] == "rea-network-protocol")
            for variant in ("baseline", "added", "renumbered"):
                module = self.root / variant
                module.mkdir()
                for name in ("buf.yaml", "notes.proto"):
                    member = f"{delta['files']}/notes-proto/{variant}/{name}"
                    (module / name).write_bytes(archive.read(member))

    def compare(self, candidate, expected_exit):
        result = subprocess.run(
            ["buf", "breaking", candidate, "--against", "baseline",
             "--disable-symlinks", "--error-format=json"],
            cwd=self.root, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, expected_exit, result.stdout + result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def test_self_comparison(self):
        self.assertEqual(self.compare("baseline", 0), [])

    def test_new_field(self):
        self.assertEqual(self.compare("added", 0), [])

    def test_changed_number(self):
        findings = self.compare("renumbered", 100)
        self.assertEqual([row["type"] for row in findings], ["FIELD_NO_DELETE"])
        self.assertIn('field "2" with name "title" on message "Note"', findings[0]["message"])

    def test_syntax_error_has_no_compatibility_verdict(self):
        module = self.root / "invalid"
        shutil.copytree(self.root / "baseline", module)
        with (module / "notes.proto").open("a", encoding="utf-8") as file:
            file.write("message Incomplete {\n")
        findings = self.compare("invalid", 100)
        self.assertEqual({row["type"] for row in findings}, {"COMPILE"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
