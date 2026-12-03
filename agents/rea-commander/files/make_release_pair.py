"""Create two synthetic ZIPs for TASK-05 in https://github.com/nightly-labs/openbot."""

import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_STORED, ZipFile, ZipInfo


def write_package(path: Path, members: dict[str, bytes]) -> None:
    with ZipFile(path, "x") as archive:
        for name, content in sorted(members.items()):
            entry = ZipInfo(name, date_time=(2020, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = ZIP_STORED
            archive.writestr(entry, content)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="a new directory for the two ZIP files")
    destination = parser.parse_args().directory
    if destination.exists() or destination.is_symlink():
        parser.exit(2, f"Choose a new directory. Destination already exists: {destination}\n")
    shared = {"license.txt": b"Sample package for release comparison.\n"}
    with TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "pair"
        stage.mkdir()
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
        stage.rename(destination)
    for name in ("baseline.zip", "candidate.zip"):
        output = destination.resolve() / name
        print(f"{sha256(output.read_bytes()).hexdigest()}  {output}")


if __name__ == "__main__":
    main()
