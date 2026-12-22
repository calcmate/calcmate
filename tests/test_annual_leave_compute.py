# -*- coding: utf-8 -*-
"""tests/test_annual_leave_compute.py — 연차수당 computeResult 회귀 테스트 (영구 등록)

계산기 설계: 미사용 연차 일수 직접 입력 × 통상임금(일급) = 수당
법령: 근로기준법 제60조제5항(통상임금 또는 평균임금 지급 기준) / 제60조제7항(소멸) / 제61조(사용 촉진)

이 파일은 Python 미러 테스트다. 실제 배포 JS 검증은
tests/test_annual_leave_allowance_cq17.py 와 tests/test_cq17_operating_js_regression.py 에 있다.

커버리지:
  - 입력 검증 (음수/0 → null)
  - 법정 상한(25일) 초과 경고 notices
  - 단순 곱셈 정확성
  - SEO 예시 금액 교차 확인
  - _formula / notices 구조
"""
import math
import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

LEGAL_MAX_DAYS = 25  # 근로기준법 제60조제4항 법정 상한

NOTICE_BASIS = (
    "연차수당은 취업규칙 등에서 정한 통상임금 또는 평균임금을 기준으로 합니다. "
    "별도 규정이 없으면 통상임금을 기준으로 합니다"
    "(근로기준법 제60조제5항, 2027년 6월 10일 시행 개정으로 제6항)."
)
NOTICE_PROMOTION = (
    "연차 사용 촉진제도(근로기준법 제61조)가 적법하게 시행된 경우 "
    "미사용 연차수당 지급 의무가 면제될 수 있습니다. "
    "1년 미만 근로자의 월별 연차(근로기준법 제60조제2항)에는 별도의 촉진 절차(제61조제2항)가 적용됩니다."
)


def _js_num(x) -> str:
    """JS toLocaleString()과 같은 표시(정수는 소수점 없음)."""
    x = float(x)
    return f"{int(x):,}" if x.is_integer() else f"{x:,}"


def _js_round(x) -> int:
    """JS Math.round()와 같은 반올림(양수 기준)."""
    return int(math.floor(float(x) + 0.5))


def compute_annual_leave_allowance(daily_wage: float, unused_days: float) -> dict | None:
    """JS computeResult(annual-leave-allowance) Python 미러."""
    if daily_wage <= 0 or unused_days <= 0:
        return None
    out = {}
    out["annual_leave_allowance"] = daily_wage * unused_days
    notices = []
    if unused_days > LEGAL_MAX_DAYS:
        notices.append(
            f"입력하신 미사용 연차({_js_num(unused_days)}일)가 법정 연차 상한(25일)을 초과합니다. "
            "25일을 초과하는 연차는 취업규칙·근로계약 등으로 추가 부여한 약정 연차이므로, "
            "초과분의 지급 기준은 약정 내용을 확인하세요(근로기준법 제60조제4항)."
        )
    notices.append(NOTICE_BASIS)
    notices.append(NOTICE_PROMOTION)
    out["notices"] = notices
    out["_formula"] = (
        f"통상임금(일급) {_js_num(daily_wage)}원 × {_js_num(unused_days)}일 = "
        f"{_js_round(daily_wage * unused_days):,}원"
    )
    return out


# ── 입력 검증 ──────────────────────────────────────────────────────────────────

def test_zero_daily_wage_returns_none():
    assert compute_annual_leave_allowance(0, 5) is None


def test_negative_daily_wage_returns_none():
    assert compute_annual_leave_allowance(-80_000, 5) is None


def test_zero_unused_days_returns_none():
    assert compute_annual_leave_allowance(80_000, 0) is None


def test_negative_unused_days_returns_none():
    assert compute_annual_leave_allowance(80_000, -1) is None


# ── 정상 계산 ─────────────────────────────────────────────────────────────────

