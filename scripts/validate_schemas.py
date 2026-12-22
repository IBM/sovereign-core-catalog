#!/usr/bin/env python3
"""Check catalog files against the JSON schemas in schemas/.

Runs three checks:
  1. Every metadata, profile and Helm mapping file matches its schema.
  2. Every open-source product that is imported (metadata.yaml has spec.catalog)
     has a schema.json next to its metadata.yaml (see scripts/import.sh), and
     schema.json is valid JSON.
  3. Every companyRef points to an existing companies/<slug>/profile.yaml.

Rules about what a file must contain (for example spec.jurisdiction.hq, which is
optional only when spec.openSource.enabled is true) live in the schemas, not here.

It is run by the `validate-schemas` hook in .pre-commit-config.yaml, both on a
contributor's machine and in the Schema Validation workflow, so the result is the
same in both places. pre-commit installs the Python packages it needs.

Every problem is printed as one line: the file, what is wrong, and how to fix it.
In GitHub Actions the same message also becomes an error annotation on that file
in the pull request.

Usage (from anywhere):  python scripts/validate_schemas.py
Exit code: 0 when everything is valid, 1 when at least one problem is found.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import yaml
from jsonschema import Draft202012Validator, FormatChecker
from referencing import Registry, Resource
from referencing.jsonschema import DRAFT202012

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = ROOT / "schemas"

# Long error messages (for example a whole object that failed a schema) are cut to this size.
MAX_MESSAGE_LENGTH = 300

# (folder, file name, schema file). Every file with that name inside the folder is
# checked against that schema. Keep this list in step with the schemas/ folder.
CHECKS = (
    ("components/software", "metadata.yaml", "software-metadata-schema.yaml"),
    ("components/hardware", "metadata.yaml", "hardware-metadata-schema.yaml"),
    ("components/services", "metadata.yaml", "service-metadata-schema.yaml"),
    ("components/ai-models", "metadata.yaml", "model-metadata-schema.yaml"),
    ("components/golden-patterns", "metadata.yaml", "golden-pattern-metadata-schema.yaml"),
    ("companies", "profile.yaml", "company-profile-schema.yaml"),
    ("components/software", "values-mapping.yaml", "sovereigncore-helm-mapping-schema.yaml"),
)


class CatalogLoader(yaml.SafeLoader):
    """HELPER (YAML reader): like the normal YAML reader, but `no`/`off` stay text and dates stay text.

    Only `true`/`false` become booleans, because the schemas expect that.
    """


# Remove PyYAML's YAML 1.1 rules for booleans and dates, then add back a strict
# boolean rule that only accepts true/false (any case).
_DROPPED_TAGS = {"tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp"}
CatalogLoader.yaml_implicit_resolvers = {
    first_char: [(tag, regexp) for tag, regexp in resolvers if tag not in _DROPPED_TAGS]
    for first_char, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
CatalogLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def load_yaml(path: Path):
    """HELPER: reads a YAML file and returns its data (like JSON.parse for a file). Raises an error if the YAML is broken."""
    with path.open(encoding="utf-8") as handle:
        return yaml.load(handle, Loader=CatalogLoader)  # noqa: S506 - SafeLoader subclass


def rel(path: Path) -> str:
    """HELPER: shortens a full file path to one relative to the repo root, for readable error messages."""
    return path.relative_to(ROOT).as_posix()


def format_path(parts) -> str:
    """HELPER: turns the location of an error into text like `spec.ports[0].name`, or "(file)" for the whole file."""
    text = ""
    for part in parts:
        text += f"[{part}]" if isinstance(part, int) else f".{part}"
    return text.lstrip(".") or "(file)"


def report_error(path: str, message: str) -> None:
    """HELPER: prints one error line. In GitHub Actions it prints an annotation on the file, otherwise `ERROR: file: message`."""
    message = " ".join(message.split())  # one line, no repeated spaces
    if len(message) > MAX_MESSAGE_LENGTH:
        message = message[:MAX_MESSAGE_LENGTH] + "..."
    if os.environ.get("GITHUB_ACTIONS") == "true":
        # GitHub reads this special format; these characters must be escaped.
        escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error file={path},title=Catalog validation failed::{escaped}")
    else:
        print(f"ERROR: {path}: {message}")


def build_format_checker() -> FormatChecker:
    """HELPER: builds the validator for `format: uri` fields, so URLs in the YAML must have a scheme like https:// and no spaces."""
    checker = FormatChecker()

    # The schemas use `format: uri`. jsonschema only checks it when an optional
    # package is installed, so check it here: a scheme is required, no spaces.
    @checker.checks("uri")
    def is_uri(value) -> bool:
        if not isinstance(value, str):
            return True
        parsed = urlparse(value)
        return bool(parsed.scheme) and not re.search(r"\s", value)

    return checker


