"""Verify the REA Division release for https://github.com/nightly-labs/openbot."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import stat
import struct
import sys
import unicodedata
from datetime import date, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_STORED, BadZipFile, ZipFile

# Running validation must not create source-tree caches.
sys.dont_write_bytecode = True
from build_openbot_zip import (  # noqa: E402
    ARCHIVE_NAME,
    DOCS,
    MANIFEST_PATH,
    MAX_SKILL_BYTES,
    MAX_SKILL_FILES,
    MAX_ZIP_BYTES,
    ROOT,
    TASK,
    WORKSPACE_FILES,
    ZIP_TIMESTAMP,
    collect_entries,
)

OPENBOT = "https://github.com/nightly-labs/openbot"
IMPORT_DOC = f"{OPENBOT}/blob/main/docs/architecture/agents.md#agent-import"
REA = "https://github.com/morluto/rea"
REPO = "https://github.com/abanach-com/OpenBot-Reverse-Engineering-Anything"
CHARTER_REMINDER = "Read imported/AGENTS.md before your first task."
CHANNEL_KEY = "openbot-rea-division"
CHANNEL_NAME = "REA Division — Reverse Engineering Workspace"
LEAD = "rea-commander"

ROLES = {
    LEAD: ("Orion — REA Commander", "rea-investigation-orchestration"),
    "rea-binary-decompiler": (
        "Flint — REA Binary & Firmware Specialist", "rea-native-binary-decompilation"
    ),
    "rea-static-artifacts": (
        "Aster — REA Static & Package Analyst", "rea-artifact-and-managed-triage"
    ),
    "rea-web-electron": ("Vega — REA Web & Electron Analyst", "rea-web-and-electron-analysis"),
    "rea-dynamic-runtime": ("Echo — REA Dynamic Runtime Analyst", "rea-dynamic-runtime-and-frida"),
    "rea-network-protocol": (
        "Delta — REA Network & Protocol Analyst", "rea-network-and-protocol-forensics"
    ),
    "rea-security-exposure": (
        "Sable — REA Security & Release Exposure Auditor", "rea-security-and-exposure-audit"
    ),
    "rea-component-inventory": (
        "Mira — REA Component & License Analyst", "rea-component-license-review"
    ),
    "rea-environment-builder": (
        "Linden — REA AgentEnv & Reconstruction Engineer", "rea-agentenv-and-reconstruction"
    ),
    "rea-qa-verifier": ("Themis — REA QA & Evidence Verifier", "rea-evidence-qa-and-verification"),
}

# Limits from OpenBot's import and skill contracts at 49b88b1d7158360cf6e02edbf919bfaedc80d19e.
MAX_SKILL_MARKDOWN_BYTES = 128 * 1024
MAX_SKILL_DESCRIPTION = 1024
MAX_WORKSPACE_CHARTER = 32_000  # Repository charter budget, based on the OpenBot instructions limit.
MAX_ROUTINES = 64
MAX_ROUTINE_CRON = 255
MAX_MEMORY_LENGTH = 500
MAX_REMOTE_FILES = 5_000

CACHE_NAMES = {
    ".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".cache", ".ds_store", "thumbs.db", ".idea", ".vscode",
}
SENSITIVE_NAMES = {
    ".netrc", ".npmrc", ".pypirc", ".git-credentials", "credentials", "credentials.json",
    "secrets.json", "secrets.yml", "secrets.yaml", "id_rsa", "id_ed25519", "id_ecdsa",
}
FORBIDDEN_SUFFIXES = {
    ".zip", ".tar", ".tgz", ".gz", ".7z", ".rar", ".bz2", ".xz", ".zst", ".jar",
    ".war", ".apk", ".ipa", ".msix", ".nupkg", ".saz", ".key", ".pem", ".p12",
    ".pfx", ".jks", ".keystore", ".pyc", ".pyo", ".part",
}
WINDOWS_RESERVED = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])", re.I)
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
SENSITIVE_PATTERNS = {
    "private key material": re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    "provider credential": re.compile(
        r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}|"
        r"(?:AKIA|ASIA)[A-Z0-9]{16}|sk_(?:live|test)_[A-Za-z0-9]{16,}|"
        r"sk-(?:[A-Za-z0-9_-]{20,})|xox[baprs]-[A-Za-z0-9-]{15,}|"
        r"AIza[0-9A-Za-z_-]{35}|npm_[A-Za-z0-9]{30,})\b"
    ),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b"),
    "bearer credential": re.compile(r"\bBearer[ \t]+[A-Za-z0-9._~+/-]{20,}={0,2}\b", re.I),
    "embedded URL credentials": re.compile(r"\b(?:https?|ssh)://[^/\s:@]+:[^/\s@]+@", re.I),
    "host-specific path": re.compile(
        r"(?<![\w+])(?:[A-Za-z]:[\\/](?=[\w.])|\\{2,4}[\w.-]+\\+[\w.-]+|"
        r"/(?:Users|home|root|tmp|private/var|var/(?:tmp|folders)|mnt/[a-z])/(?=[\w.])|"
        r"~[/\\](?=[\w.]))", re.I
    ),
    "personal identifier": re.compile(
        r"\b\d{3}-\d{2}-\d{4}\b|(?<!\w)\+[\d ()-]{8,18}\d\b|"
        r"(?<!\d)(?:\(\d{3}\)[ -]?)\d{3}[ -]\d{4}\b|(?<!\d)\d{3}-\d{3}-\d{4}\b"
    ),
}
ASSIGNMENT = re.compile(
    r'''(?im)(?:^|[{,])[ \t]*(?:-[ \t]+)?(?:export[ \t]+)?["']?'''
    r'''(?:[\w.-]{0,64}?(?:api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|'''
    r'''password|passwd|secret|token))["']?[ \t]*[:=][ \t]*'''
    r'''(?P<value>"(?:\\[^\r\n]|[^"\x5c\r\n])*"|'(?:''|[^'\r\n])*'|'''
    r'''(?:\$\{\{[^\r\n]*?\}\}|\$\{[A-Za-z_][A-Za-z_0-9]*\}|<[^>\r\n]+>)(?=[\s,#}\]]|$)|'''
    r'''[^'"\s,\x60#}\]]+)'''
)
EMAIL = re.compile(r"(?<![\w@])[\w.%+-]+@((?:[a-z0-9-]+\.)+[a-z]{2,63})\b", re.I)
REDACTED = re.compile(
    r"(?:<[^>]*>|\[[^]]*]|\$\{[A-Z_][A-Z_0-9]*\}|\$[A-Z_][A-Z_0-9]*|"
    r"\$\{\{[ \t]*(?:secrets|env)\.[A-Z_][A-Z_0-9]*[ \t]*\}\}|"
    r"\*+|(?:redacted|placeholder|example|dummy|fake|synthetic)(?:[-_][A-Z0-9._-]+)?|"
    r"none|null|true|false)", re.I
)


class ValidationError(ValueError):
    """Report a validation failure without echoing untrusted content."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValidationError(message)


