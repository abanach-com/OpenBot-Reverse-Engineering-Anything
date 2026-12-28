"""Check one saved MCP tools/call against two offline catalogs for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
from decimal import Decimal, DecimalException
from importlib.metadata import version
from pathlib import Path

try:
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import SchemaError
except ImportError:
    if __name__ != "__main__":
        raise
    print(json.dumps({"case": "unverified", "reason": "jsonschema installation unavailable"}))
    raise SystemExit(2) from None


DIALECT = "https://json-schema.org/draft/2020-12/schema"
MAX_BYTES = 1024 * 1024


class EvidenceError(ValueError):
    """The supplied evidence cannot support this comparison."""


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceError("duplicate JSON field")
        result[key] = value
    return result


def nonfinite(_value):
    raise EvidenceError("nonfinite JSON value")


def read_record(path):
    if not path.is_file():
        raise EvidenceError("missing regular file")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise EvidenceError("file exceeds 1 MiB")
    record = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields,
                        parse_float=Decimal, parse_constant=nonfinite)
    if not isinstance(record, dict) or record.get("jsonrpc") != "2.0":
        raise EvidenceError("expected a JSON-RPC 2.0 object")
    if type(record.get("id")) not in (int, str) or "error" in record:
        raise EvidenceError("expected a request or successful reply with an ID")
    return record, hashlib.sha256(raw).hexdigest()


def read_call(path):
    call, digest = read_record(path)
    params = call.get("params")
    if call.get("method") != "tools/call" or "result" in call or not isinstance(params, dict):
        raise EvidenceError("expected a tools/call request")
    name = params.get("name")
    if not isinstance(name, str) or not name or not isinstance(params.get("arguments"), dict):
        raise EvidenceError("expected a tool name and explicit arguments object")
    return name, params["arguments"], digest


def check_profile(schema):
    # Admit the flat text-option contracts described in the skill. Passing a schema
    # outside this profile to a partial interpreter could hide another constraint.
    keywords = {"$schema", "type", "title", "description", "properties", "required",
                "additionalProperties", "dependentRequired"}
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise EvidenceError("expected an object inputSchema")
    if schema.get("$schema", DIALECT) != DIALECT or schema.keys() - keywords:
        raise EvidenceError("unsupported schema dialect or keyword")
    if not isinstance(schema.get("additionalProperties", True), bool):
        raise EvidenceError("expected a boolean additionalProperties")
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise EvidenceError("expected a properties object")
    for field in properties.values():
        if (not isinstance(field, dict) or field.get("type") != "string"
                or field.keys() - {"type", "title", "description"}):
            raise EvidenceError("unsupported property schema")
    Draft202012Validator.check_schema(schema)


def evaluate(path, name, arguments):
    reply, digest = read_record(path)
    result = reply.get("result")
    if "method" in reply or not isinstance(result, dict) or "nextCursor" in result:
        raise EvidenceError("expected a complete single-page tools/list result")
    tools = result.get("tools")
    if not isinstance(tools, list) or any(
        not isinstance(tool, dict) or not isinstance(tool.get("name"), str) for tool in tools
    ):
        raise EvidenceError("invalid tool list")
    matches = [index for index, tool in enumerate(tools) if tool["name"] == name]
    if len(matches) != 1:
        raise EvidenceError("selected tool missing or ambiguous")
    index = matches[0]
    schema = tools[index].get("inputSchema")
    check_profile(schema)
    pointer = f"/result/tools/{index}/inputSchema"
    row = {"sha256": digest, "schema_pointer": pointer, "arguments": "accepted"}
    error = next(Draft202012Validator(schema).iter_errors(arguments), None)
    if error is not None:
        row["arguments"] = "rejected"
        escaped = [str(part).replace("~", "~0").replace("/", "~1") for part in error.absolute_schema_path]
        row["rule_pointer"] = pointer + "/" + "/".join(escaped)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for role in ("baseline", "candidate", "call"):
        parser.add_argument(role, type=Path)
    files = parser.parse_args()
    report = {"case": "unverified", "jsonschema_version": version("jsonschema")}
    exit_code = 2
    role = "call"
    try:
        name, arguments, report["call_sha256"] = read_call(files.call)
        for role, path in (("baseline", files.baseline), ("candidate", files.candidate)):
            report[role] = evaluate(path, name, arguments)
        if report["baseline"]["arguments"] == "accepted":
            if report["candidate"]["arguments"] == "accepted":
                report["case"], exit_code = "accepted-by-both", 0
            else:
                report["case"], exit_code = "regression-for-call", 1
        else:
            report["reason"] = "baseline did not accept the saved arguments"
    except EvidenceError as error:
        report["input"] = role
        report["reason"] = str(error)
    except (OSError, ValueError, DecimalException, RecursionError, SchemaError):
        report["input"] = role
        report["reason"] = "file, JSON or schema could not be read or validated"
    print(json.dumps(report, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
