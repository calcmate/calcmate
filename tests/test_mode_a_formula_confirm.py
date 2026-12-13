# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-MODE-A-CONFIRMATION-IMPLEMENTATION-01 — Mode A 미리보기 formula 명시적 확정(A안).

실제 경로(FastAPI TestClient → preview Job → confirm-formula → save → 실제 save_app/_save_app_locked
게이트 → 실제 v3 기록)를 실행한다. AI 생성(generate_app)만 고정 결과로 대체한다.

격리: DB(SQLite)·registry_auto·docs/registry·calculator_index·contract schema·pending_sync·_site를
전부 tmp_path로 돌린다(픽스처가 tmp 하위인지 단언). 네트워크는 socket 수준에서 차단한다.
운영 레지스트리 11개·운영 DB의 sha256을 테스트 전후로 비교한다.
"""
import hashlib
import socket
import sqlite3
import time
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import adapters.db.dual_adapter as dual
import api.services.calculator_service as svc
import modules.app_factory as af
import modules.registry_loader as rl

ROOT = Path(__file__).resolve().parent.parent
SLUG = "mode-a-confirm-test"
NAME = "확정 테스트 계산기"
CATEGORY = "노무/급여"
HTML = ('<!DOCTYPE html><html><body><input id="a" type="number">'
        '<button onclick="calc()">계산</button><div id="result"></div>'
        '<script>function calc(){document.getElementById("result").textContent='
        'Number(document.getElementById("a").value)*2;}</script></body></html>')
_PROD_FILES = sorted([ROOT / "docs" / "registry_auto.yaml", ROOT / "docs" / "legal_basis.master.yaml",
                      ROOT / "docs" / "legal_basis.draft.yaml", ROOT / "data" / "blog_auto.db"]
                     + list((ROOT / "docs" / "registry").glob("*.yaml")))


def _digest():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in _PROD_FILES if p.exists()}


_PROD_BEFORE = _digest()


def _fake_app(name, formula="a * 2", formula_valid=True):
    return {
        "name": name, "category": CATEGORY, "calculator_type": "general",
        "description": "Mode A 확정 격리 테스트", "tier": 2,
        "formula": formula, "input_schema": {"a": "number"}, "output_schema": {"result": "number"},
        "labels": {"a": "입력값", "result": "결과"}, "html": HTML, "css": "", "js": "",
        "seo_title": "확정 테스트", "seo_desc": "확정", "faq": [],
        "_formula_valid": formula_valid, "_formula_msg": "OK" if formula_valid else "Hard Gate 실패",
    }


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "ws"
    reg_dir = root / "docs" / "registry"
    reg_dir.mkdir(parents=True)
    cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "e2e.db", "_root": str(root), "SITE_URL": "https://calcmate.kr"}
    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(svc, "load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(af, "_REG_DIR", reg_dir)
    monkeypatch.setattr(af, "_SCHEMA_DIR", root / "docs" / "contract_schema")
    monkeypatch.setattr(af, "_CALC_INDEX_PATH", root / "docs" / "calculator_index.json")
    monkeypatch.setattr(rl, "_REG_DIR", reg_dir)
    monkeypatch.setattr(rl, "_AUTO_PATH", root / "docs" / "registry_auto.yaml")
    monkeypatch.setattr(dual, "_SYNC_QUEUE_PATH", root / "data" / "sync" / "pending_sync.json")
    monkeypatch.setenv("CALCMATE_DASHBOARD_LOCAL_MODE", "1")
    rl.invalidate()
    for p in (af._REG_DIR, rl._REG_DIR, rl._AUTO_PATH, af._SCHEMA_DIR, af._CALC_INDEX_PATH, dual._SYNC_QUEUE_PATH):
        assert tmp_path in Path(p).parents, f"격리되지 않은 경로: {p}"

    real_connect = socket.socket.connect

    def _guard(self, address, *a, **k):
        host, port = (address[0], address[1]) if isinstance(address, tuple) else (str(address), None)
        if host in ("127.0.0.1", "::1", "localhost") and port not in {80, 443, 8000, 5173, 8080, 8501}:
            return real_connect(self, address, *a, **k)
        raise AssertionError(f"외부 네트워크 접근 금지: {address}")
    monkeypatch.setattr(socket.socket, "connect", _guard)

    state = {"formula": "a * 2", "formula_valid": True, "builds": []}
    monkeypatch.setattr(af, "generate_app", lambda cfg_, name, category="", desc="", tier=2, **k:
                        _fake_app(name, state["formula"], state["formula_valid"]))
    monkeypatch.setattr(svc, "build_calculator", lambda slug: (state["builds"].append(slug) or
                                                              {"ok": True, "stage": "build", "message": "stub", "snapshot_dir": None}))
    import api.services.generation_job_store as js
    js._store = None
    from api.main import app
    yield {"root": root, "reg_dir": reg_dir, "state": state, "client": TestClient(app)}
    if js._store is not None:
        js._store.shutdown(wait=True)
        js._store = None
    rl.invalidate()
    assert _digest() == _PROD_BEFORE, "운영 레지스트리/DB가 바뀌었다"


def _wait(client, job_id):
    for _ in range(400):
        j = client.get(f"/api/calculators/generate/{job_id}").json()["data"]
        if j["status"] in ("succeeded", "failed"):
            return j
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def _preview(env, name=NAME):
    r = env["client"].post("/api/calculators/generate/preview",
                           json={"name": name, "category": CATEGORY, "description": "d", "tier": 2})
    assert r.status_code == 200, r.text
    job = _wait(env["client"], r.json()["data"]["job_id"])
    assert job["status"] == "succeeded", job
    return job["job_id"]


def _confirm(env, job_id, **kw):
    return env["client"].post(f"/api/calculators/generate/preview/{job_id}/confirm-formula", **kw).json()


def _save(env, job_id, slug=SLUG):
    return env["client"].post(f"/api/calculators/generate/preview/{job_id}/save", json={"slug": slug}).json()


def _db_slugs(env):
    db = env["root"] / "e2e.db"
    if not db.exists():
        return []
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    try:
        return [r[0] for r in con.execute("select slug from calculators")]
    except sqlite3.OperationalError:
        return []
    finally:
        con.close()


def _v3_entry(env, slug=SLUG):
    for f in env["reg_dir"].glob("*.yaml"):
        d = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        if slug in d:
            return d[slug]
    return None


# ── 1. 확정 전 저장 차단 ─────────────────────────────────────────────────────

def test_save_before_confirm_is_blocked_and_nothing_persisted(env):
    job_id = _preview(env)
    body = _save(env, job_id)
    assert body["success"] is True and body["data"]["ok"] is False
    assert "not_generated" in body["data"]["blocked_reason"]
    assert _db_slugs(env) == [] and _v3_entry(env) is None
    assert not (env["root"] / "docs" / "registry_auto.yaml").exists()
    assert env["state"]["builds"] == []


# ── 2. 서버 재검증 실패 → 확정 거부, 상태 불변 ───────────────────────────────

@pytest.mark.parametrize("formula,formula_valid", [("a * b", True), ("a * 2", False)])
def test_confirm_rejects_invalid_formula_and_keeps_state(env, formula, formula_valid):
    env["state"].update(formula=formula, formula_valid=formula_valid)
    job_id = _preview(env)
    body = _confirm(env, job_id)
    assert body["success"] is True and body["data"]["ok"] is False
    assert body["data"]["validation"]["valid"] is False
    job = env["client"].get(f"/api/calculators/generate/{job_id}").json()["data"]
    assert job["result"]["app"].get("formula_status") is None
    assert "formula_confirmation" not in job["result"]["app"]
    assert _save(env, job_id)["data"]["ok"] is False


# ── 3. 확정 후 저장 성공 + v3 해시 일치 ──────────────────────────────────────

def test_confirm_then_save_persists_confirmation_with_matching_hash(env):
    job_id = _preview(env)
    body = _confirm(env, job_id)
    assert body["data"]["ok"] is True and body["data"]["formula_status"] == "operator_confirmed"
    conf = body["data"]["confirmation"]
    assert conf["formula_sha256"] == af.formula_sha256("a * 2")
    assert conf["method"] == "preview_confirm"
    assert conf["confirmed_by"] == "local-admin" and conf["auth_mode"] == "local_mode"

    saved = _save(env, job_id)
    assert saved["data"]["ok"] is True, saved
    assert _db_slugs(env) == [SLUG]
    entry = _v3_entry(env)
    assert entry["status"] == "HOLD"                       # CQ-09 READY 정책 무변경
    assert entry["formula_confirmation"] == conf
    assert af.formula_confirmation_valid(entry["formula_confirmation"], "a * 2")
    assert env["state"]["builds"] == [SLUG]


# ── 4. formula 변경 시 확정 무효(해시 비교) ──────────────────────────────────

def test_formula_change_invalidates_confirmation():
    conf = {"status": "operator_confirmed", "formula_sha256": af.formula_sha256({"y": "a*2", "z": "a"})}
    assert af.formula_confirmation_valid(conf, '{"z": "a", "y": "a*2"}')   # DB의 JSON 문자열·키 순서 무관
    assert not af.formula_confirmation_valid(conf, {"y": "a*3", "z": "a"})
    assert not af.formula_confirmation_valid({"status": "ai_suggested", "formula_sha256": conf["formula_sha256"]},
                                             {"y": "a*2", "z": "a"})
    assert not af.formula_confirmation_valid(None, "a")


# ── 5. 중복 확정 멱등 ────────────────────────────────────────────────────────

def test_duplicate_confirm_is_idempotent(env):
    job_id = _preview(env)
    first = _confirm(env, job_id)["data"]
    time.sleep(1.1)
    second = _confirm(env, job_id)["data"]
    assert second["ok"] is True and second["confirmation"] == first["confirmation"]


# ── 6. 없는 job / 잘못된 상태 / 저장된 job ───────────────────────────────────

def test_confirm_rejects_missing_non_preview_and_saved_jobs(env):
    body = _confirm(env, "no-such-job")
    assert body["success"] is False and body["error"]["code"] == "NOT_FOUND"

    auto = env["client"].post("/api/calculators/generate",
                              json={"name": "자동경로", "category": CATEGORY, "description": "d", "tier": 2})
    auto_job = _wait(env["client"], auto.json()["data"]["job_id"])
    body = _confirm(env, auto_job["job_id"])
    assert body["success"] is False and body["error"]["code"] == "PREVIEW_STATE_INVALID"

    job_id = _preview(env, name="저장된 계산기")
    assert _confirm(env, job_id)["data"]["ok"] is True
    assert _save(env, job_id, slug="saved-already")["data"]["ok"] is True
    body = _confirm(env, job_id)
    assert body["success"] is False and body["error"]["code"] == "PREVIEW_STATE_INVALID"


def test_empty_formula_is_not_confirmable(env):
    env["state"]["formula"] = ""
    job_id = _preview(env)
    body = _confirm(env, job_id)["data"]
    assert body["ok"] is False and "비어" in body["message"]


# ── 7. /generate 자동 저장 경로는 계속 차단 ──────────────────────────────────

def test_generate_auto_path_still_blocked(env):
    r = env["client"].post("/api/calculators/generate",
                           json={"name": NAME, "category": CATEGORY, "description": "d", "tier": 2, "slug": SLUG})
    job = _wait(env["client"], r.json()["data"]["job_id"])
    assert job["status"] == "failed" and "not_generated" in job["error"]
    assert _db_slugs(env) == [] and _v3_entry(env) is None


# ── 8. 클라이언트가 확정 상태를 주입할 수 없음 ───────────────────────────────

def test_client_cannot_inject_confirmation(env):
    env["state"]["formula"] = "a * b"          # 서버 재검증 실패 formula
    job_id = _preview(env)
    body = _confirm(env, job_id, json={"formula_status": "operator_confirmed", "formula_sha256": "x"})
    assert body["data"]["ok"] is False                                      # body는 무시된다
    r = env["client"].post(f"/api/calculators/generate/preview/{job_id}/save",
                           json={"slug": SLUG, "formula_status": "operator_confirmed"})
    assert r.status_code == 422                                             # extra=forbid
    r = env["client"].post("/api/calculators/generate/preview",
                           json={"name": NAME, "formula_status": "operator_confirmed"})
    assert r.status_code == 422
    assert _save(env, job_id)["data"]["ok"] is False and _db_slugs(env) == []


# ── 9. v3 기록 실패 — 경고·실제 상태·downstream 차단·재시도 ──────────────────

def test_v3_failure_warns_and_leaves_quarantined_db_only_record(env, monkeypatch):
    real_write = af._write_registry_v3

    def _fail(*a, **k):
        raise OSError("isolated v3 write failure")
    monkeypatch.setattr(af, "_write_registry_v3", _fail)

    job_id = _preview(env)
    assert _confirm(env, job_id)["data"]["ok"] is True
    saved = _save(env, job_id)["data"]
    # 저장 응답: DB 저장은 완료(ok), v3 실패 경고가 메시지로 전달된다(UI는 data.message를 표시).
    assert saved["ok"] is True and "v3 Registry 기록 실패" in saved["message"]
    # 실제 상태: DB와 registry_auto에는 있고 v3에는 없다 — 확정 이력은 어디에도 남지 않는다.
    assert _db_slugs(env) == [SLUG]
    assert _v3_entry(env) is None
    auto = yaml.safe_load((env["root"] / "docs" / "registry_auto.yaml").read_text(encoding="utf-8"))
    assert SLUG in auto and "formula_confirmation" not in auto[SLUG]
    # downstream 차단 근거: build_calculator·deploy_calculator·조회가 공유하는 _get_calc_or_raise는
    # v3에 없는 slug를 CalculatorNotFound로 거부한다(이 픽스처는 build를 대역으로 바꿨으므로 진입점을 직접 확인).
    for call in (svc._get_calc_or_raise, svc.get_calculator, svc.get_calculator_formula, svc.preview_calculator):
        with pytest.raises(svc.CalculatorNotFound):
            call(SLUG)
    from modules import deploy_freeze
    monkeypatch.setattr(deploy_freeze, "DEFAULT_MARKER", env["root"] / "no-freeze-marker")   # 동결 검사 다음 단계 확인용(tmp)
    with pytest.raises(svc.CalculatorNotFound):
        svc.deploy_calculator(SLUG)

    # 재시도(실제 동작 기록 — HOLD 사유): v3가 복구돼도 같은 slug는 UI 경로로 복구되지 않는다.
    # save_calculator_preview가 save_app(고아 자동 정리) 전에 check_slug_conflict(v3 ∪ DB)로 거부하고,
    # /generate는 Mode A 게이트로, 삭제 API는 _get_calc_or_raise(v3 기준)로 막힌다 → 수동 복구 필요.
    monkeypatch.setattr(af, "_write_registry_v3", real_write)
    assert _confirm(env, job_id)["success"] is False                         # 저장된 job은 재확정 불가
    retry = _preview(env, name="확정 테스트 계산기 재시도")
    assert _confirm(env, retry)["data"]["ok"] is True
    same_slug = _save(env, retry)["data"]
    assert same_slug["ok"] is False and "이미 존재" in same_slug["blocked_reason"]
    with pytest.raises(svc.CalculatorNotFound):
        svc.prepare_calculator_delete(SLUG, "local-admin")
    assert _db_slugs(env) == [SLUG]                                          # 고아 DB 행 1개 그대로(중복 없음)
    other = _save(env, retry, slug="mode-a-confirm-test-2")["data"]          # 다른 slug로는 정상 저장
    assert other["ok"] is True, other
    assert _v3_entry(env, "mode-a-confirm-test-2")["formula_confirmation"]["status"] == "operator_confirmed"


def test_registry_auto_entry_shape_unchanged(env):
    """확정 이력은 v3 엔트리(Mode A)에만 기록하고 registry_auto 스테이징 엔트리 구조는 바꾸지 않는다."""
    job_id = _preview(env)
    _confirm(env, job_id)
    assert _save(env, job_id)["data"]["ok"] is True
    auto = yaml.safe_load((env["root"] / "docs" / "registry_auto.yaml").read_text(encoding="utf-8"))
    assert "formula_confirmation" not in auto[SLUG]


VIEWER_TOKEN = "cq05-confirm-auth-viewer-token"
ADMIN_TOKEN = "cq05-confirm-auth-admin-token"


def test_preview_confirm_requires_admin_and_unauthorized_calls_change_nothing(env, monkeypatch):
    """CQ05 route 정책 정렬: 미리보기 confirm-formula의 인증 계약. LOCAL_MODE로 Job을 만든 뒤 LOCAL_MODE를 끄고
    토큰 인증으로만 판정한다(토큰 격리는 test_fastapi_calculator_promote_write의 _isolated_tokens와 같은 방식,
    monkeypatch라 테스트 종료 시 복원). 401/403과 상태 불변을 관리자 성공 요청보다 먼저 확인하고,
    마지막 관리자 성공으로 토큰 설정이 실제로 동작함을 대조한다."""
    import copy
    from api.auth.dependencies import _is_local_mode
    from api.auth.service import get_audit_events
    from api.services.generation_job_store import get_job_store

    job_id = _preview(env)
    before = copy.deepcopy(get_job_store().get(job_id).result)
    assert before["app"].get("formula_status") != "operator_confirmed"
    assert "formula_confirmation" not in before["app"] and "formula_confirmation" not in before

    def _confirm_events():
        return [e for e in get_audit_events()
                if e.action == "calculator_preview_formula_confirm" and e.resource_id == job_id]

    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_VIEWER", VIEWER_TOKEN)
    monkeypatch.setenv("CALCMATE_DASHBOARD_AUTH_TOKEN_ADMIN", ADMIN_TOKEN)
    assert _is_local_mode() is False
    url = f"/api/calculators/generate/preview/{job_id}/confirm-formula"
    c = env["client"]

    assert c.post(url).status_code == 401
    assert c.post(url, headers={"Authorization": f"Bearer {VIEWER_TOKEN}"}).status_code == 403
    assert get_job_store().get(job_id).result == before          # 인증 실패 두 번 뒤에도 Job 결과 그대로
    assert _confirm_events() == []                               # 핸들러에 들어가지 않아 감사 이벤트 없음

    r = c.post(url, headers={"Authorization": f"Bearer {ADMIN_TOKEN}"})
    assert r.status_code == 200 and r.json()["data"]["ok"] is True, r.text
    after = get_job_store().get(job_id).result
    assert after["app"]["formula_status"] == "operator_confirmed"
    assert after["app"]["formula_confirmation"]["auth_mode"] == "token"
    assert [e.result for e in _confirm_events()] == ["success"]
