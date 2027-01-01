# -*- coding: utf-8 -*-
"""AP-3.3 계산 유형(archetype) 라이브러리.

검증된 JS 템플릿 + 파라미터 스키마로 계산 코드를 결정적으로 생성한다.
자유 코드 생성은 하지 않는다. 유형이나 파라미터가 맞지 않으면 예외를 낸다.

초기 유형(AP-3.3에서 바이트 동일성으로 증명한 3개):
  - loan_amortization: 원리금균등·원금균등·만기일시 상환 (loan-repayment-calculator)
  - clamped_rate_contributions: 요율×기준액 클램프 + 항목별 절사 (four-insurances)
  - hours_prorated_allowance: 시간 비례 급여 (weekly-holiday-allowance)

AP-5.3에서 _compute_js 하드코딩 분기를 이 라이브러리로 옮긴다.
이 모듈은 app_generator를 참조하지 않는다(순환 import 방지).
"""
from __future__ import annotations

import json
import re
from datetime import date as _date

_J_MAX_RATE_PCT = 20

ARCHETYPE_LOAN = "loan_amortization"
ARCHETYPE_CONTRIB = "clamped_rate_contributions"
ARCHETYPE_PRORATED = "hours_prorated_allowance"


class ArchetypeError(ValueError):
    """유형이 없거나 파라미터가 스키마와 다를 때 낸다."""


def _js_open() -> str:
    return "window.computeResult = function(inputs){\n"


def _js_close() -> str:
    return "};\n"


def _js_read(field: str, default: int = 0) -> str:
    return f'  var {field} = inputs["{field}"] || {default};\n'


def _js_init_out() -> str:
    return "  var out = {};\n  out.notices = [];\n"


# ── 스키마 ────────────────────────────────────────────────────────────────────
_SCHEMAS = {
    ARCHETYPE_LOAN: {
        "principal_field": "str",
        "annual_rate_field": "str",
        "term_years_field": "str",
        "term_months_field": "str",
        "grace_months_field": "str",
        "repay_type_field": "str",
        "monthly_payment_field": "str",
        "last_payment_field": "str",
        "total_interest_field": "str",
        "total_payment_field": "str",
        "legal_max_rate_pct": "int",
        "screen_max_months": "int",
        "screen_max_rate_pct": "int",
    },
    ARCHETYPE_CONTRIB: {
        "np_rate": "number",
        "np_min": "int",
        "np_max": "int",
        "hi_rate": "number",
        "ltc_rate": "number",
        "ei_rate": "number",
        "hi_min_total": "int",
        "hi_max_total": "int",
        "hi_source": "str",
        "reference_year": "int",
        "ltc_pending_note": "str_or_none",
    },
    ARCHETYPE_PRORATED: {
        "min_hours": "int",
        "min_hours_law": "str",
        "min_wage": "int",
        "min_wage_year": "str",
        "max_weekly_hours": "int",
        "average_period_weeks": "int",
    },
}


def _check_param(name, value, kind):
    if kind == "str":
        if not isinstance(value, str):
            raise ArchetypeError(f"{name} must be a string")
        return
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ArchetypeError(f"{name} must be an integer")
        return
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ArchetypeError(f"{name} must be a number")
        return
    if kind == "str_or_none":
        if value is not None and not isinstance(value, str):
            raise ArchetypeError(f"{name} must be a string or None")
        return
    raise ArchetypeError(f"unknown schema type: {kind}")


def validate_params(archetype, params):
    schema = _SCHEMAS.get(archetype)
    if schema is None:
        raise ArchetypeError(f"unknown archetype: {archetype}")
    if not isinstance(params, dict):
        raise ArchetypeError("params must be a dict")
    missing = sorted(set(schema) - set(params))
    if missing:
        raise ArchetypeError(f"missing params: {', '.join(missing)}")
    extra = sorted(set(params) - set(schema))
    if extra:
        raise ArchetypeError(f"unknown params: {', '.join(extra)}")
    for key, kind in schema.items():
        _check_param(key, params[key], kind)


def available_archetypes():
    return tuple(_SCHEMAS)


