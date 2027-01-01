# -*- coding: utf-8 -*-
"""P1-6(2026-12-14): 법정 계산기 Ground Truth용 독립 기준 구현.

계산기 생성 코드(app_generator._compute_js)와 레지스트리를 참조하지 않는다.
법령·고시에 적힌 산식과 2026년 기준값을 여기 직접 적고, 그 값으로 기대값을 만든다.
기대값은 ground_truth/<slug>/v1.json 에 숫자로 고정되며, 테스트가 이 모듈로 다시 만들어
JSON과 같은지도 확인한다(JSON만 손으로 바뀌는 것 방지).

적용 기간: 2026-01-01 ~ 2026-12-31 (D49-A).
2027(D56~D58, 2026-12-14 공식 출처 확인): 4대보험만 연도별 값(FOUR_INS_RATES)을 둔다.
구직급여 2027 상한액은 확정 확인 전이라 HOLD — 2026 값만 있다.
"""
from __future__ import annotations

import calendar
from fractions import Fraction
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

EFFECTIVE_FROM = "2026-01-01"
EFFECTIVE_TO = "2026-12-31"


# ── 퇴직금 (근로자퇴직급여 보장법 제8조) ────────────────────────────────
# 퇴직금 = 1일 평균임금 × 30 × (재직일수 / 365). 1일 평균임금 = 퇴직 전 3개월 임금 ÷ 그 기간의 총일수(AP-9.1).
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


def _three_months_before(end: date) -> date:
    """평균임금 산정기간의 첫날(근로기준법 제2조제1항제6호). 대응하는 날이 없으면 고용노동부 퇴직금 계산기를 따른다."""
    y, m = (end.year, end.month - 3) if end.month > 3 else (end.year - 1, end.month + 9)
    last = calendar.monthrange(y, m)[1]
    return date(y, m, end.day) if end.day <= last else date(y, 3, 1) if m == 2 else date(y, m, last)


def severance_pay(start_date: str, end_date: str, wages_3m: float, annual_bonus: float = 0, leave_pay: float = 0,
                  monthly_ordinary: float = 0, weekly_hours: float = 40) -> dict:
    """1일 금액은 평균임금과 통상임금 중 큰 쪽(근로기준법 제2조제2항). 1일 금액은 전 단위 올림, 퇴직금은 원 단위 반올림."""
    s, e = date.fromisoformat(start_date), date.fromisoformat(end_date)
    days = (e - s).days
    if e < _one_year_reached_on(s) or weekly_hours < 15:
        return {"severance_pay": 0}
    jeon = Decimal("0.01")
    wages = Decimal(str(wages_3m)) + (Decimal(str(annual_bonus)) + Decimal(str(leave_pay))) * 3 / 12
    daily = (wages / (e - _three_months_before(e)).days).quantize(jeon, ROUND_CEILING)
    hours = min(Decimal(str(weekly_hours)), Decimal(40))
    month_hours = (hours * Decimal("1.2") * 365 / 84).quantize(Decimal(1), ROUND_HALF_UP)
    ordinary = (Decimal(str(monthly_ordinary)) * hours / 5 / month_hours).quantize(jeon, ROUND_CEILING)
    return {"severance_pay": int((max(daily, ordinary) * 30 * days / 365).quantize(Decimal(1), ROUND_HALF_UP))}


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
# 끝수 처리(ARCH-X2, D181 2026-12-16): 국민연금 기준소득월액 천원 미만 버림(국민연금법 시행령 제5조),
#   국민연금 기여금 10원 미만 버림(국민연금법 제117조 → 국고금 관리법 제47조),
#   건강보험료·장기요양보험료 10원 미만 버림(국민건강보험법 제107조, 노인장기요양보험법 제64조 준용;
#   예시 71,900원 → 장기요양 9,440원). 장기요양은 끝수 처리한 건강보험료에 비율 0.1314(노인장기요양보험법
#   제9조①, 소수점 이하 다섯째자리 반올림)를 곱한다 — 건보공단 직장보험료 모의계산과 일치(D184).
#   고용보험(D184): 고용보험기금(고용보험법 제79조, 국가재정법 기금)에 납입되는 보험료는 국고금이므로
#   국고금 관리법 제2조·제3조·제47조①에 따라 10원 미만을 버린다.
#   분수(Fraction)로 계산해 부동소수점 오차 없이 버린다 — 생성기 JS(100만분율 정수 연산)와 독립 구현.
NP_RATE_EMP = 0.0475
NP_BASE_MIN, NP_BASE_MAX = 410000, 6590000
HI_RATE_EMP = 0.03595
# CQ-17-08: 직장가입자 보수월액보험료 월 상·하한(보건복지부고시 제2025-222호, 노사 합계).
# 근로자 부담은 50%(하한 10,080원·상한 4,591,740원)이며, 장기요양보험료는 이 값으로 조정한 건강보험료에 곱한다.
HI_PREM_MIN_TOTAL, HI_PREM_MAX_TOTAL = 20160, 9183480
LTC_RATIO = 0.1314
EI_RATE_EMP = 0.009

