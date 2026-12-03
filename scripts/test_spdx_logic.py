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
            self.docs = [json.loads(archive.read(f"{mira['files']}/{side}.cdx.json"))
                         for side in ("baseline", "candidate")]

    def compare(self, old, new, *, logic=True, isolated=False):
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
