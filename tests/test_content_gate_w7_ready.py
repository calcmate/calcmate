# -*- coding: utf-8 -*-
"""tests/test_content_gate_w7_ready.py — W7: READY/Build 게이트 검증."""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import storage as S


def _make_db(tmp_path, rows):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    conn.execute("""CREATE TABLE content_gate_runs (
        slug TEXT, verdict TEXT, observed_at TEXT, input_fp_hash TEXT)""")
    for r in rows:
        conn.execute("INSERT INTO content_gate_runs VALUES (?,?,?,?)", r)
    conn.commit()
    conn.close()
    return str(db)


def test_ready_ok_true_when_no_db(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": str(tmp_path / "missing.db")})
    assert S.content_gate_ready_ok("some-slug") is True


def test_ready_ok_true_when_no_runs(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s1") is True


def test_ready_ok_true_when_accepted(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s1") is True


def test_ready_ok_false_when_not_accepted(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "INCOMPLETE", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s1") is False


def test_ready_ok_true_for_other_slug_without_runs(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "INCOMPLETE", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s2") is True


def test_ready_ok_stale_when_fp_mismatch(tmp_path, monkeypatch):
    h_old = "a" * 64
    h_new = "b" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h_old)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s1", current_fp_hash=h_new) is False


def test_ready_ok_not_stale_when_fp_match(tmp_path, monkeypatch):
    h = "a" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_ready_ok("s1", current_fp_hash=h) is True