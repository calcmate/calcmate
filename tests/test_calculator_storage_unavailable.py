# -*- coding: utf-8 -*-
"""D3 P0-1: calculators 저장소 조회 실패(STORAGE_ERROR)를 빈 목록·NOT_FOUND·중복 없음·삭제 성공·
일반 AI 실패로 위장하지 않는지 검증한다. 503/감사 책임 경계와 저장 후 Build 분리도 함께 본다.

운영 DB·Sheets·큐·설정 파일을 쓰지 않는다. SQLite는 tmp_path 아래 임시 파일만 쓰고,
저장소 장애는 "DB 파일 없음/테이블 없음"(실제 sqlite3.OperationalError) 또는 명시적 대역으로 만든다.
"""
import sqlite3
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from adapters.db.policy import StorageUnavailableError
from adapters.db.sqlite_first_adapter import CalculatorSQLiteFirstAdapter
from repositories.calculator_repository import CalculatorRepository

ADMIN_TOKEN = "p0-storage-admin-token"
SLUG = "p0-storage-calc"
REG = {SLUG: {"source": "app_factory", "status": "READY", "category": "x"}}


class _FakeSheets:
    def __getattr__(self, name):
        def _f(*a, **k):
            raise AssertionError(f"Sheets 접근 금지: {name}")
        return _f


def _cfg(tmp_path, db="p0_calc.db"):
    return {"DB_ADAPTER": "dual", "SQLITE_PATH": db, "_root": str(tmp_path)}


def _adapter(cfg):
    a = CalculatorSQLiteFirstAdapter(cfg)
    a._sheets = _FakeSheetsAdapterBlock()
    return a


class _FakeSheetsAdapterBlock(_FakeSheets):
    pass


def _make_table(cfg, rows=()):
    path = Path(cfg["_root"]) / cfg["SQLITE_PATH"]
    conn = sqlite3.connect(str(path))
    try:
        conn.execute('CREATE TABLE IF NOT EXISTS "calculators" ("id" TEXT, "slug" TEXT, "name" TEXT, '
                     '"status" TEXT, "template_id" TEXT, "published_url" TEXT, "updated_at" TEXT)')
        for r in rows:
            conn.execute('INSERT INTO "calculators" (id, slug, name, status) VALUES (?,?,?,?)',
                         (r["id"], r["slug"], r.get("name", ""), r.get("status", "active")))
        conn.commit()
    finally:
        conn.close()


# ── 1. Adapter: FOUND / EMPTY / STORAGE_ERROR ─────────────────────────────
def test_adapter_found(tmp_path):
    cfg = _cfg(tmp_path)
    _make_table(cfg, [{"id": "c1", "slug": "a"}, {"id": "c2", "slug": "b"}])
    a = _adapter(cfg)
    assert {r["slug"] for r in a.get_all("calculators")} == {"a", "b"}
    assert [r["id"] for r in a.get_where("calculators", {"slug": "b"})] == ["c2"]
    assert len(a.get_all_strict("calculators")) == 2
    assert len(a.get_where_strict("calculators", {"slug": "a"})) == 1


def test_adapter_empty_is_not_error(tmp_path):
    cfg = _cfg(tmp_path)
    _make_table(cfg)
    a = _adapter(cfg)
    assert a.get_all("calculators") == []
    assert a.get_where("calculators", {"slug": "zz"}) == []


@pytest.mark.parametrize("method", ["get_all", "get_where", "get_all_strict", "get_where_strict"])
def test_adapter_missing_db_raises_storage_unavailable(tmp_path, method):
    a = _adapter(_cfg(tmp_path, "does_not_exist.db"))
    args = ("calculators",) if method.startswith("get_all") else ("calculators", {"slug": "x"})
    with pytest.raises(StorageUnavailableError) as ei:
        getattr(a, method)(*args)
    assert ei.value.cause_type == "OperationalError"
    assert ei.value.after_write is False
    assert not (tmp_path / "does_not_exist.db").exists()   # 조회가 DB 파일을 만들지 않음


def test_adapter_missing_table_raises_storage_unavailable(tmp_path):
    cfg = _cfg(tmp_path)
    conn = sqlite3.connect(str(tmp_path / cfg["SQLITE_PATH"]))
    conn.execute("CREATE TABLE other (x TEXT)")
    conn.commit()
    conn.close()
    with pytest.raises(StorageUnavailableError):
        _adapter(cfg).get_all("calculators")


