"""Tests for scripts/validate_catalog.py against the real catalog and broken copies."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
import yaml

import validate_catalog

ROOT = Path(__file__).resolve().parent.parent


def write_repo(tmp_path: Path, controls: list[dict], guide_text: str | None = None) -> Path:
    (tmp_path / "controls").mkdir()
    (tmp_path / "guides").mkdir()
    (tmp_path / "templates").mkdir()
    (tmp_path / "templates" / "t.md").write_text("x\n", encoding="utf-8")
    if guide_text is None:
        guide_text = " ".join(str(c.get("id")) for c in controls)
    (tmp_path / "guides" / "g.md").write_text(guide_text + "\n", encoding="utf-8")
    doc = {"domain": "d", "title": "D", "guide": "guides/g.md", "controls": controls}
    (tmp_path / "controls" / "01-d.yaml").write_text(yaml.safe_dump(doc), encoding="utf-8")
    return tmp_path


def control(cid: str = "SM-01", **overrides) -> dict:
    base = {
        "id": cid,
        "title": "Do the thing",
        "severity": "high",
        "risk": "Bad things happen.",
        "requirement": "Do the thing every time.",
        "verify": ["`thing --check` returns ok"],
        "references": ["https://example.com/doc", "templates/t.md"],
    }
    base.update(overrides)
    return base


def test_real_catalog_is_valid():
    assert validate_catalog.validate(ROOT) == []


def test_real_catalog_size_and_ids():
    ids = []
    for path in sorted((ROOT / "controls").glob("*.yaml")):
        ids += [c["id"] for c in yaml.safe_load(path.read_text(encoding="utf-8"))["controls"]]
    assert 45 <= len(ids) <= 60
    assert ids == [f"SM-{n:02d}" for n in range(1, len(ids) + 1)]


def test_minimal_valid(tmp_path):
    root = write_repo(tmp_path, [control("SM-01"), control("SM-02")])
    assert validate_catalog.validate(root) == []


def test_duplicate_id(tmp_path):
    root = write_repo(tmp_path, [control("SM-01"), control("SM-01")])
    errors = validate_catalog.validate(root)
    assert any("duplicate id" in e for e in errors)


def test_bad_id_format(tmp_path):
    root = write_repo(tmp_path, [control("SM-1")])
    assert any("does not match" in e for e in validate_catalog.validate(root))


def test_gap_in_ids(tmp_path):
    root = write_repo(tmp_path, [control("SM-01"), control("SM-03")])
    assert any("no gaps" in e for e in validate_catalog.validate(root))


@pytest.mark.parametrize("field", ["id", "title", "severity", "risk", "requirement", "verify", "references"])
def test_missing_required_field(tmp_path, field):
    c = control()
    del c[field]
    root = write_repo(tmp_path, [c], guide_text="SM-01")
    assert any(f"missing field '{field}'" in e for e in validate_catalog.validate(root))


@pytest.mark.parametrize("verify", [[], [""], ["   "], "run a command", None])
def test_verify_must_be_non_empty_list(tmp_path, verify):
    root = write_repo(tmp_path, [control(verify=verify)])
    assert any("verify" in e for e in validate_catalog.validate(root))


def test_empty_risk(tmp_path):
    root = write_repo(tmp_path, [control(risk="  ")])
    assert any("'risk' must be a non-empty string" in e for e in validate_catalog.validate(root))


def test_bad_severity(tmp_path):
    root = write_repo(tmp_path, [control(severity="low")])
    assert any("severity" in e for e in validate_catalog.validate(root))


def test_unknown_field(tmp_path):
    root = write_repo(tmp_path, [control(owner="me")])
    assert any("unknown fields" in e for e in validate_catalog.validate(root))


def test_http_reference_rejected(tmp_path):
    root = write_repo(tmp_path, [control(references=["http://example.com"])])
    assert any("https" in e for e in validate_catalog.validate(root))


def test_missing_local_reference(tmp_path):
    root = write_repo(tmp_path, [control(references=["templates/missing.md"])])
    assert any("does not exist" in e for e in validate_catalog.validate(root))


def test_control_not_in_guide(tmp_path):
    root = write_repo(tmp_path, [control("SM-01"), control("SM-02")], guide_text="only SM-01 here")
    errors = validate_catalog.validate(root)
    assert any("SM-02" in e and "not mentioned" in e for e in errors)
    assert not any("SM-01" in e for e in errors)


def test_missing_guide_file(tmp_path):
    root = write_repo(tmp_path, [control()])
    (root / "guides" / "g.md").unlink()
    assert any("does not exist" in e for e in validate_catalog.validate(root))


def test_yaml_parse_error(tmp_path):
    root = write_repo(tmp_path, [control()])
    (root / "controls" / "02-broken.yaml").write_text("controls: [\n", encoding="utf-8")
    assert any("YAML parse error" in e for e in validate_catalog.validate(root))


def test_main_exit_codes(tmp_path, capsys):
    (tmp_path / "good").mkdir()
    good = write_repo(tmp_path / "good", [control()])
    assert validate_catalog.main(["--root", str(good)]) == 0
    assert "Catalog OK: 1 controls" in capsys.readouterr().out
    bad = tmp_path / "bad"
    shutil.copytree(good, bad)
    (bad / "controls" / "01-d.yaml").write_text(
        yaml.safe_dump({"domain": "d", "title": "D", "guide": "guides/g.md", "controls": [control(verify=[])]}),
        encoding="utf-8",
    )
    assert validate_catalog.main(["--root", str(bad)]) == 1
