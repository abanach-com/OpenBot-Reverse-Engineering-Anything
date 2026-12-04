"""Check the direct-dependency exercise shipped to https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"
SUBJECT = hashlib.sha256(b"Original synthetic Notes release\n").hexdigest()
NOTES = "pkg:generic/notes@1.0.0"
RENDERER = "pkg:generic/renderer@1.0.0"
STORAGE = "pkg:generic/storage@1.0.0"


class DirectDependencyTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.helper = self.root / "compare_components.py"
        with ZipFile(BUNDLE) as bundle:
            agents = json.loads(bundle.read("openbot-import.json"))["agents"]
            workspace = next(agent["files"] for agent in agents if agent["key"] == "rea-component-inventory")
            self.helper.write_bytes(bundle.read(f"{workspace}/{self.helper.name}"))
            self.before, self.after = (
                json.loads(bundle.read(f"{workspace}/notes-graph-{side}.cdx.json"))
                for side in ("baseline", "candidate")
            )

    def call(self, *, source=NOTES, digest=SUBJECT):
        args = [sys.executable, "-B", "-I", "-S", str(self.helper)]
        for side, doc, sha in (("baseline", self.before, SUBJECT), ("candidate", self.after, digest)):
            path = self.root / f"{side}.json"
            path.write_bytes(json.dumps(doc).encode("utf-8"))
            args.extend([str(path), f"--{side}-sha256", sha])
        if source is not None:
            args.extend(["--direct-dependencies", source])
        return subprocess.run(args, capture_output=True, text=True, timeout=10)

    def report(self, **kwargs):
        result = self.call(**kwargs)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_unknown(self, report, reason):
        self.assertEqual(report["direct_dependencies"], {"status": "unknown", "source_purl": NOTES})
        self.assertEqual(report["candidate"]["direct_dependencies"]["unknown"], reason)

    def test_added_direct_edge_to_already_reachable_library(self):
        report = self.report()
        self.assertTrue(all(c["version"] == c["licenses"] == "unchanged" for c in report["components"]))
        self.assertEqual(report["direct_dependencies"], {
            "source_purl": NOTES, "status": "changed", "added": [STORAGE], "removed": [],
        })
        for side, ptr in (("baseline", "/dependencies/0"), ("candidate", "/dependencies/2")):
            evidence = report[side]["direct_dependencies"]
            self.assertEqual(evidence["component_pointer"], "/metadata/component")
            self.assertEqual(evidence["dependency_pointer"], ptr)
            raw = (self.root / f"{side}.json").read_bytes()
            self.assertEqual(report[side]["document_sha256"], hashlib.sha256(raw).hexdigest())
        target = report["candidate"]["direct_dependencies"]["targets"][1]
        self.assertEqual(target, {"purl": STORAGE, "component_pointer": "/components/1", "bom_ref": "new-storage"})
        self.before, self.after = self.after, self.before
        self.assertEqual(self.report()["direct_dependencies"]["removed"], [STORAGE])

    def test_locally_renamed_refs_and_reordered_arrays(self):
        self.after["dependencies"][2]["dependsOn"].remove("new-storage")
        self.after["components"].reverse()
        self.assertEqual(self.report()["direct_dependencies"], {
            "source_purl": NOTES, "status": "unchanged", "added": [], "removed": [],
        })
        self.assertEqual(self.report(source=RENDERER)["direct_dependencies"]["status"], "unchanged")

    def test_missing_graph_and_row_are_unknown(self):
        rows = self.after.pop("dependencies")
        self.assert_unknown(self.report(), "missing or invalid dependencies array")
        self.after["dependencies"] = rows[:2]
        self.assert_unknown(self.report(), "missing or ambiguous dependency row")

    def test_explicit_leaf_and_ref_only_leaf(self):
        row = self.after["dependencies"][2]
        row["dependsOn"] = []
        expected = {"source_purl": NOTES, "status": "changed", "added": [], "removed": [RENDERER]}
        self.assertEqual(self.report()["direct_dependencies"], expected)
        del row["dependsOn"]
        self.assertEqual(self.report()["direct_dependencies"], expected)
        row["provides"] = ["new-renderer"]
        self.assert_unknown(self.report(), "missing or invalid dependsOn list")

    def test_unresolved_target_preserves_local_evidence(self):
        self.after["dependencies"][2]["dependsOn"].append("elsewhere")
        report = self.report()
        self.assert_unknown(report, "unresolved or ambiguous target")
        self.assertEqual(report["candidate"]["direct_dependencies"]["unresolved_refs"], ["elsewhere"])

    def test_ambiguous_source_and_target_identities(self):
        original = deepcopy(self.after)
        self.after["components"][1]["purl"] = NOTES
        self.assert_unknown(self.report(), "missing or ambiguous source PURL")
        self.after = deepcopy(original)
        self.after["services"] = [{"name": "nested-service", "bom-ref": "new-storage"}]
        self.assert_unknown(self.report(), "unresolved or ambiguous target")
        self.after = deepcopy(original)
        self.after["components"][1]["purl"] = RENDERER
        self.assert_unknown(self.report(), "unresolved or ambiguous target")
        self.after = deepcopy(original)
        self.after["dependencies"].append(self.after["dependencies"][2])
        self.assert_unknown(self.report(), "missing or ambiguous dependency row")

    def test_scope_and_release_binding(self):
        default = self.report(source=None)
        self.assertNotIn("direct_dependencies", default)
        self.assertNotIn("direct_dependencies", default["candidate"])
        for kwargs in ({"digest": "0"*64}, {"source": "pkg:generic/notes"}):
            result = self.call(**kwargs)
            self.assertEqual((result.returncode, result.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
