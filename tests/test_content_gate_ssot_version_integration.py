# -*- coding: utf-8 -*-
"""tests/test_content_gate_ssot_version_integration.py — U-2d integration: ssot_version in input_fingerprint."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from content.calculator.writer import build_content_observation


def _ctx():
    return {
        "verified_examples": [{"inputs": {"principal": 1}, "result": {"m": 2}}],
        "engine_provenance": {"hash": "a" * 64, "reason": None},
    }


def test_ssot_version_propagated_for_slug_with_version():
    r = build_content_observation(
        {"slug": "weekly-holiday-allowance", "id": "1"}, "<p>test</p>", [], _ctx()
    )
    assert r["input_fingerprint_reason"] is None
    fp = r["input_fingerprint"]
    assert fp is not None
    assert fp["ssot_version"] == "2026-08-17"


def test_ssot_version_none_for_slug_without_content_ssot():
    r = build_content_observation(
        {"slug": "freelancer-tax-3p3", "id": "2"}, "<p>test</p>", [], _ctx()
    )
    assert r["input_fingerprint_reason"] is None
    fp = r["input_fingerprint"]
    assert fp is not None
    assert fp["ssot_version"] is None


def test_ssot_version_none_when_law_ssot_returns_none(monkeypatch):
    import modules.law_ssot as LS
    monkeypatch.setattr(LS, "get_ssot_version", lambda slug: None)
    r = build_content_observation(
        {"slug": "weekly-holiday-allowance", "id": "1"}, "<p>test</p>", [], _ctx()
    )
    fp = r["input_fingerprint"]
    assert fp is not None
    assert fp["ssot_version"] is None