"""Test Mira's comparison from the import ZIP for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


def expression(text, acknowledgement="declared"):
    return [{"expression": text, "acknowledgement": acknowledgement}]


class SpdxComparisonTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.helper = self.root / "compare_components.py"
        with ZipFile(BUNDLE) as archive:
            roster = json.loads(archive.read("openbot-import.json"))["agents"]
            mira = next(agent for agent in roster if agent["key"] == "rea-component-inventory")
            self.helper.write_bytes(archive.read(f"{mira['files']}/{self.helper.name}"))
            self.role_docs = [json.loads(archive.read(f"{mira['files']}/notes-license-{side}.cdx.json"))
                              for side in ("baseline", "candidate")]
            self.docs = [json.loads(archive.read(f"{mira['files']}/{side}.cdx.json"))
                         for side in ("baseline", "candidate")]

    def compare(self, old, new, *, logic=True, isolated=False, roles=False):
        args = [sys.executable, "-B"]
        if isolated:
            args.extend(["-I", "-S"])
        args.append(str(self.helper))
        for side, doc, licenses in zip(("baseline", "candidate"), self.docs, (old, new)):
            doc["components"][0]["licenses"] = licenses
            path = self.root / f"{side}.json"
            path.write_bytes(json.dumps(doc).encode("utf-8"))
            digest = doc["metadata"]["component"]["hashes"][0]["content"]
            args.extend([str(path), f"--{side}-sha256", digest])
        if roles:
            args.append("--license-roles")
        if logic:
            args.append("--spdx-logic")
        return subprocess.run(args, capture_output=True, text=True, timeout=15)

    def row(self, old, new):
        result = self.compare(old, new)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        for side in ("baseline", "candidate"):
            raw = (self.root / f"{side}.json").read_bytes()
            self.assertEqual(report[side]["document_sha256"], hashlib.sha256(raw).hexdigest())
        return next(r for r in report["components"] if r["membership"] == "matched")

    def test_text_changes_and_logical_results_are_independent(self):
        old = expression("MIT OR Apache-2.0")
        for text, expected in (("MIT OR Apache-2.0", "equivalent"),
                               ("Apache-2.0 OR MIT", "equivalent"),
                               ("MIT AND Apache-2.0", "different")):
            with self.subTest(text=text):
                new = expression(text)
                row = self.row(old, new)
                self.assertEqual(row["spdx_logic"], expected)
                self.assertEqual(row["licenses"], "unchanged" if old == new else "changed")
                self.assertEqual(row["baseline"][0]["licenses"], old)
                self.assertEqual(row["candidate"][0]["licenses"], new)

    def test_grouping_distributivity_and_exceptions(self):
        for old, new, expected in (
            ("MIT AND (BSD-2-Clause OR Apache-2.0)",
             "(MIT AND BSD-2-Clause) OR (MIT AND Apache-2.0)", "equivalent"),
            ("MIT OR BSD-2-Clause AND Apache-2.0", "(MIT OR BSD-2-Clause) AND Apache-2.0", "different"),
            ("GPL-2.0-only WITH Classpath-exception-2.0", "GPL-2.0-only", "different"),
        ):
            with self.subTest(old=old):
                self.assertEqual(self.row(expression(old), expression(new))["spdx_logic"], expected)

    def test_missing_unsupported_and_invalid_are_unknown(self):
        terms = "MIT ISC Zlib Apache-2.0 BSD-2-Clause BSD-3-Clause MPL-2.0 Unlicense CC0-1.0"
        for new in ([], [{"license": {"name": "MIT"}}], [{"license": {"id": "MIT"}}],
                    expression("MIT", "concluded"), expression("MIT OR"), expression("Unknown-License"),
                    expression("LicenseRef-local"), expression(" OR ".join(terms.split())),
                    expression("MIT" + " " * 510)):
            with self.subTest(new=new):
                self.assertEqual(self.row(expression("MIT"), new)["spdx_logic"], "unknown")

    def role_row(self):
        old, new = (doc["components"][0]["licenses"] for doc in self.docs)
        result = self.compare(old, new, roles=True, logic=False, isolated=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["components"][0]

    def test_packaged_declared_and_concluded_expressions(self):
        self.docs = self.role_docs
        row = self.role_row()
        self.assertEqual(row["license_roles"], {"declared": "unchanged", "concluded": "changed",
                                                "unspecified": "unknown"})
        for side, conclusion in (("baseline", "MIT"), ("candidate", "Apache-2.0")):
            evidence = row[side][0]["license_roles"]
            self.assertEqual(evidence["declared"], [{"field": "expression", "value": "MIT OR Apache-2.0",
                                                     "pointer": "/components/0/licenses/0/expression"}])
            self.assertEqual(evidence["concluded"], [{"field": "expression", "value": conclusion,
                                                      "pointer": "/components/0/licenses/1/expression"}])

    def test_reordered_entries_and_unlabeled_expression(self):
        self.docs = self.role_docs
        candidate = self.docs[1]["components"][0]["licenses"]
        candidate.reverse()
        candidate[0]["expression"] = "MIT"
        row = self.role_row()
        self.assertEqual(row["licenses"], "unchanged")
        self.assertEqual(row["license_roles"]["concluded"], "unchanged")
        self.assertEqual(row["candidate"][0]["license_roles"]["concluded"][0]["pointer"],
                         "/components/0/licenses/0/expression")
        del candidate[0]["acknowledgement"]
        row = self.role_row()
        self.assertEqual(row["license_roles"], {"declared": "unchanged", "concluded": "unknown",
                                                "unspecified": "unknown"})
        self.assertEqual(row["candidate"][0]["license_roles"]["unspecified"][0]["value"], "MIT")

    def test_license_ids_and_names_across_schema_versions(self):
        self.docs = self.role_docs
        self.docs[0]["specVersion"] = "1.6"
        for doc in self.docs:
            doc["components"][0]["licenses"] = [{"license": {"id": "MIT", "acknowledgement": "declared"}},
                                               {"license": {"name": "Sample license"}}]
        self.docs[1]["components"][0]["licenses"].append({"expression": "MIT", "acknowledgement": "concluded"})
        row = self.role_row()
        self.assertEqual(row["license_roles"], {"declared": "unchanged", "concluded": "unknown",
                                                "unspecified": "unchanged"})
        self.assertEqual(row["baseline"][0]["license_roles"]["declared"][0]["pointer"],
                         "/components/0/licenses/0/license/id")
        self.assertEqual(row["candidate"][0]["license_roles"]["unspecified"][0]["pointer"],
                         "/components/0/licenses/1/license/name")

    def test_unusable_role_input_remains_unknown(self):
        self.docs = self.role_docs
        old = self.docs[0]["components"][0]
        for version, licenses in (("1.6", old["licenses"]), ("1.7", []),
                                  ("1.7", [{"expression": "MIT", "acknowledgement": None}])):
            with self.subTest(version=version, licenses=licenses):
                self.docs[0]["specVersion"] = version
                old["licenses"] = licenses
                row = self.role_row()
                self.assertEqual(row["licenses"], "unknown")
                self.assertTrue(all(value == "unknown" for value in row["license_roles"].values()))

    def test_default_command_keeps_working_without_optional_packages(self):
        old = expression("MIT")
        result = self.compare(old, old, logic=False, isolated=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all("spdx_logic" not in row for row in json.loads(result.stdout)["components"]))
        result = self.compare(old, old, isolated=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("needs packaging and license-expression", result.stderr)


if __name__ == "__main__":
    unittest.main()
