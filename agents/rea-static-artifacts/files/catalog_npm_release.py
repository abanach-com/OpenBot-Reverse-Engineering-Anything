"""Catalog npm package manifests in one supplied ZIP for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import is_zipfile


def executable(command):
    resolved = shutil.which(command)
    if not resolved:
        raise ValueError(f"Cannot find {command}. Supply an installed executable.")
    return str(Path(resolved).resolve(strict=True))


def catalog(archive, destination, syft, cyclonedx):
    if destination.exists() or destination.is_symlink():
        raise ValueError("Choose a new output directory.")
    syft, cyclonedx = executable(syft), executable(cyclonedx)
    env = dict(os.environ, SYFT_CHECK_FOR_APP_UPDATE="false")
    with TemporaryDirectory(dir=destination.parent) as temp:
        work = Path(temp).resolve()
        stage = work / "report"
        stage.mkdir()
        digest = hashlib.sha256()
        snapshot = work / "release.zip"
        with archive.open("rb") as source, snapshot.open("xb") as target:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
                target.write(block)
        if not is_zipfile(snapshot):
            raise ValueError("Expected a local ZIP archive.")
        report = stage / "components.cdx.json"
        subprocess.run(
            [syft, "scan", "file:release.zip", "--override-default-catalogers", "javascript-package-cataloger",
             "-o", "cyclonedx-json@1.6=report/components.cdx.json", "--quiet"],
            cwd=work, env=env, check=True, capture_output=True, timeout=120,
        )
        if report.stat().st_size > 5 * 1024 * 1024:
            raise ValueError("The generated SBOM exceeds Mira's 5 MiB input limit.")
        subprocess.run(
            [cyclonedx, "validate", "--input-file", str(report), "--input-format", "json",
             "--input-version", "v1_6", "--fail-on-errors"],
            cwd=work, check=True, capture_output=True, timeout=120,
        )
        receipt = {
            "format": "openbot-rea-syft-receipt", "version": 1,
            "release_sha256": digest.hexdigest(),
            "document_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            "cataloger": "javascript-package-cataloger",
        }
        (stage / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("directory", type=Path, help="a new directory for the BOM and its receipt")
    parser.add_argument("--syft", default="syft", help="installed Syft executable")
    parser.add_argument("--cyclonedx", default="cyclonedx", help="installed CycloneDX CLI executable")
    args = parser.parse_args()
    try:
        receipt = catalog(args.archive, args.directory, args.syft, args.cyclonedx)
    except subprocess.CalledProcessError as error:
        parser.exit(2, f"{Path(error.cmd[0]).name} failed with exit code {error.returncode}.\n")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        parser.exit(2, f"Catalog failed: {error}\n")
    print(f"Release SHA-256 {receipt['release_sha256']}\nSBOM SHA-256 {receipt['document_sha256']}")


if __name__ == "__main__":
    main()
