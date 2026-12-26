# -*- coding: utf-8 -*-
"""CALCMATE-DEPLOY-FREEZE-WRITE-GUARD-IMPLEMENT-01 — 배포 동결 중 운영 _site 쓰기 차단.

운영 _site 경로(site_snapshot.PRODUCTION_SITE_DIR)는 tmp_path 아래로 바꾸고, 동결 표식은
CALCMATE_DEPLOY_FREEZE_MARKER로 tmp_path에만 만든다 — 실제 저장소 _site·DB·표식은 건드리지 않는다.
"""
import runpy
import sys
from pathlib import Path

import pytest

from modules import deploy_freeze, site_snapshot
from modules.site_snapshot import SiteWriteFrozenError, write_site_snapshot

ROOT = Path(__file__).resolve().parent.parent
REBUILD_SCRIPT = ROOT / "scripts" / "_rebuild_site.py"
CALC = {"id": "calc_1", "slug": "fake-slug"}
FILES = {"index.html": "<html></html>", "style.css": "a{}", "script.js": "var x=1;"}


@pytest.fixture
def prod_root(tmp_path, monkeypatch):
    """운영 저장소 루트 역할의 tmp 디렉터리 — 그 아래 data/workspace/_site가 '운영 _site'."""
    root = tmp_path / "prod"
    monkeypatch.setattr(site_snapshot, "PRODUCTION_SITE_DIR", (root / "data" / "workspace" / "_site").resolve())
    return root


@pytest.fixture
def frozen(tmp_path, monkeypatch):
    marker = tmp_path / "DEPLOY_FREEZE"
    marker.write_text("frozen\n", encoding="utf-8")
    monkeypatch.setenv(deploy_freeze.MARKER_ENV, str(marker))


@pytest.fixture
def unfrozen(tmp_path, monkeypatch):
    monkeypatch.setattr(deploy_freeze, "DEFAULT_MARKER", tmp_path / "absent")


def _boom(*_a, **_k):
    raise AssertionError("동결 차단 이후에는 호출되면 안 된다")


# ── A. 공통 writer ───────────────────────────────────────────────────────────

def test_writer_blocks_production_site_when_frozen(frozen, prod_root):
    with pytest.raises(SiteWriteFrozenError) as ei:
        write_site_snapshot({"_root": str(prod_root)}, CALC, FILES)
    assert ei.value.code == "DEPLOY_FROZEN"
    assert not (prod_root / "data").exists(), "차단 시 디렉터리도 만들면 안 된다"


def test_writer_fail_closed_when_marker_check_errors(prod_root, monkeypatch):
    def _raise():
        raise OSError("marker check failed")
    monkeypatch.setattr(deploy_freeze, "marker_path", _raise)
    with pytest.raises(SiteWriteFrozenError):
        write_site_snapshot({"_root": str(prod_root)}, CALC, FILES)
    assert not (prod_root / "data").exists()


def test_writer_allows_non_production_path_when_frozen(frozen, prod_root, tmp_path):
    other = tmp_path / "isolated"
    out = write_site_snapshot({"_root": str(other)}, CALC, FILES)
    assert (Path(out) / "script.js").read_text(encoding="utf-8") == "var x=1;"


def test_writer_unchanged_when_not_frozen(unfrozen, prod_root):
    out = write_site_snapshot({"_root": str(prod_root)}, CALC, FILES)
    assert Path(out) == site_snapshot.PRODUCTION_SITE_DIR / "fake-slug"
    assert {p.name for p in Path(out).iterdir()} == {"index.html", "style.css", "script.js"}


def test_production_site_dir_default_is_repo_site():
    assert site_snapshot.PRODUCTION_SITE_DIR == (ROOT / "data" / "workspace" / "_site").resolve()


# ── B. 직접 재빌드(scripts/_rebuild_site.py) ────────────────────────────────

def _load_rebuild_main():
    ns = runpy.run_path(str(REBUILD_SCRIPT), run_name="rebuild_under_test")
    return ns["main"]


def test_rebuild_main_blocked_before_any_lookup_when_frozen(frozen, prod_root, monkeypatch):
    import modules.config_loader as config_loader
    monkeypatch.setattr(config_loader, "load_config", _boom)
    main = _load_rebuild_main()
    result = main(repo=type("R", (), {"get_all": _boom})())       # site_dir=None → 운영 _site
    assert result["frozen"] is True and result["calcs"] == []
    assert not (prod_root / "data").exists()


