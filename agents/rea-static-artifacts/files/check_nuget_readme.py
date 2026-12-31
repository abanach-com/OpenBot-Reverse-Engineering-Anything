"""Locate a declared README in a local NuGet package for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import io
import json
import re
import stat
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path


MAX_PACKAGE = 16 * 1024 * 1024
MAX_MANIFEST = 256 * 1024
MAX_README = 1024 * 1024
NUSPEC = "http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd"


class Unverified(ValueError):
    """The evidence is outside this reader's supported profile."""


def check_path(path):
    if (not re.fullmatch(r"[A-Za-z0-9._ /\[\]-]+", path)
            or any(part in {"", ".", ".."} or part != part.strip() for part in path.split("/"))):
        raise Unverified("expected a plain relative package path")


def read_member(archive, entry, limit):
    kind = stat.S_IFMT(entry.external_attr >> 16)
    if entry.is_dir() or entry.external_attr & 0x10 or kind not in (0, stat.S_IFREG):
        raise Unverified("expected a regular file")
    if entry.file_size > limit or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
        raise Unverified("member exceeds the size limit or uses unsupported compression")
    with archive.open(entry) as stream:
        data = stream.read(limit + 1)
    if len(data) != entry.file_size:
        raise Unverified("member read did not match its inventory size")
    return data


def declared_readme(data):
    xml = data.decode("utf-8-sig")
    if "<!DOCTYPE" in xml or "\x00" in xml:
        raise Unverified("expected UTF-8 manifest without a document type")
    root = ET.fromstring(xml)
    prefix = f"{{{NUSPEC}}}" if root.tag == f"{{{NUSPEC}}}package" else ""
    if root.tag != prefix + "package":
        raise Unverified("unsupported manifest root or namespace")
    metadata = root.findall("{*}metadata")
    if len(metadata) != 1 or metadata[0].tag != prefix + "metadata":
        raise Unverified("expected a single metadata element in the package namespace")
    fields = metadata[0].findall("{*}readme")
    if not fields:
        return None
    if len(fields) != 1 or fields[0].tag != prefix + "readme" or len(fields[0]) or fields[0].attrib:
        raise Unverified("ambiguous readme declaration")
    path = (fields[0].text or "").strip()
    check_path(path)
    return path


def inspect(archive, report):
    entries = archive.infolist()
    if len(entries) > 4096:
        raise Unverified("package inventory exceeds 4096 entries")
    inventory = {}
    manifests = []
    for entry in entries:
        name = entry.filename.removesuffix("/")
        check_path(name)
        key = name.lower()
        if entry.orig_filename != entry.filename or key in inventory:
            raise Unverified("ambiguous archive member names")
        inventory[key] = entry
        if "/" not in name and name.lower().endswith(".nuspec"):
            manifests.append(entry)
    if len(manifests) != 1:
        raise Unverified("expected one root .nuspec")
    manifest = manifests[0]
    report["manifest"] = manifest.filename
    path = declared_readme(read_member(archive, manifest, MAX_MANIFEST))
    report["declared_path"] = path
    if path is None:
        return "undeclared"
    entry = inventory.get(path.lower())
    if entry is None:
        return "missing-file"
    if entry.filename != path:
        raise Unverified("path spelling differs or the entry is a directory")
    content = read_member(archive, entry, MAX_README)
    report.update(member=entry.filename, size=len(content), member_sha256=hashlib.sha256(content).hexdigest())
    return "present" if content else "empty-file"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True, help="approved local .nupkg digest")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-fA-F]{64}", args.sha256):
        parser.error("--sha256 requires a 64-digit hexadecimal digest")
    report = {"status": "unverified", "sha256": None, "manifest": None, "declared_path": None}
    try:
        if not args.archive.is_file():
            raise Unverified("local package file unavailable")
        with args.archive.open("rb") as source:
            data = source.read(MAX_PACKAGE + 1)
        if len(data) > MAX_PACKAGE:
            raise Unverified("package exceeds 16 MiB")
        report["sha256"] = hashlib.sha256(data).hexdigest()
        if report["sha256"] != args.sha256.lower():
            raise Unverified("package digest differs from approved digest")
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            report["status"] = inspect(archive, report)
    except Unverified as error:
        report["reason"] = str(error)
    except (OSError, ValueError, RuntimeError, EOFError, zipfile.BadZipFile, ET.ParseError, zlib.error):
        report["reason"] = "could not read the inventory, manifest or selected member"
    print(json.dumps(report, sort_keys=True))
    return {"present": 0, "missing-file": 1, "empty-file": 1, "undeclared": 1, "unverified": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())
