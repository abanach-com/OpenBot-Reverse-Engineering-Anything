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


ENTRY_POINTS = "demo_notes-1.0.dist-info/entry_points.txt"
COMMAND = b"[console_scripts]\nDemo-Notes = demo_notes.cli : main [export]\n"
RECORD = "demo_notes-1.0.dist-info/RECORD"
WHEEL = "demo_notes-1.0.dist-info/WHEEL"
NOTE = "demo_notes/note, example.txt"


def record_row(path, data, algorithm="sha256"):
    digest = hashlib.new(algorithm, data).digest()
    encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return (path, algorithm + "=" + encoded, str(len(data)))


def record_fixture():
    files = {
        NOTE: b"alpha\n",
        MEMBER: (HEADERS + "\n").encode(),
        WHEEL: (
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

    def test_filename_and_wheel_tags_with_consistent_record(self):
        self.wheel = self.wheel.with_name("demo_notes-1.0-1-py310.py311-none-any.whl")
        py310 = "py310-none-any"
        py311 = "py311-none-any"
        py312 = "py312-none-any"
        for declared, status, filename_only, wheel_only in (
            ([py311, py310, py311], "match", [], []),
            ([py310], "mismatch", [py311], []),
            ([py311, py312], "mismatch", [py310], [py312]),
        ):
            with self.subTest(declared=declared):
                files, _ = record_fixture()
                files[WHEEL] = ("Wheel-Version: 1.0\n" + "".join(f"Tag: {tag}\n" for tag in declared)).encode()
                rows = [record_row(path, data) for path, data in files.items()]
                self.write_record_wheel(files, [*rows, (RECORD, "", "")])
                report = self.report("3.11", "--check-tags", "--check-record")
                self.assertEqual(report["record"]["status"], "match")
                self.assertEqual(report["tags"], {
                    "status": status, "member": WHEEL, "filename_tags": [py310, py311],
                    "wheel_tags": sorted(set(declared)), "filename_only": filename_only, "wheel_only": wheel_only,
                })

    def test_missing_or_unusable_wheel_tag_evidence(self):
        for contents, reason in (
            (None, "missing-wheel"),
            ("Wheel-Version: 1.0\n\nTag: py3-none-any\n", "missing-tags"),
            ("Wheel-Version: 1.0\nTag: py3-none-any\nTag: cp311-none\n", "invalid-wheel-tag"),
            ("Wheel-Version: 1.0\nTag: py2.py3-none-any\n", "invalid-wheel-tag"),
            ("Wheel-Version: 2.0\nTag: py3-none-any\n", "unsupported-wheel-version"),
        ):
            with self.subTest(reason=reason, contents=contents):
                self.make_wheel()
                if contents is not None:
                    with ZipFile(self.wheel, "a") as wheel:
                        wheel.writestr(WHEEL, contents)
                tags = self.report("3.12", "--check-tags")["tags"]
                self.assertEqual(tags, {"status": "unverified", "reason": reason,
                                        "member": WHEEL, "filename_tags": ["py3-none-any"]})
                self.assertNotIn("tags", self.report())

    def test_tags_require_one_bounded_wheel_in_the_metadata_directory(self):
        contents = b"Wheel-Version: 1.0\nTag: py3-none-any\n"
        for members in (
            [("other-1.0.dist-info/WHEEL", contents)],
            [(WHEEL, contents), ("other-1.0.dist-info/WHEEL", contents)],
            [(WHEEL, contents + b"\n" + b"x" * (256 * 1024))],
        ):
            self.make_wheel()
            with ZipFile(self.wheel, "a", compression=ZIP_DEFLATED) as wheel:
                for name, data in members:
                    wheel.writestr(name, data)
            result = self.call("3.12", "--check-tags")
            self.assertEqual((result.returncode, result.stdout), (2, ""))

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

    def write_console_wheel(self, modules=(), declarations=COMMAND):
        files, _ = record_fixture()
        if declarations is not None:
            files[ENTRY_POINTS] = declarations
        for path in modules:
            files[path] = b"# Original data fixture.\n"
        rows = [record_row(path, data) for path, data in files.items()]
        self.write_record_wheel(files, [*rows, (RECORD, "", "")])

    def test_console_source_locations_and_consistent_record(self):
        for path in ("demo_notes/cli.py", "demo_notes/cli/__init__.py",
                     "demo_notes-1.0.data/purelib/demo_notes/cli.py",
                     "demo_notes-1.0.data/platlib/demo_notes/cli/__init__.py"):
            with self.subTest(path=path):
                self.write_console_wheel([path])
                digest = hashlib.sha256(self.wheel.read_bytes()).hexdigest()
                report = self.report("3.12", "--sha256", digest, "--check-record", "--console-script", "Demo-Notes")
                self.assertEqual(report["record"]["status"], "match")
                self.assertEqual(report["console_script"], {
                    "name": "Demo-Notes", "declaration_member": ENTRY_POINTS,
                    "target": "demo_notes.cli:main", "source_member": path, "status": "source-present",
                })

    def test_console_source_omitted_from_rebuilt_record(self):
        for modules, expected in ((["demo_notes/cli.py"], "source-present"), ([], "no-source-member")):
            with self.subTest(expected=expected):
                self.write_console_wheel(["demo_notes/__init__.py", *modules])
                report = self.report("3.12", "--check-record", "--console-script", "Demo-Notes")
                self.assertEqual(report["record"]["status"], "match")
                self.assertEqual(report["console_script"]["status"], expected)

    def test_native_or_non_import_location_has_no_python_source_match(self):
        self.write_console_wheel(["demo_notes/cli.pyd", "demo_notes-1.0.data/scripts/demo_notes/cli.py"])
        result = self.report("3.12", "--console-script", "Demo-Notes")["console_script"]
        self.assertEqual(result["status"], "no-source-member")
        self.assertIsNone(result["source_member"])
        self.assertNotIn("console_script", self.report())

    def test_console_script_requires_named_group_and_case(self):
        for declarations in (None, b"[DEFAULT]\nDemo-Notes=demo:main\n[console_scripts]\n",
                             b"[gui_scripts]\nDemo-Notes=demo:main\n", COMMAND.replace(b"Demo-Notes", b"demo-notes")):
            with self.subTest(declarations=declarations):
                self.write_console_wheel(declarations=declarations)
                result = self.report("3.12", "--console-script", "Demo-Notes")["console_script"]
                self.assertEqual(result["status"], "undeclared")

    def test_ambiguous_or_unusable_console_declarations(self):
        for modules, data in (
            (["demo_notes/cli.py", "demo_notes/cli/__init__.py"], COMMAND),
            ([], COMMAND + b"Demo-Notes = other:main\n"),
            ([], COMMAND.replace(b"cli : main", b"cli")),
            ([], COMMAND.replace(b"[export]", b"[unfinished")),
            ([], b"\xff"), ([], b"x" * (256 * 1024 + 1)),
        ):
            with self.subTest(modules=modules, declaration_size=len(data)):
                self.write_console_wheel(modules, data)
                result = self.call("3.12", "--console-script", "Demo-Notes")
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_packaged_notes_argument_order_and_consumer(self):
        root = self.helper.parent
        generator = root / "make_release_pair.py"
        with ZipFile(BUNDLE) as bundle:
            generator.write_bytes(bundle.read("agents/rea-commander/files/make_release_pair.py"))
        fixtures = root / "notes"
        subprocess.run([sys.executable, "-IB", generator, "--wheel-api", fixtures],
                       capture_output=True, check=True, timeout=15)
        consumer = """import json, sys
sys.path.insert(0, sys.argv[1])
from notes_api import notes_window
print(json.dumps([notes_window("draft", 2), notes_window("draft", limit=2), notes_window("draft")]))
"""
        for version, slots, named, first in (
            ("1.0", ["title", "limit"], [], [2, 0]),
            ("1.1", ["title", "limit"], ["offset"], [2, 0]),
            ("2.0", ["title", "offset", "limit"], [], [10, 2]),
        ):
            with self.subTest(version=version):
                self.wheel = fixtures / f"notes_api-{version}-py3-none-any.whl"
                digest = hashlib.sha256(self.wheel.read_bytes()).hexdigest()
                report = self.report("3.12", "--sha256", digest, "--check-record",
                                     "--parameters", "notes_api.py", "notes_window")
                self.assertEqual(report["record"]["status"], "match")
                self.assertTrue(report["name_matches"] and report["version_matches"])
                self.assertEqual(report["parameters"]["positional_or_keyword"], slots)
                self.assertEqual(report["parameters"]["keyword_only"], named)
                # Execute only the wheel just generated from the reviewed fixture above.
                calls = subprocess.check_output([sys.executable, "-IB", "-c", consumer, self.wheel],
                                                text=True, timeout=15)
                self.assertEqual(json.loads(calls), [first, [2, 0], [10, 0]])

    def test_parameters_are_read_without_loading_the_module(self):
        files, rows = record_fixture()
        files["demo.py"] = (b"raise RuntimeError('This module must never be imported.')\n"
                            b"def sample(a, /, b, *rest, c, **extra): pass\n")
        self.write_record_wheel(files, rows)
        report = self.report("3.12", "--parameters", "demo.py", "sample")
        self.assertEqual(report["parameters"], {
            "member": "demo.py", "function": "sample", "line": 2, "positional_only": ["a"],
            "positional_or_keyword": ["b"], "keyword_only": ["c"],
            "var_positional": "rest", "var_keyword": "extra",
        })
        self.assertNotIn("parameters", self.report())

    def test_parameters_require_one_readable_top_level_definition(self):
        for source in (b"def other(): pass", b"class Notebook:\n def sample(self): pass",
                       b"def sample(): pass\ndef sample(a): pass", b"def sample(",
                       b"@wrapper\ndef sample(): pass", b"x" * (64 * 1024 + 1)):
            with self.subTest(source=source[:30]):
                files, rows = record_fixture()
                files["demo.py"] = source
                self.write_record_wheel(files, rows)
                result = self.call("3.12", "--parameters", "demo.py", "sample")
                self.assertEqual((result.returncode, result.stdout), (2, ""))

    def test_metadata_only_wheel_preserves_default_behavior(self):
        self.make_wheel()
        self.assertNotIn("record", self.report())
        result = self.call("3.12.0", "--check-record")
        self.assertEqual((result.returncode, result.stdout), (2, ""))
        self.assertIn("no RECORD", result.stderr)


if __name__ == "__main__":
    unittest.main()