# ── 빌더 ──────────────────────────────────────────────────────────────────────
_LOAN_NAMES = ("principal", "annual_rate", "term_years", "term_months", "grace_months", "repay_type",
               "monthly_payment", "last_payment", "total_interest", "total_payment")
_LOAN_TEMPLATE = r"""window.computeResult = function(inputs){
  var principal = inputs["principal"] || 0;
  var annual_rate = inputs["annual_rate"];
  var term_years = inputs["term_years"] || 0;
  var term_months = inputs["term_months"] || 0;
  var grace_months = inputs["grace_months"] || 0;
  var repay_type = Number(inputs["repay_type"]) || 1;
  if (!Number.isFinite(principal) || !Number.isFinite(annual_rate) || !Number.isFinite(term_years)) { return {_error: "invalid_input"}; }
  if (principal <= 0 || annual_rate < 0 || term_years < 0 || [1, 2, 3].indexOf(repay_type) < 0) { return {_error: "invalid_input"}; }
  if (!Number.isInteger(term_months) || term_months < 0 || term_months > 11) { return {_error: "invalid_input"}; }
  if (!Number.isInteger(grace_months) || grace_months < 0) { return {_error: "invalid_input"}; }
  var n = term_years * 12 + term_months;
  if (n === 0) { return {_error: "invalid_input"}; }
  if (!Number.isInteger(n)) { return {_error: "non_integer_term"}; }
  var out = {};
  out.notices = [];
  out["monthly_payment"] = 0;
  out["last_payment"] = 0;
  out["total_interest"] = 0;
  out["total_payment"] = 0;
  out._payments = n;
  if (!Number.isInteger(principal)) {
    out._principal_excluded = 1;
    out.notices.push("대출 원금은 1원 단위의 정수로 입력해 주세요.");
    out._formula = "대출 원금이 정수 원이 아니어서 계산하지 않았습니다";
    return out;
  }
  if (repay_type !== 3 && grace_months >= n) {
    out._grace_excluded = 1;
    out._formula = "거치기간이 전체 기간보다 짧지 않아 계산하지 않았습니다";
    return out;
  }
  var r = annual_rate / 12 / 100, grace = repay_type === 3 ? 0 : grace_months;
  function plan(type, wait) {
    var k = n - wait, first, last, interest;
    if (type === 1) {
      if (r === 0) { first = principal / k; interest = 0; }
      else {
        var factor = Math.pow(1 + r, k);
        first = principal * r * factor / (factor - 1);
        interest = principal * r * wait + (first * k - principal);
      }
      last = first;
    } else if (type === 2) {
      first = principal / k + principal * r;
      last = principal / k * (1 + r);
      interest = principal * r * wait + principal * r * (k + 1) / 2;
    } else {
      first = principal * r;
      last = principal + first;
      interest = principal * r * n;
    }
    return { first: first, last: last, interest: interest };
  }
  var now = plan(repay_type, grace), all = [plan(1, grace_months < n ? grace_months : 0), plan(2, grace_months < n ? grace_months : 0), plan(3, 0)];
  if (!Number.isFinite(now.first) || !Number.isFinite(now.interest) || !Number.isFinite(principal + now.interest)) { return {_error: "overflow"}; }
  out["monthly_payment"] = now.first;
  out["last_payment"] = now.last;
  out["total_interest"] = now.interest;
  out["total_payment"] = repay_type === 1 && grace === 0 && r > 0 ? now.first * n : principal + now.interest;
  out._month_rate = r;
  out._pay_name = repay_type === 1 ? "매달 낼 돈" : repay_type === 2 ? "첫 달에 낼 돈" : "매달 낼 이자";
  out._pay_text = repay_type === 3 ? "이자만" : (grace > 0 ? "거치가 끝난 뒤" : "") + (repay_type === 2 ? (grace > 0 ? " 첫 달" : "첫 달") : grace > 0 ? "" : "끝까지 같음");
  out._has_interest = r > 0 ? 1 : 0;
  out._even_type = repay_type === 1 ? 1 : 0;
  out._principal_type = repay_type === 2 ? 1 : 0;
  out._bullet_type = repay_type === 3 ? 1 : 0;
  out._repay_months = n - grace;
  out._month_principal = repay_type === 2 ? principal / (n - grace) : 0;
  out._first_interest = principal * r;
  out._grace_payment = grace > 0 ? principal * r : 0;
  out._grace_case = grace > 0 ? 1 : 0;
  out._grace_ignored = repay_type === 3 && grace_months > 0 ? 1 : 0;
  out._over_case = annual_rate > @LEGAL_MAX@ ? 1 : 0;
  out._term_excluded = n > @MAX_TERM@ ? 1 : 0;              // 화면은 50년, 연 100%까지만 보여 준다
  out._rate_excluded = annual_rate > @MAX_RATE@ ? 1 : 0;
  out._interest_even = all[0].interest;
  out._interest_principal = all[1].interest;
  out._interest_bullet = all[2].interest;
  if (out._over_case) {
    out.notices.push("경고: 입력한 연이율 " + annual_rate.toFixed(2) + "%는 법정 최고이자율(연 @LEGAL_MAX@%)을 넘습니다. 개인 사이의 대출은 이자제한법 제2조제1항과 대통령령 제31593호에 따라 넘는 부분의 이자 약정이 무효입니다. 원금이 10만원 미만이면 적용되지 않고, 금융회사와 대부업체에는 다른 법령이 적용됩니다.");
  }
  out._disclaimer = "고정금리이고 매달 같은 날 갚는 것으로 계산했습니다. 중도상환수수료, 연체이자, 보증료, 세금은 반영하지 않았습니다. 총이자와 총상환액은 반올림하기 전 금액으로 구해 은행의 회차별 상환표와 조금 다를 수 있습니다.";
  out._formula = ["원리금균등상환", "원금균등상환", "만기일시상환"][repay_type - 1] + ": 월이율 " + (r * 100).toFixed(4) + "%, 상환횟수 " + n + "회 → "
    + out._pay_name + " " + Math.round(now.first).toLocaleString() + "원, 총상환액 " + Math.round(out["total_payment"]).toLocaleString() + "원, 총이자 " + Math.round(now.interest).toLocaleString() + "원";
  return out;
};
"""


