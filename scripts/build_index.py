#!/usr/bin/env python3
"""Generate guides/control-index.md and the README summary table from the catalog.

Run with --check in CI to fail when the generated files are out of date.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog import ROOT, load_controls  # noqa: E402

README = ROOT / "README.md"
INDEX = ROOT / "guides" / "control-index.md"
START = "<!-- catalog-summary:start -->"
END = "<!-- catalog-summary:end -->"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def render_index(controls: list[dict]) -> str:
    lines = [
        "# Control index",
        "",
        "Generated from `controls/*.yaml` by `scripts/build_index.py`. Do not edit by hand.",
        "",
        "| ID | Domain | Severity | Control | Guide |",
        "| --- | --- | --- | --- | --- |",
    ]
    for c in controls:
        guide = Path(c["guide"]).name
        lines.append(
            f"| {c['id']} | {c['domain_title']} | {c['severity']} | {_cell(c['title'])} | [{guide}]({guide}) |"
        )
    lines.append("")
    return "\n".join(lines)


def render_summary(controls: list[dict]) -> str:
    domains: dict[str, dict] = {}
    for c in controls:
        entry = domains.setdefault(
            c["domain_title"], {"ids": [], "sev": Counter(), "guide": c["guide"]}
        )
        entry["ids"].append(c["id"])
        entry["sev"][c["severity"]] += 1
    lines = [
        START,
        "",
        "| Domain | Controls | Critical | High | Medium | Guide |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for title, entry in domains.items():
        ids = entry["ids"]
        span = ids[0] if len(ids) == 1 else f"{ids[0]} to {ids[-1]}"
        sev = entry["sev"]
        lines.append(
            f"| {title} | {span} | {sev['critical']} | {sev['high']} | {sev['medium']} | [{Path(entry['guide']).name}]({entry['guide']}) |"
        )
    total = Counter(c["severity"] for c in controls)
    lines.append(
        f"| **Total** | **{len(controls)}** | **{total['critical']}** | **{total['high']}** | **{total['medium']}** | |"
    )
    lines.extend(["", END])
    return "\n".join(lines)


def updated_readme(readme_text: str, summary: str) -> str:
    start = readme_text.index(START)
    end = readme_text.index(END) + len(END)
    return readme_text[:start] + summary + readme_text[end:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if files are stale")
    args = parser.parse_args(argv)

    controls = load_controls()
    index = render_index(controls)
    readme_old = README.read_text(encoding="utf-8")
    readme_new = updated_readme(readme_old, render_summary(controls))
    index_old = INDEX.read_text(encoding="utf-8") if INDEX.exists() else ""

    if args.check:
        stale = []
        if index_old != index:
            stale.append(INDEX.relative_to(ROOT).as_posix())
        if readme_old != readme_new:
            stale.append("README.md")
        if stale:
            print("Out of date: " + ", ".join(stale) + ". Run python scripts/build_index.py")
            return 1
        print("Generated files are up to date.")
        return 0

    INDEX.write_text(index, encoding="utf-8")
    README.write_text(readme_new, encoding="utf-8")
    print(f"Wrote {INDEX.relative_to(ROOT)} and README summary ({len(controls)} controls)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
