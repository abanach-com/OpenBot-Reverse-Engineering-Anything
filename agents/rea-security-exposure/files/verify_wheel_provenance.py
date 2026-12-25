"""Verify PEP 740 Python wheel provenance attestations offline for https://github.com/nightly-labs/openbot."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import re
import stat
from pathlib import Path
from typing import Any


MAX_WHEEL = 32 * 1024 * 1024
MAX_JSON = 4 * 1024 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}", re.IGNORECASE)
GIT_SHA = re.compile(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", re.IGNORECASE)
REPO_SLUG = re.compile(r"[A-Za-z0-9._-]+/[A-Za-z0-9._-]+")
WORKFLOW_PATH = re.compile(r"[A-Za-z0-9._/-]+\.ya?ml")
REPO_ID = re.compile(r"[1-9][0-9]*")

IN_TOTO_ENVELOPE_TYPE = "application/vnd.in-toto+json"
IN_TOTO_STATEMENT_TYPE = "https://in-toto.io/Statement/v1"
ALLOWED_PREDICATE_TYPES = (
    "https://docs.pypi.org/attestations/publish/v1",
    "https://slsa.dev/provenance/v1",
)

OID_ISSUER_V2 = "1.3.6.1.4.1.57264.1.8"
OID_BUILD_SIGNER_URI = "1.3.6.1.4.1.57264.1.9"
OID_RUNNER_ENVIRONMENT = "1.3.6.1.4.1.57264.1.11"
OID_SOURCE_REPO_URI = "1.3.6.1.4.1.57264.1.12"
OID_SOURCE_REPO_DIGEST = "1.3.6.1.4.1.57264.1.13"
OID_SOURCE_REPO_REF = "1.3.6.1.4.1.57264.1.14"
OID_SOURCE_REPO_ID = "1.3.6.1.4.1.57264.1.15"
OID_BUILD_CONFIG_URI = "1.3.6.1.4.1.57264.1.18"


def _unique_json_fields(fields: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in fields:
        if key in result:
            raise ValueError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_json_constant(_value: str) -> None:
    raise ValueError("Input contains a non-JSON numeric constant.")


def read_bounded_bytes(
    path: Path, max_bytes: int, expected_digest: str | None, label: str
) -> tuple[bytes, str]:
    """Read a regular local file within bounds and verify an optional SHA-256."""
    try:
        info = path.lstat()
    except OSError as error:
        raise ValueError(f"Expected a regular local {label} file.") from error
    reparse_point = getattr(info, "st_file_attributes", 0) & getattr(
        stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0
    )
    if reparse_point or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular local {label} file.")
    with path.open("rb") as stream:
        data = stream.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"{label} exceeds the {max_bytes // (1024 * 1024)} MiB inspection limit.")
    digest = hashlib.sha256(data).hexdigest()
    if expected_digest is not None:
        if not HEX64.fullmatch(expected_digest):
            raise ValueError(f"Supply a 64-character hexadecimal SHA-256 digest for {label}.")
        if digest != expected_digest.lower():
            raise ValueError(f"{label} SHA-256 differs from the expected digest.")
    return data, digest


def parse_strict_json(raw: bytes, label: str) -> Any:
    """Decode UTF-8 JSON without duplicate object keys or nonstandard constants."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"Expected UTF-8 JSON for {label}.") from error
    try:
        return json.loads(
            text,
            object_pairs_hook=_unique_json_fields,
            parse_constant=_reject_json_constant,
        )
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid JSON in {label} at line {error.lineno}, column {error.colno}.") from None


def validate_policy_inputs(
    repo: str,
    workflow: str,
    repo_id: str | None,
    source_ref: str | None,
    source_digest: str | None,
) -> None:
    """Reject malformed repository, workflow, or source policy arguments."""
    owner, sep, name = repo.partition("/")
    if (
        not sep
        or not REPO_SLUG.fullmatch(repo)
        or owner in {".", ".."}
        or name in {".", ".."}
    ):
        raise ValueError("Supply --repo in OWNER/REPO format.")
    parts = workflow.split("/")
    if (
        not WORKFLOW_PATH.fullmatch(workflow)
        or workflow.startswith("/")
        or any(part in {"", ".", ".."} for part in parts)
    ):
        raise ValueError("Supply --workflow as a relative YAML path such as release.yml.")
    if repo_id is not None and not REPO_ID.fullmatch(repo_id):
        raise ValueError("Supply --repo-id as a positive decimal GitHub repository ID.")
    if source_ref is not None and (
        not source_ref
        or len(source_ref) > 512
        or not source_ref.isascii()
        or any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in source_ref)
    ):
        raise ValueError("Supply --source-ref as a printable ASCII git ref without whitespace.")
    if source_digest is not None and not GIT_SHA.fullmatch(source_digest):
        raise ValueError("Supply --source-digest as a 40- or 64-character hexadecimal commit SHA.")


