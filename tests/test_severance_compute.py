# -*- coding: utf-8 -*-
"""퇴직금 엔진을 법정 기준 산식(modules/statutory_reference.py)과 많은 입력으로 비교한다.

AP-9.1(2027-01-01)에서 바꿨다. 전에는 생성 코드를 옮겨 적은 파이썬 함수를 그 함수의 결과와 비교해 실제 계산기가
틀려도 드러나지 않았다. 지금은 생성한 엔진을 실행한다. 두 구현은 방법이 다르다(정수 전 단위 / 소수).
"""
import random
import shutil
from datetime import date, timedelta

import pytest

from modules import app_generator as AG
from modules.engine_parity import _run_node_cases
from modules.registry_loader import load_registry
from modules.statutory_reference import severance_pay

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def _run(cases):
    js = AG.generate_js(load_registry()["severance-pay"], {})
    return [r["out"] for r in _run_node_cases(js, cases, keep_private=True)]


def _case(start, end, wages=9_000_000, **more):
    return {"start_date": start.isoformat(), "end_date": end.isoformat(), "wages_3m": wages, **more}


def test_every_end_date_of_four_years():
    """3개월의 시작일과 날짜 수는 퇴직일마다 다르다. 윤년과 월말을 포함해 모든 날짜를 본다."""
    cases = [_case(date(2020, 1, 1), date(2024, 1, 1) + timedelta(n)) for n in range(1461)]
    got = [o["severance_pay"] for o in _run(cases)]
    assert got == [severance_pay(**c)["severance_pay"] for c in cases]


def test_mixed_inputs():
    rnd = random.Random(91)
    cases = []
    for _ in range(1500):
        start = date(2000, 1, 1) + timedelta(rnd.randrange(9000))
        cases.append(_case(start, start + timedelta(rnd.randrange(300, 9000)), rnd.randrange(300_000, 30_000_000),
                           annual_bonus=rnd.choice([0, rnd.randrange(20_000_000)]),
                           leave_pay=rnd.choice([0, rnd.randrange(3_000_000)]),
                           monthly_ordinary=rnd.choice([0, rnd.randrange(100_000, 10_000_000)]),
                           weekly_hours=rnd.choice([10, 14.5, 15, 20, 33.3, 37.5, 40, 48])))
    assert [o["severance_pay"] for o in _run(cases)] == [severance_pay(**c)["severance_pay"] for c in cases]


@pytest.mark.parametrize("bad", [
    {"start_date": ""}, {"end_date": ""}, {"end_date": "2024-01-01"}, {"end_date": "2023-01-01"}, {"wages_3m": 0},
    {"wages_3m": -1}, {"annual_bonus": -1}, {"leave_pay": -1}, {"monthly_ordinary": -1}, {"weekly_hours": -1}])
def test_wrong_input_is_rejected(bad):
    assert _run([{**_case(date(2024, 1, 1), date(2027, 1, 1)), **bad}]) == [None]


def test_ordinary_wage_is_the_floor():
    """평균임금이 통상임금보다 적으면 통상임금으로 계산한다(근로기준법 제2조제2항)."""
    base = _case(date(2024, 1, 1), date(2027, 1, 1))
    none, less, more = _run([base, {**base, "monthly_ordinary": 2_000_000}, {**base, "monthly_ordinary": 3_000_000}])
    assert none["severance_pay"] == less["severance_pay"] == 8_812_389 and more["severance_pay"] == 10_344_367
    assert [o["_ordinary_case"] for o in (none, less, more)] == [2, 0, 1]


def test_reason_for_zero():
    year, hours = _run([_case(date(2026, 1, 2), date(2027, 1, 1)),
                        _case(date(2024, 1, 1), date(2027, 1, 1), weekly_hours=14.9)])
    assert year["severance_pay"] == hours["severance_pay"] == 0
    assert year["_year_excluded"] == 1 and "1년 미만" in year["notices"][0]
    assert hours["_hours_excluded"] == 1 and "15시간 미만" in hours["notices"][0]
