#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Contract test_cases expected 값을 공식 출처 기반 Python 독립 계산으로
다시 계산해 비교한다. JS transcript를 쓰지 않는다.

사용법: PYTHONPATH=. python scripts/verify_engine_parity_gt.py
"""
import calendar
import math
import sys
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_DOWN, ROUND_FLOOR, Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.factory.ground_truth.independent_loan import calculate_independent_loan

CONTRACT_DIR = ROOT / "docs" / "contract_schema" / "instances"


def _load(slug):
    data = yaml.safe_load((CONTRACT_DIR / f"{slug}.yaml").read_text(encoding="utf-8"))
    return data["test_cases"]


def _r(x, places="1"):
    return Decimal(str(x)).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def _half_up(x):
    """원 미만 사사오입 (음수는 절댓값을 반올림)."""
    x = Fraction(x)
    n = int(abs(x) + Fraction(1, 2))
    return n if x >= 0 else -n


def _floor10(x):
    return (Decimal(str(x)) // Decimal(10)) * Decimal(10)


def _floor(x):
    return int(Decimal(x).to_integral_value(ROUND_FLOOR))


def _clamp(v, lo, hi):
    return min(max(v, lo), hi)


def _law_on(table, start, end=None):
    """법령 기간표 [(시작일, 종료일 또는 None, 값)]에서 start~end 전체를 덮는 한 구간의 값을 고른다.
    구간이 없거나 기간이 두 구간에 걸치면 ValueError — 기대값 하나로 검증할 수 없는 케이스다."""
    s = date.fromisoformat(str(start))
    for lo, hi, value in table:
        if date.fromisoformat(lo) <= s and (hi is None or s <= date.fromisoformat(hi)):
            if hi is not None and (end is None or date.fromisoformat(str(end)) > date.fromisoformat(hi)):
                break
            return value
    raise ValueError(f"법령 기간표에서 {start}~{end}를 덮는 구간이 없습니다")


def _case_law(table, tc, date_field=None):
    """케이스에 적용할 법령 값. 입력 날짜가 있으면 그 날짜, 없으면 케이스의 유효 기간으로 고른다."""
    given = tc["input"].get(date_field) if date_field else None
    if given:
        return _law_on(table, given, given)
    if not tc.get("effective_from"):
        raise ValueError(f"기준일을 알 수 없는 케이스입니다(effective_from 없음): {tc['input']}")
    return _law_on(table, tc["effective_from"], tc.get("effective_to"))


# ── BMI ────────────────────────────────────────────────────────────────────
_BMI_GRADES = [(Fraction(37, 2), "저체중"), (23, "정상체중"), (25, "비만전단계"), (30, "1단계 비만"), (35, "2단계 비만"), (None, "3단계 비만")]


def verify_bmi():
    """대한비만학회 2022 진료지침. 판정과 범위는 반올림하지 않은 분수로 구한다. 예전 사례는 BMI만 적혀 있다."""
    out = []
    for tc in _load("bmi-calculator"):
        inp, exp = tc["input"], tc["expected"]
        w = Fraction(str(inp["weight_kg"]))
        square = (Fraction(str(inp["height_cm"])) / 100) ** 2
        bmi = w / square
        low = math.ceil(Fraction(37, 2) * square * 10)            # 0.1kg 단위로 정상체중인 가장 작은 값
        high = math.ceil(23 * square * 10) - 1                    # 23 미만인 가장 큰 값
        gap = w - Fraction(low, 10) if bmi < Fraction(37, 2) else w - Fraction(high, 10) if bmi >= 23 else 0
        waist, limit = inp.get("waist_cm"), {1: 90, 2: 85}.get(inp.get("sex"))
        got = {"bmi": _half_up(bmi * 100) / 100, "grade": next(n for cut, n in _BMI_GRADES if cut is None or bmi < cut),
               "normal_min_kg": low / 10, "normal_max_kg": high / 10, "to_normal_kg": float(gap),
               "waist_result": "확인 안 함" if not waist or not limit else "복부비만" if waist >= limit else "복부비만 아님"}
        got = {k: got[k] for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 부동산 중개보수 (공인중개사법 시행규칙 제20조 별표1) ─────────────────────
# 별표 1·2를 따로 옮겨 적는다(독립 검증). (미만, 천분율, 한도액)
_SALE = [(50_000_000, 6, 250_000), (200_000_000, 5, 800_000), (900_000_000, 4, None),
         (1_200_000_000, 5, None), (1_500_000_000, 6, None), (None, 7, None)]
_LEASE = [(50_000_000, 5, 200_000), (100_000_000, 4, 300_000), (600_000_000, 3, None),
          (1_200_000_000, 4, None), (1_500_000_000, 5, None), (None, 6, None)]


def verify_real_estate():
    out = []
    for tc in _load("real-estate-brokerage-fee"):
        inp = tc["input"]
        kind, deal = inp.get("property_type", 1), inp["deal_type"]
        value = Fraction(inp["deal_amount"])
        if deal == 3:                                   # 제20조제5항제1호
            rent = Fraction(inp["monthly_rent"])
            value = value + rent * (100 if value + rent * 100 >= 50_000_000 else 70)
        cap = None
        if kind == 1:
            _, rate, cap = next(r for r in (_SALE if deal == 1 else _LEASE) if r[0] is None or value < r[0])
        else:                                           # 제20조제4항
            rate = 9 if kind == 3 else 5 if deal == 1 else 4
        fee = min(x for x in (_half_up(value * rate / 1000), cap) if x is not None)
        got = {"brokerage_fee": fee, "deal_value": int(value), "fee_with_vat": fee + _half_up(Fraction(fee, 10))}
        exp = tc["expected"]
        out.append((tc, got, exp, all(got[k] == v for k, v in exp.items())))
    return out


# ── 대출 상환 ───────────────────────────────────────────────────────────────
def _loan_schedule(inp):
    """회차마다 이자를 구하고 남은 원금을 줄여 간다. 계산기의 총이자 공식을 쓰지 않는다."""
    from decimal import localcontext
    with localcontext() as ctx:
        ctx.prec = 60
        principal, r = Decimal(str(inp["principal"])), Decimal(str(inp["annual_rate"])) / 1200
        n, kind = int(inp["term_years"] * 12) + inp.get("term_months", 0), inp.get("repay_type", 1)
        wait = 0 if kind == 3 else inp.get("grace_months", 0)
        k = n - wait
        level = principal / k if r == 0 else principal * r / (1 - (1 + r) ** -k)
        left, interest, first, last = principal, Decimal(0), None, None
        for m in range(1, n + 1):
            due = left * r
            if m <= wait:
                part = Decimal(0)
            elif kind == 1:
                part = level - due
            elif kind == 2:
                part = principal / k
            else:
                part = principal if m == n else Decimal(0)
            interest += due
            if m == wait + 1:
                first = due if kind == 3 else due + part
            last, left = due + part, left - part
        return {"monthly_payment": first, "last_payment": last, "total_interest": interest,
                "total_payment": principal + interest}


def verify_loan():
    out = []
    for tc in _load("loan-repayment-calculator"):
        inp, exp = tc["input"], tc["expected"]
        got = _loan_schedule(inp)
        ok = all(abs(float(got[k]) - v) < 1e-3 for k, v in exp.items())
        if set(inp) == {"principal", "annual_rate", "term_years"}:      # 이전 사례는 기존 독립 계산과도 비교한다
            indep = calculate_independent_loan(inp["principal"], inp["annual_rate"], int(inp["term_years"] * 12), "0.0000000001")
            ok = ok and all(abs(getattr(indep, k) - v) < 1e-3 for k, v in exp.items())
        out.append((tc, got, exp, ok))
    return out


# ── 4대보험 ────────────────────────────────────────────────────────────────
# 요율을 master yaml에서 읽지 않고 법령 원문에서 따로 옮겨 적는다(독립 검증).
# 국민연금: 국민연금법 법률 제20903호 부칙 제4조① — 2026년 1만분의 475, 2027년 1만분의 500(근로자 부담분).
#   기준소득월액 상·하한은 매년 7월 1일~다음 해 6월 30일 적용(41만원·659만원: 2026-07-01~2027-06-30).
_NP_LAW = [("2026-07-01", "2026-12-31", (Decimal("0.0475"), Decimal(410000), Decimal(6590000))),
           ("2027-01-01", "2027-06-30", (Decimal("0.05"), Decimal(410000), Decimal(6590000)))]

# (장기요양 비율, 고용보험 근로자 요율, 건강보험료 하한, 상한). 2027년: 장기요양 비율 = 시행령 제4조 100만분의 9,994(대통령령 제37003호) ÷ 1만분의 719; 고용보험 = 보험료징수법 시행령 제12조제1항제2호 1천분의 20(대통령령 제37053호)의 1/2; 건강보험 상·하한의 근로자 절반 = 보건복지부고시 제2026-280호.
_HI_LTC_EI_LAW = [("2026-07-01", "2026-12-31", (Decimal("0.1314"), Decimal("0.009"), Decimal(10080), Decimal(4591740))),
                  ("2027-01-01", "2027-06-30", (Decimal("0.139"), Decimal("0.01"), Decimal(10080), Decimal(4715790)))]


def verify_four_insurances():
    out = []
    for tc in _load("four-insurances"):
        # AP-8.2: 비과세를 뺀 금액이 기준(국민연금법 제3조, 건보법 시행령 제33조, 보험료징수법 제2조).
        #   60세부터 국민연금 없음(국민연금법 제8조①), 65세 이후 새로 고용되면 근로자 고용보험료 없음(보험료징수법 제13조③).
        inp = tc["input"]
        salary = Decimal(str(inp["monthly_salary"])) - Decimal(str(inp.get("nontaxable") or 0))
        age = inp.get("age")
        np_rate, np_min, np_max = _case_law(_NP_LAW, tc)
        ltc_rate, ei_rate, hi_min, hi_max = _case_law(_HI_LTC_EI_LAW, tc)
        np_base = _clamp((salary // Decimal(1000)) * Decimal(1000), np_min, np_max)
        np = Decimal(0) if age is not None and age >= 60 else _floor10(np_base * np_rate)
        hi_raw = _floor10(salary * Decimal("0.03595"))
        hi = _clamp(hi_raw, hi_min, hi_max)
        ltc = _floor10(hi * ltc_rate)
        new_after_65 = bool(inp.get("hired_after_65")) and age is not None and age >= 65
        ei = Decimal(0) if new_after_65 else _floor10(salary * ei_rate)
        got = {"national_pension": int(np), "health_insurance": int(hi),
               "long_term_care": int(ltc), "employment_insurance": int(ei),
               "total": int(np + hi + ltc + ei)}
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 퇴직금 ─────────────────────────────────────────────────────────────────
def verify_severance():
    out = []
    for tc in _load("severance-pay"):
        s = date.fromisoformat(tc["input"]["start_date"])
        e = date.fromisoformat(tc["input"]["end_date"])
        days = (e - s).days
        try:
            one_year = date(s.year + 1, s.month, s.day)
        except ValueError:  # 2/29 입사 → 3/1 만료
            one_year = date(s.year + 1, 3, 1)
        # AP-9.1: 1일 평균임금(3개월 임금 ÷ 총일수)과 1일 통상임금 중 큰 쪽(근로기준법 제2조). 주 15시간 미만은 제외(퇴직급여법 제4조①)
        inp = {k: v if "date" in k else Decimal(str(v)) for k, v in tc["input"].items()}
        got = {"severance_pay": 0, "service_days": days}
        if e >= one_year and inp["weekly_hours"] >= 15:
            y, m = (e.year, e.month - 3) if e.month > 3 else (e.year - 1, e.month + 9)
            last = calendar.monthrange(y, m)[1]
            first = date(y, m, e.day) if e.day <= last else date(y, 3, 1) if m == 2 else date(y, m, last)
            basis, jeon = (e - first).days, Decimal("0.01")
            avg = ((inp["wages_3m"] + (inp["annual_bonus"] + inp["leave_pay"]) / 4) / basis).quantize(jeon, ROUND_CEILING)
            hours = min(inp["weekly_hours"], Decimal(40))
            month_hours = (hours * 6 / 5 * 365 / 84).quantize(Decimal(1), ROUND_HALF_UP)
            ordinary = (inp["monthly_ordinary"] / month_hours * hours / 5).quantize(jeon, ROUND_CEILING)
            pay = (max(avg, ordinary) * 30 * days / 365).quantize(Decimal(1), ROUND_HALF_UP)
            got.update(severance_pay=int(pay), average_daily=float(avg), ordinary_daily=float(ordinary), basis_days=basis)
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 실업급여 (고용보험법 제40조·제46조·별표1) ───────────────────────────────
_UB_UNDER50 = [(0, 12, 120), (12, 36, 150), (36, 60, 180), (60, 120, 210), (120, None, 240)]
_UB_AGE50 = [(0, 12, 120), (12, 36, 180), (36, 60, 210), (60, 120, 240), (120, None, 270)]


# (상한, 하한). 상한: 고용보험법 시행령 제68조① 기초일액 상한 × 60% — 2026년 이직자 113,500원,
#   2027년 이직자 최저임금 × 8시간 × 1,000분의 1,374(대통령령 제37052호, 부칙 제2조). 원 미만은 버리지 않는다.
# 하한: 최저임금 × 8시간 × 80%(고용보험법 제45조④·제46조) — 2026년 10,320원, 2027년 10,700원.
_UB_LAW = [("2026-01-01", "2026-12-31", (Decimal(113500) * Decimal("0.6"), Decimal(10320) * 8 * Decimal("0.8"))),
           ("2027-01-01", "2027-12-31", (Decimal(10700) * 8 * Decimal(1374) / 1000 * Decimal("0.6"), Decimal(10700) * 8 * Decimal("0.8")))]


def verify_unemployment():
    out = []
    for tc in _load("unemployment-benefit"):
        inp = tc["input"]
        if inp["employment_months"] < 6:
            got = {"daily_benefit": 0, "benefit_days": 0, "total_benefit": 0}
        else:
            raw = Decimal(str(inp["avg_daily_wage"])) * Decimal("0.6")
            cap, floor = _case_law(_UB_LAW, tc, "separation_date")
            # AP-8.2: 하한은 1일 소정근로시간에 비례(1시간 미만 올림, 8시간까지). 상한은 그대로(시행령 제68조①)
            hours = min(Decimal(str(inp.get("daily_work_hours", 8))).to_integral_value(rounding=ROUND_CEILING), Decimal(8))
            daily = max(min(raw, cap), floor * hours / 8)
            table = _UB_AGE50 if (inp["age"] >= 50 or inp["is_disabled"] >= 1) else _UB_UNDER50
            days = next(d for lo, hi, d in table
                        if inp["employment_months"] >= lo and (hi is None or inp["employment_months"] < hi))
            got = {"daily_benefit": float(daily), "benefit_days": days,
                   "total_benefit": float(daily * days)}
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 연차수당 ───────────────────────────────────────────────────────────────
def verify_annual_leave_allowance():
    """AP-9.1: 시간급 = 월 통상임금 ÷ 월 기준시간(시행령 제6조), 1일 금액 = 시간급 × 1일 시간. 원 단위 반올림은 마지막에 한 번."""
    out = []
    for tc in _load("annual-leave-allowance"):
        inp = {k: Fraction(str(v)) for k, v in tc["input"].items()}
        hours = min(inp.get("weekly_hours", Fraction(40)), Fraction(40))
        got = {"annual_leave_allowance": 0, "daily_ordinary": 0}
        if hours >= 15:                                             # 근로기준법 제18조제3항
            day, half = hours / 5, Fraction(1, 2)
            month = math.floor(hours * 6 / 5 * 365 / 84 + half)
            hourly = inp["daily_wage"] / day if inp.get("daily_wage") else inp["monthly_ordinary"] / month
            pay = hourly * (day * inp.get("unused_days", 0) + inp.get("unused_hours", 0))
            got = {"annual_leave_allowance": math.floor(pay + half),
                   "daily_ordinary": float(Fraction(math.floor(hourly * day * 100 + half), 100))}
        exp = tc["expected"]
        got = {k: got[k] for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 연차 잔여일 (근로기준법 제60조) ────────────────────────────────────────
def _months_done(start, n):
    """n개월을 마친 다음 날(민법 제160조). 같은 날짜가 없는 달은 말일에 끝나므로 다음 달 1일이다."""
    y, m = divmod(start.year * 12 + start.month - 1 + n, 12)
    last = calendar.monthrange(y, m + 1)[1]
    return date(y, m + 1, start.day) if start.day <= last else date(y, m + 1, last) + timedelta(days=1)


def verify_annual_leave_remaining():
    out = []
    for tc in _load("annual-leave-remaining"):
        inp = tc["input"]
        start, as_of = date.fromisoformat(inp["start_date"]), date.fromisoformat(inp["as_of"])
        hours, missed = Fraction(str(inp.get("weekly_hours", 40))), inp.get("missed_months", 0)
        years = sum(_months_done(start, 12 * n) <= as_of for n in range(1, 80))
        rule = lambda n: min(25, 15 + (n - 1) // 2)                 # 제60조제1항·제4항
        got = dict.fromkeys(("total_days", "remaining_days", "total_hours", "remaining_hours", "next_days"), 0)
        if hours >= 15:                                             # 제18조제3항
            months = sum(_months_done(start, n) <= as_of for n in range(1, 12))
            if years == 0:
                total, following = max(0, months - missed), 1 if months < 11 else 15
            else:
                total, following = 12 - missed if inp.get("low_attendance") else rule(years), rule(years + 1)
            in_hours = math.ceil(total * min(hours, Fraction(40)) / 5)  # 시행령 별표 2 제4호나목
            left = in_hours - Fraction(str(inp.get("used_days", 0))) * 8 - Fraction(str(inp.get("used_hours", 0)))
            got = {"total_days": total, "remaining_days": float(left / 8), "total_hours": in_hours,
                   "remaining_hours": float(left), "next_days": following}
        exp = tc["expected"]
        got = {k: got[k] for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 프리랜서 3.3% 원천징수 ─────────────────────────────────────────────────
# 소득세법 제129조①3호 소득세율(지급일 기준). 2027년: 법률 제22151호(2026-12-22 공포, 2027-01-01 시행), 부칙 제16조.
# 키: 1 일반 / 2 의료보건(가목) / 3 보험모집·4 방문판매·5 음료품 배달(나목) / 6 외국인 직업운동가(다목)
_FR_LAW = [("2026-01-01", "2026-12-31", {1: "0.03", 2: "0.03", 3: "0.03", 4: "0.03", 5: "0.03", 6: "0.20"}),
           ("2027-01-01", None, {1: "0.02", 2: "0.03", 3: "0.03", 4: "0.03", 5: "0.03", 6: "0.20"})]


def verify_freelancer():
    out = []
    for tc in _load("freelancer-tax-3p3"):
        gross = Decimal(str(tc["input"]["gross_income"]))
        rate = _case_law(_FR_LAW, tc, "payment_date")[tc["input"].get("income_type", 1)]
        income_tax = _floor10(gross * Decimal(rate))
        local_tax = _floor10(income_tax * Decimal("0.10"))
        withholding = income_tax + local_tax
        got = {"withholding_tax": int(withholding), "net_income": int(gross - withholding),
               "income_tax": int(income_tax), "local_income_tax": int(local_tax)}
        exp = tc["expected"]
        got = {k: got[k] for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 주휴수당 (근로기준법 제55조) ──────────────────────────────────────────
def verify_weekly_holiday():
    out = []
    for tc in _load("weekly-holiday-allowance"):
        inp = tc["input"]
        eff = Decimal(str(inp["four_week_hours"])) / 4 if inp["four_week_hours"] > 0 else Decimal(str(inp["weekly_hours"]))
        if eff < 15:
            base, hours = eff, Decimal(0)
        else:
            base = min(eff, Decimal(40))
            hours = base / 5                        # AP-9.1: 주 5일 사업장의 1일 소정근로시간(시행령 별표 2)
        wage = Decimal(str(inp["hourly_wage"]))
        pay = wage * hours
        got = {"weekly_holiday_pay": pay, "holiday_hours": hours,
               "weekly_total": (wage * base + pay).quantize(Decimal(1), ROUND_HALF_UP),
               "monthly_holiday_pay": (pay * 365 / 84).quantize(Decimal(1), ROUND_HALF_UP)}
        exp = tc["expected"]
        got = {k: float(got[k]) for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 연말정산 환급액 (소득세법 제47·50·51조의3·52·55·59·137조) ─────────────
def _labor_deduction(s):
    if s <= 5_000_000:
        d = s * Decimal("0.7")
    elif s <= 15_000_000:
        d = Decimal(3_500_000) + (s - 5_000_000) * Decimal("0.4")
    elif s <= 45_000_000:
        d = Decimal(7_500_000) + (s - 15_000_000) * Decimal("0.15")
    elif s <= 100_000_000:
        d = Decimal(12_000_000) + (s - 45_000_000) * Decimal("0.05")
    else:
        d = Decimal(14_750_000) + (s - 100_000_000) * Decimal("0.02")
    return min(d, Decimal(20_000_000))


_TAX_BRACKETS = [
    (14_000_000, "0.06", 0), (50_000_000, "0.15", 1_260_000),
    (88_000_000, "0.24", 5_760_000), (150_000_000, "0.35", 15_440_000),
    (300_000_000, "0.38", 19_940_000), (500_000_000, "0.40", 25_940_000),
    (1_000_000_000, "0.42", 35_940_000), (None, "0.45", 65_940_000),
]


def _income_tax(t):
    if t <= 0:
        return 0
    for limit, rate, ded in _TAX_BRACKETS:
        if limit is None or t <= limit:
            return max(0, _floor(t * Decimal(rate) - Decimal(ded)))
    return 0


def _credit_limit(s):
    if s <= 33_000_000:
        return 740_000
    if s <= 70_000_000:
        return max(Decimal(740_000) - (s - 33_000_000) * Decimal("0.008"), Decimal(660_000))
    if s <= 120_000_000:
        return max(Decimal(660_000) - (s - 70_000_000) * Decimal("0.5"), Decimal(500_000))
    return max(Decimal(500_000) - (s - 120_000_000) * Decimal("0.5"), Decimal(200_000))


def verify_year_end():
    """AP-9.1: 보험료 공제와 표준세액공제 중 결정세액이 적은 쪽. 과세표준·산출세액·세액공제의 1원 미만은 버린다."""
    out = []
    for tc in _load("연말정산_환급액_계산기"):
        inp = {"child_count": 0, "birth_order": 0, "pension_saving": 0, "irp": 0, "card_deduction": 0,
               "other_credit": 0, **tc["input"]}
        gross = Decimal(str(inp["total_salary"]))
        pension = (_clamp(gross, 4_800_000, 76_440_000) + _clamp(gross, 4_920_000, 79_080_000)) * Decimal("0.0475") / 2
        health = _clamp(gross * Decimal("0.03595"), Decimal(120_960), Decimal(55_100_880))
        insurance = health * Decimal("1.1314") + gross * Decimal("0.009")
        left = (gross - _labor_deduction(gross) - max(1, int(inp["family_count"])) * 1_500_000
                - pension - inp["card_deduction"])
        kids = inp["child_count"]
        credits = (0, 250_000)[kids] if kids < 2 else 400_000 * kids - 250_000
        credits += (0, 300_000, 500_000, 700_000)[inp["birth_order"]]
        paid_in = min(min(inp["pension_saving"], 6_000_000) + inp["irp"], 9_000_000)
        credits += _floor(paid_in * Decimal("0.15" if gross <= 55_000_000 else "0.12"))
        due = []
        for taxable, special in ((left - insurance, inp["other_credit"]), (left, 130_000)):
            tax = _income_tax(_floor(max(Decimal(0), taxable)))
            raw = tax * Decimal("0.55") if tax <= 1_300_000 else tax * Decimal("0.3") + 325_000
            due.append(max(0, tax - _floor(min(raw, _credit_limit(gross))) - credits - special))
        refund = int(inp["paid_tax"]) - min(due)
        got = {"estimated_refund": refund, "determined_tax": min(due),
               "total_with_local": int(Decimal(refund) + (Decimal(refund) / 10).to_integral_value(ROUND_DOWN))}
        exp = tc["expected"]
        got = {k: got[k] for k in exp}
        out.append((tc, got, exp, got == exp))
    return out


# ── 육아휴직 급여 (고용보험법 시행령 제95조·제95조의3) ─────────────────────
_PL_CEILINGS = [2_500_000, 2_500_000, 3_000_000, 3_500_000, 4_000_000, 4_500_000]


def verify_parental_leave():
    """AP-9.1: 휴직 전체 기간. 부모 특례(제95조의3제1항)는 두 사람이 공통으로 쓴 개월 수까지, 한부모(제3항)는 1~3개월 300만원."""
    out = []
    for tc in _load("육아휴직_급여_계산기"):
        inp, exp = tc["input"], tc["expected"]
        months, spouse, kind = inp["leave_months"], inp.get("spouse_months", 0), inp["situation"]
        longer = kind == 3 or inp.get("disabled_child") or (kind == 2 and spouse >= 3)   # 남녀고용평등법 제19조제2항
        pays = []
        if not inp.get("short_insured") and (months <= 12 or longer):                    # 고용보험법 제70조제1항
            common = min(6, months, spouse) if kind == 2 and not inp.get("child_over") else 0
            for n in range(1, months + 1):
                rate, cap = (100, 2_500_000) if n <= 3 else (100, 2_000_000) if n <= 6 else (80, 1_600_000)
                if kind == 3 and n <= 3:
                    cap = 3_000_000
                if n <= common:
                    rate, cap = 100, _PL_CEILINGS[n - 1]
                pays.append(min(max(inp["monthly_wage"] * rate // 100, 700_000), cap))
        got = {"total_benefit": sum(pays), "early_benefit": sum(pays[:3]),
               "middle_benefit": sum(pays[3:6]), "late_benefit": sum(pays[6:])}
        out.append((tc, got, exp, got == exp))
    return out


# ── 자동차 취득세 (지방세법 제10조의5·제12조·제17조, 지방세특례제한법 제22조의2·제66조·제67조·제180조) ──
_CAR_RATES = {1: "0.07", 2: "0.04", 3: "0.04", 4: "0.05", 5: "0.02", 6: "0.05", 7: "0.04", 8: "0.04",
              9: "0.05", 10: "0.07"}
# 감면 한도와 마지막 취득일: 경형 제67조①, 수소 제66조⑤ (법률 제21738호, 2026-12-22 확인)
# 전기 제66조④: 2026년까지 140만원, 2027년 90만원, 2028~2029년 70만원(법률 제22178호)
_EV_CAPS = [("2026-12-31", 1_400_000), ("2027-12-31", 900_000), ("2029-12-31", 700_000)]
_CAR_EXEMPTIONS = {"light": (750_000, "2027-12-31"),
                   "hydrogen": (1_400_000, "2027-12-31"),
                   # 수소 화물·특수차 50%: 제66조⑥. 경형 승합·화물 면제: 제67조②(200만원 초과 시 85%: 제177조의2①)
                   "hydrogen_truck": (Decimal("0.50"), "2028-12-31"), "light_commercial": (Decimal("1"), "2027-12-31")}


def _car_cap(tc, kind):
    """케이스 기간에 감면이 유효하면 한도, 끝났으면 None. 기한이 기간 중간에 걸리면 ValueError."""
    if kind == "electric":
        cap, last = next(((c, end) for end, c in _EV_CAPS if tc.get("effective_from", "") <= end), (0, _EV_CAPS[-1][0]))
    else:
        cap, last = _CAR_EXEMPTIONS[kind]
    if tc.get("effective_from", "") > last:
        return None
    if tc.get("effective_to", last) > last:
        raise ValueError(f"감면 기한({last})이 케이스 기간 중간에 있습니다: {tc['input']}")
    return cap


def verify_car_tax():
    """AP-9.1: 과세표준 = 부가세를 뺀 가격과 시가표준액 중 큰 쪽. 세액은 마지막에 10원 미만을 버린다."""
    out = []
    for tc in _load("자동차_취등록세_계산기"):
        inp, exp = tc["input"], tc["expected"]
        kind, eco, kids = inp["car_type"], inp["eco_type"], inp.get("children", 0)
        price = math.floor(Fraction(inp["car_price"]) / (Fraction(11, 10) if inp.get("vat_type", 1) == 1 else 1))
        base = max(price, inp.get("standard_price", 0))
        got = {"tax_base": base, "standard_acquisition_tax": 0, "exemption_amount": 0, "acquisition_tax": 0}
        if base > 500_000:                                              # 지방세법 제17조제1항
            tax = base * Fraction(_CAR_RATES[kind])
            full = tax if tax <= 2_000_000 else tax * Fraction(85, 100)  # 지특법 제177조의2제1항
            cuts = [Fraction(0)]
            if kind == 2:
                cuts.append(min(tax, Fraction(_car_cap(tc, "light") or 0)))
            if kind == 8 and _car_cap(tc, "light_commercial"):
                cuts.append(full)
            if kind not in (5, 9):                                      # 친환경차 고시에 이륜차 요건이 없음
                if eco == 1:
                    cuts.append(min(tax, Fraction(_car_cap(tc, "electric") or 0)))
                elif eco == 2 and kind in (6, 7):
                    cuts.append(tax * Fraction(_car_cap(tc, "hydrogen_truck") or 0))
                elif eco == 2:
                    cuts.append(min(tax, Fraction(_car_cap(tc, "hydrogen") or 0)))
            if kids and kind not in (3, 7):                             # 지특법 제22조의2제1항·제2항
                sedan = kind in (1, 2)
                cuts.append((min(tax, Fraction(1_400_000)) if sedan else full) if kids >= 3
                            else min(tax / 2, Fraction(700_000)) if sedan else tax / 2)
            cut = max(cuts)                                             # 지특법 제180조
            got.update(standard_acquisition_tax=math.floor(tax), exemption_amount=math.floor(cut),
                       acquisition_tax=math.floor((tax - cut) / 10) * 10)
        out.append((tc, got, exp, got == exp))
    return out


# ── IRP·연금저축 세액공제 (소득세법 제59조의3) ────────────────────────────────
def verify_irp_tax_credit():
    out = []
    for tc in _load("irp-tax-credit-v2"):
        inp = tc["input"]
        pension_capped = min(Decimal(str(inp["pension_contribution"])), Decimal(6_000_000))
        combined = min(pension_capped + Decimal(str(inp["irp_contribution"])), Decimal(9_000_000))
        rate = Decimal("0.15") if inp["annual_income"] <= 55_000_000 else Decimal("0.12")
        credit = combined * rate
        got = {"deductible_amount": int(combined), "estimated_tax_credit": int(credit)}
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 전세 vs 월세 (비교 방법은 docs/calculator_factory/AP-9.1_5묶음_개선안.md 2-2) ──
def verify_jeonse():
    out = []
    for tc in _load("jeonse-vs-monthly"):
        inp = tc["input"]
        num = lambda k: Fraction(str(inp[k]))  # noqa: E731
        own = None if inp.get("own_money") is None else num("own_money")

        def interest(deposit):
            mine = deposit if own is None else min(own, deposit)
            loan = deposit - mine
            return (mine * num("savings_rate") + (loan * num("loan_rate") if loan else 0)) / 1200

        lease = _half_up(interest(num("jeonse_deposit")))
        rent = _half_up(num("wolse_amount") + interest(num("wolse_deposit")))
        got = {"monthly_gap": rent - lease, "jeonse_monthly": lease, "wolse_monthly": rent,
               "two_year_gap": (rent - lease) * 24}
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 군인 전역일 (민법 제160조, 병역법) ─────────────────────────────────────
def _mil_add_months(d, n):
    y = d.year
    m = d.month - 1 + n
    ny = y + m // 12
    nm = m % 12
    nd = min(d.day, calendar.monthrange(ny, nm + 1)[1])
    return date(ny, nm + 1, nd)


def verify_military():
    out = []
    for tc in _load("military-discharge-date"):
        inp = tc["input"]
        en = date.fromisoformat(inp["enlistment_date"])
        branch = inp["branch"]
        months = {1: 18, 2: 18, 3: 20, 4: 21, 5: 21}[branch]      # 육군, 해병대, 해군, 공군, 사회복무요원
        cand = _mil_add_months(en, months)
        dc = (cand - timedelta(days=1)) if cand.day == en.day else cand
        dc += timedelta(days=inp.get("extra_days") or 0)
        total = (dc - en).days + 1
        got = {"discharge_date": dc.isoformat(), "total_days": total}
        ref_str = inp.get("reference_date")
        if ref_str:
            ref = date.fromisoformat(ref_str)
            remaining = (dc - ref).days
            served = min(max(0, (ref - en).days), total)
            # 일반적인 반올림(0.5는 올림). 파이썬 round는 2.5를 2로 만든다.
            progress = 100 if remaining <= 0 else min(99, (200 * served + total) // (2 * total))
            got["remaining_days"] = remaining
            got["progress_pct"] = progress
        exp = tc["expected"]
        out.append((tc, got, exp, got == exp))
    return out


# ── 시급 월급 (최저임금법 시행령 제5조) ─────────────────────────────────────
def verify_wage_convert():
    """계산기와 다른 방법: 분수로 한 달 시간을 구한다. 최저임금은 2027년 고시 금액."""
    out = []
    for tc in _load("hourly-monthly-wage"):
        inp, exp = tc["input"], tc["expected"]
        week = Fraction(str(inp["weekly_hours"]))
        month = math.floor((week * Fraction(6, 5) if week >= 15 else week) * 365 / 7 / 12 + Fraction(1, 2))
        floor_wage = 10700 - (1070 if inp["probation"] else 0)
        if inp["direction"] == 1:
            hourly, monthly = inp["amount"], inp["amount"] * month
        else:
            hourly, monthly = inp["amount"] // month, inp["amount"]
        got = {"monthly_wage": monthly, "hourly_wage": hourly, "month_hours": month, "min_monthly": floor_wage * month,
               "gap_hourly": max(0, floor_wage - hourly), "gap_monthly": max(0, floor_wage * month - monthly)}
        out.append((tc, got, exp, got == exp))
    return out


# ── 부가세 (부가가치세법 제29조·제30조) ─────────────────────────────────────
def verify_vat():
    """계산기와 다른 방법: 분수로 세액을 구하고 나머지 값은 더하거나 빼서 맞춘다."""
    out = []
    for tc in _load("vat-calculator"):
        n, exp = tc["input"]["amount"], tc["expected"]
        included = tc["input"]["price_type"] == 1
        vat = math.floor(Fraction(n, 11 if included else 10) + Fraction(1, 2))
        got = {"vat": vat, "supply": n - vat if included else n, "total": n if included else n + vat}
        out.append((tc, got, exp, got == exp))
    return out


VERIFIERS = [
    ("bmi-calculator", verify_bmi),
    ("real-estate-brokerage-fee", verify_real_estate),
    ("loan-repayment-calculator", verify_loan),
    ("four-insurances", verify_four_insurances),
    ("severance-pay", verify_severance),
    ("unemployment-benefit", verify_unemployment),
    ("annual-leave-allowance", verify_annual_leave_allowance),
    ("annual-leave-remaining", verify_annual_leave_remaining),
    ("freelancer-tax-3p3", verify_freelancer),
    ("weekly-holiday-allowance", verify_weekly_holiday),
    ("연말정산_환급액_계산기", verify_year_end),
    ("육아휴직_급여_계산기", verify_parental_leave),
    ("자동차_취등록세_계산기", verify_car_tax),
    ("irp-tax-credit-v2", verify_irp_tax_credit),
    ("jeonse-vs-monthly", verify_jeonse),
    ("military-discharge-date", verify_military),
    ("hourly-monthly-wage", verify_wage_convert),
    ("vat-calculator", verify_vat),
]


def main():
    total = matched = 0
    for slug, fn in VERIFIERS:
        results = fn()
        ok = sum(1 for r in results if r[3])
        total += len(results)
        matched += ok
        print(f"=== {slug}: {ok}/{len(results)} ===")
        for tc, got, exp, same in results:
            if not same:
                print(f"  MISMATCH {tc['input']} -> got {got}, expected {exp}")
    print(f"\nTOTAL: {matched}/{total} matched")
    return 0 if matched == total else 1


if __name__ == "__main__":
    sys.exit(main())
