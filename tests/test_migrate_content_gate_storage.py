# -*- coding: utf-8 -*-
"""tests/test_migrate_content_gate_storage.py — W5 마이그레이션 스크립트 검증."""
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


def _tables(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}


def _indexes(conn):
    return {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='index'").fetchall()}


def test_migration_creates_three_tables(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        tabs = _tables(conn)
        assert {"content_gate_runs", "content_reviews", "skip_policies"} <= tabs
    finally:
        conn.close()


def test_migration_creates_seven_indexes(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        idx = _indexes(conn)
        expected = {
            "idx_cgr_slug_observed", "idx_cgr_slug_inputfp", "idx_cgr_verdict",
            "idx_cr_slug_boundfp", "idx_cr_reviewer",
            "idx_sp_gateid", "idx_sp_revoked",
        }
        assert expected <= idx
    finally:
        conn.close()


def test_migration_creates_foreign_key(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        fks = conn.execute("PRAGMA foreign_key_list(content_reviews)").fetchall()
        assert len(fks) >= 1
        assert any("content_gate_runs" in str(r) for r in fks)
    finally:
        conn.close()


def test_migration_pk_not_null(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        for table, pk_col in (("content_gate_runs", "run_id"),
                              ("content_reviews", "review_id"),
                              ("skip_policies", "policy_ref")):
            cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
            pk = [c for c in cols if c[1] == pk_col][0]
            assert pk[3] == 1, f"{table}.{pk_col} notnull expected 1, got {pk[3]}"
    finally:
        conn.close()


def test_migration_idempotent(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        MIG.apply_migration(conn)
        assert {"content_gate_runs", "content_reviews", "skip_policies"} <= _tables(conn)
    finally:
        conn.close()


def test_migration_does_not_touch_existing_tables(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE existing_t (id TEXT PRIMARY KEY, v TEXT)")
    conn.execute("INSERT INTO existing_t VALUES ('1','x')")
    conn.commit()
    try:
        MIG.apply_migration(conn)
        rows = conn.execute("SELECT * FROM existing_t").fetchall()
        assert rows == [("1", "x")]
    finally:
        conn.close()


def test_migration_zero_rows(tmp_path):
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    try:
        MIG.apply_migration(conn)
        for t in ("content_gate_runs", "content_reviews", "skip_policies"):
            assert conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] == 0
    finally:
        conn.close()


def test_migration_cli_main(tmp_path):
    db = tmp_path / "cli.db"
    rc = MIG.main.__wrapped__ if hasattr(MIG.main, "__wrapped__") else None
    # call main via argparse by monkeypatching sys.argv
    import sys as _sys
    old = _sys.argv
    _sys.argv = ["migrate", "--db-path", str(db)]
    try:
        code = MIG.main()
    finally:
        _sys.argv = old
    assert code == 0
    conn = sqlite3.connect(str(db))
    try:
        assert {"content_gate_runs", "content_reviews", "skip_policies"} <= _tables(conn)
    finally:
        conn.close()
