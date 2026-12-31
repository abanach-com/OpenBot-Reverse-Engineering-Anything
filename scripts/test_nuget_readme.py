"""Run the NuGet README exercise from the import ZIP for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "Demo.Notes.nuspec"
README = "docs/README.md"


class NuGetReadmeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.helper = self.root / "check_nuget_readme.py"
        generator = self.root / "make_release_pair.py"
        with ZipFile(ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip") as bundle:
            roles = {a["key"]: a["files"] for a in json.loads(bundle.read("openbot-import.json"))["agents"]}
            for role, script in [("rea-commander", generator), ("rea-static-artifacts", self.helper)]:
                script.write_bytes(bundle.read(f"{roles[role]}/{script.name}"))
        self.packages = self.root / "examples"
        subprocess.run([sys.executable, "-IBS", generator, "--nuget-readme", self.packages],
                       check=True, capture_output=True)
        with ZipFile(self.packages / "baseline.nupkg") as baseline:
            self.manifest = baseline.read(MANIFEST)

    def verify(self, path, status, code, digest=None):
        digest = digest or hashlib.sha256(path.read_bytes()).hexdigest()
        result = subprocess.run([sys.executable, "-IBS", self.helper, path, "--sha256", digest],
                                capture_output=True, text=True, timeout=15)
        report = json.loads(result.stdout)
        self.assertEqual((report["status"], result.returncode), (status, code), report)
        return report

    def custom(self, entries):
        path = self.root / "example.nupkg"
        with ZipFile(path, "w") as archive:
            for name, data in entries.items():
                archive.writestr(name, data)
        return path

    def test_release_matrix(self):
        for label, status, code, member in [
            ("baseline", "present", 0, README), ("moved", "missing-file", 1, "README.md"),
            ("undeclared", "undeclared", 1, README),
        ]:
            with self.subTest(label=label):
                path = self.packages / f"{label}.nupkg"
                report = self.verify(path, status, code)
                self.assertEqual(report["declared_path"], None if label == "undeclared" else README)
                with ZipFile(path) as archive:
                    self.assertEqual(archive.read(member), b"# Demo Notes\n")
                    if label != "undeclared":
                        self.assertEqual(archive.read(MANIFEST), self.manifest)
                if label == "baseline":
                    self.assertEqual(report["member"], README)
                    self.assertEqual(report["size"], 13)
                    self.assertEqual(report["member_sha256"], hashlib.sha256(b"# Demo Notes\n").hexdigest())

    def test_empty_file(self):
        self.verify(self.custom({MANIFEST: self.manifest, README: b""}), "empty-file", 1)

    def test_unverified_inventory_or_declaration(self):
        for label, entries in [
            ("ambiguous manifest", {MANIFEST: self.manifest, "Other.nuspec": self.manifest}),
            ("broken manifest", {MANIFEST: b"<package>"}),
            ("case difference", {MANIFEST: self.manifest, README.lower(): b"Note"}),
            ("different namespace", {MANIFEST: self.manifest.replace(b"2013/05", b"unknown")}),
            ("blank declaration", {MANIFEST: self.manifest.replace(README.encode(), b"")}),
        ]:
            with self.subTest(label=label):
                self.verify(self.custom(entries), "unverified", 2)

    def test_wrong_digest_prevents_inspection(self):
        report = self.verify(self.packages / "baseline.nupkg", "unverified", 2, digest="0" * 64)
        self.assertIsNone(report["manifest"])

    def test_invalid_archive(self):
        path = self.root / "incomplete.nupkg"
        path.write_bytes(b"unfinished package")
        self.verify(path, "unverified", 2)


if __name__ == "__main__":
    unittest.main()
