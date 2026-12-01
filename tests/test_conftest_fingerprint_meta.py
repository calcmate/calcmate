# -*- coding: utf-8 -*-
"""tests/test_conftest_fingerprint_meta.py — CALCMATE-TEST-ISOLATION-B1.

tests/conftest.py의 운영 상태 fingerprint가 B1 정책대로 동작하는지 확인한다.
- 운영 DB 5개·config/config.yaml·config/secrets.yaml은 열지 않고 os.stat 메타데이터만 쓴다
- data/logs/budget.json은 SHA-256을 유지한다(B1-Q1=A)
- FileNotFoundError는 "absent", 그 밖의 OSError는 "error:<예외명>" 표식 + fail-closed(B1-Q2=A)
- 변경 항목마다 "외부 프로세스 의심/미확정" 원인을 표시한다(B1-Q3=A)

모든 파일은 tmp_path 안에서만 만들고, C._REPO_ROOT를 monkeypatch로 tmp_path에 연결한다.
실제 저장소의 운영 파일은 열거나 stat하지 않는다.
"""
import builtins
import hashlib
import io
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

import conftest as C

_BUDGET = "data/logs/budget.json"
_META_FILES = tuple(rel for rel in C._FINGERPRINT_FILES if rel != _BUDGET)
_CAUSE = "외부 프로세스 의심/미확정"


def _fake_root(tmp_path, monkeypatch, *, with_budget: bytes | None = None) -> Path:
    root = tmp_path / "fake_repo"
    for rel in _META_FILES:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"production-like content for " + rel.encode("utf-8"))
    if with_budget is not None:
        b = root / _BUDGET
        b.parent.mkdir(parents=True, exist_ok=True)
        b.write_bytes(with_budget)
    monkeypatch.setattr(C, "_REPO_ROOT", root)
    return root


def _set_mtime_ns(path: Path, ns: int) -> None:
    os.utime(path, ns=(ns, ns))


def test_policy_targets_are_the_seven_production_files():
    assert len(_META_FILES) == 7
    assert C._FINGERPRINT_SHA256_FILES == frozenset({_BUDGET})
    assert {"config/config.yaml", "config/secrets.yaml"} <= set(_META_FILES)


def test_production_files_are_never_opened(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, monkeypatch)          # budget.json 없음 → SHA 경로도 open 안 함
    opened = []

    def _trap(file, *args, **kwargs):
        opened.append(str(file))
        raise AssertionError(f"운영 파일 open 금지: {file}")

    monkeypatch.setattr(builtins, "open", _trap)
    monkeypatch.setattr(io, "open", _trap)
    monkeypatch.setattr(C, "_real_open", _trap)
    monkeypatch.setattr(C, "_real_io_open", _trap)

    for rel in _META_FILES:
        assert C._file_meta(root / rel).startswith("meta:")
    fp = C._production_fingerprint()

    assert opened == []
    for rel in _META_FILES:
        assert fp[rel].startswith("meta:"), rel
    assert fp[_BUDGET] == "absent"


def test_size_change_is_detected(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, monkeypatch)
    target = root / "data/blog_auto.db"
    _set_mtime_ns(target, 1_700_000_000_000_000_000)
    before = C._file_meta(target)

    target.write_bytes(target.read_bytes() + b"x")
    _set_mtime_ns(target, 1_700_000_000_000_000_000)   # mtime은 같게 — 크기만 다르다
    after = C._file_meta(target)

    assert before != after
    assert before.split("|")[1] == after.split("|")[1]  # mtime_ns 동일


def test_mtime_change_is_detected(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, monkeypatch)
    target = root / "config/secrets.yaml"
    _set_mtime_ns(target, 1_700_000_000_000_000_000)
    before = C._file_meta(target)

    _set_mtime_ns(target, 1_700_000_001_000_000_000)   # 내용·크기는 같고 mtime만 다르다
    after = C._file_meta(target)

    assert before != after
    assert before.split("|")[0] == after.split("|")[0]  # size 동일


