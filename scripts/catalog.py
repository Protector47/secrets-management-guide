"""Load the control catalog from controls/*.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTROLS_DIR = ROOT / "controls"


def load_files(controls_dir: Path = CONTROLS_DIR) -> list[tuple[Path, dict]]:
    """Return (path, parsed document) for every catalog file, sorted by name."""
    files = []
    for path in sorted(controls_dir.glob("*.yaml")):
        with path.open(encoding="utf-8") as handle:
            files.append((path, yaml.safe_load(handle)))
    return files


def load_controls(controls_dir: Path = CONTROLS_DIR) -> list[dict]:
    """Return every control with its domain fields attached."""
    controls = []
    for _path, doc in load_files(controls_dir):
        for control in doc.get("controls") or []:
            item = dict(control)
            item["domain"] = doc.get("domain")
            item["domain_title"] = doc.get("title")
            item["guide"] = doc.get("guide")
            controls.append(item)
    return controls
