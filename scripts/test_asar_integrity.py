"""Exercise the Electron ASAR integrity tools distributed to https://github.com/nightly-labs/openbot agents."""

import json
import struct
import subprocess
import sys
import unittest
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


def pack_asar(header_obj, payload, *, pickle_pad=0, trailing=b""):
    header_json = json.dumps(header_obj, separators=(",", ":")).encode("utf-8")
    padded_json = len(header_json) + ((4 - (len(header_json) % 4)) % 4)
    header_payload = struct.pack("<I", len(header_json)) + header_json + b"\x00" * (padded_json - len(header_json))
    pickle_hdr = struct.pack("<I", len(header_payload)) + b"\x00" * pickle_pad
    header_pickle = pickle_hdr + header_payload
    size_pickle = struct.pack("<II", 4, len(header_pickle))
    return size_pickle + header_pickle + payload + trailing


class AsarIntegrityTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        with ZipFile(BUNDLE) as bundle:
            manifest = json.loads(bundle.read("openbot-import.json"))
            roles = {agent["key"]: agent["files"] for agent in manifest["agents"]}
            for role, name in (("rea-commander", "make_release_pair.py"),
                               ("rea-web-electron", "inspect_asar.py")):
                (self.root / name).write_bytes(bundle.read(f"{roles[role]}/{name}"))
        self.fixtures = self.root / "notes-asar"
        subprocess.run(
            [sys.executable, "-IB", str(self.root / "make_release_pair.py"), "--asar", str(self.fixtures)],
            check=True, capture_output=True, text=True, timeout=10,
        )

    def run_reader(self, path, expected_sha256=None):
        command = [sys.executable, "-IB", str(self.root / "inspect_asar.py"), str(path)]
        if expected_sha256 is not None:
            command.extend(["--sha256", expected_sha256])
        return subprocess.run(command, capture_output=True, text=True, timeout=10)

    def inspect_ok(self, path):
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        process = self.run_reader(path, digest)
        self.assertEqual(process.returncode, 0, process.stderr)
        report = json.loads(process.stdout)
        self.assertEqual(report["archive_sha256"], digest)
        return raw, report

    def test_generator_is_deterministic_across_runs(self):
        second = self.root / "notes-asar-second"
        result = subprocess.run(
            [sys.executable, "-IB", str(self.root / "make_release_pair.py"), "--asar", str(second)],
            check=True, capture_output=True, text=True, timeout=10,
        )
        names = ("baseline.asar", "drifted.asar", "missing-integrity.asar", "trailing.asar")
        expected_lines = []
        for name in names:
            data = (self.fixtures / name).read_bytes()
            self.assertEqual(data, (second / name).read_bytes())
            expected_lines.append(f"{sha256(data).hexdigest()}  {(second / name).resolve()}")
        self.assertEqual(result.stdout.splitlines(), expected_lines)

    def test_packaged_notes_asar_controls(self):
        base_raw, base = self.inspect_ok(self.fixtures / "baseline.asar")
        self.assertEqual((base["archive_bytes"], base["header_bytes"]), (905, 756))
        self.assertTrue(base["extent_and_size_check_ok"])
        self.assertEqual(base["unaccounted_bytes"], 0)
        self.assertEqual(base["overall_status"], "match")
        for entry in base["entries"]:
            self.assertEqual(entry["status"], "match")
            start, end = entry["range"]
            self.assertEqual(sha256(base_raw[start:end]).hexdigest(), entry["observed_sha256"])

        drift_raw, drift = self.inspect_ok(self.fixtures / "drifted.asar")
        self.assertEqual(len(drift_raw), len(base_raw))
        self.assertTrue(drift["extent_and_size_check_ok"])
        self.assertEqual(drift["unaccounted_bytes"], 0)
        self.assertEqual(drift["overall_status"], "integrity-mismatch")
        self.assertEqual([e["path"] for e in drift["entries"]], ["main.js", "notes.html", "package.json"])
        for entry in drift["entries"]:
            self.assertEqual(entry["status"], "mismatch")
            self.assertFalse(entry["hash_match"])
            self.assertFalse(entry["blocks_match"])

        _, missing = self.inspect_ok(self.fixtures / "missing-integrity.asar")
        self.assertEqual((missing["archive_bytes"], missing["header_bytes"]), (697, 548))
        self.assertTrue(missing["extent_and_size_check_ok"])
        self.assertEqual(missing["overall_status"], "unverified")
        by_path = {e["path"]: e for e in missing["entries"]}
        self.assertEqual(by_path["main.js"]["status"], "unverified")
        self.assertEqual(by_path["main.js"]["reason"], "missing-integrity")
        self.assertEqual(by_path["notes.html"]["status"], "match")
        self.assertEqual(by_path["package.json"]["status"], "match")

        _, trailing = self.inspect_ok(self.fixtures / "trailing.asar")
        self.assertEqual((trailing["archive_bytes"], trailing["expected_archive_bytes"]), (921, 905))
        self.assertFalse(trailing["extent_and_size_check_ok"])
        self.assertEqual(trailing["unaccounted_bytes"], 16)
        self.assertEqual(trailing["overall_status"], "size-accounting-mismatch")
        for entry in trailing["entries"]:
            self.assertEqual(entry["status"], "match")

    def test_digest_mismatch_returns_exit_2(self):
        process = self.run_reader(self.fixtures / "baseline.asar", "0" * 64)
        self.assertEqual(process.returncode, 2)
        self.assertEqual(process.stdout, "")

    def test_multiblock_dedup_empty_unpacked_and_symlink_entries(self):
        app_js = b"0123456789abcdef" * 2 + b"tail1234"
        app_hash = sha256(app_js).hexdigest()
        app_blocks = [sha256(app_js[i:i + 16]).hexdigest() for i in range(0, len(app_js), 16)]
        empty_hash = sha256(b"").hexdigest()

        header = {
            "files": {
                "src": {
                    "files": {
                        "app.js": {
                            "size": len(app_js),
                            "offset": "0",
                            "integrity": {
                                "algorithm": "SHA256",
                                "hash": app_hash,
                                "blockSize": 16,
                                "blocks": app_blocks,
                            },
                        },
                        "dup.js": {
                            "size": len(app_js),
                            "offset": "0",
                            "integrity": {
                                "algorithm": "SHA256",
                                "hash": app_hash,
                                "blockSize": 16,
                                "blocks": app_blocks,
                            },
                        },
                    }
                },
                "empty.txt": {
                    "size": 0,
                    "offset": str(len(app_js)),
                    "integrity": {
                        "algorithm": "SHA256",
                        "hash": empty_hash,
                        "blockSize": 16,
                        "blocks": [empty_hash],
                    },
                },
                "alias.js": {"link": "src/app.js"},
                "native.node": {"size": 128, "unpacked": True},
            }
        }
        valid_path = self.root / "complex.asar"
        valid_path.write_bytes(pack_asar(header, app_js, pickle_pad=4))
        _, report = self.inspect_ok(valid_path)
        self.assertEqual(report["overall_status"], "match")
        self.assertTrue(report["extent_and_size_check_ok"])
        by_path = {e["path"]: e for e in report["entries"]}
        self.assertEqual(by_path["src/app.js"]["block_count"], 3)
        self.assertEqual(by_path["src/dup.js"]["status"], "match")
        self.assertEqual(by_path["empty.txt"]["status"], "match")
        self.assertEqual(by_path["alias.js"]["status"], "skipped-nonpacked")
        self.assertEqual(by_path["native.node"]["status"], "skipped-nonpacked")

        # Tamper only the second block digest while preserving the whole-file hash.
        bad_blocks = list(app_blocks)
        bad_blocks[1] = "f" * 64
        header["files"]["src"]["files"]["app.js"]["integrity"]["blocks"] = bad_blocks
        bad_block_path = self.root / "bad-block.asar"
        bad_block_path.write_bytes(pack_asar(header, app_js))
        _, block_report = self.inspect_ok(bad_block_path)
        self.assertEqual(block_report["overall_status"], "integrity-mismatch")
        app_entry = next(e for e in block_report["entries"] if e["path"] == "src/app.js")
        self.assertTrue(app_entry["hash_match"])
        self.assertFalse(app_entry["blocks_match"])
        self.assertEqual(app_entry["status"], "mismatch")

    def test_overlap_gap_and_out_of_bounds_controls(self):
        data = b"abcdefghij"
        h = sha256(data).hexdigest()
        integ = {"algorithm": "SHA256", "hash": h, "blockSize": 64, "blocks": [h]}

        overlap_path = self.root / "overlap.asar"
        overlap_path.write_bytes(pack_asar({
            "files": {
                "a.txt": {"size": 10, "offset": "0", "integrity": integ},
                "b.txt": {"size": 10, "offset": "4", "integrity": integ},
            }
        }, b"abcdefghijabcd"))
        _, overlap = self.inspect_ok(overlap_path)
        self.assertEqual(overlap["overall_status"], "out-of-bounds")
        self.assertTrue(overlap["overlap_detected"])
        self.assertFalse(overlap["extent_and_size_check_ok"])

        gap_path = self.root / "gap.asar"
        gap_path.write_bytes(pack_asar({
            "files": {
                "a.txt": {"size": 10, "offset": "0", "integrity": integ},
                "b.txt": {"size": 10, "offset": "14", "integrity": integ},
            }
        }, data + b"GAP!" + data))
        _, gap = self.inspect_ok(gap_path)
        self.assertEqual(gap["overall_status"], "size-accounting-mismatch")
        self.assertEqual(gap["interior_gap_bytes"], 4)
        self.assertFalse(gap["extent_and_size_check_ok"])

        oob_path = self.root / "oob.asar"
        oob_path.write_bytes(pack_asar({
            "files": {"a.txt": {"size": 20, "offset": "0", "integrity": integ}}
        }, data))
        _, oob = self.inspect_ok(oob_path)
        self.assertEqual(oob["overall_status"], "out-of-bounds")
        self.assertFalse(oob["extent_and_size_check_ok"])

    def test_malformed_inputs_and_duplicate_keys_fail_closed(self):
        truncated = self.root / "truncated.asar"
        truncated.write_bytes(b"short")
        bad_pickle = self.root / "bad-pickle.asar"
        bad_pickle.write_bytes(struct.pack("<II", 5, 16) + b"\x00" * 16)
        dup_json = self.root / "dup-json.asar"
        dup_raw = b'{"files":{"a.txt":{"size":1,"offset":"0"},"a.txt":{"size":1,"offset":"0"}}}'
        padded = len(dup_raw) + ((4 - (len(dup_raw) % 4)) % 4)
        hp = struct.pack("<II", 4 + padded, len(dup_raw)) + dup_raw + b"\x00" * (padded - len(dup_raw))
        dup_json.write_bytes(struct.pack("<II", 4, len(hp)) + hp + b"x")
        unsafe_name = self.root / "unsafe.asar"
        unsafe_name.write_bytes(pack_asar({"files": {"..": {"size": 1, "offset": "0"}}}, b"x"))

        for bad in (truncated, bad_pickle, dup_json, unsafe_name, self.root / "missing.asar"):
            with self.subTest(path=bad.name):
                res = self.run_reader(bad)
                self.assertEqual(res.returncode, 2)
                self.assertEqual(res.stdout, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
