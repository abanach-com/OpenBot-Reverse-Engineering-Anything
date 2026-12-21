"""Compare two GraphQL SDL schemas and optional saved operations offline for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory


MAX_SDL_BYTES = 32 * 1024 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}", re.IGNORECASE)
CONTROL_BYTES = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

NODE_RUNNER = r"""
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const toolsDir = process.env.GRAPHQL_TOOLS_DIR;
const require = createRequire(path.join(toolsDir, "package.json"));
const graphql = require("graphql");
const inspector = require("@graphql-inspector/core");

const payload = JSON.parse(readFileSync(process.argv[2], "utf8"));

function fail(message) {
  process.stderr.write(`${message}\n`);
  process.exit(2);
}

let baseSchema;
try {
  baseSchema = graphql.buildSchema(payload.baseline_text);
} catch (error) {
  fail(`Baseline schema failed to parse: ${error.message}`);
}

let candSchema;
try {
  candSchema = graphql.buildSchema(payload.candidate_text);
} catch (error) {
  fail(`Candidate schema failed to parse: ${error.message}`);
}

const rawChanges = await inspector.diff(baseSchema, candSchema);
const changes = rawChanges.map((change) => ({
  level: change.criticality.level,
  type: change.type,
  path: change.path ?? null,
  message: change.message,
}));

const counts = {
  breaking: changes.filter((item) => item.level === "BREAKING").length,
  dangerous: changes.filter((item) => item.level === "DANGEROUS").length,
  non_breaking: changes.filter((item) => item.level === "NON_BREAKING").length,
};

const jsBreaking = graphql.findBreakingChanges(baseSchema, candSchema).map((item) => ({
  type: item.type,
  description: item.description,
}));
const jsDangerous = graphql.findDangerousChanges(baseSchema, candSchema).map((item) => ({
  type: item.type,
  description: item.description,
}));

let inspectorOpErrors = null;
let jsOpErrors = null;
if (payload.operations_text !== null) {
  const opSource = new graphql.Source(payload.operations_text, payload.operations_name);
  let parsedOp;
  try {
    parsedOp = graphql.parse(opSource);
  } catch (error) {
    fail(`Operations document failed to parse: ${error.message}`);
  }
  inspectorOpErrors = inspector
    .validate(candSchema, [opSource])
    .flatMap((entry) => entry.errors.map((err) => err.message));
  jsOpErrors = graphql.validate(candSchema, parsedOp).map((err) => err.message);
}

let overallStatus = "compatible";
if (
  counts.breaking > 0 ||
  jsBreaking.length > 0 ||
  (inspectorOpErrors !== null && inspectorOpErrors.length > 0) ||
  (jsOpErrors !== null && jsOpErrors.length > 0)
) {
  overallStatus = "breaking";
} else if (counts.dangerous > 0 || jsDangerous.length > 0) {
  overallStatus = "dangerous";
} else if (counts.non_breaking > 0) {
  overallStatus = "non-breaking";
}