def test_repository_propagates_storage_error(tmp_path):
    repo = CalculatorRepository(_adapter(_cfg(tmp_path, "nope.db")))
    with pytest.raises(StorageUnavailableError):
        repo.get_all()
    with pytest.raises(StorageUnavailableError):
        repo.get_by_slug("x")


# ── 2. API: 503 + fail 봉투, 404(NOT_FOUND)와 구분 ──────────────────────────
@pytest.fixture
def api(monkeypatch, tmp_path):
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_ADMIN", ADMIN_TOKEN)
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    monkeypatch.setattr("modules.deploy_freeze.DEFAULT_MARKER", tmp_path / "no-freeze")
    from api.auth.service import clear_audit_events, get_audit_events
    from api.services import calculator_service as CS
    from modules import app_factory as AF

    state = {"repo": None, "cfg": _cfg(tmp_path)}
    monkeypatch.setattr(CS, "_repo_and_cfg", lambda: (state["repo"], dict(state["cfg"])))
    monkeypatch.setattr(CS, "_registry", lambda: dict(REG))
    monkeypatch.setattr(CS, "load_config", lambda: dict(state["cfg"]))
    with CS._delete_lock:
        CS._delete_tokens.clear()
    with CS._orphan_recovery_lock:
        CS._orphan_recovery_tokens.clear()
    clear_audit_events()

    def set_db(rows=None, broken=False):
        cfg = _cfg(tmp_path, "broken.db" if broken else "p0_calc.db")
        if not broken:
            _make_table(cfg, rows or [])
        state["cfg"] = cfg
        state["repo"] = CalculatorRepository(_adapter(cfg))
        return state["repo"]

    from api.main import app
    client = TestClient(app, raise_server_exceptions=False)
    yield {"client": client, "set_db": set_db, "state": state, "CS": CS, "AF": AF,
           "audits": get_audit_events, "tmp": tmp_path}
    clear_audit_events()


def _h():
    return {"Authorization": f"Bearer {ADMIN_TOKEN}"}


def _assert_503(r, after_write=None):
    assert r.status_code == 503, r.text
    body = r.json()
    assert body["success"] is False and body["data"] is None
    assert body["error"]["code"] == "STORAGE_UNAVAILABLE"
    assert set(body) == {"success", "data", "error", "request_id"}   # 기존 fail() 봉투 그대로
    if after_write is True:
        assert "다시 시도하지 말고" in body["error"]["message"]
    if after_write is False:
        assert "변경된 것은 없습니다" in body["error"]["message"]
    return body


def _audit_results(api, action):
    return [e.result for e in api["audits"]() if e.action == action]


def test_list_storage_error_is_503_not_empty(api):
    api["set_db"](broken=True)
    _assert_503(api["client"].get("/api/calculators"), after_write=False)


def test_list_empty_is_200_empty(api):
    api["set_db"]([])
    r = api["client"].get("/api/calculators")
    assert r.status_code == 200 and r.json()["success"] is True
    assert r.json()["data"]["calculators"] == []


def test_detail_not_found_vs_storage_error(api):
    api["set_db"]([])
    r = api["client"].get(f"/api/calculators/{SLUG}")
    assert r.status_code == 200 and r.json()["error"]["code"] == "NOT_FOUND"
    api["set_db"](broken=True)
    _assert_503(api["client"].get(f"/api/calculators/{SLUG}"))


def test_delete_prepare_storage_error(api):
    api["set_db"](broken=True)
    _assert_503(api["client"].post(f"/api/calculators/{SLUG}/delete/prepare", headers=_h()),
                after_write=False)
    assert _audit_results(api, "calculator_delete_prepare") == ["storage_unavailable"]
    assert api["CS"]._delete_tokens == {}


def _prepare_token(api):
    r = api["client"].post(f"/api/calculators/{SLUG}/delete/prepare", headers=_h())
    assert r.status_code == 200 and r.json()["success"], r.text
    return r.json()["data"]["token"]


