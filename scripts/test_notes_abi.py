"""Check the Notes ELF exercise shipped for https://github.com/nightly-labs/openbot."""

import os
import re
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

    def test_build_directory_reproducibility(self):
        with ZipFile(BUNDLE) as archive:
            script = archive.read(f"{FIXTURES}/rebuild-paths.sh")
        (self.work / "rebuild-paths.sh").write_bytes(script)
        destination = self.work / "build results"
        report = self.tool("bash", "rebuild-paths.sh", str(destination))
        self.assertEqual(report.stdout.splitlines(), [
            "Same directory, same source: identical",
            "Different directories, same source: different",
            "Mapped directories, same source: identical",
            "Mapped directories, changed source: different",
        ])
        subprocess.run(["sha256sum", "--check", "--status", "SHA256SUMS"], cwd=destination, check=True)

        def data(name):
            return (destination / name).read_bytes()

        self.assertEqual(data("left/notes.c"), data("right/notes.c"))
        self.assertEqual(data("left/repeat.so"), data("left/plain.so"))
        self.assertNotEqual(data("left/plain.so"), data("right/plain.so"))
        self.assertEqual(data("left/plain.text"), data("right/plain.text"))
        build_ids = []
        for directory in ("left", "right"):
            notes = (destination / directory / "plain.notes").read_text()
            build_id = next(line for line in notes.splitlines() if "Build ID:" in line)
            build_ids.append(build_id.split("Build ID:")[1].strip())
        self.assertNotEqual(*build_ids)

        expected_dirs = {
            "left/plain": destination / "left", "right/plain": destination / "right",
            "left/mapped": "/_/notes", "right/mapped": "/_/notes", "control/mapped": "/_/notes",
        }
        for build, expected in expected_dirs.items():
            with self.subTest(build=build):
                dwarf = (destination / f"{build}.dwarf").read_text()
                comp_dirs = [line for line in dwarf.splitlines() if "DW_AT_comp_dir" in line]
                self.assertEqual(len(comp_dirs), 1)
                self.assertTrue(comp_dirs[0].endswith(f": {expected}"), comp_dirs[0])
        for directory in ("left", "right", "control"):
            self.assertEqual(self.read_types(destination / directory / "mapped.so"), (INT, INT))
        self.assertEqual(data("left/mapped.so"), data("right/mapped.so"))
        self.assertNotEqual(data("left/notes.c"), data("control/notes.c"))
        self.assertNotEqual(data("left/mapped.so"), data("control/mapped.so"))
        self.assertNotEqual(data("left/mapped.text"), data("control/mapped.text"))
        self.assertEqual(self.compare(destination / "left/mapped.so", destination / "control/mapped.so").returncode, 0)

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


class NotesCppCallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.work = Path(tmp.name)
        sources = ("baseline/notes.hpp", "candidate/notes.hpp", "client.cpp", "explicit-client.cpp", "notes.cpp")
        with ZipFile(BUNDLE) as archive:
            for name in sources:
                path = cls.work / name
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(archive.read(f"agents/rea-binary-decompiler/files/notes-cpp/{name}"))

    def run_tool(self, *args, check=True):
        return subprocess.run(
            args, cwd=self.work, env={**os.environ, "LC_ALL": "C", "DEBUGINFOD_URLS": ""},
            capture_output=True, text=True, timeout=30, check=check,
        )

    def test_existing_call_and_explicit_argument_control(self):
        old = (self.work / "baseline/notes.hpp").read_bytes()
        new = (self.work / "candidate/notes.hpp").read_bytes()
        self.assertEqual(old.count(b" = 20"), 1)
        self.assertEqual(old.replace(b" = 20", b""), new)
        for header in ("baseline", "candidate"):
            for client in ("client.cpp", "explicit-client.cpp"):
                with self.subTest(header=header, client=client):
                    result = self.run_tool("g++", "-std=c++17", "-I", header, "-fsyntax-only", client, check=False)
                    if header == "candidate" and client == "client.cpp":
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("too few arguments", result.stderr)
                        self.assertIn("candidate/notes.hpp", result.stderr)
                        self.assertIn("notes::page_limit", result.stderr)
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)

    def test_original_object_links_to_both_libraries(self):
        self.run_tool("g++", "-std=c++17", "-I", "baseline", "-c", "client.cpp", "-o", "original.o")
        include = self.work / "include"
        include.mkdir()
        libraries = []
        for version in ("baseline", "candidate"):
            directory = self.work / version
            (include / "notes.hpp").write_bytes((directory / "notes.hpp").read_bytes())
            library = directory / "libnotes.so.1"
            libraries.append(library)
            self.run_tool("g++", "-std=c++17", "-O0", "-g", "-fPIC", "-shared", "-Wl,-soname,libnotes.so.1",
                          "-I", "include", "notes.cpp", "-o", library)
            exports = self.run_tool("nm", "-DC", "--defined-only", library).stdout
            self.assertRegex(exports, r"(?m) T notes::page_limit\(int\)$")
            client = directory / "client"
            self.run_tool("g++", "original.o", library, "-o", client)
            self.assertRegex(self.run_tool("readelf", "-d", client).stdout,
                             r"\(NEEDED\).*Shared library: \[libnotes\.so\.1\]")
        self.assertEqual(libraries[0].read_bytes(), libraries[1].read_bytes())
        self.run_tool("abidiff", "--no-default-suppression", *libraries)


class NotesSymbolVersionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        sources = Path(tmp.name)
        cls.work = sources / "versioned builds"
        with ZipFile(BUNDLE) as archive:
            for name in ("build-versions.sh", "notes.map", "version-client.c", "versioned.c"):
                (sources / name).write_bytes(archive.read(f"{FIXTURES}/{name}"))
        subprocess.run(["bash", sources / "build-versions.sh", cls.work], check=True, timeout=30)
        subprocess.run(["sha256sum", "--check", "--status", "SHA256SUMS"], cwd=cls.work, check=True)

    def test_clients_name_the_provider_and_required_function_version(self):
        for client, version in (("old-client", "NOTES_1.0"), ("new-client", "NOTES_2.0")):
            with self.subTest(client=client):
                symbols = (self.work / f"{client}.dynsym").read_text()
                pattern = rf"FUNC\s+GLOBAL\s+DEFAULT\s+UND\s+notes_lookup@{re.escape(version)} \((\d+)\)$"
                indices = re.findall(pattern, symbols, re.MULTILINE)
                self.assertEqual(len(indices), 1)
                needs = (self.work / f"{client}.versions").read_text()
                self.assertRegex(needs, rf"File: libnotes\.so\.1\s+Cnt: 1\n[^\n]*"
                                        rf"Name: {re.escape(version)}\s+Flags: none\s+Version: {indices[0]}\b")
                self.assertIn("Shared library: [libnotes.so.1]", (self.work / f"{client}.dynamic").read_text())

    def test_libraries_keep_both_nodes_but_change_one_export(self):
        old = "notes_lookup@@NOTES_1.0"
        new = "notes_lookup@@NOTES_2.0"
        for release, selected in (("baseline", {old}), ("candidate", {new}),
                                  ("control", {"notes_lookup@NOTES_1.0", new})):
            with self.subTest(release=release):
                directory = self.work / release
                self.assertIn("Library soname: [libnotes.so.1]", (directory / "libnotes.so.1.dynamic").read_text())
                symbols = (directory / "libnotes.so.1.dynsym").read_text()
                functions = set(re.findall(r"FUNC\s+GLOBAL\s+DEFAULT\s+\d+\s+(notes_\S+)$", symbols, re.MULTILINE))
                self.assertEqual(functions, selected | {"notes_catalog_version@@NOTES_1.0",
                                                        "notes_index_version@@NOTES_2.0"})

    def test_original_clients_with_each_library(self):
        for client, expected in (("old-client", ("17", None, "17")), ("new-client", (None, "27", "27"))):
            for release, value in zip(("baseline", "candidate", "control"), expected):
                with self.subTest(client=client, release=release):
                    result = subprocess.run(
                        [self.work / client], cwd=self.work, text=True, capture_output=True, timeout=10,
                        env={"LC_ALL": "C", "LD_LIBRARY_PATH": str(self.work / release)},
                    )
                    if value is None:
                        required = "NOTES_1.0" if client == "old-client" else "NOTES_2.0"
                        self.assertEqual(result.returncode, 127, result.stderr)
                        self.assertIn(f"undefined symbol: notes_lookup, version {required}", result.stderr)
                        self.assertEqual(result.stdout, "")
                    else:
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(result.stdout, value + "\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
