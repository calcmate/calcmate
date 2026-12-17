# -*- coding: utf-8 -*-
"""tests/test_content_gate_evidence.py — 증거 무결성 대조 focused tests."""
import hashlib
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.content_gate import evidence as E
from modules.content_gate import storage as CGS
from modules.content_gate import store as CGST
from adapters.db.sqlite_adapter import SQLiteAdapter
from repositories.content_review_repository import ContentReviewRepository
from repositories.content_gate_run_repository import ContentGateRunRepository
import importlib.util

_SPEC = importlib.util.spec_from_file_location(
    "migrate_content_gate_storage", ROOT / "scripts" / "migrate_content_gate_storage.py")
MIG = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(MIG)

H = "a" * 64


def _make_file(tmp_path, content=b"hello evidence"):
    p = tmp_path / "ev.txt"
    p.write_bytes(content)
    return p, hashlib.sha256(content).hexdigest()


def test_ok_direct(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence(str(p), h)
    assert r.ok is True
    assert str(r) == E.V.EVIDENCE_OK if hasattr(E, "V") else str(r) == "OK"
    assert bool(r) is True
    assert r.status == "OK"
    assert r.reason_code == ""


def test_integrity_failure_direct(tmp_path):
    p, h = _make_file(tmp_path)
    wrong = "b" * 64
    r = E.verify_evidence(str(p), wrong)
    assert r.ok is False
    assert str(r) == "EVIDENCE_INTEGRITY_FAILED"
    assert bool(r) is False


def test_missing_file(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence(str(tmp_path / "nope.txt"), h)
    assert r.ok is False
    assert str(r) == "EVIDENCE_MISSING"


def test_missing_bad_hash(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence(str(p), "notahash")
    assert r.ok is False
    assert str(r) == "EVIDENCE_MISSING"


def test_missing_none_ref(tmp_path):
    r = E.verify_evidence(None, H)
    assert r.ok is False
    assert str(r) == "EVIDENCE_MISSING"


def test_ok_kwargs(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence(evidence_ref=str(p), evidence_sha256=h)
    assert r.ok is True
    assert str(r) == "OK"


def test_ok_dict_row(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence({"evidence_ref": str(p), "evidence_sha256": h})
    assert r.ok is True


def test_storage_reexport(tmp_path):
    p, h = _make_file(tmp_path)
    r = CGS.verify_evidence(str(p), h)
    assert r.ok is True
    r2 = CGS.verify_evidence(str(p), "b" * 64)
    assert str(r2) == "EVIDENCE_INTEGRITY_FAILED"
    r3 = CGS.verify_evidence(str(tmp_path / "nope.txt"), h)
    assert str(r3) == "EVIDENCE_MISSING"


def test_store_reexport(tmp_path):
    p, h = _make_file(tmp_path)
    r = CGST.verify_evidence(str(p), h)
    assert r.ok is True


def test_result_equality(tmp_path):
    p, h = _make_file(tmp_path)
    r = E.verify_evidence(str(p), h)
    assert r == "OK"
    assert r == True
    rf = E.verify_evidence(str(p), "b" * 64)
    assert rf == "EVIDENCE_INTEGRITY_FAILED"
    assert rf == False
    rm = E.verify_evidence(str(tmp_path / "nope.txt"), h)
    assert rm == "EVIDENCE_MISSING"


def test_repository_review_ok(tmp_path):
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    conn.execute(
        "INSERT INTO content_reviews (review_id, slug, bound_input_fp_hash, bound_review_items_hash, "
        "decision, reviewer, reviewed_at, created_at, evidence_ref, evidence_sha256) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("r1", "s", H, "b" * 64, "APPROVE", "u", "2026-01-01", "2026-01-01", None, None))
    p, h = _make_file(tmp_path)
    conn.execute("UPDATE content_reviews SET evidence_ref=?, evidence_sha256=? WHERE review_id=?",
                 (str(p), h, "r1"))
    conn.commit()
    conn.close()

    cfg = {"SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    adapter = SQLiteAdapter(cfg)
    repo = ContentReviewRepository(adapter)
    r = repo.verify_evidence("r1")
    assert r.ok is True
    assert str(r) == "OK"


def test_repository_review_integrity_failure(tmp_path):
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    p, h = _make_file(tmp_path)
    conn.execute(
        "INSERT INTO content_reviews (review_id, slug, bound_input_fp_hash, bound_review_items_hash, "
        "decision, reviewer, reviewed_at, created_at, evidence_ref, evidence_sha256) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("r1", "s", H, "b" * 64, "APPROVE", "u", "2026-01-01", "2026-01-01", str(p), "c" * 64))
    conn.commit()
    conn.close()
    cfg = {"SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    adapter = SQLiteAdapter(cfg)
    repo = ContentReviewRepository(adapter)
    r = repo.verify_evidence("r1")
    assert str(r) == "EVIDENCE_INTEGRITY_FAILED"


def test_repository_review_missing(tmp_path):
    db = tmp_path / "cg.db"
    conn = sqlite3.connect(str(db))
    MIG.apply_migration(conn)
    conn.execute(
        "INSERT INTO content_reviews (review_id, slug, bound_input_fp_hash, bound_review_items_hash, "
        "decision, reviewer, reviewed_at, created_at, evidence_ref, evidence_sha256) VALUES (?,?,?,?,?,?,?,?,?,?)",
        ("r1", "s", H, "b" * 64, "APPROVE", "u", "2026-01-01", "2026-01-01", str(tmp_path / "nope.txt"), H))
    conn.commit()
    conn.close()
    cfg = {"SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    adapter = SQLiteAdapter(cfg)
    repo = ContentReviewRepository(adapter)
    r = repo.verify_evidence("r1")
    assert str(r) == "EVIDENCE_MISSING"


def test_adapter_content_gate_run_repo_passthrough(tmp_path):
    # ensure ContentGateRunRepository.verify_evidence works for direct ref/hash
    p, h = _make_file(tmp_path)
    cfg = {"SQLITE_PATH": "cg.db", "_root": str(tmp_path)}
    adapter = SQLiteAdapter(cfg)
    repo = ContentGateRunRepository(adapter)
    r = repo.verify_evidence(evidence_ref=str(p), evidence_sha256=h)
    assert r.ok is True
    r2 = repo.verify_evidence(str(p), "b" * 64)
    assert str(r2) == "EVIDENCE_INTEGRITY_FAILED"
    r3 = repo.verify_evidence(str(tmp_path / "nope.txt"), h)
    assert str(r3) == "EVIDENCE_MISSING"

