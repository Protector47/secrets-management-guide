#!/usr/bin/env python3
"""Validate the secrets management control catalog.

Checks:
  - every file in controls/ has domain, title, guide, and a non-empty controls list
  - every control has id, title, severity, risk, requirement, verify, references
  - ids match SM-NN, are unique, and run from SM-01 with no gaps in file order
  - severity is critical, high, or medium
  - verify is a non-empty list of non-empty strings
  - references are https URLs or paths that exist in the repo
  - the domain guide exists and mentions every control id in that domain

Exit code is 0 when the catalog is valid, 1 otherwise.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ID_RE = re.compile(r"^SM-(\d{2,3})$")
SEVERITIES = {"critical", "high", "medium"}
FILE_FIELDS = ("domain", "title", "guide", "controls")
CONTROL_FIELDS = ("id", "title", "severity", "risk", "requirement", "verify", "references")
TEXT_FIELDS = ("title", "risk", "requirement")


def _is_text(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""


def validate(root: Path = ROOT) -> list[str]:
    """Return a list of error strings. Empty means valid."""
    errors: list[str] = []
    controls_dir = root / "controls"
    files = sorted(controls_dir.glob("*.yaml"))
    if not files:
        return [f"no catalog files found in {controls_dir}"]

    seen: dict[str, str] = {}
    numbers: list[int] = []
    domains: set[str] = set()

    for path in files:
        rel = path.relative_to(root).as_posix()
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: YAML parse error: {exc}")
            continue
        if not isinstance(doc, dict):
            errors.append(f"{rel}: top level must be a mapping")
            continue

        for field in FILE_FIELDS:
            if field not in doc:
                errors.append(f"{rel}: missing file field '{field}'")
        unknown = set(doc) - set(FILE_FIELDS)
        if unknown:
            errors.append(f"{rel}: unknown file fields {sorted(unknown)}")

        domain = doc.get("domain")
        if _is_text(domain):
            if domain in domains:
                errors.append(f"{rel}: domain '{domain}' is defined in more than one file")
            domains.add(domain)

        guide_text = ""
        guide = doc.get("guide")
        if _is_text(guide):
            guide_path = root / guide
            if guide_path.is_file():
                guide_text = guide_path.read_text(encoding="utf-8")
            else:
                errors.append(f"{rel}: guide '{guide}' does not exist")
        elif "guide" in doc:
            errors.append(f"{rel}: guide must be a non-empty string")

        controls = doc.get("controls")
        if not isinstance(controls, list) or not controls:
            errors.append(f"{rel}: controls must be a non-empty list")
            continue

        for index, control in enumerate(controls):
            where = f"{rel}: controls[{index}]"
            if not isinstance(control, dict):
                errors.append(f"{where}: control must be a mapping")
                continue
            cid = control.get("id")
            if _is_text(cid):
                where = f"{rel}: {cid}"
            for field in CONTROL_FIELDS:
                if field not in control:
                    errors.append(f"{where}: missing field '{field}'")
            unknown = set(control) - set(CONTROL_FIELDS)
            if unknown:
                errors.append(f"{where}: unknown fields {sorted(unknown)}")

            if "id" in control:
                match = ID_RE.match(str(cid)) if cid is not None else None
                if not match:
                    errors.append(f"{where}: id '{cid}' does not match SM-NN")
                else:
                    if cid in seen:
                        errors.append(f"{where}: duplicate id, first defined in {seen[cid]}")
                    else:
                        seen[cid] = rel
                    numbers.append(int(match.group(1)))
                    if guide_text and not re.search(rf"\b{re.escape(cid)}\b", guide_text):
                        errors.append(f"{where}: not mentioned in guide {guide}")

            for field in TEXT_FIELDS:
                if field in control and not _is_text(control[field]):
                    errors.append(f"{where}: '{field}' must be a non-empty string")

            if "severity" in control and control["severity"] not in SEVERITIES:
                errors.append(
                    f"{where}: severity '{control['severity']}' not in {sorted(SEVERITIES)}"
                )

            if "verify" in control:
                verify = control["verify"]
                if not isinstance(verify, list) or not verify:
                    errors.append(f"{where}: verify must be a non-empty list")
                elif not all(_is_text(step) for step in verify):
                    errors.append(f"{where}: every verify step must be a non-empty string")

            if "references" in control:
                refs = control["references"]
                if not isinstance(refs, list) or not refs:
                    errors.append(f"{where}: references must be a non-empty list")
                else:
                    for ref in refs:
                        if not _is_text(ref):
                            errors.append(f"{where}: empty reference")
                        elif ref.startswith("http://"):
                            errors.append(f"{where}: reference must use https: {ref}")
                        elif ref.startswith("https://"):
                            continue
                        elif not (root / ref).exists():
                            errors.append(f"{where}: reference path does not exist: {ref}")

    expected = list(range(1, len(numbers) + 1))
    if numbers and numbers != expected:
        errors.append(
            "ids must run SM-01, SM-02, ... in file order with no gaps or reordering"
        )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    args = parser.parse_args(argv)
    errors = validate(args.root)
    if errors:
        for error in errors:
            print(f"ERROR {error}")
        print(f"{len(errors)} error(s)")
        return 1
    count = sum(
        len(yaml.safe_load(p.read_text(encoding="utf-8"))["controls"])
        for p in sorted((args.root / "controls").glob("*.yaml"))
    )
    print(f"Catalog OK: {count} controls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