# 2027: 국민연금 10.0% → 근로자 5.0% (보건복지부 연금개혁 Q&A, (’27) 10.0%)
#       건강보험 7.19% 동결 → 3.595% (보건복지부 2026-09-11)
#       장기요양 건강보험료 대비 13.90% (노인장기요양보험법 시행령 제4조, 대통령령 제37003호, 2026-12-29 공포)
#       고용보험 실업급여 근로자 1.0% (보험료징수법 시행령 제12조제1항제2호, 대통령령 제37053호, 2026-12-31 공포)
#       기준소득월액 하한·상한은 2027-06까지 2026-07 고시값 그대로
FOUR_INS_RATES = {
    2026: {"np": NP_RATE_EMP, "np_min": NP_BASE_MIN, "np_max": NP_BASE_MAX,
           "hi": HI_RATE_EMP, "ltc": LTC_RATIO, "ei": EI_RATE_EMP},
    2027: {"np": 0.05, "np_min": 410000, "np_max": 6590000,
           "hi": 0.03595, "ltc": 0.139, "ei": 0.01,
           "hi_min": 20160, "hi_max": 9431580},
}


def _floor10(x: Fraction) -> int:
    return int(x // 10) * 10


def four_insurances(monthly_salary: float, year: int = 2026, legal_rounding: bool = True) -> dict:
    """4대보험 근로자 부담분. legal_rounding=False는 끝수 처리 전 금액."""
    r = FOUR_INS_RATES[year]
    if not legal_rounding:
        np_base = min(max(monthly_salary, r["np_min"]), r["np_max"])
        npv = np_base * r["np"]
        hi = monthly_salary * r["hi"]
        ltc = hi * r["ltc"]
        ei = monthly_salary * r["ei"]
        return {"national_pension": npv, "health_insurance": hi, "long_term_care": ltc,
                "employment_insurance": ei, "total": npv + hi + ltc + ei}
    np_base = min(max(int(monthly_salary) // 1000 * 1000, r["np_min"]), r["np_max"])
    npv = _floor10(Fraction(np_base) * Fraction(str(r["np"])))
    hi_raw = _floor10(Fraction(int(monthly_salary)) * Fraction(str(r["hi"])))
    hi = min(max(hi_raw, r.get("hi_min", HI_PREM_MIN_TOTAL) // 2), r.get("hi_max", HI_PREM_MAX_TOTAL) // 2)
    ltc = _floor10(Fraction(hi) * Fraction(str(r["ltc"])))
    # D184: 고용보험기금 납입액은 국고금 → 국고금 관리법 제47조① 10원 미만 버림
    ei = _floor10(Fraction(int(monthly_salary)) * Fraction(str(r["ei"])))
    return {"national_pension": npv, "health_insurance": hi, "long_term_care": ltc,
            "employment_insurance": ei, "total": npv + hi + ltc + ei}


# ── 연말정산 환급액 (소득세법, 2026 귀속 — D64/D66, 2026-12-14) ───────────────
# 근거: 국가법령정보센터 소득세법 [시행 2026. 7. 1.] [법률 제21221호] 본문.
# 계산기 모델(입력 총급여·인원수·기납부세액)을 그대로 따른다:
#   근로소득금액 = 총급여 − 근로소득공제(제47조①, 한도 2천만원)
#   인적공제 = 인원수 × 150만원(제50조①), 근로소득금액을 넘지 않음
#   보험료 공제 = 4대보험 근로자분 연액(국민연금: 연금보험료공제 제51조의3, 건강·장기요양·고용: 제52조①)
#     — 월 = 총급여/12, 요율은 귀속연도 값. 국민연금 상·하한은 상반기와 하반기를 나누어 적용
#   산출세액 = 제55조① 세율표(누적식 "기본액 + 초과분 × 세율"로 직접 계산)
#   근로소득세액공제 = 제59조① (130만원 이하 55%, 초과 71만5천원 + 30%), 한도 제59조②
#   자녀·출산·연금계좌 세액공제와, 표준세액공제 선택은 아래 year_end_tax 참고(AP-9.1)
#   결정세액 = 산출세액 − 세액공제(0 미만이면 0), 환급액 = 기납부세액 − 결정세액(지방소득세 제외)
_PIT_TABLE_2026 = [  # (과세표준 하한, 기본액, 세율) — 제55조① 표 그대로
    (0, 0, 0.06),
    (14_000_000, 840_000, 0.15),
    (50_000_000, 6_240_000, 0.24),
    (88_000_000, 15_360_000, 0.35),
    (150_000_000, 37_060_000, 0.38),
    (300_000_000, 94_060_000, 0.40),
    (500_000_000, 174_060_000, 0.42),
    (1_000_000_000, 384_060_000, 0.45),
]
_LABOR_DED_2026 = [  # (총급여 하한, 기본액, 초과분 공제율) — 제47조① 표
    (0, 0, 0.70),
    (5_000_000, 3_500_000, 0.40),
    (15_000_000, 7_500_000, 0.15),
    (45_000_000, 12_000_000, 0.05),
    (100_000_000, 14_750_000, 0.02),
]


def _ratio(x) -> Fraction:
    return Fraction(str(x))


def year_end_tax(total_salary: float, family_count: int, paid_tax: float, child_count: int = 0, birth_order: int = 0,
                 pension_saving: float = 0, irp: float = 0, card_deduction: float = 0, other_credit: float = 0,
                 year: int = 2026) -> dict:
    """AP-9.1(2027-01-01): 보험료 공제 + 특별세액공제와 표준세액공제(제59조의4⑨) 중 결정세액이 적은 쪽.
    자녀·출산(제59조의2), 연금계좌(제59조의3), 과세표준 1원 미만 버림(국고금 관리법 제47조②).
    산출세액·세액공제의 1원 미만 버림은 공식 근거를 찾지 못한 가정이다."""
    if year != 2026:
        raise ValueError("연말정산 기준값은 2026 귀속만 있다")
    s = Fraction(int(total_salary))

    def band(table, x):
        lo, base, rate = [row for row in table if x > row[0] or row[0] == 0][-1]
        return base + (x - lo) * _ratio(rate)

    income = s - min(band(_LABOR_DED_2026, s), 20_000_000, s)
    r, month = FOUR_INS_RATES[year], s / 12
    pension = 6 * _ratio(r["np"]) * (min(max(month, 400_000), 6_370_000) + min(max(month, r["np_min"]), r["np_max"]))
    health = min(max(month * _ratio(r["hi"]), HI_PREM_MIN_TOTAL // 2), HI_PREM_MAX_TOTAL // 2)
    insurance = 12 * (health + health * _ratio(r["ltc"]) + month * _ratio(r["ei"]))
    left = income - max(1, round(family_count)) * 1_500_000 - pension - int(card_deduction)
    if s <= 33_000_000:
        limit = Fraction(740_000)
    elif s <= 70_000_000:
        limit = max(740_000 - (s - 33_000_000) * 8 / 1000, 660_000)
    elif s <= 120_000_000:
        limit = max(660_000 - (s - 70_000_000) / 2, 500_000)
    else:
        limit = max(500_000 - (s - 120_000_000) / 2, 200_000)
    family = {0: 0, 1: 250_000, 2: 550_000}.get(child_count, 550_000 + (child_count - 2) * 400_000)
    family += {0: 0, 1: 300_000, 2: 500_000, 3: 700_000}[birth_order]
    paid_in = min(min(int(pension_saving), 6_000_000) + int(irp), 9_000_000)
    family += int(paid_in * Fraction(15 if s <= 55_000_000 else 12, 100))

    def determined(taxable, special):
        tax = int(band(_PIT_TABLE_2026, int(max(0, taxable))))
        credit = Fraction(tax) * 55 / 100 if tax <= 1_300_000 else 715_000 + Fraction(tax - 1_300_000) * 30 / 100
        return max(0, tax - int(min(credit, limit)) - family - special)

    due = min(determined(left - insurance, int(other_credit)), determined(left, 130_000))
    return {"estimated_refund": int(paid_tax) - due, "determined_tax": due}


REFERENCES = {
    "severance-pay": severance_pay,
    "unemployment-benefit": unemployment_benefit,
    "four-insurances": four_insurances,
    "연말정산_환급액_계산기": year_end_tax,
}

YEAR_DEPENDENT = {"four-insurances", "연말정산_환급액_계산기"}   # 연도별 값이 있는 기준 구현(인자 year)


def reference(slug: str, inputs: dict, year: int) -> dict:
    """slug의 기준 구현을 해당 연도 값으로 실행한다."""
    fn = REFERENCES[slug]
    return fn(**inputs, year=year) if slug in YEAR_DEPENDENT else fn(**inputs)
