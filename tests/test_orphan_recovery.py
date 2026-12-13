# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-MODE-A-ORPHAN-RECOVERY-IMPLEMENTATION-APPROVAL-01 — C안 + D+B 고아 복구.

- C안: save_app은 v3에 slug가 없다는 이유만으로 DB·템플릿·registry_auto를 삭제하지 않는다.
- D+B: 관리자 전용 /orphan-recovery 경로만 v3에 status: HOLD로 재등록한다(삭제 없음).
  관리자가 tier를 명시해야 하고(기본값·추정 없음), 판정·토큰·잠금·fingerprint 재검증 중
  하나라도 실패하면 아무것도 쓰지 않는다.

격리: DB(SQLite)·registry_auto·legal_basis.master·docs/registry·index·contract·pending_sync·_site
전부 tmp_path. 고아는 tmp DB에서만 실제 경로(미리보기→확정→저장, v3 기록 실패)로 만든다 —
운영 데이터에 시험용 고아를 만들지 않는다. 실패 경로는 tmp 루트 전체 파일 해시로 "쓰기 없음"을 확인한다.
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
SLUG = "orphan-recovery-test"
NAME = "고아 복구 테스트 계산기"
CATEGORY = "노무/급여"          # → labor_af.yaml
HTML = ('<!DOCTYPE html><html><body><input id="a" type="number">'
        '<button onclick="calc()">계산</button><div id="result"></div>'
        '<script>function calc(){document.getElementById("result").textContent='
        'Number(document.getElementById("a").value)*2;}</script></body></html>')
_PROD_FILES = sorted([ROOT / "docs" / "registry_auto.yaml", ROOT / "docs" / "legal_basis.master.yaml",
                      ROOT / "docs" / "legal_basis.draft.yaml", ROOT / "data" / "blog_auto.db"]
                     + list((ROOT / "docs" / "registry").glob("*.yaml")))


def _digest(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths if p.exists()}


_PROD_BEFORE = _digest(_PROD_FILES)