def load_provenance_dependencies():
    """Import optional PEP 740 verification dependencies cleanly."""
    try:
        import pypi_attestations
        import sigstore
        from pypi_attestations import (
            ConversionError,
            Distribution,
            GitHubPublisher,
            Provenance,
        )
        from pydantic import ValidationError as PydanticValidationError
        from sigstore.errors import Error as SigstoreError, VerificationError as SigstoreVerificationError
        from sigstore.models import TrustedRoot
        from sigstore.verify import Verifier
    except ImportError as error:
        raise ValueError(
            "Install pypi-attestations and sigstore locally to verify PEP 740 wheel provenance."
        ) from error
    return {
        "pypi_attestations_version": getattr(pypi_attestations, "__version__", "unknown"),
        "sigstore_version": getattr(sigstore, "__version__", "unknown"),
        "ConversionError": ConversionError,
        "Distribution": Distribution,
        "GitHubPublisher": GitHubPublisher,
        "Provenance": Provenance,
        "PydanticValidationError": PydanticValidationError,
        "SigstoreError": SigstoreError,
        "SigstoreVerificationError": SigstoreVerificationError,
        "TrustedRoot": TrustedRoot,
        "Verifier": Verifier,
    }


def _evaluate_certificate_claims(
    claims: dict[str, str],
    *,
    expected_repo_id: str | None,
    expected_source_ref: str | None,
    expected_source_digest: str | None,
    require_github_hosted: bool,
) -> tuple[list[str], list[str]]:
    mismatches: list[str] = []
    unverified: list[str] = []

    obs_repo_id = claims.get(OID_SOURCE_REPO_ID)
    obs_ref = claims.get(OID_SOURCE_REPO_REF)
    obs_digest = claims.get(OID_SOURCE_REPO_DIGEST)
    obs_runner = claims.get(OID_RUNNER_ENVIRONMENT)

    if expected_repo_id is not None:
        if not isinstance(obs_repo_id, str) or not REPO_ID.fullmatch(obs_repo_id):
            unverified.append(f"missing or invalid {OID_SOURCE_REPO_ID} in certificate")
        elif obs_repo_id != expected_repo_id:
            mismatches.append(f"repo_id mismatch: {obs_repo_id} != {expected_repo_id}")

    if require_github_hosted:
        if obs_runner is None:
            unverified.append(f"missing {OID_RUNNER_ENVIRONMENT} in certificate")
        elif obs_runner != "github-hosted":
            mismatches.append(f"runner_environment mismatch: {obs_runner!r} != 'github-hosted'")

    if expected_source_ref is not None:
        if obs_ref is None:
            unverified.append(f"missing {OID_SOURCE_REPO_REF} in certificate")
        elif obs_ref != expected_source_ref:
            mismatches.append(f"source_ref mismatch: {obs_ref!r} != {expected_source_ref!r}")

    if expected_source_digest is not None:
        if obs_digest is None:
            unverified.append(f"missing {OID_SOURCE_REPO_DIGEST} in certificate")
        elif obs_digest.lower() != expected_source_digest.lower():
            mismatches.append(f"source_digest mismatch: {obs_digest!r} != {expected_source_digest!r}")

    return mismatches, unverified


