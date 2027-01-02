"""Build the reproducible OpenBot agent import for https://github.com/nightly-labs/openbot."""

import hashlib
import json
import re
import stat
import tempfile
from pathlib import Path
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = "OpenBot-Reverse-Engineering-Anything.zip"
MANIFEST_PATH = "openbot-import.json"
DOCS = (
    "README.md",
    "BOOTSTRAP.md",
    "LICENSE",
    "docs/ARCHITECTURE.md",
    "docs/WORKFLOWS.md",
    "docs/REA_CAPABILITY_MAP.md",
    "docs/COMMANDS_AND_PROVIDERS.md",
)
WORKSPACE_FILES = {
    "rea-commander": ("EVIDENCE_LEDGER_TEMPLATE.md", "TARGET_ROUTING_MATRIX.md", "make_release_pair.py"),
    "rea-binary-decompiler": (
        "NATIVE_PROVIDER_CHECKLIST.md", "read_elf_header.py",
        "notes-cpp/baseline/notes.hpp", "notes-cpp/candidate/notes.hpp",
        "notes-cpp/client.cpp", "notes-cpp/explicit-client.cpp", "notes-cpp/notes.cpp",
        "notes-abi/baseline.c", "notes-abi/body-only.c", "notes-abi/changed.c",
        "notes-abi/rebuild-paths.sh", "notes-abi/build-versions.sh",
        "notes-abi/versioned.c", "notes-abi/version-client.c", "notes-abi/notes.map",
    ),
    "rea-static-artifacts": ("ARTIFACT_ROUTING_GUIDE.md", "catalog_npm_release.py", "check_deb_variant.py", "check_nuget_readme.py", "inspect_wheel.py"),
    "rea-web-electron": ("ELECTRON_WEB_CHECKLIST.md", "inspect_asar.py"),
    "rea-dynamic-runtime": ("RUNTIME_SAFETY_RUNBOOK.md",),
    "rea-network-protocol": (
        "CAPTURE_FORENSICS_GUIDE.md", "compare_graphql.py", "notes-baseline.openapi.json",
        "notes-removed.openapi.json", "notes-added.openapi.json",
        "check_mcp_call.py", "notes-mcp/baseline.json", "notes-mcp/candidate.json", "notes-mcp/call.json",
        "notes-graphql/baseline.graphql", "notes-graphql/added.graphql",
        "notes-graphql/breaking.graphql", "notes-graphql/dangerous.graphql",
        "notes-graphql/root-changed.graphql", "notes-graphql/list-archived-notes.graphql",
        "notes-proto/baseline/buf.yaml", "notes-proto/baseline/notes.proto",
        "notes-proto/added/buf.yaml", "notes-proto/added/notes.proto",
        "notes-proto/json-name/buf.yaml", "notes-proto/json-name/notes.proto",
        "notes-proto/renumbered/buf.yaml", "notes-proto/renumbered/notes.proto",
    ),
    "rea-security-exposure": (
        "EXPOSURE_AND_CLEANROOM_GATES.md",
        "compare_zip_member.py",
        "check_repository_id.py",
        "verify_wheel_provenance.py",
    ),
    "rea-component-inventory": (
        "compare_components.py", "baseline.cdx.json", "candidate.cdx.json",
        "notes-graph-baseline.cdx.json", "notes-graph-candidate.cdx.json", "notes-local-edge.cdx.json",
        "notes-scope-baseline.cdx.json", "notes-scope-candidate.cdx.json",
        "notes-license-baseline.cdx.json", "notes-license-candidate.cdx.json", "notes-license-text.cdx.json",
        "notes-hash-baseline.cdx.json", "notes-hash-candidate.cdx.json",
    ),
    "rea-environment-builder": ("AGENTENV_CONSTRUCTION_PLAYBOOK.md", "notes.html", "notes-archive.html", "notes-reflow.html", "check_notes_ui.py"),
    "rea-qa-verifier": ("VERIFICATION_GATES.md",),
}
SLUG = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?")
REFERENCE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*\.md")
TASK = re.compile(r"TASK-(0[1-7])-[a-z0-9]+(?:-[a-z0-9]+)*\.md")
UNSAFE_NAME = re.compile(r"private.*key", re.IGNORECASE)
CONTROL_BYTES = re.compile(rb"[\x00-\x08\x0b-\x0c\x0e-\x1f\x7f]")
MAX_SKILL_BYTES = 10 * 1024 * 1024
MAX_SKILL_FILES = 200
MAX_ZIP_BYTES = 100_000_000  # The joined-server v1 upload limit.
ZIP_TIMESTAMP = (1980, 1, 1, 0, 0, 0)


