"""Create synthetic release archives for TASK-05 in https://github.com/nightly-labs/openbot."""

import argparse
import json
import os
import shutil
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="a new directory for the generated fixtures")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rebuilds", action="store_true", help="generate the ZIP rebuild examples")
    mode.add_argument("--tar-order", action="store_true", help="generate the GNU tar file-list examples")
    mode.add_argument("--npm-exports", action="store_true", help="generate the npm declaration examples")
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
        elif args.tar_order:
            try:
                write_tar_order_examples(stage.resolve())
            except (OSError, ValueError, subprocess.CalledProcessError) as error:
                parser.exit(2, f"Could not generate TAR fixtures: {error}\n")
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
