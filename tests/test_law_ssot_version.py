# -*- coding: utf-8 -*-
"""tests/test_law_ssot_version.py — U-2a: law_ssot.get_ssot_version 권위 출처 검증."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.law_ssot as LS


def test_get_ssot_version_returns_none_when_absent(tmp_path, monkeypatch):
    yaml_content = """
test-slug:
  name: "테스트"
  content_ssot:
    effective_year: 2026
    items: []
"""
    tmp_file = tmp_path / "legal_basis.master.yaml"
    tmp_file.write_text(yaml_content.strip(), encoding="utf-8")
    monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
    LS.clear_ssot_cache()
    assert LS.get_ssot_version("test-slug") is None


def test_get_ssot_version_returns_value_when_present(tmp_path, monkeypatch):
    yaml_content = """
test-slug:
  name: "테스트"
  content_ssot:
    version: "2026-08-17"
    effective_year: 2026
    items: []
"""
    tmp_file = tmp_path / "legal_basis.master.yaml"
    tmp_file.write_text(yaml_content.strip(), encoding="utf-8")
    monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
    LS.clear_ssot_cache()
    assert LS.get_ssot_version("test-slug") == "2026-08-17"


def test_get_ssot_version_rejects_empty_and_non_string(tmp_path, monkeypatch):
    yaml_content = """
a:
  content_ssot:
    version: "   "
b:
  content_ssot:
    version: 2026
c:
  name: "no ssot"
"""
    tmp_file = tmp_path / "legal_basis.master.yaml"
    tmp_file.write_text(yaml_content.strip(), encoding="utf-8")
    monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
    LS.clear_ssot_cache()
    assert LS.get_ssot_version("a") is None
    assert LS.get_ssot_version("b") is None
    assert LS.get_ssot_version("c") is None
    assert LS.get_ssot_version("missing") is None
    assert LS.get_ssot_version("") is None


def test_get_ssot_version_strips_whitespace(tmp_path, monkeypatch):
    yaml_content = """
test-slug:
  content_ssot:
    version: "  v2  "
"""
    tmp_file = tmp_path / "legal_basis.master.yaml"
    tmp_file.write_text(yaml_content.strip(), encoding="utf-8")
    monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
    LS.clear_ssot_cache()
    assert LS.get_ssot_version("test-slug") == "v2"