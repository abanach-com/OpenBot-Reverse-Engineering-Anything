"""Read wheel identity and Requires-Python offline for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import io
import json
import re
import zlib
from email.parser import BytesHeaderParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import InvalidName, InvalidWheelFilename, canonicalize_name, parse_wheel_filename
from packaging.version import InvalidVersion, Version


MAX_WHEEL = 32 * 1024 * 1024
MAX_METADATA = 256 * 1024


def header(message, name, *, optional=False):
    values = message.get_all(name, [])
    if not values and optional:
        return None
    if len(values) != 1:
        raise ValueError(f"Expected one {name} field.")
    value = re.sub(r"\r?\n[ \t]+", " ", str(values[0])).strip()
    if not value or len(value) > 1024 or not value.isascii() or not value.isprintable():
        raise ValueError(f"Invalid or oversized {name} field.")
    return value


def read_metadata(snapshot):
    with ZipFile(io.BytesIO(snapshot)) as wheel:
        members = [entry for entry in wheel.infolist()
                   if re.fullmatch(r"[^/\\]+\.dist-info/METADATA", entry.orig_filename)]
        if len(members) != 1:
            raise ValueError("Expected exactly one top-level .dist-info/METADATA member.")
        member = members[0]
        if member.file_size > MAX_METADATA or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED):
            raise ValueError("Metadata exceeds the size limit or uses unsupported compression.")
        with wheel.open(member) as stream:
            payload = stream.read(MAX_METADATA + 1)
        if len(payload) != member.file_size:
            raise ValueError("Incomplete or oversized METADATA.")
    message = BytesHeaderParser().parsebytes(payload)
    if message.defects:
        raise ValueError("Malformed METADATA header block.")
    return member.filename, message


def inspect_wheel(path, python_version, expected_digest):
    if not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", python_version):
        raise ValueError("Supply a final Python version such as 3.12.0.")
    target = Version(python_version)
    if not path.is_file():
        raise ValueError("Expected a regular local wheel file.")
    with path.open("rb") as source:
        snapshot = source.read(MAX_WHEEL + 1)
    if len(snapshot) > MAX_WHEEL:
        raise ValueError("Wheel exceeds the 32 MiB inspection limit.")
    digest = hashlib.sha256(snapshot).hexdigest()
    if expected_digest is not None and digest != expected_digest.lower():
        raise ValueError("Input SHA-256 differs from the expected digest.")

    filename_name, filename_version, _, _ = parse_wheel_filename(path.name)
    member, message = read_metadata(snapshot)
    folder = member.removesuffix(".dist-info/METADATA")
    folder_name, separator, folder_version = folder.rpartition("-")
    if not separator:
        raise ValueError("Expected a name and version in the .dist-info directory.")
    if not re.fullmatch(r"[12]\.[0-9]+", header(message, "Metadata-Version")):
        raise ValueError("Unsupported core metadata version.")
    name = header(message, "Name")
    version = header(message, "Version")
    declared_name = canonicalize_name(name, validate=True)
    directory_name = canonicalize_name(folder_name, validate=True)
    declared_version = Version(version)
    directory_version = Version(folder_version)

    requirement = header(message, "Requires-Python", optional=True)
    python_result = "undeclared"
    if requirement is not None:
        specifiers = SpecifierSet(requirement)
        if not specifiers:
            raise ValueError("Empty Requires-Python specifier set.")
        python_result = "allowed" if specifiers.contains(target) else "excluded"
    return {
        "filename": path.name, "wheel_sha256": digest, "metadata_member": member,
        "declared_name": name, "declared_version": version,
        "name_matches": filename_name == directory_name == declared_name,
        "version_matches": filename_version == directory_version == declared_version,
        "requires_python": requirement, "target_python": python_version, "python_result": python_result,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--python", required=True, help="target interpreter version")
    parser.add_argument("--sha256", help="expected SHA-256 of the supplied wheel")
    args = parser.parse_args()
    try:
        report = inspect_wheel(args.wheel, args.python, args.sha256)
    except (InvalidWheelFilename, InvalidName, InvalidVersion, InvalidSpecifier):
        parser.exit(2, "Unverified: invalid wheel identity or Python version specifier.\n")
    except (BadZipFile, OSError, RuntimeError, EOFError, zlib.error):
        parser.exit(2, "Unverified: could not read the wheel or its METADATA.\n")
    except ValueError as error:
        parser.exit(2, f"Unverified: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
