# -*- coding: utf-8 -*-
"""tests/test_fastapi_settings_health.py — STEP 18-M Settings/Health 조회 API 검증.

전부 READ-ONLY. Settings에는 Blog Schedule 외 쓰기 endpoint가 없어야 하고,
Health details는 외부 서비스를 호출하지 않고 로컬 상태만 조회해야 한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient

# STEP 18-N: route 순회 로직은 tests/_route_utils.py 하나에만 두고 재사용한다
# (여러 테스트 파일에 중복 구현하지 않는다).
from _route_utils import EXPECTED_WRITE_ROUTES, write_routes


def _client():
    from api.main import app
    return TestClient(app)


# ── Settings 조회 ────────────────────────────────────────────────────────

def test_get_all_settings():
    r = _client().get("/api/settings")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    for section in ("BLOG_SCHEDULE", "PUBLISH_SCHEDULE", "CALC_WEBAPP_SCHEDULE", "CONTENT_SYNC"):
        assert section in body["data"]


def test_get_settings_blog_schedule():
    r = _client().get("/api/settings/BLOG_SCHEDULE")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert "enabled" in body["data"]
    assert "mode" in body["data"]
    assert "publish_slots" in body["data"]


def test_get_settings_calc_webapp_schedule():
    r = _client().get("/api/settings/CALC_WEBAPP_SCHEDULE")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert "enabled" in body["data"]


def test_get_settings_content_sync():
    r = _client().get("/api/settings/CONTENT_SYNC")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert "enabled" in body["data"]


def test_get_settings_publish_schedule():
    r = _client().get("/api/settings/PUBLISH_SCHEDULE")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert "enabled" in body["data"]


def test_get_settings_rejects_unknown_section():
    r = _client().get("/api/settings/NOT_A_REAL_SECTION")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is False
    assert body["error"]["code"] == "SECTION_NOT_ALLOWED"


def test_settings_has_only_the_general_write_endpoint():
    """§2: Blog Schedule PATCH(/api/scheduler/blog/config)는 여전히 이 라우터 밖에 있다.
    이 라우터(/api/settings) 하위에서는 STEP 4-F의 PATCH /general과 STEP P2-14의
    PATCH /image-google 2개만 쓰기가 허용되며, 그 외 어떤 section도 PATCH/PUT/
    POST로 수정할 수 없어야 한다."""
    from api.main import app
    write_paths = write_routes(app, prefix="/api/settings")
    expected = sorted(r for r in EXPECTED_WRITE_ROUTES if r[0].startswith("/api/settings"))
    assert write_paths == expected, (
        f"/api/settings 하위 쓰기 endpoint가 예상과 다름: {write_paths}"
    )


def test_settings_does_not_leak_secret_suffixed_keys():
    """ConfigService의 기존 마스킹 규칙(_KEY/_TOKEN/_PASSWORD/_SECRET)이 그대로 적용되는지
    구조적으로 확인 — 4개 section 자체에는 원래 secret 키가 없지만, 마스킹 함수 재사용을
    보장하기 위해 ConfigService.get_section 경로를 그대로 쓰는지 확인한다."""
    from api.services.config_service import ConfigService
    import api.routers.settings as settings_module
    assert settings_module.ConfigService is ConfigService



# ── Health ───────────────────────────────────────────────────────────────

def test_get_health():
    r = _client().get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"


def test_get_health_details():
    r = _client().get("/api/health/details")
    assert r.status_code == 200
    body = r.json()
    assert body["success"] is True
    data = body["data"]
    assert data["application"]["fastapi"] == "healthy"
    from api.services.worker_manager import _WORKER_NAMES
    for name in _WORKER_NAMES:
        assert name in data["schedulers"]
        for key in ("enabled", "running", "thread_alive"):
            assert key in data["schedulers"][name]
    for name in ("database", "config", "registry", "labor_af", "pipeline_log"):
        assert name in data["data"]
        assert isinstance(data["data"][name], bool)


def test_health_details_matches_real_data_file_existence():
    """실제 프로젝트 루트 파일 존재 여부와 API 응답이 일치하는지 확인(하드코딩된
    해시나 boolean이 아니라 실제 Path.exists()를 반영해야 한다)."""
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    expected = {
        "database": (root / "data" / "blog_auto.db").exists(),
        "config": (root / "config" / "config.yaml").exists(),
        "registry": (root / "docs" / "registry_auto.yaml").exists(),
        "labor_af": (root / "docs" / "registry" / "labor_af.yaml").exists(),
        "pipeline_log": (root / "data" / "logs" / "pipeline.log").exists(),
    }
    r = _client().get("/api/health/details")
    data = r.json()["data"]["data"]
    for name, exists in expected.items():
        assert data[name] is exists


def test_health_details_no_write_endpoints():
    """STEP S3: /api/health/external/run(POST)이 require_admin() 뒤에서 정당하게
    추가되어, 더 이상 /api/health 하위 write endpoint가 0개는 아니다 — 그 하나
    외에는 여전히 쓰기 endpoint가 없어야 한다(details/external은 GET만)."""
    from api.main import app
    write_paths = write_routes(app, prefix="/api/health")
    assert write_paths == [("/api/health/external/run", "POST")]


def test_health_details_does_not_call_external_services(monkeypatch):
    """외부 서비스 호출 함수가 절대 호출되지 않는지 확인. requests 모듈 자체를
    막아서, 만에 하나 외부 HTTP 호출이 섞여 있으면 즉시 실패하도록 한다."""
    import requests

    def _boom(*a, **kw):
        raise AssertionError("health/details가 외부 HTTP 호출을 시도했다")

    monkeypatch.setattr(requests, "get", _boom)
    monkeypatch.setattr(requests, "post", _boom)

    r = _client().get("/api/health/details")
    assert r.status_code == 200
    assert r.json()["success"] is True