console.log(
  JSON.stringify(
    {
      tool_versions: {
        node: process.version,
        graphql: graphql.version,
        graphql_inspector_core: require("@graphql-inspector/core/package.json").version,
      },
      inspector: {
        counts,
        changes,
        operation_errors: inspectorOpErrors,
      },
      graphql_js: {
        breaking: jsBreaking,
        dangerous: jsDangerous,
        operation_errors: jsOpErrors,
      },
      overall_status: overallStatus,
    },
    null,
    2
  )
);
"""


def read_text_file(path: Path, expected_digest: str | None, label: str) -> tuple[str, str]:
    try:
        info = path.lstat()
    except OSError as error:
        raise ValueError(f"Expected a regular local {label} file.") from error
    reparse_point = getattr(info, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if reparse_point or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular local {label} file.")

    with path.open("rb") as stream:
        raw = stream.read(MAX_SDL_BYTES + 1)
    if len(raw) > MAX_SDL_BYTES:
        raise ValueError(f"{label} exceeds the 32 MiB inspection limit.")
    if not raw.strip() or CONTROL_BYTES.search(raw):
        raise ValueError(f"Expected nonempty UTF-8 text for {label}.")
    digest = hashlib.sha256(raw).hexdigest()
    if expected_digest is not None:
        if not HEX64.fullmatch(expected_digest):
            raise ValueError(f"Supply a 64-character hexadecimal SHA-256 digest for {label}.")
        if digest != expected_digest.lower():
            raise ValueError(f"{label} SHA-256 differs from the expected digest.")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"Expected UTF-8 text for {label}.") from error
    return text, digest


def resolve_tools_dir(explicit: Path | None) -> Path:
    node = shutil.which("node")
    if not node:
        raise ValueError("Node.js is required on PATH.")
    candidate = explicit or (Path(os.environ["GRAPHQL_TOOLS_DIR"]) if os.environ.get("GRAPHQL_TOOLS_DIR") else Path.cwd())
    resolved = candidate.resolve()
    inspector_pkg = resolved / "node_modules" / "@graphql-inspector" / "core" / "package.json"
    graphql_pkg = resolved / "node_modules" / "graphql" / "package.json"
    if not inspector_pkg.is_file() or not graphql_pkg.is_file():
        raise ValueError(
            "Install @graphql-inspector/core and graphql locally and pass --tools-dir or set GRAPHQL_TOOLS_DIR."
        )
    return resolved


def compare_graphql(
    baseline: Path,
    candidate: Path,
    *,
    operations: Path | None = None,
    baseline_sha256: str | None = None,
    candidate_sha256: str | None = None,
    operations_sha256: str | None = None,
    tools_dir: Path | None = None,
) -> dict:
    if operations_sha256 is not None and operations is None:
        raise ValueError("Supply --operations when specifying --operations-sha256.")

    base_text, base_digest = read_text_file(baseline, baseline_sha256, "baseline")
    cand_text, cand_digest = read_text_file(candidate, candidate_sha256, "candidate")
    op_text, op_digest = (
        read_text_file(operations, operations_sha256, "operations")
        if operations is not None
        else (None, None)
    )
    resolved_tools = resolve_tools_dir(tools_dir)

    with TemporaryDirectory(prefix="rea-gql-") as temp:
        work = Path(temp)
        spec_path = work / "spec.json"
        runner_path = work / "runner.mjs"
        spec_path.write_text(
            json.dumps(
                {
                    "baseline_text": base_text,
                    "candidate_text": cand_text,
                    "operations_text": op_text,
                    "operations_name": operations.name if operations is not None else None,
                }
            ),
            encoding="utf-8",
        )
        runner_path.write_text(NODE_RUNNER, encoding="utf-8")

        env = os.environ.copy()
        env["GRAPHQL_TOOLS_DIR"] = str(resolved_tools)
        proc = subprocess.run(
            ["node", str(runner_path), str(spec_path)],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode != 0:
            detail = proc.stderr.strip() or proc.stdout.strip() or f"Node exited with status {proc.returncode}"
            raise ValueError(detail)
        report = json.loads(proc.stdout)

    return {
        "tool_versions": report["tool_versions"],
        "input_order": {
            "baseline": baseline.name,
            "candidate": candidate.name,
            "operations": operations.name if operations is not None else None,
        },
        "baseline_sha256": base_digest,
        "candidate_sha256": cand_digest,
        "operations_sha256": op_digest,
        "inspector": report["inspector"],
        "graphql_js": report["graphql_js"],
        "overall_status": report["overall_status"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path, help="earlier GraphQL SDL document")
    parser.add_argument("candidate", type=Path, help="candidate GraphQL SDL document")
    parser.add_argument("--operations", type=Path, help="optional saved GraphQL operations document")
    parser.add_argument("--baseline-sha256", help="expected SHA-256 of the baseline SDL")
    parser.add_argument("--candidate-sha256", help="expected SHA-256 of the candidate SDL")
    parser.add_argument("--operations-sha256", help="expected SHA-256 of the operations document")
    parser.add_argument("--tools-dir", type=Path, help="directory containing node_modules with GraphQL tools")
    args = parser.parse_args()

    try:
        report = compare_graphql(
            args.baseline,
            args.candidate,
            operations=args.operations,
            baseline_sha256=args.baseline_sha256,
            candidate_sha256=args.candidate_sha256,
            operations_sha256=args.operations_sha256,
            tools_dir=args.tools_dir,
        )
    except (OSError, ValueError, json.JSONDecodeError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Unverified: {error}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
