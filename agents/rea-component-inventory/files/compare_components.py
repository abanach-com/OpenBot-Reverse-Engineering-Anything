"""Compare top-level CycloneDX 1.6 and 1.7 declarations for https://github.com/nightly-labs/openbot."""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from itertools import product
from pathlib import Path

try:
    from license_expression import ExpressionError, Licensing
    from packaging.licenses import InvalidLicenseExpression, canonicalize_license_expression
except ImportError:
    SPDX_PARSER = None
else:
    SPDX_PARSER = Licensing()


def unique_fields(pairs):
    record = {}
    for key, value in pairs:
        if key in record:
            raise ValueError("duplicate JSON field")
        record[key] = value
    return record


VALID_SCOPES = ("required", "optional", "excluded")


def component_scope(component):
    """Return declared scope and effective scope (default 'required')."""
    if "scope" not in component:
        return None, "required"
    raw = component["scope"]
    if type(raw) is str and raw in VALID_SCOPES:
        return raw, raw
    return raw, "unknown"


def compare_scope(before_entry, after_entry):
    old_decl, new_decl = before_entry["declared_scope"], after_entry["declared_scope"]
    old_eff, new_eff = before_entry["effective_scope"], after_entry["effective_scope"]
    same_decl = type(old_decl) is type(new_decl) and old_decl == new_decl
    if same_decl and old_decl is None:
        # Distinguish omitted scope (effective 'required') from explicit JSON null ('unknown').
        same_decl = (old_eff == "unknown") == (new_eff == "unknown")
    declared_status = "unchanged" if same_decl else "changed"
    if "unknown" in (old_eff, new_eff):
        effective_status = "unknown"
    else:
        effective_status = "unchanged" if old_eff == new_eff else "changed"
    return declared_status, effective_status


def license_values(component, spec_version):
    """Keep source order so each value can be traced to its original JSON row."""
    entries = component.get("licenses")
    if not isinstance(entries, list) or not entries:
        return None
    values = []
    for entry in entries:
        if not isinstance(entry, dict):
            return None
        if "expression" in entry and "license" not in entry and (spec_version == "1.7" or len(entries) == 1):
            record, field = entry, "expression"
        else:
            record = entry.get("license")
            if not isinstance(record, dict) or "expression" in entry or ("id" in record) == ("name" in record):
                return None
            field = "id" if "id" in record else "name"
        value = record.get(field)
        acknowledgement = record.get("acknowledgement")
        if not isinstance(value, str) or not value.strip() or (
            "acknowledgement" in record and acknowledgement not in ("declared", "concluded")
        ):
            return None
        values.append({field: value, "acknowledgement": acknowledgement})
    return values


def sorted_licenses(values):
    if values is None:
        return None
    return sorted(values, key=lambda item: json.dumps(item, sort_keys=True))


def licenses(component, spec_version="1.6"):
    return sorted_licenses(license_values(component, spec_version))


LICENSE_ROLES = ("declared", "concluded", "unspecified")


def license_roles(values, component_pointer):
    if values is None:
        return None
    groups = {role: [] for role in LICENSE_ROLES}
    for index, row in enumerate(values):
        field = next(key for key in row if key != "acknowledgement")
        suffix = "expression" if field == "expression" else f"license/{field}"
        groups[row["acknowledgement"] or "unspecified"].append({
            "field": field, "value": row[field], "pointer": f"{component_pointer}/licenses/{index}/{suffix}"
        })
    return groups


def compare_license_roles(before, after):
    verdicts = {}
    for role in LICENSE_ROLES:
        if not before or not after or not before[role] or not after[role]:
            verdicts[role] = "unknown"
            continue
        left = Counter((row["field"], row["value"]) for row in before[role])
        right = Counter((row["field"], row["value"]) for row in after[role])
        verdicts[role] = "unchanged" if left == right else "changed"
    return verdicts


def check_receipt(path, identity):
    with path.open("rb") as stream:
        raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("invalid catalog receipt")
    receipt = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(receipt, dict) or (
        receipt.get("format") != "openbot-rea-syft-receipt" or type(receipt.get("version")) is not int
        or receipt["version"] != 1 or receipt.get("cataloger") != "javascript-package-cataloger"
    ):
        raise ValueError("invalid catalog receipt")
    if any(receipt.get(key) != value for key, value in identity.items()):
        raise ValueError("receipt does not match the release and document SHA-256")