def _build_loan_amortization(p):
    """템플릿의 입력·결과 이름과 한도를 파라미터로 바꾼다. 이름은 낱말 전체가 같을 때만 바꾼다."""
    names = {k: p[f"{k}_field"] for k in _LOAN_NAMES}
    js = re.sub(r"\b(" + "|".join(names) + r")\b", lambda m: names[m.group(1)], _LOAN_TEMPLATE)
    return (js.replace("@LEGAL_MAX@", str(p["legal_max_rate_pct"])).replace("@MAX_TERM@", str(p["screen_max_months"]))
            .replace("@MAX_RATE@", str(p["screen_max_rate_pct"])))


def _ppm(rate: float) -> int:
    n = int(round(rate * 1_000_000))
    if abs(n / 1_000_000 - rate) > 1e-12:
        raise ArchetypeError(f"rate {rate} is not representable in parts per million")
    return n


def _require_positive_int(value, label: str) -> int:
    if value is None or value == "":
        raise ArchetypeError(f"{label} is missing")
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise ArchetypeError(f"{label} is invalid: {value!r}")
    try:
        iv = int(value)
    except (TypeError, ValueError):
        raise ArchetypeError(f"{label} is invalid: {value!r}")
    if iv <= 0:
        raise ArchetypeError(f"{label} must be positive: {iv}")
    return iv