def test_delete_confirm_lookup_error_deletes_nothing(api, monkeypatch):
    api["set_db"]([{"id": "c1", "slug": SLUG}])
    token = _prepare_token(api)
    calls = []

    def fake_delete_app(cfg, slug):    # delete_app 2144줄 조회 장애(삭제 작업 전) 재현
        calls.append(slug)
        raise StorageUnavailableError(op="get_where", cause_type="OperationalError")
    monkeypatch.setattr(api["AF"], "delete_app", fake_delete_app)
    r = api["client"].post(f"/api/calculators/{SLUG}/delete/confirm", headers=_h(),
                           json={"token": token, "confirm_slug": SLUG})
    _assert_503(r, after_write=False)
    assert calls == [SLUG]
    assert api["state"]["repo"].get_by_slug(SLUG) is not None   # 아무것도 지워지지 않음
    assert _audit_results(api, "calculator_delete") == ["storage_unavailable"]


def test_delete_verify_error_is_not_success(api, monkeypatch):
    repo = api["set_db"]([{"id": "c1", "slug": SLUG}])
    token = _prepare_token(api)

    def fake_delete_app(cfg, slug):
        # 삭제는 실행됨 → 이후 검증 조회가 저장소 장애
        api["set_db"](broken=True)
        return True, "삭제"
    monkeypatch.setattr(api["AF"], "delete_app", fake_delete_app)
    r = api["client"].post(f"/api/calculators/{SLUG}/delete/confirm", headers=_h(),
                           json={"token": token, "confirm_slug": SLUG})
    body = _assert_503(r, after_write=True)
    assert "deleted" not in str(body)
    assert _audit_results(api, "calculator_delete") == ["verify_unavailable"]
    assert repo is not None


def test_status_lookup_error_no_write(api, monkeypatch):
    api["set_db"](broken=True)
    r = api["client"].post(f"/api/calculators/{SLUG}/status", headers=_h(), json={"status": "inactive"})
    _assert_503(r, after_write=False)
    assert _audit_results(api, "calculator_status_set") == ["storage_unavailable"]


def test_status_verify_error_after_write(api, monkeypatch):
    repo = api["set_db"]([{"id": "c1", "slug": SLUG, "status": "active"}])
    orig_update = repo.update
    writes = []

    def update_then_break(calc_id, data):
        orig_update(calc_id, data)
        writes.append(dict(data))
        api["set_db"](broken=True)            # 쓰기 이후 재조회만 실패
        repo._db = api["state"]["repo"]._db
    monkeypatch.setattr(repo, "update", update_then_break)
    r = api["client"].post(f"/api/calculators/{SLUG}/status", headers=_h(), json={"status": "inactive"})
    _assert_503(r, after_write=True)
    assert writes and writes[0]["status"] == "inactive"
    assert _audit_results(api, "calculator_status_set") == ["verify_unavailable"]


def test_audit_failure_does_not_mask_503(api, monkeypatch):
    import api.routers.calculators as R

    def boom(*a, **k):
        raise RuntimeError("audit sink down")
    monkeypatch.setattr(R, "record_audit_event", boom)
    api["set_db"](broken=True)
    _assert_503(api["client"].post(f"/api/calculators/{SLUG}/delete/prepare", headers=_h()))


def _broken_calc_factory(tmp_path):
    def _f(cfg):
        return _adapter(_cfg(tmp_path, "broken.db"))
    return _f


def test_orphan_prepare_storage_error(api, monkeypatch):
    monkeypatch.setattr(api["CS"], "get_calculator_storage_adapter", _broken_calc_factory(api["tmp"]))
    r = api["client"].post("/api/calculators/orphan-recovery/prepare/p0-orphan-test", headers=_h())
    _assert_503(r, after_write=False)
    assert api["CS"]._orphan_recovery_tokens == {}
    assert _audit_results(api, "calculator_orphan_recovery_prepare") == ["storage_unavailable"]


def test_orphan_confirm_storage_error_releases_lock_and_writes_nothing(api, monkeypatch):
    from api.auth.models import Role
    CS, AF = api["CS"], api["AF"]
    monkeypatch.setattr(CS, "get_calculator_storage_adapter", _broken_calc_factory(api["tmp"]))
    writes = []
    monkeypatch.setattr(AF, "_write_registry_v3", lambda *a, **k: writes.append(a))
    token = "p0-orphan-token"
    with CS._orphan_recovery_lock:
        CS._orphan_recovery_tokens[token] = {"slug": "p0-orphan-test", "actor_id": f"dev-{Role.ADMIN.value}",
                                             "fingerprint": "x", "expires": time.monotonic() + 60}
    r = api["client"].post("/api/calculators/orphan-recovery/confirm/p0-orphan-test", headers=_h(),
                           json={"token": token, "confirm_slug": "p0-orphan-test", "tier": 2})
    _assert_503(r, after_write=False)
    assert writes == []
    assert token not in CS._orphan_recovery_tokens            # 1회용 토큰은 폐기됨
    assert AF._SAVE_APP_LOCK.acquire(timeout=1)               # lock 누수 없음
    AF._SAVE_APP_LOCK.release()
    assert _audit_results(api, "calculator_orphan_recovery") == ["storage_unavailable"]