def require_node(root: Path, relative: str, *, directory: bool = False) -> Path:
    """Reject symlinks, Windows reparse points, and unexpected file types."""
    path = root / relative
    info = path.lstat()
    reparse_point = getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    expected_type = stat.S_ISDIR if directory else stat.S_ISREG
    if reparse_point or stat.S_ISLNK(info.st_mode) or not expected_type(info.st_mode):
        raise ValueError(f"Expected a regular {'directory' if directory else 'file'}: {relative}")
    return path


def read_text_entry(root: Path, relative: str) -> bytes:
    path = require_node(root, relative)
    if path.stat().st_size > MAX_SKILL_BYTES:
        raise ValueError(f"Entry exceeds the packaging size limit: {relative}")
    payload = path.read_bytes()
    if not payload.strip() or CONTROL_BYTES.search(payload):
        raise ValueError(f"Expected a nonempty text file: {relative}")
    try:
        payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"Expected UTF-8 text: {relative}") from error
    return payload


def unique_json_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in fields:
        if key in result:
            raise ValueError(f"Duplicate manifest field: {key}")
        result[key] = value
    return result


def read_manifest(payload: bytes) -> list[dict]:
    manifest = json.loads(payload, object_pairs_hook=unique_json_fields)
    if (
        not isinstance(manifest, dict)
        or manifest.get("format") != "openbot-agent-import"
        or type(manifest.get("version")) is not int
        or manifest["version"] != 1
    ):
        raise ValueError("Expected an openbot-agent-import version 1 manifest")

    agents = manifest.get("agents")
    if not isinstance(agents, list) or len(agents) != len(WORKSPACE_FILES):
        raise ValueError("Manifest must contain the complete REA roster")
    keys = set()
    for agent in agents:
        key = agent.get("key") if isinstance(agent, dict) else None
        if not isinstance(key, str) or key not in WORKSPACE_FILES or key in keys:
            raise ValueError("Manifest contains an unknown or duplicate agent key")
        keys.add(key)

    channels = manifest.get("channels")
    if not isinstance(channels, list) or len(channels) != 1 or not isinstance(channels[0], dict):
        raise ValueError("Manifest must contain the REA Division channel")
    channel = channels[0]
    members = channel.get("members")
    if (
        channel.get("key") != "openbot-rea-division"
        or channel.get("lead") != "rea-commander"
        or not isinstance(members, list)
        or not all(isinstance(member, str) for member in members)
        or len(members) != len(keys)
        or set(members) != keys
    ):
        raise ValueError("REA Division channel must name the Commander and every assigned role")
    return agents


def collect_agent(
    root: Path, agent: dict, entries: dict[str, bytes], skill_slugs: set[str]
) -> None:
    key = agent["key"]
    base = f"agents/{key}"
    workspace = f"{base}/files"
    skill_base = f"{base}/skills"
    skills = agent.get("skills")
    if agent.get("files") != workspace or agent.get("avatar") is not None:
        raise ValueError(f"Unexpected workspace or avatar for {key}")
    if not isinstance(skills, list) or len(skills) != 1 or not isinstance(skills[0], str):
        raise ValueError(f"Expected one skill for {key}")
    skill = skills[0]
    prefix = f"{skill_base}/"
    slug = skill.removeprefix(prefix)
    if (
        skill == slug
        or not SLUG.fullmatch(slug)
        or UNSAFE_NAME.search(slug)
        or slug in skill_slugs
    ):
        raise ValueError(f"Invalid or duplicate skill path for {key}")
    skill_slugs.add(slug)

    for folder in (base, workspace, skill_base, skill):
        require_node(root, folder, directory=True)
    for name in ("AGENTS.md", *WORKSPACE_FILES[key]):
        for parent in reversed(Path(name).parents):
            if parent.parts:
                require_node(root, f"{workspace}/{parent.as_posix()}", directory=True)
        relative = f"{workspace}/{name}"
        entries[relative] = read_text_entry(root, relative)

    skill_entries = [f"{skill}/SKILL.md"]
    references = f"{skill}/references"
    skill_contents = {path.name for path in (root / skill).iterdir()}
    unexpected = sorted(skill_contents - {"SKILL.md", "references"})
    if unexpected:
        raise ValueError(f"Unexpected skill entry: {skill}/{unexpected[0]}")
    if "references" in skill_contents:
        reference_dir = require_node(root, references, directory=True)
        for path in reference_dir.iterdir():
            if not REFERENCE.fullmatch(path.name) or UNSAFE_NAME.search(path.name):
                raise ValueError(f"Unexpected reference entry: {references}/{path.name}")
            skill_entries.append(f"{references}/{path.name}")
    if len(skill_entries) > MAX_SKILL_FILES:
        raise ValueError(f"Skill exceeds OpenBot's file limit: {skill}")

    size = 0
    for relative in skill_entries:
        payload = read_text_entry(root, relative)
        size += len(payload)
        if size > MAX_SKILL_BYTES:
            raise ValueError(f"Skill exceeds OpenBot's expanded size limit: {skill}")
        entries[relative] = payload