# Literal, unqualified package URLs. Keep the comparison offline and avoid
# guessing whether different spellings or versions describe the same release.
PURL_PART = r"(?:[a-zA-Z0-9._~+-]|%[0-9A-Fa-f]{2})+"
VERSIONED_PURL = re.compile(rf"pkg:[a-z][a-z0-9.+-]*/(?:{PURL_PART}/)*{PURL_PART}@{PURL_PART}")


def supported_purl(value):
    return isinstance(value, str) and len(value) <= 1024 and VERSIONED_PURL.fullmatch(value)


def document_id_counts(doc):
    refs, purls = Counter(), Counter()
    pending = [doc]
    while pending:
        item = pending.pop()
        if isinstance(item, list):
            pending.extend(item)
        elif isinstance(item, dict):
            for field, counts in (("bom-ref", refs), ("purl", purls)):
                if isinstance(item.get(field), str):
                    counts[item[field]] += 1
            pending.extend(item.values())
    return refs, purls


def component_locations(doc):
    components = [(f"/components/{i}", c) for i, c in enumerate(doc["components"])]
    root = doc.get("metadata", {}).get("component")
    if isinstance(root, dict):
        components.append(("/metadata/component", root))
    return components


def select_component(components, purls, source_purl):
    if purls[source_purl] == 1:
        for pointer, component in components:
            if component.get("purl") == source_purl:
                return pointer, component
    return None, None


def dependency_row(doc, source_ref):
    rows = doc.get("dependencies")
    if not isinstance(rows, list):
        return {"unknown": "missing or invalid dependencies array"}, None
    matches = [(i, row) for i, row in enumerate(rows) if isinstance(row, dict) and row.get("ref") == source_ref]
    if len(matches) != 1:
        return {"unknown": "missing or ambiguous dependency row"}, None
    index, row = matches[0]
    evidence = {"dependency_pointer": f"/dependencies/{index}"}
    targets = row.get("dependsOn", [] if row.keys() == {"ref"} else None)
    if (not isinstance(targets, list) or not all(isinstance(t, str) and t for t in targets)
            or len(targets) != len(set(targets))):
        return {**evidence, "unknown": "missing or invalid dependsOn list"}, None

    return evidence, targets


def dependency_evidence(doc, source_purl, components, refs, purls):
    """Resolve the selected source's outgoing row inside this one document."""
    pointer, source = select_component(components, purls, source_purl)
    if source is None:
        return {"unknown": "missing or ambiguous source PURL"}
    source_ref = source.get("bom-ref")
    evidence = {"component_pointer": pointer}
    if not isinstance(source_ref, str) or not source_ref or refs[source_ref] != 1:
        return {**evidence, "unknown": "missing or ambiguous source bom-ref"}
    evidence["bom_ref"] = source_ref

    row, targets = dependency_row(doc, source_ref)
    evidence.update(row)
    if targets is None:
        return evidence

    by_ref = {}
    for location, component in components:
        ref, purl = component.get("bom-ref"), component.get("purl")
        if isinstance(ref, str) and refs[ref] == 1 and supported_purl(purl) and purls[purl] == 1:
            by_ref[ref] = {"bom_ref": ref, "purl": purl, "component_pointer": location}
    unresolved = [ref for ref in targets if ref not in by_ref]
    if unresolved:
        return {**evidence, "unknown": "unresolved or ambiguous target", "unresolved_refs": unresolved}
    return {**evidence, "targets": [by_ref[ref] for ref in targets]}


def license_id_evidence(source_purl, components, purls):
    """Locate each observed license ID without substituting a component declaration."""
    pointer, source = select_component(components, purls, source_purl)
    if source is None:
        return {"unknown": "missing or ambiguous source PURL"}
    evidence = {"component_pointer": pointer}
    container = source.get("evidence")
    entries = container.get("licenses") if isinstance(container, dict) else None
    if not isinstance(entries, list) or not entries:
        return {**evidence, "unknown": "no usable evidence.licenses array"}

    observations = {}
    for index, entry in enumerate(entries):
        row_pointer = f"{pointer}/evidence/licenses/{index}"
        license_info = entry.get("license") if isinstance(entry, dict) else None
        value = license_info.get("id") if isinstance(license_info, dict) else None
        if (not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]*", value)
                or "name" in license_info or set(entry) != {"license"}):
            return {**evidence, "unknown": "unsupported license observation", "row_pointer": row_pointer}
        observations.setdefault(value, []).append(row_pointer)
    return {**evidence, "observed_ids": observations}


