"""Regression tests for the OpenBot release gate at https://github.com/nightly-labs/openbot."""

import json
import runpy
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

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


class RepositoryIdentityTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.artifact = Path(directory.name) / "notes.txt"
        self.artifact.write_bytes(b"Notes")
        self.digest = sha256(b"Notes").hexdigest()
        self.helper = ROOT / "agents/rea-security-exposure/files/check_repository_id.py"

    def statement(self, digest, certificate):
        return {"verificationResult": {"statement": {"subject": [{"digest": {"sha256": digest}}]},
                                       "signature": {"certificate": certificate}}}

    def assert_verdict(self, report, expected, code, prefix):
        result = subprocess.run([sys.executable, "-IB", self.helper, self.artifact, "--expected-id", expected],
                                input=json.dumps(report), capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertTrue(result.stdout.startswith(prefix), result.stdout)

    def test_only_the_certificate_covering_the_file_counts(self):
        other = self.statement("0" * 64, {"sourceRepositoryIdentifier": "1"})
        selected = self.statement(self.digest, {"sourceRepositoryIdentifier": "12"})
        selected["verificationResult"]["statement"]["subject"].insert(0, {"digest": {"sha256": "f" * 64}})
        self.assert_verdict([other, selected], "12", 0, "match: /1/")
        self.assert_verdict([other, selected], "1", 1, "mismatch: /1/")

    def test_missing_policy_or_certificate_id_is_unverified(self):
        row = self.statement(self.digest, {"sourceRepositoryIdentifier": "12"})
        self.assert_verdict([row], "", 2, "unverified:")
        row = self.statement(self.digest, {"sourceRepositoryOwnerIdentifier": "12"})
        self.assert_verdict([row], "12", 2, "unverified:")

    def test_absent_or_ambiguous_subject_and_raw_bundle_are_unverified(self):
        row = self.statement(self.digest, {"sourceRepositoryIdentifier": "12"})
        for rows in ([], [row, row], {"dsseEnvelope": {}}, [self.statement("0" * 64, {})]):
            with self.subTest(rows=rows):
                self.assert_verdict(rows, "12", 2, "unverified:")


class ManifestTests(unittest.TestCase):
    def test_duplicate_fields_are_rejected_before_interpretation(self):
        with self.assertRaisesRegex(ValidationError, "duplicate JSON field"):
            check_manifest('{"format": "openbot-agent-import", "version": 1, "version": 2}')


class ComponentReviewTests(unittest.TestCase):
    workspace = ROOT / "agents/rea-component-inventory/files"

    def test_sample_reports_changed_declarations_and_missing_license(self):
        helper = self.workspace / "compare_components.py"
        with TemporaryDirectory() as directory:
            pair = Path(directory) / "pair"
            generator = ROOT / "agents/rea-commander/files/make_release_pair.py"
            subprocess.run([sys.executable, "-B", generator, pair], check=True, capture_output=True)
            before, after = [sha256((pair / name).read_bytes()).hexdigest() for name in ("baseline.zip", "candidate.zip")]
            command = [sys.executable, "-B", helper, self.workspace / "baseline.cdx.json", self.workspace / "candidate.cdx.json"]
            result = subprocess.run(command + ["--baseline-sha256", before, "--candidate-sha256", after],
                                    check=True, capture_output=True, text=True)
            report = json.loads(result.stdout)
            formatter, renderer = report["components"]
            self.assertEqual((formatter["name"], formatter["membership"]), ("sample-formatter", "added"))
            self.assertIsNone(formatter["candidate"][0]["licenses"])
            self.assertEqual((renderer["version"], renderer["licenses"]), ("changed", "changed"))
            self.assertEqual(renderer["baseline"][0]["licenses"][0]["id"], "MIT")
            self.assertEqual(renderer["candidate"][0]["licenses"][0]["id"], "Apache-2.0")
            self.assertEqual(renderer["candidate"][0]["pointer"], "/components/0")
            self.assertEqual(report["baseline"]["document_sha256"], sha256(command[3].read_bytes()).hexdigest())
            wrong = subprocess.run(command + ["--baseline-sha256", after, "--candidate-sha256", before],
                                   capture_output=True, text=True)
            self.assertEqual(wrong.returncode, 2)
            self.assertIn("baseline: release SHA-256", wrong.stderr)
            self.assertEqual(wrong.stdout, "")

    def test_ambiguous_matches_and_license_expressions(self):
        helper = runpy.run_path(str(self.workspace / "compare_components.py"))
        raw = {"licenses": [{"expression": "MIT OR Apache-2.0"}]}
        expression = helper["licenses"](raw)
        self.assertEqual(expression[0]["expression"], "MIT OR Apache-2.0")
        key = ("library", "sample", "widget")
        known = {"pointer": "/components/0", "version": "1", "licenses": expression}
        missing = dict(known, licenses=None)
        compare = helper["compare"]
        self.assertEqual(compare({key: [known]}, {key: [missing]})[0]["licenses"], "unknown")
        self.assertEqual(compare({key: [known]}, {key: [known, missing]})[0]["membership"], "ambiguous")
        self.assertEqual(compare({key: [known]}, {})[0]["membership"], "removed")

    def test_receipt_binds_both_inputs_and_cannot_override_a_conflict(self):
        inventory = runpy.run_path(str(self.workspace / "compare_components.py"))["inventory"]
        source = json.loads((self.workspace / "baseline.cdx.json").read_bytes())
        release = source["metadata"]["component"].pop("hashes")[0]["content"]
        with TemporaryDirectory() as directory:
            doc = Path(directory) / "components.cdx.json"
            proof = Path(directory) / "receipt.json"
            doc.write_text(json.dumps(source), encoding="utf-8")
            receipt = {"format": "openbot-rea-syft-receipt", "version": 1,
                       "cataloger": "javascript-package-cataloger", "release_sha256": release,
                       "document_sha256": sha256(doc.read_bytes()).hexdigest()}
            proof.write_text(json.dumps(receipt), encoding="utf-8")
            self.assertEqual(inventory(doc, release, proof)[0]["binding"], "catalog receipt")
            with self.assertRaisesRegex(ValueError, "missing or does not match"):
                inventory(doc, release)
            with self.assertRaisesRegex(ValueError, "receipt does not match"):
                inventory(doc, "0" * 64, proof)
            doc.write_bytes(doc.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "receipt does not match"):
                inventory(doc, release, proof)
            source["metadata"]["component"]["hashes"] = [{"alg": "SHA-256", "content": "0" * 64}]
            doc.write_text(json.dumps(source), encoding="utf-8")
            receipt["document_sha256"] = sha256(doc.read_bytes()).hexdigest()
            proof.write_text(json.dumps(receipt), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "does not match the document"):
                inventory(doc, release, proof)


class ArchiveTests(unittest.TestCase):
    def test_import_contains_the_three_task04_contracts(self):
        entries = collect_entries(ROOT)
        manifest = json.loads(entries[MANIFEST_PATH])
        delta = next(agent for agent in manifest["agents"] if agent["key"] == "rea-network-protocol")
        paths = {}
        for variant in ("baseline", "removed", "added"):
            document = json.loads(entries[f"{delta['files']}/notes-{variant}.openapi.json"])
            self.assertEqual(document["openapi"], "3.0.3")
            self.assertNotIn('"$ref"', json.dumps(document))
            paths[variant] = document["paths"]
        self.assertEqual(set(paths["baseline"]), {"/notes"})
        self.assertEqual(set(paths["baseline"]["/notes"]), {"get"})
        self.assertEqual(paths["removed"], {})
        self.assertEqual(set(paths["added"]), {"/notes", "/labels"})
        self.assertEqual(paths["added"]["/notes"], paths["baseline"]["/notes"])
        self.assertEqual(set(paths["added"]["/labels"]), {"get"})

    def test_import_contains_task04_graphql_fixtures_and_helper(self):
        entries = collect_entries(ROOT)
        manifest = json.loads(entries[MANIFEST_PATH])
        delta = next(agent for agent in manifest["agents"] if agent["key"] == "rea-network-protocol")
        expected = {
            "compare_graphql.py",
            "notes-graphql/baseline.graphql",
            "notes-graphql/added.graphql",
            "notes-graphql/breaking.graphql",
            "notes-graphql/dangerous.graphql",
            "notes-graphql/root-changed.graphql",
            "notes-graphql/list-archived-notes.graphql",
        }
        for name in expected:
            self.assertIn(f"{delta['files']}/{name}", entries)

        helper = ROOT / delta["files"] / "compare_graphql.py"
        baseline = ROOT / delta["files"] / "notes-graphql/baseline.graphql"
        with TemporaryDirectory() as directory:
            empty_tools = Path(directory)
            for args in (
                ["--tools-dir", str(empty_tools), str(baseline), str(baseline)],
                ["--tools-dir", str(empty_tools), "--baseline-sha256", "0" * 64, str(baseline), str(baseline)],
                ["--tools-dir", str(empty_tools), "--operations-sha256", "a" * 64, str(baseline), str(baseline)],
            ):
                res = subprocess.run([sys.executable, "-IB", str(helper), *args], capture_output=True, text=True)
                self.assertEqual(res.returncode, 2)
                self.assertEqual(res.stdout, "")
                self.assertIn("Unverified:", res.stderr)

    def test_import_contains_task05_wheel_provenance_helper_and_fails_closed(self):
        entries = collect_entries(ROOT)
        manifest = json.loads(entries[MANIFEST_PATH])
        sable = next(agent for agent in manifest["agents"] if agent["key"] == "rea-security-exposure")
        helper_key = f"{sable['files']}/verify_wheel_provenance.py"
        ref_key = f"{sable['files'].removesuffix('/files')}/skills/rea-security-and-exposure-audit/references/wheel-provenance.md"
        self.assertIn(helper_key, entries)
        self.assertIn(ref_key, entries)

        helper = ROOT / helper_key
        with TemporaryDirectory() as directory:
            tmp = Path(directory)
            wheel = tmp / "demo_notes-1.0-py3-none-any.whl"
            prov = tmp / "demo_notes-1.0-py3-none-any.whl.provenance.json"
            root = tmp / "trusted_root.json"
            wheel.write_bytes(b"not-a-real-wheel")
            prov.write_text("{}", encoding="utf-8")
            root.write_text("{}", encoding="utf-8")
            res = subprocess.run(
                [
                    sys.executable, "-IBS", str(helper), str(wheel),
                    "--provenance", str(prov),
                    "--trusted-root", str(root),
                    "--repo", "pypa/pip",
                    "--workflow", "release.yml",
                ],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 2)
            self.assertEqual(res.stdout, "")
            self.assertIn("Unverified:", res.stderr)

    def test_imported_task05_generator_produces_the_documented_pair(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, _ = write_archive(root, collect_entries(ROOT))
            with ZipFile(bundle) as archive:
                manifest = json.loads(archive.read(MANIFEST_PATH))
                lead = manifest["channels"][0]["lead"]
                commander = next(agent for agent in manifest["agents"] if agent["key"] == lead)
                generator = root / "imported" / "make_release_pair.py"
                generator.parent.mkdir()
                generator.write_bytes(archive.read(f"{commander['files']}/{generator.name}"))

            expected_members = {
                "baseline.zip": {"config.json", "legacy.txt", "license.txt"},
                "candidate.zip": {"config.json", "help.txt", "license.txt"},
            }
            inventories = {}
            for output in ("first", "second"):
                result = subprocess.run(
                    [sys.executable, "-B", generator, output], cwd=root,
                    check=True, capture_output=True, text=True,
                )
                expected_lines = []
                for name, members in expected_members.items():
                    path = root / output / name
                    data = path.read_bytes()
                    expected_lines.append(f"{sha256(data).hexdigest()}  {path.resolve()}")
                    if output == "second":
                        self.assertEqual(data, (root / "first" / name).read_bytes())
                    with ZipFile(path) as archive:
                        self.assertCountEqual(archive.namelist(), members)
                        inventories[name] = {member: archive.read(member) for member in members}
                self.assertEqual(result.stdout.splitlines(), expected_lines)
            baseline, candidate = inventories["baseline.zip"], inventories["candidate.zip"]
            self.assertNotEqual(baseline["config.json"], candidate["config.json"])
            self.assertEqual(baseline["license.txt"], candidate["license.txt"])

    def test_task05_generator_preserves_an_existing_destination(self):
        generator = ROOT / "agents/rea-commander/files/make_release_pair.py"
        with TemporaryDirectory() as directory:
            root = Path(directory)
            sentinel = root / "baseline.zip"
            sentinel.write_bytes(b"existing file")
            result = subprocess.run(
                [sys.executable, "-B", generator, root], capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("already exists", result.stderr)
            self.assertEqual(list(root.iterdir()), [sentinel])
            self.assertEqual(sentinel.read_bytes(), b"existing file")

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

    def test_packaged_notes_ui_requires_axe_and_styles_archive_targets(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            bundle, _ = write_archive(root, collect_entries(ROOT))
            with ZipFile(bundle) as archive:
                manifest = json.loads(archive.read(MANIFEST_PATH))
                env_builder = next(agent for agent in manifest["agents"] if agent["key"] == "rea-environment-builder")
                archive_html = archive.read(f"{env_builder['files']}/notes-archive.html").decode("utf-8")
                ui_test = archive.read(f"{env_builder['files']}/check_notes_ui.py").decode("utf-8")
                (root / "check_notes_ui.py").write_text(ui_test, encoding="utf-8")

            self.assertIn("min-height: 24px", archive_html)
            self.assertIn("margin-top: 8px", archive_html)
            probe = (
                "import runpy, sys, types\n"
                "pw = types.ModuleType('playwright')\n"
                "sync_api = types.ModuleType('playwright.sync_api')\n"
                "sync_api.TimeoutError = TimeoutError\n"
                "sync_api.expect = lambda *a, **kw: None\n"
                "sync_api.sync_playwright = lambda: None\n"
                "pw.sync_api = sync_api\n"
                "sys.modules['playwright'] = pw\n"
                "sys.modules['playwright.sync_api'] = sync_api\n"
                "sys.modules['axe_playwright_python'] = None\n"
                "runpy.run_path(sys.argv[1], run_name='__main__')\n"
            )
            res = subprocess.run(
                [sys.executable, "-B", "-c", probe, str(root / "check_notes_ui.py")],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("axe-playwright-python==0.1.10", res.stderr)

    def test_archive_rejects_same_length_payload_change(self):
        with TemporaryDirectory() as directory:
            entries = {MANIFEST_PATH: b"{}"}
            archive, digest = write_archive(Path(directory), entries)
            self.assertEqual(check_archive(archive, entries), digest)
            with self.assertRaisesRegex(ValidationError, "ZIP bytes differ from source"):
                check_archive(archive, {MANIFEST_PATH: b"[]"})


if __name__ == "__main__":
    unittest.main()