def _build_clamped_rate_contributions(p):
    NP_RATE = float(p["np_rate"])
    NP_MIN = int(p["np_min"])
    NP_MAX = int(p["np_max"])
    HI_RATE = float(p["hi_rate"])
    LTC_RATE = float(p["ltc_rate"])
    EI_RATE = float(p["ei_rate"])
    HI_MIN_TOTAL = _require_positive_int(p["hi_min_total"], "hi_min_total")
    HI_MAX_TOTAL = _require_positive_int(p["hi_max_total"], "hi_max_total")
    if HI_MIN_TOTAL % 2 or HI_MAX_TOTAL % 2:
        raise ArchetypeError("hi_min_total and hi_max_total must be even")
    HI_MIN, HI_MAX = HI_MIN_TOTAL // 2, HI_MAX_TOTAL // 2
    HI_SOURCE = str(p["hi_source"])
    REF_YEAR = int(p["reference_year"])
    ltc_pending_note = p["ltc_pending_note"]
    np_pct = f"{NP_RATE * 100:g}"
    hi_pct = f"{HI_RATE * 100:g}"
    ltc_pct = f"{LTC_RATE * 100:g}"
    ei_pct = f"{EI_RATE * 100:g}"
    basis_notice = (
        f"{REF_YEAR}년 기준 요율(국민연금 {np_pct}%, 건강보험 {hi_pct}%, 장기요양 건강보험료의 {ltc_pct}%, 고용보험 {ei_pct}%)로 계산했습니다. "
        f"국민연금 기준소득월액 상·하한({NP_MIN:,}원·{NP_MAX:,}원)은 2026년 7월~2027년 6월 고시 기준이며, "
        "2026년 6월 이전 귀속분은 종전 상·하한(400,000원·6,370,000원)이 적용됩니다. "
        f"건강보험 월 보험료는 최근 고시인 {HI_SOURCE} 기준(노사 합계 상한 {HI_MAX_TOTAL:,}원·하한 {HI_MIN_TOTAL:,}원)이며 근로자는 절반을 부담합니다(국민건강보험법 제69조제6항·시행령 제32조). "
        "장기요양보험료는 건강보험료에 비율을 곱해 산정하며, 2026년 11월분부터 비율을 소수점 다섯째 자리에서 반올림합니다(노인장기요양보험법 제9조제1항·부칙 제3조). "
        "요율과 상·하한은 매년 고시·시행령으로 바뀌므로 최신 기준을 확인하세요."
    )
    NP_PPM, HI_PPM, LTC_PPM, EI_PPM = _ppm(NP_RATE), _ppm(HI_RATE), _ppm(LTC_RATE), _ppm(EI_RATE)
    return (
        _js_open()
        + _js_read("monthly_salary")
        # AP-8.2: 비과세 급여·나이·65세 이후 새 취업. 비워 두면(0) 종전과 같은 결과다.
        + '  var nontaxable = Number(inputs["nontaxable"]) || 0;\n'
        + '  var age = Number(inputs["age"]) || 0;\n'
        + '  var hired_after_65 = Number(inputs["hired_after_65"]) || 0;\n'
        + '  if (monthly_salary <= 0 || nontaxable < 0 || age < 0) { return null; }\n'
        + '  var out = {};\n'
        + '  if (nontaxable >= monthly_salary) {\n'
        + '    out["national_pension"] = 0; out["health_insurance"] = 0; out["long_term_care"] = 0;\n'
        + '    out["employment_insurance"] = 0; out["total"] = 0;\n'
        + '    out._no_taxable = 1;\n'
        + '    out.notices = ["비과세 금액이 월급과 같거나 많아 계산하지 않았습니다. 두 금액을 확인해 주세요."];\n'
        + '    out._formula = "비과세 금액이 월급보다 작아야 계산할 수 있습니다";\n'
        + '    return out;\n'
        + '  }\n'
        # 네 보험 모두 비과세를 뺀 금액이 기준이다(국민연금법 제3조제1항제3호, 국민건강보험법 시행령 제33조제1항제3호, 보험료징수법 제2조제3호)
        + '  var taxable = monthly_salary - nontaxable;\n'
        # FI-2: 국민연금 기준소득월액 상한/하한 클램프 (국민연금법 제88조)
        f'  var NP_MIN = {NP_MIN};\n'
        f'  var NP_MAX = {NP_MAX};\n'
        # ARCH-X2: 기준소득월액 = 천원 미만 버림 후 상·하한 (국민연금법 시행령 제5조)
        '  var np_income = Math.floor(taxable / 1000) * 1000;\n'
        '  var np_base = Math.min(Math.max(np_income, NP_MIN), NP_MAX);\n'
        # ARCH-X2: 기여금 10원 미만 버림 (국민연금법 제117조, 국고금 관리법 제47조)
        # AP-8.2: 60세 이상은 사업장가입자가 아니다(국민연금법 제8조제1항·제12조제1항제4호)
        '  var np_excluded = age >= 60;\n'
        f'  var national_pension = np_excluded ? 0 : Math.floor(np_base * {NP_PPM} / 10000000) * 10;\n'
        # FI-1: 건강보험 먼저 계산 → 장기요양은 반드시 health_insurance에 곱 (급여 직접 곱 금지)
        # CQ-17-08: 직장가입자 보수월액보험료 월 상·하한(고시 제2025-222호, 근로자 부담 50%)을 적용한다.
        # ARCH-X2: 건강보험료·장기요양보험료 10원 미만 버림 (4대사회보험 정보연계센터 공식 계산식)
        '  var hi_base = Math.floor(taxable);\n'
        f'  var HI_MIN = {HI_MIN};\n'
        f'  var HI_MAX = {HI_MAX};\n'
        f'  var HI_SOURCE = {json.dumps(HI_SOURCE)};\n'
        f'  var health_raw = Math.floor(hi_base * {HI_PPM} / 10000000) * 10;\n'
        '  var health_insurance = Math.min(Math.max(health_raw, HI_MIN), HI_MAX);\n'
        f'  var long_term_care = Math.floor(health_insurance * {LTC_PPM} / 10000000) * 10;\n'
        # AP-8.2: 65세 이후 새로 고용된 사람은 실업급여 보험료가 없다(고용보험법 제10조제3항, 보험료징수법 제13조제3항)
        '  var ei_excluded = hired_after_65 >= 1 && age >= 65;\n'
        f'  var employment_insurance = ei_excluded ? 0 : Math.floor(hi_base * {EI_PPM} / 10000000) * 10;\n'
        # FI-3: total에 4종 모두 합산
        '  var total = national_pension + health_insurance + long_term_care + employment_insurance;\n'
        '  out["national_pension"] = national_pension;\n'
        '  out["health_insurance"] = health_insurance;\n'
        '  out["long_term_care"] = long_term_care;\n'
        '  out["employment_insurance"] = employment_insurance;\n'
        '  out["total"] = total;\n'
        # FI-9/CQ-17-08: notices — 순서: [1] 국민연금 상·하한, [2] 건강보험 상·하한, [3] 기준·가정, [4] 산재보험(항상 마지막)
        '  var _np_notices = [];\n'
        '  var _hi_notices = [];\n'
        '  var _basis_notices = [];\n'
        '  var _si_notices = [];\n'
        '  if (np_excluded) {\n'
        '    _np_notices.push("만 60세부터는 국민연금 사업장가입자가 아니어서 국민연금을 0원으로 계산했습니다 (국민연금법 제8조제1항·제12조제1항). 60세가 된 달에는 생일에 따라 보험료가 있을 수 있고, 스스로 신청해 계속 가입하면 전액을 본인이 냅니다 (제13조·제88조).");\n'
        '  } else if (np_income < NP_MIN) {\n'
        '    _np_notices.push("기준소득월액(천원 미만 버림 " + np_income.toLocaleString() + "원)이 하한(" + NP_MIN.toLocaleString() + "원)보다 낮아 국민연금은 하한 기준으로 계산됩니다 (국민연금법 시행령 제5조).");\n'
        '  } else if (np_income > NP_MAX) {\n'
        '    _np_notices.push("기준소득월액(천원 미만 버림 " + np_income.toLocaleString() + "원)이 상한(" + NP_MAX.toLocaleString() + "원)을 초과하여 국민연금은 상한 기준으로 계산됩니다 (국민연금법 시행령 제5조).");\n'
        '  }\n'
        '  if (!np_excluded && age > 0 && age < 18) {\n'
        '    _np_notices.push("18세 미만 근로자는 국민연금에 가입하는 것으로 계산했습니다. 본인이 원하지 않으면 가입하지 않을 수 있습니다 (국민연금법 제8조제2항).");\n'
        '  }\n'
        '  if (ei_excluded) {\n'
        '    _np_notices.push("65세가 된 뒤 새로 고용되어 근로자가 내는 고용보험료를 0원으로 계산했습니다 (고용보험법 제10조제3항, 고용보험 및 산업재해보상보험의 보험료징수 등에 관한 법률 제13조제3항).");\n'
        '  }\n'
        '  if (health_raw < HI_MIN) {\n'
        '    _hi_notices.push("보수월액 기준 건강보험료(" + health_raw.toLocaleString() + "원)가 월 보험료 하한(근로자 " + HI_MIN.toLocaleString() + "원, 노사 합계 " + (HI_MIN * 2).toLocaleString() + "원)보다 낮아 하한이 적용됩니다 (국민건강보험법 제69조제6항·시행령 제32조, " + HI_SOURCE + ").");\n'
        '  } else if (health_raw > HI_MAX) {\n'
        '    _hi_notices.push("보수월액 기준 건강보험료(" + health_raw.toLocaleString() + "원)가 월 보험료 상한(근로자 " + HI_MAX.toLocaleString() + "원, 노사 합계 " + (HI_MAX * 2).toLocaleString() + "원)을 초과하여 상한이 적용됩니다 (국민건강보험법 제69조제6항·시행령 제32조, " + HI_SOURCE + ").");\n'
        '  }\n'
        f'  _basis_notices.push({json.dumps(basis_notice)});\n'
        + (f'  _basis_notices.push({json.dumps(ltc_pending_note)});\n' if ltc_pending_note else '')
        + '  _si_notices.push("산재보험은 사업주가 전액 부담합니다 — 근로자 급여에서 공제되지 않습니다 (고용보험 및 산재보험의 보험료징수 등에 관한 법률 제13조제5항).");\n'
        '  out.notices = [].concat(_np_notices, _hi_notices, _basis_notices, _si_notices);\n'
        # FI-8: _formula — 5단계 순서 표시 (장기요양 단계에 건강보험료 금액 명시)
        # ARCH-X2: 국민연금은 끝수 처리한 기준소득월액을 표시하고, 끝수 처리 기준을 안내한다
        f'  var _hi_formula = (health_raw === health_insurance) ? ("건강보험 " + taxable.toLocaleString() + "원 × {hi_pct}% = " + health_insurance.toLocaleString() + "원") : ("건강보험 보수월액 " + taxable.toLocaleString() + "원 × {hi_pct}% 산정 " + health_raw.toLocaleString() + "원 → " + (health_raw < HI_MIN ? "하한" : "상한") + " 적용 " + health_insurance.toLocaleString() + "원");\n'
        f'  out._formula = (np_excluded ? "국민연금 60세 이상 0원 | " : "국민연금 " + np_base.toLocaleString() + "원 × {np_pct}% = " + national_pension.toLocaleString() + "원 | ") + _hi_formula + " | 장기요양 건강보험료 " + health_insurance.toLocaleString() + "원 × {ltc_pct}% = " + long_term_care.toLocaleString() + "원 | " + (ei_excluded ? "고용보험 65세 이후 새로 고용 0원" : "고용보험 " + taxable.toLocaleString() + "원 × {ei_pct}% = " + employment_insurance.toLocaleString() + "원") + " (국민연금 기준소득월액은 천원 미만, 국민연금·건강보험·장기요양·고용보험 보험료는 각각 10원 미만을 버림)";\n'
        # AP-8.2: 화면의 계산 과정에 쓰는 값. 밑줄로 시작하는 항목은 정답 비교 대상이 아니다.
        '  out._taxable = taxable;\n'
        '  out._cut = 10;\n'
        '  out._np_base = np_base;\n'
        '  out._np_case = np_excluded ? 3 : np_income < NP_MIN ? 1 : np_income > NP_MAX ? 2 : 0;\n'
        '  out._hi_case = health_raw < HI_MIN ? 1 : health_raw > HI_MAX ? 2 : 0;\n'
        '  out._ei_excluded = ei_excluded ? 1 : 0;\n'
        '  out._hired_ignored = hired_after_65 >= 1 && !ei_excluded ? 1 : 0;\n'
        f'  out._np_rate = {NP_RATE!r}; out._hi_rate = {HI_RATE!r}; out._ltc_rate = {LTC_RATE!r}; out._ei_rate = {EI_RATE!r};\n'
        '  return out;\n};\n'
    )


