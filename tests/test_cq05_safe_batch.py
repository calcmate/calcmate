# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-APPROVED-SAFE-BATCH-01 — C1(원자적 쓰기)·E1(프로세스 내 잠금)·B1(빈 체크리스트)·
B2+B3(Mode A formula 확정 Gate·재확정·체크리스트 재생성).

격리: DB(SQLite)·registry_auto·legal_basis.master·docs/registry·index·contract·pending_sync 전부 tmp_path.
운영 레지스트리·DB는 시작/종료 해시로 무변경을 확인한다. 실패 주입은 tmp 디렉터리에서만 한다.
"""
import hashlib
import os
import socket
import threading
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


def _fake_app(name, formula="a * 2"):
    return {
        "name": name, "category": CATEGORY, "calculator_type": "general", "description": "격리 테스트", "tier": 2,
        "formula": formula, "input_schema": {"a": "number"}, "output_schema": {"result": "number"},
        "labels": {"a": "입력값", "result": "결과"}, "html": HTML, "css": "", "js": "",
        "seo_title": "테스트", "seo_desc": "테스트 설명", "faq": [],
        "_formula_valid": True, "_formula_msg": "OK",
    }


def _confirmed_app(name, formula="a * 2"):
    """저장 게이트 통과용 — 미리보기 확정 API가 만드는 것과 같은 형태의 확정 이력을 붙인다."""
    return {**_fake_app(name, formula), "formula_status": "operator_confirmed",
            "formula_confirmation": {"status": "operator_confirmed", "method": "preview_confirm",
                                     "formula_sha256": af.formula_sha256(formula),
                                     "confirmed_at": "2026-10-17T00:00:00+00:00",
                                     "confirmed_by": "local-admin", "auth_mode": "local_mode"}}


@pytest.fixture
def answers_match(monkeypatch):
    """AP-8.8·AP-8.3: 정답 비교가 일치하고 새 페이지 구조인 계산기라는 전제. 승격이 성공해야 하는 테스트에만 쓴다."""
    monkeypatch.setattr("modules.app_factory._answer_check_problem", lambda slug: None)
    monkeypatch.setattr("modules.page_quality.publish_problem", lambda slug: None)


@pytest.fixture
def env(tmp_path, monkeypatch):
    root = tmp_path / "ws"
    reg_dir = root / "docs" / "registry"
    reg_dir.mkdir(parents=True)
    (reg_dir / "labor_af.yaml").write_text("{}\n", encoding="utf-8")
    cfg = {"DB_ADAPTER": "sqlite", "SQLITE_PATH": "e2e.db", "_root": str(root), "SITE_URL": "https://calcmate.kr"}
    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(svc, "load_config", lambda *a, **k: dict(cfg))
    monkeypatch.setattr(af, "_REG_DIR", reg_dir)
    monkeypatch.setattr(af, "_SCHEMA_DIR", root / "docs" / "contract_schema")
    monkeypatch.setattr(af, "_CALC_INDEX_PATH", root / "docs" / "calculator_index.json")
    monkeypatch.setattr(rl, "_REG_DIR", reg_dir)
    monkeypatch.setattr(rl, "_AUTO_PATH", root / "docs" / "registry_auto.yaml")
    # CQ-09 Build 스냅샷 선행조건 — 이 파일은 체크리스트/formula 확정 게이트를 검증한다.
    monkeypatch.setattr(af, "_has_successful_build", lambda slug: True)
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
    from api.main import app
    yield {"root": root, "reg_dir": reg_dir, "cfg": cfg, "client": TestClient(app),
           "yaml": reg_dir / "labor_af.yaml"}
    rl.invalidate()
    assert _digest(_PROD_FILES) == _PROD_BEFORE, "운영 레지스트리/DB가 바뀌었다"


def _save(env, slug, name=None, formula="a * 2"):
    ok, msg = af.save_app(env["cfg"], _confirmed_app(name or f"계산기 {slug}", formula), slug=slug)
    assert ok and "⚠️" not in msg, msg
    rl.invalidate()


def _entries(env):
    return yaml.safe_load(env["yaml"].read_text(encoding="utf-8")) or {}


def _edit_entry(env, slug, **fields):
    """테스트 전용 tmp 레지스트리 직접 편집(운영 레지스트리 아님)."""
    data = _entries(env)
    for k, v in fields.items():
        if v is None:
            data[slug].pop(k, None)
        else:
            data[slug][k] = v
    env["yaml"].write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    rl.invalidate()


def _make_promotable(env, slug):
    """체크리스트 전부 체크 + 법률 분류 NOT_REQUIRED(테스트 fixture). formula 확정은 저장 시 기록됨."""
    items = [{"id": i["id"], "checked": True} for i in _entries(env)[slug]["review_checklist"]]
    svc.update_calculator_checklist(slug, items, actor_id="local-admin")
    _edit_entry(env, slug, legal_requirement="NOT_REQUIRED")


def _tmp_leftovers(d: Path):
    return sorted(p.name for p in d.iterdir() if p.name.endswith(".tmp"))


# ══ C1 — 원자적 쓰기 ═══════════════════════════════════════════════════════════

def test_atomic_write_success_matches_write_text_bytes(tmp_path):
    target, ref = tmp_path / "x_af.yaml", tmp_path / "ref.yaml"
    target.write_text("old\n", encoding="utf-8")
    text = "# 헤더\na: 1\n한글: 값\n"
    af._atomic_write_text(target, text)
    ref.write_text(text, encoding="utf-8")
    assert target.read_bytes() == ref.read_bytes()          # 인코딩·줄바꿈 변환 동일
    assert _tmp_leftovers(tmp_path) == []


@pytest.mark.parametrize("failure", ["write", "fsync", "replace"])
def test_atomic_write_failure_keeps_original_and_cleans_temp(tmp_path, monkeypatch, failure):
    target = tmp_path / "x_af.yaml"
    target.write_bytes(b"original: 1\r\n")
    before = target.read_bytes()
    text = "new: 1\n"
    calls = {"replace": 0}
    if failure == "write":
        text = "bad: \ud800\n"                                # 인코딩 불가 → 임시 파일 쓰기 실패
    elif failure == "fsync":
        monkeypatch.setattr(os, "fsync", lambda fd: (_ for _ in ()).throw(OSError("fsync boom")))
    else:
        def _replace(*a, **k):
            calls["replace"] += 1
            raise PermissionError("target is open")
        monkeypatch.setattr(os, "replace", _replace)
    with pytest.raises((OSError, UnicodeEncodeError)):
        af._atomic_write_text(target, text)
    assert target.read_bytes() == before
    assert _tmp_leftovers(tmp_path) == []
    if failure == "replace":
        assert calls["replace"] == 1                          # 재시도하지 않는다


def test_serialization_failure_writes_nothing(env, monkeypatch):
    _save(env, "c1-calc")
    before = env["yaml"].read_bytes()
    monkeypatch.setattr(yaml, "dump", lambda *a, **k: (_ for _ in ()).throw(yaml.YAMLError("dump boom")))
    with pytest.raises(yaml.YAMLError):
        af.save_af_checklist("c1-calc", [{"id": "x", "severity": "critical", "checked": False}])
    assert env["yaml"].read_bytes() == before
    assert _tmp_leftovers(env["reg_dir"]) == []


def test_registry_writers_keep_other_entries_on_replace_failure(env, monkeypatch):
    _save(env, "c1-a")
    _save(env, "c1-b")
    before = env["yaml"].read_bytes()
    monkeypatch.setattr(os, "replace", lambda *a, **k: (_ for _ in ()).throw(PermissionError("locked")))
    with pytest.raises(PermissionError):
        af.save_af_checklist("c1-a", [])
    assert env["yaml"].read_bytes() == before and set(_entries(env)) == {"c1-a", "c1-b"}
    assert _tmp_leftovers(env["reg_dir"]) == []


# ══ E1 — 프로세스 내 잠금 통일 ═════════════════════════════════════════════════

def test_save_lock_is_reentrant_rlock():
    assert af._SAVE_APP_LOCK.acquire(timeout=1)
    try:
        assert af._SAVE_APP_LOCK.acquire(timeout=1)           # 같은 스레드 재진입(save_app → save_af_checklist)
        af._SAVE_APP_LOCK.release()
    finally:
        af._SAVE_APP_LOCK.release()


def _race_with_save(env, monkeypatch, run_first):
    """run_first가 _af.yaml을 쓰기 직전에 멈춘 사이 다른 스레드가 같은 파일에 새 계산기를 저장한다.
    잠금이 통일돼 있으면 두 번째 저장은 첫 쓰기가 끝날 때까지 기다리고, 두 변경이 모두 남는다."""
    real = af._atomic_write_text
    paused, release = threading.Event(), threading.Event()
    first_tid = {}

    def _write(path, text):
        if threading.get_ident() == first_tid.get("id") and not paused.is_set():
            paused.set()
            assert release.wait(10)
        return real(path, text)
    monkeypatch.setattr(af, "_atomic_write_text", _write)

    errors, done_b = [], threading.Event()

    def _a():
        first_tid["id"] = threading.get_ident()
        try:
            run_first()
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    def _b():
        try:
            ok, msg = af.save_app(env["cfg"], _confirmed_app("동시 저장 계산기"), slug="e1-other")
            assert ok, msg
        except Exception as e:  # noqa: BLE001
            errors.append(e)
        finally:
            done_b.set()

    ta = threading.Thread(target=_a)
    ta.start()
    assert paused.wait(10), "첫 작업이 쓰기 단계에 도달하지 못함"
    tb = threading.Thread(target=_b)
    tb.start()
    time.sleep(0.3)
    blocked = not done_b.is_set()
    release.set()
    ta.join(15)
    tb.join(15)
    assert not errors, errors
    assert blocked, "두 번째 저장이 잠금 없이 진행됐다"
    rl.invalidate()
    return _entries(env)


def test_promote_and_save_do_not_lose_updates(env, monkeypatch, answers_match):
    _save(env, "e1-calc")
    _make_promotable(env, "e1-calc")
    data = _race_with_save(env, monkeypatch, lambda: svc.promote_calculator_to_ready("e1-calc"))
    assert data["e1-calc"]["status"] == "READY" and "e1-other" in data


def test_checklist_update_and_save_do_not_lose_updates(env, monkeypatch):
    _save(env, "e1-calc")
    first_id = _entries(env)["e1-calc"]["review_checklist"][0]["id"]
    data = _race_with_save(env, monkeypatch, lambda: svc.update_calculator_checklist(
        "e1-calc", [{"id": first_id, "checked": True}], actor_id="local-admin"))
    assert data["e1-calc"]["review_checklist"][0]["checked"] is True and "e1-other" in data


def test_delete_and_save_do_not_lose_updates(env, monkeypatch):
    _save(env, "e1-calc")
    data = _race_with_save(env, monkeypatch, lambda: af.delete_app(env["cfg"], "e1-calc"))
    assert "e1-calc" not in data and "e1-other" in data


# ══ B1 — 빈 체크리스트 ══════════════════════════════════════════════════════════

def test_empty_checklist_promote_is_rejected_without_write(env):
    _save(env, "b1-calc")
    _make_promotable(env, "b1-calc")
    _edit_entry(env, "b1-calc", review_checklist=[])
    before = env["yaml"].read_bytes()
    with pytest.raises(svc.CalculatorPromoteError, match="체크리스트가 비어"):
        svc.promote_calculator_to_ready("b1-calc")
    assert env["yaml"].read_bytes() == before


def test_normal_checklist_flow_still_promotes(env, answers_match):
    _save(env, "b1-calc")
    _make_promotable(env, "b1-calc")
    assert svc.promote_calculator_to_ready("b1-calc")["status"] == "READY"
    assert _entries(env)["b1-calc"]["status"] == "READY"


def test_existing_ready_entry_with_empty_checklist_is_left_untouched(env):
    _save(env, "b1-ready")
    _edit_entry(env, "b1-ready", status="READY", review_checklist=[], formula_confirmation=None)
    before = env["yaml"].read_bytes()
    out = svc.promote_calculator_to_ready("b1-ready")              # 재판정·변경 없음
    assert out["status"] == "READY" and "이미 READY" in out["message"]
    assert env["yaml"].read_bytes() == before


# ══ B2+B3 — Mode A formula 확정 Gate · 재확정 · 체크리스트 재생성 ═══════════════

def test_unconfirmed_formula_blocks_promote(env):
    _save(env, "b2-calc")
    _make_promotable(env, "b2-calc")
    _edit_entry(env, "b2-calc", formula_confirmation=None)         # 고아 복구 엔트리와 같은 상태
    with pytest.raises(svc.CalculatorPromoteError, match="formula 운영자 확정"):
        svc.promote_calculator_to_ready("b2-calc")
    assert _entries(env)["b2-calc"]["status"] == "HOLD"


def test_confirmation_hash_mismatch_blocks_promote(env):
    _save(env, "b2-calc")
    _make_promotable(env, "b2-calc")
    conf = dict(_entries(env)["b2-calc"]["formula_confirmation"], formula_sha256="0" * 64)
    _edit_entry(env, "b2-calc", formula_confirmation=conf)
    with pytest.raises(svc.CalculatorPromoteError, match="formula 운영자 확정"):
        svc.promote_calculator_to_ready("b2-calc")


def test_formula_change_invalidates_confirmation(env):
    _save(env, "b2-calc")
    _make_promotable(env, "b2-calc")
    r = env["client"].patch("/api/calculators/b2-calc/formula", json={"formula": "a * 3"})
    assert r.status_code == 200, r.text
    rl.invalidate()
    entry = _entries(env)["b2-calc"]
    assert "formula_confirmation" not in entry
    assert entry["formula_confirmation_invalidated"]["previous_formula_sha256"] == af.formula_sha256("a * 2")
    with pytest.raises(svc.CalculatorPromoteError, match="formula 운영자 확정"):
        svc.promote_calculator_to_ready("b2-calc")


def test_same_formula_patch_keeps_confirmation(env):
    _save(env, "b2-calc")
    conf = _entries(env)["b2-calc"]["formula_confirmation"]
    assert env["client"].patch("/api/calculators/b2-calc/formula", json={"formula": "a * 2"}).status_code == 200
    rl.invalidate()
    assert _entries(env)["b2-calc"]["formula_confirmation"] == conf


@pytest.mark.parametrize("fields", [{"formula_confirmation": None},                     # 확정 이력 없음
                                    {"formula_confirmation": None, "source": "seed"}])  # App Factory 아님
def test_formula_patch_on_non_target_entry_is_noop_for_registry(env, fields):
    _save(env, "b2-calc")
    _edit_entry(env, "b2-calc", **fields)
    before = env["yaml"].read_bytes()
    r = env["client"].patch("/api/calculators/b2-calc/formula", json={"formula": "a * 3"})
    assert r.status_code == 200, r.text
    assert svc.get_calculator_formula("b2-calc")["formula"] == "a * 3"
    assert env["yaml"].read_bytes() == before


def test_invalidation_failure_does_not_save_formula(env, monkeypatch):
    _save(env, "b2-calc")
    monkeypatch.setattr(af, "invalidate_formula_confirmation",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("registry read boom")))
    r = env["client"].patch("/api/calculators/b2-calc/formula", json={"formula": "a * 3"})
    assert r.status_code == 400 and "저장하지 않았습니다" in r.text
    assert svc.get_calculator_formula("b2-calc")["formula"] == "a * 2"


def test_reconfirm_current_formula_then_promote(env, answers_match):
    _save(env, "b2-calc")
    _make_promotable(env, "b2-calc")
    assert env["client"].patch("/api/calculators/b2-calc/formula", json={"formula": "a * 3"}).status_code == 200
    body = env["client"].post("/api/calculators/b2-calc/formula/confirm",
                              json={"formula_sha256": af.formula_sha256("a * 3")}).json()
    assert body["success"] is True and body["data"]["changed"] is True, body
    rl.invalidate()
    conf = _entries(env)["b2-calc"]["formula_confirmation"]
    assert conf["method"] == "saved_formula_confirm" and conf["formula_sha256"] == af.formula_sha256("a * 3")
    assert svc.promote_calculator_to_ready("b2-calc")["status"] == "READY"


def test_reconfirm_is_idempotent_without_write(env):
    _save(env, "b2-calc")
    before = env["yaml"].read_bytes()
    body = env["client"].post("/api/calculators/b2-calc/formula/confirm",
                              json={"formula_sha256": af.formula_sha256("a * 2")}).json()
    assert body["success"] is True and body["data"]["changed"] is False
    assert env["yaml"].read_bytes() == before


def test_invalid_reconfirm_requests_are_rejected_without_write(env, monkeypatch):
    _save(env, "b2-calc")
    _edit_entry(env, "b2-calc", formula_confirmation=None)
    before = env["yaml"].read_bytes()
    c = env["client"]
    assert c.post("/api/calculators/b2-calc/formula/confirm", json={"formula_sha256": "zz"}).status_code == 422
    assert c.post("/api/calculators/b2-calc/formula/confirm",
                  json={"formula_sha256": af.formula_sha256("a * 2"), "extra": 1}).status_code == 422
    body = c.post("/api/calculators/b2-calc/formula/confirm", json={"formula_sha256": "1" * 64}).json()
    assert body["success"] is False and body["error"]["code"] == "FORMULA_MISMATCH"
    _edit_entry(env, "b2-calc", status="READY")
    before = env["yaml"].read_bytes()
    body = c.post("/api/calculators/b2-calc/formula/confirm",
                  json={"formula_sha256": af.formula_sha256("a * 2")}).json()
    assert body["error"]["code"] == "NOT_HOLD"
    assert env["yaml"].read_bytes() == before
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    assert c.post("/api/calculators/b2-calc/formula/confirm",
                  json={"formula_sha256": af.formula_sha256("a * 2")}).status_code == 401


def test_reconfirm_not_applicable_to_date_based_entry(env):
    _save(env, "b2-calc")
    _edit_entry(env, "b2-calc", tier_subtype="B", compute_type="date_based_custom", formula_confirmation=None)
    before = env["yaml"].read_bytes()
    body = env["client"].post("/api/calculators/b2-calc/formula/confirm",
                              json={"formula_sha256": af.formula_sha256("a * 2")}).json()
    assert body["error"]["code"] == "NOT_APPLICABLE"
    assert env["yaml"].read_bytes() == before


@pytest.mark.parametrize("entry,slug,expected", [
    ({}, "x", True),
    ({"contract_source": {"contract_slug": "c"}}, "x", False),          # Mode B — 기존 정책 유지
    ({"compute_type": "date_based"}, "x", False),
    ({"compute_type": "date_based_custom"}, "x", False),
    ({"tier_subtype": "B"}, "x", False),
    ({}, "자동차_취등록세_계산기", False),                                # CODE_BASED_SLUGS
])
def test_formula_gate_scope_is_mode_a_with_formula_only(entry, slug, expected):
    from modules.review_center import CODE_BASED_SLUGS
    if slug != "x":
        assert slug in CODE_BASED_SLUGS
    assert af.formula_confirmation_required(slug, entry, "a * 2") is expected
    assert af.formula_confirmation_required("x", {}, "") is False
    assert af.formula_confirmation_required("x", {}, "{}") is False


def test_mode_b_entry_is_not_blocked_by_formula_gate(env, answers_match):
    _save(env, "b2-modeb")
    _make_promotable(env, "b2-modeb")
    _edit_entry(env, "b2-modeb", formula_confirmation=None,
                contract_source={"contract_slug": "c", "formula_status": "operator_confirmed"})
    assert svc.promote_calculator_to_ready("b2-modeb")["status"] == "READY"


def test_checklist_regenerate_requires_admin(env, monkeypatch):
    _save(env, "b3-calc")
    _edit_entry(env, "b3-calc", review_checklist=[])
    before = env["yaml"].read_bytes()
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    assert env["client"].post("/api/calculators/b3-calc/checklist/regenerate").status_code == 401
    assert env["yaml"].read_bytes() == before


def test_checklist_regenerate_refuses_to_overwrite_existing_items(env):
    _save(env, "b3-calc")
    before = env["yaml"].read_bytes()
    body = env["client"].post("/api/calculators/b3-calc/checklist/regenerate").json()
    assert body["success"] is False and body["error"]["code"] == "CHECKLIST_EXISTS"
    assert env["yaml"].read_bytes() == before


def test_checklist_regenerate_fills_empty_hold_checklist(env):
    _save(env, "b3-calc")
    _edit_entry(env, "b3-calc", review_checklist=[])
    body = env["client"].post("/api/calculators/b3-calc/checklist/regenerate").json()
    assert body["success"] is True, body
    rl.invalidate()
    items = _entries(env)["b3-calc"]["review_checklist"]
    assert items and all(i.get("checked") is False for i in items)
    assert any(i.get("severity") == "critical" for i in items)


def test_checklist_regenerate_refuses_ready_entry(env):
    _save(env, "b3-calc")
    _edit_entry(env, "b3-calc", review_checklist=[], status="READY")
    before = env["yaml"].read_bytes()
    body = env["client"].post("/api/calculators/b3-calc/checklist/regenerate").json()
    assert body["error"]["code"] == "NOT_HOLD"
    assert env["yaml"].read_bytes() == before
