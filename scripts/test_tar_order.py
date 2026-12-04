"""Test the GNU tar exercise shipped to agents for https://github.com/nightly-labs/openbot."""

import json
import os
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
NAMES = ["notes/alpha.txt", "notes/zeta note.txt"]


class TarOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        with ZipFile(BUNDLE) as bundle:
            roles = json.loads(bundle.read("openbot-import.json"))["agents"]
            orion = next(role for role in roles if role["key"] == "rea-commander")
            generator = root / "make_release_pair.py"
            generator.write_bytes(bundle.read(f"{orion['files']}/{generator.name}"))
        cls.fixtures = root / "archives"
        subprocess.run(
            [sys.executable, "-IB", generator, "--tar-order", "archives"],
            cwd=root, env=dict(os.environ, TAR_OPTIONS="--exclude=*"), check=True, timeout=30,
            stdout=subprocess.DEVNULL,
        )

    def test_explicit_member_order(self):
        for label, expected in (("baseline", NAMES), ("reversed", NAMES[::-1]), ("sorted", NAMES)):
            with self.subTest(label=label):
                manifest = (self.fixtures / f"{label}.list0").read_bytes()
                self.assertEqual(manifest, b"\0".join(n.encode("ascii") for n in expected) + b"\0")
                with tarfile.open(self.fixtures / f"{label}.tar", "r:") as archive:
                    self.assertEqual(archive.getnames(), expected)

    def test_repeat_and_sorted_list_restore_all_bytes(self):
        baseline = (self.fixtures / "baseline.tar").read_bytes()
        for label in ("repeat", "sorted"):
            self.assertEqual(baseline, (self.fixtures / f"{label}.tar").read_bytes())

    def test_only_the_two_member_records_move(self):
        baseline = (self.fixtures / "baseline.tar").read_bytes()
        reversed_tar = (self.fixtures / "reversed.tar").read_bytes()
        for label in ("baseline", "reversed"):
            with tarfile.open(self.fixtures / f"{label}.tar", "r:") as archive:
                self.assertEqual([m.offset for m in archive], [0, 1024])
                self.assertEqual(archive.extractfile(NAMES[0]).read(), b"alpha\n")
                self.assertEqual(archive.extractfile(NAMES[1]).read(), b"zeta\n")
        self.assertNotEqual(baseline, reversed_tar)
        self.assertEqual(baseline, reversed_tar[1024:2048] + reversed_tar[:1024] + reversed_tar[2048:])

    def test_same_size_content_change(self):
        with tarfile.open(self.fixtures / "content.tar", "r:") as changed:
            self.assertEqual(changed.getnames(), NAMES)
            self.assertEqual(changed.extractfile(NAMES[0]).read(), b"omega\n")
        baseline = (self.fixtures / "baseline.tar").read_bytes()
        content = (self.fixtures / "content.tar").read_bytes()
        self.assertEqual(baseline[:512], content[:512])
        self.assertEqual(baseline[512:518], b"alpha\n")
        self.assertEqual(content[512:518], b"omega\n")
        self.assertEqual(baseline[518:], content[518:])


if __name__ == "__main__":
    unittest.main(verbosity=2)
