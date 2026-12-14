"""Tests for scripts/check_dashes.py."""

from __future__ import annotations

from pathlib import Path

import check_dashes

ROOT = Path(__file__).resolve().parent.parent
EM = "\u2014"
EN = "\u2013"


def test_repo_has_no_dashes():
    assert check_dashes.find_dashes(ROOT) == []


def test_finds_em_and_en_dash(tmp_path):
    (tmp_path / "a.md").write_text(f"ok\nbad {EM} here\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text(f"k: 1{EN}2\n", encoding="utf-8")
    hits = check_dashes.find_dashes(tmp_path)
    assert "a.md:2:5: em dash" in hits
    assert "b.yaml:1:5: en dash" in hits


def test_ignores_other_types_and_git(tmp_path):
    (tmp_path / "a.bin").write_text(EM, encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "x.md").write_text(EM, encoding="utf-8")
    (tmp_path / "ok.md").write_text("plain hyphen - is fine\n", encoding="utf-8")
    assert check_dashes.find_dashes(tmp_path) == []


def test_main_exit_code(tmp_path):
    (tmp_path / "a.yml").write_text("fine\n", encoding="utf-8")
    assert check_dashes.main(["--root", str(tmp_path)]) == 0
    (tmp_path / "b.md").write_text(EN, encoding="utf-8")
    assert check_dashes.main(["--root", str(tmp_path)]) == 1
