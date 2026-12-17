# -*- coding: utf-8 -*-
"""tests/test_content_gate_w6_skip_policy.py — W6: skip_policies 연결 검증."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.content_gate.verdict as V
from content.calculator.writer import build_content_observation


def _skip_policy():
    return {
        "policy_ref": "sp-1", "gate_id": "G-LEGAL-CURRENT", "scope": ["w6-slug"],
        "reason": "empty ssot", "approved_by": "op", "approved_at": "2026-01-01",
        "revoked": 0, "counts_as_satisfied": 1, "valid_until": "2099-12-31",
    }


def test_w6_skip_policy_makes_g_legal_skipped(monkeypatch):
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.law_ssot.get_ssot_version", lambda slug: None)
    monkeypatch.setattr(V, "determine_ssot_status", lambda *a, **k: ("REGISTERED_EMPTY", []))
    r = build_content_observation(
        {"slug": "w6-slug", "id": "1"}, "<p>test</p>", [], None,
        skip_policy=_skip_policy(), now_iso="2026-06-01T00:00:00Z",
    )
    gates = r["gates"]
    legal = [g for g in gates if g["gate_id"] == "G-LEGAL-CURRENT"][0]
    assert legal["status"] == "SKIPPED"
    assert legal.get("policy_ref") == "sp-1"


def test_w6_no_skip_policy_keeps_not_checked(monkeypatch):
    monkeypatch.setattr("modules.law_ssot.get_slug_entry", lambda slug: {})
    monkeypatch.setattr("modules.law_ssot.get_ssot_version", lambda slug: None)
    monkeypatch.setattr(V, "determine_ssot_status", lambda *a, **k: ("REGISTERED_EMPTY", []))
    r = build_content_observation(
        {"slug": "w6-slug", "id": "1"}, "<p>test</p>", [], None,
    )
    legal = [g for g in r["gates"] if g["gate_id"] == "G-LEGAL-CURRENT"][0]
    assert legal["status"] == "NOT_CHECKED"


def test_storage_get_skip_policy_roundtrip(tmp_path):
    import sqlite3
    from modules.content_gate import store as CGS
    db = tmp_path / "t.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(__import__("scripts.migrate_content_gate_storage", fromlist=["SKIP_POLICIES_DDL"]).SKIP_POLICIES_DDL)
    conn.execute(
        "INSERT INTO skip_policies (policy_ref, gate_id, scope_json, reason, approved_by, approved_at, valid_until, revoked, counts_as_satisfied, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        ("sp-2", "G-LEGAL-CURRENT", '["w6-slug"]', "r", "op", "2026-01-01", "2099-12-31", 0, 1, "2026-01-01", "2026-01-01"),
    )
    conn.commit()
    conn.close()
    pol = CGS.get_skip_policy(str(db), "w6-slug")
    assert pol is not None
    assert pol["policy_ref"] == "sp-2"
    assert CGS.get_skip_policy(str(db), "other-slug") is None