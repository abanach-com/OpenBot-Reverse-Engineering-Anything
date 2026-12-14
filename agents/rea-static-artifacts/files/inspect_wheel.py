"""Inspect wheel metadata, RECORD integrity and console script source offline for https://github.com/nightly-labs/openbot."""

import argparse
import ast
import base64
import configparser
import csv
import hashlib
import io
import json
import re
import stat
import zlib
from email.parser import BytesHeaderParser
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from packaging.specifiers import InvalidSpecifier, SpecifierSet
from packaging.utils import InvalidName, InvalidWheelFilename, canonicalize_name, parse_wheel_filename
from packaging.version import InvalidVersion, Version


MAX_WHEEL = 32 * 1024 * 1024
MAX_METADATA = 256 * 1024
MAX_ENTRIES = 2048
MAX_MEMBER = 8 * 1024 * 1024
RECORD_HASHES = {"sha256", "sha384", "sha512"}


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


def read_metadata_file(wheel, member):
    if member.file_size > MAX_METADATA:
        raise ValueError("Metadata file exceeds 256 KiB.")
    with wheel.open(member) as stream:
        data = stream.read(MAX_METADATA + 1)
    if len(data) != member.file_size:
        raise ValueError("Incomplete metadata file.")
    return data


def read_metadata(snapshot, kind="METADATA"):
    with ZipFile(io.BytesIO(snapshot)) as wheel:
        members = [entry for entry in wheel.infolist()
                   if re.fullmatch(rf"[^/\\]+\.dist-info/{kind}", entry.orig_filename)]
        if not members and kind == "WHEEL":
            return None, None
        if len(members) != 1:
            raise ValueError(f"Expected exactly one top-level .dist-info/{kind} member.")
        member = members[0]
        file_type = stat.S_IFMT(member.external_attr >> 16) if member.create_system == 3 else 0
        if (file_type not in (0, stat.S_IFREG) or member.flag_bits & 1
                or member.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
            raise ValueError(f"Unsupported {kind} member type or compression.")
        payload = read_metadata_file(wheel, member)
    message = BytesHeaderParser().parsebytes(payload)
    if message.defects:
        raise ValueError(f"Malformed {kind} header block.")
    return member.filename, message


def check_tags(snapshot, expected_member, filename_tags):
    filename = {str(tag) for tag in filename_tags}
    member, message = read_metadata(snapshot, "WHEEL")
    result = {"member": expected_member, "filename_tags": sorted(filename), "status": "unverified"}
    if member is None:
        return {**result, "reason": "missing-wheel"}
    if member != expected_member:
        raise ValueError("WHEEL and METADATA must share a .dist-info directory.")
    if not re.fullmatch(r"1\.[0-9]+", header(message, "Wheel-Version")):
        return {**result, "reason": "unsupported-wheel-version"}
    fields = message.get_all("Tag", [])
    if not fields:
        return {**result, "reason": "missing-tags"}
    expanded = re.compile(r"[A-Za-z0-9_]+-[A-Za-z0-9_]+-[A-Za-z0-9_]+")
    if not all(expanded.fullmatch(tag) for tag in filename):
        return {**result, "reason": "invalid-filename-tag"}
    declared = set()
    for field in fields:
        tag = str(field).strip(" \t")
        if not expanded.fullmatch(tag):
            return {**result, "reason": "invalid-wheel-tag"}
        declared.add(tag.lower())
    return {**result, "status": "match" if filename == declared else "mismatch",
            "wheel_tags": sorted(declared), "filename_only": sorted(filename - declared),
            "wheel_only": sorted(declared - filename)}


def check_relative_path(name):
    if (len(name) > 1024 or not name.isprintable() or "\\" in name
            or re.match(r"[A-Za-z]:", name)
            or any(part in ("", ".", "..") for part in name.split("/"))):
        raise ValueError("Unsupported wheel member path.")


def wheel_inventory(wheel):
    entries = wheel.infolist()
    if len(entries) > MAX_ENTRIES or sum(e.file_size for e in entries) > MAX_WHEEL:
        raise ValueError("Wheel exceeds the member inspection limits.")
    files = {}
    seen = set()
    for entry in entries:
        name = entry.orig_filename.removesuffix("/")
        check_relative_path(name)
        if entry.orig_filename != entry.filename or name in seen:
            raise ValueError("Ambiguous wheel member name.")
        seen.add(name)
        kind = stat.S_IFMT(entry.external_attr >> 16) if entry.create_system == 3 else 0
        if entry.is_dir():
            if entry.file_size or kind not in (0, stat.S_IFDIR):
                raise ValueError("Unexpected directory entry.")
            continue
        if (kind not in (0, stat.S_IFREG) or entry.file_size > MAX_MEMBER or entry.flag_bits & 1
                or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)):
            raise ValueError("Unsupported file type, compression or size in wheel.")
        files[name] = entry
    return files


