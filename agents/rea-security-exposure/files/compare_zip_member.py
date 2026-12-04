"""Compare two local release ZIPs and one selected member for https://github.com/nightly-labs/openbot."""

import argparse
import json
import stat
import zlib
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile


LIMIT = 8 * 1024 * 1024
OFFSET_LIMIT = 16


def inspect(path: Path, member: str):
    if not path.is_file():
        raise ValueError("Expected a regular ZIP file")
    with path.open("rb") as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("ZIP exceeds 8 MiB")

    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        matches = [entry for entry in entries if entry.orig_filename == member]
        if len(matches) != 1:
            raise ValueError("Expected exactly one occurrence of the selected name")
        entry = matches[0]
        if entry.is_dir() or (entry.create_system == 3 and
                              stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG)):
            raise ValueError("Selected member must be a regular file")
        if entry.flag_bits & 1 or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise ValueError("Expected an unencrypted stored or deflated member")
        if entry.file_size > LIMIT:
            raise ValueError("Selected member exceeds 8 MiB")
        with archive.open(entry) as stream:
            payload = stream.read(LIMIT + 1)
        if len(payload) != entry.file_size:
            raise ValueError("Member length differs from its declared size")
        facts = {
            "zip_sha256": sha256(raw).hexdigest(),
            "zip_size": len(raw),
            "entry_count": len(entries),
            "member_sha256": sha256(payload).hexdigest(),
            "member_size": len(payload),
            "central_date_time": entry.date_time,
            "compression_method": entry.compress_type,
        }
    return raw, facts


def offset_summary(left: bytes, right: bytes):
    if len(left) != len(right):
        return None
    count = 0
    first = []
    for offset, (a, b) in enumerate(zip(left, right)):
        if a != b:
            count += 1
            if len(first) < OFFSET_LIMIT:
                first.append(offset)
    return {"count": count, "first_zero_based": first}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--member", required=True, help="exact ZIP member name")
    args = parser.parse_args()
    try:
        base_bytes, baseline = inspect(args.baseline, args.member)
        next_bytes, candidate = inspect(args.candidate, args.member)
    except (OSError, ValueError, BadZipFile, EOFError, RuntimeError, zlib.error):
        parser.exit(2, "Unverified: unable to read the selected member under the documented limits.\n")
    print(json.dumps({
        "member": args.member,
        "baseline": baseline,
        "candidate": candidate,
        "same_zip_bytes": base_bytes == next_bytes,
        "same_member_sha256": baseline["member_sha256"] == candidate["member_sha256"],
        "zip_byte_differences": offset_summary(base_bytes, next_bytes),
    }, indent=2))


if __name__ == "__main__":
    main()
