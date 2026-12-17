"""Compare a GitHub repository ID with the result of a successful gh attestation verify."""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path


def check(report, sha256, expected):
    if not isinstance(report, list):
        raise ValueError("expected an array of verified attestations")
    matches = []
    for index, row in enumerate(report):
        result = row["verificationResult"]
        for subject in result["statement"]["subject"]:
            if subject["digest"].get("sha256") == sha256:
                matches.append((index, result))
                break
    if len(matches) != 1:
        return "unverified", f"{len(matches)} verified statements cover this SHA-256"

    index, result = matches[0]
    observed = result["signature"]["certificate"].get("sourceRepositoryIdentifier")
    locator = f"/{index}/verificationResult/signature/certificate/sourceRepositoryIdentifier"
    if not isinstance(observed, str) or not re.fullmatch(r"[1-9][0-9]*", observed):
        return "unverified", f"missing or invalid repository ID at {locator}"
    if not re.fullmatch(r"[1-9][0-9]*", expected):
        return "unverified", "missing or invalid repository ID in the approved policy"
    return ("match" if observed == expected else "mismatch"), f"{locator} = {observed}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path, help="the file just verified by gh")
    parser.add_argument("--expected-id", default="", help="repository ID from independent release policy")
    args = parser.parse_args()
    digest = hashlib.sha256()
    try:
        with args.artifact.open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        status, detail = check(json.load(sys.stdin), digest.hexdigest(), args.expected_id)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        status, detail = "unverified", "could not read the artifact or the expected gh verification result"
    print(f"{status}: {detail}")
    return {"match": 0, "mismatch": 1, "unverified": 2}[status]


if __name__ == "__main__":
    sys.exit(main())
