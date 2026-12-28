"""Exercise the MCP catalogs and helper shipped for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "dist/OpenBot-Reverse-Engineering-Anything.zip"


class SavedCallTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.work = Path(temporary.name)
        with ZipFile(BUNDLE) as archive:
            agents = json.loads(archive.read("openbot-import.json"))["agents"]
            delta = next(agent for agent in agents if agent["key"] == "rea-network-protocol")
            for name in ("check_mcp_call.py", "notes-mcp/baseline.json", "notes-mcp/candidate.json", "notes-mcp/call.json"):
                (self.work / Path(name).name).write_bytes(archive.read(f"{delta['files']}/{name}"))
        self.baseline = self.work / "baseline.json"
        self.candidate = self.work / "candidate.json"
        self.call = self.work / "call.json"

    def run_case(self, code, case, baseline=None, candidate=None):
        result = subprocess.run([sys.executable, "-B", self.work / "check_mcp_call.py",
                                 baseline or self.baseline, candidate or self.candidate, self.call],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout))
        row = json.loads(result.stdout)
        self.assertEqual(row["case"], case)
        return row

    def test_rejects_original_arguments_only_in_candidate(self):
        row = self.run_case(1, "regression-for-call")
        for role, file in (("baseline", self.baseline), ("candidate", self.candidate)):
            self.assertEqual(row[role]["sha256"], hashlib.sha256(file.read_bytes()).hexdigest())
        self.assertEqual(row["call_sha256"], hashlib.sha256(self.call.read_bytes()).hexdigest())
        self.assertEqual(row["baseline"]["arguments"], "accepted")
        self.assertEqual(row["candidate"]["arguments"], "rejected")
        self.assertEqual(row["candidate"]["rule_pointer"], "/result/tools/0/inputSchema/dependentRequired")
        self.assertNotIn("tide", json.dumps(row))

    def test_controls_for_conditional_requirement(self):
        self.run_case(0, "accepted-by-both", candidate=self.baseline)
        call = json.loads(self.call.read_bytes())
        for fields in ({"query": "tide", "format": "summary", "locale": "en"}, {"query": "tide"}):
            call["params"]["arguments"] = fields
            self.call.write_text(json.dumps(call))
            self.run_case(0, "accepted-by-both")

    def test_failed_baseline_is_unverified(self):
        self.run_case(2, "unverified", baseline=self.candidate, candidate=self.baseline)

    def test_matches_by_name_and_rejects_ambiguous_evidence(self):
        catalog = json.loads(self.candidate.read_bytes())
        tools = catalog["result"]["tools"]
        tools.insert(0, {"name": "other", "inputSchema": {"type": "object"}})
        self.candidate.write_text(json.dumps(catalog))
        row = self.run_case(1, "regression-for-call")
        self.assertEqual(row["candidate"]["schema_pointer"], "/result/tools/1/inputSchema")
        tools[0]["name"] = "notes_find"
        self.candidate.write_text(json.dumps(catalog))
        self.run_case(2, "unverified")
        catalog["result"]["tools"] = []
        self.candidate.write_text(json.dumps(catalog))
        self.run_case(2, "unverified")

    def test_invalid_or_unsupported_schema_is_unverified(self):
        catalog = json.loads(self.candidate.read_bytes())
        schema = catalog["result"]["tools"][0]["inputSchema"]
        for update in ({"dependentRequired": {"format": "locale"}}, {"$ref": "urn:notes:other"},
                       {"$schema": "http://json-schema.org/draft-07/schema#"}):
            with self.subTest(update=update):
                catalog["result"]["tools"][0]["inputSchema"] = {**schema, **update}
                self.candidate.write_text(json.dumps(catalog))
                self.run_case(2, "unverified")

    def test_incomplete_or_unreadable_evidence_is_unverified(self):
        self.run_case(2, "unverified", candidate=self.work / "missing.json")
        catalog = json.loads(self.candidate.read_bytes())
        catalog["result"]["nextCursor"] = "page2"
        self.candidate.write_text(json.dumps(catalog))
        self.run_case(2, "unverified")
        call = json.loads(self.call.read_bytes())
        del call["params"]["arguments"]
        self.call.write_text(json.dumps(call))
        self.run_case(2, "unverified", candidate=self.baseline)
        self.call.write_text('{"jsonrpc":"2.0","id":1,"id":2}')
        self.assertEqual(self.run_case(2, "unverified")["reason"], "duplicate JSON field")


if __name__ == "__main__":
    unittest.main()