def build_registry() -> Registry:
    """HELPER: loads all files in schemas/ so one schema can reference another (`$ref` to common-definitions)."""
    resources = []
    for path in sorted(SCHEMAS_DIR.glob("*.yaml")):
        schema = load_yaml(path)
        resources.append((schema["$id"], Resource.from_contents(schema, default_specification=DRAFT202012)))
    return Registry().with_resources(resources)


def find_files(folder: str, name: str) -> list[Path]:
    """HELPER: returns every file called `name` inside `folder`, including sub-folders."""
    return sorted((ROOT / folder).rglob(name))


def check_schemas(registry: Registry, format_checker: FormatChecker) -> tuple[int, int]:
    """CHECK 1: validates every file in the CHECKS list against its schema (e.g. software metadata.yaml vs software-metadata-schema.yaml).

    Returns (files checked, problems found).
    """
    checked = 0
    problems = 0
    for folder, name, schema_file in CHECKS:
        files = find_files(folder, name)
        if not files:
            # A renamed folder must not make the check pass silently.
            if not (ROOT / folder).is_dir():
                report_error(folder, f"no {folder} found here, so nothing was validated. Was the folder renamed?")
                problems += 1
            continue
        schema = load_yaml(SCHEMAS_DIR / schema_file)
        validator = Draft202012Validator(schema, registry=registry, format_checker=format_checker)
        for path in files:
            checked += 1
            try:
                data = load_yaml(path)
            except yaml.YAMLError as error:
                report_error(rel(path), f"not valid YAML, fix the syntax. {error}")
                problems += 1
                continue
            errors = sorted(validator.iter_errors(data), key=lambda e: [str(p) for p in e.absolute_path])
            for error in errors:
                # One line per problem: where in the file, what is wrong, which schema was used.
                report_error(
                    rel(path),
                    f"{format_path(error.absolute_path)}: {error.message} (schema: schemas/{schema_file})",
                )
            problems += len(errors)
    return checked, problems


def check_open_source_provisioning() -> int:
    """CHECK 2: in components/software/open-source, a metadata.yaml with `spec.catalog` must have a non-empty, valid schema.json next to it.

    Returns the number of problems found.
    """
    problems = 0
    for path in find_files("components/software/open-source", "metadata.yaml"):
        try:
            data = load_yaml(path)
        except yaml.YAMLError:
            continue  # already reported by check 1
        spec = data.get("spec") if isinstance(data, dict) else None
        if not isinstance(spec, dict) or "catalog" not in spec:
            continue  # not an imported product, schema.json is not required
        # <product>/<version>/metadata.yaml, so schema.json sits in the same version folder.
        schema_json = path.parent / "schema.json"
        if not schema_json.is_file() or schema_json.stat().st_size == 0:
            report_error(
                rel(path),
                f"spec.catalog is set, so {rel(schema_json)} is required but it is missing or empty. "
                "Create it with scripts/import.sh",
            )
            problems += 1
            continue
        try:
            json.loads(schema_json.read_text(encoding="utf-8"))
        except ValueError as error:
            report_error(rel(schema_json), f"not valid JSON, fix the syntax. {error}")
            problems += 1
    return problems


def check_company_refs() -> int:
    """CHECK 3: in components/**/metadata.yaml, `metadata.companyRef` must point to a company folder that has a profile.yaml.

    Returns the number of problems found.
    """
    problems = 0
    for path in find_files("components", "metadata.yaml"):
        try:
            data = load_yaml(path)
        except yaml.YAMLError:
            continue  # already reported by check 1
        metadata = data.get("metadata") if isinstance(data, dict) else None
        ref = metadata.get("companyRef") if isinstance(metadata, dict) else None
        if not isinstance(ref, str) or not ref:
            continue  # a missing companyRef is reported by check 1
        if not (ROOT / ref / "profile.yaml").is_file():
            report_error(
                rel(path),
                f"metadata.companyRef is '{ref}' but {ref}/profile.yaml does not exist. "
                "Fix the companyRef or add the company profile",
            )
            problems += 1
    return problems


def main() -> int:
    """ENTRY POINT: runs the three checks, prints a summary, and returns exit code 0 (all valid) or 1 (problems found)."""
    registry = build_registry()  # load the schemas once
    checked, problems = check_schemas(registry, build_format_checker())  # check 1
    problems += check_open_source_provisioning()  # check 2
    problems += check_company_refs()  # check 3

    if problems:
        print(f"\nFAILED: {problems} problem(s) found in {checked} file(s) checked.")
        print("Compare your file with schemas/samples/. See docs/pr-validation.md.")
        return 1
    print(f"OK: {checked} file(s) match their schemas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