def object_fields(value: object, label: str, required: str, optional: str = "") -> dict:
    require(isinstance(value, dict), f"{label} must be an object")
    required_fields = set(required.split())
    require(
        required_fields <= value.keys() <= required_fields | set(optional.split()),
        f"{label} has missing or unknown fields",
    )
    return value


def bounded_text(value: object, limit: int, label: str) -> str:
    require(isinstance(value, str) and bool(value.strip()), f"{label} must be nonempty text")
    require(not CONTROLS.search(value), f"{label} contains a control character")
    require(
        len(value.encode("utf-16-le")) // 2 <= limit,
        f"{label} exceeds {limit} UTF-16 code units",
    )
    return value


def list_items(value: object, limit: int, label: str) -> list:
    require(isinstance(value, list) and len(value) <= limit, f"{label} must be an array of at most {limit} items")
    return value


def iso_timestamp(value: object, label: str) -> None:
    raw = bounded_text(value, 64, label)
    require(
        bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})", raw)),
        f"{label} must be an ISO 8601 timestamp with timezone",
    )
    try:
        datetime.fromisoformat(raw)
    except ValueError:
        raise ValidationError(f"{label} contains an invalid date or time") from None


def integer_range(value: object, low: int, high: int) -> bool:
    # JSON numbers have the same type in JavaScript, and OpenBot checks integer values.
    return type(value) in {int, float} and low <= value <= high and int(value) == value


