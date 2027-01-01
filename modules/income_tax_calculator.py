# -*- coding: utf-8 -*-
"""
modules/income_tax_calculator.py — 연말정산 계산 엔진 Python mirror (v1)

계산 흐름:
①총급여 → ②근로소득공제(제47조) → ③근로소득금액 → ④인적공제(제50조)
→ ⑤보험료 공제(제51조의3·제52조) → ⑥과세표준 → ⑦산출세액(제55조)
→ ⑧세액공제(제59조·제59조의2·제59조의3) → ⑨결정세액 → ⑩환급/추가납부

AP-9.1: 건강·장기요양·고용보험료 공제와 의료비 등 세액공제를 받는 방법과 표준세액공제(제59조의4제9항)를
모두 계산해 결정세액이 적은 쪽을 쓴다. 과세표준·산출세액·세액공제의 1원 미만은 버린다.
제외: 경로우대·장애인·부녀자·한부모 추가공제, 주택자금, 중소기업 취업자 감면
"""

from fractions import Fraction
from math import floor

from modules.registry_loader import load_registry
from modules.formula_engine import contract_round


def _round_int(x) -> int:
    """JS Math.round과 동일한 정수 반올림 (CQ-12 C1/C4). int() 절삭 금지."""
    return int(contract_round(x, 0))

def _f(x) -> Fraction:
    """레지스트리의 요율(0.15 등)을 소수 오차 없이 쓴다."""
    return Fraction(str(x))


def _get_yt_reg() -> dict:
    return load_registry().get("연말정산_환급액_계산기", {})


def _labor_deduction_exact(total_salary: int) -> Fraction:
    reg = _get_yt_reg().get("labor_deduction_table", {})
    brackets = reg.get("brackets") or []
    max_ded = int(reg.get("max_deduction", 20_000_000))
    if not brackets:
        brackets = [
            {"limit": 5_000_000,   "rate": 0.70, "base": 0},
            {"limit": 15_000_000,  "rate": 0.40, "base": 3_500_000},
            {"limit": 45_000_000,  "rate": 0.15, "base": 7_500_000},
            {"limit": 100_000_000, "rate": 0.05, "base": 12_000_000},
            {"limit": None,        "rate": 0.02, "base": 14_750_000},
        ]
        max_ded = 20_000_000
    prev_limit = 0
    for b in brackets:
        limit = b.get("limit")
        if limit is None or total_salary <= limit:
            deduction = b["base"] + (total_salary - prev_limit) * _f(b["rate"])
            return min(deduction, Fraction(max_ded))
        prev_limit = limit
    return Fraction(max_ded)


def compute_labor_income_deduction(total_salary: int) -> int:
    """소득세법 제47조 근로소득공제. 한도 2,000만원."""
    return _round_int(_labor_deduction_exact(total_salary))


def compute_income_tax(taxable_income: int) -> int:
    """소득세법 제55조 누진세율 산출세액 (2025년 귀속)."""
    if taxable_income <= 0:
        return 0
    reg = _get_yt_reg().get("income_tax_brackets", {})
    brackets = reg.get("brackets") or []
    if not brackets:
        brackets = [
            {"limit": 14_000_000,   "rate": 0.06, "deduction": 0},
            {"limit": 50_000_000,   "rate": 0.15, "deduction": 1_260_000},
            {"limit": 88_000_000,   "rate": 0.24, "deduction": 5_760_000},
            {"limit": 150_000_000,  "rate": 0.35, "deduction": 15_440_000},
            {"limit": 300_000_000,  "rate": 0.38, "deduction": 19_940_000},
            {"limit": 500_000_000,  "rate": 0.40, "deduction": 25_940_000},
            {"limit": 1_000_000_000,"rate": 0.42, "deduction": 35_940_000},
            {"limit": None,         "rate": 0.45, "deduction": 65_940_000},
        ]
    for b in brackets:
        limit = b.get("limit")
        if limit is None or taxable_income <= limit:
            return max(0, floor(taxable_income * _f(b["rate"]) - b["deduction"]))
    return max(0, floor(taxable_income * _f(0.45) - 65_940_000))