def test_ai_suggest_idea_storage_error_is_503_not_ai_failure(api, monkeypatch):
    def broken_suggest_idea(cfg, keyword=""):
        raise StorageUnavailableError(op="get_all", cause_type="OperationalError")
    monkeypatch.setattr(api["AF"], "suggest_idea", broken_suggest_idea)
    r = api["client"].post("/api/calculators/ai/suggest-idea", headers=_h(), json={"keyword": "k"})
    _assert_503(r)
    assert _audit_results(api, "calculator_ai_suggest_idea") == ["storage_unavailable"]


def test_ai_suggest_spec_storage_error_is_503_and_skips_ai(api, monkeypatch):
    monkeypatch.setattr(api["CS"], "get_calculator_storage_adapter", _broken_calc_factory(api["tmp"]))

    def no_ai(*a, **k):
        raise AssertionError("저장소 장애 시 AI 호출 금지")
    monkeypatch.setattr(api["AF"], "_suggest_spec", no_ai)
    r = api["client"].post("/api/calculators/ai/suggest-spec", headers=_h(), json={"name": "x"})
    _assert_503(r)
    assert _audit_results(api, "calculator_ai_suggest_spec") == ["storage_unavailable"]


def test_slug_check_route_storage_error_is_503(api):
    api["set_db"](broken=True)
    r = api["client"].post("/api/calculators/generate/contract/slug-check", headers=_h(),
                           json={"slug": "p0-unique-slug-zz"})
    _assert_503(r)


# ── 3. 서비스/모듈: 중복 확인·slug 충돌 fail-closed, save_app tuple 계약 ─────────
def test_review_center_slug_conflict_fail_closed(tmp_path):
    from modules.review_center import check_slug_conflict
    with pytest.raises(StorageUnavailableError):
        check_slug_conflict("p0-unique-slug-zz", _cfg(tmp_path, "broken.db"))
    ok_cfg = _cfg(tmp_path)
    _make_table(ok_cfg, [{"id": "c1", "slug": "p0-unique-slug-zz"}])
    assert check_slug_conflict("p0-unique-slug-zz", ok_cfg)[1] is True
    assert check_slug_conflict("p0-unique-slug-yy", ok_cfg)[1] is False


def test_generate_app_duplicate_check_fail_closed(tmp_path, monkeypatch):
    from modules import app_factory as AF

    def no_ai(*a, **k):
        raise AssertionError("저장소 장애 시 AI 호출 금지")
    monkeypatch.setattr(AF, "_suggest_spec", no_ai)
    with pytest.raises(StorageUnavailableError):
        AF.generate_app(_cfg(tmp_path, "broken.db"), "P0 테스트 계산기")


def test_suggest_idea_fail_closed(tmp_path):
    from modules import app_factory as AF
    with pytest.raises(StorageUnavailableError):
        AF.suggest_idea(_cfg(tmp_path, "broken.db"), keyword="x")


def test_save_app_keeps_tuple_failure_contract(tmp_path):
    from modules import app_factory as AF
    cfg = _cfg(tmp_path, "broken.db")
    result = AF.save_app(cfg, {"name": "P0 저장 테스트", "category": "x"}, slug="p0-save-test")
    assert isinstance(result, tuple) and result[0] is False
    assert "기존 계산기 조회 실패" in result[1]
    assert not (tmp_path / "broken.db").exists()               # 쓰기 없음


# ── 4. 저장 후 Build: 저장 결과와 Build 결과 분리 ─────────────────────────────
@pytest.fixture
def jobs(monkeypatch):
    from api.services import generation_job_store as GJS
    store = GJS.GenerationJobStore()
    monkeypatch.setattr(GJS, "get_job_store", lambda: store)
    import modules.review_center as RC
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "", []))
    return store


def _wait(store, job_id, timeout=10):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        job = store.get(job_id)
        if job.status in ("succeeded", "failed"):
            return job
        time.sleep(0.02)
    raise AssertionError("job timeout")


