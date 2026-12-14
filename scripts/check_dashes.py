#!/usr/bin/env python3
"""Fail if any text file in the repo contains an em dash or en dash.

Scans .md, .yaml, .yml, .svg, .toml, .hcl, .csv, .txt, and .py files.
Prints file:line:column for every hit. Exit code 1 if any are found.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BANNED = {"\u2014": "em dash", "\u2013": "en dash"}
SUFFIXES = {".md", ".yaml", ".yml", ".svg", ".toml", ".hcl", ".csv", ".txt", ".py"}
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}


def iter_files(root: Path):
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and (path.suffix in SUFFIXES or path.name.startswith(".gitleaks")):
            yield path


def find_dashes(root: Path) -> list[str]:
    hits = []
    for path in iter_files(root):
        text = path.read_text(encoding="utf-8", errors="replace")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for col, char in enumerate(line, start=1):
                if char in BANNED:
                    rel = path.relative_to(root).as_posix()
                    hits.append(f"{rel}:{lineno}:{col}: {BANNED[char]}")
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    hits = find_dashes(args.root)
    for hit in hits:
        print(hit)
    if hits:
        print("Found em or en dashes. Use commas, periods, colons, or parentheses.")
        return 1
    print("Dash check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