def _build_hours_prorated_allowance(p):
    MIN_HOURS = int(p["min_hours"])
    MIN_HOURS_LAW = str(p["min_hours_law"])
    MIN_WAGE = _require_positive_int(p["min_wage"], "min_wage")
    MIN_WAGE_YEAR = str(p["min_wage_year"])
    MAX_HOURS = int(p["max_weekly_hours"])
    AVERAGE_WEEKS = int(p["average_period_weeks"])
    min_wage_label = (f"{MIN_WAGE_YEAR}년 최저임금({MIN_WAGE:,}원)"
                      if MIN_WAGE_YEAR else f"최저임금({MIN_WAGE:,}원)")
    return (
        _js_open()
        + _js_read("weekly_hours")
        + _js_read("hourly_wage")
        + _js_read("four_week_hours")
        + '  var use_four_week = (four_week_hours > 0);\n'
        + '  var effective_hours = use_four_week ? (four_week_hours / ' + str(AVERAGE_WEEKS) + ') : weekly_hours;\n'
        + '  if (hourly_wage <= 0 || effective_hours <= 0) { return null; }\n'
        + _js_init_out()
        + '  var basis_prefix = use_four_week ? ("4주 평균 주 " + effective_hours + "시간 기준: ") : "";\n'
        + '  if (use_four_week) {\n'
        + f'    out.notices.push("4주 소정근로시간 합계 " + four_week_hours + "시간을 " + {AVERAGE_WEEKS} + "주 평균 주 " + effective_hours + "시간으로 환산해 적용했습니다.");\n'
        + '  }\n'
        + f'  if (effective_hours < {MIN_HOURS}) {{\n'
        + '    out["weekly_holiday_pay"] = 0;\n'
        # AP-9.1: 결과에 함께 보여 주는 값. 기본급은 소정근로시간만큼이고 주휴수당은 없다
        + '    out["holiday_hours"] = 0;\n'
        + '    out["weekly_total"] = Math.round(hourly_wage * effective_hours);\n'
        + '    out["monthly_holiday_pay"] = 0;\n'
        + '    out._hours = effective_hours;\n'
        + '    out._hours_excluded = 1;\n'
        + f'    out.notices.push("주 {MIN_HOURS}시간 미만 근무 시 주휴수당이 발생하지 않습니다 ({MIN_HOURS_LAW}).");\n'
        + f'    out._formula = basis_prefix + "주 " + effective_hours + "시간 미만({MIN_HOURS}시간 기준) — 주휴수당 미발생";\n'
        + '    return out;\n'
        + '  }\n'
        + f'  if (hourly_wage < {MIN_WAGE}) {{\n'
        + f'    out.notices.push("입력한 시급(" + hourly_wage.toLocaleString() + "원)이 {min_wage_label}보다 낮습니다.");\n'
        + '  }\n'
        + f'  var applied_hours = Math.min(effective_hours, {MAX_HOURS});\n'
        + f'  if (effective_hours > {MAX_HOURS}) {{\n'
        + f'    out.notices.push("주 {MAX_HOURS}시간을 초과하는 입력은 1일 법정근로시간 8시간 기준에 따라 주 {MAX_HOURS}시간으로 상한 적용합니다.");\n'
        + '  }\n'
        + '  var weekly_pay = hourly_wage * (applied_hours / 40) * 8;\n'
        + '  out["weekly_holiday_pay"] = weekly_pay;\n'
        # AP-9.1: 주휴시간 = 소정근로시간 ÷ 주 5일(시행령 제9조·별표 2). 월 환산은 365 ÷ 7 ÷ 12주
        + '  out["holiday_hours"] = applied_hours / 5;\n'
        + '  out["weekly_total"] = Math.round(hourly_wage * applied_hours + weekly_pay);\n'
        + '  out["monthly_holiday_pay"] = Math.round(weekly_pay * 365 / 84);\n'
        + '  out._hours = effective_hours;\n'
        + '  out._applied_hours = applied_hours;\n'
        + f'  out._min_wage = {MIN_WAGE};\n'
        + f'  out._low_wage_case = hourly_wage < {MIN_WAGE} ? 1 : 0;\n'
        + f'  out._over_limit = effective_hours > {MAX_HOURS} ? 1 : 0;\n'
        + '  out._four_week = use_four_week ? 1 : 0;\n'
        + '  out._formula = basis_prefix + hourly_wage.toLocaleString() + "원 × (" + applied_hours + "÷40×8) = " + Math.round(weekly_pay).toLocaleString() + "원";\n'
        + '  return out;\n'
        + _js_close()
    )