def component_sha256_evidence(source_purl, components, purls):
    pointer, source = select_component(components, purls, source_purl)
    if source is None or pointer == "/metadata/component":
        return {"unknown": "missing or ambiguous top-level component PURL"}
    evidence = {"component_pointer": pointer}
    hashes = source.get("hashes")
    if not isinstance(hashes, list):
        return {**evidence, "unknown": "missing or invalid component hashes"}
    matches = []
    for index, row in enumerate(hashes):
        if not isinstance(row, dict) or not isinstance(row.get("alg"), str):
            return {**evidence, "unknown": "invalid component hash entry", "hash_pointer": f"{pointer}/hashes/{index}"}
        if row["alg"] == "SHA-256":
            matches.append((index, row.get("content")))
    if len(matches) != 1:
        return {**evidence, "unknown": "expected exactly one component SHA-256"}
    index, content = matches[0]
    evidence["hash_pointer"] = f"{pointer}/hashes/{index}"
    if not isinstance(content, str) or not re.fullmatch(r"[0-9A-Fa-f]{64}", content):
        return {**evidence, "unknown": "invalid component SHA-256"}
    return {**evidence, "sha256": content.lower()}


def compare_sets(source_purl, left, right):
    return {"source_purl": source_purl, "status": "unchanged" if left == right else "changed",
            "added": sorted(right - left), "removed": sorted(left - right)}


def compare_dependencies(source_purl, before, after):
    if "unknown" in before or "unknown" in after:
        return {"source_purl": source_purl, "status": "unknown"}
    left = {target["purl"] for target in before["targets"]}
    right = {target["purl"] for target in after["targets"]}
    return compare_sets(source_purl, left, right)


def compare_license_evidence(source_purl, before, after):
    if "unknown" in before or "unknown" in after:
        return {"source_purl": source_purl, "status": "unknown"}
    return compare_sets(source_purl, before["observed_ids"].keys(), after["observed_ids"].keys())


def bound_document(path, release_hash, receipt=None):
    if not re.fullmatch(r"[a-fA-F0-9]{64}", release_hash):
        raise ValueError("expected a SHA-256 release digest")
    with path.open("rb") as stream:
        raw = stream.read(5 * 1024 * 1024 + 1)
    if len(raw) > 5 * 1024 * 1024:
        raise ValueError("SBOM exceeds the helper's 5 MiB limit")
    doc = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_fields)
    if not isinstance(doc, dict) or doc.get("bomFormat") != "CycloneDX" or doc.get("specVersion") not in ("1.6", "1.7"):
        raise ValueError("expected a CycloneDX 1.6 or 1.7 JSON document")
    hashes = doc.get("metadata", {}).get("component", {}).get("hashes", [])
    declared = {item["content"].lower() for item in hashes if item.get("alg") == "SHA-256"}
    identity = {"release_sha256": release_hash.lower(), "document_sha256": hashlib.sha256(raw).hexdigest()}
    if (declared or receipt is None) and declared != {identity["release_sha256"]}:
        raise ValueError("release SHA-256 is missing or does not match the document")
    if receipt is not None:
        check_receipt(receipt, identity)
        identity["binding"] = "subject hash and catalog receipt" if declared else "catalog receipt"
    if not isinstance(doc.get("components"), list):
        raise ValueError("top-level component list is missing or invalid")
    return doc, identity


