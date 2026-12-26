"""Exercise the Debian variant reader shipped for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
NAME = "notes-fixture_1.0-1_amd64.deb"
IDENTITY = {"Package": "notes-fixture", "Version": "1.0-1", "Architecture": "amd64"}


class DebianVariantTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.helper = self.root / "check_deb_variant.py"
        with ZipFile(ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip") as bundle:
            roles = json.loads(bundle.read("openbot-import.json"))["agents"]
            workspace = next(role["files"] for role in roles if role["key"] == "rea-static-artifacts")
            self.helper.write_bytes(bundle.read(f"{workspace}/{self.helper.name}"))

    def build(self, label, variant):
        stage = self.root / label / "package"
        control_dir = stage / "DEBIAN"
        control_dir.mkdir(parents=True)
        control_dir.chmod(0o755)
        (stage / "note.txt").write_text("Tide pool\n", encoding="ascii")
        lines = [f"{key}: {value}" for key, value in IDENTITY.items()]
        lines += ["Description: One synthetic note", "Maintainer: Notes <notes@example.invalid>"]
        if variant is not None:
            lines.append(f"Architecture-Variant: {variant}")
        (control_dir / "control").write_text("\n".join(lines) + "\n", encoding="ascii")
        archive = stage.parent / NAME
        subprocess.run(["dpkg-deb", "--root-owner-group", "--build", stage, archive], check=True,
                       capture_output=True, env={**os.environ, "SOURCE_DATE_EPOCH": "946684800"})
        return archive

    def check(self, archive, *policy, status, code, digest=None, env=None):
        digest = digest or hashlib.sha256(archive.read_bytes()).hexdigest()
        result = subprocess.run([sys.executable, "-IBS", self.helper, archive, "--sha256", digest, *policy],
                                capture_output=True, text=True, timeout=40, env=env)
        report = json.loads(result.stdout)
        self.assertEqual((result.returncode, report["status"]), (code, status), report)
        return report

    def test_release_plan_matrix(self):
        data_hashes = set()
        for label, variant, policy, status, code in (
            ("baseline", None, ["--expect-absent"], "match", 0),
            ("redundant", "amd64v1", ["--expect-absent"], "mismatch", 1),
            ("optimized", "amd64v3", ["--expect", "amd64v3"], "match", 0),
            ("missing", None, ["--expect", "amd64v3"], "mismatch", 1),
            ("other", "amd64v2", ["--expect", "amd64v3"], "mismatch", 1),
        ):
            with self.subTest(case=label):
                archive = self.build(label, variant)
                payload = subprocess.check_output(["dpkg-deb", "--fsys-tarfile", archive])
                data_hashes.add(hashlib.sha256(payload).hexdigest())
                report = self.check(archive, *policy, status=status, code=code)
                self.assertEqual(report["control"], {**IDENTITY, "Architecture-Variant": variant})
                self.assertEqual(report["sha256"], hashlib.sha256(archive.read_bytes()).hexdigest())
        self.assertEqual(len(data_hashes), 1)

    def test_missing_policy_is_unverified_even_with_observation(self):
        archive = self.build("baseline", None)
        report = self.check(archive, status="unverified", code=2)
        self.assertIsNone(report["expected"])
        self.assertEqual(report["control"], {**IDENTITY, "Architecture-Variant": None})

    def test_wrong_digest_prevents_field_read(self):
        archive = self.build("optimized", "amd64v3")
        report = self.check(archive, "--expect", "amd64v3", status="unverified", code=2, digest="0" * 64)
        self.assertIsNone(report["control"])
        self.assertIn("digest", report["reason"])

    def test_unreadable_control_cannot_confirm_absence(self):
        archive = self.root / NAME
        archive.write_text("A synthetic text file\n", encoding="ascii")
        report = self.check(archive, "--expect-absent", status="unverified", code=2)
        self.assertIsNone(report["control"])

    def test_reader_unavailable(self):
        archive = self.build("baseline", None)
        report = self.check(archive, "--expect-absent", status="unverified", code=2,
                            env={**os.environ, "PATH": str(self.root)})
        self.assertIsNone(report["control"])


if __name__ == "__main__":
    unittest.main()
