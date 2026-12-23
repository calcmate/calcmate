"""tests/test_oneoff_single_owner_hardening.py
CALCMATE-SCHEDULER-ONEOFF-SINGLE-OWNER-HARDENING-IMPLEMENT-01

M1 production owner gate / M2 Topic 전용 draft 포함 중복검사 / M3 lock 후 재확인 +
결과 덮어쓰기 방지 / S1 원자적 lock / S2 Planner helper 재사용 검증.

전부 tmp_path 격리 파일/SQLite만 사용한다. 실제 WP·AI 호출 없음
(requests.get은 fake로 대체, 실제 config/DB/schedule 파일 미사용).
"""
import json
import os
import sys
import threading
import time as _real_time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import modules.scheduler as sch
import modules.topic_pool as tp
import modules.topic_publish_adapter as tpa

KST = sch.KST
DRAFT_599_SLUG = "e2e-test-draft-bmi-20260926-021349-c5b365"
ALLOWED_STATUSES = {"pending", "completed", "failed"}


class _StopLoop(BaseException):
    """루프의 except Exception에 잡히지 않고 while True를 끊는 신호."""


def _cfg(tmp_path, target="production"):
    (tmp_path / "config").mkdir(exist_ok=True)
    (tmp_path / "config" / "config.yaml").write_text(
        "BLOG_SCHEDULE:\n  enabled: false\n", encoding="utf-8")
    cfg = {"_root": str(tmp_path), "scheduler_line": "blog",
           "BLOG_SCHEDULE": {"enabled": False}}
    if target is not None:
        cfg["_wp_target"] = target
    return cfg


def _add_due(cfg, topic_id="topic_x"):
    past = datetime.now(KST) - timedelta(minutes=1)
    return sch.add_oneoff_reservation(cfg, past, "draft", topic_id=topic_id)


def _status(cfg, rid):
    return next(e for e in sch.load_oneoff(cfg) if e["id"] == rid)


def _one_tick(monkeypatch):
    """time.sleep을 1회 호출되면 루프를 끊도록 교체."""
    def _fake_sleep(_s):
        raise _StopLoop()
    monkeypatch.setattr(sch.time, "sleep", _fake_sleep)


def _counting_resolver(calls, delay=0.0):
    def _resolve(mode, topic_id=None):
        def _run(cfg, max_count=1):
            calls.append(topic_id)
            if delay:
                threading.Event().wait(delay)
            return {"produced": 1, "reason": "", "results": []}
        return _run
    return _resolve


# ── A: non-production cfg → 소비 0 (lock/상태/조회 전부 없음) ────────────────

@pytest.mark.parametrize("target", [None, "local"])
def test_a_non_production_cfg_consumes_nothing(tmp_path, monkeypatch, target):
    cfg = _cfg(tmp_path, target=target)
    r = _add_due(cfg)
    calls, due_calls = [], []
    real_due = sch.get_due_oneoff
    monkeypatch.setattr(sch, "get_due_oneoff", lambda *a, **k: due_calls.append(1) or real_due(*a, **k))
    _one_tick(monkeypatch)
    with pytest.raises(_StopLoop):
        sch.run_oneoff_scheduler_loop(cfg, _counting_resolver(calls), poll_seconds=1)
    assert calls == []
    assert due_calls == []                       # 예약 조회조차 하지 않음
    assert _status(cfg, r["id"])["status"] == "pending"
    assert not sch._oneoff_lock_path(cfg).exists()


def test_a2_unofficial_launchers_do_not_set_production_marker():
    """Streamlit(dashboard.py)·standalone launcher는 _wp_target을 붙이지 않으므로
    M1 gate에 의해 소비하지 않는다(정적 확인).
    dashboard.py는 커밋 6c9f78c(refactor: remove Streamlit dashboard)에서 삭제됐다 — 삭제된 launcher는
    marker를 붙일 수 없으므로, 다시 생기면 같은 검사를 그대로 적용한다."""
    removed_launchers = {"dashboard.py"}
    for rel in ("dashboard.py", "scripts/run_blog_oneoff_scheduler_loop.py"):
        path = ROOT / rel
        if rel in removed_launchers and not path.exists():
            continue
        src = path.read_text(encoding="utf-8")
        assert "_wp_target" not in src, rel
        assert "wp_target=" not in src, rel


# ── B: production cfg → 정상 소비 ─────────────────────────────────────────────

