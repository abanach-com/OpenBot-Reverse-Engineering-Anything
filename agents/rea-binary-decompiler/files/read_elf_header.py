"""Verify a supplied ELF's platform header for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import io
import json
from importlib.metadata import version
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", type=Path)
    parser.add_argument("--sha256", required=True, help="release digest provided by the Commander")
    args = parser.parse_args()
    try:
        from elftools.common.exceptions import ELFError
        from elftools.elf.elffile import ELFFile
    except ImportError:
        parser.exit(2, "This optional check requires pyelftools. The tested version is 0.33.\n")
    try:
        with args.artifact.open("rb") as stream:
            header = stream.read(64)
            digest = hashlib.sha256(header)
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != args.sha256.lower():
            parser.exit(2, "Artifact SHA-256 differs from the requested release.\n")
        elf = ELFFile(io.BytesIO(header))
    except (OSError, ELFError, ValueError):
        parser.exit(2, "Cannot read a complete ELF header from the supplied file.\n")
    print(json.dumps({
        "sha256": digest.hexdigest(), "pyelftools_version": version("pyelftools"),
        "bits": elf.elfclass, "byte_order": "little" if elf.little_endian else "big",
        "machine": elf["e_machine"], "object_type": elf["e_type"],
    }, indent=2))


if __name__ == "__main__":
    main()
