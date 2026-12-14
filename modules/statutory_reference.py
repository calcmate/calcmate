# -*- coding: utf-8 -*-
"""P1-6(2026-12-14): 법정 계산기 Ground Truth용 독립 기준 구현.

계산기 생성 코드(app_generator._compute_js)와 레지스트리를 참조하지 않는다.
법령·고시에 적힌 산식과 2026년 기준값을 여기 직접 적고, 그 값으로 기대값을 만든다.
기대값은 ground_truth/<slug>/v1.json 에 숫자로 고정되며, 테스트가 이 모듈로 다시 만들어
JSON과 같은지도 확인한다(JSON만 손으로 바뀌는 것 방지).

적용 기간: 2026-01-01 ~ 2026-12-31 (D49-A). 2027년 값은 별도 확인 후 새 버전으로 추가한다.
"""
from __future__ import annotations

import calendar
from datetime import date

EFFECTIVE_FROM = "2026-01-01"
EFFECTIVE_TO = "2026-12-31"


# ── 퇴직금 (근로자퇴직급여 보장법 제8조) ────────────────────────────────
# 퇴직금 = 30일분 평균임금 × (재직일수 / 365). 계산기 입력 '월 평균임금'을 30일분 평균임금으로 본다.
# 재직일수 = 퇴직일 - 입사일 (퇴직일은 고용노동부 계산 관행대로 마지막 근무일의 다음 날).
# 계속근로기간 1년 미만이면 지급 의무 없음 — 1년은 달력상 1년(입사일의 1년 뒤 같은 날)으로 판단.

def _one_year_reached_on(start: date) -> date:
    """계속근로 1년이 채워진 것으로 보는 가장 이른 퇴직일.
    입사일의 1년 뒤 같은 날. 그런 날이 없으면(2/29 입사) 민법 제160조 제3항에 따라
    그 달 말일(2/28)에 기간이 만료되므로 그다음 날(3/1)이다."""
    y = start.year + 1
    last = calendar.monthrange(y, start.month)[1]
    if start.day > last:
        return date(y, start.month + 1, 1)
    return date(y, start.month, start.day)


def severance_pay(avg_monthly_wage: float, start_date: str, end_date: str) -> dict:
    s, e = date.fromisoformat(start_date), date.fromisoformat(end_date)
    days = (e - s).days
    if e < _one_year_reached_on(s):
        return {"severance_pay": 0}
    return {"severance_pay": avg_monthly_wage * days / 365}


# ── 구직급여 (고용보험법 제40·45·46·50조, 별표 1) ──────────────────────
# 구직급여일액 = 평균임금 × 60% (제46조 제1항), 상한 68,100원(시행령 제68조, 2026),
# 하한 = 최저임금 10,320원(2026, 고용노동부 고시 제2025-47호) × 80% × 1일 8시간 = 66,048원.
# 수급 요건: 피보험단위기간 180일 이상(제40조) — 계산기 입력이 개월 수라 6개월 이상으로 본다.
# 소정급여일수(별표 1): 피보험기간별, 이직일 현재 50세 이상(및 장애인)은 별도 열.
UB_DAILY_MAX_2026 = 68100
MIN_WAGE_2026 = 10320
UB_DAILY_MIN_2026 = MIN_WAGE_2026 * 80 // 100 * 8      # 66,048

_UB_DAYS = [  # (피보험기간 하한 개월, 50세 미만, 50세 이상)
    (0, 120, 120),
    (12, 150, 180),
    (36, 180, 210),
    (60, 210, 240),
    (120, 240, 270),
]


def unemployment_benefit(avg_daily_wage: float, age: int, employment_months: int) -> dict:
    if employment_months < 6:
        return {"daily_benefit": 0, "benefit_days": 0, "total_benefit": 0}
    daily = min(max(avg_daily_wage * 0.6, UB_DAILY_MIN_2026), UB_DAILY_MAX_2026)
    days = None
    for lo, d_u50, d_50p in _UB_DAYS:
        if employment_months >= lo:
            days = d_50p if age >= 50 else d_u50
    return {"daily_benefit": daily, "benefit_days": days, "total_benefit": daily * days}


# ── 4대보험 근로자 부담분 (2026) ─────────────────────────────────────
# 국민연금: 보험료율 9.5%(국민연금법 제88조, 2025년 개정 — 2026년부터 매년 0.5%p 인상) → 근로자 4.75%.
#           기준소득월액 하한 410,000원 / 상한 6,590,000원(보건복지부 고시, 2026-07-01 적용분).
# 건강보험: 7.19% → 근로자 3.595% (국민건강보험법 시행령 제44조, 2026).
# 장기요양: 건강보험료 × 13.14% (소득 대비 0.9448%, 2026).
# 고용보험(실업급여): 1.8% → 근로자 0.9% (고용보험 및 산재보험 보험료징수법 시행령 제12조).
# 법정 고지액은 10원 미만 절사되지만 계산기는 절사하지 않은 값을 반환하므로,
# 기대값은 절사 전 금액으로 두고 허용오차를 10원으로 둔다(표시·고지 차이 ≤ 10원).
NP_RATE_EMP = 0.0475
NP_BASE_MIN, NP_BASE_MAX = 410000, 6590000
HI_RATE_EMP = 0.03595
LTC_RATIO = 0.1314
EI_RATE_EMP = 0.009


def four_insurances(monthly_salary: float) -> dict:
    np_base = min(max(monthly_salary, NP_BASE_MIN), NP_BASE_MAX)
    npv = np_base * NP_RATE_EMP
    hi = monthly_salary * HI_RATE_EMP
    ltc = hi * LTC_RATIO
    ei = monthly_salary * EI_RATE_EMP
    return {"national_pension": npv, "health_insurance": hi, "long_term_care": ltc,
            "employment_insurance": ei, "total": npv + hi + ltc + ei}


REFERENCES = {
    "severance-pay": severance_pay,
    "unemployment-benefit": unemployment_benefit,
    "four-insurances": four_insurances,
}
