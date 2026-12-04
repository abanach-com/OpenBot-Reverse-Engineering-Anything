"""Exercise Aster's packaged wheel reader for https://github.com/nightly-labs/openbot."""

import base64
import csv
import hashlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
MEMBER = "demo_notes-1.0.dist-info/METADATA"
HEADERS = "Metadata-Version: 2.4\nName: Demo.Notes\nVersion: 1.0.0\n"


RECORD = "demo_notes-1.0.dist-info/RECORD"
NOTE = "demo_notes/note, example.txt"


def record_row(path, data, algorithm="sha256"):
    digest = hashlib.new(algorithm, data).digest()
    encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return (path, algorithm + "=" + encoded, str(len(data)))


def record_fixture():
    files = {
        NOTE: b"alpha\n",
        MEMBER: (HEADERS + "\n").encode(),
        "demo_notes-1.0.dist-info/WHEEL": (
            b"Wheel-Version: 1.0\nGenerator: fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n"
        ),
    }
    rows = [record_row(path, data) for path, data in files.items()]
    return files, [*rows, (RECORD, "", "")]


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


    def write_record_wheel(self, files, rows):
        table = io.StringIO(newline="")
        csv.writer(table).writerows(rows)
        with ZipFile(self.wheel, "w", compression=ZIP_DEFLATED) as wheel:
            for name, data in files.items():
                wheel.writestr(name, data)
            wheel.writestr(RECORD, table.getvalue())

    def checked_record(self):
        digest = hashlib.sha256(self.wheel.read_bytes()).hexdigest()
        return self.report("3.12.0", "--sha256", digest, "--check-record")["record"]

    def test_record_matches_regular_files_and_skips_legacy_signatures(self):
        files, rows = record_fixture()
        files["demo_notes/"] = b""
        files[RECORD + ".p7s"] = b"placeholder"
        for algorithm in ("sha256", "sha384", "sha512"):
            with self.subTest(algorithm=algorithm):
                rows[0] = record_row(NOTE, files[NOTE], algorithm)
                self.write_record_wheel(files, rows)
                self.assertEqual(self.checked_record(), {
                    "status": "match", "files_checked": 3, "excluded_signatures": [RECORD + ".p7s"],
                })

    def test_equal_length_edit_and_updated_declaration(self):
        files, rows = record_fixture()
        files[NOTE] = b"omega\n"
        self.write_record_wheel(files, rows)
        self.assertNotIn("record", self.report())
        self.assertEqual(self.checked_record(), {
            "status": "mismatch", "reason": "hash-mismatch", "path": NOTE,
        })
        rows[0] = record_row(NOTE, files[NOTE])
        self.write_record_wheel(files, rows)
        self.assertEqual(self.checked_record()["status"], "match")

    def test_record_membership_both_directions(self):
        files, rows = record_fixture()
        for case, names, records in (
            ("missing-row", files, rows[1:]),
            ("missing-file", {k: v for k, v in files.items() if k != NOTE}, rows),
        ):
            with self.subTest(case=case):
                self.write_record_wheel(names, records)
                self.assertEqual(self.checked_record(), {"status": "mismatch", "reason": case, "path": NOTE})

    def test_record_size_and_self_row(self):
        files, rows = record_fixture()
        for case, path, records in (
            ("size-mismatch", NOTE, [(NOTE, rows[0][1], "7"), *rows[1:]]),
            ("invalid-self-row", RECORD, [*rows[:-1], (RECORD, "", "0")]),
            ("missing-row", RECORD, rows[:-1]),
            ("signature-listed", RECORD + ".jws", [*rows, record_row(RECORD + ".jws", b"sample")]),
        ):
            with self.subTest(case=case):
                self.write_record_wheel(files, records)
                self.assertEqual(self.checked_record(), {"status": "mismatch", "reason": case, "path": path})

    def test_unverified_record_declarations(self):
        files, rows = record_fixture()
        for records in (
            [*rows, rows[0]],
            [(NOTE, "", "6"), *rows[1:]],
            [record_row(NOTE, files[NOTE], "sha1"), *rows[1:]],
            [(NOTE, rows[0][1] + "=", "6"), *rows[1:]],
            [(NOTE, rows[0][1], ""), *rows[1:]],
            [("../note.txt", rows[0][1], "6"), *rows[1:]],
            [(NOTE, rows[0][1]), *rows[1:]],
        ):
            with self.subTest(row=records[0]):
                self.write_record_wheel(files, records)
                result = self.call("3.12.0", "--check-record")
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_record_refuses_ambiguous_special_or_oversized_members(self):
        files, rows = record_fixture()
        symlink = ZipInfo("demo_notes/link")
        symlink.create_system = 3
        symlink.external_attr = 0o120777 << 16
        for member, data in ((NOTE, b"again"), (symlink, b"note.txt"), ("large", b"x" * (8 * 1024**2 + 1))):
            with self.subTest(member=member):
                self.write_record_wheel(files, rows)
                with ZipFile(self.wheel, "a", compression=ZIP_DEFLATED) as wheel:
                    if member == NOTE:
                        with self.assertWarns(UserWarning):
                            wheel.writestr(member, data)
                    else:
                        wheel.writestr(member, data)
                result = self.call("3.12.0", "--check-record")
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_metadata_only_wheel_preserves_default_behavior(self):
        self.make_wheel()
        self.assertNotIn("record", self.report())
        result = self.call("3.12.0", "--check-record")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("no RECORD", result.stderr)


if __name__ == "__main__":
    unittest.main()