def _gen_setup(monkeypatch, save_result, build):
    from api.services import calculator_service as CS
    from modules import app_factory as AF
    monkeypatch.setattr(AF, "generate_app", lambda cfg, name, **k: {"name": name, "html": "<ok>",
                                                                      "_formula_valid": True})
    monkeypatch.setattr(AF, "save_app", lambda cfg, app, slug=None: save_result)
    monkeypatch.setattr(CS, "build_calculator", build)
    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: {"DB_ADAPTER": "dual"})
    monkeypatch.setattr(CS, "load_config", lambda *a, **k: {"DB_ADAPTER": "dual"})
    return CS


def _build_ok(slug):
    return {"ok": True, "stage": None, "message": "ok", "snapshot_dir": "x"}


def _build_storage_error(slug):
    raise StorageUnavailableError(op="get_where", cause_type="OperationalError")


@pytest.mark.parametrize("build, stage", [(_build_ok, None), (_build_storage_error, "storage_unavailable")])
def test_generation_saved_then_build(jobs, monkeypatch, build, stage):
    CS = _gen_setup(monkeypatch, (True, "저장 완료"), build)
    job = CS.submit_calculator_generation("P0 생성", "x", "", 2, "p0-gen-slug")
    done = _wait(jobs, job["job_id"])
    assert done.status == "succeeded"                         # 기존 Job 상태 계약 유지
    assert done.result["saved"] is True
    assert done.result["build"]["ok"] is (stage is None)
    assert done.result["build"]["stage"] == stage
    if stage:
        assert "다시 생성하거나 저장하지 말고" in done.result["build"]["message"]


def test_generation_save_failure_is_job_failed(jobs, monkeypatch):
    CS = _gen_setup(monkeypatch, (False, "저장 거부"), _build_ok)
    job = CS.submit_calculator_generation("P0 생성", "x", "", 2, "p0-gen-slug")
    done = _wait(jobs, job["job_id"])
    assert done.status == "failed" and "저장 거부" in done.error


def _preview_job(jobs, CS):
    accepted, _msg, job_id = jobs.submit(CS._PREVIEW_PREFIX + "P0",
                                         lambda: {"mode": "A_preview", "saved": False,
                                                  "app": {"name": "P0", "html": "<ok>", "_formula_valid": True}})
    assert accepted
    _wait(jobs, job_id)
    return job_id


@pytest.mark.parametrize("build, stage", [(_build_ok, None), (_build_storage_error, "storage_unavailable")])
def test_preview_save_then_build(jobs, monkeypatch, build, stage):
    CS = _gen_setup(monkeypatch, (True, "저장 완료"), build)
    monkeypatch.setattr(CS, "check_contract_slug_conflict", lambda s: {"slug": s, "conflict": False, "message": ""})
    job_id = _preview_job(jobs, CS)
    out = CS.save_calculator_preview(job_id, "p0-preview-slug")
    assert out["ok"] is True and out["saved"] is True
    assert out["build"]["stage"] == stage
    assert jobs.get(job_id).result["saved"] is True           # 재저장 방지 표시 유지


def test_preview_save_failure_not_saved(jobs, monkeypatch):
    CS = _gen_setup(monkeypatch, (False, "저장 거부"), _build_ok)
    monkeypatch.setattr(CS, "check_contract_slug_conflict", lambda s: {"slug": s, "conflict": False, "message": ""})
    job_id = _preview_job(jobs, CS)
    out = CS.save_calculator_preview(job_id, "p0-preview-slug")
    assert out["ok"] is False and out["build"] is None and out["blocked_reason"] == "저장 거부"
    assert jobs.get(job_id).result.get("saved") is False


def test_preview_save_slug_check_storage_error_blocks_before_save(jobs, monkeypatch):
    CS = _gen_setup(monkeypatch, (True, "저장 완료"), _build_ok)
    saves = []
    from modules import app_factory as AF
    monkeypatch.setattr(AF, "save_app", lambda *a, **k: saves.append(a) or (True, "x"))

    def broken_conflict(s):
        raise StorageUnavailableError(op="get_all", cause_type="OperationalError")
    monkeypatch.setattr(CS, "check_contract_slug_conflict", broken_conflict)
    job_id = _preview_job(jobs, CS)
    with pytest.raises(StorageUnavailableError):
        CS.save_calculator_preview(job_id, "p0-preview-slug")
    assert saves == []
