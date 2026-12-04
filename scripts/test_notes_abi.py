"""Check the Notes ELF exercise shipped for https://github.com/nightly-labs/openbot."""

import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
FIXTURES = "agents/rea-binary-decompiler/files/notes-abi"
INT = ("int", "32")
DOUBLE = ("double", "64")


class NotesAbiTests(unittest.TestCase):
    @classmethod
    def tool(cls, *args, check=True):
        return subprocess.run(
            args, cwd=cls.work, env={**os.environ, "LC_ALL": "C", "DEBUGINFOD_URLS": ""},
            capture_output=True, text=True, timeout=30, check=check,
        )

    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        flags = ("-O0", "-fPIC", "-shared", "-Wl,-soname,libnotes.so.1")
        with ZipFile(BUNDLE) as archive:
            for name in ("baseline", "body-only", "changed"):
                source = f"{name}.c"
                (cls.work / source).write_bytes(archive.read(f"{FIXTURES}/{source}"))
                cls.tool("cc", "-g", *flags, source, "-o", f"{name}.so")
        for name in ("baseline", "changed"):
            cls.tool("strip", "--strip-debug", "-o", f"{name}-stripped.so", f"{name}.so")

        # Keep debug data for an unrelated export while omitting it for notes_lookup.
        cls.tool("cc", "-g", "-fPIC", "-Dnotes_lookup=notes_other", "-c", "baseline.c", "-o", "other.o")
        cls.tool("cc", "-g0", "-fPIC", "-c", "changed.c", "-o", "changed.o")
        cls.tool("cc", *flags, "other.o", "changed.o", "-o", "partial.so")

    def read_types(self, build, symbol="notes_lookup"):
        result = self.tool("abidw", "--no-corpus-path", "--no-comp-dir-path", "--no-show-locs", build)
        corpus = ElementTree.fromstring(result.stdout)
        self.assertEqual(corpus.get("architecture"), "elf-amd-x86_64")
        self.assertEqual(corpus.get("soname"), "libnotes.so.1")
        self.assertIsNotNone(corpus.find(f"./elf-function-symbols/elf-symbol[@name='{symbol}'][@is-defined='yes']"))
        declarations = corpus.findall(f".//function-decl[@elf-symbol-id='{symbol}']")
        if not declarations:
            return None
        self.assertEqual(len(declarations), 1)
        signature = declarations[0]
        if signature.get("type-id"):  # ABIXML 3.0 stores the function type separately.
            signature = corpus.find(f".//function-type[@id='{signature.attrib['type-id']}']")
            self.assertIsNotNone(signature)
        self.assertEqual(len(signature.findall("parameter")), 1)
        types = []
        for field in ("parameter", "return"):
            ref = signature.find(field)
            self.assertIsNotNone(ref)
            decl = corpus.find(f".//type-decl[@id='{ref.attrib['type-id']}']")
            self.assertIsNotNone(decl)
            types.append((decl.attrib["name"], decl.attrib["size-in-bits"]))
        return tuple(types)

    def compare(self, baseline, candidate):
        return self.tool("abidiff", "--no-default-suppression", baseline, candidate, check=False)

    def test_self(self):
        self.assertEqual(self.read_types("baseline.so"), (INT, INT))
        self.assertEqual(self.compare("baseline.so", "baseline.so").returncode, 0)

    def test_body_change_keeps_signature(self):
        for build in ("baseline.so", "body-only.so"):
            self.assertEqual(self.read_types(build), (INT, INT))
        self.assertEqual(self.compare("baseline.so", "body-only.so").returncode, 0)

    def test_same_export_changes_parameter(self):
        self.assertEqual(self.read_types("baseline.so"), (INT, INT))
        self.assertEqual(self.read_types("changed.so"), (DOUBLE, INT))
        diff = self.compare("baseline.so", "changed.so")
        self.assertIn(diff.returncode, {4, 12}, diff.stderr)
        self.assertIn("notes_lookup", diff.stdout)
        self.assertIn("parameter 1", diff.stdout)
        self.assertIn("from 'int' to 'double'", diff.stdout)

    def test_candidate_lacks_types(self):
        self.assertEqual(self.read_types("baseline.so"), (INT, INT))
        self.assertIsNone(self.read_types("changed-stripped.so"))
        self.assertEqual(self.compare("baseline.so", "changed-stripped.so").returncode, 0)

    def test_both_lack_types(self):
        for build in ("baseline-stripped.so", "changed-stripped.so"):
            self.assertIsNone(self.read_types(build))
        self.assertEqual(self.compare("baseline-stripped.so", "changed-stripped.so").returncode, 0)

    def test_other_typed_export_does_not_cover_selected_export(self):
        self.assertEqual(self.read_types("partial.so", "notes_other"), (INT, INT))
        self.assertIsNone(self.read_types("partial.so"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
