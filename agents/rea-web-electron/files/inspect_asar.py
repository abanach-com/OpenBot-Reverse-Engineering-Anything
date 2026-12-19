"""Inspect Electron ASAR header bounds, byte accounting and entry integrity offline for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
import re
import stat
import struct
from pathlib import Path


MAX_ASAR = 32 * 1024 * 1024
MAX_HEADER = 4 * 1024 * 1024
MAX_ENTRIES = 4096
HEX64 = re.compile(r"[0-9a-f]{64}", re.IGNORECASE)
OFFSET_TEXT = re.compile(r"0|[1-9][0-9]*")


def unique_json_fields(fields):
    result = {}
    for key, value in fields:
        if key in result:
            raise ValueError(f"Duplicate JSON field in ASAR header: {key}")
        result[key] = value
    return result


def reject_json_constant(_value):
    raise ValueError("ASAR header contains a non-JSON numeric constant.")


def validate_segment(name):
    if (
        not isinstance(name, str)
        or not name
        or name in (".", "..")
        or "/" in name
        or "\\" in name
        or "\x00" in name
    ):
        raise ValueError("Unsafe or invalid ASAR path component.")


def iter_files(node, prefix="", count=None):
    if count is None:
        count = [0]
    files = node.get("files")
    if not isinstance(files, dict):
        raise ValueError("ASAR directory entry must contain a files mapping.")
    for name, child in sorted(files.items()):
        validate_segment(name)
        count[0] += 1
        if count[0] > MAX_ENTRIES:
            raise ValueError("ASAR archive exceeds the entry inspection limit.")
        if not isinstance(child, dict):
            raise ValueError("ASAR header entry must be a JSON object.")
        rel = f"{prefix}/{name}" if prefix else name
        if "link" in child:
            if "files" in child or "offset" in child or not isinstance(child["link"], str) or not child["link"]:
                raise ValueError(f"Invalid ASAR link entry: {rel}")
            yield rel, child
        elif "files" in child:
            if "offset" in child:
                raise ValueError(f"Invalid ASAR directory entry: {rel}")
            yield from iter_files(child, rel, count)
        else:
            yield rel, child


def inspect_entry_integrity(slice_bytes, integrity, path_label):
    if integrity is None:
        return {"path": path_label, "kind": "file", "status": "unverified", "reason": "missing-integrity"}
    if not isinstance(integrity, dict):
        raise ValueError(f"ASAR integrity metadata must be an object: {path_label}")
    algorithm = integrity.get("algorithm")
    if algorithm != "SHA256":
        return {"path": path_label, "kind": "file", "status": "unverified", "reason": "unsupported-algorithm"}
    block_size = integrity.get("blockSize")
    declared_hash = integrity.get("hash")
    declared_blocks = integrity.get("blocks")
    if type(block_size) is not int or block_size <= 0:
        raise ValueError(f"Invalid ASAR integrity blockSize: {path_label}")
    if not isinstance(declared_hash, str) or not HEX64.fullmatch(declared_hash):
        raise ValueError(f"Invalid ASAR integrity hash: {path_label}")
    if (
        not isinstance(declared_blocks, list)
        or not declared_blocks
        or not all(isinstance(block, str) and HEX64.fullmatch(block) for block in declared_blocks)
    ):
        raise ValueError(f"Invalid ASAR integrity blocks: {path_label}")

    observed_hash = hashlib.sha256(slice_bytes).hexdigest()
    observed_blocks = [
        hashlib.sha256(slice_bytes[i:i + block_size]).hexdigest()
        for i in range(0, len(slice_bytes), block_size)
    ] or [observed_hash]
    norm_hash = declared_hash.lower()
    norm_blocks = [block.lower() for block in declared_blocks]
    hash_match = observed_hash == norm_hash
    blocks_match = observed_blocks == norm_blocks
    matched = hash_match and blocks_match
    return {
        "path": path_label,
        "kind": "file",
        "status": "match" if matched else "mismatch",
        "declared_sha256": norm_hash,
        "observed_sha256": observed_hash,
        "block_size": block_size,
        "block_count": len(observed_blocks),
        "hash_match": hash_match,
        "blocks_match": blocks_match,
    }


def inspect_asar(path: Path, expected_digest: str | None = None) -> dict:
    try:
        info = path.lstat()
    except OSError as error:
        raise ValueError("Expected a regular local ASAR file.") from error
    reparse_point = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if reparse_point or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ValueError("Expected a regular local ASAR file.")

    with path.open("rb") as source:
        raw = source.read(MAX_ASAR + 1)
    archive_size = len(raw)
    if archive_size > MAX_ASAR:
        raise ValueError("ASAR archive exceeds the 32 MiB inspection limit.")
    digest = hashlib.sha256(raw).hexdigest()
    if expected_digest is not None:
        if not HEX64.fullmatch(expected_digest):
            raise ValueError("Supply a 64-character hexadecimal SHA-256 digest.")
        if digest != expected_digest.lower():
            raise ValueError("Input SHA-256 differs from the expected digest.")

    if archive_size < 16:
        raise ValueError("Truncated ASAR header.")
    size_hdr_size, header_size = struct.unpack_from("<II", raw, 0)
    if size_hdr_size != 4 or header_size < 8 or header_size > MAX_HEADER or header_size % 4 != 0 or 8 + header_size > archive_size:
        raise ValueError("Invalid ASAR size pickle.")

    header_buf = raw[8:8 + header_size]
    header_payload_size = struct.unpack_from("<I", header_buf, 0)[0]
    pickle_header_size = header_size - header_payload_size
    if pickle_header_size < 4 or pickle_header_size % 4 != 0 or pickle_header_size + 4 > header_size:
        raise ValueError("Invalid ASAR header pickle.")
    json_len = struct.unpack_from("<I", header_buf, pickle_header_size)[0]
    if json_len < 2 or pickle_header_size + 4 + json_len > header_size:
        raise ValueError("Invalid ASAR header JSON length.")

    try:
        header_text = header_buf[pickle_header_size + 4:pickle_header_size + 4 + json_len].decode("utf-8")
        header = json.loads(header_text, object_pairs_hook=unique_json_fields, parse_constant=reject_json_constant)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Malformed ASAR header JSON.") from error
    if not isinstance(header, dict) or "files" not in header:
        raise ValueError("ASAR root header must contain a files mapping.")

    data_start = 8 + header_size
    max_end = 0
    extent_ok = True
    spans = []
    entries = []

    for rel, meta in iter_files(header):
        if "link" in meta:
            entries.append({"path": rel, "kind": "symlink", "status": "skipped-nonpacked"})
            continue
        unpacked = meta.get("unpacked", False)
        if type(unpacked) is not bool:
            raise ValueError(f"ASAR unpacked flag must be boolean: {rel}")
        size = meta.get("size")
        if type(size) is not int or size < 0:
            raise ValueError(f"ASAR entry has an invalid size: {rel}")
        if unpacked:
            if "offset" in meta:
                raise ValueError(f"ASAR unpacked entry cannot declare a packed offset: {rel}")
            entries.append({"path": rel, "kind": "unpacked", "size": size, "status": "skipped-nonpacked"})
            continue

        offset_raw = meta.get("offset")
        if not isinstance(offset_raw, str) or not OFFSET_TEXT.fullmatch(offset_raw):
            raise ValueError(f"ASAR packed entry has an invalid offset: {rel}")
        offset = int(offset_raw)
        abs_start = data_start + offset
        abs_end = abs_start + size
        max_end = max(max_end, offset + size)
        if abs_start < data_start or abs_end > archive_size:
            extent_ok = False
            entries.append({
                "path": rel,
                "kind": "file",
                "status": "out-of-bounds",
                "size": size,
                "range": [abs_start, abs_end],
            })
            continue
        if size > 0:
            spans.append((offset, offset + size))
        result = inspect_entry_integrity(raw[abs_start:abs_end], meta.get("integrity"), rel)
        result["size"] = size
        result["range"] = [abs_start, abs_end]
        entries.append(result)

    unique_spans = sorted(set(spans))
    overlap_detected = False
    covered_bytes = 0
    previous_end = 0
    for start, end in unique_spans:
        if start < previous_end:
            overlap_detected = True
            break
        covered_bytes += end - start
        previous_end = end

    expected_archive_size = data_start + max_end
    unaccounted_bytes = archive_size - expected_archive_size
    interior_gap_bytes = 0 if overlap_detected else max_end - covered_bytes
    extent_and_size_ok = extent_ok and (not overlap_detected) and unaccounted_bytes == 0 and interior_gap_bytes == 0

    statuses = {entry["status"] for entry in entries}
    if not extent_ok or overlap_detected:
        overall = "out-of-bounds"
    elif "mismatch" in statuses:
        overall = "integrity-mismatch"
    elif unaccounted_bytes != 0 or interior_gap_bytes != 0:
        overall = "size-accounting-mismatch"
    elif "unverified" in statuses:
        overall = "unverified"
    else:
        overall = "match"

    return {
        "file": path.name,
        "archive_sha256": digest,
        "archive_bytes": archive_size,
        "header_bytes": header_size,
        "data_start": data_start,
        "expected_archive_bytes": expected_archive_size,
        "unaccounted_bytes": unaccounted_bytes,
        "interior_gap_bytes": interior_gap_bytes,
        "overlap_detected": overlap_detected,
        "extent_and_size_check_ok": extent_and_size_ok,
        "overall_status": overall,
        "entries": entries,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("asar", type=Path, help="local ASAR archive to inspect")
    parser.add_argument("--sha256", help="expected SHA-256 of the supplied ASAR archive")
    args = parser.parse_args()
    try:
        report = inspect_asar(args.asar, args.sha256)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Unverified: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
