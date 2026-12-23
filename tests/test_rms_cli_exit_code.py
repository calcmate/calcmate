# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-D4-RMS-CLI-EXIT-CODE-IMPLEMENTATION-01 — RMS CLI 종료 코드 검증.

scripts/rms_promote.py의 main()을 호출하여 종료 코드를 검증한다.
scripts.rms_promote.promote / approve_draft는 monkeypatch로 모킹하여 실제 승격이나
운영 파일 변경을 발생시키지 않는다.
"""
import contextlib
import io
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# rms_promote는 불러올 때 표준 출력을 새 객체로 바꾼다. 그대로 두면 pytest의 출력 캡처가 닫혀
# 전체 실행이 멈추므로, 불러오는 동안만 임시 출력을 준다.
with contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO())), \
        contextlib.redirect_stderr(io.TextIOWrapper(io.BytesIO())):
    import scripts.rms_promote as rms_cli


def _run_main(args: list[str], monkeypatch, promote_result=None, approve_result=None) -> int:
    """main()을 호출하고 SystemExit 종료 코드를 반환한다."""
    if promote_result is not None:
        monkeypatch.setattr(rms_cli, "promote", lambda *a, **k: promote_result)
    if approve_result is not None:
        monkeypatch.setattr(rms_cli, "approve_draft", lambda *a, **k: approve_result)

    old_argv = sys.argv
    sys.argv = ["rms_promote"] + args
    try:
        with pytest.raises(SystemExit) as exc_info:
            rms_cli.main()
        return exc_info.value.code
    finally:
        sys.argv = old_argv


# ── PROMOTED → 0 ──────────────────────────────────────────────────────────

def test_exit_code_promoted(monkeypatch):
    code = _run_main(["loan-repayment-calculator"], monkeypatch,
                     promote_result={"status": "PROMOTED", "message": "ok"})
    assert code == 0


# ── REJECTED → 1 ──────────────────────────────────────────────────────────

def test_exit_code_rejected(monkeypatch):
    code = _run_main(["loan-repayment-calculator"], monkeypatch,
                     promote_result={"status": "REJECTED", "message": "거부"})
    assert code == 1


# ── ERROR → 1 ─────────────────────────────────────────────────────────────

def test_exit_code_error(monkeypatch):
    code = _run_main(["loan-repayment-calculator"], monkeypatch,
                     promote_result={"status": "ERROR", "message": "오류"})
    assert code == 1


# ── PARTIAL → 1 ───────────────────────────────────────────────────────────

def test_exit_code_partial(monkeypatch):
    code = _run_main(["loan-repayment-calculator"], monkeypatch,
                     promote_result={"status": "PARTIAL", "message": "부분 실패"})
    assert code == 1


# ── LOCKED → 1 ────────────────────────────────────────────────────────────

def test_exit_code_locked(monkeypatch):
    code = _run_main(["loan-repayment-calculator"], monkeypatch,
                     promote_result={"status": "LOCKED", "message": "잠금"})
    assert code == 1


# ── 인자 누락 → 1 (기존 동작 유지) ────────────────────────────────────────

def test_exit_code_missing_arg(monkeypatch):
    code = _run_main([], monkeypatch)
    assert code == 1


# ── --approve 경로 ────────────────────────────────────────────────────────

def test_exit_code_approve_approved(monkeypatch):
    code = _run_main(["loan-repayment-calculator", "--approve"], monkeypatch,
                     approve_result={"status": "APPROVED", "message": "승인"})
    assert code == 0


def test_exit_code_approve_error(monkeypatch):
    code = _run_main(["loan-repayment-calculator", "--approve"], monkeypatch,
                     approve_result={"status": "ERROR", "message": "오류"})
    assert code == 1


# ── --status 경로 (읽기 전용, 종료 코드 0) ────────────────────────────────

def test_exit_code_status(monkeypatch):
    # --status는 cmd_status()에서 return(아무 sys.exit 없음)으로 종료하므로
    # SystemExit이 발생하지 않음. 정상 실행만으로 종료 코드 0임을 확인.
    old_argv = sys.argv
    sys.argv = ["rms_promote", "--status"]
    try:
        rms_cli.main()
        code = 0
    except SystemExit as e:
        code = e.code
    finally:
        sys.argv = old_argv
    assert code == 0
