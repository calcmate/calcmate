# -*- coding: utf-8 -*-
"""tests/test_content_sync_enabled_reload.py — STEP OPS-SCHED-03 검증.

OPS-SCHED-01/02에서 확정된 문제: modules.content_sync.run_sync_loop()가 시작
시점의 CONTENT_SYNC.enabled만 들고 있어, 실행 중 config.yaml에서 enabled=false로
바뀌어도 이미 떠 있는 루프(예: Task Scheduler가 기동한 run_sync.py)가 이를
반영하지 못하고 계속 자동 실행되던 문제를 보완했는지 검증한다.

실제 WordPress/Google Sheets/Telegram 호출, 실제 무한 루프, 실제 Task Scheduler는
전혀 건드리지 않는다 — run_sync_once()는 fake로 완전히 대체하고, 루프는 fake clock +
capped time.sleep으로 정해진 tick 수만큼만 돈 뒤 강제 종료한다.
"""
import sys
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest
import yaml

import modules.content_sync as CS


class _StopLoop(Exception):
    """테스트에서 run_sync_loop()의 while True를 안전하게 끊기 위한 신호."""


def _write_config(tmp_path, enabled: bool):
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "config.yaml").write_text(
        yaml.dump({"CONTENT_SYNC": {"enabled": enabled, "run_at": "03:00",
                                     "full_scan_weekday": 0, "recent_days": 30,
                                     "poll_seconds": 60}}, allow_unicode=True),
        encoding="utf-8",
    )


def _cfg(tmp_path, enabled: bool):
    _write_config(tmp_path, enabled)
    return {
        "_root": str(tmp_path),
        "CONTENT_SYNC": {"enabled": enabled, "run_at": "03:00",
                          "full_scan_weekday": 0, "recent_days": 30, "poll_seconds": 60},
    }


class _FakeNow(datetime):
    """datetime.now()만 오버라이드 — _due_now()가 항상 03:00 윈도우 안에 있다고 보게 한다."""
    _current = datetime(2026, 1, 1, 3, 0, 0)

    @classmethod
    def now(cls, tz=None):
        return cls._current


# ─────────────────────────────────────────────────────────────────────────
# _content_sync_enabled_now() 단위 테스트 — OFF/ON 전환의 핵심 로직
# ─────────────────────────────────────────────────────────────────────────

def test_enabled_now_reads_true_from_disk(tmp_path):
    cfg = _cfg(tmp_path, enabled=True)
    assert CS._content_sync_enabled_now(cfg, fallback=False) is True


def test_enabled_now_reads_false_from_disk(tmp_path):
    cfg = _cfg(tmp_path, enabled=False)
    assert CS._content_sync_enabled_now(cfg, fallback=True) is False


def test_enabled_now_reflects_change_between_calls(tmp_path):
    """TEST B/C 핵심: 같은 cfg 객체로, 파일을 바꿔가며 두 번 호출 — 매번 최신 값을 봐야 한다."""
    cfg = _cfg(tmp_path, enabled=True)
    assert CS._content_sync_enabled_now(cfg, fallback=True) is True

    _write_config(tmp_path, enabled=False)   # 실행 중 OFF 전환
    assert CS._content_sync_enabled_now(cfg, fallback=True) is False

    _write_config(tmp_path, enabled=True)    # OFF -> ON
    assert CS._content_sync_enabled_now(cfg, fallback=False) is True


def test_enabled_now_falls_back_when_file_missing(tmp_path):
    """재로딩 실패(파일 없음) 시 기존 값을 그대로 유지 — 오동작 방지."""
    cfg = {"_root": str(tmp_path / "does-not-exist")}
    assert CS._content_sync_enabled_now(cfg, fallback=True) is True
    assert CS._content_sync_enabled_now(cfg, fallback=False) is False


def test_enabled_now_missing_key_preserves_default_semantics(tmp_path):
    """CONTENT_SYNC 섹션 자체가 없는 config.yaml — 기존 cs.get('enabled', True) 의미 보존."""
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir(parents=True, exist_ok=True)
    (cfg_dir / "config.yaml").write_text(yaml.dump({}), encoding="utf-8")
    cfg = {"_root": str(tmp_path)}
    assert CS._content_sync_enabled_now(cfg, fallback=True) is True


# ─────────────────────────────────────────────────────────────────────────
# run_sync_loop() 통합 테스트 — fake clock + capped sleep
# ─────────────────────────────────────────────────────────────────────────

