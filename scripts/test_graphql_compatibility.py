"""Test Delta's packaged GraphQL SDL compatibility tools for https://github.com/nightly-labs/openbot."""

import json
import os
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


class GraphqlCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tools_env = os.environ.get("GRAPHQL_TOOLS_DIR")
        if not tools_env:
            raise unittest.SkipTest("Set GRAPHQL_TOOLS_DIR to run GraphQL compatibility tests.")
        cls.tools_dir = Path(tools_env).resolve()

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        with ZipFile(BUNDLE) as archive:
            manifest = json.loads(archive.read("openbot-import.json"))
            delta = next(agent for agent in manifest["agents"] if agent["key"] == "rea-network-protocol")
            self.helper = self.root / "compare_graphql.py"
            self.helper.write_bytes(archive.read(f"{delta['files']}/compare_graphql.py"))
            self.fixtures = self.root / "notes-graphql"
            self.fixtures.mkdir()
            for name in (
                "baseline.graphql",
                "added.graphql",
                "breaking.graphql",
                "dangerous.graphql",
                "root-changed.graphql",
                "list-archived-notes.graphql",
            ):
                (self.fixtures / name).write_bytes(archive.read(f"{delta['files']}/notes-graphql/{name}"))

    def run_compare(self, baseline, candidate, *, operations=None, extra_args=(), tools_dir=None):
        command = [
            sys.executable, "-IB", str(self.helper),
            "--tools-dir", str(tools_dir or self.tools_dir),
        ]
        if operations is not None:
            command.extend(["--operations", str(operations)])
        command.extend(extra_args)
        command.extend([str(baseline), str(candidate)])
        return subprocess.run(command, capture_output=True, text=True, timeout=30)

    def compare_ok(self, candidate_name, *, use_operations=True, pin_digests=False):
        baseline = self.fixtures / "baseline.graphql"
        candidate = self.fixtures / candidate_name
        operations = self.fixtures / "list-archived-notes.graphql" if use_operations else None
        extra = []
        if pin_digests:
            extra.extend([
                "--baseline-sha256", sha256(baseline.read_bytes()).hexdigest(),
                "--candidate-sha256", sha256(candidate.read_bytes()).hexdigest(),
            ])
            if operations is not None:
                extra.extend(["--operations-sha256", sha256(operations.read_bytes()).hexdigest()])
        proc = self.run_compare(baseline, candidate, operations=operations, extra_args=extra)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(report["baseline_sha256"], sha256(baseline.read_bytes()).hexdigest())
        self.assertEqual(report["candidate_sha256"], sha256(candidate.read_bytes()).hexdigest())
        if operations is not None:
            self.assertEqual(report["operations_sha256"], sha256(operations.read_bytes()).hexdigest())
        else:
            self.assertIsNone(report["operations_sha256"])
        return report

    def test_baseline_control_and_non_breaking_addition(self):
        same = self.compare_ok("baseline.graphql", pin_digests=True)
        self.assertEqual(same["overall_status"], "compatible")
        self.assertEqual(same["inspector"]["counts"], {"breaking": 0, "dangerous": 0, "non_breaking": 0})
        self.assertEqual(same["inspector"]["changes"], [])
        self.assertEqual(same["graphql_js"]["breaking"], [])
        self.assertEqual(same["graphql_js"]["dangerous"], [])
        self.assertEqual(same["inspector"]["operation_errors"], [])
        self.assertEqual(same["graphql_js"]["operation_errors"], [])
        self.assertEqual(same["tool_versions"]["graphql"], "17.1.0")
        self.assertEqual(same["tool_versions"]["graphql_inspector_core"], "9.1.0")

        added = self.compare_ok("added.graphql", pin_digests=True)
        self.assertEqual(added["overall_status"], "non-breaking")
        self.assertEqual(added["inspector"]["counts"], {"breaking": 0, "dangerous": 0, "non_breaking": 3})
        self.assertEqual(
            {(c["type"], c["path"]) for c in added["inspector"]["changes"]},
            {
                ("FIELD_ADDED", "Note.summary"),
                ("FIELD_ADDED", "Query.note"),
                ("FIELD_ARGUMENT_ADDED", "Query.note.id"),
            },
        )
        self.assertEqual(added["graphql_js"]["breaking"], [])
        self.assertEqual(added["inspector"]["operation_errors"], [])

    def test_breaking_change_fails_schema_and_saved_operation(self):
        broken = self.compare_ok("breaking.graphql", pin_digests=True)
        self.assertEqual(broken["overall_status"], "breaking")
        self.assertEqual(broken["inspector"]["counts"], {"breaking": 2, "dangerous": 0, "non_breaking": 0})
        self.assertEqual(
            {(c["type"], c["path"]) for c in broken["inspector"]["changes"]},
            {
                ("ENUM_VALUE_REMOVED", "NoteStatus.ARCHIVED"),
                ("FIELD_ARGUMENT_ADDED", "Query.notes.limit"),
            },
        )
        self.assertEqual(
            {item["type"] for item in broken["graphql_js"]["breaking"]},
            {"VALUE_REMOVED_FROM_ENUM", "REQUIRED_ARG_ADDED"},
        )
        self.assertEqual(len(broken["inspector"]["operation_errors"]), 2)
        self.assertEqual(
            broken["inspector"]["operation_errors"],
            broken["graphql_js"]["operation_errors"],
        )

    def test_dangerous_enum_addition_caught_despite_passing_operation(self):
        dangerous = self.compare_ok("dangerous.graphql", pin_digests=True)
        self.assertEqual(dangerous["overall_status"], "dangerous")
        self.assertEqual(dangerous["inspector"]["counts"], {"breaking": 0, "dangerous": 1, "non_breaking": 0})
        self.assertEqual(
            dangerous["inspector"]["changes"],
            [{
                "level": "DANGEROUS",
                "type": "ENUM_VALUE_ADDED",
                "path": "NoteStatus.PINNED",
                "message": "Enum value 'NoteStatus.PINNED' was added",
            }],
        )
        self.assertEqual(
            [item["type"] for item in dangerous["graphql_js"]["dangerous"]],
            ["VALUE_ADDED_TO_ENUM"],
        )
        self.assertEqual(dangerous["inspector"]["operation_errors"], [])
        self.assertEqual(dangerous["graphql_js"]["operation_errors"], [])

    def test_root_query_type_switch_caught_by_inspector_when_graphql_js_returns_empty(self):
        root_changed = self.compare_ok("root-changed.graphql", pin_digests=True)
        self.assertEqual(root_changed["overall_status"], "breaking")
        self.assertEqual(root_changed["inspector"]["counts"], {"breaking": 1, "dangerous": 0, "non_breaking": 3})
        breaking_types = [c["type"] for c in root_changed["inspector"]["changes"] if c["level"] == "BREAKING"]
        self.assertEqual(breaking_types, ["SCHEMA_QUERY_TYPE_CHANGED"])
        self.assertEqual(root_changed["graphql_js"]["breaking"], [])
        self.assertEqual(root_changed["inspector"]["operation_errors"], [])

    def test_without_operations_marks_operation_checks_omitted(self):
        report = self.compare_ok("baseline.graphql", use_operations=False)
        self.assertEqual(report["overall_status"], "compatible")
        self.assertIsNone(report["operations_sha256"])
        self.assertIsNone(report["inspector"]["operation_errors"])
        self.assertIsNone(report["graphql_js"]["operation_errors"])

    def test_syntax_errors_digest_mismatches_and_missing_tools_fail_closed(self):
        baseline = self.fixtures / "baseline.graphql"
        bad_schema = self.root / "bad.graphql"
        bad_schema.write_text("type Broken {\n", encoding="utf-8")
        empty_schema = self.root / "empty.graphql"
        empty_schema.write_text("   \n", encoding="utf-8")
        bad_op = self.root / "bad-op.graphql"
        bad_op.write_text("query Bad { notes(\n", encoding="utf-8")

        cases = [
            (baseline, bad_schema, None, ()),
            (bad_schema, baseline, None, ()),
            (baseline, empty_schema, None, ()),
            (baseline, baseline, bad_op, ()),
            (baseline, baseline, None, ("--baseline-sha256", "0" * 64)),
            (baseline, baseline, None, ("--candidate-sha256", "0" * 64)),
            (
                baseline,
                baseline,
                self.fixtures / "list-archived-notes.graphql",
                ("--operations-sha256", "0" * 64),
            ),
            (baseline, baseline, None, ("--operations-sha256", "a" * 64)),
        ]
        for b_path, c_path, op_path, extra in cases:
            with self.subTest(b=b_path.name, c=c_path.name, op=getattr(op_path, "name", None), extra=extra):
                res = self.run_compare(b_path, c_path, operations=op_path, extra_args=extra)
                self.assertEqual(res.returncode, 2)
                self.assertEqual(res.stdout, "")

        missing_tools = self.root / "no-tools"
        missing_tools.mkdir()
        res = self.run_compare(baseline, baseline, tools_dir=missing_tools)
        self.assertEqual(res.returncode, 2)
        self.assertEqual(res.stdout, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