def valid_time(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", value))


def valid_date(value: object) -> bool:
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        return False
    try:
        return date.fromisoformat(value).year >= 100
    except ValueError:
        return False


def check_recurrence(value: dict, label: str, units: tuple[str, ...]) -> None:
    unit = value["unit"]
    require(unit in units, f"{label}.unit is invalid")
    minimum = 3 if unit == "minutes" else 1
    require(integer_range(value["amount"], minimum, 100_000), f"{label}.amount is invalid")


def check_advanced_schedule(value: dict, label: str) -> None:
    months = value["months"]
    require(
        isinstance(months, list) and bool(months) and all(integer_range(month, 1, 12) for month in months),
        f"{label}.months must contain valid months",
    )
    days = object_fields(value["days"], f"{label}.days", "kind", "days")
    day_kind = days["kind"]
    if day_kind == "every-day":
        object_fields(days, f"{label}.days", "kind")
    else:
        require(day_kind in ("days-of-week", "days-of-month"), f"{label}.days.kind is invalid")
        selections = days.get("days")
        low, high = (0, 6) if day_kind == "days-of-week" else (1, 31)
        require(
            isinstance(selections, list) and bool(selections)
            and all(integer_range(day, low, high) for day in selections),
            f"{label}.days contains invalid selections",
        )

    time = object_fields(value["time"], f"{label}.time", "kind", "time amount unit")
    if time["kind"] == "at-time":
        object_fields(time, f"{label}.time", "kind time")
        require(valid_time(time["time"]), f"{label}.time is invalid")
    else:
        require(time["kind"] == "every", f"{label}.time.kind is invalid")
        object_fields(time, f"{label}.time", "kind amount unit")
        check_recurrence(time, f"{label}.time", ("minutes", "hours"))


SCHEDULE_FIELDS = {
    "hourly": "minute", "daily": "time", "weekdays": "time", "weekly": "weekday time",
    "monthly": "day time", "interval": "amount unit", "advanced": "months days time",
    "custom": "expression", "once": "date time",
}


def check_schedule(value: object, label: str) -> None:
    kind = value.get("kind") if isinstance(value, dict) else None
    require(isinstance(kind, str) and kind in SCHEDULE_FIELDS, f"{label}.kind is invalid")
    schedule = object_fields(
        value, label, f"kind {SCHEDULE_FIELDS[kind]}", "anchorAt" if kind == "interval" else ""
    )
    if kind == "advanced":
        check_advanced_schedule(schedule, label)
        return
    if "time" in schedule:
        require(valid_time(schedule["time"]), f"{label}.time must use HH:MM")
    for field, low, high in (("minute", 0, 59), ("weekday", 0, 6), ("day", 1, 31)):
        if field in schedule:
            require(integer_range(schedule[field], low, high), f"{label}.{field} is invalid")
    if kind == "interval":
        check_recurrence(schedule, label, ("minutes", "hours", "days"))
        if "anchorAt" in schedule:
            iso_timestamp(schedule["anchorAt"], f"{label}.anchorAt")
    if kind == "once":
        require(valid_date(schedule["date"]), f"{label}.date is invalid")
    if kind == "custom":
        bounded_text(schedule["expression"], MAX_ROUTINE_CRON, f"{label}.expression")


def check_routines(value: object, label: str) -> None:
    for index, value in enumerate(list_items(value, MAX_ROUTINES, label)):
        item = f"{label}[{index}]"
        routine = object_fields(value, item, "name instruction active schedule", "timezone")
        bounded_text(routine["name"], 80, f"{item}.name")
        bounded_text(routine["instruction"], 100_000, f"{item}.instruction")
        require(routine["active"] is False, f"{item}.active must be false")
        timezone = routine.get("timezone")
        if timezone is not None:
            bounded_text(timezone, 128, f"{item}.timezone")
        check_schedule(routine["schedule"], f"{item}.schedule")


def check_memories(value: object, limit: int, label: str) -> list[str]:
    return [
        bounded_text(memory, MAX_MEMORY_LENGTH, f"{label}[{index}]")
        for index, memory in enumerate(list_items(value, limit, label))
    ]


def unique_json_fields(fields: list[tuple[str, object]]) -> dict[str, object]:
    result = {}
    for key, value in fields:
        require(key not in result, "manifest contains a duplicate JSON field")
        result[key] = value
    return result


def reject_json_constant(_value: str) -> None:
    raise ValidationError("manifest contains a non-JSON numeric constant")


def decoded_strings(value: object):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from decoded_strings(child)
    elif isinstance(value, list):
        for child in value:
            yield from decoded_strings(child)


def check_manifest(content: str) -> None:
    try:
        raw = json.loads(content, object_pairs_hook=unique_json_fields, parse_constant=reject_json_constant)
    except json.JSONDecodeError as error:
        raise ValidationError(f"invalid manifest JSON at line {error.lineno}, column {error.colno}") from None
    for value in decoded_strings(raw):
        require(not CONTROLS.search(value), "manifest contains a decoded control character")
        value.encode("utf-8")  # Reject lone surrogate escapes.
        check_sensitive_text(value, MANIFEST_PATH)

    manifest = object_fields(raw, "manifest", "format version source agents channels")
    require(manifest["format"] == "openbot-agent-import", "manifest format must be openbot-agent-import")
    require(type(manifest["version"]) is int and manifest["version"] == 1, "manifest version must be 1")
    source = object_fields(manifest["source"], "source", "app exportedAt")
    require(OPENBOT in bounded_text(source["app"], 64, "source.app"), "source.app must credit OpenBot")
    iso_timestamp(source["exportedAt"], "source.exportedAt")

    agents = list_items(manifest["agents"], len(ROLES), "agents")
    require(len(agents) == len(ROLES), "manifest must have the complete roster")
    seen = set()
    for index, raw_agent in enumerate(agents):
        agent = object_fields(
            raw_agent, f"agents[{index}]", "key name title description avatar skills files",
            "routines memories",
        )
        key = agent["key"]
        require(isinstance(key, str) and key in ROLES and key not in seen, f"agents[{index}] has an unknown or duplicate key")
        seen.add(key)
        name, skill = ROLES[key]
        require(bounded_text(agent["name"], 80, f"{key}.name") == name, f"{key}.name must match the division roster")
        bounded_text(agent["title"], 120, f"{key}.title")
        description = bounded_text(agent["description"], 2000, f"{key}.description")
        require(description.endswith(CHARTER_REMINDER), f"{key}.description must end with the workspace charter reminder")
        require(agent["avatar"] is None, f"{key}.avatar must be null")
        require(agent["files"] == f"agents/{key}/files", f"{key}.files must point to its own workspace")
        require(agent["skills"] == [f"agents/{key}/skills/{skill}"], f"{key}.skills must contain its one assigned skill")
        check_routines(agent.get("routines", []), f"{key}.routines")
        memories = "\n".join(check_memories(agent.get("memories", []), 64, f"{key}.memories"))
        require(IMPORT_DOC in memories and REA in memories, f"{key}.memories must credit OpenBot agent import and REA")

    channels = list_items(manifest["channels"], 1, "channels")
    require(len(channels) == 1, "manifest must contain the REA Division channel")
    channel = object_fields(channels[0], "channel", "key name title instructions members lead", "routines memories")
    require(channel["key"] == CHANNEL_KEY, "channel key must match the REA Division")
    require(bounded_text(channel["name"], 80, "channel.name") == CHANNEL_NAME, "channel name must match the REA Division")
    bounded_text(channel["title"], 120, "channel.title")
    bounded_text(channel["instructions"], 2000, "channel.instructions")
    members = channel["members"]
    require(
        isinstance(members, list) and len(members) == len(ROLES)
        and all(isinstance(member, str) for member in members) and set(members) == set(ROLES),
        "channel must contain each registered agent exactly once",
    )
    require(channel["lead"] == LEAD, "channel lead must be the REA Commander")
    check_routines(channel.get("routines", []), "channel.routines")
    check_memories(channel.get("memories", []), 32, "channel.memories")


def check_sensitive_text(content: str, label: str) -> None:
    for kind, pattern in SENSITIVE_PATTERNS.items():
        match = pattern.search(content)
        if match:
            line = content.count("\n", 0, match.start()) + 1
            raise ValidationError(f"{label}:{line}: possible {kind}")
    for match in ASSIGNMENT.finditer(content):
        raw_value = match["value"]
        quoted = raw_value.startswith(('"', "'"))
        value = raw_value[1:-1].strip() if quoted else raw_value
        if value and not REDACTED.fullmatch(value) and (quoted or len(value) >= 8):
            line = content.count("\n", 0, match.start("value")) + 1
            raise ValidationError(f"{label}:{line}: possible literal credential")
    for match in EMAIL.finditer(content):
        domain = match[1].lower()
        if domain not in {"example.com", "example.net", "example.org"} and not domain.endswith(
            (".example", ".invalid", ".test", ".localhost")
        ):
            line = content.count("\n", 0, match.start()) + 1
            raise ValidationError(f"{label}:{line}: possible personal email address")


def check_component(name: str) -> None:
    require(
        bool(name) and name not in {".", ".."} and not name.endswith((" ", "."))
        and not WINDOWS_RESERVED.fullmatch(name.split(".", 1)[0].rstrip())
        and not re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', name),
        "unsafe or nonportable path component",
    )
    lowered = name.casefold()
    require(
        lowered not in CACHE_NAMES and lowered not in SENSITIVE_NAMES
        and not lowered.startswith(".env") and not re.search(r"private.*key", lowered)
        and lowered not in FORBIDDEN_SUFFIXES
        and PurePosixPath(lowered).suffix not in FORBIDDEN_SUFFIXES,
        "forbidden sensitive, cache, or archive path",
    )


def is_link(info: os.stat_result) -> bool:
    return bool(
        stat.S_ISLNK(info.st_mode)
        or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def read_source(root: Path) -> tuple[dict[str, str], set[str]]:
    files: dict[str, str] = {}
    directories = {""}

    def visit(directory: Path, parent: str = "") -> None:
        siblings = set()
        for path in sorted(directory.iterdir()):
            info = path.lstat()
            if not parent and path.name == ".git":
                require(not is_link(info), "top-level Git metadata cannot be a link")
                continue
            if not parent and path.name == "dist":
                require(stat.S_ISDIR(info.st_mode) and not is_link(info), "dist must be a regular directory")
                for output in path.iterdir():
                    require(output.name == ARCHIVE_NAME, "dist contains files outside the build output")
                    output_info = output.lstat()
                    require(stat.S_ISREG(output_info.st_mode) and not is_link(output_info),
                            "dist archive must be a regular file")
                continue
            check_sensitive_text(path.name, "source path")
            relative = f"{parent}/{path.name}" if parent else path.name
            try:
                check_component(path.name)
            except ValidationError as error:
                raise ValidationError(f"{relative}: {error}") from None
            folded = unicodedata.normalize("NFC", path.name).casefold()
            require(folded not in siblings, f"{relative}: path collides on case-insensitive filesystems")
            siblings.add(folded)
            require(not is_link(info), f"{relative}: symbolic link or reparse point")
            if stat.S_ISDIR(info.st_mode):
                directories.add(relative)
                visit(path, relative)
                continue
            require(stat.S_ISREG(info.st_mode), f"{relative}: expected a regular file")
            require(info.st_size <= MAX_SKILL_BYTES, f"{relative}: exceeds the repository's per-file size limit")
            try:
                content = path.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                raise ValidationError(f"{relative}: expected UTF-8 text") from None
            require(not CONTROLS.search(content), f"{relative}: contains binary or control data")
            check_sensitive_text(content, relative)
            files[relative] = content

    visit(root)
    return files, directories


YAML_FIELD = re.compile(r"(name|description):[ \t]+(.+)")
YAML_UNQUOTED_SPECIAL = frozenset("-?:,[]{}#&*!|>'\"%@\x60")


def skill_scalar(value: str, label: str) -> str:
    if value.startswith('"'):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            raise ValidationError(f"{label}: expected a double-quoted string") from None
    if value.startswith("'"):
        require(bool(re.fullmatch(r"'(?:[^']|'')*'", value)), f"{label}: expected a single-quoted string")
        return value[1:-1].replace("''", "'")
    require(
        value[0] not in YAML_UNQUOTED_SPECIAL and not re.search(r":(?:\s|$)|\s#", value),
        f"{label}: quote the YAML value",
    )
    require(
        not re.fullmatch(r"(?:null|true|false|[-+]?(?:[0-9.]+|0[xo][0-9a-f]+)(?:e[-+]?\d+)?|[-+]?\.(?:inf|nan))", value, re.I),
        f"{label}: YAML value must be text",
    )
    return value


def check_skill_markdown(content: str, slug: str, label: str) -> None:
    require(
        len(content.encode("utf-8")) <= MAX_SKILL_MARKDOWN_BYTES,
        f"{label}: exceeds the OpenBot GitHub skill Markdown size limit",
    )
    lines = content.splitlines()
    require(lines and lines[0] == "---" and "---" in lines[1:], f"{label}: missing YAML frontmatter")
    end = lines.index("---", 1)
    metadata = {}
    index = 1
    while index < end:
        line = lines[index]
        index += 1
        if not line.strip() or line.startswith("#"):
            continue
        match = YAML_FIELD.fullmatch(line)
        require(match is not None, f"{label}: frontmatter supports only name and description strings")
        key, value = match[1], match[2].strip()
        require(key not in metadata and bool(value), f"{label}: empty or duplicate frontmatter value")
        if value in {">", ">-", "|", "|-"}:
            body = []
            while index < end and re.fullmatch(r"  \S.*", lines[index]):
                body.append(lines[index][2:])
                index += 1
            metadata[key] = (" " if value[0] == ">" else "\n").join(body)
        else:
            metadata[key] = skill_scalar(value, label)
    require(set(metadata) == {"name", "description"}, f"{label}: requires name and description frontmatter")
    require(bounded_text(metadata["name"], 80, f"{label} name") == slug, f"{label}: skill name must match its slug")
    description = bounded_text(metadata["description"], MAX_SKILL_DESCRIPTION, f"{label} description")
    check_sensitive_text(description, label)
    require(bool("\n".join(lines[end + 1:]).strip()), f"{label}: skill instructions are empty")


def get_text(files: dict[str, str], path: str) -> str:
    content = files.get(path, "")
    require(bool(content.strip()), f"{path}: required nonempty file is missing or empty")
    return content


def check_docs(files: dict[str, str]) -> None:
    for path in (*DOCS, ".gitignore", ".github/workflows/validate.yml",
                 "scripts/validate_team.py", "scripts/build_openbot_zip.py"):
        get_text(files, path)
    for path in ("README.md", "BOOTSTRAP.md", "docs/ARCHITECTURE.md"):
        content = files[path]
        require(IMPORT_DOC in content and OPENBOT in content and REA in content, f"{path}: missing required upstream attribution")
    require(REPO in files["BOOTSTRAP.md"] and "Reverse Engineering (REA)" in files["BOOTSTRAP.md"],
            "BOOTSTRAP.md: missing repository or sidebar section")
    require(chr(96) * 3 + "mermaid" in files["README.md"], "README.md: missing Mermaid workflow")
    for key, (name, slug) in ROLES.items():
        require(name in files["README.md"] and f"{REPO}/tree/main/agents/{key}/skills/{slug}" in files["README.md"],
                f"README.md: missing {key} roster or GitHub skill link")
    license_text = files["LICENSE"]
    require("MIT License" in license_text and "Permission is hereby granted" in license_text,
            "LICENSE: expected MIT license text")

    tasks = {}
    for path in files:
        if not path.startswith("tasks/TASK-"):
            continue
        match = TASK.fullmatch(path.removeprefix("tasks/"))
        require(match is not None, f"{path}: invalid task spec filename")
        number = match[1]
        require(number not in tasks, f"{path}: duplicate task number")
        tasks[number] = path
        content = get_text(files, path).replace("\r\n", "\n")
        require(bool(re.search(rf"(?m)^# TASK-{number}\b", content)), f"{path}: missing task title")
        for heading in ("Inputs", "Procedure", "Deliverables", "Acceptance cases"):
            require(
                bool(re.search(rf"(?m)^## {heading}[ \t]*\n(?:[ \t]*\n)*[ \t]*(?!#)\S", content)),
                f"{path}: missing {heading} section or section content",
            )
    require(set(tasks) == {f"{number:02d}" for number in range(1, 8)}, "expected TASK-01 through TASK-07")


def check_agents(files: dict[str, str], directories: set[str]) -> None:
    expected_folders = set()
    for key, (name, slug) in ROLES.items():
        agent = f"agents/{key}"
        workspace = f"{agent}/files"
        skill = f"{agent}/skills/{slug}"
        expected_folders.update({agent, workspace, f"{agent}/skills", skill, f"{skill}/references"})
        charter = f"{workspace}/AGENTS.md"
        content = bounded_text(get_text(files, charter), MAX_WORKSPACE_CHARTER, charter)
        require(f"# {name}" in content and key in content and slug in content, f"{charter}: missing role identity")
        require(IMPORT_DOC in content and REA in content, f"{charter}: missing required upstream attribution")
        for companion in WORKSPACE_FILES[key]:
            get_text(files, f"{workspace}/{companion}")
            for parent in PurePosixPath(companion).parents:
                if parent.parts:
                    expected_folders.add(f"{workspace}/{parent}")
        instruction = f"{skill}/SKILL.md"
        check_skill_markdown(get_text(files, instruction), slug, instruction)
        members = [path for path in files if path.startswith(f"{skill}/")]
        require(any(path.startswith(f"{skill}/references/") for path in members), f"{skill}: missing reference files")
        require(len(members) <= MAX_SKILL_FILES, f"{skill}: exceeds OpenBot's file count limit")
        require(sum(len(files[path].encode("utf-8")) for path in members) <= MAX_SKILL_BYTES,
                f"{skill}: exceeds OpenBot's expanded size limit")
        require(all(len(path.removeprefix(f"{skill}/")) <= 1024 for path in members),
                f"{skill}: path exceeds the GitHub skill scanner limit")
    require({path for path in directories if path.startswith("agents/")} == expected_folders,
            "agents/: expected exactly the assigned workspace, skill, and reference folders")


INLINE_TARGET = re.compile(
    r'''(?<!\\)\]\([ \t]*(<[^>\n]*>|(?:\\.|[^ \t\n()\\]|\([^()\n]*\))*)'''
    r'''(?:[ \t]+(?:"[^"\n]*"|'[^'\n]*'|\([^)\n]*\)))?[ \t]*\)'''
)
REFERENCE_TARGET = re.compile(r"^[ ]{0,3}\[[^]]+\]:[ \t]*(<[^>\n]*>|\S+)")
HTML_TARGET = re.compile(r"""<(?:a|img)\b[^>]*?\b(?:href|src)=(["'])(.*?)\1""", re.I)
FENCE = re.compile(r"^ {0,3}(\x60{3,}|~{3,})(.*)$")
CODE_SPAN = re.compile(r"(?<!\x60)(\x60+)(?!\x60).*?(?<!\x60)\1(?!\x60)")
HEADING = re.compile(r"^ {0,3}#{1,6}[ \t]+(.+?)(?:[ \t]+#+)?[ \t]*$")
HTML_ANCHOR = re.compile(r"""<[a-z][a-z0-9-]*\b[^>]*?\b(?:id|name)=(["'])(.*?)\1""", re.I)


def markdown_lines(content: str):
    fence = None
    content = re.sub(r"<!--[\s\S]*?-->", lambda match: "\n" * match[0].count("\n"), content)
    for number, line in enumerate(content.splitlines(), start=1):
        marker = FENCE.match(line)
        if fence:
            if marker and marker[1][0] == fence[0] and len(marker[1]) >= len(fence) and not marker[2].strip():
                fence = None
        elif marker:
            fence = marker[1]
        elif not line.startswith(("    ", "\t")):
            yield number, line


def markdown_targets(line: str):
    visible = CODE_SPAN.sub("", line)
    yield from (match[1] for match in INLINE_TARGET.finditer(visible))
    reference = REFERENCE_TARGET.match(visible)
    if reference:
        yield reference[1]
    yield from (match[2] for match in HTML_TARGET.finditer(visible))


def heading_anchors(content: str) -> set[str]:
    anchors = set()
    headings = set()
    previous = ""
    for _, line in markdown_lines(content):
        anchors.update(match[2] for match in HTML_ANCHOR.finditer(line))
        match = HEADING.match(line)
        title = match[1] if match else ""
        if previous.strip() and re.fullmatch(r" {0,3}(?:=+|-+)\s*", line):
            title = previous.strip()
        previous = line
        if not title:
            continue
        title = re.sub(r"!?\[(.*?)\]\([^)]*\)", r"\1", title)
        title = html.unescape(re.sub(r"<[^>]*>", "", title)).lower()
        base = re.sub(r"[^\w -]", "", title).replace(" ", "-")
        anchor = base
        suffix = 1
        while anchor in headings:
            anchor = f"{base}-{suffix}"
            suffix += 1
        headings.add(anchor)
    return anchors | headings


def relative_target(destination: str, source: str, label: str) -> tuple[str, str] | None:
    target = html.unescape(destination.removeprefix("<").removesuffix(">"))
    target = re.sub(r"\\([()#])", r"\1", target)
    repo_ref = re.match(re.escape(REPO) + r"/(?:blob|tree)/main/([^?]*)", target)
    if repo_ref:
        target = f"{'../' * source.count('/')}{target[repo_ref.start(1):]}"
    require(not re.match(r"[a-zA-Z]:[\\/]", target), f"{label}: link uses a local machine path")
    url = urlsplit(target)
    if url.scheme or url.netloc:
        require(url.scheme in {"http", "https"} or (not url.scheme and url.netloc), f"{label}: unsupported link scheme")
        return None

    link_path = unquote(url.path, errors="strict")
    require(not link_path.startswith(("/", "\\")) and "\\" not in link_path, f"{label}: expected a portable relative link")
    if not link_path:
        return source, unquote(url.fragment, errors="strict")
    parts = source.split("/")[:-1]
    for part in link_path.split("/"):
        if part == "..":
            require(bool(parts), f"{label}: relative link escapes the repository")
            parts.pop()
        elif part not in {"", "."}:
            check_component(part)
            parts.append(part)
    return "/".join(parts), unquote(url.fragment, errors="strict")


def check_links(files: dict[str, str], directories: set[str], archive_paths: set[str]) -> int:
    anchors = {}
    archive_directories = {""}
    for path in archive_paths:
        parts = path.split("/")
        archive_directories.update("/".join(parts[:end]) for end in range(1, len(parts)))
    count = 0
    for source, content in files.items():
        if not source.endswith(".md"):
            continue
        for line, text in markdown_lines(content):
            label = f"{source}:{line}"
            for destination in markdown_targets(text):
                target = relative_target(destination, source, label)
                if target is None:
                    continue
                path, fragment = target
                require(path in files or path in directories, f"{label}: broken relative link")
                if source in archive_paths:
                    require(path in archive_paths or path in archive_directories,
                            f"{label}: relative link target is excluded from the ZIP")
                if fragment and path.endswith(".md"):
                    if path not in anchors:
                        anchors[path] = heading_anchors(files[path])
                    require(fragment in anchors[path], f"{label}: broken Markdown anchor")
                count += 1
    return count


def check_archive(path: Path, expected: dict[str, bytes]) -> str:
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and not is_link(info), "ZIP must be a regular file")
    require(info.st_size <= MAX_ZIP_BYTES, "ZIP exceeds the repository's 100 MB compatibility limit")
    with path.open("rb") as stream, ZipFile(stream) as archive:
        members = archive.infolist()
        require(len(members) <= MAX_REMOTE_FILES, "ZIP exceeds the OpenBot remote file count limit")
        require(not archive.comment, "ZIP archive comment must be empty")
        seen = set()
        offset = 0
        directory_size = 0
        for member in members:
            name = member.orig_filename
            for part in name.split("/"):
                check_component(part)
            require(name == member.filename, "ZIP member name was normalized by the reader")
            folded = unicodedata.normalize("NFC", name).casefold()
            require(folded not in seen, "ZIP has duplicate or case-colliding paths")
            seen.add(folded)
            require(name in expected, "ZIP contains a member outside the build allowlist")
            require(
                member.create_system == 3 and member.external_attr == (stat.S_IFREG | 0o644) << 16
                and member.compress_type == ZIP_STORED and member.date_time == ZIP_TIMESTAMP
                and member.flag_bits == 0 and not member.comment and not member.extra,
                f"{name}: ZIP member has unexpected type or nondeterministic metadata",
            )
            source = expected[name]
            require(member.file_size == member.compress_size == len(source), f"{name}: ZIP member size differs from source")
            require(member.header_offset == offset, f"{name}: ZIP contains unexpected data between files")
            name_size = len(name.encode("ascii"))
            # The builder writes classic ZIP headers without extensions or data descriptors.
            offset += 30 + name_size + len(source)
            directory_size += 46 + name_size
            local_header = member.FileHeader(zip64=False)
            stream.seek(member.header_offset)
            require(stream.read(len(local_header)) == local_header,
                    f"{name}: ZIP local header differs from the build format")
            require(archive.read(member) == source, f"{name}: ZIP bytes differ from source")
        require(MANIFEST_PATH in archive.namelist(), "ZIP must have openbot-import.json at its root")
        require(archive.namelist() == sorted(expected), "ZIP has missing or out-of-order members")
        end_record = struct.pack(
            "<4s4H2LH", b"PK\x05\x06", 0, 0, len(members), len(members), directory_size, offset, 0
        )
        stream.seek(offset + directory_size)
        require(stream.read(len(end_record) + 1) == end_record, "ZIP directory or end record differs from the build format")
        stream.seek(0)
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help=f"also verify the ZIP against the source, e.g. dist/{ARCHIVE_NAME}")
    args = parser.parse_args()
    try:
        files, directories = read_source(ROOT)
        check_manifest(get_text(files, MANIFEST_PATH))
        check_agents(files, directories)
        check_docs(files)
        try:
            entries = collect_entries(ROOT)
        except ValueError as error:
            raise ValidationError(f"build allowlist rejected the source: {error}") from None
        extras = {path for path in files if path.startswith("agents/")} - entries.keys()
        require(not extras, "agents/: file lies outside the import archive allowlist")
        workspace_tasks = {
            f"agents/{LEAD}/files/{path}": content
            for path, content in files.items() if path.startswith("tasks/TASK-")
        }
        require(workspace_tasks.keys() <= entries.keys(), "Commander workspace is missing task templates")
        archive_sources = {**files, **workspace_tasks}
        require(all(path in archive_sources and archive_sources[path].encode("utf-8") == payload
                    for path, payload in entries.items()),
                "source changed during validation; rerun the check")
        link_count = check_links(files, directories, set(entries))
        digest = check_archive(args.archive, entries) if args.archive is not None else None
    except ValidationError as error:
        raise SystemExit(f"Validation failed: {error}") from None
    except (OSError, ValueError, BadZipFile, RuntimeError) as error:
        raise SystemExit(f"Validation failed while reading source or archive ({type(error).__name__})") from None
    print(f"Validated {len(files)} source files, {len(ROLES)} roles and skills, seven tasks, and {link_count} relative links.")
    if digest is not None:
        print(f"Verified {len(entries)} ZIP members against source bytes. SHA-256 {digest}")


if __name__ == "__main__":
    main()
