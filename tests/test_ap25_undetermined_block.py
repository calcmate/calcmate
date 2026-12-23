# -*- coding: utf-8 -*-
"""AP-2.5: UNDETERMINED 엔진 패리티가 READY 승격·배포를 차단하는지 검증."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pytest
from fastapi.testclient import TestClient

pytestmark = pytest.mark.usefixtures("direct_push_allowed")  # AP-3.9-B: 차단 뒤쪽 검사 시험

_ROOT = Path(__file__).resolve().parent.parent
ADMIN_TOKEN = "ap25-admin-token"
VIEWER_TOKEN = "ap25-viewer-token"

UNDETERMINED_PARITY = {"status": "UNDETERMINED", "reason": "NO_GT_REGISTERED", "blocking": False}


@pytest.fixture(autouse=True)
def _isolated_tokens(monkeypatch):
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_VIEWER", VIEWER_TOKEN)
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_ADMIN", ADMIN_TOKEN)
    from api.auth.service import clear_audit_events
    clear_audit_events()
    yield
    clear_audit_events()


@pytest.fixture(autouse=True)
def _freeze_marker(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.deploy_freeze.DEFAULT_MARKER", tmp_path / "no-freeze")


@pytest.fixture(autouse=True)
def _review_store():
    import api.services.review_approval_store as m
    m._store = None
    yield
    m._store = None


def _client():
    from api.main import app
    return TestClient(app)


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_deploy_blocked_when_engine_parity_undetermined(monkeypatch):
    import api.services.calculator_service as svc
    from tests.test_build_deploy_calculator import _patch_common

    _patch_common(
        monkeypatch,
        {"status": "READY", "source": "app_factory"},
        generate_calculator_result={
            "index.html": "<!DOCTYPE html><html lang=\"ko\"><head><title>t</title></head><body><input id=\"a\"><button onclick=\"c()\">계산</button><script>function c(){}</script></body></html>", "style.css": "", "script.js": "x",
            "_formula_valid": True, "_formula_msg": "OK",
        },
        qa_steps=[{"step": 1, "label": "s", "passed": True, "skipped": False, "detail": "OK"}],
        write_snapshot_spy=lambda cfg, calc, files: "/fake/_site/fake-slug",
        approved=True,
    )
    monkeypatch.setattr(
        "modules.engine_parity.run_engine_parity_advisory",
        lambda slug, js: dict(UNDETERMINED_PARITY),
    )
    result = svc.deploy_calculator("fake-slug")
    assert result["ok"] is False
    assert result["stage"] == "parity"
    assert "UNDETERMINED" in result["blocked_reason"]