def inventory(path, release_hash, receipt=None, *, dependency_source=None, license_source=None, hash_source=None,
              check_license_roles=False):
    doc, identity = bound_document(path, release_hash, receipt)
    rows = {}
    for index, item in enumerate(doc["components"]):
        key = (item.get("type"), item.get("group", ""), item.get("name"))
        if not all(isinstance(part, str) for part in key) or not key[0].strip() or not key[2].strip():
            raise ValueError(f"invalid component identity at /components/{index}")
        version = item.get("version")
        declared_scope, effective_scope = component_scope(item)
        values = license_values(item, doc["specVersion"])
        entry = {
            "pointer": f"/components/{index}",
            "version": version if isinstance(version, str) and version.strip() else None,
            "licenses": sorted_licenses(values),
            "declared_scope": declared_scope,
            "effective_scope": effective_scope,
        }
        if check_license_roles:
            entry["license_roles"] = license_roles(values, entry["pointer"])
        rows.setdefault(key, []).append(entry)
    if any(source is not None for source in (dependency_source, license_source, hash_source)):
        components = component_locations(doc)
        refs, purls = document_id_counts(doc)
        if dependency_source is not None:
            identity["direct_dependencies"] = dependency_evidence(doc, dependency_source, components, refs, purls)
        if license_source is not None:
            identity["license_evidence"] = license_id_evidence(license_source, components, purls)
        if hash_source is not None:
            identity["component_sha256"] = component_sha256_evidence(hash_source, components, purls)
    return identity, rows


def spdx_logic(before, after):
    """Compare two expressions as Boolean formulas over exact SPDX terms."""
    expressions = []
    for entries in (before, after):
        if not entries or len(entries) != 1 or "expression" not in entries[0]:
            return "unknown"
        raw = entries[0]["expression"]
        # Custom references have document-local meanings. Keep the original evidence.
        if len(raw) > 512 or "licenseref-" in raw.lower():
            return "unknown"
        try:
            canonical = canonicalize_license_expression(raw)
            expressions.append(SPDX_PARSER.parse(canonical))
        except (InvalidLicenseExpression, ExpressionError):
            return "unknown"

    if before[0]["acknowledgement"] != after[0]["acknowledgement"]:
        return "unknown"
    # The parser treats a license WITH its exception as one indivisible symbol.
    symbols = sorted({str(term) for expr in expressions for term in expr.get_symbols()})
    if len(symbols) > 8:
        return "unknown"
    left, right = expressions
    for values in product((False, True), repeat=len(symbols)):
        assignment = dict(zip(symbols, values))
        if left(**assignment) != right(**assignment):
            return "different"
    return "equivalent"


def compare(left, right, *, check_spdx=False):
    result = []
    for key in sorted(left.keys() | right.keys()):
        before, after = left.get(key, []), right.get(key, [])
        row = dict(zip(("type", "group", "name"), key))
        row.update(baseline=before, candidate=after)
        if len(before) > 1 or len(after) > 1:
            row["membership"] = "ambiguous"
        elif not before:
            row["membership"] = "added"
        elif not after:
            row["membership"] = "removed"
        else:
            row["membership"] = "matched"
            for field in ("version", "licenses"):
                old, new = before[0][field], after[0][field]
                if old is None or new is None:
                    row[field] = "unknown"
                else:
                    row[field] = "unchanged" if old == new else "changed"
            if "declared_scope" in before[0] and "declared_scope" in after[0]:
                row["declared_scope"], row["effective_scope"] = compare_scope(before[0], after[0])
            if "license_roles" in before[0] and "license_roles" in after[0]:
                row["license_roles"] = compare_license_roles(before[0]["license_roles"], after[0]["license_roles"])
            if check_spdx:
                row["spdx_logic"] = spdx_logic(before[0]["licenses"], after[0]["licenses"])
        result.append(row)
    return result


def inspect_local_edge(doc, source_ref, target_ref):
    """Report one declared edge between local component instances in this document."""
    refs, _ = document_id_counts(doc)
    components = {}
    for pointer, component in component_locations(doc):
        ref = component.get("bom-ref")
        if isinstance(ref, str) and ref and not ref.startswith("urn:cdx:") and refs[ref] == 1:
            components[ref] = (pointer, component)

    evidence = {"source_ref": source_ref, "target_ref": target_ref, "status": "unknown"}
    for role, ref in (("source", source_ref), ("target", target_ref)):
        if ref not in components:
            return {**evidence, "reason": f"missing, ambiguous or out-of-scope {role} reference"}
        evidence[f"{role}_pointer"] = components[ref][0]

    row, targets = dependency_row(doc, source_ref)
    if "unknown" in row:
        reason = row.pop("unknown")
        return {**evidence, **row, "reason": reason}
    evidence.update(row)
    resolved = []
    for index, ref in enumerate(targets):
        edge_pointer = f"{row['dependency_pointer']}/dependsOn/{index}"
        if ref not in components:
            return {**evidence, "reason": "unresolved dependency target", "edge_pointer": edge_pointer}
        pointer, component = components[ref]
        resolved.append({"bom_ref": ref, "edge_pointer": edge_pointer, "component_pointer": pointer,
                         "licenses": licenses(component, doc["specVersion"])})
    return {**evidence, "status": "present" if target_ref in targets else "absent", "targets": resolved}