def record_rows(wheel, member):
    rows = {}
    data = read_metadata_file(wheel, member)
    try:
        table = csv.reader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
        for row in table:
            if len(row) != 3 or len(rows) >= MAX_ENTRIES:
                raise ValueError("Expected bounded three-column RECORD rows.")
            name, digest, size = row
            check_relative_path(name)
            if name in rows:
                raise ValueError("Duplicate path in RECORD.")
            rows[name] = (digest, size)
    except (UnicodeError, csv.Error):
        raise ValueError("Expected UTF-8 CSV in RECORD.") from None
    return rows


def mismatch(reason, name):
    return {"status": "mismatch", "reason": reason, "path": name}


def check_record(snapshot, record_name):
    with ZipFile(io.BytesIO(snapshot)) as wheel:
        files = wheel_inventory(wheel)
        if record_name not in files:
            raise ValueError("The metadata directory has no RECORD file.")
        rows = record_rows(wheel, files[record_name])
        signatures = {record_name + ".jws", record_name + ".p7s"}
        for reason, paths in (
            ("signature-listed", signatures & rows.keys()),
            ("missing-row", files.keys() - rows.keys() - signatures),
            ("missing-file", rows.keys() - files.keys()),
        ):
            if paths:
                return mismatch(reason, min(paths))
        if rows[record_name] != ("", ""):
            return mismatch("invalid-self-row", record_name)

        for name in sorted(rows.keys() - {record_name}):
            digest, size = rows[name]
            algorithm, _, encoded = digest.partition("=")
            if algorithm not in RECORD_HASHES:
                raise ValueError("Missing or unsupported RECORD hash algorithm.")
            hasher = hashlib.new(algorithm)
            length = (hasher.digest_size * 8 + 5) // 6
            if len(encoded) != length or not re.fullmatch(r"[A-Za-z0-9_-]+", encoded):
                raise ValueError("Expected an unpadded URL-safe Base64 digest.")
            raw_digest = base64.urlsafe_b64decode(encoded + "=" * (-length % 4))
            if base64.urlsafe_b64encode(raw_digest).rstrip(b"=") != encoded.encode("ascii"):
                raise ValueError("Noncanonical RECORD digest.")
            if not re.fullmatch(r"[0-9]+", size):
                raise ValueError("Missing or unsupported RECORD size.")
            with wheel.open(files[name]) as stream:
                data = stream.read(MAX_MEMBER + 1)
            if len(data) != files[name].file_size:
                raise ValueError("Incomplete wheel member.")
            if str(len(data)) != (size.lstrip("0") or "0"):
                return mismatch("size-mismatch", name)
            hasher.update(data)
            if hasher.digest() != raw_digest:
                return mismatch("hash-mismatch", name)
    return {"status": "match", "files_checked": len(rows) - 1,
            "excluded_signatures": sorted(files.keys() & signatures)}


def console_target(value):
    # Legacy extras qualify dependencies. They do not change the module name.
    reference, bracket, extras = value.partition("[")
    if bracket:
        extra = r"[A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?"
        if not re.fullmatch(rf"\s*{extra}(?:\s*,\s*{extra})*\s*\]", extras):
            raise ValueError("Unsupported console script extras.")
    module, _, attribute = reference.partition(":")
    module, attribute = module.strip(), attribute.strip()
    if not all(part.isidentifier() for part in (*module.split("."), *attribute.split("."))):
        raise ValueError("Expected a console script target of the form module:callable.")
    return module, attribute


