"""Create synthetic ZIP fixtures for TASK-05 in https://github.com/nightly-labs/openbot."""

import argparse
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="a new directory for the example ZIPs")
    parser.add_argument("--rebuilds", action="store_true", help="generate the reproducible-build examples")
    args = parser.parse_args()
    destination = args.directory
    if destination.exists() or destination.is_symlink():
        parser.exit(2, f"Choose a new directory. Destination already exists: {destination}\n")
    with TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "pair"
        stage.mkdir()
        if args.rebuilds:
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