def test_basic_calculation():
    r = compute_annual_leave_allowance(80_000, 5)
    assert r is not None
    assert r["annual_leave_allowance"] == 400_000.0


def test_formula_string_populated():
    r = compute_annual_leave_allowance(80_000, 5)
    assert r is not None
    assert "통상임금(일급)" in r["_formula"]
    assert "원" in r["_formula"]


def test_basis_notice_present_for_normal_case():
    r = compute_annual_leave_allowance(80_000, 10)
    assert r is not None
    assert len(r["notices"]) == 2
    assert any("제60조제5항" in n and "평균임금" in n for n in r["notices"])


def test_promotion_notice_present_for_normal_case():
    r = compute_annual_leave_allowance(80_000, 10)
    assert r is not None
    assert len(r["notices"]) == 2
    assert any("제61조제2항" in n and "별도의 촉진 절차" in n for n in r["notices"])


def test_promotion_notice_present_at_legal_max():
    r = compute_annual_leave_allowance(80_000, 25)
    assert r is not None
    assert r["annual_leave_allowance"] == 80_000 * 25
    assert len(r["notices"]) == 2
    assert any("제61조" in n for n in r["notices"])


# ── 법정 상한(25일) 초과 경고 ─────────────────────────────────────────────────

def test_notice_when_over_legal_max():
    r = compute_annual_leave_allowance(80_000, 26)
    assert r is not None
    assert r["annual_leave_allowance"] == 80_000 * 26
    assert len(r["notices"]) == 3
    assert any("25일" in n and "초과" in n and "제60조제4항" in n for n in r["notices"])
    assert any("제61조" in n for n in r["notices"])


def test_notice_well_over_legal_max():
    r = compute_annual_leave_allowance(100_000, 30)
    assert r is not None
    assert r["annual_leave_allowance"] == 3_000_000.0
    assert any("초과" in n for n in r["notices"])
    assert any("제61조" in n for n in r["notices"])


# ── SEO 예시 금액 교차 확인 ───────────────────────────────────────────────────

def test_seo_example_10_days():
    """SEO 예시: 일급 100,000원 × 10일 = 1,000,000원"""
    r = compute_annual_leave_allowance(100_000, 10)
    assert r is not None
    assert r["annual_leave_allowance"] == 1_000_000.0


def test_seo_example_5_days():
    """SEO 예시: 일급 80,000원 × 5일 = 400,000원"""
    r = compute_annual_leave_allowance(80_000, 5)
    assert r is not None
    assert r["annual_leave_allowance"] == 400_000.0


def test_seo_example_3_days():
    """SEO 예시: 일급 120,000원 × 3일 = 360,000원"""
    r = compute_annual_leave_allowance(120_000, 3)
    assert r is not None
    assert r["annual_leave_allowance"] == 360_000.0


# ── 경계값 3점 세트 (법정 상한) ───────────────────────────────────────────────

@pytest.mark.parametrize("days,expect_notice", [
    (24, False),
    (25, False),
    (26, True),
])
def test_legal_max_boundary_3point(days, expect_notice):
    r = compute_annual_leave_allowance(80_000, days)
    assert r is not None
    assert r["annual_leave_allowance"] == 80_000 * days
    has_cap_notice = any("초과" in n for n in r["notices"])
    assert has_cap_notice == expect_notice


# ── 소수 일수 (반일 연차 등) ──────────────────────────────────────────────────

def test_fractional_days_preserve_raw_value():
    r = compute_annual_leave_allowance(80_001, 0.5)
    assert r is not None
    assert r["annual_leave_allowance"] == 40_000.5
    assert r["_formula"] == "통상임금(일급) 80,001원 × 0.5일 = 40,001원"
    assert len(r["notices"]) == 2


def test_fractional_days_over_max_notice_keeps_decimal_text():
    r = compute_annual_leave_allowance(100_000, 25.5)
    assert r is not None
    assert any("25.5일" in n and "초과" in n for n in r["notices"])
