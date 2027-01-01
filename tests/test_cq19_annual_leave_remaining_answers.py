# -*- coding: utf-8 -*-
"""CQ-19 / AP-9.1: 연차 잔여일 정답이 발생·가산·한도·기간 계산의 오류를 잡는지 확인한다."""
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_annual_leave_remaining

SLUG = "annual-leave-remaining"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_annual_leave_remaining()
    assert len(results) == 95
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("right,wrong", [
    ("BASE_DAYS = 15", "BASE_DAYS = 14"), ("BASE_DAYS = 15", "BASE_DAYS = 16"),
    ("MAX_DAYS = 25", "MAX_DAYS = 24"), ("MAX_DAYS = 25", "MAX_DAYS = 26"),
    ("FIRST_YEAR_MAX = 11", "FIRST_YEAR_MAX = 10"), ("FIRST_YEAR_MAX = 11", "FIRST_YEAR_MAX = 12"),
    ("Math.floor((n - 1) / 2)", "Math.floor(n / 2)"),                                  # 2년 차부터 가산
    ("Math.floor((n - 1) / 2)", "Math.floor((n - 1) / 3)"),
    ("while (after(months) > t)", "while (after(months) >= t)"),                        # 하루 늦게 생김
    ("new Date(Date.UTC(y, m + 1, 1));\n  }", "new Date(Date.UTC(y, m + 1, 0));\n  }"),   # 월말 입사를 하루 이르게
    ("total = low_attendance ? 12 - missed_months", "total = low_attendance ? 11 - missed_months"),
    ("Math.max(0, full - missed_months)", "full"),
    ("Math.ceil(total * h100 / 500)", "Math.floor(total * h100 / 500)"),               # 1시간 미만 버림
    ("weekly_hours < 15", "weekly_hours <= 15"),
    ("* 100 - Math.round(used_days * 800)", "* 100 - Math.floor(used_days) * 800"),                     # 반차 버림
])
def test_wrong_rule_is_caught(right, wrong):
    assert JS.count(right) == 1
    assert _status(JS.replace(right, wrong)) == EP.MISMATCH