def local_edge_command(argv):
    parser = argparse.ArgumentParser(prog=f"{Path(__file__).name} --local-edge",
                                     description="Check one declared dependency by document-local bom-ref.")
    parser.add_argument("document", type=Path)
    parser.add_argument("source_ref")
    parser.add_argument("target_ref")
    parser.add_argument("--release-sha256", required=True)
    parser.add_argument("--receipt", type=Path, help="trusted receipt from Aster's local catalog run")
    args = parser.parse_args(argv)
    try:
        doc, identity = bound_document(args.document, args.release_sha256, args.receipt)
        evidence = inspect_local_edge(doc, args.source_ref, args.target_ref)
    except (OSError, ValueError, RecursionError, AttributeError, KeyError, TypeError) as error:
        parser.exit(2, (str(error) if type(error) is ValueError else "unreadable or invalid SBOM") + "\n")
    print(json.dumps({**identity, "local_edge": evidence}, indent=2))


def attachment_evidence(detail, pointer):
    evidence = {"pointer": pointer}
    if "text" not in detail:
        url = detail.get("url")
        if url is None:
            return {**evidence, "status": "no-text"}
        if isinstance(url, str) and url.strip():
            return {**evidence, "status": "url-only"}
        return {**evidence, "status": "unknown"}
    attachment = detail["text"]
    if (not isinstance(attachment, dict) or attachment.get("contentType", "text/plain") != "text/plain"
            or "encoding" in attachment or not isinstance(attachment.get("content"), str)):
        return {**evidence, "status": "unknown"}
    content = attachment["content"]
    if not content.strip():
        return {**evidence, "status": "empty-text"}
    data = content.encode("utf-8")
    return {**evidence, "status": "present", "content_pointer": pointer + "/text/content",
            "utf8_bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def inspect_license_text(doc, pointer, identifier):
    evidence = {"license_pointer": pointer, "license_identifier": identifier, "status": "unknown"}
    if doc["specVersion"] != "1.7":
        return {**evidence, "reason": "expressionDetails requires CycloneDX 1.7"}
    location = re.fullmatch(r"/components/(0|[1-9][0-9]*)/licenses/(0|[1-9][0-9]*)", pointer)
    if not location or not re.fullmatch(r"LicenseRef-[A-Za-z0-9.-]+", identifier):
        raise ValueError("expected a top-level license row pointer and a local LicenseRef identifier")
    component_index, license_index = map(int, location.groups())
    if component_index >= len(doc["components"]):
        return {**evidence, "reason": "component row unavailable"}
    rows = doc["components"][component_index].get("licenses")
    if not isinstance(rows, list) or license_index >= len(rows):
        return {**evidence, "reason": "license row unavailable"}
    row = rows[license_index]
    if (not isinstance(row, dict) or "license" in row or row.get("acknowledgement") != "declared"
            or not isinstance(row.get("expression"), str)):
        return {**evidence, "reason": "expected a declared expression"}
    # A lexical lookup in a previously checked expression. Keep case and document qualifiers.
    if identifier not in re.split(r"[\s()]+", row["expression"]):
        return {**evidence, "reason": "identifier is not a term in the selected expression"}
    details = row.get("expressionDetails", [])
    if not isinstance(details, list):
        return {**evidence, "reason": "invalid expressionDetails array"}
    matches = []
    for index, detail in enumerate(details):
        if not isinstance(detail, dict) or not isinstance(detail.get("licenseIdentifier"), str):
            return {**evidence, "reason": "invalid expression detail"}
        if detail["licenseIdentifier"] == identifier:
            matches.append(attachment_evidence(detail, f"{pointer}/expressionDetails/{index}"))
    statuses = {match["status"] for match in matches}
    if "present" in statuses:
        status = "present"
    elif not matches:
        status = "no-matching-detail"
    elif len(statuses) == 1:
        status = statuses.pop()
    elif "unknown" in statuses:
        status = "unknown"
    else:
        status = "no-text"
    return {**evidence, "status": status, "matches": matches}


def license_text_command(argv):
    parser = argparse.ArgumentParser(description="Locate offline text for a declared local LicenseRef.")
    parser.add_argument("document", type=Path)
    parser.add_argument("license_pointer")
    parser.add_argument("identifier")
    parser.add_argument("--release-sha256", required=True)
    parser.add_argument("--receipt", type=Path, help="trusted receipt from Aster's local catalog run")
    args = parser.parse_args(argv)
    try:
        doc, identity = bound_document(args.document, args.release_sha256, args.receipt)
        result = inspect_license_text(doc, args.license_pointer, args.identifier)
    except (OSError, ValueError, RecursionError, AttributeError, KeyError, TypeError) as error:
        parser.exit(2, (str(error) if type(error) is ValueError else "unreadable or invalid SBOM") + "\n")
    print(json.dumps({**identity, "license_text": result}, indent=2))


def main():
    if sys.argv[1:2] == ["--license-text"]:
        return license_text_command(sys.argv[2:])
    if sys.argv[1:2] == ["--local-edge"]:
        return local_edge_command(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        "Single-document commands: --local-edge and --license-text. Use COMMAND --help for arguments."
    ))
    for side in ("baseline", "candidate"):
        parser.add_argument(side, type=Path)
        parser.add_argument(f"--{side}-sha256", required=True)
        parser.add_argument(f"--{side}-receipt", type=Path, help="trusted receipt from Aster's local catalog run")
    parser.add_argument("--license-roles", action="store_true",
                        help="compare literal license values by acknowledgement and show their source pointers")
    parser.add_argument("--spdx-logic", action="store_true",
                        help="also compare single SPDX expressions using packaging and license-expression")
    parser.add_argument("--direct-dependencies", metavar="PURL",
                        help="compare outgoing dependsOn declarations for one exact versioned package URL")
    parser.add_argument("--license-evidence", metavar="PURL",
                        help="compare observed license IDs for one exact versioned package URL")
    parser.add_argument("--component-sha256", metavar="PURL",
                        help="compare declared SHA-256 for one top-level component by its exact versioned package URL")
    args = parser.parse_args()
    for option in ("direct_dependencies", "license_evidence", "component_sha256"):
        purl = getattr(args, option)
        if purl is not None and not supported_purl(purl):
            parser.error(f"--{option.replace('_', '-')} requires an unqualified, versioned package URL")
    if args.spdx_logic and SPDX_PARSER is None:
        parser.exit(2, "--spdx-logic needs packaging and license-expression in the Python environment\n")
    inventories = {}
    report = {"scope": "top-level component declarations"}
    for side in ("baseline", "candidate"):
        try:
            report[side], inventories[side] = inventory(
                getattr(args, side), getattr(args, side + "_sha256"), getattr(args, side + "_receipt"),
                dependency_source=args.direct_dependencies, license_source=args.license_evidence,
                hash_source=args.component_sha256, check_license_roles=args.license_roles,
            )
        except (OSError, ValueError, RecursionError, AttributeError, KeyError, TypeError) as error:
            message = str(error) if type(error) is ValueError else "unreadable or invalid SBOM"
            parser.exit(2, f"{side}: {message}\n")
    report["components"] = compare(inventories["baseline"], inventories["candidate"], check_spdx=args.spdx_logic)
    if args.direct_dependencies is not None:
        report["scope"] += " and the selected component's declared direct dependencies"
        report["direct_dependencies"] = compare_dependencies(
            args.direct_dependencies, report["baseline"]["direct_dependencies"], report["candidate"]["direct_dependencies"]
        )
    if args.license_evidence is not None:
        report["scope"] += " and the selected component's observed license IDs"
        report["license_evidence"] = compare_license_evidence(
            args.license_evidence, report["baseline"]["license_evidence"], report["candidate"]["license_evidence"]
        )
    if args.component_sha256 is not None:
        report["scope"] += " and the selected component's declared SHA-256"
        left = report["baseline"]["component_sha256"].get("sha256")
        right = report["candidate"]["component_sha256"].get("sha256")
        status = "unknown"
        if left is not None and right is not None:
            status = "unchanged" if left == right else "changed"
        report["component_sha256"] = {"source_purl": args.component_sha256, "status": status}
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
