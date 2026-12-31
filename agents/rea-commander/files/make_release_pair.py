"""Create synthetic release archives for TASK-05 in https://github.com/nightly-labs/openbot."""

import argparse
import base64
import json
import os
import shutil
import struct
import subprocess
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo


def write_package(
    path: Path, members: dict[str, bytes], *, day: int = 1, method: int = ZIP_STORED
) -> None:
    with ZipFile(path, "x") as archive:
        for name, content in sorted(members.items()):
            entry = ZipInfo(name, date_time=(2020, 1, day, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = method
            archive.writestr(entry, content)


def write_release_pair(stage: Path) -> None:
    shared = {"license.txt": b"Sample package for release comparison.\n"}
    write_package(stage / "baseline.zip", {
        **shared,
        "config.json": b'{"revision":1}\n',
        "legacy.txt": b"Old help.\n",
    })
    write_package(stage / "candidate.zip", {
        **shared,
        "config.json": b'{"revision":2}\n',
        "help.txt": b"Current help.\n",
    })


def write_rebuild_examples(stage: Path) -> None:
    original = {"config.json": b'{"revision":1}\n'}
    revised = {"config.json": b'{"revision":2}\n'}
    write_package(stage / "baseline.zip", original)
    write_package(stage / "repeat.zip", original)
    write_package(stage / "date.zip", original, day=2)
    write_package(stage / "content.zip", revised)
    write_package(stage / "both.zip", revised, day=2)
    write_package(stage / "deflated.zip", original, method=ZIP_DEFLATED)


def write_tar_order_examples(stage: Path) -> None:
    tar = shutil.which("gtar") or shutil.which("tar")
    if not tar:
        raise ValueError("This exercise requires GNU tar.")
    env = dict(os.environ, LC_ALL="C", TZ="UTC")
    env.pop("TAR_OPTIONS", None)
    version = subprocess.check_output([tar, "--version"], env=env, text=True).splitlines()[0]
    if "GNU tar" not in version:
        raise ValueError("Install GNU tar as gtar or tar for this exercise.")
    print(version)

    names = [b"notes/alpha.txt", b"notes/zeta note.txt"]
    reversed_names = list(reversed(names))
    for label, entries in (("baseline", names), ("reversed", reversed_names),
                           ("sorted", sorted(reversed_names))):
        (stage / f"{label}.list0").write_bytes(b"\0".join(entries) + b"\0")

    with TemporaryDirectory() as directory:
        tree = Path(directory)
        (tree / "notes").mkdir()
        alpha = tree / "notes/alpha.txt"
        alpha.write_bytes(b"alpha\n")
        (tree / "notes/zeta note.txt").write_bytes(b"zeta\n")

        def pack(label: str, manifest: str) -> None:
            subprocess.run(
                [tar, "--create", "--format=ustar", "--mtime=@0", "--mode=0644",
                 "--numeric-owner", "--owner=0", "--group=0", "--sort=name",
                 "--file", stage / f"{label}.tar", "--no-recursion", "--null",
                 "--files-from", stage / f"{manifest}.list0"],
                cwd=tree, env=env, check=True,
            )

        pack("baseline", "baseline")
        pack("repeat", "baseline")
        pack("reversed", "reversed")
        pack("sorted", "sorted")
        alpha.write_bytes(b"omega\n")
        pack("content", "baseline")


def write_xz_examples(stage: Path) -> None:
    """Compress the controlled TAR builds with explicit XZ encoder modes."""
    xz = shutil.which("xz")
    if not xz:
        raise ValueError("This exercise requires XZ Utils 5.4 or later.")
    env = dict(os.environ, LC_ALL="C")
    for option in ("XZ_DEFAULTS", "XZ_OPT"):
        env.pop(option, None)
    print(subprocess.check_output([xz, "--version"], env=env, text=True).strip())
    for name, source, threads in (
        ("single", "baseline", "1"),
        ("single-repeat", "repeat", "1"),
        ("parallel", "repeat", "2"),
        ("parallel-one", "baseline", "+1"),
        ("content-parallel", "content", "2"),
    ):
        with (stage / f"{name}.tar.xz").open("xb") as output:
            subprocess.run(
                [xz, "--stdout", "-3", "--check=crc64", "--block-size=8KiB",
                 "--no-adjust", f"--threads={threads}", stage / f"{source}.tar"],
                stdout=output, env=env, check=True, timeout=30,
            )


def write_npm_exports(stage: Path) -> None:
    npm = shutil.which("npm")
    if not npm:
        raise ValueError("This exercise requires npm on PATH.")
    manifest = {
        "name": "notes-export-fixture",
        "version": "1.0.0",
        "license": "MIT",
        "type": "module",
        "files": ["dist"],
        "exports": {".": {
            "import": {"types": "./dist/index.d.mts", "default": "./dist/index.mjs"},
            "require": {"types": "./dist/index.d.cts", "default": "./dist/index.cjs"},
        }},
    }
    with TemporaryDirectory() as directory:
        root = Path(directory)
        source = root / "notes"
        dist = source / "dist"
        dist.mkdir(parents=True)
        (source / "package.json").write_bytes((json.dumps(manifest, indent=2) + "\n").encode())
        (dist / "index.mjs").write_bytes(b"export const title = 'Notes';\n")
        (dist / "index.cjs").write_bytes(b"exports.title = 'Notes';\n")
        for name in ("index.d.mts", "index.d.cts"):
            (dist / name).write_bytes(b"export declare const title: string;\n")

        for label in ("baseline", "candidate"):
            if label == "candidate":
                (dist / "index.d.mts").unlink()
            subprocess.run(
                [npm, "pack", "--offline", "--ignore-scripts", "--quiet",
                 "--pack-destination", stage],
                cwd=source, check=True, timeout=60,
                env=dict(os.environ, npm_config_cache=str(root / "cache"),
                         npm_config_update_notifier="false"),
            )
            (stage / "notes-export-fixture-1.0.0.tgz").rename(stage / f"{label}.tgz")


def write_nuget_examples(stage: Path) -> None:
    manifest = (
        '<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd">'
        '<metadata><id>Demo.Notes</id><version>1.0.0</version><authors>Demo</authors>'
        '<description>Survey notes fixture</description>{readme}</metadata></package>'
    )
    common = {
        "[Content_Types].xml": (
            b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            b'<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            b'<Default Extension="nuspec" ContentType="application/octet-stream"/>'
            b'<Default Extension="md" ContentType="text/markdown"/></Types>'
        ),
        "_rels/.rels": (
            b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            b'<Relationship Id="manifest" Target="/Demo.Notes.nuspec" '
            b'Type="http://schemas.microsoft.com/packaging/2010/07/manifest"/></Relationships>'
        ),
    }
    declaration = "<readme>docs/README.md</readme>"
    for label, path, field in (
        ("baseline", "docs/README.md", declaration),
        ("moved", "README.md", declaration),
        ("undeclared", "docs/README.md", ""),
    ):
        write_package(stage / f"{label}.nupkg", {
            **common, "Demo.Notes.nuspec": manifest.format(readme=field).encode(),
            path: b"# Demo Notes\n",
        })


def write_wheel_api_examples(stage: Path) -> None:
    for version, parameters, offset in (
        ("1.0", "title, limit=10", "0"),
        ("1.1", "title, limit=10, *, offset=0", "offset"),
        ("2.0", "title, offset=0, limit=10", "offset"),
    ):
        info = f"notes_api-{version}.dist-info"
        members = {
            "notes_api.py": f"def notes_window({parameters}):\n    return limit, {offset}\n".encode(),
            f"{info}/METADATA": (f"Metadata-Version: 2.1\nName: notes-api\nVersion: {version}\n"
                                 "Requires-Python: >=3.10\n\n").encode(),
            f"{info}/WHEEL": b"Wheel-Version: 1.0\nGenerator: notes-fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        }
        rows = []
        for name, data in members.items():
            digest = base64.urlsafe_b64encode(sha256(data).digest()).rstrip(b"=").decode("ascii")
            rows.append(f"{name},sha256={digest},{len(data)}\n")
        record = f"{info}/RECORD"
        members[record] = ("".join(rows) + f"{record},,\n").encode()
        write_package(stage / f"notes_api-{version}-py3-none-any.whl", members)


ASAR_BLOCK_SIZE = 4 * 1024 * 1024


def build_asar(
    files: list[tuple[str, bytes]],
    *,
    omit_integrity_for: set[str] | None = None,
    payload_override: bytes | None = None,
    trailing_bytes: bytes = b"",
) -> bytes:
    omit_integrity_for = omit_integrity_for or set()
    root_files: dict[str, dict] = {}
    payload_parts: list[bytes] = []
    offset = 0
    for name, data in files:
        entry: dict = {"size": len(data), "offset": str(offset)}
        if name not in omit_integrity_for:
            digest = sha256(data).hexdigest()
            blocks = [
                sha256(data[i:i + ASAR_BLOCK_SIZE]).hexdigest()
                for i in range(0, len(data), ASAR_BLOCK_SIZE)
            ] or [digest]
            entry["integrity"] = {
                "algorithm": "SHA256",
                "hash": digest,
                "blockSize": ASAR_BLOCK_SIZE,
                "blocks": blocks,
            }
        root_files[name] = entry
        payload_parts.append(data)
        offset += len(data)

    header_json = json.dumps({"files": root_files}, separators=(",", ":")).encode("utf-8")
    padded_len = len(header_json) + ((4 - (len(header_json) % 4)) % 4)
    header_pickle = (
        struct.pack("<II", 4 + padded_len, len(header_json))
        + header_json
        + b"\x00" * (padded_len - len(header_json))
    )
    size_pickle = struct.pack("<II", 4, len(header_pickle))
    payload = payload_override if payload_override is not None else b"".join(payload_parts)
    return size_pickle + header_pickle + payload + trailing_bytes


def write_asar_examples(stage: Path) -> None:
    main_js = b"export const route = '/notes';\n"
    notes_html = b"<!doctype html><title>Notes</title><h1>Notes</h1>\n"
    pkg = b'{"name":"notes-desktop","version":"1.0.0","main":"main.js"}\n'
    files = [("main.js", main_js), ("notes.html", notes_html), ("package.json", pkg)]
    (stage / "baseline.asar").write_bytes(build_asar(files))
    drifted_payload = main_js[:-2] + notes_html + pkg + b"\x00\x00"
    (stage / "drifted.asar").write_bytes(build_asar(files, payload_override=drifted_payload))
    (stage / "missing-integrity.asar").write_bytes(build_asar(files, omit_integrity_for={"main.js"}))
    (stage / "trailing.asar").write_bytes(build_asar(files, trailing_bytes=b"TRAILING_BYTES!\n"))

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="a new directory for the generated fixtures")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rebuilds", action="store_true", help="generate the ZIP rebuild examples")
    mode.add_argument("--tar-order", action="store_true", help="generate the GNU tar file-list examples")
    mode.add_argument("--xz-modes", action="store_true", help="compare XZ encoder modes on the TAR examples")
    mode.add_argument("--npm-exports", action="store_true", help="generate the npm declaration examples")
    mode.add_argument("--nuget-readme", action="store_true", help="generate the NuGet README path examples")
    mode.add_argument("--wheel-api", action="store_true", help="generate the Python argument order examples")
    mode.add_argument("--asar", action="store_true", help="generate the Electron ASAR integrity examples")
    args = parser.parse_args()
    destination = args.directory
    if destination.exists() or destination.is_symlink():
        parser.exit(2, f"Choose a new directory. Destination already exists: {destination}\n")
    with TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "pair"
        stage.mkdir()
        if args.npm_exports:
            try:
                write_npm_exports(stage.resolve())
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                parser.exit(2, f"Could not generate npm fixtures: {error}\n")
        elif args.tar_order or args.xz_modes:
            try:
                write_tar_order_examples(stage.resolve())
                if args.xz_modes:
                    write_xz_examples(stage.resolve())
            except (OSError, ValueError, subprocess.SubprocessError) as error:
                parser.exit(2, f"Could not generate TAR fixtures: {error}\n")
        elif args.nuget_readme:
            write_nuget_examples(stage)
        elif args.wheel_api:
            write_wheel_api_examples(stage)
        elif args.asar:
            write_asar_examples(stage)
        elif args.rebuilds:
            write_rebuild_examples(stage)
        else:
            write_release_pair(stage)
        names = sorted(path.name for path in stage.iterdir())
        stage.rename(destination)
    for name in names:
        output = destination.resolve() / name
        print(f"{sha256(output.read_bytes()).hexdigest()}  {output}")


if __name__ == "__main__":
    main()
