# -*- coding: utf-8 -*-
"""tests/test_content_gate_w7_build_blocking.py — W7 Build 차단 통합 검증."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest


def test_build_blocked_when_content_gate_not_ok(monkeypatch):
    from api.services import site_rebuild_service as SRS
    from api.services.site_rebuild_service import SiteRebuildError

    # 동결 해제
    monkeypatch.setattr("modules.deploy_freeze.is_frozen", lambda: False)
    # registry: READY app_factory entry
    v3e = {"source": "app_factory", "status": "READY"}
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {"demo-slug": v3e})
    # calc + cfg
    monkeypatch.setattr(
        "api.services.calculator_service._get_calc_or_raise",
        lambda slug: ({"slug": slug}, {"demo-slug": v3e}, {"_root": str(ROOT)}),
    )
    # content gate 차단
    monkeypatch.setattr("modules.content_gate.storage.content_gate_ready_ok", lambda *a, **k: False)

    with pytest.raises(SiteRebuildError) as ei:
        SRS.rebuild_site("demo-slug")
    assert "content gate" in str(ei.value)