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
            for variant in ("baseline", "added", "renumbered", "json-name"):
                module = self.root / variant
                module.mkdir()
                for name in ("buf.yaml", "notes.proto"):
                    member = f"{delta['files']}/notes-proto/{variant}/{name}"
                    (module / name).write_bytes(archive.read(member))

    def compare(self, candidate, expected_exit, category=None):
        command = ["buf", "breaking", ".", "--against", "../baseline",
                   "--disable-symlinks", "--error-format=json"]
        if category:
            config = {"version": "v2", "breaking": {"use": [category]}}
            command.extend(["--config", json.dumps(config)])
        result = subprocess.run(
            command, cwd=self.root / candidate, capture_output=True, text=True, timeout=20,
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

    def convert(self, module, payload, source, target):
        result = subprocess.run(
            ["buf", "convert", module, "--type=notes.v1.Note", "--disable-symlinks",
             f"--from=-#format={source}", f"--to=-#format={target}"],
            input=payload, cwd=self.root, capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout

    def test_json_name_rules(self):
        for category in ("WIRE", "WIRE_JSON", "FILE"):
            with self.subTest(category=category):
                self.assertEqual(self.compare("baseline", 0, category), [])
                if category == "WIRE":
                    self.assertEqual(self.compare("json-name", 0, category), [])
                else:
                    finding, = self.compare("json-name", 100, category)
                    self.assertEqual(finding["type"], "FIELD_SAME_JSON_NAME")
                    self.assertIn('from "title" to "caption"', finding["message"])

    def test_binary_read_by_both_versions(self):
        old = {"id": "n1", "title": "offline"}
        new = {"id": "n1", "caption": "offline"}
        old_bytes = self.convert("baseline", json.dumps(old).encode(), "json", "binpb")
        new_bytes = self.convert("json-name", json.dumps(new).encode(), "json", "binpb")
        self.assertEqual(old_bytes, new_bytes)
        self.assertEqual(json.loads(self.convert("json-name", old_bytes, "binpb", "json")), new)
        self.assertEqual(json.loads(self.convert("baseline", new_bytes, "binpb", "json")), old)

    def test_emitted_json_read_by_each_version(self):
        note = b'id: "n1" title: "offline"'
        for writer, key in (("baseline", "title"), ("json-name", "caption")):
            emitted = self.convert(writer, note, "txtpb", "json")
            self.assertEqual(json.loads(emitted), {"id": "n1", key: "offline"})
            for reader, reader_key in (("baseline", "title"), ("json-name", "caption")):
                with self.subTest(writer=writer, reader=reader):
                    expected = {"id": "n1", reader_key: "offline"}
                    if reader == "baseline" and writer == "json-name":
                        expected = {"id": "n1"}
                    self.assertEqual(json.loads(self.convert(reader, emitted, "json", "json")), expected)

    def test_syntax_error_has_no_compatibility_verdict(self):
        module = self.root / "invalid"
        shutil.copytree(self.root / "baseline", module)
        with (module / "notes.proto").open("a", encoding="utf-8") as file:
            file.write("message Incomplete {\n")
        findings = self.compare("invalid", 100)
        self.assertEqual({row["type"] for row in findings}, {"COMPILE"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
