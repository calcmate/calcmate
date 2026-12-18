# -*- coding: utf-8 -*-
"""tests/test_content_gate_w9_build.py — W9 Build 경로 재평가 트리거 통합 검증."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest


def _setup_build(monkeypatch):
    from api.services import site_rebuild_service as SRS

    monkeypatch.setattr("modules.deploy_freeze.is_frozen", lambda: False)
    v3e = {"source": "app_factory", "status": "READY"}
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {"demo-slug": v3e})
    monkeypatch.setattr(
        "api.services.calculator_service._get_calc_or_raise",
        lambda slug: ({"slug": slug}, {"demo-slug": v3e}, {"_root": str(ROOT)}),
    )
    return SRS


def test_build_blocked_when_stale_verdict_with_hash(monkeypatch):
    from api.services.site_rebuild_service import SiteRebuildError

    SRS = _setup_build(monkeypatch)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_needs_reevaluation", lambda *a, **k: True)

    h = "a" * 64
    with pytest.raises(SiteRebuildError) as ei:
        SRS.rebuild_site("demo-slug", current_fp_hash=h)
    assert "re-evaluation" in str(ei.value)


def test_build_blocked_when_missing_verdict_with_hash(monkeypatch):
    from api.services.site_rebuild_service import SiteRebuildError

    SRS = _setup_build(monkeypatch)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_needs_reevaluation", lambda *a, **k: True)

    h = "b" * 64
    with pytest.raises(SiteRebuildError) as ei:
        SRS.rebuild_site("demo-slug", current_fp_hash=h)
    assert "re-evaluation" in str(ei.value)


def test_build_blocked_when_verdict_not_accepted_without_hash(monkeypatch):
    from api.services.site_rebuild_service import SiteRebuildError

    SRS = _setup_build(monkeypatch)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_ready_ok", lambda *a, **k: False)

    with pytest.raises(SiteRebuildError) as ei:
        SRS.rebuild_site("demo-slug")
    assert "content gate" in str(ei.value)


def test_build_needs_reevaluation_not_triggered_without_hash(monkeypatch):
    # Without a supplied hash, needs_reevaluation must NOT be called (backward compat).
    from api.services.site_rebuild_service import SiteRebuildError

    SRS = _setup_build(monkeypatch)
    calls = {"n": 0}

    def _spy(*a, **k):
        calls["n"] += 1
        return True

    monkeypatch.setattr("modules.content_gate.storage.content_gate_needs_reevaluation", _spy)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_ready_ok", lambda *a, **k: True)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_transition_allowed", lambda *a, **k: True)

    # Mock downstream to avoid real rebuild
    monkeypatch.setattr("api.services.calculator_service.pre_build_qa" if False else "modules.review_center.pre_build_qa", lambda *a, **k: [])
    monkeypatch.setattr("api.services.site_rebuild_service._runner", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": ""})())

    try:
        SRS.rebuild_site("demo-slug")
    except Exception:
        pass
    assert calls["n"] == 0, "needs_reevaluation must not be called without a supplied hash"