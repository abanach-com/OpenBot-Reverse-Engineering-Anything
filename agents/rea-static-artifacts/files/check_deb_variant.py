"""Compare a Debian package's declared variant for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path


FIELDS = ("Package", "Version", "Architecture", "Architecture-Variant")
FIELD_NAMES = {field.lower(): field for field in FIELDS}
FIELD_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+:~_-]*")


def read_fields(snapshot):
    result = subprocess.run(
        ["dpkg-deb", "--field", "-", *FIELDS],
        stdin=snapshot, capture_output=True, timeout=30,
    )
    if result.returncode or result.stderr:
        raise ValueError("dpkg-deb could not read the selected fields cleanly")

    fields = {}
    for line in result.stdout.decode("ascii").split("\n"):
        if not line:
            continue
        name, _, value = line.partition(":")
        field = FIELD_NAMES.get(name.lower())
        value = value.strip(" \t")
        if not field or field in fields or not FIELD_VALUE.fullmatch(value):
            raise ValueError("unsupported control field")
        fields[field] = value
    if not all(name in fields for name in FIELDS[:-1]):
        raise ValueError("incomplete package identity")
    fields.setdefault("Architecture-Variant", None)
    return fields


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True, help="approved digest of the local .deb")
    policy = parser.add_mutually_exclusive_group()
    policy.add_argument("--expect", metavar="VARIANT", help="exact value in the release plan")
    policy.add_argument("--expect-absent", action="store_true", help="the plan requires omission")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-fA-F0-9]{64}", args.sha256):
        parser.error("--sha256 needs a 64-digit hexadecimal digest")
    if args.expect is not None and not FIELD_VALUE.fullmatch(args.expect):
        parser.error("--expect needs one architecture variant token")

    has_policy = args.expect_absent or args.expect is not None
    report = {
        "status": "unverified", "sha256": None, "control": None,
        "expected": {"Architecture-Variant": args.expect} if has_policy else None,
    }
    try:
        if not args.archive.is_file():
            raise ValueError("package file unavailable")
        # Give dpkg-deb the same bytes whose digest was checked, even if the input changes.
        with tempfile.TemporaryFile() as snapshot, args.archive.open("rb") as source:
            digest = hashlib.sha256()
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                snapshot.write(chunk)
            report["sha256"] = digest.hexdigest()
            if report["sha256"] != args.sha256.lower():
                raise ValueError("package digest differs from approved digest")
            snapshot.seek(0)
            report["control"] = read_fields(snapshot)
        if has_policy:
            matches = report["control"]["Architecture-Variant"] == args.expect
            report["status"] = "match" if matches else "mismatch"
        else:
            report["reason"] = "release plan does not specify a variant policy"
    except UnicodeError:
        report["reason"] = "unsupported control field encoding"
    except ValueError as error:
        report["reason"] = str(error)
    except (OSError, subprocess.TimeoutExpired):
        report["reason"] = "local file or dpkg-deb unavailable, or inspection did not finish"

    print(json.dumps(report, sort_keys=True))
    return {"match": 0, "mismatch": 1, "unverified": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
