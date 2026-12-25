"""Test Sable's packaged PEP 740 Python wheel provenance verifier for https://github.com/nightly-labs/openbot."""

import base64
import csv
import hashlib
import io
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
PIP_WHEEL = "pip-25.0.1-py3-none-any.whl"
PIP_PROV = "pip-25.0.1-py3-none-any.whl.provenance.json"
PIP_SHA = "c46efd13b6aa8279f33f2864459c8ce587ea6a1a59ee20de055868d8f7688f7f"
PIP_PROV_SHA = "edb42b23b4961b75200dc345ea295fdc26890ff7945d158d40fb97a553e4bedf"
PKG_WHEEL = "packaging-26.4-py3-none-any.whl"
PKG_PROV = "packaging-26.4-py3-none-any.whl.provenance.json"
PKG_SHA = "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2"
PKG_PROV_SHA = "763dd3ea51fdff6f7cff936b9c1093a433ea52d698e36a665a844b716c2cabf6"


def make_tampered_pip_wheel(src_wheel: Path, dst_wheel: Path) -> str:
    """Modify a wheel member and recompute RECORD so inspect_wheel --check-record passes."""
    target_member = "pip/__init__.py"
    record_member = "pip-25.0.1.dist-info/RECORD"
    contents: dict[str, bytes] = {}
    infos = []
    with ZipFile(src_wheel, "r") as zin:
        for info in zin.infolist():
            infos.append(info)
            contents[info.filename] = zin.read(info.filename)

    contents[target_member] = contents[target_member] + b"\n# offline-tamper-control\n"

    rows: list[list[str]] = []
    for info in infos:
        name = info.filename
        if name == record_member:
            rows.append([record_member, "", ""])
            continue
        if info.is_dir():
            continue
        data = contents[name]
        digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode("ascii")
        rows.append([name, f"sha256={digest}", str(len(data))])

    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    contents[record_member] = buf.getvalue().encode("utf-8")

    with ZipFile(dst_wheel, "w", compression=ZIP_DEFLATED) as zout:
        for info in infos:
            zout.writestr(info.filename, contents[info.filename])
    return hashlib.sha256(dst_wheel.read_bytes()).hexdigest()


class WheelProvenanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixtures_env = os.environ.get("PEP740_FIXTURES_DIR")
        if not fixtures_env:
            raise unittest.SkipTest("Set PEP740_FIXTURES_DIR to run PEP 740 wheel provenance tests.")
        cls.fixtures = Path(fixtures_env).resolve()

    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        with ZipFile(BUNDLE) as bundle:
            manifest = json.loads(bundle.read("openbot-import.json"))
            roles = {agent["key"]: agent["files"] for agent in manifest["agents"]}
            self.verifier = self.root / "verify_wheel_provenance.py"
            self.verifier.write_bytes(bundle.read(f"{roles['rea-security-exposure']}/verify_wheel_provenance.py"))
            self.wheel_inspector = self.root / "inspect_wheel.py"
            self.wheel_inspector.write_bytes(bundle.read(f"{roles['rea-static-artifacts']}/inspect_wheel.py"))

    def run_verifier(
        self,
        wheel: Path,
        provenance: Path,
        trusted_root: Path,
        *,
        repo: str = "pypa/pip",
        workflow: str = "release.yml",
        extra: tuple[str, ...] = (),
        isolated: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        cmd = [sys.executable, "-IBS" if isolated else "-IB", str(self.verifier)]
        cmd.extend([
            str(wheel),
            "--provenance", str(provenance),
            "--trusted-root", str(trusted_root),
            "--repo", repo,
            "--workflow", workflow,
            *extra,
        ])
        env = os.environ.copy()
        env["HOME"] = str(self.root / "empty-home")
        env["XDG_DATA_HOME"] = str(self.root / "empty-xdg-data")
        env["XDG_CACHE_HOME"] = str(self.root / "empty-xdg-cache")
        return subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=30)

    def test_pip_and_packaging_positive_and_negative_controls(self):
        trusted_root = self.fixtures / "trusted_root.json"
        trusted_root_sha = hashlib.sha256(trusted_root.read_bytes()).hexdigest()
        pip_whl = self.fixtures / PIP_WHEEL
        pip_prov = self.fixtures / PIP_PROV
        pkg_whl = self.fixtures / PKG_WHEEL
        pkg_prov = self.fixtures / PKG_PROV

        pip_ok = self.run_verifier(
            pip_whl,
            pip_prov,
            trusted_root,
            repo="pypa/pip",
            workflow="release.yml",
            extra=(
                "--repo-id", "1446467",
                "--source-ref", "refs/tags/25.0.1",
                "--source-digest", "bc7c88cb3de9c9af769c51517833ea48bbe70d9a",
                "--wheel-sha256", PIP_SHA,
                "--provenance-sha256", PIP_PROV_SHA,
                "--trusted-root-sha256", trusted_root_sha,
            ),
        )
        self.assertEqual(pip_ok.returncode, 0, pip_ok.stderr)
        report = json.loads(pip_ok.stdout)
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["predicate_type"], "https://docs.pypi.org/attestations/publish/v1")
        self.assertEqual(report["claims"]["source_repository_id"], "1446467")
        self.assertEqual(report["claims"]["source_repository_ref"], "refs/tags/25.0.1")
        self.assertEqual(report["claims"]["runner_environment"], "github-hosted")
        self.assertEqual(report["unsigned_bundle_publisher"]["environment"], "pypi")

        pkg_ok = self.run_verifier(
            pkg_whl,
            pkg_prov,
            trusted_root,
            repo="pypa/packaging",
            workflow="publish.yml",
            extra=(
                "--repo-id", "19837758",
                "--source-ref", "refs/heads/main",
                "--source-digest", "8fb1b46edad14e6fa2f0af581d65d7567f70e3b0",
                "--wheel-sha256", PKG_SHA,
                "--provenance-sha256", PKG_PROV_SHA,
            ),
        )
        self.assertEqual(pkg_ok.returncode, 0, pkg_ok.stderr)
        self.assertEqual(json.loads(pkg_ok.stdout)["status"], "verified")

        pkg_wrong_ref = self.run_verifier(
            pkg_whl,
            pkg_prov,
            trusted_root,
            repo="pypa/packaging",
            workflow="publish.yml",
            extra=("--repo-id", "19837758", "--source-ref", "refs/tags/26.4"),
        )
        self.assertEqual(pkg_wrong_ref.returncode, 0, pkg_wrong_ref.stderr)
        wrong_ref_data = json.loads(pkg_wrong_ref.stdout)
        self.assertEqual(wrong_ref_data["status"], "mismatch")
        self.assertIn("source_ref mismatch", wrong_ref_data["failures"][0])

    def test_tampered_wheel_with_consistent_record_fails_provenance(self):
        trusted_root = self.fixtures / "trusted_root.json"
        pip_whl = self.fixtures / PIP_WHEEL
        pip_prov = self.fixtures / PIP_PROV
        tampered_whl = self.root / PIP_WHEEL
        tampered_sha = make_tampered_pip_wheel(pip_whl, tampered_whl)

        wheel_proc = subprocess.run(
            [
                sys.executable, "-IB", str(self.wheel_inspector), str(tampered_whl),
                "--python", "3.12.0", "--sha256", tampered_sha,
                "--check-record", "--console-script", "pip",
            ],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(wheel_proc.returncode, 0, wheel_proc.stderr)
        wheel_report = json.loads(wheel_proc.stdout)
        self.assertEqual(wheel_report["record"]["status"], "match")
        self.assertEqual(wheel_report["record"]["files_checked"], 437)
        self.assertEqual(wheel_report["console_script"]["status"], "source-present")

        prov_proc = self.run_verifier(
            tampered_whl, pip_prov, trusted_root, extra=("--repo-id", "1446467")
        )
        self.assertEqual(prov_proc.returncode, 0, prov_proc.stderr)
        prov_report = json.loads(prov_proc.stdout)
        self.assertEqual(prov_report["status"], "mismatch")
        self.assertIn("subject sha256 mismatch", prov_report["failures"][0])

        renamed_whl = self.root / f"evil_{PIP_WHEEL}"
        renamed_whl.write_bytes(pip_whl.read_bytes())
        renamed_proc = self.run_verifier(
            renamed_whl, pip_prov, trusted_root, extra=("--repo-id", "1446467")
        )
        self.assertEqual(renamed_proc.returncode, 0, renamed_proc.stderr)
        renamed_report = json.loads(renamed_proc.stdout)
        self.assertEqual(renamed_report["status"], "mismatch")
        self.assertIn("subject name mismatch", renamed_report["failures"][0])

    def test_wrong_policy_wrong_trusted_root_and_missing_or_unsigned_fields(self):
        trusted_root = self.fixtures / "trusted_root.json"
        pip_whl = self.fixtures / PIP_WHEEL
        pip_prov = self.fixtures / PIP_PROV

        for case, kwargs in (
            ("wrong_repo", {"repo": "pypa/other", "workflow": "release.yml"}),
            ("wrong_workflow", {"repo": "pypa/pip", "workflow": "other.yml"}),
            ("wrong_repo_id", {"extra": ("--repo-id", "9999999")}),
            ("wrong_digest", {"extra": ("--source-digest", "0" * 40)}),
        ):
            with self.subTest(case=case):
                proc = self.run_verifier(pip_whl, pip_prov, trusted_root, **kwargs)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(json.loads(proc.stdout)["status"], "mismatch")

        # Wrong TrustedRoot (Sigstore staging instance) must reject verification with mismatch.
        from sigstore.models import ClientTrustConfig

        staging_root = self.root / "staging_trusted_root.json"
        staging_root.write_text(
            ClientTrustConfig.staging(offline=True).trusted_root._inner.to_json(),
            encoding="utf-8",
        )
        wrong_root_proc = self.run_verifier(pip_whl, pip_prov, staging_root)
        self.assertEqual(wrong_root_proc.returncode, 0, wrong_root_proc.stderr)
        self.assertEqual(json.loads(wrong_root_proc.stdout)["status"], "mismatch")

        # Empty-authority TrustedRoot must fail closed with exit code 2.
        empty_root = self.root / "empty_trusted_root.json"
        empty_root.write_text(
            json.dumps({
                "mediaType": "application/vnd.dev.sigstore.trustedroot+json;version=0.1",
                "tlogs": [],
                "ctlogs": [],
                "certificateAuthorities": [],
                "timestampAuthorities": [],
            }),
            encoding="utf-8",
        )
        empty_root_proc = self.run_verifier(pip_whl, pip_prov, empty_root)
        self.assertEqual(empty_root_proc.returncode, 2)
        self.assertEqual(empty_root_proc.stdout, "")
        self.assertIn("Unverified:", empty_root_proc.stderr)

        missing_proc = self.run_verifier(pip_whl, self.root / "missing.provenance.json", trusted_root)
        self.assertEqual(missing_proc.returncode, 0, missing_proc.stderr)
        self.assertEqual(json.loads(missing_proc.stdout)["status"], "unverified")

        empty_prov = self.root / "empty.provenance.json"
        empty_prov.write_text(json.dumps({"version": 1, "attestation_bundles": []}), encoding="utf-8")
        empty_prov_proc = self.run_verifier(pip_whl, empty_prov, trusted_root)
        self.assertEqual(empty_prov_proc.returncode, 0, empty_prov_proc.stderr)
        self.assertEqual(json.loads(empty_prov_proc.stdout)["status"], "unverified")

        # Altering unsigned publisher.environment does not affect cryptographic claims.
        altered_prov_data = json.loads(pip_prov.read_text(encoding="utf-8"))
        altered_prov_data["attestation_bundles"][0]["publisher"]["environment"] = "tampered-unsigned"
        altered_prov = self.root / "altered.provenance.json"
        altered_prov.write_text(json.dumps(altered_prov_data), encoding="utf-8")
        altered_proc = self.run_verifier(
            pip_whl, altered_prov, trusted_root, extra=("--repo-id", "1446467")
        )
        self.assertEqual(altered_proc.returncode, 0, altered_proc.stderr)
        altered_report = json.loads(altered_proc.stdout)
        self.assertEqual(altered_report["status"], "verified")
        self.assertEqual(altered_report["unsigned_bundle_publisher"]["environment"], "tampered-unsigned")

        # Invalid DER certificate bytes inside a schema-valid provenance must fail closed as mismatch.
        bad_cert_data = json.loads(pip_prov.read_text(encoding="utf-8"))
        bad_cert_data["attestation_bundles"][0]["attestations"][0]["verification_material"]["certificate"] = (
            base64.b64encode(b"not-a-der-cert").decode("ascii")
        )
        bad_cert_prov = self.root / "bad-cert.provenance.json"
        bad_cert_prov.write_text(json.dumps(bad_cert_data), encoding="utf-8")
        bad_cert_proc = self.run_verifier(pip_whl, bad_cert_prov, trusted_root)
        self.assertEqual(bad_cert_proc.returncode, 0, bad_cert_proc.stderr)
        self.assertEqual(json.loads(bad_cert_proc.stdout)["status"], "mismatch")

        # Allowing self-hosted runners records the relaxed policy flag cleanly.
        self_hosted_proc = self.run_verifier(
            pip_whl, pip_prov, trusted_root, extra=("--repo-id", "1446467", "--allow-self-hosted")
        )
        self.assertEqual(self_hosted_proc.returncode, 0, self_hosted_proc.stderr)
        self_hosted_report = json.loads(self_hosted_proc.stdout)
        self.assertEqual(self_hosted_report["status"], "verified")
        self.assertFalse(self_hosted_report["policy"]["require_github_hosted"])

    def test_digest_pins_bad_inputs_and_isolated_deps_fail_closed(self):
        trusted_root = self.fixtures / "trusted_root.json"
        pip_whl = self.fixtures / PIP_WHEEL
        pip_prov = self.fixtures / PIP_PROV
        bad_json = self.root / "bad.json"
        bad_json.write_text("{", encoding="utf-8")

        for args in (
            (pip_whl, pip_prov, trusted_root, {"extra": ("--wheel-sha256", "0" * 64)}),
            (pip_whl, pip_prov, trusted_root, {"extra": ("--provenance-sha256", "0" * 64)}),
            (pip_whl, pip_prov, trusted_root, {"extra": ("--trusted-root-sha256", "0" * 64)}),
            (pip_whl, self.root / "missing.provenance.json", trusted_root, {"extra": ("--provenance-sha256", "0" * 64)}),
            (pip_whl, bad_json, trusted_root, {}),
            (pip_whl, pip_prov, bad_json, {}),
            (pip_whl, pip_prov, trusted_root, {"repo": "../bad"}),
            (pip_whl, pip_prov, trusted_root, {"workflow": "../release.yml"}),
            (pip_whl, pip_prov, trusted_root, {"extra": ("--repo-id", "0")}),
            (pip_whl, pip_prov, trusted_root, {"isolated": True}),
        ):
            w, p, r, kw = args
            with self.subTest(kw=kw, p=p.name, r=r.name):
                proc = self.run_verifier(w, p, r, **kw)
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, "")
                self.assertIn("Unverified:", proc.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