def _fake_app(name):
    return {
        "name": name, "category": CATEGORY, "calculator_type": "general", "description": "격리 테스트", "tier": 2,
        "formula": "a * 2", "input_schema": {"a": "number"}, "output_schema": {"result": "number"},
        "labels": {"a": "입력값", "result": "결과"}, "html": HTML, "css": "", "js": "",
        "seo_title": "복구 테스트", "seo_desc": "복구 테스트 설명", "faq": [],
        "_formula_valid": True, "_formula_msg": "OK",
    }


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "ws"
    reg_dir = root / "docs" / "registry"
    reg_dir.mkdir(parents=True)
    (reg_dir / "labor_af.yaml").write_text("{}\n", encoding="utf-8")       # 대상 카테고리 파일(정상 파싱)
    cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "e2e.db", "_root": str(root), "SITE_URL": "https://calcmate.kr"}
    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(svc, "load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(af, "_REG_DIR", reg_dir)
    monkeypatch.setattr(af, "_SCHEMA_DIR", root / "docs" / "contract_schema")
    monkeypatch.setattr(af, "_CALC_INDEX_PATH", root / "docs" / "calculator_index.json")
    monkeypatch.setattr(rl, "_REG_DIR", reg_dir)
    monkeypatch.setattr(rl, "_AUTO_PATH", root / "docs" / "registry_auto.yaml")
    monkeypatch.setattr(rl, "_CURATED_PATH", root / "docs" / "legal_basis.master.yaml")
    monkeypatch.setattr(dual, "_SYNC_QUEUE_PATH", root / "data" / "sync" / "pending_sync.json")
    monkeypatch.setenv("CALCMATE_DASHBOARD_LOCAL_MODE", "1")
    rl.invalidate()
    for p in (af._REG_DIR, rl._REG_DIR, rl._AUTO_PATH, rl._CURATED_PATH, af._SCHEMA_DIR,
              af._CALC_INDEX_PATH, dual._SYNC_QUEUE_PATH):
        assert tmp_path in Path(p).parents, f"격리되지 않은 경로: {p}"

    real_connect = socket.socket.connect

    def _guard(self, address, *a, **k):
        host, port = (address[0], address[1]) if isinstance(address, tuple) else (str(address), None)
        if host in ("127.0.0.1", "::1", "localhost") and port not in {80, 443, 8000, 5173, 8080, 8501}:
            return real_connect(self, address, *a, **k)
        raise AssertionError(f"외부 네트워크 접근 금지: {address}")
    monkeypatch.setattr(socket.socket, "connect", _guard)
    monkeypatch.setattr(af, "generate_app", lambda cfg_, name, category="", desc="", tier=2, **k: _fake_app(name))
    monkeypatch.setattr(svc, "build_calculator",
                        lambda slug: {"ok": True, "stage": "build", "message": "stub", "snapshot_dir": None})
    svc._orphan_recovery_tokens.clear()
    import api.services.generation_job_store as js
    js._store = None
    from api.main import app
    yield {"root": root, "reg_dir": reg_dir, "cfg": cfg, "client": TestClient(app)}
    if js._store is not None:
        js._store.shutdown(wait=True)
        js._store = None
    rl.invalidate()
    svc._orphan_recovery_tokens.clear()
    assert _digest(_PROD_FILES) == _PROD_BEFORE, "운영 레지스트리/DB가 바뀌었다"


def _tree(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file() and "pending_sync" not in p.name}


def _wait(client, job_id):
    for _ in range(400):
        j = client.get(f"/api/calculators/generate/{job_id}").json()["data"]
        if j["status"] in ("succeeded", "failed"):
            return j
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def _make_orphan(env, monkeypatch, slug=SLUG, name=NAME):
    """실제 경로로 고아를 만든다: 미리보기 → 확정 → 저장 중 v3 기록만 실패."""
    real_write = af._write_registry_v3
    monkeypatch.setattr(af, "_write_registry_v3", lambda *a, **k: (_ for _ in ()).throw(OSError("isolated v3 fail")))
    c = env["client"]
    r = c.post("/api/calculators/generate/preview", json={"name": name, "category": CATEGORY, "description": "d", "tier": 2})
    job_id = _wait(c, r.json()["data"]["job_id"])["job_id"]
    assert c.post(f"/api/calculators/generate/preview/{job_id}/confirm-formula").json()["data"]["ok"] is True
    saved = c.post(f"/api/calculators/generate/preview/{job_id}/save", json={"slug": slug}).json()["data"]
    assert saved["ok"] is True and "v3 Registry 기록 실패" in saved["message"]
    monkeypatch.setattr(af, "_write_registry_v3", real_write)
    rl.invalidate()
    assert slug not in rl.load_registry_v3(force=True)


def _db(env):
    return sqlite3.connect(str(env["root"] / "e2e.db"))


def _prepare(env, slug=SLUG):
    return env["client"].post(f"/api/calculators/orphan-recovery/prepare/{slug}").json()


def _confirm(env, token, slug=SLUG, **body):
    payload = {"token": token, "confirm_slug": slug, **body}
    return env["client"].post(f"/api/calculators/orphan-recovery/confirm/{slug}", json=payload)


# ── C안: 일반 저장은 고아를 자동 삭제하지 않는다 ─────────────────────────────

def test_save_app_same_slug_is_blocked_without_deleting_anything(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    before = _tree(env["root"])
    app = {**_fake_app("다른 이름"), "formula_status": "operator_confirmed"}   # 게이트 통과용 fixture(확정 흉내)
    ok, msg = af.save_app(env["cfg"], app, slug=SLUG)
    assert ok is False and "고아 의심" in msg and "자동 삭제하지 않습니다" in msg
    assert _tree(env["root"]) == before


# ── 미리보기(dry-run) ────────────────────────────────────────────────────────

def test_prepare_is_dry_run_and_separates_known_missing_unrecoverable(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    before = _tree(env["root"])
    body = _prepare(env)
    assert body["success"] is True
    d = body["data"]
    assert d["recoverable"] is True and d["token"]
    assert all(c["ok"] for c in d["checks"]) and {c["id"] for c in d["checks"]} >= {
        "v3_parse", "not_in_v3", "db_single_row", "category_af_yaml", "registry_auto_match",
        "template_row", "not_in_master", "not_public"}
    assert d["confirmed_data"]["name"] == NAME and d["confirmed_data"]["template_id"]
    assert any(f.startswith("tier") for f in d["unrecoverable_fields"])
    assert any("formula_confirmation" in f for f in d["unrecoverable_fields"])
    assert "확정 아님" in d["tier_evidence"]["hint"] or "근거 없음" in d["tier_evidence"]["hint"]
    assert "tier" not in d or d.get("tier") is None                    # 시스템이 tier를 정하지 않는다
    assert _tree(env["root"]) == before


# ── 실행 전 차단 조건: 하나라도 실패하면 토큰·쓰기 없음 ────────────────────────

def _break_registry_auto(env):
    p = env["root"] / "docs" / "registry_auto.yaml"
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    data[SLUG]["name"] = "다른 계산기"
    p.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")


def _dup_db_row(env):
    con = _db(env)
    with con:
        cols = [r[1] for r in con.execute("pragma table_info(calculators)")]
        row = con.execute(f"select {','.join(cols)} from calculators where slug=?", (SLUG,)).fetchone()
        vals = list(row)
        vals[cols.index("id")] = "dup-id"
        con.execute(f"insert into calculators ({','.join(cols)}) values ({','.join('?' * len(cols))})", vals)
    con.close()


def _drop_template(env):
    con = _db(env)
    with con:
        tid = con.execute("select template_id from calculators where slug=?", (SLUG,)).fetchone()[0]
        con.execute("delete from app_templates where template_id=?", (tid,))
    con.close()


def _set_published(env):
    con = _db(env)
    with con:          # SQLite 스키마엔 없는 Sheets 측 필드 — tmp DB에서만 컬럼 추가
        if "published_url" not in [r[1] for r in con.execute("pragma table_info(calculators)")]:
            con.execute("alter table calculators add column published_url text")
        con.execute("update calculators set published_url=? where slug=?", ("https://calcmate.kr/x/", SLUG))
    con.close()


BREAKERS = {
    "registry_auto_mismatch": (_break_registry_auto, "registry_auto_match"),
    "duplicate_db_row": (_dup_db_row, "db_single_row"),
    "template_missing": (_drop_template, "template_row"),
    "in_master": (lambda e: (e["root"] / "docs" / "legal_basis.master.yaml").write_text(
        f"{SLUG}:\n  law: x\n", encoding="utf-8"), "not_in_master"),
    "site_exists": (lambda e: (e["root"] / "data" / "workspace" / "_site" / SLUG).mkdir(parents=True), "not_public"),
    "published_url": (_set_published, "not_public"),
    "category_file_missing": (lambda e: (e["reg_dir"] / "labor_af.yaml").unlink(), "category_af_yaml"),
    "v3_malformed": (lambda e: (e["reg_dir"] / "tax_af.yaml").write_text("- broken\n", encoding="utf-8"), "v3_parse"),
    "already_in_v3": (lambda e: (e["reg_dir"] / "labor_af.yaml").write_text(
        f"{SLUG}:\n  source: app_factory\n  status: HOLD\n", encoding="utf-8"), "not_in_v3"),
}


@pytest.mark.parametrize("case", sorted(BREAKERS))
def test_prepare_refuses_and_writes_nothing_when_any_check_fails(env, monkeypatch, case):
    _make_orphan(env, monkeypatch)
    breaker, failed_id = BREAKERS[case]
    breaker(env)
    rl.invalidate()
    before = _tree(env["root"])
    d = _prepare(env)["data"]
    assert d["recoverable"] is False and d["token"] is None
    assert any(c["id"] == failed_id and not c["ok"] for c in d["checks"]), d["checks"]
    r = _confirm(env, "fabricated-token", tier=2)
    assert r.json()["success"] is False and r.json()["error"]["code"] == "CONFIRMATION_INVALID"
    assert _tree(env["root"]) == before


# ── confirm 단계 차단: tier·토큰·대상 변경·잠금·충돌·쓰기 실패 ──────────────────

def test_confirm_requires_admin_specified_tier(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    assert _confirm(env, token).status_code == 422                              # tier 누락 → 요청 거부
    assert _confirm(env, token, tier=3).status_code == 422
    assert _confirm(env, token, tier=1, tier_subtype="C").status_code == 422
    with pytest.raises(svc.CalculatorOrphanRecoveryError) as ei:
        svc.confirm_orphan_recovery(SLUG, token, SLUG, None, None, "local-admin", "local_mode")
    assert ei.value.code == "TIER_REQUIRED"
    with pytest.raises(svc.CalculatorOrphanRecoveryError) as ei:                # 토큰은 1회용(이미 소비)
        svc.confirm_orphan_recovery(SLUG, token, SLUG, 2, None, "local-admin", "local_mode")
    assert ei.value.code == "CONFIRMATION_INVALID"
    assert _tree(env["root"]) == before


@pytest.mark.parametrize("variant", ["wrong_slug", "wrong_actor", "expired", "fabricated"])
def test_confirm_rejects_invalid_token(env, monkeypatch, variant):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    kwargs = dict(slug=SLUG, token=token, confirm_slug=SLUG, tier=2, tier_subtype=None,
                  actor_id="local-admin", auth_mode="local_mode")
    if variant == "wrong_slug":
        kwargs["confirm_slug"] = "other-slug"
    elif variant == "wrong_actor":
        kwargs["actor_id"] = "someone-else"
    elif variant == "expired":
        svc._orphan_recovery_tokens[token]["expires"] = 0
    else:
        kwargs["token"] = "fabricated-token"
    with pytest.raises(svc.CalculatorOrphanRecoveryError) as ei:
        svc.confirm_orphan_recovery(**kwargs)
    assert ei.value.code == "CONFIRMATION_INVALID"
    assert _tree(env["root"]) == before


class _FakeClock:
    def __init__(self, t):
        self.t = t

    def monotonic(self):
        return self.t


def test_token_ttl_is_120_seconds(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    clock = _FakeClock(1000.0)
    monkeypatch.setattr(svc, "_time", clock)
    d = _prepare(env)["data"]
    assert svc.ORPHAN_RECOVERY_TOKEN_TTL_SECONDS == 120 and d["expires_in"] == 120
    assert svc._orphan_recovery_tokens[d["token"]]["expires"] == 1120.0


@pytest.mark.parametrize("elapsed", [120.0, 121.0, 3600.0])
def test_token_expired_at_or_after_ttl_writes_nothing(env, monkeypatch, elapsed):
    _make_orphan(env, monkeypatch)
    clock = _FakeClock(1000.0)
    monkeypatch.setattr(svc, "_time", clock)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    clock.t = 1000.0 + elapsed                                   # 경계 포함: expires <= now 이면 만료
    body = _confirm(env, token, tier=2).json()
    assert body["success"] is False and body["error"]["code"] == "CONFIRMATION_INVALID"
    assert _tree(env["root"]) == before
    assert SLUG not in rl.load_registry_v3(force=True)
    assert token not in svc._orphan_recovery_tokens                 # 만료 토큰도 소비되어 재사용 불가


def test_token_just_before_ttl_is_still_valid(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    clock = _FakeClock(1000.0)
    monkeypatch.setattr(svc, "_time", clock)
    token = _prepare(env)["data"]["token"]
    clock.t = 1000.0 + 119.9
    body = _confirm(env, token, tier=2).json()
    assert body["success"] is True and body["data"]["status"] == "HOLD", body


def test_confirm_detects_target_change_after_prepare(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    con = _db(env)
    with con:
        con.execute("update calculators set formula=? where slug=?", ("a * 3", SLUG))
    con.close()
    before = _tree(env["root"])
    body = _confirm(env, token, tier=2).json()
    assert body["success"] is False and body["error"]["code"] == "TARGET_CHANGED"
    assert _tree(env["root"]) == before


def test_confirm_fails_closed_when_save_lock_is_held(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    monkeypatch.setattr(svc, "ORPHAN_RECOVERY_LOCK_TIMEOUT_SECONDS", 0.1)
    assert af._SAVE_APP_LOCK.acquire(timeout=5)
    try:
        body = _confirm(env, token, tier=2).json()
    finally:
        af._SAVE_APP_LOCK.release()
    assert body["success"] is False and body["error"]["code"] == "LOCK_FAILED"
    assert _tree(env["root"]) == before


def test_confirm_rejects_subtype_conflicting_with_evidence(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    body = _confirm(env, token, tier=2, tier_subtype="B").json()       # 날짜형 근거 없음 + B 지정
    assert body["success"] is False and body["error"]["code"] == "TIER_CONFLICT"
    assert _tree(env["root"]) == before


def test_confirm_write_failure_changes_nothing(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    token = _prepare(env)["data"]["token"]
    before = _tree(env["root"])
    monkeypatch.setattr(af, "_write_registry_v3", lambda *a, **k: (_ for _ in ()).throw(OSError("boom")))
    body = _confirm(env, token, tier=2).json()
    assert body["success"] is False and body["error"]["code"] == "RECOVERY_WRITE_FAILED"
    assert _tree(env["root"]) == before


def test_routes_require_admin(env, monkeypatch):
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    assert env["client"].post(f"/api/calculators/orphan-recovery/prepare/{SLUG}").status_code == 401
    assert _confirm(env, "t", tier=2).status_code == 401


# ── 정상 복구: 관리자 tier 지정 → v3 HOLD 재등록만, 다른 데이터 무변경 ────────

def test_successful_recovery_registers_hold_only_and_touches_nothing_else(env, monkeypatch):
    _make_orphan(env, monkeypatch)
    d = _prepare(env)["data"]
    before = _tree(env["root"])
    body = _confirm(env, d["token"], tier=2).json()
    assert body["success"] is True, body
    res = body["data"]
    assert res["status"] == "HOLD" and res["tier"] == 2 and res["tier_subtype"] is None
    rec = res["recovered_from_orphan"]
    assert rec["tier_set_by_admin"] is True and rec["by"] == "local-admin" and rec["auth_mode"] == "local_mode"

    after = _tree(env["root"])
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    assert changed <= {str(Path("docs") / "registry" / "labor_af.yaml"),
                       str(Path("docs") / "calculator_index.json")}, changed   # DB·템플릿·registry_auto 무변경
    entry = yaml.safe_load((env["reg_dir"] / "labor_af.yaml").read_text(encoding="utf-8"))[SLUG]
    assert entry["status"] == "HOLD" and entry["source"] == "app_factory" and entry["tier"] == 2
    assert "formula_confirmation" not in entry                               # 확정 이력을 만들지 않는다
    assert entry["recovered_from_orphan"]["fingerprint"] == res["recovered_from_orphan"]["fingerprint"]

    calc, _reg, _cfg = svc._get_calc_or_raise(SLUG)                          # 이제 일반 경로에서 보인다
    assert calc["slug"] == SLUG
    ok, msg = af.promote_to_ready(SLUG)                                      # 티어 지정만으로 READY 불가
    assert ok is False
    assert _prepare(env)["data"]["recoverable"] is False                     # 이미 v3에 있어 재복구 불가
