# -*- coding: utf-8 -*-
"""tests/test_content_gate_storage.py — W5 저장 쓰기·STALE 조회 경로 검증."""
import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import storage as CGS
from modules.content_gate import verdict as V
from adapters.db.sqlite_adapter import SQLiteAdapter
from repositories.content_gate_run_repository import ContentGateRunRepository

_SPEC = importlib.util.spec_from_file_location(
    "migrate_content_gate_storage", ROOT / "scripts" / "migrate_content_gate_storage.py")
MIG = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MIG)

H1, H2 = "a" * 64, "b" * 64


def _make_db(tmp_path) -> Path:
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    conn.close()
    return db


def _sample_run(**overrides):
    run = {
        "run_id": "run-1",
        "slug": "loan-repayment-calculator",
        "mode": "observe",
        "scope": "legacy",
        "observed_at": "2026-12-17T00:00:00Z",
        "gate_version": "content-gate@3",
        "numscan_version": "numscan@2",
        "policy_fingerprint": H1,
        "input_fp_hash": H1,
        "target_slug": "loan-repayment-calculator",
        "content_hash": H1,
        "ssot_status": "NOT_REGISTERED",
        "gates_json": "[]",
        "numscan_json": "{}",
        "review_items_hash": H2,
        "verdict": "INCOMPLETE",
        "verdict_reasons_json": "[]",
        "review_required": 0,
        "created_at": "2026-12-17T00:00:00Z",
    }
    run.update(overrides)
    return run


# ── direct sqlite3 path ──

def test_write_run_and_read_back(tmp_path):
    db = _make_db(tmp_path)
    run = _sample_run()
    rid = CGS.write_run(db, run)
    assert rid == "run-1"
    got = CGS.get_run(db, "run-1")
    assert got is not None
    assert got["slug"] == "loan-repayment-calculator"
    assert got["input_fp_hash"] == H1
    assert got["verdict"] == "INCOMPLETE"


def test_write_run_auto_id(tmp_path):
    db = _make_db(tmp_path)
    run = _sample_run(run_id=None)
    rid = CGS.write_run(db, run)
    assert rid and rid != "None"
    got = CGS.get_run(db, rid)
    assert got is not None


def test_write_run_accepts_connection(tmp_path):
    db = _make_db(tmp_path)
    conn = sqlite3.connect(str(db))
    try:
        CGS.write_run(conn, _sample_run(run_id="conn-run"))
        got = CGS.get_run(conn, "conn-run")
        assert got is not None
    finally:
        conn.close()


def test_lookup_stale_marks_stale_when_hash_differs(tmp_path):
    db = _make_db(tmp_path)
    CGS.write_run(db, _sample_run(run_id="r1", input_fp_hash=H1))
    rows = CGS.lookup_stale(db, "loan-repayment-calculator", H2)
    assert len(rows) == 1
    assert rows[0]["effective_status"] == V.STALE


def test_lookup_stale_not_stale_when_hash_same(tmp_path):
    db = _make_db(tmp_path)
    CGS.write_run(db, _sample_run(run_id="r1", input_fp_hash=H1, verdict="ACCEPTED"))
    rows = CGS.lookup_stale(db, "loan-repayment-calculator", H1)
    assert len(rows) == 1
    assert rows[0]["effective_status"] == "ACCEPTED"


def test_lookup_stale_does_not_modify_records(tmp_path):
    db = _make_db(tmp_path)
    CGS.write_run(db, _sample_run(run_id="r1", input_fp_hash=H1))
    before = CGS.get_run(db, "r1")
    CGS.lookup_stale(db, "loan-repayment-calculator", H2)
    after = CGS.get_run(db, "r1")
    assert before == after


def test_get_runs_filter_by_slug(tmp_path):
    db = _make_db(tmp_path)
    CGS.write_run(db, _sample_run(run_id="r1", slug="a"))
    CGS.write_run(db, _sample_run(run_id="r2", slug="b"))
    assert len(CGS.get_runs(db, "a")) == 1
    assert len(CGS.get_runs(db)) == 2


def test_run_from_observation_conversion():
    obs = {
        "mode": "observe", "scope": "legacy", "slug": "x-slug",
        "gate_version": "content-gate@3", "numscan_version": "numscan@2",
        "calc_id": "calc1", "observed_at": "2026-12-17T00:00:00Z",
        "policy_fingerprint": H1, "ssot_status": "NOT_REGISTERED",
        "ssot_items_hash": None, "content_hash": H1, "examples_hash": None,
        "input_fingerprint": None, "input_fingerprint_reason": "EXAMPLES_MISSING",
        "engine": {"basis": None, "hash": None, "reason": "EXAMPLES_MISSING"},
        "gates": [], "numscan": {"status": "CLEAN", "unverified": [], "legal_claims": []},
        "review_items_hash": H2,
        "verdict": {"verdict": "INCOMPLETE", "reasons": [], "review_required": False},
    }
    row = CGS.run_from_observation(obs)
    assert row["slug"] == "x-slug"
    assert row["verdict"] == "INCOMPLETE"
    assert row["engine_basis"] is None
    assert row["input_fp_hash"] is None


# ── adapter path ──

def test_adapter_write_and_stale(tmp_path):
    cfg = {"SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    adapter = SQLiteAdapter(cfg)
    # create schema via migration on adapter path
    conn = __import__("sqlite3").connect(str(adapter._path))
    MIG.apply_migration(conn)
    conn.close()
    repo = ContentGateRunRepository(adapter)
    repo.insert_run(_sample_run(run_id="ar1"))
    got = repo.get_run("ar1")
    assert got is not None
    rows = repo.lookup_stale("loan-repayment-calculator", H2)
    assert len(rows) == 1
    assert rows[0]["effective_status"] == V.STALE


def test_observation_mode_remains_read_only():
    # writer module must not import storage write path
    import content.calculator.writer as W
    src = (ROOT / "content" / "calculator" / "writer.py").read_text(encoding="utf-8")
    assert "content_gate.storage" not in src or "write_run" not in src
    assert "ContentGateRunRepository" not in src
    # build_content_observation does not write
    assert "write_run" not in src
    assert callable(W.build_content_observation)