def _run_loop_n_ticks(monkeypatch, cfg, n_ticks, on_tick=None):
    """time.sleep을 가로채 n_ticks번째 호출에서 _StopLoop을 던져 무한루프를 안전하게 끊는다."""
    calls = {"n": 0}

    def _fake_sleep(seconds):
        calls["n"] += 1
        if on_tick:
            on_tick(calls["n"])
        if calls["n"] >= n_ticks:
            raise _StopLoop()

    monkeypatch.setattr(CS.time, "sleep", _fake_sleep)
    monkeypatch.setattr(CS, "datetime", _FakeNow)
    monkeypatch.setattr(CS, "catch_up_if_needed", lambda cfg, adapter=None: None)
    with pytest.raises(_StopLoop):
        CS.run_sync_loop(cfg, poll_seconds=1)


def test_enabled_false_at_start_skips_automatic_run(tmp_path, monkeypatch):
    """TEST A — 시작부터 OFF: due 윈도우 안이어도 자동 Sync가 실행되지 않아야 한다."""
    cfg = _cfg(tmp_path, enabled=False)
    sync_calls = []
    monkeypatch.setattr(CS, "run_sync_once", lambda cfg, mode="recent", adapter=None: sync_calls.append(mode))

    _FakeNow._current = datetime(2026, 1, 1, 3, 0, 0)
    _run_loop_n_ticks(monkeypatch, cfg, n_ticks=2)

    assert sync_calls == []
    assert not CS._lock_path(cfg).exists()


def test_enabled_flips_off_mid_loop_blocks_pending_run(tmp_path, monkeypatch):
    """TEST B(가장 중요) — 실행 중 OFF 전환: tick1에서 enabled=true였지만 lock이 바빠
    보류된 상태에서 config가 false로 바뀌면, lock이 풀려도 tick2는 실행하면 안 된다."""
    cfg = _cfg(tmp_path, enabled=True)
    sync_calls = []
    monkeypatch.setattr(CS, "run_sync_once", lambda cfg, mode="recent", adapter=None: sync_calls.append(mode))

    lock_busy_for_tick1 = {"acquired_once": False}
    real_acquire = CS._acquire_lock

    def _fake_acquire(cfg, stale_seconds=3600):
        if not lock_busy_for_tick1["acquired_once"]:
            lock_busy_for_tick1["acquired_once"] = True
            return False   # tick1: 다른 동기화가 진행 중이라고 가정 — 이번 tick은 건너뜀
        return real_acquire(cfg, stale_seconds)

    monkeypatch.setattr(CS, "_acquire_lock", _fake_acquire)

    def _on_tick(n):
        if n == 1:
            _write_config(tmp_path, enabled=False)   # tick1과 tick2 사이에 OFF로 전환

    _FakeNow._current = datetime(2026, 1, 1, 3, 0, 0)
    _run_loop_n_ticks(monkeypatch, cfg, n_ticks=2, on_tick=_on_tick)

    assert sync_calls == [], "OFF 전환 이후에는 lock이 풀려도 자동 실행되면 안 된다"


def test_enabled_off_then_on_allows_next_due_tick(tmp_path, monkeypatch):
    """TEST C — OFF -> ON: 같은 due 윈도우 안에서 다시 켜지면 다음 tick에서 실행돼야 한다."""
    cfg = _cfg(tmp_path, enabled=False)
    sync_calls = []
    monkeypatch.setattr(CS, "run_sync_once", lambda cfg, mode="recent", adapter=None: sync_calls.append(mode))

    def _on_tick(n):
        if n == 1:
            _write_config(tmp_path, enabled=True)   # tick1 이후 다시 ON

    _FakeNow._current = datetime(2026, 1, 1, 3, 0, 0)
    _run_loop_n_ticks(monkeypatch, cfg, n_ticks=2, on_tick=_on_tick)

    assert sync_calls == ["recent"], "다시 켜지면 다음 due tick에서는 정상 실행돼야 한다"
    assert not CS._lock_path(cfg).exists()   # 정상 실행 후 lock 해제 확인


def test_enabled_true_preserves_existing_run_and_dedup_behavior(tmp_path, monkeypatch):
    """TEST D — 기존 정상 동작 보존: enabled=true면 due tick에서 정상 실행되고,
    같은 날 두 번째 tick에서는 last_run_date 가드로 중복 실행되지 않는다(기존 동작)."""
    cfg = _cfg(tmp_path, enabled=True)
    sync_calls = []
    monkeypatch.setattr(CS, "run_sync_once", lambda cfg, mode="recent", adapter=None: sync_calls.append(mode))

    _FakeNow._current = datetime(2026, 1, 1, 3, 0, 0)
    _run_loop_n_ticks(monkeypatch, cfg, n_ticks=3)

    assert sync_calls == ["recent"], "enabled=true면 정상 실행되고, 같은 날 재실행은 없어야 한다(기존 동작)"
