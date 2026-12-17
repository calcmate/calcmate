# -*- coding: utf-8 -*-
"""tests/test_content_gate_w9_transition.py — W9: 단계 전환·재평가 트리거 검증."""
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

def test_transition_allowed_true_for_non_readybuild(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "INCOMPLETE", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_transition_allowed("s1", "HOLD", "DRAFT") is True

def test_transition_allowed_ready_true_when_no_runs(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_transition_allowed("s1", "HOLD", "READY") is True

def test_transition_allowed_ready_false_when_not_accepted(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "INCOMPLETE", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_transition_allowed("s1", "HOLD", "READY") is False

def test_transition_allowed_build_false_when_stale(tmp_path, monkeypatch):
    h_old = "a" * 64
    h_new = "b" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h_old)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_transition_allowed("s1", "READY", "BUILD", current_fp_hash=h_new) is False

def test_transition_allowed_build_true_when_match(tmp_path, monkeypatch):
    h = "a" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_transition_allowed("s1", "READY", "BUILD", current_fp_hash=h) is True

def test_needs_reevaluation_true_when_no_db(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": str(tmp_path / "missing.db")})
    assert S.content_gate_needs_reevaluation("s1") is True

def test_needs_reevaluation_true_when_no_runs(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_needs_reevaluation("s1") is True

def test_needs_reevaluation_false_when_accepted_match(tmp_path, monkeypatch):
    h = "a" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_needs_reevaluation("s1", current_fp_hash=h) is False

def test_needs_reevaluation_true_when_stale(tmp_path, monkeypatch):
    h_old = "a" * 64
    h_new = "b" * 64
    db = _make_db(tmp_path, [("s1", "ACCEPTED", "2026-01-02", h_old)])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_needs_reevaluation("s1", current_fp_hash=h_new) is True

def test_needs_reevaluation_true_when_not_accepted(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [("s1", "INCOMPLETE", "2026-01-02", "h")])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.content_gate_needs_reevaluation("s1") is True

def test_aliases_callable(tmp_path, monkeypatch):
    db = _make_db(tmp_path, [])
    monkeypatch.setattr("modules.config_loader.load_config", lambda: {"db_path": db})
    assert S.needs_reevaluation("s1") is True
    assert S.transition_allowed("s1", "HOLD", "READY") is True
    assert S.should_reevaluate("s1") is True
    assert S.reevaluation_needed("s1") is True
    assert S.stage_transition_allowed("s1", "HOLD", "READY") is True
