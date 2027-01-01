# -*- coding: utf-8 -*-
"""CQ-19 / AP-9.1: 연차수당 정답이 소수 일수, 기준시간, 끝수의 오류를 잡는지 확인한다."""
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_annual_leave_allowance

SLUG = "annual-leave-allowance"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_annual_leave_allowance()
    assert len(results) == 62
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("right,wrong", [
    ("Math.round(unused_days * 100)", "Math.floor(unused_days) * 100"),                 # 반일 버림
    ("Math.round(unused_days * 100)", "Math.min(unused_days, 25) * 100"),               # 25일로 자르기
    ("Math.round(daily_wage * 100)", "Math.floor(daily_wage) * 100"),                   # 임금의 원 미만 버림
    ("pay = Math.round(jeon * time", "pay = Math.floor(jeon * time"),                   # 원 미만 버림
    ("Math.round(monthly_ordinary * time / (50000 * month_hours))", "Math.floor(monthly_ordinary * time / (50000 * month_hours))"),
    ("Math.round(monthly_ordinary * time / (50000 * month_hours))", "Math.round(Math.round(daily) * time / (100 * h100))"),  # 1일 금액을 먼저 반올림
    ("Math.round(h100 * 73 / 1400)", "h100 * 73 / 1400"),                               # 기준시간을 반올림하지 않음
    ("weekly_hours < 15", "weekly_hours <= 15"),
    ("Math.min(weekly_hours, 40)", "weekly_hours"),
])
def test_wrong_rule_is_caught(right, wrong):
    assert JS.count(right) == 1
    assert _status(JS.replace(right, wrong)) == EP.MISMATCH