def test_missing_file_is_absent(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, monkeypatch)
    (root / "data/calcmate.db").unlink()

    assert C._file_meta(root / "data/calcmate.db") == "absent"
    assert C._production_fingerprint()["data/calcmate.db"] == "absent"


def test_stat_error_marks_error_and_fails_closed(tmp_path, monkeypatch):
    root = _fake_root(tmp_path, monkeypatch)
    denied = (root / "config/config.yaml")
    real_stat = os.stat

    def _stat(path, *args, **kwargs):
        if Path(os.fspath(path)) == denied:
            raise PermissionError(13, "denied", os.fspath(path))
        return real_stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", _stat)
    assert C._file_meta(denied) == "error:PermissionError"

    # 세션 시작 경로: 예외가 빠져나가지 않고 표식으로 기록된다
    before = C._production_fingerprint()
    assert before["config/config.yaml"] == "error:PermissionError"

    # 세션 종료 경로: 시작·종료 값이 같아도 오류 표식이면 실패로 만든다
    monkeypatch.setattr(C, "_production_fingerprint", lambda: dict(before))
    session = SimpleNamespace(config=SimpleNamespace(_calcmate_prod_fingerprint=dict(before)),
                              exitstatus=pytest.ExitCode.OK)
    C.pytest_sessionfinish(session, pytest.ExitCode.OK)

    assert session.exitstatus == pytest.ExitCode.TESTS_FAILED
    lines = session.config._calcmate_prod_changed
    assert len(lines) == 1
    assert lines[0].startswith("config/config.yaml")
    assert "error:PermissionError" in lines[0] and "fail-closed" in lines[0]


def test_dir_digest_error_is_marked_not_raised(tmp_path, monkeypatch):
    _fake_root(tmp_path, monkeypatch)

    def _boom(path):
        raise PermissionError(13, "denied")

    monkeypatch.setattr(C, "_dir_digest", _boom)
    fp = C._production_fingerprint()
    for rel in C._FINGERPRINT_DIRS:
        assert fp[rel + "/"] == "error:PermissionError"


def test_budget_json_keeps_sha256(tmp_path, monkeypatch):
    content = b'{"daily": {}, "monthly": {}}'
    _fake_root(tmp_path, monkeypatch, with_budget=content)

    assert C._production_fingerprint()[_BUDGET] == hashlib.sha256(content).hexdigest()


def test_change_summary_shows_cause_per_item(tmp_path, monkeypatch):
    before = {"data/blog_auto.db": "meta:1|1|100000", "config/secrets.yaml": "meta:2|2|100000",
              _BUDGET: "absent"}
    after = {"data/blog_auto.db": "meta:9|9|100000", "config/secrets.yaml": "meta:2|3|100000",
             _BUDGET: "absent"}
    monkeypatch.setattr(C, "_production_fingerprint", lambda: dict(after))
    config = SimpleNamespace(_calcmate_prod_fingerprint=before)
    session = SimpleNamespace(config=config, exitstatus=pytest.ExitCode.OK)
    C.pytest_sessionfinish(session, pytest.ExitCode.OK)
    assert session.exitstatus == pytest.ExitCode.TESTS_FAILED

    written = []
    reporter = SimpleNamespace(config=config,
                               section=lambda *a, **k: written.append(("section", a[0])),
                               write_line=lambda line, **k: written.append(("line", line)))
    C.pytest_terminal_summary(reporter)

    assert ("section", "CALCMATE PRODUCTION STATE CHANGED") in written
    lines = [text for kind, text in written if kind == "line"]
    assert len(lines) == 2
    assert lines[0].startswith("changed: config/secrets.yaml")
    assert lines[1].startswith("changed: data/blog_auto.db")
    assert all(_CAUSE in line for line in lines)
