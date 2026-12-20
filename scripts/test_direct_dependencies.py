"""Check the packaged CycloneDX selected-component exercises for https://github.com/nightly-labs/openbot."""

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


class SelectedComponentTests(unittest.TestCase):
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
            self.edge_fixture = json.loads(bundle.read(f"{workspace}/notes-local-edge.cdx.json"))

    def local_edge(self, source="renderer:main", target="renderer:copy", *, digest=SUBJECT):
        path = self.root / "local-edge.json"
        path.write_text(json.dumps(self.edge_fixture), encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-IBS", self.helper, "--local-edge", path, source, target,
             "--release-sha256", digest], capture_output=True, text=True, timeout=10,
        )

    def edge_report(self, *args):
        result = self.local_edge(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["release_sha256"], SUBJECT)
        self.assertEqual(report["document_sha256"], hashlib.sha256((self.root / "local-edge.json").read_bytes()).hexdigest())
        return report["local_edge"]

    def test_exact_instance_with_shared_purl(self):
        edge = self.edge_report()
        self.assertEqual(edge["status"], "present")
        self.assertEqual(edge["source_pointer"], "/components/0")
        self.assertEqual(edge["target_pointer"], "/components/1")
        self.assertEqual(edge["targets"], [{
            "bom_ref": "renderer:copy", "component_pointer": "/components/1",
            "edge_pointer": "/dependencies/1/dependsOn/0",
            "licenses": [{"id": "Apache-2.0", "acknowledgement": None}],
        }])
        self.assertEqual(self.edge_report("old-notes", "renderer:main")["source_pointer"], "/metadata/component")
        del self.edge_fixture["components"][1]["licenses"]
        result = self.edge_report()
        self.assertEqual(result["status"], "present")
        self.assertIsNone(result["targets"][0]["licenses"])

    def test_local_edge_tracks_renamed_and_reordered_instances(self):
        self.edge_fixture = json.loads(json.dumps(self.edge_fixture).replace("renderer:main", "new-source")
                                                                   .replace("renderer:copy", "new-target"))
        self.edge_fixture["components"].reverse()
        self.edge_fixture["dependencies"].reverse()
        edge = self.edge_report("new-source", "new-target")
        self.assertEqual(edge["status"], "present")
        self.assertEqual(edge["targets"][0]["component_pointer"], "/components/0")
        self.assertEqual(edge["targets"][0]["licenses"][0]["id"], "Apache-2.0")
        self.assertEqual(self.edge_report()["status"], "unknown")

    def test_absence_uses_the_actual_target_license(self):
        row = self.edge_fixture["dependencies"][1]
        row["dependsOn"] = ["renderer:main"]
        edge = self.edge_report()
        self.assertEqual(edge["status"], "absent")
        self.assertEqual(edge["targets"][0]["licenses"][0]["id"], "MIT")
        for empty in ({"ref": "renderer:main"}, {"ref": "renderer:main", "dependsOn": []}):
            self.edge_fixture["dependencies"][1] = empty
            self.assertEqual(self.edge_report()["status"], "absent")

    def test_incomplete_or_ambiguous_local_evidence(self):
        original = deepcopy(self.edge_fixture)
        rows = original["dependencies"]
        changes = [
            {"dependencies": rows + [rows[1]]}, {"dependencies": []},
            {"dependencies": [{"ref": "renderer:main", "dependsOn": ["renderer:copy", "missing"]}]},
            {"dependencies": [{"ref": "renderer:main", "dependsOn": ["renderer:copy"] * 2}]},
            {"dependencies": [{"ref": "renderer:main", "provides": ["renderer:copy"]}]},
            {"services": [{"name": "other", "bom-ref": "renderer:copy"}]},
            {"components": [*original["components"], original["components"][0]]},
        ]
        for change in changes:
            with self.subTest(change=change):
                self.edge_fixture = {**original, **change}
                self.assertEqual(self.edge_report()["status"], "unknown")

    def test_wrong_local_edge_release_binding(self):
        result = self.local_edge(digest="0" * 64)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def call(self, *, source=NOTES, digest=SUBJECT, baseline_digest=SUBJECT, license_source=None, hash_source=None):
        args = [sys.executable, "-B", "-I", "-S", str(self.helper)]
        for side, doc, sha in (("baseline", self.before, baseline_digest), ("candidate", self.after, digest)):
            path = self.root / f"{side}.json"
            path.write_bytes(json.dumps(doc).encode("utf-8"))
            args.extend([str(path), f"--{side}-sha256", sha])
        if source is not None:
            args.extend(["--direct-dependencies", source])
        if license_source is not None:
            args.extend(["--license-evidence", license_source])
        if hash_source is not None:
            args.extend(["--component-sha256", hash_source])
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

    def test_added_and_removed_license_evidence(self):
        report = self.report(license_source=RENDERER)
        renderer = next(row for row in report["components"] if row["name"] == "renderer")
        self.assertEqual(renderer["licenses"], "unchanged")
        self.assertEqual(report["direct_dependencies"]["source_purl"], NOTES)
        self.assertEqual(report["license_evidence"], {
            "source_purl": RENDERER, "status": "changed", "added": ["Apache-2.0"], "removed": [],
        })
        evidence = report["candidate"]["license_evidence"]
        self.assertEqual(evidence["component_pointer"], "/components/0")
        self.assertEqual(evidence["observed_ids"]["Apache-2.0"], ["/components/0/evidence/licenses/2"])
        self.before, self.after = self.after, self.before
        self.assertEqual(self.report(license_source=RENDERER)["license_evidence"]["removed"], ["Apache-2.0"])

    def test_license_evidence_uses_ids_and_retains_each_pointer(self):
        rows = self.after["components"][0]["evidence"]["licenses"]
        rows.pop()  # Remaining IDs are reordered relative to the baseline.
        rows.append(deepcopy(rows[0]))
        self.after["components"].reverse()
        self.after["components"][1].pop("bom-ref")
        report = self.report(source=None, license_source=RENDERER)
        self.assertEqual(report["license_evidence"]["status"], "unchanged")
        self.assertEqual(report["candidate"]["license_evidence"]["observed_ids"]["BSD-3-Clause"],
                         ["/components/1/evidence/licenses/0", "/components/1/evidence/licenses/2"])

    def test_missing_empty_or_unsupported_observations_leave_unknown(self):
        component = self.after["components"][0]
        for container in (None, {}, {"licenses": []}, {"licenses": "MIT"},
                          {"licenses": [{"license": {"id": "MIT"}}, {"license": {"name": "Custom"}}]},
                          {"licenses": [{"expression": "MIT OR BSD-3-Clause"}]}):
            with self.subTest(container=container):
                component.pop("evidence", None)
                if container is not None:
                    component["evidence"] = container
                report = self.report(source=None, license_source=RENDERER)
                self.assertEqual(report["license_evidence"], {"source_purl": RENDERER, "status": "unknown"})
                self.assertIn("unknown", report["candidate"]["license_evidence"])

    def test_license_evidence_requires_a_unique_versioned_component(self):
        for other_purl in (RENDERER, NOTES):
            with self.subTest(other_purl=other_purl):
                self.after["components"][0]["purl"] = other_purl
                self.after["components"][1]["purl"] = other_purl
                report = self.report(source=None, license_source=RENDERER)
                self.assertEqual(report["license_evidence"], {"source_purl": RENDERER, "status": "unknown"})
        for kwargs in ({"license_source": "pkg:generic/renderer"}, {"license_source": RENDERER, "digest": "0"*64}):
            run = self.call(source=None, **kwargs)
            self.assertEqual((run.returncode, run.stdout), (2, ""))

    def test_root_component_observations(self):
        for doc in (self.before, self.after):
            doc["metadata"]["component"]["evidence"] = doc["components"][0]["evidence"]
        report = self.report(source=None, license_source=NOTES)
        self.assertEqual(report["license_evidence"]["added"], ["Apache-2.0"])
        self.assertEqual(report["baseline"]["license_evidence"]["component_pointer"], "/metadata/component")

    def test_packaged_component_hashes_match_generated_zip_members(self):
        generator = self.root / "make_release_pair.py"
        with ZipFile(BUNDLE) as bundle:
            generator.write_bytes(bundle.read("agents/rea-commander/files/make_release_pair.py"))
            prefix = "agents/rea-component-inventory/files/notes-hash-"
            self.before, self.after = (json.loads(bundle.read(prefix + side + ".cdx.json"))
                                       for side in ("baseline", "candidate"))
        archives = self.root / "archives"
        subprocess.run([sys.executable, "-IB", generator, archives], capture_output=True, check=True, timeout=10)
        hashes = {}
        for side in ("baseline", "candidate"):
            path = archives / f"{side}.zip"
            with ZipFile(path) as archive:
                hashes[side] = hashlib.sha256(archive.read("config.json")).hexdigest()
        report = self.report(source=None, hash_source="pkg:generic/sample-config@1.0",
                             baseline_digest=hashlib.sha256((archives / "baseline.zip").read_bytes()).hexdigest(),
                             digest=hashlib.sha256((archives / "candidate.zip").read_bytes()).hexdigest())
        self.assertNotEqual(hashes["baseline"], hashes["candidate"])
        self.assertEqual(report["component_sha256"]["status"], "changed")
        row, = report["components"]
        self.assertEqual((row["version"], row["licenses"]), ("unchanged", "unchanged"))
        for side in hashes:
            self.assertEqual(report[side]["component_sha256"], {
                "component_pointer": "/components/0", "hash_pointer": "/components/0/hashes/0", "sha256": hashes[side],
            })

    def test_component_hash_ignores_order_and_hex_case(self):
        value = hashlib.sha256(b"renderer").hexdigest()
        sha512 = {"alg": "SHA-512", "content": hashlib.sha512(b"renderer").hexdigest()}
        self.before["components"][0]["hashes"] = [{"alg": "SHA-256", "content": value}, sha512]
        self.after["components"][0]["hashes"] = [sha512, {"alg": "SHA-256", "content": value.upper()}]
        self.after["components"].reverse()
        report = self.report(hash_source=RENDERER, license_source=RENDERER)
        self.assertEqual(report["component_sha256"], {"source_purl": RENDERER, "status": "unchanged"})
        self.assertEqual(report["candidate"]["component_sha256"]["hash_pointer"], "/components/1/hashes/1")
        self.assertEqual(report["candidate"]["component_sha256"]["sha256"], value)
        self.assertEqual(report["license_evidence"]["status"], "changed")
        self.assertEqual(report["direct_dependencies"]["status"], "changed")

    def test_missing_ambiguous_and_invalid_component_hashes(self):
        valid = {"alg": "SHA-256", "content": "a" * 64}
        self.before["components"][0]["hashes"] = [valid]
        for rows in (None, [], [{"alg": "SHA-512", "content": "1" * 128}], [valid, valid],
                     [valid, {**valid, "content": "b" * 64}], [valid, None],
                     [{"alg": "SHA-256", "content": "x" * 64}], [{"alg": "SHA-256", "content": 23}]):
            with self.subTest(rows=rows):
                self.after["components"][0]["hashes"] = rows
                report = self.report(source=None, hash_source=RENDERER)
                self.assertEqual(report["component_sha256"]["status"], "unknown")
                self.assertIn("unknown", report["candidate"]["component_sha256"])
                self.assertNotIn("sha256", report["candidate"]["component_sha256"])

    def test_component_hash_requires_unique_top_level_purl_and_bound_releases(self):
        self.after["components"][0]["hashes"] = [{"alg": "SHA-256", "content": SUBJECT}]
        self.after["components"][1]["components"] = [deepcopy(self.after["components"][0])]
        for purl in (NOTES, RENDERER, "pkg:generic/missing@1"):
            report = self.report(source=None, hash_source=purl)
            self.assertEqual(report["component_sha256"]["status"], "unknown")
            self.assertIn("unknown", report["candidate"]["component_sha256"])
        for kwargs in ({"hash_source": "pkg:generic/renderer"}, {"hash_source": RENDERER, "digest": "0"*64}):
            run = self.call(source=None, **kwargs)
            self.assertEqual((run.returncode, run.stdout), (2, ""))

    def test_scope_and_release_binding(self):
        default = self.report(source=None)
        self.assertNotIn("component_sha256", default)
        self.assertNotIn("component_sha256", default["candidate"])
        self.assertNotIn("license_evidence", default)
        self.assertNotIn("license_evidence", default["candidate"])
        self.assertNotIn("direct_dependencies", default)
        self.assertNotIn("direct_dependencies", default["candidate"])
        for kwargs in ({"digest": "0"*64}, {"source": "pkg:generic/notes"}):
            result = self.call(**kwargs)
            self.assertEqual((result.returncode, result.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()