def collect_entries(root: Path) -> dict[str, bytes]:
    manifest_bytes = read_text_entry(root, MANIFEST_PATH)
    agents = read_manifest(manifest_bytes)
    entries = {MANIFEST_PATH: manifest_bytes}
    require_node(root, "docs", directory=True)
    for relative in DOCS:
        entries[relative] = read_text_entry(root, relative)

    tasks = require_node(root, "tasks", directory=True)
    task_numbers = set()
    for path in tasks.iterdir():
        match = TASK.fullmatch(path.name)
        if not match:
            continue
        if UNSAFE_NAME.search(path.name) or match[1] in task_numbers:
            raise ValueError(f"Unexpected or duplicate task entry: {path.name}")
        task_numbers.add(match[1])
        relative = f"tasks/{path.name}"
        entries[relative] = read_text_entry(root, relative)
        # OpenBot installs only an agent's declared workspace and skill folders.
        entries[f"agents/rea-commander/files/{relative}"] = entries[relative]
    if len(task_numbers) != 7:
        raise ValueError("Expected one task for each number from TASK-01 through TASK-07")

    require_node(root, "agents", directory=True)
    skill_slugs: set[str] = set()
    for agent in agents:
        collect_agent(root, agent, entries, skill_slugs)

    if len({name.casefold() for name in entries}) != len(entries):
        raise ValueError("Archive paths collide on a case-insensitive filesystem")
    return entries


def write_archive(root: Path, entries: dict[str, bytes]) -> tuple[Path, str]:
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    require_node(root, "dist", directory=True)
    destination = dist / ARCHIVE_NAME
    names = sorted(entries)
    size = sum(map(len, entries.values()))
    if size >= MAX_ZIP_BYTES:
        raise ValueError("Team contents exceed the joined-server v1 ZIP limit")

    # Stage beside the final ZIP so replacement is atomic after verification.
    with tempfile.NamedTemporaryFile(dir=dist, suffix=".part", delete=False) as staged:
        temporary = Path(staged.name)
    try:
        with ZipFile(temporary, "w", allowZip64=False) as archive:
            for name in names:
                member = ZipInfo(name, ZIP_TIMESTAMP)
                member.compress_type = ZIP_STORED
                member.create_system = 3
                member.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(member, entries[name])

        if temporary.stat().st_size > MAX_ZIP_BYTES:
            raise ValueError("Archive exceeds the joined-server v1 ZIP limit")
        with ZipFile(temporary) as archive:
            if archive.namelist() != names or archive.testzip() is not None:
                raise ValueError("The generated archive failed member or CRC verification")
        with temporary.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        temporary.replace(destination)
        return destination, digest.hexdigest()
    finally:
        temporary.unlink(missing_ok=True)


def main() -> None:
    try:
        entries = collect_entries(ROOT)
        archive, digest = write_archive(ROOT, entries)
    except (OSError, ValueError, BadZipFile) as error:
        raise SystemExit(f"Cannot build OpenBot ZIP: {error}") from None
    print(f"Built {archive.relative_to(ROOT).as_posix()} ({len(entries)} files)")
    print(f"SHA-256 {digest}")


if __name__ == "__main__":
    main()
