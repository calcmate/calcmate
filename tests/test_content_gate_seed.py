# -*- coding: utf-8 -*-
"""tests/test_content_gate_seed.py — seed_content_gate_initial_runs force flag gating."""
import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_SPEC = importlib.util.spec_from_file_location(
    "migrate_content_gate_storage", ROOT / "scripts" / "migrate_content_gate_storage.py")
MIG = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MIG)

from modules.content_gate import storage as CGS
from api.services import calculator_service as svc


def _setup_db(tmp_path, monkeypatch):
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    conn.close()
    cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    # calculator row
    from adapters.db.sqlite_adapter import SQLiteAdapter
    from repositories.calculator_repository import CalculatorRepository
    adapter = SQLiteAdapter(cfg)
    repo = CalculatorRepository(adapter)
    repo.create({"id": "c1", "slug": "test-slug", "name": "Test Calc",
                 "status": "active", "article_content": "<p>시급 10,320원</p>"})
    # monkeypatch law_ssot / integrity / example builder for deterministic obs
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: None)
    return cfg, db


def test_force_false_without_flag_does_not_write(tmp_path, monkeypatch):
    cfg, db = _setup_db(tmp_path, monkeypatch)
    # no content_gate_persist_runs flag -> default False
    n = svc.seed_content_gate_initial_runs(cfg, force=False)
    assert n == 0
    assert CGS.get_runs(db, "test-slug") == []


def test_force_false_with_flag_writes(tmp_path, monkeypatch):
    cfg, db = _setup_db(tmp_path, monkeypatch)
    cfg["content_gate_persist_runs"] = True
    n = svc.seed_content_gate_initial_runs(cfg, force=False)
    assert n == 1
    assert len(CGS.get_runs(db, "test-slug")) == 1
    # idempotent
    n2 = svc.seed_content_gate_initial_runs(cfg, force=False)
    assert n2 == 0


def test_force_true_ignores_disabled_flag(tmp_path, monkeypatch):
    cfg, db = _setup_db(tmp_path, monkeypatch)
    # flag explicitly False
    cfg["content_gate_persist_runs"] = False
    n = svc.seed_content_gate_initial_runs(cfg, force=True)
    assert n == 1
    assert len(CGS.get_runs(db, "test-slug")) == 1


def test_force_true_default_cfg_none(tmp_path, monkeypatch):
    # ensure cfg=None path also respects force gate? force=True bypasses.
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    conn.close()
    # monkeypatch load_config to return cfg with _root
    cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "cg.db", "_root": str(tmp_path), "content_gate_persist_runs": False}
    monkeypatch.setattr("modules.config_loader.load_config", lambda: cfg)
    from adapters.db.sqlite_adapter import SQLiteAdapter
    from repositories.calculator_repository import CalculatorRepository
    adapter = SQLiteAdapter(cfg)
    CalculatorRepository(adapter).create({"id": "c1", "slug": "test-slug", "name": "Test",
                                          "status": "active", "article_content": "<p>x</p>"})
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.content_integrity.check_g_legal_current", lambda article, slug: [])
    monkeypatch.setattr("content.calculator.example_builder.build_example_context", lambda calc: None)
    n = svc.seed_content_gate_initial_runs(None, force=True)
    assert n == 1
