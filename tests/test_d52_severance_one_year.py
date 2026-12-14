# -*- coding: utf-8 -*-
"""D52(2026-12-14): 퇴직금 계속근로 1년 판정(달력 기준)과 퇴직일 입력 레이블.

계산 정확성은 tests/test_p1_6_statutory_ground_truth.py(Ground Truth)가 본다.
여기서는 레이블이 화면 입력에 그대로 들어가는지와, 경계 날짜 동작을 고정한다.
"""
import shutil

import pytest

from modules.app_generator import _compute_js, _effective_labels, _split_label
from modules.review_center import _node_compute

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
CALC = {"slug": "severance-pay",
        "input_schema": {"avg_monthly_wage": "number", "start_date": "date", "end_date": "date"},
        "output_schema": {"severance_pay": "number"}}


def test_end_date_label_says_day_after_last_working_day():
    label, unit = _split_label("end_date", _effective_labels(CALC))
    assert label == "퇴직일 · 마지막 근무일 다음 날" and unit == ""


def _pay(start, end, wage=3000000):
    st, out = _node_compute(_compute_js({"slug": "severance-pay"}),
                            {"avg_monthly_wage": wage, "start_date": start, "end_date": end})
    assert st == "ok", out
    return out


@needs_node
@pytest.mark.parametrize("start,end,paid", [
    ("2025-01-01", "2025-12-31", False),   # 364일
    ("2025-01-01", "2026-01-01", True),    # 1년 뒤 같은 날
    ("2023-03-01", "2024-02-29", False),   # 365일이지만 2/29 포함 → 1년 미달
    ("2023-03-01", "2024-03-01", True),
    ("2024-02-29", "2025-02-28", False),   # 대응일 없음 → 2/28 만료, 3/1부터 충족
    ("2024-02-29", "2025-03-01", True),
    ("2023-12-31", "2024-12-31", True),    # 연말 입사
])
def test_calendar_one_year_boundary(start, end, paid):
    out = _pay(start, end)
    assert (out["severance_pay"] > 0) is paid, out
    if not paid:
        assert any("1년 미만" in n for n in out["notices"])