def test_rebuild_main_blocked_for_explicit_production_dir(frozen, prod_root):
    main = _load_rebuild_main()
    result = main(repo=type("R", (), {"get_all": _boom})(), site_dir=site_snapshot.PRODUCTION_SITE_DIR)
    assert result["frozen"] is True


def test_rebuild_cli_exits_nonzero_when_frozen(frozen, prod_root, monkeypatch):
    import modules.config_loader as config_loader
    monkeypatch.setattr(config_loader, "load_config", _boom)
    monkeypatch.setattr(sys, "argv", [str(REBUILD_SCRIPT)])      # pytest 인자가 스크립트 인자로 읽히지 않게
    with pytest.raises(SystemExit) as ei:
        runpy.run_path(str(REBUILD_SCRIPT), run_name="__main__")
    assert ei.value.code == 1
    assert not (prod_root / "data").exists()


# ── C. API 호출부 — 차단이 성공으로 바뀌지 않는다 ─────────────────────────────

@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient
    from api.main import app
    from api.auth.dependencies import require_admin
    from api.auth.models import CurrentUser, Role
    app.dependency_overrides[require_admin] = lambda: CurrentUser(id="t-admin", role=Role.ADMIN, authenticated=True)
    yield TestClient(app)
    app.dependency_overrides.pop(require_admin, None)


@pytest.fixture
def real_build_path(prod_root, monkeypatch):
    """실제 build_calculator()가 실제 write_site_snapshot()까지 가도록 앞단 게이트만 통과시킨다."""
    import api.services.calculator_service as svc
    import modules.app_generator as AG
    import modules.review_center as RC

    class _Repo:
        def get_by_slug(self, slug):
            return dict(CALC) if slug == CALC["slug"] else None

    monkeypatch.setattr(svc, "_repo_and_cfg", lambda: (_Repo(), {"_root": str(prod_root)}))
    monkeypatch.setattr(svc, "_registry", lambda: {CALC["slug"]: {}})
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg, calc: {})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg: {**FILES, "_formula_valid": True, "_formula_msg": "OK"})
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "ok", []))
    monkeypatch.setattr(RC, "pre_build_qa", lambda calc, cfg, prev_files=None, files=None: [{"step": 1, "passed": True, "skipped": False}])
    return svc


def test_build_api_reports_freeze_not_success(frozen, real_build_path, client, prod_root):
    body = client.post(f"/api/calculators/{CALC['slug']}/build").json()
    assert body["success"] is True                     # 차단도 200 envelope(기존 Build 계약)
    assert body["data"]["ok"] is False and body["data"]["stage"] == "freeze"
    assert body["data"]["snapshot_dir"] is None
    assert not (prod_root / "data").exists()


def test_build_api_unfrozen_still_writes(unfrozen, real_build_path, client, prod_root):
    body = client.post(f"/api/calculators/{CALC['slug']}/build").json()
    assert body["data"]["ok"] is True
    assert (site_snapshot.PRODUCTION_SITE_DIR / "fake-slug" / "index.html").is_file()


def test_review_approve_api_blocked_when_frozen(frozen, real_build_path, client, prod_root, monkeypatch):
    import api.services.review_approval_store as store_mod
    monkeypatch.setattr(store_mod, "get_review_approval_store", _boom)
    body = client.post(f"/api/calculators/{CALC['slug']}/review/approve").json()
    assert body["data"]["ok"] is False and body["data"]["blocked_reason"] == deploy_freeze.FROZEN_MESSAGE
    assert not (prod_root / "data").exists()


def test_preview_save_api_reports_build_freeze(frozen, client, monkeypatch):
    import api.services.calculator_service as svc

    def _save(job_id, slug):
        raise SiteWriteFrozenError(deploy_freeze.FROZEN_MESSAGE)   # save_app 뒤 build_calculator에서 발생
    monkeypatch.setattr(svc, "save_calculator_preview", _save)
    body = client.post("/api/calculators/generate/preview/job-1/save", json={"slug": "fake-slug"}).json()
    assert body["data"]["build"] == {"ok": False, "stage": "freeze",
                                     "message": deploy_freeze.FROZEN_MESSAGE, "snapshot_dir": None}
    assert "freeze" in body["data"]["message"]
