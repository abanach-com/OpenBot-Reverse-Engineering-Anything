"""Exercise Aster's packaged wheel reader for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
MEMBER = "demo_notes-1.0.dist-info/METADATA"
HEADERS = "Metadata-Version: 2.4\nName: Demo.Notes\nVersion: 1.0.0\n"


class WheelMetadataTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.helper = root / "inspect_wheel.py"
        with ZipFile(BUNDLE) as bundle:
            manifest = json.loads(bundle.read("openbot-import.json"))
            aster = next(a for a in manifest["agents"] if a["key"] == "rea-static-artifacts")
            self.helper.write_bytes(bundle.read(f"{aster['files']}/{self.helper.name}"))
        self.wheel = root / "demo_notes-1.0-py3-none-any.whl"

    def make_wheel(self, headers=HEADERS, member=MEMBER, extra=None):
        # Minimal metadata fixtures are data only. No package is built or installed.
        with ZipFile(self.wheel, "w", compression=ZIP_DEFLATED) as wheel:
            wheel.writestr(member, headers + "\n")
            if extra:
                wheel.writestr(extra, headers + "\n")
        return hashlib.sha256(self.wheel.read_bytes()).hexdigest()

    def call(self, target="3.12.0", *args):
        return subprocess.run(
            [sys.executable, "-B", self.helper, self.wheel, "--python", target, *args],
            capture_output=True, text=True, timeout=15,
        )

    def report(self, target="3.12.0", *args):
        result = self.call(target, *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_normalized_identity_and_interpreter_boundary(self):
        digest = self.make_wheel(HEADERS + "Requires-Python: >=3.11,<4\n")
        report = self.report("3.11.0", "--sha256", digest)
        self.assertTrue(report["name_matches"])
        self.assertTrue(report["version_matches"])
        self.assertEqual(report["metadata_member"], MEMBER)
        self.assertEqual(report["wheel_sha256"], digest)
        self.assertEqual(report["python_result"], "allowed")
        self.assertEqual(self.report("3.10.9")["python_result"], "excluded")
        self.assertEqual(self.report("4.0.0")["python_result"], "excluded")

    def test_identity_conflicts_and_missing_requirement(self):
        for headers, member, expected in (
            (HEADERS.replace("Demo.Notes", "Other"), MEMBER, (False, True)),
            (HEADERS.replace("1.0.0", "2.0"), MEMBER, (True, False)),
            (HEADERS, MEMBER.replace("demo_notes", "other"), (False, True)),
            (HEADERS, MEMBER.replace("1.0", "2.0"), (True, False)),
        ):
            with self.subTest(headers=headers, member=member):
                self.make_wheel(headers, member)
                report = self.report()
                self.assertEqual((report["name_matches"], report["version_matches"]), expected)
                self.assertIsNone(report["requires_python"])
                self.assertEqual(report["python_result"], "undeclared")

    def test_unusable_declarations_and_wrong_digest(self):
        for suffix in ("Requires-Python: invalid\n", "Requires-Python:\n",
                       "Requires-Python: >=3.11\nRequires-Python: >=3.8\n", "Name: Other\n"):
            with self.subTest(suffix=suffix):
                self.make_wheel(HEADERS + suffix)
                result = self.call()
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
        self.make_wheel()
        result = self.call("3.12.0", "--sha256", "0" * 64)
        self.assertEqual(result.returncode, 2)
        self.assertIn("SHA-256", result.stderr)

    def test_ambiguous_missing_and_oversized_metadata(self):
        for headers, member, extra in (
            (HEADERS, MEMBER, "other-2.dist-info/METADATA"),
            (HEADERS, "subdirectory/" + MEMBER, None),
            (HEADERS + "\n" + "x" * (256 * 1024), MEMBER, None),
        ):
            with self.subTest(member=member, extra=extra):
                self.make_wheel(headers, member, extra)
                result = self.call()
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
