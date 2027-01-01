# -*- coding: utf-8 -*-
"""tests/test_weekly_holiday_compute.py — 주휴수당 Python 미러 회귀 테스트.

CQ-17 P0: 운영 JS 계약(출력 키 weekly_holiday_pay, 2026 최저임금 10,320원,
주 40시간 상한)에 맞춘 미러. 운영 JS 자체 검증은
tests/test_cq17_operating_js_regression.py가 담당한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

MIN_WEEKLY_HOURS = 15        # 근로기준법 제18조제3항
MIN_WAGE_2026 = 10_320       # 2026년 최저임금 (고용노동부 고시 제2025-47호)
MAX_WEEKLY_HOURS = 40        # 1일 법정 8시간 기준 주당 상한


AVERAGE_WEEKS = 4


def compute_weekly_allowance(hourly_wage: float, weekly_hours: float,
                             four_week_hours: float = 0) -> dict | None:
    """JS computeResult(weekly-holiday-allowance) Python 미러."""
    use_four_week = four_week_hours > 0
    effective_hours = (four_week_hours / AVERAGE_WEEKS) if use_four_week else weekly_hours
    if hourly_wage <= 0 or effective_hours <= 0:
        return None

    out = {"weekly_holiday_pay": 0.0, "notices": [], "_formula": ""}
    eff_s = f"{effective_hours:g}"
    prefix = f"4주 평균 주 {eff_s}시간 기준: " if use_four_week else ""

    if use_four_week:
        out["notices"].append(
            f"4주 소정근로시간 합계 {four_week_hours:g}시간을 {AVERAGE_WEEKS}주 평균 주 {eff_s}시간으로 환산해 적용했습니다."
        )

    if effective_hours < MIN_WEEKLY_HOURS:
        out["notices"].append(
            f"주 {MIN_WEEKLY_HOURS}시간 미만 근무 시 주휴수당이 발생하지 않습니다 (근로기준법 제18조제3항)."
        )
        out["_formula"] = f"{prefix}주 {eff_s}시간 미만({MIN_WEEKLY_HOURS}시간 기준) — 주휴수당 미발생"
        return out

    if hourly_wage < MIN_WAGE_2026:
        out["notices"].append(
            f"입력한 시급({hourly_wage:,.0f}원)이 2026년 최저임금({MIN_WAGE_2026:,}원)보다 낮습니다."
        )

    applied_hours = min(effective_hours, MAX_WEEKLY_HOURS)
    if effective_hours > MAX_WEEKLY_HOURS:
        out["notices"].append(
            f"주 {MAX_WEEKLY_HOURS}시간을 초과하는 입력은 1일 법정근로시간 8시간 기준에 따라 주 {MAX_WEEKLY_HOURS}시간으로 상한 적용합니다."
        )

    result = hourly_wage * (applied_hours / 40) * 8
    out["weekly_holiday_pay"] = result
    out["_formula"] = (
        f"{prefix}{hourly_wage:,.0f}원 × ({applied_hours:g}÷40×8) = {round(result):,}원"
    )
    return out


def test_below_min_hours_returns_zero():
    r = compute_weekly_allowance(MIN_WAGE_2026, 14.99)
    assert r is not None
    assert r["weekly_holiday_pay"] == 0.0
    assert "15시간" in r["notices"][0]


def test_at_min_hours_computes_normally():
    r = compute_weekly_allowance(MIN_WAGE_2026, 15.0)
    assert r is not None
    assert abs(r["weekly_holiday_pay"] - 30_960.0) < 0.01
    assert len(r["notices"]) == 0


def test_above_min_hours_computes_normally():
    r = compute_weekly_allowance(MIN_WAGE_2026, 15.01)
    assert r is not None
    assert abs(r["weekly_holiday_pay"] - 30_980.64) < 0.01


def test_over_40_hours_capped_to_8_hours_per_day():
    r = compute_weekly_allowance(MIN_WAGE_2026, 48.0)
    assert r is not None
    assert r["weekly_holiday_pay"] == 82_560.0
    assert any("상한" in n for n in r["notices"])


def test_zero_or_negative_input_returns_none():
    assert compute_weekly_allowance(0, 40.0) is None
    assert compute_weekly_allowance(-100, 40.0) is None
    assert compute_weekly_allowance(MIN_WAGE_2026, 0) is None
    assert compute_weekly_allowance(MIN_WAGE_2026, 0, 0) is None


def test_four_week_average_applied():
    r = compute_weekly_allowance(MIN_WAGE_2026, 0, 160)
    assert r is not None
    assert r["weekly_holiday_pay"] == 82_560.0
    assert any("4주 평균" in n and "40" in n for n in r["notices"])


def test_four_week_average_below_min_hours():
    r = compute_weekly_allowance(MIN_WAGE_2026, 0, 59.96)
    assert r is not None
    assert r["weekly_holiday_pay"] == 0.0
    assert any("15시간" in n for n in r["notices"])


def test_four_week_average_over_40_capped():
    r = compute_weekly_allowance(MIN_WAGE_2026, 0, 192)
    assert r is not None
    assert r["weekly_holiday_pay"] == 82_560.0
    assert any("상한" in n for n in r["notices"])


def test_four_week_average_overrides_weekly_hours():
    r = compute_weekly_allowance(MIN_WAGE_2026, 20, 160)
    assert r is not None
    assert r["weekly_holiday_pay"] == 82_560.0
    assert any("4주 평균" in n for n in r["notices"])


def test_below_min_wage_adds_notice():
    r = compute_weekly_allowance(9_000, 40.0)
    assert r is not None
    assert abs(r["weekly_holiday_pay"] - 72_000.0) < 0.01
    assert any("최저임금" in n for n in r["notices"])


def test_at_min_wage_no_notice():
    r = compute_weekly_allowance(MIN_WAGE_2026, 40.0)
    assert r is not None
    assert r["weekly_holiday_pay"] == 82_560.0
    assert len(r["notices"]) == 0


def test_seo_examples():
    assert compute_weekly_allowance(12_000, 30.0)["weekly_holiday_pay"] == 72_000.0
    assert compute_weekly_allowance(10_000, 20.0)["weekly_holiday_pay"] == 40_000.0
    r = compute_weekly_allowance(10_000, 40.0)
    assert r["weekly_holiday_pay"] == 80_000.0
    assert r["_formula"] and "원" in r["_formula"]
