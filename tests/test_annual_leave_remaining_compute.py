# -*- coding: utf-8 -*-
"""연차 잔여일 계산 회귀 시험. 배포된 script.js를 Node로 실행한다.

AP-9.1: 입사일과 기준일로 센다. 근로기준법 제60조, 민법 제160조, 시행령 별표 2 제4호나목,
대법원 2021다227100·2022다245419(1년을 마친 다음 날 15일이 생긴다).
"""
import json
import subprocess
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("annual-leave-remaining", cases)
    assert meta.get("ok") is True, meta
    return results


def test_confirmed_answers_with_dates():
    answers = json.loads((ROOT / "docs/calculator_factory/AP-9.1_3묶음_정답_초안.json").read_text(encoding="utf-8"))
    cases = answers["annual-leave-remaining"]
    assert len(cases) == 32
    names = {"period_start": "_period_from", "period_end": "_period_to", "next_date": "_next_date"}
    for case, out in zip(cases, _run([c["inputs"] for c in cases])):
        for key, want in case["expected"].items():
            if key == "excluded":
                assert out["_hours_excluded"] == 1, case
            else:
                assert out[names.get(key, key)] == want, (case["id"], key)


@pytest.mark.parametrize("inputs", [
    {}, {"start_date": "2026-02-30", "as_of": "2027-01-01"}, {"start_date": "2027-01-02", "as_of": "2027-01-01"},
    {"start_date": "20260101", "as_of": "2027-01-01"}, {"start_date": "2026-01-01", "as_of": "2027-13-01"},
    {"start_date": "2026-01-01", "as_of": "2027-01-01", "used_days": -1},
    {"start_date": "2026-01-01", "as_of": "2027-01-01", "used_hours": -1},
    {"start_date": "2026-01-01", "as_of": "2027-01-01", "missed_months": 1.5},
    {"start_date": "2026-01-01", "as_of": "2027-01-01", "missed_months": 13},
])
def test_invalid_inputs_return_none(inputs):
    assert _run([inputs]) == [None]


def test_exactly_one_year_gives_eleven_days():
    """정확히 1년만 일하면 15일이 생기지 않고, 하루 더 일하면 생긴다."""
    last, next_day = _run([{"start_date": "2026-01-01", "as_of": d} for d in ("2026-12-31", "2027-01-01")])
    assert (last["total_days"], next_day["total_days"]) == (11, 15)
    assert last["_next_date"] == "2027-01-01" and last["next_days"] == 15


def test_blank_date_means_today_in_korea():
    out = _run([{"start_date": "2024-01-01"}])[0]
    assert abs((date.fromisoformat(out["_as_of"]) - date.today()).days) <= 1


def test_used_hours_and_days_add_up():
    out = _run([{"start_date": "2025-01-01", "as_of": "2027-01-01", "used_days": 1.5, "used_hours": 4}])[0]
    assert out["remaining_days"] == 13 and out["remaining_hours"] == 104 and out["_left_text"] == "13일"


def test_overuse_is_shown_without_a_minus_sign():
    out = _run([{"start_date": "2025-01-01", "as_of": "2027-01-01", "used_days": 20}])[0]
    assert out["remaining_days"] == -5 and out["_over_case"] == 1 and out["_left_text"] == "5일"


@pytest.mark.parametrize("more,flag", [
    ({"weekly_hours": 14.9}, "_hours_excluded"),
    ({"weekly_hours": 20, "used_days": 1}, "_days_excluded"),                          # 시간으로 넣어야 한다
    ({"start_date": "2025-06-01", "low_attendance": 1, "missed_months": 3}, "_first_low_excluded"),
    ({"low_attendance": 1}, "_missed_excluded"),
])
def test_cases_that_cannot_be_computed_say_why(more, flag):
    out = _run([{"start_date": "2023-01-01", "as_of": "2027-01-01", **more}])[0]
    assert out[flag] == 1 and out["total_days"] == 0


@pytest.mark.parametrize("start,more,flag", [
    ("2026-06-01", {"low_attendance": 1}, "_low_ignored"), ("2023-01-01", {"missed_months": 2}, "_missed_ignored"),
])
def test_inputs_that_do_not_apply_are_reported(start, more, flag):
    plain, out = _run([{"start_date": start, "as_of": "2027-01-01", **x} for x in ({}, more)])
    assert out[flag] == 1 and out["total_days"] == plain["total_days"]


def test_every_day_of_the_first_four_years():
    """하루씩 옮기며 생긴 날과 사라지는 날이 이어지는지 본다. 월말과 윤년 입사일을 포함한다."""
    for start in ("2024-01-31", "2024-02-29", "2023-08-30", "2025-12-15"):
        s = date.fromisoformat(start)
        outs = _run([{"start_date": start, "as_of": str(s + timedelta(n))} for n in range(1500)])
        for prev, out in zip(outs, outs[1:]):
            if out["_as_of"] == prev["_next_date"]:                                    # 알려 준 날에 알려 준 만큼 생긴다
                grown = out["total_days"] - (prev["total_days"] if prev["_first_year"] and out["_first_year"] else 0)
                assert grown == prev["next_days"], out
            else:
                assert out["total_days"] == prev["total_days"] and out["_period_from"] == prev["_period_from"], out
            assert out["_period_from"] <= out["_as_of"] <= out["_period_to"]