def compute_earned_tax_credit_limit(total_salary: int) -> int:
    """소득세법 제59조제3항 근로소득세액공제 한도."""
    reg = _get_yt_reg().get("tax_credit_limits", {})
    limits = reg.get("limits") or []
    if not limits:
        if total_salary <= 33_000_000:
            return 740_000
        elif total_salary <= 70_000_000:
            return floor(max(740_000 - (total_salary - 33_000_000) * _f(0.008), 660_000))
        elif total_salary <= 120_000_000:
            return floor(max(660_000 - (total_salary - 70_000_000) * _f(0.5), 500_000))
        else:
            return floor(max(500_000 - (total_salary - 120_000_000) * _f(0.5), 200_000))
    prev_max = 0
    for seg in limits:
        smax = seg.get("salary_max")
        if smax is None or total_salary <= smax:
            if seg.get("fixed") is not None:
                return _round_int(seg["fixed"])
            val = seg["base"] - (total_salary - seg["ref"]) * _f(seg["reduce_rate"])
            return floor(max(val, seg["floor"]))
        prev_max = smax
    return 200_000


def compute_earned_tax_credit(gross_tax: int) -> int:
    """소득세법 제59조제1항 근로소득세액공제액."""
    reg = _get_yt_reg().get("tax_credit_limits", {})
    threshold  = int(reg.get("credit_threshold", 1_300_000))
    rate_low   = float(reg.get("credit_rate_low", 0.55))
    rate_high  = float(reg.get("credit_rate_high", 0.30))
    base_high  = int(reg.get("credit_base_high", 715_000))
    if gross_tax <= threshold:
        return floor(gross_tax * _f(rate_low))
    return floor(base_high + (gross_tax - threshold) * _f(rate_high))


def compute_insurance_deduction(total_salary: int) -> dict:
    """4대보험 공제 연간 합계 — four-insurances 요율 상수 재사용."""
    # D57/D63-A: 귀속연도(tax_year) 말일 기준으로 읽는다 — 없으면 오늘 기준
    from modules.registry_loader import tax_year_rates_as_of
    ir = (load_registry(as_of=tax_year_rates_as_of(_get_yt_reg()))
          .get("four-insurances", {}).get("insurance_rates", {}))
    NP_RATE  = float(ir.get("np_rate",  0.045))
    NP_MIN   = int(ir.get("np_min",   390_000))
    NP_MAX   = int(ir.get("np_max",   6_170_000))
    HI_RATE  = float(ir.get("hi_rate",  0.03545))
    LTC_RATE = float(ir.get("ltc_rate", 0.1296))
    EI_RATE  = float(ir.get("ei_rate",  0.009))
    # CQ-17-10: 건강보험료 월 상·하한(노사 합계 고시값의 근로자 절반)
    HI_MIN   = int(ir.get("hi_min_premium", 20_160)) / 2
    HI_MAX   = int(ir.get("hi_max_premium", 9_183_480)) / 2
    monthly  = Fraction(total_salary) / 12
    # AP-9.1: 국민연금 상·하한은 1~6월과 7~12월이 다르다
    half     = _get_yt_reg().get("np_first_half_limits") or {"min": NP_MIN, "max": NP_MAX}
    np_base  = (min(max(monthly, half["min"]), half["max"]) + min(max(monthly, NP_MIN), NP_MAX)) / 2
    np_m     = np_base * _f(NP_RATE)
    hi_m     = min(max(monthly * _f(HI_RATE), Fraction(HI_MIN)), Fraction(HI_MAX))
    ltc_m    = hi_m * _f(LTC_RATE)
    ei_m     = monthly * _f(EI_RATE)
    annual   = (np_m + hi_m + ltc_m + ei_m) * 12
    return {
        "np_monthly": np_m,
        "hi_monthly": hi_m,
        "ltc_monthly": ltc_m,
        "ei_monthly": ei_m,
        "annual_total": annual,
    }


