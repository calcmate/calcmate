# -*- coding: utf-8 -*-
"""연차수당 계산 회귀 시험. 배포된 script.js를 Node로 실행한다.

AP-9.1: 월 통상임금 ÷ 월 기준시간 × 1일 시간(근로기준법 시행령 제6조), 주 40시간보다 짧으면 시간으로(별표 2 제4호).
정답은 계산기 코드를 보지 않은 별도 에이전트의 계산과 같다(docs/calculator_factory/AP-9.1_3묶음_정답_초안.json).
"""
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("annual-leave-allowance", cases)
    assert meta.get("ok") is True, meta
    return results


def test_confirmed_answers():
    answers = json.loads((ROOT / "docs/calculator_factory/AP-9.1_3묶음_정답_초안.json").read_text(encoding="utf-8"))
    cases = answers["annual-leave-allowance"]
    assert len(cases) == 20
    for case, out in zip(cases, _run([c["inputs"] for c in cases])):
        assert out["annual_leave_allowance"] == case["expected"]["annual_leave_allowance"], case
        if "excluded" in case["expected"]:
            assert out["_hours_excluded"] == 1, case
        else:
            assert out["daily_ordinary"] == case["expected"]["daily_wage_used"], case


@pytest.mark.parametrize("inputs", [
    {}, {"unused_days": 5}, {"monthly_ordinary": 3000000}, {"monthly_ordinary": 0, "daily_wage": 0, "unused_days": 5},
    {"monthly_ordinary": -1, "unused_days": 5}, {"daily_wage": -80000, "unused_days": 5},
    {"daily_wage": 80000, "unused_days": 0}, {"daily_wage": 80000, "unused_days": -1},
    {"daily_wage": 80000, "unused_days": 5, "unused_hours": -1}, {"daily_wage": 80000, "unused_days": 5, "weekly_hours": -1},
])
def test_invalid_inputs_return_none(inputs):
    assert _run([inputs]) == [None]


def test_daily_amount_is_not_rounded_before_multiplying():
    """1일 금액을 먼저 원 단위로 맞추면 1,377,996원이 된다."""
    assert _run([{"monthly_ordinary": 3000000, "unused_days": 12}])[0]["annual_leave_allowance"] == 1377990


def test_fifteen_hours_is_the_boundary():
    under, at = _run([{"monthly_ordinary": 900000, "weekly_hours": h, "unused_days": 1} for h in (14.99, 15)])
    assert under["_hours_excluded"] == 1 and under["annual_leave_allowance"] == 0
    assert "_hours_excluded" not in at and at["annual_leave_allowance"] > 0


def test_days_and_hours_give_the_same_pay():
    """주 20시간이면 하루가 4시간이다."""
    a, b = _run([{"monthly_ordinary": 1300000, "weekly_hours": 20, "unused_days": 15},
                 {"monthly_ordinary": 1300000, "weekly_hours": 20, "unused_hours": 60}])
    assert a["annual_leave_allowance"] == b["annual_leave_allowance"] == 750000


@pytest.mark.parametrize("days,many", [(25, 0), (26, 0), (26.5, 1)])
def test_twenty_six_days_is_statutory_leave(days, many):
    """첫해 11일과 1년을 마친 다음 날의 15일은 모두 법정 연차다(대법원 2022다245419)."""
    assert _run([{"daily_wage": 100000, "unused_days": days}])[0]["_many_case"] == many
