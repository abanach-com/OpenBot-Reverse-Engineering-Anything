"""Check the packaged CycloneDX component scope exercise for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
SUBJECT = hashlib.sha256(b"Original synthetic Notes release\n").hexdigest()


class ComponentScopeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.helper = self.root / "compare_components.py"
        with ZipFile(BUNDLE) as bundle:
            agents = json.loads(bundle.read("openbot-import.json"))["agents"]
            workspace = next(agent["files"] for agent in agents if agent["key"] == "rea-component-inventory")
            self.helper.write_bytes(bundle.read(f"{workspace}/{self.helper.name}"))
            self.before, self.after = (
                json.loads(bundle.read(f"{workspace}/notes-scope-{side}.cdx.json"))
                for side in ("baseline", "candidate")
            )

    def call(self, *, digest=SUBJECT):
        args = [sys.executable, "-B", "-I", "-S", str(self.helper)]
        for side, doc, sha in (("baseline", self.before, SUBJECT), ("candidate", self.after, digest)):
            path = self.root / f"{side}.json"
            path.write_bytes(json.dumps(doc).encode("utf-8"))
            args.extend([str(path), f"--{side}-sha256", sha])
        return subprocess.run(args, capture_output=True, text=True, timeout=10)

    def report(self):
        result = self.call()
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def helper_row(self, report):
        return next(row for row in report["components"] if row["name"] == "helper")

    def test_bundled_notes_scope_fixtures(self):
        report = self.report()
        for side in ("baseline", "candidate"):
            raw = (self.root / f"{side}.json").read_bytes()
            self.assertEqual(report[side]["document_sha256"], hashlib.sha256(raw).hexdigest())

        by_name = {row["name"]: row for row in report["components"]}
        renderer = by_name["renderer"]
        self.assertEqual(renderer["membership"], "matched")
        self.assertEqual((renderer["version"], renderer["licenses"]), ("unchanged", "unchanged"))
        self.assertEqual((renderer["declared_scope"], renderer["effective_scope"]), ("changed", "unchanged"))
        self.assertEqual(renderer["baseline"][0]["pointer"], "/components/0")
        self.assertEqual(renderer["baseline"][0]["declared_scope"], "required")
        self.assertEqual(renderer["baseline"][0]["effective_scope"], "required")
        self.assertIsNone(renderer["candidate"][0]["declared_scope"])
        self.assertEqual(renderer["candidate"][0]["effective_scope"], "required")

        helper = by_name["helper"]
        self.assertEqual(helper["membership"], "matched")
        self.assertEqual((helper["version"], helper["licenses"]), ("unchanged", "unchanged"))
        self.assertEqual((helper["declared_scope"], helper["effective_scope"]), ("changed", "changed"))
        self.assertEqual(helper["baseline"][0]["pointer"], "/components/1")
        self.assertEqual(helper["baseline"][0]["declared_scope"], "excluded")
        self.assertEqual(helper["baseline"][0]["effective_scope"], "excluded")
        self.assertIsNone(helper["candidate"][0]["declared_scope"])
        self.assertEqual(helper["candidate"][0]["effective_scope"], "required")

        self.before, self.after = self.after, self.before
        reversed_helper = self.helper_row(self.report())
        self.assertEqual((reversed_helper["declared_scope"], reversed_helper["effective_scope"]), ("changed", "changed"))

    def test_excluded_unchanged_and_scope_transitions(self):
        self.after["components"][1]["scope"] = "excluded"
        row = self.helper_row(self.report())
        self.assertEqual((row["declared_scope"], row["effective_scope"]), ("unchanged", "unchanged"))

        for baseline_scope, candidate_scope, expected_decl, expected_eff in (
            ("excluded", "required", "changed", "changed"),
            ("optional", "required", "changed", "changed"),
            ("optional", None, "changed", "changed"),
            ("optional", "optional", "unchanged", "unchanged"),
        ):
            with self.subTest(baseline=baseline_scope, candidate=candidate_scope):
                self.before["components"][1]["scope"] = baseline_scope
                if candidate_scope is None:
                    self.after["components"][1].pop("scope", None)
                else:
                    self.after["components"][1]["scope"] = candidate_scope
                row = self.helper_row(self.report())
                self.assertEqual((row["declared_scope"], row["effective_scope"]), (expected_decl, expected_eff))

    def test_omitted_and_required_are_effectively_unchanged(self):
        self.before["components"][0].pop("scope", None)
        self.after["components"][0].pop("scope", None)
        renderer = next(row for row in self.report()["components"] if row["name"] == "renderer")
        self.assertEqual((renderer["declared_scope"], renderer["effective_scope"]), ("unchanged", "unchanged"))

        self.after["components"][0]["scope"] = "required"
        renderer = next(row for row in self.report()["components"] if row["name"] == "renderer")
        self.assertEqual((renderer["declared_scope"], renderer["effective_scope"]), ("changed", "unchanged"))

    def test_invalid_or_non_string_scope_yields_unknown(self):
        for invalid in ("dev", "", "Required", " required ", 123, True, None, ["required"]):
            with self.subTest(invalid=invalid):
                self.before["components"][1]["scope"] = "excluded"
                self.after["components"][1]["scope"] = invalid
                row = self.helper_row(self.report())
                self.assertEqual((row["declared_scope"], row["effective_scope"]), ("changed", "unknown"))
                self.assertEqual(row["candidate"][0]["effective_scope"], "unknown")

        self.before["components"][1]["scope"] = "dev"
        self.after["components"][1]["scope"] = "dev"
        row = self.helper_row(self.report())
        self.assertEqual((row["declared_scope"], row["effective_scope"]), ("unchanged", "unknown"))

        # Distinguish omitted scope (effective required) from explicit JSON null (unknown).
        self.before["components"][1].pop("scope", None)
        self.after["components"][1]["scope"] = None
        row = self.helper_row(self.report())
        self.assertEqual((row["declared_scope"], row["effective_scope"]), ("changed", "unknown"))

        self.before["components"][1]["scope"] = None
        row = self.helper_row(self.report())
        self.assertEqual((row["declared_scope"], row["effective_scope"]), ("unchanged", "unknown"))

    def test_added_removed_and_ambiguous_retain_scope_witness(self):
        removed = deepcopy(self.before)
        added = deepcopy(self.after)
        self.after["components"].pop(1)
        row = self.helper_row(self.report())
        self.assertEqual(row["membership"], "removed")
        self.assertEqual(row["baseline"][0]["effective_scope"], "excluded")

        self.before, self.after = self.after, added
        row = self.helper_row(self.report())
        self.assertEqual(row["membership"], "added")
        self.assertIsNone(row["candidate"][0]["declared_scope"])
        self.assertEqual(row["candidate"][0]["effective_scope"], "required")

        self.before = removed
        self.after["components"].append(deepcopy(removed["components"][1]))
        row = self.helper_row(self.report())
        self.assertEqual(row["membership"], "ambiguous")
        self.assertEqual(row["candidate"][1]["declared_scope"], "excluded")

    def test_mismatched_release_hash_fails_closed(self):
        result = self.call(digest="0" * 64)
        self.assertEqual((result.returncode, result.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