def test_b_production_cfg_consumes_once(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    r = _add_due(cfg)
    calls = []
    _one_tick(monkeypatch)
    with pytest.raises(_StopLoop):
        sch.run_oneoff_scheduler_loop(cfg, _counting_resolver(calls), poll_seconds=1)
    assert calls == ["topic_x"]
    assert _status(cfg, r["id"])["status"] == "completed"
    assert not sch._oneoff_lock_path(cfg).exists()


# ── C: production 루프 2개가 같은 예약을 동시에 발견 → 실행 1회 ──────────────

def test_c_two_production_loops_execute_once(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    r = _add_due(cfg)
    calls = []
    barrier = threading.Barrier(2, timeout=10)
    seen = threading.local()
    real_due = sch.get_due_oneoff

    def _due_with_barrier(*a, **k):
        out = real_due(*a, **k)
        if not getattr(seen, "done", False):      # 스레드별 첫 조회 직후 동시 진입
            seen.done = True
            barrier.wait()
        return out

    monkeypatch.setattr(sch, "get_due_oneoff", _due_with_barrier)
    _one_tick(monkeypatch)
    errors = []

    def _worker():
        try:
            sch.run_oneoff_scheduler_loop(dict(cfg), _counting_resolver(calls, delay=0.3),
                                          poll_seconds=1)
        except _StopLoop:
            pass
        except BaseException as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=_worker) for _ in range(2)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(15)
    assert errors == []
    assert calls == ["topic_x"]
    assert _status(cfg, r["id"])["status"] == "completed"
    assert not sch._oneoff_lock_path(cfg).exists()


# ── D: lock 전 스냅샷은 pending이지만 실제로는 이미 completed → 실행 안 함 ────

def test_d_stale_snapshot_is_rechecked_after_lock(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    r = _add_due(cfg)
    stale = [dict(e) for e in sch.get_due_oneoff(cfg)]          # pending 스냅샷
    assert sch.mark_oneoff_result(cfg, r["id"], "completed", {"produced": 1, "by": "A"})
    real_due = sch.get_due_oneoff
    state = {"n": 0}

    def _due(*a, **k):
        state["n"] += 1
        return stale if state["n"] == 1 else real_due(*a, **k)

    monkeypatch.setattr(sch, "get_due_oneoff", _due)
    calls = []
    _one_tick(monkeypatch)
    with pytest.raises(_StopLoop):
        sch.run_oneoff_scheduler_loop(cfg, _counting_resolver(calls), poll_seconds=1)
    assert calls == []
    e = _status(cfg, r["id"])
    assert e["status"] == "completed" and e["result"]["by"] == "A"
    assert not sch._oneoff_lock_path(cfg).exists()


# ── E: 확정된 예약 결과를 stale 실행자가 덮어쓰지 못함 ───────────────────────

@pytest.mark.parametrize("first,second", [("completed", "failed"), ("failed", "completed"),
                                          ("completed", "completed")])
def test_e_mark_result_does_not_overwrite_final_state(tmp_path, first, second):
    cfg = _cfg(tmp_path)
    r = _add_due(cfg)
    assert sch.mark_oneoff_result(cfg, r["id"], first, {"who": "A"}) is True
    before = _status(cfg, r["id"])
    assert sch.mark_oneoff_result(cfg, r["id"], second, {"who": "B"}) is False
    assert _status(cfg, r["id"]) == before


# ── F/G: Topic 전용 중복검사 (draft 포함, fail-closed) ───────────────────────

class _Resp:
    def __init__(self, code, data):
        self.status_code, self._data = code, data

    def json(self):
        if isinstance(self._data, Exception):
            raise self._data
        return self._data


def _prod_like_cfg():
    return {"WORDPRESS_URL": "https://prod-wp.invalid", "WORDPRESS_USERNAME": "u",
            "WORDPRESS_APP_PASSWORD": "p"}


def _fake_wp_get(seen):
    """실제 WP처럼 status 미지정이면 publish만, 지정하면 draft 599도 반환."""
    def _get(url, params=None, auth=None, timeout=None):
        seen.append(dict(params or {}))
        statuses = (params or {}).get("status", "publish")
        if (params or {}).get("slug") == DRAFT_599_SLUG and "draft" in statuses:
            return _Resp(200, [{"id": 599, "slug": DRAFT_599_SLUG, "status": "draft"}])
        return _Resp(200, [])
    return _get


def test_f_draft_599_slug_detected_as_duplicate(monkeypatch):
    import requests
    seen = []
    monkeypatch.setattr(requests, "get", _fake_wp_get(seen))
    dup = tpa.check_topic_wp_duplicate(_prod_like_cfg(), DRAFT_599_SLUG)
    assert dup["confirmed"] is True and dup["exists"] is True and dup["wp_post_id"] == 599
    assert seen[0]["status"] == "publish,draft,pending,private,future"
    assert seen[0]["context"] == "edit"
    assert tpa._default_dup_check_fn(_prod_like_cfg(), DRAFT_599_SLUG)["exists"] is True


def test_f2_golden10_check_still_publish_only_and_would_miss_draft(monkeypatch):
    """대조군: Golden10용 _check_wp_duplicate는 변경 없이 status 미지정 → draft 미검출."""
    import requests
    from modules.blog_scheduler_adapter import _check_wp_duplicate
    seen = []
    monkeypatch.setattr(requests, "get", _fake_wp_get(seen))
    dup = _check_wp_duplicate(_prod_like_cfg(), DRAFT_599_SLUG)
    assert "status" not in seen[0]
    assert dup["exists"] is False


def _topic_cfg(tmp_path):
    return {"_root": str(tmp_path), "SQLITE_PATH": "t.db", "DB_ADAPTER": "sqlite",
            **_prod_like_cfg()}


def _scheduled_topic(cfg, slug):
    from adapters.db.factory import get_calculator_storage_adapter
    get_calculator_storage_adapter(cfg).insert("calculators", {
        "id": "calc_seed_001", "slug": "seed-calc", "name": "테스트 계산기",
        "category": "테스트", "faq": "[]"})
    t = tp.create_topic(cfg, slug=slug, topic="t", title="t", intent="howto",
                        calculator_id="calc_seed_001")
    tp.transition_status(cfg, t["topic_id"], "approved", actor="t", reason="r")
    return tp.transition_status(cfg, t["topic_id"], "scheduled", actor="t", reason="r")


def _gen(cfg, post, save=False, intent=None):
    return {"article_content": "<p>" + ("본문 " * 60) + "</p>", "blocked": False,
            "integrity_failed": []}


def test_f3_run_topic_with_existing_draft_does_not_publish(tmp_path, monkeypatch):
    import requests
    monkeypatch.setattr(requests, "get", _fake_wp_get([]))
    cfg = _topic_cfg(tmp_path)
    t = _scheduled_topic(cfg, DRAFT_599_SLUG)
    published = []
    res = tpa.run_topic_once_wp(cfg, t["topic_id"], generate_fn=_gen,
                                publish_fn=lambda *a, **k: published.append(1) or {"status": "draft"})
    assert published == []
    assert res["produced"] == 0 and res["reason"] == "wp_duplicate_exists"
    assert tp.get_topic(cfg, t["topic_id"])["status"] == "publish_failed"


@pytest.mark.parametrize("behavior", ["raise", "http_500", "not_list", "bad_json", "no_auth", "no_url"])
def test_g_duplicate_api_failure_fails_closed(tmp_path, monkeypatch, behavior):
    import requests

    def _get(url, params=None, auth=None, timeout=None):
        if behavior == "raise":
            raise requests.ConnectionError("down")
        if behavior == "http_500":
            return _Resp(500, [])
        if behavior == "not_list":
            return _Resp(200, {"code": "x"})
        return _Resp(200, ValueError("bad json"))

    monkeypatch.setattr(requests, "get", _get)
    cfg = _prod_like_cfg()
    if behavior == "no_auth":
        cfg["WORDPRESS_APP_PASSWORD"] = ""
    if behavior == "no_url":
        cfg["WORDPRESS_URL"] = ""
    dup = tpa.check_topic_wp_duplicate(cfg, "any-slug")
    assert dup["confirmed"] is False and dup["exists"] is False

    tcfg = {**_topic_cfg(tmp_path), **cfg}
    t = _scheduled_topic(tcfg, f"slug-{behavior}")
    published = []
    res = tpa.run_topic_once_wp(tcfg, t["topic_id"], generate_fn=_gen,
                                publish_fn=lambda *a, **k: published.append(1) or {"status": "draft"})
    assert published == []
    assert res["reason"] == "duplicate_check_failed"


# ── H: Golden10 경로 불변 / S2: Planner는 Topic helper 재사용 ────────────────

def test_h_golden10_path_still_uses_original_check():
    src = (ROOT / "modules" / "blog_scheduler_adapter.py").read_text(encoding="utf-8")
    assert 'params={"slug": slug, "per_page": 1}' in src
    assert "_check_wp_duplicate(cfg, gc.slug)" in src or "_check_wp_duplicate(" in src


def test_s2_planner_default_reuses_topic_helper(monkeypatch):
    import modules.publishing_planner as pp
    seen = []
    monkeypatch.setattr(tpa, "check_topic_wp_duplicate",
                        lambda cfg, slug: seen.append(slug) or {"exists": True, "confirmed": True})
    assert pp._default_dup_check_fn({}, "s1")["exists"] is True
    assert seen == ["s1"]


# ── I: add_oneoff_reservation 기존 동작 유지 ─────────────────────────────────

def test_i_add_reservation_unchanged_and_releases_lock(tmp_path):
    cfg = _cfg(tmp_path)
    at = datetime.now(KST) + timedelta(hours=1)
    a = sch.add_oneoff_reservation(cfg, at, "draft", topic_id="t1")
    b = sch.add_oneoff_reservation(cfg, at, "draft", topic_id="t2")
    assert a["status"] == "pending" and a["duplicate"] is False
    assert b["duplicate"] is True and b["id"] == a["id"]     # 기존 dedup 계약 그대로
    assert not sch._oneoff_lock_path(cfg).exists()


def test_i2_add_fails_while_other_owner_holds_lock(tmp_path):
    cfg = _cfg(tmp_path)
    token = sch._acquire_oneoff_lock(cfg)
    try:
        with pytest.raises(RuntimeError):
            sch.add_oneoff_reservation(cfg, datetime.now(KST), "draft",
                                       lock_retries=2, lock_retry_interval=0.01)
        # LOCK-HARDENING(657a78c): lock 파일에는 owner token dict가 JSON으로 기록된다
        assert json.loads(sch._oneoff_lock_path(cfg).read_text(encoding="utf-8")) == token
    finally:
        sch._release_oneoff_lock(cfg, token)


# ── J: 새로운 예약 상태값이 생기지 않음 ──────────────────────────────────────

def test_j_no_new_reservation_status(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    _add_due(cfg, "a")
    _one_tick(monkeypatch)
    with pytest.raises(_StopLoop):
        sch.run_oneoff_scheduler_loop(cfg, _counting_resolver([]), poll_seconds=1)
    assert {e["status"] for e in sch.load_oneoff(cfg)} <= ALLOWED_STATUSES
    with pytest.raises(ValueError):
        sch.mark_oneoff_result(cfg, "x", "running")


# ── S1: 원자적 lock + owner token + 자기 lock만 해제 + stale 정책 유지 ────────

def test_s1_token_and_exclusive_acquire(tmp_path):
    cfg = _cfg(tmp_path)
    token = sch._acquire_oneoff_lock(cfg)
    try:
        # LOCK-HARDENING(657a78c): token은 {pid, process_start_time, token(uuid hex), created_at} dict
        assert isinstance(token, dict)
        assert token["pid"] == os.getpid() and len(token["token"]) == 32 and token["created_at"]
        assert "process_start_time" in token
        assert json.loads(sch._oneoff_lock_path(cfg).read_text(encoding="utf-8")) == token
        assert sch._acquire_oneoff_lock(cfg) is False
    finally:
        assert sch._release_oneoff_lock(cfg, token) is True
    assert not sch._oneoff_lock_path(cfg).exists()


def test_s1_release_never_deletes_foreign_lock(tmp_path):
    cfg = _cfg(tmp_path)
    p = sch._oneoff_lock_path(cfg)
    p.write_text("99999:foreign:2026-01-01T00:00:00+09:00", encoding="utf-8")
    assert sch._release_oneoff_lock(cfg, "123:mine:x") is False
    assert sch._release_oneoff_lock(cfg) is False
    assert p.exists()


def test_s1_stale_lock_replaced_fresh_lock_kept(tmp_path):
    cfg = _cfg(tmp_path)
    p = sch._oneoff_lock_path(cfg)
    p.write_text("old", encoding="utf-8")
    assert sch._acquire_oneoff_lock(cfg, stale_seconds=1800) is False   # fresh → 유지
    old = _real_time.time() - 1801
    os.utime(p, (old, old))
    # LOCK-HARDENING(657a78c): owner를 확인할 수 없는(구형식·손상) stale lock은 자동 삭제하지 않는다
    assert sch._acquire_oneoff_lock(cfg, stale_seconds=1800) is False
    assert p.read_text(encoding="utf-8") == "old"
    if os.name != "nt":
        pytest.skip("프로세스 시작 시각 확인은 Windows에서만 지원한다. 다른 OS에서는 잠금을 유지한다")
    # owner가 확인되고 종료(PID 재사용 확정)된 stale lock은 재획득한다 — 현재 PID지만 기록된 시작 시각이
    # 이 프로세스 생성 시각보다 이르므로 같은 프로세스가 아님이 확정된다.
    dead_owner = {"pid": os.getpid(), "process_start_time": 1.0,
                  "token": "f" * 32, "created_at": "2026-01-01T00:00:00+09:00"}
    p.write_text(json.dumps(dead_owner, separators=(",", ":")), encoding="utf-8")
    os.utime(p, (old, old))
    token = sch._acquire_oneoff_lock(cfg, stale_seconds=1800)            # stale + owner 종료 → 재획득
    assert token and json.loads(p.read_text(encoding="utf-8")) == token
    sch._release_oneoff_lock(cfg, token)