def compute_year_end_settlement(
    total_salary: int,
    family_count: int,
    paid_tax: int,
    child_count: int = 0,
    birth_order: int = 0,
    pension_saving: int = 0,
    irp: int = 0,
    card_deduction: int = 0,
    other_credit: int = 0,
) -> dict:
    """연말정산 전체 계산.

    total_salary <= 0, paid_tax < 0, family_count < 1이면 None(입력 오류, 운영 JS와 동일).
    """
    if not isinstance(total_salary, (int, float)) or isinstance(total_salary, bool) or total_salary <= 0:
        return None
    if not isinstance(paid_tax, (int, float)) or isinstance(paid_tax, bool) or paid_tax < 0:
        return None
    if _round_int(family_count) < 1:
        return None
    reg = _get_yt_reg()
    per_person = int(reg.get("personal_deduction", {}).get("per_person", 1_500_000))
    gross = int(total_salary)
    labor = _labor_deduction_exact(gross)
    # 인적공제 (JS Math.round와 동일한 정수 반올림)
    personal_deduction = _round_int(family_count) * per_person
    ins = compute_insurance_deduction(gross)
    pension_insurance = ins["np_monthly"] * 12
    special_insurance = ins["annual_total"] - pension_insurance
    left = gross - labor - personal_deduction - pension_insurance - int(card_deduction)

    child, birth, pen = reg["child_tax_credit"], reg["birth_tax_credit"], reg["pension_tax_credit"]
    kids = int(child_count)
    child_credit = (0 if kids < 1 else child["one"] if kids == 1 else child["two"] + (kids - 2) * child["each_more"])
    child_credit += (0, birth["first"], birth["second"], birth["third_or_more"])[int(birth_order)]
    base = min(min(int(pension_saving), pen["saving_limit"]) + int(irp), pen["total_limit"])
    pension_credit = floor(base * _f(pen["rate_low_salary"] if gross <= pen["salary_limit"] else pen["rate"]))

    def settle(taxable, special):
        taxable = floor(max(taxable, 0))
        tax = compute_income_tax(taxable)
        work = min(compute_earned_tax_credit(tax), compute_earned_tax_credit_limit(gross))
        return max(0, tax - work - child_credit - pension_credit - special), taxable, tax, work

    itemized = settle(left - special_insurance, int(other_credit))
    standard = settle(left, int(reg["standard_tax_credit"]["amount"]))
    use_standard = standard[0] < itemized[0]
    determined_tax, taxable_income, gross_tax, tax_credit = standard if use_standard else itemized
    labor_deduction = _round_int(labor)
    return {
        "gross_income":       gross,
        "labor_deduction":    labor_deduction,
        "labor_income":       gross - labor_deduction,
        "personal_deduction": personal_deduction,
        "insurance_deduction": _round_int(pension_insurance if use_standard else ins["annual_total"]),
        "taxable_income":     taxable_income,
        "gross_tax":          gross_tax,
        "tax_credit":         tax_credit,
        "child_credit":       child_credit,
        "pension_credit":     pension_credit,
        "use_standard":       use_standard,
        "determined_tax":     determined_tax,
        "local_income_tax":   determined_tax // 10,
        "estimated_refund":   int(paid_tax) - determined_tax,
    }


# ── D1-C: Node 러너 기반 실행 (Python 미러는 비교용 참조로 유지) ─────────────
# Python 미러(compute_year_end_settlement 등)는 비교·parity 검증용 참조 구현이다.
# 런타임 계산 실행은 반드시 modules.js_node_runner 를 사용한다.
# Node 실패 시 Python으로 자동 대체하지 않는다 — ok=False + error 반환.

def compute_year_end_settlement_node(total_salary, family_count, paid_tax, timeout=30, **extra):
    """연말정산을 Node 러너(script.js)로 실행한다. extra는 선택 입력(child_count, pension_saving 등)이다.

    Returns:
        (result, meta) — result는 러너 출력 dict 또는 None(실패 시).
        meta: js_node_runner.run_calculator 의 meta와 동일.
        실패 시 result=None, meta["ok"]=False, meta["error"]에 사유.
    """
    from modules.js_node_runner import run_calculator

    inputs = {
        "total_salary": int(total_salary),
        "family_count": int(family_count),
        "paid_tax": int(paid_tax),
        **{k: int(v) for k, v in extra.items()},
    }
    results, meta = run_calculator(
        "연말정산_환급액_계산기", [inputs], timeout=timeout
    )
    if not meta.get("ok"):
        return None, meta
    if not isinstance(results, list) or not results or not isinstance(results[0], dict):
        meta["ok"] = False
        meta["error"] = meta.get("error") or "invalid runner result"
        return None, meta
    r = results[0]
    if isinstance(r, dict) and "_error" in r:
        meta["ok"] = False
        meta["error"] = r.get("_error") or "runner calc error"
        return None, meta
    return r, meta


# 비교용 참조 구현 별칭 (런타임 사용 금지 — parity/검증 전용)
compute_year_end_settlement_python_mirror = compute_year_end_settlement