def verify_wheel_provenance(
    wheel_path: Path,
    provenance_path: Path,
    trusted_root_path: Path,
    *,
    expected_repo: str,
    expected_workflow: str,
    expected_repo_id: str | None = None,
    expected_source_ref: str | None = None,
    expected_source_digest: str | None = None,
    require_github_hosted: bool = True,
    wheel_sha256: str | None = None,
    provenance_sha256: str | None = None,
    trusted_root_sha256: str | None = None,
) -> dict[str, Any]:
    """Verify a wheel's PEP 740 provenance offline against an explicit trusted root and policy."""
    validate_policy_inputs(
        expected_repo,
        expected_workflow,
        expected_repo_id,
        expected_source_ref,
        expected_source_digest,
    )
    deps = load_provenance_dependencies()

    if not wheel_path.name.endswith(".whl"):
        raise ValueError("Expected a .whl filename for Python wheel provenance verification.")
    _, wheel_digest = read_bounded_bytes(wheel_path, MAX_WHEEL, wheel_sha256, "wheel")
    try:
        dist = deps["Distribution"](name=wheel_path.name, digest=wheel_digest)
    except (ValueError, deps["PydanticValidationError"]) as error:
        raise ValueError("Invalid wheel filename.") from error

    root_raw, root_digest = read_bounded_bytes(
        trusted_root_path, MAX_JSON, trusted_root_sha256, "trusted root"
    )
    parse_strict_json(root_raw, "trusted root")
    try:
        trusted_root = deps["TrustedRoot"].from_file(str(trusted_root_path))
        verifier = deps["Verifier"](trusted_root=trusted_root)
    except (OSError, ValueError, deps["SigstoreError"], deps["PydanticValidationError"]) as error:
        raise ValueError(f"Invalid Sigstore trusted root: {error}") from error

    base_report: dict[str, Any] = {
        "tool_versions": {
            "python": platform.python_version(),
            "pypi_attestations": deps["pypi_attestations_version"],
            "sigstore": deps["sigstore_version"],
        },
        "wheel": {"filename": dist.name, "sha256": dist.digest},
        "provenance_sha256": None,
        "trusted_root_sha256": root_digest,
        "policy": {
            "repository": expected_repo,
            "workflow": expected_workflow,
            "repository_id": expected_repo_id,
            "source_ref": expected_source_ref,
            "source_digest": expected_source_digest.lower() if expected_source_digest else None,
            "require_github_hosted": require_github_hosted,
        },
    }

    try:
        provenance_path.lstat()
    except FileNotFoundError:
        if provenance_sha256 is not None:
            raise ValueError("Provenance file is missing while --provenance-sha256 was supplied.") from None
        return {
            **base_report,
            "status": "unverified",
            "reason": f"missing provenance: {provenance_path.name}",
        }
    except OSError as error:
        raise ValueError("Expected a regular local provenance file.") from error

    prov_raw, prov_digest = read_bounded_bytes(
        provenance_path, MAX_JSON, provenance_sha256, "provenance"
    )
    base_report["provenance_sha256"] = prov_digest
    prov_json = parse_strict_json(prov_raw, "provenance")
    try:
        prov_doc = deps["Provenance"].model_validate(prov_json)
    except (ValueError, deps["PydanticValidationError"]) as error:
        raise ValueError("Invalid PEP 740 provenance JSON document.") from error

    attestations_present = any(bundle.attestations for bundle in prov_doc.attestation_bundles)
    if not attestations_present:
        return {**base_report, "status": "unverified", "reason": "no attestations in provenance"}

    policy = deps["GitHubPublisher"](
        repository=expected_repo, workflow=expected_workflow
    )._as_policy()

    mismatch_failures: list[str] = []
    unverified_reasons: list[str] = []

    for b_idx, bundle_entry in enumerate(prov_doc.attestation_bundles):
        for a_idx, att in enumerate(bundle_entry.attestations):
            prefix = f"bundle[{b_idx}].attestations[{a_idx}]"
            try:
                bundle = att.to_bundle()
                envelope_type, payload = verifier.verify_dsse(bundle, policy)
            except (deps["ConversionError"], deps["SigstoreError"]) as error:
                mismatch_failures.append(f"{prefix}: {error}")
                continue

            if envelope_type != IN_TOTO_ENVELOPE_TYPE:
                mismatch_failures.append(f"{prefix}: unexpected DSSE type {envelope_type!r}")
                continue

            try:
                stmt = parse_strict_json(payload, f"{prefix} statement")
            except ValueError as error:
                mismatch_failures.append(f"{prefix}: {error}")
                continue

            if not isinstance(stmt, dict) or stmt.get("_type") != IN_TOTO_STATEMENT_TYPE:
                mismatch_failures.append(f"{prefix}: unexpected in-toto statement type")
                continue

            predicate_type = stmt.get("predicateType")
            if predicate_type not in ALLOWED_PREDICATE_TYPES:
                mismatch_failures.append(f"{prefix}: unsupported predicateType {predicate_type!r}")
                continue

            subjects = stmt.get("subject")
            if not isinstance(subjects, list) or len(subjects) != 1 or not isinstance(subjects[0], dict):
                count = len(subjects) if isinstance(subjects, list) else "invalid"
                mismatch_failures.append(f"{prefix}: expected 1 subject, got {count}")
                continue

            subj = subjects[0]
            subj_name = subj.get("name")
            subj_digest = subj.get("digest")
            subj_sha = subj_digest.get("sha256") if isinstance(subj_digest, dict) else None
            if subj_name != dist.name:
                mismatch_failures.append(f"subject name mismatch: {subj_name!r} != {dist.name!r}")
                continue
            if subj_sha != dist.digest:
                mismatch_failures.append(f"subject sha256 mismatch: {subj_sha} != {dist.digest}")
                continue

            claims = att.certificate_claims
            att_mismatches, att_unverified = _evaluate_certificate_claims(
                claims,
                expected_repo_id=expected_repo_id,
                expected_source_ref=expected_source_ref,
                expected_source_digest=expected_source_digest,
                require_github_hosted=require_github_hosted,
            )
            if att_mismatches:
                mismatch_failures.extend(att_mismatches)
                continue
            if att_unverified:
                unverified_reasons.extend(att_unverified)
                continue

            return {
                **base_report,
                "status": "verified",
                "matched_bundle_index": b_idx,
                "matched_attestation_index": a_idx,
                "predicate_type": predicate_type,
                "envelope_type": envelope_type,
                "claims": {
                    "issuer": claims.get(OID_ISSUER_V2),
                    "build_signer_uri": claims.get(OID_BUILD_SIGNER_URI),
                    "build_config_uri": claims.get(OID_BUILD_CONFIG_URI),
                    "runner_environment": claims.get(OID_RUNNER_ENVIRONMENT),
                    "source_repository_uri": claims.get(OID_SOURCE_REPO_URI),
                    "source_repository_id": claims.get(OID_SOURCE_REPO_ID),
                    "source_repository_ref": claims.get(OID_SOURCE_REPO_REF),
                    "source_repository_digest": claims.get(OID_SOURCE_REPO_DIGEST),
                },
                "unsigned_bundle_publisher": bundle_entry.publisher.model_dump(),
            }

    if mismatch_failures:
        result = {
            **base_report,
            "status": "mismatch",
            "failures": mismatch_failures,
        }
        if unverified_reasons:
            result["unverified_reasons"] = unverified_reasons
        return result

    return {
        **base_report,
        "status": "unverified",
        "reason": "; ".join(unverified_reasons) if unverified_reasons else "no matching attestation",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path, help="local Python wheel (.whl) file")
    parser.add_argument("--provenance", required=True, type=Path, help="PEP 740 provenance JSON file")
    parser.add_argument("--trusted-root", required=True, type=Path, help="explicit Sigstore TrustedRoot JSON file")
    parser.add_argument("--repo", required=True, help="expected GitHub repository slug (OWNER/REPO)")
    parser.add_argument("--workflow", required=True, help="expected GitHub Actions workflow path (e.g. release.yml)")
    parser.add_argument("--repo-id", help="expected positive decimal GitHub repository ID")
    parser.add_argument("--source-ref", help="expected source git ref (e.g. refs/tags/25.0.1)")
    parser.add_argument("--source-digest", help="expected source git commit SHA")
    parser.add_argument(
        "--allow-self-hosted",
        action="store_true",
        help="do not require runner_environment == 'github-hosted' in the Fulcio certificate",
    )
    parser.add_argument("--wheel-sha256", help="expected SHA-256 of the wheel file")
    parser.add_argument("--provenance-sha256", help="expected SHA-256 of the provenance file")
    parser.add_argument("--trusted-root-sha256", help="expected SHA-256 of the trusted root file")
    args = parser.parse_args()

    try:
        report = verify_wheel_provenance(
            args.wheel,
            args.provenance,
            args.trusted_root,
            expected_repo=args.repo,
            expected_workflow=args.workflow,
            expected_repo_id=args.repo_id,
            expected_source_ref=args.source_ref,
            expected_source_digest=args.source_digest,
            require_github_hosted=not args.allow_self_hosted,
            wheel_sha256=args.wheel_sha256,
            provenance_sha256=args.provenance_sha256,
            trusted_root_sha256=args.trusted_root_sha256,
        )
    except ValueError as error:
        parser.exit(2, f"Unverified: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