_BUILDERS = {
    ARCHETYPE_LOAN: _build_loan_amortization,
    ARCHETYPE_CONTRIB: _build_clamped_rate_contributions,
    ARCHETYPE_PRORATED: _build_hours_prorated_allowance,
}


def generate_js(archetype, params) -> str:
    """유형과 파라미터로 computeResult JS를 결정적으로 생성한다."""
    validate_params(archetype, params)
    return _BUILDERS[archetype](params)


# ── Registry → 유형·파라미터 (증명 대상 3개 계산기) ───────────────────────────
SLUG_ARCHETYPES = {
    "loan-repayment-calculator": ARCHETYPE_LOAN,
    "four-insurances": ARCHETYPE_CONTRIB,
    "weekly-holiday-allowance": ARCHETYPE_PRORATED,
}


def params_for_slug(slug):
    """(archetype, params) 또는 유형이 없으면 ArchetypeError를 낸다."""
    from .registry_loader import load_registry, rate_as_of

    archetype = SLUG_ARCHETYPES.get(slug)
    if archetype is None:
        raise ArchetypeError(f"no archetype for slug: {slug}")
    reg = load_registry().get(slug) or {}

    if archetype == ARCHETYPE_LOAN:
        return archetype, {
            **{f"{k}_field": k for k in _LOAN_NAMES},
            "legal_max_rate_pct": _J_MAX_RATE_PCT,
            "screen_max_months": 600,
            "screen_max_rate_pct": 100,
        }

    if archetype == ARCHETYPE_CONTRIB:
        ir = reg.get("insurance_rates") or {}
        ltc_pending_note = None
        for a in (reg.get("announced_not_applied") or []):
            if a.get("key") == "insurance_rates.ltc_rate" and a.get("announced_effective_from"):
                if rate_as_of() >= _date.fromisoformat(str(a["announced_effective_from"])):
                    ltc_rate = float(ir.get("ltc_rate", 0.1314))
                    ltc_pct = f"{ltc_rate * 100:g}"
                    ltc_pending_note = (
                        f"장기요양보험료율 인상안(건강보험료의 {float(a.get('announced_value', 0)) * 100:.2f}%)은 "
                        f"시행령 개정·공포 전이어서 현행 {ltc_pct}%로 계산했습니다. 시행령 공포 후 최신 기준을 확인하세요."
                    )
        return archetype, {
            "np_rate": float(ir.get("np_rate", 0.0475)),
            "np_min": int(ir.get("np_min", 410000)),
            "np_max": int(ir.get("np_max", 6590000)),
            "hi_rate": float(ir.get("hi_rate", 0.03595)),
            "ltc_rate": float(ir.get("ltc_rate", 0.1314)),
            "ei_rate": float(ir.get("ei_rate", 0.009)),
            "hi_min_total": ir.get("hi_min_premium", 20160),
            "hi_max_total": ir.get("hi_max_premium", 9183480),
            "hi_source": str(ir.get("hi_premium_source") or "보건복지부고시 제2025-222호(2026-01-01 시행)"),
            "reference_year": int(ir.get("reference_year", 2026)),
            "ltc_pending_note": ltc_pending_note,
        }

    rules = reg.get("compute_rules") or {}
    return archetype, {
        "min_hours": int(rules.get("min_weekly_hours", 15)),
        "min_hours_law": str(rules.get("min_weekly_hours_law") or "근로기준법 제18조제3항"),
        "min_wage": rules.get("min_wage"),
        "min_wage_year": str(rules.get("min_wage_year") or ""),
        "max_weekly_hours": int(rules.get("max_weekly_hours", 40)),
        "average_period_weeks": int(rules.get("average_period_weeks", 4)),
    }


def generate_for_slug(slug) -> str:
    archetype, params = params_for_slug(slug)
    return generate_js(archetype, params)
