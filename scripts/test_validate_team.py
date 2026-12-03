"""Regression tests for the OpenBot release gate at https://github.com/nightly-labs/openbot."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from build_openbot_zip import MANIFEST_PATH, ROOT, collect_entries, write_archive
from validate_team import ValidationError, check_archive, check_links, check_manifest, check_sensitive_text


class SensitiveTextTests(unittest.TestCase):
    def test_literal_credentials_are_redacted_in_diagnostics(self):
        field = "password"
        synthetic_value = "fictional value for a regression test"
        cases = (
            (f'{field} = "example {synthetic_value}"', f"example {synthetic_value}"),
            (f'''{{"{field}": "example-word {synthetic_value}"}}''', f"example-word {synthetic_value}"),
            (f"{field} = '{synthetic_value}'", synthetic_value),
            (f"  - {field}: {synthetic_value.replace(' ', '-')}", synthetic_value.replace(" ", "-")),
            (f'{field} = "x"', '"x"'),
            (f'{field} = "{synthetic_value} # next segment"', synthetic_value),
            (f'{field} = "{synthetic_value} \\"segment\\""', synthetic_value),
        )
        for index, (content, value) in enumerate(cases, start=1):
            with self.subTest(case=index):
                with self.assertRaisesRegex(
                    ValidationError, r"^fixture\.md:2: possible literal credential$"
                ) as report:
                    check_sensitive_text(f"Test fixture.\n{content}\n", "fixture.md")
                self.assertNotIn(value, str(report.exception))

    def test_placeholders_and_references_are_allowed(self):
        field = "api_key"
        for value in (
            '""',
            '"<redacted>"',
            "'<insert value here>'",
            "<insert value here>",
            "synthetic-fixture",
            '"${REA_API_KEY}"',
            "${REA_API_KEY}",
            "${{ secrets.REA_API_KEY }}",
            "null",
        ):
            with self.subTest(value=value):
                check_sensitive_text(f"{field}: {value}", "fixture.md")


class ManifestTests(unittest.TestCase):
    def test_duplicate_fields_are_rejected_before_interpretation(self):
        with self.assertRaisesRegex(ValidationError, "duplicate JSON field"):
            check_manifest('{"format": "openbot-agent-import", "version": 1, "version": 2}')


class ArchiveTests(unittest.TestCase):
    def test_commander_can_read_all_task_templates_after_import(self):
        entries = collect_entries(ROOT)
        manifest = json.loads(entries[MANIFEST_PATH])
        lead = manifest["channels"][0]["lead"]
        commander = next(agent for agent in manifest["agents"] if agent["key"] == lead)
        prefix = commander["files"] + "/"
        workspace = {
            name.removeprefix(prefix): payload.decode("utf-8")
            for name, payload in entries.items() if name.startswith(prefix)
        }
        sources = sorted((ROOT / "tasks").glob("TASK-*.md"))
        self.assertEqual(len(sources), 7)
        for path in sources:
            with self.subTest(template=path.name):
                self.assertEqual(workspace[f"tasks/{path.name}"].encode("utf-8"), path.read_bytes())
        check_links(workspace, {"", "tasks"}, set(workspace))

    def test_archive_rejects_same_length_payload_change(self):
        with TemporaryDirectory() as directory:
            entries = {MANIFEST_PATH: b"{}"}
            archive, digest = write_archive(Path(directory), entries)
            self.assertEqual(check_archive(archive, entries), digest)
            with self.assertRaisesRegex(ValidationError, "ZIP bytes differ from source"):
                check_archive(archive, {MANIFEST_PATH: b"[]"})


if __name__ == "__main__":
    unittest.main()
