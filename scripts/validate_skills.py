"""Validate Antigravity skills, manifests, and schemas in this repository."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import jsonschema
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO_ROOT / "skills"
SKILLS_MANIFEST = REPO_ROOT / ".agents" / "skills.json"

KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FRONTMATTER_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?(.*)\Z", re.DOTALL)
BACKTICK_REF_RE = re.compile(
    r"`((?:references|scripts|assets|examples|resources)/[A-Za-z0-9_.\-/]+)`"
)
MD_LINK_REF_RE = re.compile(
    r"\]\((?:\./)?((?:references|scripts|assets|examples|resources)/[A-Za-z0-9_.\-/]+)\)"
)

MAX_NAME_LEN = 64
MAX_DESC_LEN = 1024
MAX_BODY_BYTES = 24_000
MAX_FILE_BYTES = 46_080
MAX_FILE_LINES = 800
RECOMMENDED_LINES = 500


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Extract and parse YAML frontmatter and Markdown body from SKILL.md."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        raise ValueError("Missing or malformed YAML frontmatter (expected leading --- block).")
    raw_yaml, body = match.groups()
    data = yaml.safe_load(raw_yaml)
    if not isinstance(data, dict):
        raise ValueError("YAML frontmatter must parse to a mapping/object.")
    return data, body


def validate_skill_dir(skill_dir: Path) -> tuple[list[str], list[str]]:
    """Validate a single skill folder and return (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []
    dir_name = skill_dir.name

    if not KEBAB_CASE_RE.match(dir_name) or len(dir_name) > MAX_NAME_LEN:
        errors.append(
            f"{skill_dir}: folder name '{dir_name}' must be lowercase kebab-case (1-{MAX_NAME_LEN} chars)."
        )

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.is_file():
        errors.append(f"{skill_dir}: missing required SKILL.md file.")
        return errors, warnings

    raw_bytes = skill_md.read_bytes()
    try:
        content = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        errors.append(f"{skill_md}: must be valid UTF-8 ({exc}).")
        return errors, warnings

    lines = content.splitlines()
    if len(raw_bytes) > MAX_FILE_BYTES:
        errors.append(f"{skill_md}: file size {len(raw_bytes)}B exceeds {MAX_FILE_BYTES}B read ceiling.")
    if len(lines) > MAX_FILE_LINES:
        errors.append(f"{skill_md}: line count {len(lines)} exceeds {MAX_FILE_LINES}-line read ceiling.")
    elif len(lines) > RECOMMENDED_LINES:
        warnings.append(f"{skill_md}: line count {len(lines)} exceeds {RECOMMENDED_LINES}-line recommendation.")

    try:
        frontmatter, body = parse_frontmatter(content)
    except (ValueError, yaml.YAMLError) as exc:
        errors.append(f"{skill_md}: {exc}")
        return errors, warnings

    body_bytes = len(body.encode("utf-8"))
    if body_bytes > MAX_BODY_BYTES:
        errors.append(f"{skill_md}: Markdown body ({body_bytes}B) exceeds {MAX_BODY_BYTES}B preloaded limit.")
    if not body.strip():
        errors.append(f"{skill_md}: Markdown body cannot be empty.")

    name = frontmatter.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append(f"{skill_md}: frontmatter 'name' must be a non-empty string.")
    else:
        if not KEBAB_CASE_RE.match(name) or len(name) > MAX_NAME_LEN:
            errors.append(
                f"{skill_md}: frontmatter 'name' ('{name}') must be lowercase kebab-case (1-{MAX_NAME_LEN} chars)."
            )
        if name != dir_name:
            errors.append(
                f"{skill_md}: frontmatter 'name' ('{name}') must match folder name ('{dir_name}')."
            )

    description = frontmatter.get("description")
    if not isinstance(description, str) or not description.strip():
        errors.append(f"{skill_md}: frontmatter 'description' must be a non-empty string.")
    elif len(description) > MAX_DESC_LEN:
        errors.append(
            f"{skill_md}: frontmatter 'description' ({len(description)} chars) exceeds {MAX_DESC_LEN} chars."
        )

    for bool_key in ("disable-slash-command", "disable-model-invocation"):
        if bool_key in frontmatter and not isinstance(frontmatter[bool_key], bool):
            errors.append(f"{skill_md}: frontmatter '{bool_key}' must be a boolean.")

    referenced_paths = set(BACKTICK_REF_RE.findall(body)) | set(MD_LINK_REF_RE.findall(body))
    for ref in sorted(referenced_paths):
        target = skill_dir / ref
        if not target.exists():
            errors.append(f"{skill_md}: referenced path '{ref}' does not exist.")

    for json_file in sorted(skill_dir.rglob("*.json")):
        try:
            json.loads(json_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{json_file}: invalid JSON ({exc}).")

    schema_file = skill_dir / "assets" / "shotlist.schema.json"
    sample_file = skill_dir / "examples" / "sample-shotlist.json"
    if schema_file.is_file() and sample_file.is_file():
        try:
            schema = json.loads(schema_file.read_text(encoding="utf-8"))
            sample = json.loads(sample_file.read_text(encoding="utf-8"))
            jsonschema.validate(instance=sample, schema=schema)
        except jsonschema.ValidationError as exc:
            errors.append(f"{sample_file}: failed schema validation against {schema_file.name}: {exc.message}")
        except jsonschema.SchemaError as exc:
            errors.append(f"{schema_file}: invalid JSON Schema: {exc.message}")

    return errors, warnings


def validate_repo() -> int:
    """Validate repository layout, discovery manifest, and all skills."""
    errors: list[str] = []
    warnings: list[str] = []

    if (REPO_ROOT / "SKILL.md").exists():
        errors.append("Repository root must not contain SKILL.md; place skills under skills/<skill-name>/.")

    if not SKILLS_MANIFEST.is_file():
        errors.append(f"Missing workspace discovery manifest: {SKILLS_MANIFEST}")
    else:
        try:
            manifest = json.loads(SKILLS_MANIFEST.read_text(encoding="utf-8"))
            entries = manifest.get("entries")
            if not isinstance(entries, list) or not entries:
                errors.append(f"{SKILLS_MANIFEST}: 'entries' must be a non-empty array.")
            else:
                for entry in entries:
                    rel_path = entry.get("path") if isinstance(entry, dict) else None
                    if not isinstance(rel_path, str) or not (REPO_ROOT / rel_path).is_dir():
                        errors.append(f"{SKILLS_MANIFEST}: invalid entry path '{rel_path}'.")
        except (OSError, json.JSONDecodeError) as exc:
            errors.append(f"{SKILLS_MANIFEST}: invalid JSON ({exc}).")

    if not SKILLS_DIR.is_dir():
        errors.append(f"Missing skills directory: {SKILLS_DIR}")
    else:
        skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith("."))
        if not skill_dirs:
            errors.append(f"No skill directories found inside {SKILLS_DIR}.")
        for skill_dir in skill_dirs:
            dir_errors, dir_warnings = validate_skill_dir(skill_dir)
            errors.extend(dir_errors)
            warnings.extend(dir_warnings)

    for warning in warnings:
        print(f"WARNING: {warning}")
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)

    if errors:
        print(f"\nValidation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1

    count = len(list(p for p in SKILLS_DIR.iterdir() if p.is_dir() and not p.name.startswith(".")))
    print(f"Validation passed: {count} skill(s) verified with 0 errors.")
    return 0


if __name__ == "__main__":
    raise SystemExit(validate_repo())
