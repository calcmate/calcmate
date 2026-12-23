# -*- coding: utf-8 -*-
"""CQ-19: 연차수당 정답이 소수 일수와 원 미만 임금의 오류를 잡는지 확인한다."""
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_annual_leave_allowance

SLUG = "annual-leave-allowance"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
FORMULA = 'out["annual_leave_allowance"] = (daily_wage * unused_days);'


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_annual_leave_allowance()
    assert len(results) == 42
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("wrong", [
    "(daily_wage * Math.floor(unused_days))",               # 반일 버림
    "(daily_wage * Math.round(unused_days))",               # 반일 반올림
    "(Math.floor(daily_wage) * unused_days)",               # 임금의 원 미만 버림
    "(daily_wage * Math.min(unused_days, 25))",             # 25일로 자르기
    "Math.round(daily_wage * unused_days)",                 # 결과 반올림
    "Math.floor(daily_wage * unused_days / 10) * 10",       # 10원 미만 버림
])
def test_wrong_rule_is_caught(wrong):
    assert JS.count(FORMULA) == 1
    assert _status(JS.replace(FORMULA, f'out["annual_leave_allowance"] = {wrong};')) == EP.MISMATCH