def check_console_script(snapshot, folder, command):
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", command):
        raise ValueError("Supply a console script name of 1 to 128 letters, digits, dots, dashes or underscores.")
    declaration = f"{folder}.dist-info/entry_points.txt"
    report = {"name": command, "declaration_member": declaration, "status": "undeclared"}
    with ZipFile(io.BytesIO(snapshot)) as wheel:
        files = wheel_inventory(wheel)
        if declaration not in files:
            return report
        data = read_metadata_file(wheel, files[declaration])
    # Each section is its own entry point group, including one named DEFAULT.
    groups = configparser.ConfigParser(delimiters=("=",), interpolation=None, default_section=None)
    groups.optionxform = str
    try:
        groups.read_string(data.decode("utf-8"))
    except (UnicodeError, configparser.Error):
        raise ValueError("Malformed entry_points.txt.") from None
    if not groups.has_option("console_scripts", command):
        return report
    module, attribute = console_target(groups.get("console_scripts", command))
    stem = module.replace(".", "/")
    matches = [
        prefix + stem + suffix
        for prefix in ("", f"{folder}.data/purelib/", f"{folder}.data/platlib/")
        for suffix in (".py", "/__init__.py")
        if prefix + stem + suffix in files
    ]
    if len(matches) > 1:
        raise ValueError("Multiple source members match the console script target.")
    report.update(target=f"{module}:{attribute}", source_member=matches[0] if matches else None,
                  status="source-present" if matches else "no-source-member")
    return report


def declared_parameters(snapshot, member, function):
    """Describe one source declaration without importing the wheel."""
    if not member.endswith(".py") or not function.isidentifier():
        raise ValueError("Supply a .py member and a top-level function name.")
    with ZipFile(io.BytesIO(snapshot)) as wheel:
        entry = wheel_inventory(wheel).get(member)
        if entry is None or entry.file_size > 64 * 1024:
            raise ValueError("Expected a Python source member of at most 64 KiB.")
        with wheel.open(entry) as stream:
            source = stream.read(64 * 1024 + 1)
        if len(source) != entry.file_size:
            raise ValueError("Incomplete Python source member.")
    try:
        module = ast.parse(source)
    except (SyntaxError, ValueError, RecursionError, UnicodeError):
        raise ValueError("Could not parse the selected Python source with this interpreter.") from None
    definitions = [node for node in module.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                   and node.name == function]
    if len(definitions) != 1 or definitions[0].decorator_list:
        raise ValueError("Expected one undecorated top-level function with that name.")
    definition = definitions[0]
    args = definition.args
    return {
        "member": member, "function": function, "line": definition.lineno,
        "positional_only": [param.arg for param in args.posonlyargs],
        "positional_or_keyword": [param.arg for param in args.args],
        "keyword_only": [param.arg for param in args.kwonlyargs],
        "var_positional": args.vararg.arg if args.vararg else None,
        "var_keyword": args.kwarg.arg if args.kwarg else None,
    }


def inspect_wheel(path, python_version, expected_digest, *, verify_record=False, console_script=None,
                  parameters=None, verify_tags=False):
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

    filename_name, filename_version, _, filename_tags = parse_wheel_filename(path.name)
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
    report = {
        "filename": path.name, "wheel_sha256": digest, "metadata_member": member,
        "declared_name": name, "declared_version": version,
        "name_matches": filename_name == directory_name == declared_name,
        "version_matches": filename_version == directory_version == declared_version,
        "requires_python": requirement, "target_python": python_version, "python_result": python_result,
    }
    if verify_tags:
        report["tags"] = check_tags(snapshot, member.removesuffix("METADATA") + "WHEEL", filename_tags)
    if verify_record:
        report["record"] = check_record(snapshot, member.removesuffix("METADATA") + "RECORD")
    if console_script is not None:
        report["console_script"] = check_console_script(snapshot, folder, console_script)
    if parameters is not None:
        report["parameters"] = declared_parameters(snapshot, *parameters)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheel", type=Path)
    parser.add_argument("--python", required=True, help="target interpreter version")
    parser.add_argument("--sha256", help="expected SHA-256 of the supplied wheel")
    parser.add_argument("--check-tags", action="store_true", help="compare filename and WHEEL compatibility tags")
    parser.add_argument("--check-record", action="store_true", help="compare wheel members with RECORD")
    parser.add_argument("--console-script", metavar="NAME", help="locate the declared command's Python source member")
    parser.add_argument("--parameters", nargs=2, metavar=("MEMBER", "FUNCTION"),
                        help="read the declared parameter order of a top-level Python function")
    args = parser.parse_args()
    try:
        report = inspect_wheel(args.wheel, args.python, args.sha256, verify_record=args.check_record,
                               console_script=args.console_script, parameters=args.parameters, verify_tags=args.check_tags)
    except (InvalidWheelFilename, InvalidName, InvalidVersion, InvalidSpecifier):
        parser.exit(2, "Unverified: invalid wheel identity or Python version specifier.\n")
    except (BadZipFile, OSError, RuntimeError, EOFError, zlib.error):
        parser.exit(2, "Unverified: could not read the wheel or its members.\n")
    except ValueError as error:
        parser.exit(2, f"Unverified: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
