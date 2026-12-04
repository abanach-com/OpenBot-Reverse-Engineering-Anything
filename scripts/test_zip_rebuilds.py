"""Exercise the ZIP tools distributed to https://github.com/nightly-labs/openbot agents."""

import json
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


class RebuildTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        with ZipFile(BUNDLE) as bundle:
            roles = {a["key"]: a["files"] for a in json.loads(bundle.read("openbot-import.json"))["agents"]}
            for role, name in (("rea-commander", "make_release_pair.py"),
                               ("rea-security-exposure", "compare_zip_member.py")):
                (self.root / name).write_bytes(bundle.read(f"{roles[role]}/{name}"))
        self.fixtures = self.root / "builds"
        subprocess.run([sys.executable, "-B", self.root / "make_release_pair.py", "--rebuilds", self.fixtures],
                       check=True, capture_output=True, timeout=10)
        self.base = self.fixtures / "baseline.zip"

    def run_reader(self, candidate, member="config.json"):
        return subprocess.run([sys.executable, "-B", self.root / "compare_zip_member.py", self.base,
                               candidate, "--member", member], capture_output=True, text=True, timeout=10)

    def compare(self, name):
        path = self.fixtures / name
        process = self.run_reader(path)
        self.assertEqual(process.returncode, 0, process.stderr)
        report = json.loads(process.stdout)
        for side, source in (("baseline", self.base), ("candidate", path)):
            self.assertEqual(report[side]["zip_sha256"], sha256(source.read_bytes()).hexdigest())
            with ZipFile(source) as archive:
                payload = archive.read("config.json")
            self.assertEqual(report[side]["member_sha256"], sha256(payload).hexdigest())
        return report

    def test_repeat(self):
        result = self.compare("repeat.zip")
        self.assertTrue(result["same_zip_bytes"])
        self.assertTrue(result["same_member_sha256"])
        self.assertEqual(result["zip_byte_differences"], {"count": 0, "first_zero_based": []})

    def test_date_only(self):
        result = self.compare("date.zip")
        self.assertFalse(result["same_zip_bytes"])
        self.assertTrue(result["same_member_sha256"])
        self.assertEqual(result["zip_byte_differences"], {"count": 2, "first_zero_based": [12, 70]})
        for path, day in ((self.base, 1), (self.fixtures / "date.zip", 2)):
            raw = path.read_bytes()
            self.assertEqual(raw[:4], b"PK\x03\x04")
            self.assertEqual(raw[56:60], b"PK\x01\x02")
            dos_date = (40 << 9) | (1 << 5) | day  # Days in January 2020, DOS year starts at 1980.
            for offset in (12, 70):
                self.assertEqual(int.from_bytes(raw[offset:offset + 2], "little"), dos_date)

    def test_changed_content_with_and_without_date_change(self):
        for name, day in (("content.zip", 1), ("both.zip", 2)):
            with self.subTest(candidate=name):
                result = self.compare(name)
                self.assertFalse(result["same_zip_bytes"])
                self.assertFalse(result["same_member_sha256"])
                self.assertEqual(result["candidate"]["member_size"], result["baseline"]["member_size"])
                self.assertEqual(result["candidate"]["central_date_time"][:3], [2020, 1, day])

    def test_recompression(self):
        result = self.compare("deflated.zip")
        self.assertTrue(result["same_member_sha256"])
        self.assertFalse(result["same_zip_bytes"])
        self.assertEqual(result["baseline"]["compression_method"], 0)
        self.assertEqual(result["candidate"]["compression_method"], 8)
        self.assertIsNone(result["zip_byte_differences"])

    def test_unexamined_member(self):
        path = self.fixtures / "extra.zip"
        path.write_bytes(self.base.read_bytes())
        with ZipFile(path, "a") as archive:
            archive.writestr("other.txt", "another entry")
        result = self.compare(path.name)
        self.assertTrue(result["same_member_sha256"])
        self.assertFalse(result["same_zip_bytes"])
        self.assertEqual(result["candidate"]["entry_count"], 2)

    def test_offset_preview_keeps_total_count(self):
        for path, fill in ((self.base, b"A"), (self.fixtures / "comment.zip", b"B")):
            if path != self.base:
                path.write_bytes(self.base.read_bytes())
            with ZipFile(path, "a") as archive:
                archive.comment = fill * 40
        result = self.compare("comment.zip")
        self.assertTrue(result["same_member_sha256"])
        offsets = result["zip_byte_differences"]
        self.assertEqual(offsets["count"], 40)
        self.assertEqual(len(offsets["first_zero_based"]), 16)

    def test_large_compressed_member_is_unverified(self):
        path = self.fixtures / "large.zip"
        with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("config.json", b"x" * (8 * 1024 * 1024 + 1))
        result = self.run_reader(path)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_ambiguous_missing_or_corrupt_member(self):
        duplicate = self.fixtures / "duplicate.zip"
        duplicate.write_bytes(self.base.read_bytes())
        with ZipFile(duplicate, "a") as archive, self.assertWarns(UserWarning):
            archive.writestr("config.json", "duplicate")
        damaged = self.fixtures / "damaged.zip"
        damaged.write_bytes(self.base.read_bytes().replace(b"revision", b"Revision"))
        for path, member in ((duplicate, "config.json"), (self.base, "missing"), (damaged, "config.json")):
            with self.subTest(candidate=path.name, member=member):
                result = self.run_reader(path, member)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
