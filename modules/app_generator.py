# -*- coding: utf-8 -*-
"""
modules/app_generator.py — 계산기 정적 앱(HTML/CSS/JS) 생성기 (SalaryMate)

calculators 메타데이터로 index.html / style.css / script.js 생성(GitHub Pages 배포용).
- UI: templates/calculators/calculator_v1.html (모든 계산기 동일 UI, 변수 치환)
- 입력폼: input_schema 기반 자동 생성 (calculator_v2.html의 _form_fields_v2)
- 노출 정책: site_mode_manager (광고/관련계산기/공유/리포트)
- 수식: formula_engine 정의를 클라이언트 JS로 변환

데이터 접근은 Repository 경유. 기존 호출 호환: generate_calculator(calc) (cfg 선택).
"""
import html as _html
import json
import logging
import re
from datetime import datetime
from pathlib import Path

import yaml

from .formula_engine import validate_formula

_log = logging.getLogger(__name__)
_DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"

_TPL = Path(__file__).resolve().parent.parent / "templates" / "calculators" / "calculator_v1.html"

# _LABELS 제거 (P2-2-C) — 모든 레이블은 registry v3 field_labels에서 공급됨.
_JS_FUNCS = {"min": "Math.min", "max": "Math.max", "round": "Math.round",
             "abs": "Math.abs", "int": "Math.trunc", "float": "Number"}

# Phase C: 입력폼 예시값 (placeholder). 법정수치가 아닌 일반 예시값은 그대로 둔다.
_PLACEHOLDERS = {
    "hourly_wage": "10320", "weekly_hours": "40",
    "daily_wage": "67000",  "unused_days": "5",
    "avg_monthly_wage": "3000000", "avg_daily_wage": "100000", "wages_3m": "9000000",
    "monthly_salary": "3000000", "monthly_wage": "3000000", "monthly_ordinary": "3000000",
    "age": "35", "employment_months": "24",
    "total_salary": "40000000", "family_count": "1", "paid_tax": "1000000",
    "insured_days": "365",
    "leave_months": "12", "spouse_months": "6",
    "four_week_hours": "160",
    # AP-7.4 C-8: 예시가 없어 "예) 0"으로 나오던 칸
    "used_days": "3", "missed_months": "1", "used_hours": "4", "unused_hours": "4",
    "height_cm": "170", "weight_kg": "65",
    "gross_income": "3000000",
    "jeonse_deposit": "300000000", "wolse_deposit": "50000000",
    "wolse_amount": "900000", "rate": "5",
    "own_money": "100000000", "loan_rate": "4", "savings_rate": "2.5",
    "amount": "12000", "principal": "200000000", "annual_rate": "4", "term_years": "30",
    "term_months": "6", "grace_months": "12", "monthly_rent": "900000",
    "deal_amount": "500000000", "car_price": "30000000", "standard_price": "7000000",
}

# STEP 28-20: placeholder 값 자체가 법정수치인 (slug, field) 쌍만 SSOT를 우선 조회한다.
# 여기 없는 필드는 위 _PLACEHOLDERS의 일반 예시값을 그대로 사용(변경 없음).
_PLACEHOLDER_SSOT_PATH = {
    ("weekly-holiday-allowance", "hourly_wage"): ("weekly-holiday-allowance", "compute_rules", "min_wage"),
}


def _ssot_placeholder(slug: str, field: str):
    """(slug, field)가 _PLACEHOLDER_SSOT_PATH에 등록된 경우 SSOT 값을 문자열로 반환.
    미등록이거나 SSOT에 값이 없으면 None(호출측이 기존 _PLACEHOLDERS로 폴백)."""
    path = _PLACEHOLDER_SSOT_PATH.get((slug, field))
    if not path:
        return None
    reg_slug, *keys = path
    node = _registry().get(reg_slug) or {}
    for k in keys:
        if not isinstance(node, dict):
            return None
        node = node.get(k)
    if isinstance(node, (int, float)) and not isinstance(node, bool):
        return str(int(node))
    return None

# STEP 16-Y/17-D: 계산기별 결과 안내(NOTICE) 문구. 공용 기본값("...근로계약...")이
# 노무/급여 외 분야(부동산·세금 등)에 부적절하고, 같은 노무/급여 분야에서도
# 계산기마다 실제 결과를 좌우하는 핵심 개념이 달라(퇴직금=평균임금,
# 연차수당=통상임금 등) 계산기별 최소 문구로 교체한다. 여기 없는 slug는
# 아래 fallback 문구를 그대로 사용해 다른 계산기에는 영향 없다.
_NOTICE_BY_SLUG: dict = {
    "real-estate-brokerage-fee": "본 계산 결과는 참고용이며, 실제 중개보수는 거래 유형·거래금액 및 관련 법령에서 정한 상한요율에 따라 달라질 수 있습니다.",
    "severance-pay": "본 계산 결과는 참고용이며, 실제 퇴직금은 평균임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "annual-leave-allowance": "본 계산 결과는 참고용이며, 실제 연차수당은 통상임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "weekly-holiday-allowance": "본 계산 결과는 참고용이며, 실제 주휴수당은 소정근로시간 및 관련 법령에 따라 달라질 수 있습니다.",
    "hourly-monthly-wage": "본 계산 결과는 참고용이며, 실제 임금과 최저임금 위반 여부는 근로계약과 임금 구성에 따라 달라질 수 있습니다.",
    "unemployment-benefit": "본 계산 결과는 참고용이며, 실제 수급액은 이직 사유·수급자격 판정 및 관련 법령에 따라 달라질 수 있습니다.",
    "four-insurances": "본 계산 결과는 참고용이며, 실제 공제액은 매년 고시되는 보험료율 및 관련 법령에 따라 달라질 수 있습니다.",
    "연말정산_환급액_계산기": "본 계산 결과는 참고용이며, 실제 환급액(또는 납부액)은 소득·공제 항목 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "육아휴직_급여_계산기": "본 계산 결과는 참고용이며, 실제 육아휴직 급여는 통상임금 및 관련 법령에 따라 달라질 수 있습니다.",
    "freelancer-tax-3p3": "본 계산 결과는 참고용이며, 실제 세액은 소득 규모 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "jeonse-vs-monthly": "본 계산 결과는 참고용이며, 실제 유불리는 전월세전환율 등 시장 조건에 따라 달라질 수 있습니다.",
    "annual-leave-remaining": "본 계산 결과는 참고용이며, 실제 연차일수는 출근율 및 관련 법령에 따라 달라질 수 있습니다.",
    # STEP 28-155: BMI는 급여/노무 계산기가 아니므로 위 fallback(근로계약·법령 문구)이
    # 부적절하다(STEP 28-153에서 확인) — 건강 계산기 전용 고지문으로 명시 등록한다.
    "bmi-calculator": "본 결과는 참고용이며, 정확한 건강 상태 진단 및 평가 전문 의료진과 상담하시기 바랍니다.",
    # 병역/군인 계산기 — 근로계약 fallback 방지
    "military-discharge-date": "본 계산 결과는 참고용이며, 정확한 정보는 병무청 또는 관련 기관에 확인하시기 바랍니다.",
    # 세금/정부혜택 도메인 계산기 — 근로계약 fallback 방지
    "자동차_취등록세_계산기": "본 계산 결과는 참고용이며, 실제 취득세는 차종·가격 및 관련 법령에서 정한 표준세율·감면에 따라 달라질 수 있습니다.",
    "연금저축_irp_세액공제_계산기": "본 계산 결과는 참고용이며, 실제 세액공제액은 납입액·소득 구간 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "irp-tax-credit-v2": "본 계산 결과는 참고용이며, 실제 세액공제액은 납입액·소득 구간 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    # 금융/대출 도메인 계산기 — 근로계약 fallback 방지
    "loan-repayment-calculator": "본 계산 결과는 참고용이며, 실제 상환 조건은 금융기관별 상품 약관 및 관련 법령에 따라 달라질 수 있습니다.",
}

# Phase C: 계산기별 관련 글 데이터 (정적, 계산기 지원용 블로그 Set)
_RELATED_POSTS = {
    "weekly-holiday-allowance": [
        {"tag": "노무", "title": "주휴수당 완벽 가이드 — 지급 조건부터 계산법까지",
         "desc": "주 15시간 이상 근무 시 주휴수당 발생 조건과 계산법을 상세히 설명합니다.",
         "href": "/blog/weekly-holiday-allowance-guide/"},
        {"tag": "노무", "title": "최저시급으로 주휴수당 계산하는 방법 (2026년)",
         "desc": "2026년 최저임금 기준 주휴수당 계산 예시와 실수령액을 정리합니다.",
         "href": "/blog/minimum-wage-weekly-holiday/"},
    ],
    "severance-pay": [
        {"tag": "퇴직", "title": "퇴직금 계산법 완벽 정리 — 평균임금 산정부터 지급까지",
         "desc": "근로자퇴직급여 보장법 제8조 기준 퇴직금 계산 방법을 상세히 설명합니다.",
         "href": "/blog/severance-pay-guide/"},
        {"tag": "퇴직", "title": "퇴직금 받고 실업급여 신청하는 방법 — 연계 절차",
         "desc": "퇴직금 수령 후 실업급여 신청까지 필요한 서류와 절차를 안내합니다.",
         "href": "/blog/severance-unemployment-benefit/"},
    ],
    "annual-leave-allowance": [
        {"tag": "연차", "title": "연차수당 계산법과 사용 촉진 제도 — 수당 면제 조건",
         "desc": "미사용 연차수당 계산과 사용촉진제도에 따른 수당 면제 조건을 설명합니다.",
         "href": "/blog/annual-leave-allowance-guide/"},
        {"tag": "연차", "title": "연차 25일 상한 제도 — 초과 연차의 법적 처리 방법",
         "desc": "법정 최대 연차 25일을 초과하는 경우 처리 방법과 수당 계산을 안내합니다.",
         "href": "/blog/annual-leave-limit-25days/"},
    ],
    "unemployment-benefit": [
        {"tag": "실업급여", "title": "실업급여 신청 조건과 절차 완벽 가이드",
         "desc": "고용보험법 제40조 기준 구직급여 수급 자격과 신청 방법을 안내합니다.",
         "href": "/blog/unemployment-benefit-guide/"},
        {"tag": "실업급여", "title": "자발적 퇴사 후 실업급여 받는 방법 — 예외 조건",
         "desc": "자발적 퇴사 시 실업급여 수급 가능한 예외 케이스와 필요 서류를 설명합니다.",
         "href": "/blog/voluntary-resign-unemployment-benefit/"},
    ],
    "four-insurances": [
        {"tag": "4대보험", "title": "4대보험 요율 완벽 정리 — 2025년 국민연금·건강·고용·산재",
         "desc": "2025년 기준 4대보험 각 요율과 근로자·사업주 부담 비율을 상세히 설명합니다.",
         "href": "/blog/four-insurance-rates-2025/"},
        {"tag": "4대보험", "title": "4대보험 가입 의무와 미가입 시 불이익 — 법적 안내",
         "desc": "4대보험 가입 의무와 미가입 시 사업주에게 부과되는 과태료를 안내합니다.",
         "href": "/blog/four-insurance-obligation/"},
    ],
    "연말정산_환급액_계산기": [
        {"tag": "연말정산", "title": "연말정산 환급액 최대화 전략 — 공제 항목 총정리",
         "desc": "소득세법 제137조 기준 연말정산에서 환급액을 최대화할 수 있는 공제 항목을 설명합니다.",
         "href": "/blog/yearend-tax-refund-maximize/"},
        {"tag": "연말정산", "title": "연말정산 간소화서비스 사용법과 서류 준비 체크리스트",
         "desc": "국세청 홈택스 연말정산 간소화서비스 활용법과 필요 서류 목록을 안내합니다.",
         "href": "/blog/yearend-tax-simplified-service/"},
    ],
    "육아휴직_급여_계산기": [
        {"tag": "육아휴직", "title": "6+6 부모 육아휴직 특례 — 신청 조건과 급여 계산",
         "desc": "2024년 시행된 6+6 부모 육아휴직 특례의 조건과 월별 급여 계산 방법을 안내합니다.",
         "href": "/blog/6plus6-parental-leave-guide/"},
        {"tag": "육아휴직", "title": "육아휴직 급여 신청 절차 — 서류부터 지급까지",
         "desc": "육아휴직 급여 신청에 필요한 서류, 신청 기한, 지급 일정을 단계별로 설명합니다.",
         "href": "/blog/parental-leave-benefit-apply/"},
    ],
    "loan-repayment-calculator": [
        {"tag": "금융", "title": "대출 상환 방식 비교 — 원리금균등 vs 원금균등",
         "desc": "원리금균등상환과 원금균등상환의 차이와 월 상환액 비교를 설명합니다.",
         "href": "/blog/loan-repayment-comparison/"},
        {"tag": "금융", "title": "자동차 구매 시 취득세 계산법 — 차종별 감면까지",
         "desc": "자동차 취득세 계산 방법과 경차·전기차 감면 혜택을 안내합니다.",
         "href": "/blog/car-acquisition-tax-guide/"},
    ],
}


def _pj(v, default):
    if isinstance(v, (dict, list)):
        return v
    try:
        return json.loads(v) if v else default
    except Exception:
        return default


def _label(k, labels=None):
    # registry field_labels 병합 결과 우선, 없으면 키 이름 변환 fallback
    if labels and k in labels and str(labels[k]).strip():
        return str(labels[k])
    return str(k).replace("_", " ")


def _effective_labels(calc: dict) -> dict:
    """registry v3 field_labels(primary) + DB labels(override) 병합.
    미매핑 키는 _label()에서 str(k).replace('_',' ')로 변환."""
    from .registry_loader import load_registry_v3
    slug = str(calc.get("slug", ""))
    reg_fl = (load_registry_v3().get(slug) or {}).get("field_labels") or {}
    db_labels = _pj(calc.get("labels"), {})
    extra_fl = {k: str(v.get("label")) for k, v in _extra_inputs(calc).items()
                if isinstance(v, dict) and v.get("label")}
    return {**extra_fl, **reg_fl, **db_labels}  # DB가 registry보다 우선


def _extra_inputs(calc: dict) -> dict:
    """D167: 레지스트리(master) extra_inputs — DB input_schema를 바꾸지 않고 해당 계산기에만
    덧붙이는 입력 필드. {key: {type, label}}. 정의가 없는 계산기는 {} (기존과 동일)."""
    ex = (_registry().get(str(calc.get("slug", ""))) or {}).get("extra_inputs") or {}
    return ex if isinstance(ex, dict) else {}


def _input_schema(calc: dict) -> dict:
    """DB input_schema + 레지스트리 extra_inputs(D167). DB에 같은 키가 있으면 DB가 우선."""
    ins = _pj(calc.get("input_schema"), {})
    ins = dict(ins) if isinstance(ins, dict) else {}
    for k, v in _extra_inputs(calc).items():
        if k not in ins:
            ins[k] = str((v or {}).get("type", "number")) if isinstance(v, dict) else str(v)
    return ins


def _ub_daily_max(p: dict, min_wage: int, where: str):
    """구간의 1일 상한액. wage_cap_permille(고용보험법 시행령 제68조제1항의 1,000분의 비율)이 있으면
    최저임금 × 8시간 × 비율 × 60%다. 원 단위로 떨어지지 않으면 소수를 그대로 돌려준다."""
    if p.get("wage_cap_permille") is None:
        return _require_positive_int(p.get("daily_max"), f"{where}.daily_max")
    if "daily_max" in p:
        raise ValueError(f"{where}: daily_max와 wage_cap_permille을 함께 쓸 수 없습니다")
    n = min_wage * 8 * _require_positive_int(p["wage_cap_permille"], f"{where}.wage_cap_permille") * 6
    return n // 10000 if n % 10000 == 0 else n / 10000


def _ub_cap_text(ub_reg: dict) -> str:
    """조건부 FAQ에 적을 1일 상한액. 이직 연도마다 다르면 연도를 함께 적는다."""
    if not ub_reg.get("benefit_periods"):       # 구간이 없으면 상한액만 필요하다
        cap = (ub_reg.get("benefit_amounts") or {}).get("daily_max")
        return f"{_require_positive_int(cap, 'unemployment-benefit benefit_amounts.daily_max'):,}원"
    active, _ = _ub_periods(ub_reg)
    if len({p["max"] for p in active}) == 1:
        return f"{active[-1]['max']:,}원"
    return ", ".join(f"{p['from'][:4]}년 이직자 {p['max']:,}원" for p in active)


def _ub_periods(ub_reg: dict):
    """D167: 실업급여 이직일 구간. 빌드 기준일(rate_as_of) 이후 구간은 제외해 미래 값이 빌드 산출물에
    들어가지 않게 한다. 반환: (활성 구간 [{from,max,min}] 오름차순, 제외된 가장 이른 구간 {from,max,min} 또는 None).
    benefit_periods가 없으면 benefit_amounts 단일 구간(from=None)으로 기존 동작을 유지한다."""
    from datetime import date as _date
    from .registry_loader import rate_as_of
    periods = ub_reg.get("benefit_periods")
    if not periods:
        ba = ub_reg.get("benefit_amounts")
        if not isinstance(ba, dict) or not ba:
            raise ValueError("unemployment-benefit: benefit_amounts가 레지스트리에 없습니다")
        mw = _require_positive_int(ba.get("min_wage_hourly"), "unemployment-benefit benefit_amounts.min_wage_hourly")
        return ([{"from": None,
                  "max": _require_positive_int(ba.get("daily_max"), "unemployment-benefit benefit_amounts.daily_max"),
                  "min": round(mw * 8 * 0.8)}], None)
    if not isinstance(periods, list):
        raise ValueError("unemployment-benefit: benefit_periods는 list여야 합니다")
    today = rate_as_of()
    active, pending = [], []
    for p in periods:
        start = _date.fromisoformat(str(p["separation_from"]))
        mw = _require_positive_int(p.get("min_wage_hourly"), f"benefit_periods[{start}].min_wage_hourly")
        mx = _ub_daily_max(p, mw, f"benefit_periods[{start}]")
        (active if start <= today else pending).append(
            {"from": start.isoformat(), "max": mx, "min": round(mw * 8 * 0.8)})
    if not active:
        raise ValueError(f"unemployment-benefit: 빌드 기준일 {today}에 유효한 benefit_periods 구간이 없습니다")
    active.sort(key=lambda x: x["from"])
    pending.sort(key=lambda x: x["from"])
    return active, (pending[0] if pending else None)


def _leave_allowance_js() -> str:
    """AP-9.1: 연차수당. 시간급 = 월 통상임금 ÷ 월 기준시간(근로기준법 시행령 제6조제2항제4호·제3항), 1일 금액 = 시간급 ×
    1일 소정근로시간. 주 40시간보다 짧으면 남은 시간으로 계산할 수 있다(시행령 별표 2 제4호). 소수 오차가 없도록
    시간과 일수는 1/100 단위, 1일 통상임금은 전(1/100원) 단위의 정수로 바꾸고 원 단위 반올림은 마지막에 한 번만 한다."""
    return (
        _js_open()
        + _js_read("monthly_ordinary")
        + _js_read("unused_days")
        + _js_read("daily_wage")
        + _js_read("unused_hours")
        + r"""  var weekly_hours = Number(inputs["weekly_hours"]) || 40;
  if (monthly_ordinary < 0 || daily_wage < 0 || unused_days < 0 || unused_hours < 0 || weekly_hours < 0) { return null; }
  if ((monthly_ordinary <= 0 && daily_wage <= 0) || (unused_days <= 0 && unused_hours <= 0)) { return null; }
  var out = {};
  out.notices = [];
  out["annual_leave_allowance"] = 0;
  out["daily_ordinary"] = 0;
  if (weekly_hours < 15) {
    out._hours_excluded = 1;
    out._formula = "주 " + weekly_hours + "시간 근무 — 15시간 미만으로 법정 연차 없음";
    return out;
  }
  var h100 = Math.round(Math.min(weekly_hours, 40) * 100);
  var month_hours = Math.round(h100 * 73 / 1400);
  // 남은 시간 × 50,000 = 일수 × 1일 시간 + 남은 시간
  var time = h100 * Math.round(unused_days * 100) + 500 * Math.round(unused_hours * 100);
  var jeon = Math.round(daily_wage * 100), daily, pay;
  if (jeon > 0) {
    daily = jeon / 100;
    pay = Math.round(jeon * time / (10000 * h100));
  } else {
    daily = Math.round(monthly_ordinary * h100 / (5 * month_hours)) / 100;
    pay = Math.round(monthly_ordinary * time / (50000 * month_hours));
  }
  out["annual_leave_allowance"] = pay;
  out["daily_ordinary"] = daily;
  out._month_hours = month_hours;
  out._day_hours = h100 / 500;
  out._total_hours = time / 50000;
  out._monthly_ignored = jeon > 0 && monthly_ordinary > 0 ? 1 : 0;
  out._hours_limit = weekly_hours > 40 ? 1 : 0;
  out._many_case = unused_days > 26 ? 1 : 0;
  out._by_daily = jeon > 0 ? 1 : 0;
  out.notices.push("연차수당은 취업규칙 등에서 정한 통상임금 또는 평균임금으로 지급합니다. 이 계산기는 통상임금으로 계산합니다(근로기준법 제60조).");
  out.notices.push("회사가 법에 정한 연차 사용 촉진 절차를 모두 지켰는데도 쓰지 않아 사라진 연차는 수당을 받지 못할 수 있습니다. 입사 1년 미만에 생긴 연차에는 별도의 촉진 절차가 적용됩니다(근로기준법 제61조).");
  out._formula = "1일 통상임금 " + daily.toLocaleString() + "원 기준 연차수당 " + pay.toLocaleString() + "원";
  return out;
"""
        + _js_close()
    )


def _leave_remaining_js() -> str:
    """AP-9.1: 연차 잔여일. 근로기준법 제60조제1항(1년간 80% 이상 출근 15일), 제2항(1년 미만이거나 80% 미만이면 1개월 개근마다 1일),
    제4항(3년 이상 2년마다 1일 가산, 25일 한도). 1개월이나 1년을 마친 다음 날 생긴다(대법원 2021다227100, 2022다245419).
    기간은 민법 제160조에 따라 세고, 주 40시간보다 짧으면 시간으로 바꾼다(시행령 별표 2 제4호나목, 1시간 미만은 올림)."""
    return (
        _js_open()
        + '  var start_date = inputs["start_date"] || "";\n'
        + '  var as_of = inputs["as_of"] || "";\n'
        + _js_read("used_days")
        + _js_read("missed_months")
        + _js_read("used_hours")
        + r"""  var low_attendance = Number(inputs["low_attendance"]) ? 1 : 0;
  var weekly_hours = Number(inputs["weekly_hours"]) || 40;
  var BASE_DAYS = 15, MAX_DAYS = 25, FIRST_YEAR_MAX = 11, ATTENDANCE_MIN = 0.8;
  if (!as_of) { as_of = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10); }
  function read(text) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) { return null; }
    var d = new Date(text + "T00:00:00Z");
    return isNaN(d) || d.toISOString().slice(0, 10) !== text ? null : d;
  }
  function iso(d) { return d.toISOString().slice(0, 10); }
  var s = read(start_date), t = read(as_of);
  if (!s || !t || t < s) { return null; }
  if (used_days < 0 || used_hours < 0 || weekly_hours < 0 || missed_months < 0 || missed_months > 12 || missed_months !== Math.floor(missed_months)) { return null; }
  // n개월을 마친 다음 날. 같은 날짜가 없는 달은 말일에 기간이 끝나므로 다음 달 1일이다
  function after(n) {
    var y = s.getUTCFullYear(), m = s.getUTCMonth() + n, last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
    return s.getUTCDate() <= last ? new Date(Date.UTC(y, m, s.getUTCDate())) : new Date(Date.UTC(y, m + 1, 1));
  }
  function yearly(n) { return Math.min(MAX_DAYS, BASE_DAYS + Math.floor((n - 1) / 2)); }
  var months = (t.getUTCFullYear() - s.getUTCFullYear()) * 12 + t.getUTCMonth() - s.getUTCMonth();
  while (after(months) > t) { months -= 1; }
  var years = Math.floor(months / 12);
  var out = {};
  out.notices = [];
  out["total_days"] = 0;
  out["remaining_days"] = 0;
  out["total_hours"] = 0;
  out["remaining_hours"] = 0;
  out["next_days"] = 0;
  out._as_of = as_of;
  out._min_rate = ATTENDANCE_MIN;
  out._service_text = (years ? years + "년 " : "") + (months % 12) + "개월";
  if (weekly_hours < 15) {
    out._hours_excluded = 1;
  } else if (weekly_hours < 40 && used_days > 0) {
    out._days_excluded = 1;
  } else if (low_attendance && years === 1) {
    out._first_low_excluded = 1;
  } else if (low_attendance && years > 1 && missed_months === 0) {
    out._missed_excluded = 1;
  }
  if (out._hours_excluded || out._days_excluded || out._first_low_excluded || out._missed_excluded) {
    out._formula = out._service_text + " 근속 — 입력한 조건으로는 계산하지 않음";
    return out;
  }
  var total, next, next_days;
  if (years === 0) {
    var full = Math.min(months, FIRST_YEAR_MAX);
    total = Math.max(0, full - missed_months);
    next = after(full < FIRST_YEAR_MAX ? full + 1 : 12);
    next_days = full < FIRST_YEAR_MAX ? 1 : BASE_DAYS;
    out._full_months = full;
  } else {
    total = low_attendance ? 12 - missed_months : yearly(years);
    next = after(12 * (years + 1));
    next_days = yearly(years + 1);
  }
  // 시간은 1/100시간 단위의 정수로 센다
  var h100 = Math.round(Math.min(weekly_hours, 40) * 100), part = h100 < 4000;
  var total_hours = Math.ceil(total * h100 / 500);
  var left100 = total_hours * 100 - Math.round(used_days * 800) - Math.round(used_hours * 100);
  out["total_days"] = total;
  out["remaining_days"] = left100 / 800;
  out["total_hours"] = total_hours;
  out["remaining_hours"] = left100 / 100;
  out["next_days"] = next_days;
  function words(v100) { return part ? (v100 / 100).toLocaleString() + "시간" : (v100 / 800).toLocaleString() + "일"; }
  out._left_text = words(Math.abs(left100));
  out._total_text = words(total_hours * 100);
  out._used_text = words(Math.round(used_days * 800) + Math.round(used_hours * 100));
  out._next_text = words(Math.ceil(next_days * h100 / 500) * 100);
  out._period_from = iso(years ? after(12 * years) : s);
  out._period_to = iso(new Date(after(12 * (years + 1)) - 24 * 3600 * 1000));
  out._next_date = iso(next);
  out._first_year = years === 0 ? 1 : 0;
  out._second_year = years === 1 ? 1 : 0;
  out._extra_days = years > 0 && !low_attendance ? total - BASE_DAYS : 0;
  out._base_days = BASE_DAYS;
  out._yearly = years > 0 && !low_attendance ? 1 : 0;
  out._low_case = years > 1 && low_attendance ? 1 : 0;
  out._low_ignored = years === 0 && low_attendance ? 1 : 0;
  out._missed_ignored = years > 0 && !low_attendance && missed_months > 0 ? 1 : 0;
  out._days_limit = out._yearly && total === MAX_DAYS ? 1 : 0;
  out._over_case = left100 < 0 ? 1 : 0;
  out._part_time = part ? 1 : 0;
  out.notices.push("입사일을 기준으로 계산했습니다. 회사가 1월 1일 같은 날을 기준으로 연차를 주면 생기는 날과 일수가 다를 수 있습니다.");
  out._formula = out._service_text + " 근속 — 생긴 연차 " + out._total_text + ", 사용 " + out._used_text;
  return out;
"""
        + _js_close()
    )


def _military_js(rules) -> str:
    """AP-9.1: 군인 전역일. 병역법 제18조·제30조의 기간을 제19조·제42조에 따라 줄인 복무기간(사회복무요원 소집업무 규정 별표 5)과
    민법 제160조(같은 날이 있으면 그 전날, 없으면 말일)로 센다. 기간과 시작일은 Registry의 service_rules에서 읽는다."""
    try:
        rows = {}
        for code, r in rules["branches"].items():
            row = {"name": r["name"], "months": r["months"], "from": r["from"], "social": bool(r.get("social"))}
            if type(row["months"]) is not int or row["months"] <= 0 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(row["from"])):
                raise ValueError("값의 형식이 다름")
            rows[int(code)] = row
        if sorted(rows) != [1, 2, 3, 4, 5]:
            raise ValueError("복무 구분이 다름")
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise ValueError(f"군인 전역일의 복무기간을 Registry에서 읽지 못했습니다: {e}") from e
    return (
        _js_open()
        + '  var enlistment_date = inputs["enlistment_date"] || "";\n'
        + '  var reference_date = inputs["reference_date"] || "";\n'
        + '  var branch = Number(inputs["branch"]) || 1;\n'
        + _js_read("extra_days")
        + "  var BRANCHES = " + json.dumps(rows, ensure_ascii=False) + ";\n"
        + r"""  var DAY = 86400000, rule = BRANCHES[branch];
  if (!reference_date) { reference_date = new Date(Date.now() + 9 * 3600 * 1000).toISOString().slice(0, 10); }
  function read(text) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) { return null; }
    var d = new Date(text + "T00:00:00Z");
    return isNaN(d) || d.toISOString().slice(0, 10) !== text ? null : d;
  }
  function iso(d) { return d.toISOString().slice(0, 10); }
  var s = read(enlistment_date), t = read(reference_date);
  if (!rule || !s || !t) { return null; }
  if (!(extra_days >= 0 && extra_days <= 3650) || extra_days !== Math.floor(extra_days)) { return null; }
  var out = {};
  out.notices = [];
  out._branch = rule.name;
  out._months = rule.months;
  out._since = rule.from;
  out._start_name = rule.social ? "소집일" : "입영일";
  out._end_name = rule.social ? "소집해제일" : "전역일";
  out._end_word = rule.social ? "소집해제" : "전역";
  out._reference = iso(t);
  if (enlistment_date < rule.from) {
    out["remaining_days"] = 0;
    out["discharge_date"] = "";
    out["total_days"] = 0;
    out["progress_pct"] = 0;
    out._too_early_excluded = 1;
    out._formula = rule.name + " " + rule.from + " 전 시작 — 입력한 날짜로는 계산하지 않음";
    return out;
  }
  // 민법 제160조: 마지막 달에 같은 날이 있으면 그 전날, 없으면 그 달 말일에 끝난다
  var y = s.getUTCFullYear(), m = s.getUTCMonth() + rule.months, last = new Date(Date.UTC(y, m + 1, 0)).getUTCDate();
  var same = s.getUTCDate() <= last;
  var base = new Date(same ? Date.UTC(y, m, s.getUTCDate()) - DAY : Date.UTC(y, m, last));
  var end = new Date(base.getTime() + extra_days * DAY);
  var total = Math.round((end - s) / DAY) + 1, left = Math.round((end - t) / DAY);
  var served = Math.min(Math.max(0, Math.round((t - s) / DAY)), total);
  var pct = left <= 0 ? 100 : Math.min(99, Math.round(served / total * 100));
  out["remaining_days"] = left;
  out["discharge_date"] = iso(end);
  out["total_days"] = total;
  out["progress_pct"] = pct;
  out._base_end = iso(base);
  out._same_day = same ? 1 : 0;
  out._served = served;
  out._before_case = t < s ? 1 : 0;
  out._days_to_start = Math.max(0, Math.round((s - t) / DAY));
  out._ended_case = left < 0 ? 1 : 0;
  out._has_extra = extra_days > 0 ? 1 : 0;
  out._capped_limit = left > 0 && Math.round(served / total * 100) > 99 ? 1 : 0;
  out._left_text = left > 0 ? left.toLocaleString() + "일 남았습니다" : left === 0 ? "오늘입니다" : "이미 " + (-left).toLocaleString() + "일 지났습니다";
  out._formula = rule.name + " " + rule.months + "개월 — " + enlistment_date + "부터 " + iso(end) + "까지 " + total + "일";
  return out;
"""
        + _js_close()
    )


def _wage_convert_js(entry: dict) -> str:
    """AP-4.1: 시급과 월급을 서로 바꾸고 최저임금과 비교한다. 최저임금법 제5조·제6조, 시행령 제3조·제5조·제5조의2.
    최저임금과 15시간·40시간 기준은 주휴수당에 등록한 값을 함께 쓴다(Registry의 shared_values).
    1주 시간은 0.01시간 단위의 정수로 바꾸어 계산해 소수 오차가 결과를 바꾸지 않게 한다."""
    shared = entry.get("minimum_wage") or {}
    min_wage = _require_positive_int(shared.get("min_wage"), "시급 월급의 최저임금(min_wage)")
    year = _require_positive_int(shared.get("min_wage_year"), "시급 월급의 최저임금 적용 연도(min_wage_year)")
    low = _require_positive_int(shared.get("min_weekly_hours"), "시급 월급의 주휴 기준시간(min_weekly_hours)")
    high = _require_positive_int(shared.get("max_weekly_hours"), "시급 월급의 1주 한도(max_weekly_hours)")
    cut = _require_positive_int((entry.get("wage_rules") or {}).get("probation_cut_percent"), "수습 감액 비율(probation_cut_percent)")
    if cut >= 100 or min_wage * (100 - cut) % 100:
        raise ValueError("수습 감액을 적용한 최저임금이 원 단위로 떨어지지 않습니다")
    return (
        _js_open()
        + _js_read("direction")
        + _js_read("amount")
        + _js_read("weekly_hours")
        + _js_read("probation")
        + f"  var MIN_WAGE = {min_wage}, PROBATION_WAGE = {min_wage * (100 - cut) // 100}, YEAR = {year}, HOLIDAY_FROM = {low}, MAX_HOURS = {high};\n"
        + r"""  if ([1, 2].indexOf(direction) < 0 || [0, 1].indexOf(probation) < 0) { return null; }
  if (!Number.isInteger(amount) || amount < 1 || amount > 1000000000) { return null; }
  var h100 = Math.round(weekly_hours * 100);
  if (!Number.isFinite(weekly_hours) || Math.abs(weekly_hours * 100 - h100) > 1e-6 || h100 < 100 || h100 > 16800) { return null; }
  var out = {};
  out.notices = [];
  out._year = String(YEAR);
  out._hours = h100 / 100;
  out._max_hours = MAX_HOURS;
  if (h100 > MAX_HOURS * 100) {
    out["monthly_wage"] = 0;
    out["hourly_wage"] = 0;
    out["month_hours"] = 0;
    out["min_monthly"] = 0;
    out["gap_hourly"] = 0;
    out["gap_monthly"] = 0;
    out._hours_excluded = 1;
    out._formula = "1주 소정근로시간이 " + MAX_HOURS + "시간을 넘어 계산하지 않음";
    return out;
  }
  // 한 달 시간 = (1주 시간 + 주휴시간) × 365 ÷ 7 ÷ 12. 주휴시간은 1주 시간 ÷ 5이므로 h100 × 73 ÷ 1400, 주휴가 없으면 h100 × 73 ÷ 1680
  var paid = h100 >= HOLIDAY_FROM * 100;
  var top = h100 * 73, bottom = paid ? 1400 : 1680;
  var hours = Math.floor((2 * top + bottom) / (2 * bottom));
  var floor_wage = probation ? PROBATION_WAGE : MIN_WAGE;
  var monthly = direction === 1 ? amount * hours : amount;
  var hourly = direction === 1 ? amount : Math.floor(amount / hours);
  var need = floor_wage * hours;
  var below = monthly < need;
  out["monthly_wage"] = monthly;
  out["hourly_wage"] = hourly;
  out["month_hours"] = hours;
  out["min_monthly"] = need;
  out["gap_hourly"] = Math.max(0, floor_wage - hourly);
  out["gap_monthly"] = Math.max(0, need - monthly);
  out._to_monthly = direction === 1 ? 1 : 0;
  out._main_name = direction === 1 ? "월급" : "시급";
  out._main_won = direction === 1 ? monthly : hourly;
  out._min_hourly = floor_wage;
  out._base_min = MIN_WAGE;
  out._holiday_hours = paid ? h100 / 500 : 0;
  out._week_hours = paid ? h100 * 6 / 500 : h100 / 100;
  out._exact_hours = Math.round(top / bottom * 100) / 100;
  out._below_case = below ? 1 : 0;
  out._ok = below ? 0 : 1;
  out._probation_case = probation;
  out._short_case = paid ? 0 : 1;
  // 주 40시간은 고시의 209시간으로 정해져 있다. 나머지는 반올림하느냐에 따라 판단이 갈리면 알린다
  out._edge_case = direction === 2 && h100 !== MAX_HOURS * 100 && (amount * bottom < floor_wage * top) !== below ? 1 : 0;
  // 시간을 내려서 반올림하면 월급이 조금 적게 나온다. 반올림하지 않은 금액을 함께 알린다
  out._exact_monthly = Math.ceil(hourly * top / bottom);
  out._round_down_case = direction === 1 && h100 !== MAX_HOURS * 100 && out._exact_monthly > monthly && !below ? 1 : 0;
  out._formula = direction === 1
    ? amount.toLocaleString() + "원 × " + hours + "시간 = " + monthly.toLocaleString() + "원"
    : amount.toLocaleString() + "원 ÷ " + hours + "시간 → " + hourly.toLocaleString() + "원";
  // 시급이 최저임금의 10배를 넘거나 10분의 1보다 적으면 방향이나 금액을 잘못 넣었을 가능성이 크다(화면 안내 기준이며 법정 값이 아님)
  out._direction_check = hourly > MIN_WAGE * 10 || hourly * 10 < MIN_WAGE ? 1 : 0;
  // 방향이 의심스럽거나 판단이 갈리는 금액이면 최저임금보다 적다, 적지 않다고 잘라 말하지 않는다
  out._clear_ok = out._ok && !out._edge_case && !out._direction_check ? 1 : 0;
  out._clear_below = below && !out._edge_case && !out._direction_check ? 1 : 0;
  return out;
"""
        + _js_close()
    )


def _bmi_js(rules) -> str:
    """AP-9.1: BMI. 판정은 반올림하기 전 값으로 한다. 기준은 대한비만학회 2022 진료지침이며 Registry의 bmi_rules에서 읽는다.
    키는 0.01cm, 몸무게는 1g 단위의 정수로 바꾸어 비교해 소수 오차가 판정을 바꾸지 않게 한다."""
    try:
        grades, waist = rules["grades"], rules["waist"]
        cuts, names = [g["below"] for g in grades[:-1]], [g["name"] for g in grades]
        data = {"cuts": cuts, "names": names, "waist": {"1": waist["male"], "2": waist["female"]}}
        if (len(cuts) != 5 or "below" in grades[-1] or cuts != sorted(set(cuts)) or not all(names)
                or any(isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 for v in cuts + list(data["waist"].values()))):
            raise ValueError("값의 형식이 다름")
    except (KeyError, TypeError, ValueError, IndexError) as e:
        raise ValueError(f"BMI 판정 기준을 Registry에서 읽지 못했습니다: {e}") from e
    return (
        _js_open()
        + _js_read("height_cm")
        + _js_read("weight_kg")
        + _js_read("waist_cm")
        + '  var sex = Number(inputs["sex"]) || 0;\n'
        + "  var RULES = " + json.dumps(data, ensure_ascii=False) + ";\n"
        + r"""  if (!Number.isFinite(height_cm) || !Number.isFinite(weight_kg) || !Number.isFinite(waist_cm)) { return null; }
  if (height_cm < 50 || height_cm > 300 || weight_kg <= 0 || weight_kg > 700 || waist_cm < 0 || waist_cm > 400) { return null; }
  if ([0, 1, 2].indexOf(sex) < 0) { return null; }
  var h = Math.round(height_cm * 100), g = Math.round(weight_kg * 1000), area = h * h;
  // BMI = g × 100000 ÷ area. 나누지 않고 곱한 값끼리 견준다
  function reaches(cut) { return g * 100000 >= cut * area; }
  var step = RULES.cuts.filter(reaches).length;
  var bmi = Math.round(g * 10000000 / area) / 100;
  // 0.1kg(100g) 단위로 정상체중인 가장 작은 값과 가장 큰 값
  var low = Math.ceil(RULES.cuts[0] * area / 10000000), high = Math.ceil(RULES.cuts[1] * area / 10000000) - 1;
  var gap = step === 0 ? g - low * 100 : step > 1 ? g - high * 100 : 0;
  var near = RULES.cuts.filter(function (c) { return !reaches(c) && bmi >= c; })[0];
  var out = {};
  out.notices = [];
  out["bmi"] = bmi;
  out["grade"] = RULES.names[step];
  out["normal_min_kg"] = low / 10;
  out["normal_max_kg"] = high / 10;
  out["to_normal_kg"] = gap / 1000;
  var limit = RULES.waist[sex];
  out["waist_result"] = !waist_cm || !limit ? "확인 안 함" : waist_cm >= limit ? "복부비만" : "복부비만 아님";
  out._meters = h / 10000;
  out._under_case = step === 0 ? 1 : 0;
  out._normal = step === 1 ? 1 : 0;
  out._over_case = step > 1 ? 1 : 0;
  out._normal_min = RULES.cuts[0];
  out._normal_below = RULES.cuts[1];
  out._near_case = near ? 1 : 0;
  out._near_cut = near || 0;
  out._waist_cut = limit || 0;
  out._waist_text = waist_cm ? waist_cm + "cm" : "입력 안 함";
  out._waist_over = waist_cm && limit && waist_cm >= limit ? 1 : 0;
  out._waist_checked = waist_cm && limit ? 1 : 0;
  out._sex_missing_case = waist_cm && !limit ? 1 : 0;
  out._formula = weight_kg + " ÷ (" + out._meters + " × " + out._meters + ") = " + bmi + " → " + out["grade"];
  return out;
"""
        + _js_close()
    )


def _parental_js(plb) -> str:
    """AP-9.1: 육아휴직 급여 전체 기간. 고용보험법 시행령 제95조(일반), 제95조의3제1항(부모가 공통으로 쓴 개월 수까지 높은 상한),
    제3항(한부모 1~3개월 상한). 12개월을 넘으면 남녀고용평등법 제19조제2항의 추가 요건이 있어야 한다.
    금액은 기준 데이터(parental_leave_benefit)에서 읽는다. 빠진 값이 있으면 만들지 않는다."""
    try:
        gen, sp = plb["general"], plb["special_6plus6"]
        rules = {
            "tiers": [[t["max_month"], round(t["rate"] * 100), t["ceiling"]] for t in gen["tiers"]],
            "floor": gen["floor"], "both": sp["monthly_ceilings"], "both_rate": round(sp["rate"] * 100),
            "single": plb["single_parent"]["first_tier_ceiling"],
            "base_months": plb["base_months"], "max_months": plb["max_months"],
            "extra_each": plb["extra_each_parent_months"], "insured": plb["min_insured_days"],
            "age": plb["special_child_age_limit_months"],
        }
        flat = [v for k, v in rules.items() if k not in ("tiers", "both")] + rules["both"] + [t[2] for t in rules["tiers"]]
        if len(rules["tiers"]) != 3 or any(type(v) is not int or v <= 0 for v in flat):
            raise ValueError("값의 형식이 다름")
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"육아휴직 급여 기준을 기준 데이터에서 읽지 못했습니다: {e}") from e
    return (
        _js_open()
        + _js_read("monthly_wage")
        + _js_read("leave_months")
        + _js_read("spouse_months")
        + '  var situation = Number(inputs["situation"]) || 1;\n'
        + '  var child_over = Number(inputs["child_over"]) ? 1 : 0;\n'
        + '  var disabled_child = Number(inputs["disabled_child"]) ? 1 : 0;\n'
        + '  var short_insured = Number(inputs["short_insured"]) ? 1 : 0;\n'
        + f'  var RULES = {json.dumps(rules)};\n'
        + r"""  function whole(v, max) { return v >= 0 && v <= max && v === Math.floor(v); }
  if (!(monthly_wage > 0) || !(leave_months > 0) || !whole(leave_months, RULES.max_months) || !whole(spouse_months, RULES.max_months)) { return null; }
  if (situation !== 1 && situation !== 2 && situation !== 3) { return null; }
  var out = {};
  out.notices = [];
  out["total_benefit"] = 0;
  out["early_benefit"] = 0;
  out["middle_benefit"] = 0;
  out["late_benefit"] = 0;
  out._base_months = RULES.base_months;
  out._insured_days = RULES.insured;
  out._age_months = RULES.age;
  out._extra_each = RULES.extra_each;
  var more_ok = situation === 3 || disabled_child || (situation === 2 && spouse_months >= RULES.extra_each);
  if (short_insured) { out._insured_excluded = 1; }
  else if (leave_months > RULES.base_months && !more_ok) { out._months_excluded = 1; }
  if (out._insured_excluded || out._months_excluded) {
    out._formula = "입력한 조건으로는 계산하지 않음";
    return out;
  }
  // 부모 특례는 두 사람이 공통으로 쓴 개월 수까지다
  var both = situation === 2 && !child_over;
  var common = both ? Math.min(RULES.both.length, leave_months, spouse_months) : 0;
  function month(n, limit, single) {
    var tier = n <= RULES.tiers[0][0] ? RULES.tiers[0] : n <= RULES.tiers[1][0] ? RULES.tiers[1] : RULES.tiers[2];
    var rate = tier[1], cap = tier[2];
    if (n <= limit) { rate = RULES.both_rate; cap = RULES.both[n - 1]; }
    else if (single && tier === RULES.tiers[0]) { cap = RULES.single; }
    var raw = Math.floor(monthly_wage * rate / 100);
    return { pay: Math.min(Math.max(raw, RULES.floor), cap), capped: raw > cap, floored: raw < RULES.floor };
  }
  var total = 0, plain = 0, capped = 0, floored = 0, pays = [], sums = [0, 0, 0], words = ["", "", ""];
  for (var n = 1; n <= leave_months; n++) {
    var m = month(n, common, situation === 3), part = n <= RULES.tiers[0][0] ? 0 : n <= RULES.tiers[1][0] ? 1 : 2;
    total += m.pay;
    plain += month(n, 0, false).pay;
    sums[part] += m.pay;
    pays.push(m.pay);
    if (m.capped) { capped += 1; }
    if (m.floored) { floored += 1; }
  }
  // 같은 금액이 이어지는 달은 묶어 "1~3개월째 매달 2,500,000원"으로 적는다
  for (var a = 0; a < pays.length;) {
    var p = a < RULES.tiers[0][0] ? 0 : a < RULES.tiers[1][0] ? 1 : 2, end = p < 2 ? RULES.tiers[p][0] : pays.length, b = a;
    while (b + 1 < Math.min(end, pays.length) && pays[b + 1] === pays[a]) { b += 1; }
    words[p] += (words[p] ? ", " : "") + (a === b ? (a + 1) + "개월째 " : (a + 1) + "~" + (b + 1) + "개월째 매달 ") + pays[a].toLocaleString("ko-KR") + "원";
    a = b + 1;
  }
  out["total_benefit"] = total;
  out["early_benefit"] = sums[0];
  out["middle_benefit"] = sums[1];
  out["late_benefit"] = sums[2];
  out._monthly = pays;
  out._early_text = words[0];
  out._middle_text = words[1];
  out._late_text = words[2];
  out._months_text = words.filter(function (x) { return x; }).join(", ");
  out._early_rate = RULES.tiers[0][1] / 100;
  out._middle_rate = RULES.tiers[1][1] / 100;
  out._late_rate = RULES.tiers[2][1] / 100;
  out._common = common;
  out._extra = total - plain;
  out._both_case = common > 0 ? 1 : 0;
  out._both_more = common > 0 && total > plain ? 1 : 0;
  out._both_same = common > 0 && total === plain ? 1 : 0;
  out._both_part = common > 0 && common < Math.min(leave_months, RULES.both.length) ? 1 : 0;
  out._single_case = situation === 3 ? 1 : 0;
  out._age_case = situation === 2 && child_over ? 1 : 0;
  out._spouse_case = both && spouse_months === 0 ? 1 : 0;
  out._spouse_ignored = situation !== 2 && spouse_months > 0 ? 1 : 0;
  out._age_ignored = situation !== 2 && child_over ? 1 : 0;
  out._cap_limit = capped > 0 ? 1 : 0;
  out._cap_months = capped;
  out._floor_limit = floored > 0 ? 1 : 0;
  out._floor_months = floored;
  out._floor = RULES.floor;
  if (common > 0) {
    out.notices.push("먼저 휴직한 사람은 일반 급여를 받고, 배우자가 휴직한 개월 수가 확인되면 높은 상한과의 차액을 나중에 받습니다.");
  }
  out.notices.push("한 달을 채우지 못한 기간은 휴직한 날수에 비례해 줄어듭니다. 이 계산기는 꽉 찬 달만 계산합니다(고용보험법 시행령 제95조).");
  out.notices.push("휴직 중에 회사에서 돈을 받거나 다른 일을 하면 급여가 줄거나 나오지 않을 수 있습니다(고용보험법 제73조).");
  out._formula = leave_months + "개월 육아휴직 급여 합계 " + total.toLocaleString("ko-KR") + "원";
  return out;
"""
        + _js_close()
    )


def _car_tax_js(rules) -> str:
    """AP-9.1: 자동차 취득세. 지방세법 제10조의5·제12조·제17조, 지방세특례제한법 제22조의2(다자녀)·제66조(전기·수소)·제67조(경차)·
    제177조의2(면제라도 200만원을 넘으면 85%)·제180조(여러 감면은 큰 것 하나). 등록세는 2011년에 취득세로 합쳐졌다.
    car_type: 1=승용(6인승 이하) 2=경차 3=영업용 4=승합 5=이륜(125cc 이하 또는 12kW 이하) 6=화물·특수 7=영업용 화물·특수
    8=경형 승합·화물 9=이륜(더 큰 것) 10=승용(7~10인승). 세율과 한도는 Registry의 acquisition_tax_rules에서 읽는다.
    소수 오차가 없도록 세액은 1/20,000원 단위의 정수로 센다."""
    from .registry_loader import rate_as_of
    asof = rate_as_of().isoformat()
    try:
        electric = next((x for x in rules["electric"] if asof <= str(x["until"])), None)
        last = rules["electric"][-1]
        data = {
            "free_price": rules["free_price"], "full_limit": rules["full_limit"],
            "full_percent": round(rules["full_rate"] * 100),
            "rates": {str(k): round(v * 100) for k, v in rules["rates"].items()},
            "electric": {"active": electric is not None, "cap": (electric or last)["cap"],
                         "ends": str(last["until"]), "label": "전기차"},
            "children_half": round(rules["children"]["two_rate"] * 100),
        }
        for key, label in (("light", "경차"), ("light_commercial", "경형 승합·화물차"), ("hydrogen", "수소차"),
                           ("hydrogen_truck", "수소 화물·특수차"), ("children", "다자녀")):
            r = rules[key]
            data[key] = {"active": asof <= str(r["until"]), "ends": str(r["until"]), "label": label,
                         "cap": r.get("cap"), "percent": round(r["rate"] * 100) if r.get("rate") else None}
        data["children"]["cap2"] = rules["children"]["two_cap"]
        if set(data["rates"]) != {str(n) for n in range(1, 11)}:
            raise ValueError("차종 세율이 빠짐")
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise ValueError(f"자동차 취득세 기준을 Registry에서 읽지 못했습니다: {e}") from e
    year = asof[:4]
    return (
        _js_open()
        + _js_read("car_price")
        + _js_read("standard_price")
        + '  var car_type = Number(inputs["car_type"]) || 0;\n'
        + '  var eco_type = Number(inputs["eco_type"]) || 0;\n'
        + '  var vat_type = Number(inputs["vat_type"]) || 1;\n'
        + '  var children = Number(inputs["children"]) || 0;\n'
        + f'  var RULES = {json.dumps(data, ensure_ascii=False)};\n'
        + f'  var YEAR = "{year}";\n'
        + r"""  if (!Number.isFinite(car_price) || car_price <= 0 || !Number.isFinite(standard_price) || standard_price < 0) { return null; }
  if (!RULES.rates.hasOwnProperty(car_type) || [0, 1, 2].indexOf(eco_type) < 0 || [1, 2].indexOf(vat_type) < 0 || [0, 2, 3].indexOf(children) < 0) { return null; }
  var price = vat_type === 1 ? Math.floor(Math.round(car_price * 100) / 110) : Math.floor(car_price);
  var base = Math.max(price, Math.floor(standard_price));
  var rate = RULES.rates[car_type];
  var out = {};
  out.notices = [];
  out["acquisition_tax"] = 0;
  out["tax_base"] = base;
  out["standard_acquisition_tax"] = 0;
  out["exemption_amount"] = 0;
  out._price = price;
  out._year = YEAR;
  out._vat_case = vat_type === 1 && base === price ? 1 : 0;
  out._standard_case = standard_price > price ? 1 : 0;
  out._free_price = RULES.free_price;
  out._cut = 10;
  if (base <= RULES.free_price) {
    out._free_case = 1;
    out._formula = base.toLocaleString("ko-KR") + "원 — 취득세를 내지 않는 금액";
    return out;
  }
  out._rate = rate / 100;
  var UNIT = 20000, tax = base * rate * 200;          // 1/20,000원 단위
  function full() { return tax <= RULES.full_limit * UNIT ? tax : tax / 100 * RULES.full_percent; }
  function upTo(cap) { return Math.min(tax, cap * UNIT); }
  var moto = car_type === 5 || car_type === 9, business = car_type === 3 || car_type === 7;
  var found = [];
  function add(rule, amount, text) {
    if (rule.active) { found.push({ amount: amount, text: text || rule.label }); }
    else { out.notices.push(rule.label + " 취득세 감면은 " + rule.ends + "에 끝났습니다."); }
  }
  if (car_type === 2) { add(RULES.light, upTo(RULES.light.cap)); }
  if (car_type === 8) { add(RULES.light_commercial, full()); }
  if (eco_type > 0 && moto) { out._eco_ignored = 1; }
  else if (eco_type === 1) { add(RULES.electric, upTo(RULES.electric.cap)); }
  else if (eco_type === 2 && (car_type === 6 || car_type === 7)) { add(RULES.hydrogen_truck, tax / 100 * RULES.hydrogen_truck.percent); }
  else if (eco_type === 2) { add(RULES.hydrogen, upTo(RULES.hydrogen.cap)); }
  if (children > 0 && business) { out._children_ignored = 1; }
  else if (children > 0) {
    var capped = car_type === 1 || car_type === 2, half = tax / 100 * RULES.children_half;
    add(RULES.children, children === 3 ? (capped ? upTo(RULES.children.cap) : full())
      : capped ? Math.min(half, RULES.children.cap2 * UNIT) : half, children === 3 ? "자녀 3명 이상" : "자녀 2명");
  }
  var best = null;
  found.forEach(function (x) { if (!best || x.amount > best.amount) { best = x; } });
  var cut = best ? best.amount : 0;
  out["standard_acquisition_tax"] = Math.floor(tax / UNIT);
  out["exemption_amount"] = Math.floor(cut / UNIT);
  out["acquisition_tax"] = Math.floor((tax - cut) / (UNIT * 10)) * 10;
  out._exempt_text = best ? best.text : "";
  out._exempt_case = best ? 1 : 0;
  out._none_case = best ? 0 : 1;
  out._overlap_case = found.length > 1 ? 1 : 0;
  out._part_limit = best && (car_type === 8 || children === 3) && cut === tax / 100 * RULES.full_percent ? 1 : 0;
  out._full_base = RULES.full_limit;
  out._full_rate = RULES.full_percent / 100;
  out._keep_car = best && best.text.indexOf("자녀") === 0 ? 1 : 0;
  if (eco_type === 1 && !moto && RULES.electric.active) {
    out.notices.push("전기차 감면 한도는 취득일이 2027년이면 90만원, 2028~2029년이면 70만원입니다(지방세특례제한법 제66조제4항). 이 결과는 " + YEAR + "년 취득 기준입니다.");
  }
  if (eco_type > 0 && !moto) {
    out.notices.push("친환경차 감면은 산업통상부장관이 고시한 차에만 적용됩니다. 계약 전에 판매사나 지방자치단체에 대상인지 확인하세요.");
  }
  if (out._keep_car) {
    out.notices.push("다자녀 감면을 받은 차를 등록한 날부터 1년 안에 팔면 감면받은 세금을 다시 낼 수 있습니다(지방세특례제한법 제22조의2).");
  }
  out.notices.push("장애인과 국가유공자도 요건에 맞는 차는 취득세를 감면받을 수 있습니다. 등급과 차의 크기에 따라 달라 계산에 넣지 않았습니다(지방세특례제한법 제17조·제29조).");
  out._formula = base.toLocaleString("ko-KR") + "원 × " + rate + "% = " + out["standard_acquisition_tax"].toLocaleString("ko-KR") + "원"
    + (best ? ", 감면 " + out["exemption_amount"].toLocaleString("ko-KR") + "원" : "") + " → " + out["acquisition_tax"].toLocaleString("ko-KR") + "원";
  return out;
"""
        + _js_close()
    )


def _brokerage_js(rules) -> str:
    """AP-9.1: 중개보수 상한. 공인중개사법 시행규칙 제20조(별표 1 주택, 별표 2 주거용 오피스텔, 제4항제2호 그 밖의 부동산).
    월세의 거래금액은 보증금 + 월세×100, 그 금액이 5천만원 미만이면 보증금 + 월세×70(제5항제1호).
    property_type: 1=주택 2=주거용 오피스텔 3=그 밖. deal_type: 1=매매·교환 2=전세 3=월세. 요율은 Registry의 brokerage_rules에서 읽는다."""
    def permille(v):
        n = round(v * 1000)
        if n <= 0 or abs(n - v * 1000) > 1e-9:
            raise ValueError(f"요율 {v!r}")
        return n
    try:
        def table(rows):
            out = [[r.get("below"), permille(r["rate"]), r.get("cap")] for r in rows]
            limits = [r[0] for r in out]
            if limits[-1] is not None or None in limits[:-1] or limits[:-1] != sorted(set(limits[:-1])):
                raise ValueError("구간의 순서가 다름")
            return out
        data = {
            "house": {"1": table(rules["house_sale"]), "2": table(rules["house_lease"])},
            "officetel": {"1": permille(rules["officetel"]["sale"]), "2": permille(rules["officetel"]["lease"])},
            "other": permille(rules["other"]),
            "multiple": rules["rent_multiple"], "small_multiple": rules["small_rent_multiple"],
            "small_below": rules["small_below"], "vat": round(rules["vat_rate"] * 100),
        }
        if any(type(data[k]) is not int or data[k] <= 0 for k in ("multiple", "small_multiple", "small_below", "vat")):
            raise ValueError("값의 형식이 다름")
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise ValueError(f"중개보수 기준을 Registry에서 읽지 못했습니다: {e}") from e
    return (
        _js_open()
        + _js_read("deal_type")
        + '  var deal_amount = inputs["deal_amount"];\n'
        + _js_read("monthly_rent")
        + '  var property_type = Number(inputs["property_type"]) || 1;\n'
        + f'  var RULES = {json.dumps(data)};\n'
        + r"""  if ([1, 2, 3].indexOf(deal_type) < 0 || [1, 2, 3].indexOf(property_type) < 0) { return null; }
  if (!Number.isFinite(deal_amount) || !Number.isFinite(monthly_rent) || deal_amount < 0 || monthly_rent < 0) { return null; }
  var rent = deal_type === 3, value = deal_amount, small = false;
  if (rent) {
    if (monthly_rent <= 0) { return null; }
    value = deal_amount + monthly_rent * RULES.multiple;
    if (value < RULES.small_below) { small = true; value = deal_amount + monthly_rent * RULES.small_multiple; }
  }
  if (value <= 0) { return null; }
  var out = {};
  out.notices = [];
  var kind = deal_type === 1 ? "1" : "2", rate, cap = null;
  if (property_type === 1) {
    var row = RULES.house[kind].filter(function (r) { return r[0] === null || value < r[0]; })[0];
    rate = row[1];
    cap = row[2];
  } else { rate = property_type === 2 ? RULES.officetel[kind] : RULES.other; }
  var plain = Math.round(value * rate / 1000), fee = cap === null ? plain : Math.min(plain, cap);
  out["brokerage_fee"] = fee;
  out["deal_value"] = value;
  out["fee_with_vat"] = fee + Math.round(fee * RULES.vat / 100);
  out._rate = rate / 1000;
  out._plain = plain;
  out._cap = cap || 0;
  out._has_cap = cap === null ? 0 : 1;
  out._cap_limit = cap !== null && plain > cap ? 1 : 0;
  out._cap_inside = cap !== null && plain <= cap ? 1 : 0;
  out._vat_rate = RULES.vat / 100;
  out._is_rent = rent ? 1 : 0;
  out._small_case = small ? 1 : 0;
  out._small_below = RULES.small_below;
  out._multiple = small ? RULES.small_multiple : RULES.multiple;
  out._rent_ignored = !rent && monthly_rent > 0 ? 1 : 0;
  out._other_case = property_type === 3 ? 1 : 0;
  out._officetel_case = property_type === 2 ? 1 : 0;
  out._formula = "거래금액 " + value.toLocaleString("ko-KR") + "원 × 상한요율 " + rate / 10 + "%"
    + (cap === null ? "" : ", 한도액 " + cap.toLocaleString("ko-KR") + "원") + " → " + fee.toLocaleString("ko-KR") + "원";
  return out;
"""
        + _js_close()
    )


def _rent_compare_js(rules) -> str:
    """AP-9.1: 전세와 월세의 한 달 비용 비교. 법정 방법이 아니라 이 계산기가 정한 방법이다.
    보증금은 내 돈을 먼저 쓰고 모자란 만큼 대출한다. 내 돈에는 예금금리, 대출에는 대출금리를 매긴다.
    보증금을 월세로 바꿀 때의 상한은 주택임대차보호법 제7조의2, 시행령 제9조. 기준금리는 Registry의 rent_conversion_rules에서 읽는다.
    금리는 소수 넷째 자리까지 정수로 바꿔 더한다(소수 오차 방지)."""
    try:
        base, add, top = (round(rules[k] * 1000000) for k in ("base_rate", "add_rate", "max_rate"))
        if min(base, add, top) < 0 or not add or not top or not str(rules["base_rate_from"]):
            raise ValueError("값의 형식이 다름")
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"전월세 전환율 기준을 Registry에서 읽지 못했습니다: {e}") from e
    return (
        _js_open()
        + _js_read("jeonse_deposit")
        + _js_read("wolse_deposit")
        + _js_read("wolse_amount")
        + '  var own_money = inputs["own_money"];\n'
        + '  var loan_rate = inputs["loan_rate"];\n'
        + '  var savings_rate = inputs["savings_rate"];\n'
        + f'  var LEGAL = {min(top, base + add)};       // 백만분율\n'
        + r"""  function number(v) { return typeof v === "number" && Number.isFinite(v); }
  function rateOk(v) { return number(v) && v >= 0 && v <= 20; }
  if (!number(jeonse_deposit) || !number(wolse_deposit) || !number(wolse_amount)) { return null; }
  if (jeonse_deposit <= 0 || wolse_amount <= 0 || wolse_deposit < 0 || !rateOk(savings_rate)) { return null; }
  function blank(v) { return v === null || v === undefined || v === ""; }
  // 내 돈을 비우면 모두 내 돈으로 본다. 0은 모두 대출이라는 뜻이다.
  var allOwn = blank(own_money), noRate = blank(loan_rate);
  if (!allOwn && (!number(own_money) || own_money < 0)) { return null; }
  if (!noRate && !rateOk(loan_rate)) { return null; }
  var most = Math.max(jeonse_deposit, wolse_deposit), own = allOwn ? most : own_money;
  var jeonseLoan = Math.max(jeonse_deposit - own, 0), wolseLoan = Math.max(wolse_deposit - own, 0);
  if (most > own && noRate) { return null; }
  var S = Math.round(savings_rate * 10000), L = noRate ? 0 : Math.round(loan_rate * 10000), UNIT = 12000000;
  function cost(deposit) { return Math.min(own, deposit) * S + Math.max(deposit - own, 0) * L; }   // 1/12,000,000원 단위
  var rentCost = wolse_amount * UNIT + cost(wolse_deposit);
  var out = {};
  out.notices = [];
  out["monthly_gap"] = 0;
  out["jeonse_monthly"] = Math.round(cost(jeonse_deposit) / UNIT);
  out["wolse_monthly"] = Math.round(rentCost / UNIT);
  out["monthly_gap"] = out["wolse_monthly"] - out["jeonse_monthly"];
  out["two_year_gap"] = out["monthly_gap"] * 24;
  out._jeonse_loan = jeonseLoan;
  out._wolse_loan = wolseLoan;
  out._jeonse_own = jeonse_deposit - jeonseLoan;
  out._wolse_own = wolse_deposit - wolseLoan;
  out._jeonse_interest = Math.round(jeonseLoan * L / UNIT);
  out._wolse_interest = Math.round(wolseLoan * L / UNIT);
  out._jeonse_saving = Math.round(out._jeonse_own * S / UNIT);
  out._wolse_saving = Math.round(out._wolse_own * S / UNIT);
  out._with_loan = most > own ? 1 : 0;
  out._all_own = allOwn ? 1 : 0;
  out._own_money_text = allOwn ? "보증금 전부" : own_money.toLocaleString("ko-KR") + "원";
  out._loan_rate_text = noRate ? "넣지 않음" : "연 " + loan_rate + "%";
  out._loan_ignored = most <= own && loan_rate > 0 ? 1 : 0;
  // 두 비용이 같아지는 전세보증금
  var even = null;
  if (allOwn || rentCost <= own * S) { even = S > 0 ? rentCost / S : null; }
  else if (L > 0) { even = own + (rentCost - own * S) / L; }
  out._even_case = even === null ? 0 : 1;
  out._break_even = even === null ? 0 : Math.round(even);
  // 보증금 차이를 월세로 바꾼 비율과 법정 상한
  var gap = jeonse_deposit - wolse_deposit;
  out._has_gap = gap > 0 ? 1 : 0;
  out._deposit_gap = Math.max(gap, 0);
  out._conversion_rate = gap > 0 ? Math.round(wolse_amount * 120000 / gap) / 10000 : 0;
  out._conversion_text = gap > 0 ? Math.round(wolse_amount * 120000 / gap) / 100 + "%" : "보증금 차이가 없어 구하지 않음";
  out._legal_rent = gap > 0 ? Math.floor(gap * LEGAL / UNIT) : 0;
  out._over_case = gap > 0 && wolse_amount > out._legal_rent ? 1 : 0;
  out._formula = "전세 한 달 " + out["jeonse_monthly"].toLocaleString("ko-KR") + "원, 월세 한 달 " + out["wolse_monthly"].toLocaleString("ko-KR") + "원";
  return out;
"""
        + _js_close()
    )


def _loan_js() -> str:
    """AP-9.1: 대출 상환. repay_type 1=원리금균등 2=원금균등 3=만기일시. 거치기간은 전체 기간에 들어간다.
    확정 정책을 그대로 따른다: 월이율 = 연이율÷12(CQ-12), 총이자는 반올림 전 값으로 구하고 표시할 때만 반올림(DEC-CQ13-01),
    원금은 정수 원(CQ-12), 납부 횟수는 정수(DEC-CQ13-06), 연 20% 초과는 막지 않고 알림(DEC-CQ13-04).
    CQ24-D1: 연이율 0%는 유효값이라 빈칸(null)과 구별한다."""
    return (
        _js_open()
        + _js_read("principal")
        + '  var annual_rate = inputs["annual_rate"];\n'
        + _js_read("term_years")
        + _js_read("term_months")
        + _js_read("grace_months")
        + '  var repay_type = Number(inputs["repay_type"]) || 1;\n'
        + r"""  if (!Number.isFinite(principal) || !Number.isFinite(annual_rate) || !Number.isFinite(term_years)) { return {_error: "invalid_input"}; }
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
  out._over_case = annual_rate > 20 ? 1 : 0;
  out._term_excluded = n > 600 ? 1 : 0;              // 화면은 50년, 연 100%까지만 보여 준다
  out._rate_excluded = annual_rate > 100 ? 1 : 0;
  out._interest_even = all[0].interest;
  out._interest_principal = all[1].interest;
  out._interest_bullet = all[2].interest;
  if (out._over_case) {
    out.notices.push("경고: 입력한 연이율 " + annual_rate.toFixed(2) + "%는 법정 최고이자율(연 20%)을 넘습니다. 개인 사이의 대출은 이자제한법 제2조제1항과 대통령령 제31593호에 따라 넘는 부분의 이자 약정이 무효입니다. 원금이 10만원 미만이면 적용되지 않고, 금융회사와 대부업체에는 다른 법령이 적용됩니다.");
  }
  out._disclaimer = "고정금리이고 매달 같은 날 갚는 것으로 계산했습니다. 중도상환수수료, 연체이자, 보증료, 세금은 반영하지 않았습니다. 총이자와 총상환액은 반올림하기 전 금액으로 구해 은행의 회차별 상환표와 조금 다를 수 있습니다.";
  out._formula = ["원리금균등상환", "원금균등상환", "만기일시상환"][repay_type - 1] + ": 월이율 " + (r * 100).toFixed(4) + "%, 상환횟수 " + n + "회 → "
    + out._pay_name + " " + Math.round(now.first).toLocaleString() + "원, 총상환액 " + Math.round(out["total_payment"]).toLocaleString() + "원, 총이자 " + Math.round(now.interest).toLocaleString() + "원";
  return out;
"""
        + _js_close()
    )


def _yearend_js() -> str:
    """AP-9.1: 연말정산. 보험료 공제(+특별세액공제)와 표준세액공제(소득세법 제59조의4제9항)를 모두 계산해
    결정세액이 적은 쪽을 쓴다. 과세표준·산출세액·세액공제의 1원 미만을 버리므로 소수 오차가 생기지 않게
    금액을 원 단위와 10억분의 1원 단위의 정수로 나누어 더한다."""
    from .registry_loader import load_registry, tax_year_rates_as_of
    slug = "연말정산_환급액_계산기"
    reg = _registry()[slug]
    year = int(reg["tax_year"])
    # D57/D63-A: 4대보험 요율은 귀속연도(tax_year) 말일 기준
    ir = load_registry(as_of=tax_year_rates_as_of(reg))["four-insurances"]["insurance_rates"]

    def scaled(value, unit, name):
        n = round(float(value) * unit)
        if abs(n - float(value) * unit) > 1e-6:
            raise ValueError(f"{slug}: {name}={value}을(를) 1/{unit} 단위로 나타낼 수 없습니다")
        return n

    half = reg["np_first_half_limits"]
    ld, tb, tcl = reg["labor_deduction_table"], reg["income_tax_brackets"], reg["tax_credit_limits"]
    child, birth, pen = reg["child_tax_credit"], reg["birth_tax_credit"], reg["pension_tax_credit"]
    prev, ld_rows = 0, []
    for x in ld["brackets"]:
        ld_rows.append([x["limit"], scaled(x["rate"], 100, "근로소득공제율"), x["base"], prev])
        prev = x["limit"]
    limits = [[x["salary_max"], x["fixed"], 0, 0, 0] if x.get("fixed") is not None else
              [x["salary_max"], x["base"], x["ref"], scaled(x["reduce_rate"], 1000, "한도 감소율"), x["floor"]]
              for x in tcl["limits"]]
    # 요율 변경 감지(pre_build_qa 8단계)가 이름으로 읽는 상수. 계산도 이 값을 쓴다
    const = {
        "NP_RATE": float(ir["np_rate"]), "NP_MIN": int(ir["np_min"]), "NP_MAX": int(ir["np_max"]),
        "NP_MIN_H1": half["min"], "NP_MAX_H1": half["max"],
        "HI_RATE": float(ir["hi_rate"]), "LTC_RATE": float(ir["ltc_rate"]), "EI_RATE": float(ir["ei_rate"]),
        "HI_MIN": int(ir["hi_min_premium"]) // 2, "HI_MAX": int(ir["hi_max_premium"]) // 2,
        "LD_MAX": ld["max_deduction"], "PER_PERSON": reg["personal_deduction"]["per_person"],
        "CREDIT_THRESHOLD": tcl["credit_threshold"], "CREDIT_RATE_LOW": tcl["credit_rate_low"],
        "CREDIT_RATE_HIGH": tcl["credit_rate_high"], "CREDIT_BASE_HIGH": tcl["credit_base_high"],
        "STANDARD_CREDIT": reg["standard_tax_credit"]["amount"],
        "CHILD_ONE": child["one"], "CHILD_TWO": child["two"], "CHILD_MORE": child["each_more"],
        "PENSION_SAVING_MAX": pen["saving_limit"], "PENSION_TOTAL_MAX": pen["total_limit"],
        "PENSION_SALARY_LIMIT": pen["salary_limit"],
        "PENSION_RATE_LOW_SALARY": pen["rate_low_salary"], "PENSION_RATE": pen["rate"],
    }
    for name, unit in (("NP_RATE", 10000), ("HI_RATE", 100000), ("LTC_RATE", 10000), ("EI_RATE", 1000),
                       ("CREDIT_RATE_LOW", 100), ("CREDIT_RATE_HIGH", 100), ("PENSION_RATE_LOW_SALARY", 100),
                       ("PENSION_RATE", 100)):
        scaled(const[name], unit, name)
    c = {
        "year": year, "ld": ld_rows,
        "tax": [[x["limit"], scaled(x["rate"], 100, "세율"), x["deduction"]] for x in tb["brackets"]],
        "limits": limits, "birth": [0, birth["first"], birth["second"], birth["third_or_more"]],
    }
    if const["HI_MAX"] * 12 * 100000 * const["LTC_RATE"] * 10000 >= 2 ** 53:
        raise ValueError(f"{slug}: 장기요양보험료 계산이 정수로 정확히 나타낼 수 있는 범위를 넘습니다")
    return (_js_open() + "".join(f"  var {k} = {v};\n" for k, v in const.items())
            + f"  var C = {json.dumps(c, ensure_ascii=False, separators=(',', ':'))};\n"
            + _YEAREND_JS + _js_close())


# 입력은 모두 원 단위 정수로 맞춘다. cut(a, n) = a ÷ n의 1원 미만 버림, add는 나머지까지 더한다.
_YEAREND_JS = r'''  function read(x) { var v = Number(x || 0); return isFinite(v) ? Math.round(v) : NaN; }
  function cut(a, n) { return (a - a % n) / n; }
  function won(v) { return v.toLocaleString() + "원"; }
  function clamp(v, lo, hi) { return Math.min(Math.max(v, lo), hi); }
  function row(rows, v) { return rows.filter(function (r) { return r[0] === null || v <= r[0]; })[0]; }
  var gross = read(inputs["total_salary"]), paid = read(inputs["paid_tax"]), family = read(inputs["family_count"]);
  var child = read(inputs["child_count"]), birth = read(inputs["birth_order"]), saving = read(inputs["pension_saving"]), irp = read(inputs["irp"]);
  var card = read(inputs["card_deduction"]), other = read(inputs["other_credit"]);
  if (!(gross > 0) || !(family >= 1)) { return null; }
  if (![paid, child, saving, irp, card, other].every(function (v) { return v >= 0; }) || !(C.birth[birth] >= 0)) { return null; }
  var out = {}; out.notices = [];

  // 소득에서 빼는 금액: 원 단위(q)와 10억분의 1원 단위(r)
  var UNIT = 1e9;
  function Sum() { this.q = 0; this.r = 0; }
  Sum.prototype.add = function (a, n) { this.q += cut(a, n); this.r += (a % n) * (UNIT / n); return this; };
  Sum.prototype.up = function () { return this.q + Math.ceil(this.r / UNIT); };
  Sum.prototype.near = function () { return this.q + Math.round(this.r / UNIT); };
  // 근로소득공제(제47조)
  var ld = row(C.ld, gross), ldCents = Math.min(ld[2] * 100 + (gross - ld[3]) * ld[1], LD_MAX * 100);
  // 국민연금(제51조의3): 월평균 급여에 상반기와 하반기의 기준소득월액 상·하한을 각각 적용
  var npYear = clamp(gross, NP_MIN_H1 * 12, NP_MAX_H1 * 12) + clamp(gross, NP_MIN * 12, NP_MAX * 12);
  var npRate = Math.round(NP_RATE * 10000), ltcRate = Math.round(LTC_RATE * 10000), eiRate = Math.round(EI_RATE * 1000);
  // 건강보험(월 상·하한 적용), 장기요양, 고용보험(제52조제1항)
  var hi = clamp(gross * Math.round(HI_RATE * 100000), HI_MIN * 12 * 100000, HI_MAX * 12 * 100000);
  function base() { return new Sum().add(ldCents, 100).add(npYear * npRate, 20000).add(family * PER_PERSON + card, 1); }
  function insurance(s) { return s.add(hi, 100000).add(hi * ltcRate, 1e9).add(gross * eiRate, 1000); }
  // 근로소득세액공제 한도(제59조제2항)
  var lim = row(C.limits, gross);
  var creditLimit = lim[3] ? Math.max(lim[1] - Math.ceil((gross - lim[2]) * lim[3] / 1000), lim[4]) : lim[1];
  // 자녀·출산(제59조의2), 연금계좌(제59조의3)
  var childCredit = child < 1 ? 0 : child === 1 ? CHILD_ONE : CHILD_TWO + (child - 2) * CHILD_MORE;
  childCredit += C.birth[birth];
  var savingUsed = Math.min(saving, PENSION_SAVING_MAX), pensionBase = Math.min(savingUsed + irp, PENSION_TOTAL_MAX);
  var pensionRate = Math.round((gross <= PENSION_SALARY_LIMIT ? PENSION_RATE_LOW_SALARY : PENSION_RATE) * 100);
  var pensionCredit = cut(pensionBase * pensionRate, 100);
  function settle(deducted, special) {
    var taxable = Math.max(0, gross - deducted.up());
    var t = row(C.tax, taxable), tax = Math.max(0, cut(taxable * t[1] - t[2] * 100, 100));
    var work = tax <= CREDIT_THRESHOLD ? cut(tax * Math.round(CREDIT_RATE_LOW * 100), 100)
      : CREDIT_BASE_HIGH + cut((tax - CREDIT_THRESHOLD) * Math.round(CREDIT_RATE_HIGH * 100), 100);
    work = Math.min(work, creditLimit);
    return { taxable: taxable, tax: tax, work: work, special: special,
             determined: Math.max(0, tax - work - childCredit - pensionCredit - special) };
  }
  // 둘 중 세금이 적은 쪽(같으면 보험료 공제)
  var a = settle(insurance(base()), other), b = settle(base(), STANDARD_CREDIT);
  var std = b.determined < a.determined, r = std ? b : a;
  var refund = paid - r.determined;
  var laborDed = Math.round(ldCents / 100), insDed = insurance(new Sum()).near(), npDed = new Sum().add(npYear * npRate, 20000).near();
  out["estimated_refund"] = refund;
  out["determined_tax"] = r.determined;
  out["total_with_local"] = refund + (refund < 0 ? -1 : 1) * cut(Math.abs(refund), 10);
  out._family = family;
  out._std_case = std ? 1 : 0;
  out._standard = STANDARD_CREDIT;
  out._other_excluded = std && other > 0 ? 1 : 0;
  out._pension_limit = saving > PENSION_SAVING_MAX || savingUsed + irp > PENSION_TOTAL_MAX ? 1 : 0;
  out._zero_case = r.determined === 0 ? 1 : 0;
  out._child_excluded = child > family - 1 ? 1 : 0;
  out._birth_case = birth > 0 && family < 2 ? 1 : 0;
  out._labor_ded = laborDed; out._personal_ded = family * PER_PERSON;
  out._np_ded = npDed; out._ins_ded = insDed; out._taxable = r.taxable; out._gross_tax = r.tax;
  out._work_credit = r.work; out._child_credit = childCredit;
  out._pension_base = pensionBase; out._pension_rate = pensionRate / 100; out._pension_credit = pensionCredit;
  out._special = r.special;
  out._detail = [
    { label: "①총급여", value: won(gross) },
    { label: "②근로소득공제", value: won(laborDed) },
    { label: "③인적공제", value: won(family * PER_PERSON) + " (" + family + "명, 본인 포함)" },
    { label: "④국민연금 공제", value: won(npDed) },
    { label: "⑤건강·장기요양·고용보험 공제", value: std ? "0원 (표준세액공제 선택)" : won(insDed) },
    { label: "⑥신용카드 등 소득공제", value: won(card) },
    { label: "⑦과세표준", value: won(r.taxable) },
    { label: "⑧산출세액", value: won(r.tax) },
    { label: "⑨근로소득세액공제", value: won(r.work) },
    { label: "⑩자녀·출산 세액공제", value: won(childCredit) },
    { label: "⑪연금계좌 세액공제", value: won(pensionCredit) },
    { label: std ? "⑫표준세액공제" : "⑫의료비 등 세액공제", value: won(r.special) },
    { label: "⑬결정세액", value: won(r.determined) },
    { label: "⑭기납부세액", value: won(paid) }
  ];
  out.notices.push(C.year + "년 귀속 기준입니다. 보험료는 총급여를 12로 나눈 금액과 그해 요율로 어림하므로 원천징수영수증과 다를 수 있습니다.");
  out._formula = C.year + "년 귀속 기준: 총급여 " + won(gross) + " → 과세표준 " + won(r.taxable) + " → 산출세액 " + won(r.tax)
    + " → 결정세액 " + won(r.determined) + " → " + (refund >= 0 ? "환급 " + won(refund) : "추가납부 " + won(-refund));
  return out;
'''


def _fr_periods(fr_reg: dict):
    """AP-7.2: 프리랜서 원천징수 지급일 구간. 공포된 구간은 모두 싣고(지급일 입력 시 사용), 지급일을 비웠을 때
    쓸 기본 구간은 빌드 기준일(rate_as_of)에 유효한 최신 구간이다. 반환: ([{from, rates}] 오름차순, 기본 구간 번호)."""
    from datetime import date as _date
    from .registry_loader import rate_as_of
    raw = fr_reg.get("withholding_periods")
    if not isinstance(raw, list) or not raw:
        raise ValueError("freelancer-tax-3p3: withholding_periods가 레지스트리에 없습니다")
    periods = []
    for p in raw:
        start = _date.fromisoformat(str(p["payment_from"])).isoformat()
        rates = {str(k): float(v) for k, v in (p.get("rates") or {}).items()}
        if "1" not in rates or not all(0 < r < 1 for r in rates.values()):
            raise ValueError(f"freelancer-tax-3p3: withholding_periods[{start}].rates가 유효하지 않습니다")
        periods.append({"from": start, "rates": rates})
    periods.sort(key=lambda x: x["from"])
    if any(p["rates"].keys() != periods[0]["rates"].keys() for p in periods):
        raise ValueError("freelancer-tax-3p3: 구간마다 소득 유형이 다릅니다")
    today = rate_as_of().isoformat()
    active = [i for i, p in enumerate(periods) if p["from"] <= today]
    if not active:
        raise ValueError(f"freelancer-tax-3p3: 빌드 기준일 {today}에 유효한 구간이 없습니다")
    return periods, active[-1]


def _rewrite_two_arg_round(expr: str) -> str:
    """round(x, N)(2-인자, 자릿수 반올림) 호출만 pyRound(x, N)으로 바꾼다.
    round(x)(1-인자)는 손대지 않고 그대로 두어 아래 _JS_FUNCS의 기존
    round→Math.round 치환이 그대로 적용되게 한다(STEP 28-140).

    JS Math.round()는 두 번째 인자를 지원하지 않아 자릿수가 조용히 소실되므로
    (예: round(22.49, 2) → Math.round(22.49, 2) → 실제로는 22), 자릿수 반올림이
    필요한 호출만 골라내 공통 helper(templates/calculators/assets/components.js
    의 pyRound())로 연결한다.

    괄호 중첩을 고려해 실제 top-level 인자 개수를 스캔한다 — 단순 정규식으로는
    round(weight_kg / ((height_cm / 100) ** 2), 2)처럼 중첩 괄호가 있는 표현이나
    round(min(a, b), 2)처럼 인자 자체가 함수 호출인 경우 콤마 위치를 잘못
    판단할 수 있다."""
    result = []
    i, n = 0, len(expr)
    word_re = re.compile(r"round\s*\(")
    while i < n:
        m = word_re.match(expr, i)
        if not m or (i > 0 and (expr[i - 1].isalnum() or expr[i - 1] == "_")):
            result.append(expr[i])
            i += 1
            continue
        start_paren = m.end() - 1
        depth = 0
        top_level_commas = []
        end_paren = None
        for k in range(start_paren, n):
            ch = expr[k]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    end_paren = k
                    break
            elif ch == "," and depth == 1:
                top_level_commas.append(k)
        if end_paren is None:  # 괄호가 안 닫힘 — 비정상 입력 방어, 그대로 둠
            result.append(expr[i])
            i += 1
            continue
        inner = _rewrite_two_arg_round(expr[start_paren + 1:end_paren])
        fname = "pyRound" if len(top_level_commas) == 1 else "round"
        result.append(f"{fname}({inner})")
        i = end_paren + 1
    return "".join(result)


def _to_js(expr: str) -> str:
    s = str(expr)
    s = _rewrite_two_arg_round(s)
    for fn, jsfn in _JS_FUNCS.items():
        s = re.sub(rf"\b{fn}\s*\(", f"{jsfn}(", s)
    # Python floor division (//) → JS Math.floor(a / b)
    # JS에서 // 는 한 줄 주석이므로 반드시 변환해야 함
    s = re.sub(r'(\([^()]*\)|\w+)\s*//\s*(\d+(?:\.\d+)?|\w+)', r'Math.floor(\1 / \2)', s)
    return s


# ── Design System v2 (마스터 시안 + assets) ──────────────────────────
_BASE_DIR = Path(__file__).resolve().parent.parent
_TPL_V2 = _BASE_DIR / "templates" / "calculators" / "calculator_v2.html"
_TPL_V3 = _BASE_DIR / "templates" / "calculators" / "calculator_v3.html"   # AP-8.7
_ASSETS = _BASE_DIR / "templates" / "calculators" / "assets"
# components.js는 init을 실행하므로 마지막(다른 모듈 정의 후)
_JS_ORDER = ["analytics.js", "number_input.js", "result_save.js", "share.js", "pwa.js",
             "faq.js", "related.js", "components.js"]
# ── calculator_registry (legal_basis.draft.yaml + registry_auto.yaml, schema_version 2) ────
# Phase D: registry가 유일 소스(관련계산기/compute 분기의 하드코딩 폴백은 제거됨).
def _registry() -> dict:
    """slug → registry entry dict. 실제 로드/merge/캐시는 registry_loader가 단일 담당
    (legal_basis.draft.yaml=큐레이션 우선 + registry_auto.yaml=자동생성). 파일이 없으면 {}.
    파싱·권한·인코딩 오류와 최상위 dict 아님(RegistryTypeError)은 예외로 전파된다(CQ-06)."""
    from .registry_loader import load_registry
    return load_registry()


def _compute_type(calc) -> str:
    """registry compute_type 유일 소스(Phase D: slug=="severance-pay" 하드코딩 폴백 제거).
    미등록 계산기는 일반 기본값 single(특수취급 없음 — date_based는 registry에만 존재)."""
    ct = (_registry().get(str(calc.get("slug", ""))) or {}).get("compute_type")
    return str(ct) if ct else "single"


def _validation_mode(calc) -> str:
    """registry validation_mode 유일 소스(Phase D: slug 하드코딩 폴백 제거).
    미등록 계산기는 일반 기본값 formula(skip은 registry에만 존재)."""
    vm = (_registry().get(str(calc.get("slug", ""))) or {}).get("validation_mode")
    return str(vm) if vm else "formula"


def _split_label(k, labels=None):
    """'시급(원)' → ('시급','원'). 괄호 없으면 (label,''). labels(registry 병합 결과) 우선."""
    lab = _label(k, labels)
    m = re.match(r"^(.*)\((.+)\)\s*$", lab)
    return (m.group(1).strip(), m.group(2).strip()) if m else (lab, "")


def _form_fields_v2(ins, labels=None, slug="") -> str:
    rows = []
    for k, spec in ins.items():
        label, unit = _split_label(k, labels)
        spec_str = str(spec)
        if spec_str.lower().startswith("select:"):
            # STEP 17-A: 선택형(enum) 입력. input_schema 값 형식: "select:값1=텍스트1,값2=텍스트2"
            # 다른 계산기의 기존 타입 문자열("integer"/"number"/"date" 등)은 이 접두사를 쓰지 않으므로 영향 없음.
            options_html = []
            for pair in spec_str.split(":", 1)[1].split(","):
                if "=" not in pair:
                    continue
                val, text = pair.split("=", 1)
                options_html.append(
                    f'<option value="{_html.escape(val.strip())}">{_html.escape(text.strip())}</option>')
            rows.append(
                f'<div class="sm-field">'
                f'<label class="sm-label" for="in_{k}">{_html.escape(label)}</label>'
                f'<div class="sm-input-wrap">'
                f'<select class="sm-input" id="in_{k}" name="in_{k}">'
                f'{"".join(options_html)}'
                f'</select>'
                f'</div></div>')
        elif "date" in spec_str.lower():
            rows.append(
                f'<div class="sm-field">'
                f'<label class="sm-label" for="in_{k}">{_html.escape(label)}</label>'
                f'<div class="sm-input-wrap">'
                f'<input class="sm-input" type="date" id="in_{k}" name="in_{k}">'
                f'</div></div>')
        elif "boolean" in spec_str.lower():
            # STEP 28-11: boolean 타입은 숫자 입력이 아닌 checkbox로 렌더링.
            # collectInputs()(components.js)가 checkbox는 checked 여부를 1/0으로
            # 변환해 전달하므로, "1=적용/0=미적용"을 기대하는 기존 computeResult()
            # 판정 로직은 값 그대로 유지된다(계산 로직 변경 없음).
            rows.append(
                f'<div class="sm-field">'
                f'<label class="sm-label" for="in_{k}" '
                f'style="display:flex;align-items:center;gap:8px;cursor:pointer">'
                f'<input type="checkbox" id="in_{k}" name="in_{k}" '
                f'style="width:18px;height:18px;flex-shrink:0;cursor:pointer">'
                f'<span>{_html.escape(label)}</span>'
                f'</label></div>')
        else:
            u = f'<span class="sm-unit">{_html.escape(unit)}</span>' if unit else ""
            ph = _ssot_placeholder(slug, k) or _PLACEHOLDERS.get(k, "")
            ph_attr = f' placeholder="예) {ph}"' if ph else ""
            rows.append(
                f'<div class="sm-field">'
                f'<label class="sm-label" for="in_{k}">{_html.escape(label)}</label>'
                f'<div class="sm-input-wrap">'
                f'<input class="sm-input" type="text" inputmode="numeric" '
                f'data-comma id="in_{k}" name="in_{k}"{ph_attr}>'
                f'{u}</div></div>')
    return "\n".join(rows)


def _form_fields_v3(calc: dict, display: dict) -> str:
    """AP-8.7: 입력칸은 _form_fields_v2가 만든 것을 그대로 쓰고 도움말·기본값·접기만 더한다."""
    ins, labels = _input_schema(calc), _effective_labels(calc)
    slug = str(calc.get("slug", ""))
    main, more = [], []
    for k, spec in ins.items():
        d = display["inputs"][k]
        row = _form_fields_v2({k: spec}, labels, slug)
        row = row.replace(f'id="in_{k}"', f'id="in_{k}" aria-describedby="help_{k}"', 1)
        if d.get("decimal"):
            row = row.replace('inputmode="numeric"', 'inputmode="decimal"', 1)
        default = d.get("default")
        if default is not None:
            v = _html.escape(str(int(default) if isinstance(default, float) and default.is_integer() else default))
            if "<select" in row:
                row = row.replace(f'<option value="{v}">', f'<option value="{v}" selected>', 1)
            elif 'type="checkbox"' in row:
                row = row.replace('type="checkbox"', 'type="checkbox" checked', 1) if default else row
            else:
                shown = f"{default:,}" if isinstance(default, (int, float)) else v
                row = row.replace(f'id="in_{k}"', f'id="in_{k}" value="{shown}"', 1)
        end = row.rindex("</div>")
        row = row[:end] + f'<p class="pg-help" id="help_{k}">{_html.escape(str(d["help"]))}</p>' + row[end:]
        (more if d.get("advanced") else main).append("    " + row)
    if more:
        main.append('    <details class="pg-more" id="more-fields">\n'
                    '      <summary>상세 조건<span class="pg-more-now" id="more-now"></span></summary>\n'
                    + "\n".join(more) + "\n    </details>")
    return "\n".join(main)


def _faq_items_v2(calc) -> str:
    faq = _pj(calc.get("faq"), [])
    if not isinstance(faq, list) or not faq:
        return '<p style="font-size:14px;color:#6B7280">등록된 FAQ가 없습니다.</p>'
    items = []
    for f in faq:
        if not isinstance(f, dict):
            continue
        q = _html.escape(str(f.get("question", f.get("q", ""))))
        a = _html.escape(str(f.get("answer", f.get("a", ""))))
        items.append(
            f'<div class="sm-faq-item"><button class="sm-faq-q" onclick="toggleFaq(this)">{q}'
            f'<span class="sm-faq-icon">+</span></button><div class="sm-faq-a">{a}</div></div>')
    return "\n".join(items)


def _related_triples(cur: str):
    """관련 계산기 (slug, emoji, 표시명) 리스트(cur 제외, 순서 유지).
    registry(related_slugs+emoji+card_label)가 유일 소스(Phase D: _RELATED 폴백 제거). 미등록이면 빈 리스트.
    ※ card_label 기본값은 name(정식명칭)이라, 짧은 카드명이 필요한 계산기는 registry에서 override."""
    reg = _registry()
    slugs = (reg.get(cur) or {}).get("related_slugs") or []
    out = []
    for s in slugs:
        if s == cur:
            continue
        e = reg.get(s) or {}
        label = e.get("card_label") or e.get("name") or s
        out.append((s, str(e.get("emoji") or ""), str(label)))
    return out


def _related_items_v2(calc) -> str:
    cur = str(calc.get("slug", ""))
    # href: 형제 계산기 폴더 상대경로(../{slug}/). target=_self: 미리보기 iframe 자체가 이동
    # (대시보드 상위 프레임은 안 튐). ※ 지시서의 _top은 §2 의도와 반대라 _self로 적용함.
    items = [f'<a class="sm-related-item" href="../{slug}/" target="_self">'
             f'<span class="sm-related-emoji">{emoji}</span>'
             f'<span class="sm-related-name">{_html.escape(nm)}</span></a>'
             for slug, emoji, nm in _related_triples(cur)]
    return "\n".join(items)


def _show_flags(cfg) -> dict:
    """show_* 노출 플래그 단일 소스. _sm_config(SM_CONFIG)와 render_* 섹션 함수가 공유.
    SITE_MODE로 광고/CPA 기본값 파생, SHOW_* 명시 시 그 값 우선."""
    c = cfg if isinstance(cfg, dict) else {}
    def b(key, default):
        return bool(c.get(key, default))
    site_mode = str(c.get("SITE_MODE", "pre_adsense"))
    mode_ads = site_mode in ("adsense", "full")
    mode_cpa = site_mode in ("cpa", "full")
    return {
        "show_adsense": b("SHOW_ADSENSE", mode_ads),
        "show_cpa": b("SHOW_CPA", mode_cpa),
        "show_share": b("SHOW_SHARE", True),
        "show_pwa": b("SHOW_PWA", True),
        "show_result_save": b("SHOW_RESULT_SAVE", True),
        "show_faq": b("SHOW_FAQ", True),
        "show_notice": b("SHOW_NOTICE", True),
        "show_related": b("SHOW_RELATED", True),
        "show_detail": b("SHOW_DETAIL", True),
        "show_article": b("SHOW_ARTICLE", True),
        "_site_mode": site_mode,  # 내부용(SM_CONFIG에는 site_mode로 별도 노출)
    }


def _sm_config(calc, cfg) -> dict:
    ins = _input_schema(calc)
    outs = _pj(calc.get("output_schema"), {})
    labels = _effective_labels(calc)  # registry v3 field_labels primary, _LABELS fallback
    inputs = []
    for k, spec in ins.items():
        label, unit = _split_label(k, labels)
        _spec_l = str(spec).lower()
        # STEP 28-11: boolean 타입 추가 — collectInputs()가 checkbox(checked)를 읽도록 구분.
        inputs.append({"name": k, "label": label,
                       "type": ("date" if "date" in _spec_l
                                 else "boolean" if "boolean" in _spec_l
                                 else "number"), "unit": unit})
    outputs = [{"key": k, "label": _split_label(k, labels)[0], "unit": _split_label(k, labels)[1] or "원"} for k in outs]
    # STEP 28-149: BMI는 DB 17개 계산기 중 유일하게 소수점 표시가 의미 있는 결과다
    # (나머지는 전부 원화 금액/일수/비율로 정수 표시가 정확함 — STEP 28-148 전수 확인).
    # comma()/countUp()에 자릿수를 전달하기 위한 최소 범위 예외이며, 새 registry
    # 스키마를 만들지 않고 여기서만 slug 조건으로 주입한다. decimals 미지정인 다른
    # 모든 계산기는 기존과 완전히 동일하게 동작한다.
    if str(calc.get("slug", "")) == "bmi-calculator":
        for _o in outputs:
            if _o["key"] == "bmi":
                _o["decimals"] = 2
    # CQ24-D1: 대출 계산기는 빈 입력칸이 0으로 바뀌면 안 된다(연이율 빈칸 → 0% 무이자 결과).
    # required 플래그가 있는 필드만 collectInputs()가 빈칸을 null로 넘긴다 — BMI decimals와
    # 같은 slug 한정 주입이며, 플래그가 없는 다른 계산기는 기존과 동일하게 동작한다.
    # AP-9.1: 전세 월세 비교의 금리와 내 돈도 0과 빈칸의 뜻이 다르다.
    _required = {"loan-repayment-calculator": None,
                 "jeonse-vs-monthly": ("own_money", "loan_rate", "savings_rate"),
                 "real-estate-brokerage-fee": ("deal_amount",)}    # 월세의 보증금 빈칸을 0원으로 보지 않는다
    if str(calc.get("slug", "")) in _required:
        _names = _required[str(calc.get("slug", ""))]
        for _i in inputs:
            if _names is None or _i["name"] in _names:
                _i["required"] = True
    primary =list(outs.keys())[0] if outs else "result"
    c = cfg if isinstance(cfg, dict) else {}
    flags = _show_flags(cfg)
    return {
        # 기능(계산/렌더용)
        "name": calc.get("name", "계산기"), "slug": str(calc.get("slug", "")),
        "primaryOutput": primary,
        "resultUnit": (outputs[0]["unit"] if outputs else "원"),
        "inputs": inputs, "outputs": outputs,
        # 노출 플래그(flat, 대시보드 설정 연동) — _show_flags 단일 소스
        "show_adsense": flags["show_adsense"],
        "show_cpa": flags["show_cpa"],
        "show_share": flags["show_share"],
        "show_pwa": flags["show_pwa"],
        "show_result_save": flags["show_result_save"],
        "show_faq": flags["show_faq"],
        "show_notice": flags["show_notice"],
        "show_related": flags["show_related"],
        "show_detail": flags["show_detail"],
        "show_article": flags["show_article"],
        # 정책/메타
        "site_mode": flags["_site_mode"],
        "result_export_type": str(c.get("RESULT_EXPORT_TYPE", "png")),
        "kakao_js_key": str(c.get("KAKAO_JS_KEY", "")),
        "calculator_version": str(c.get("CALCULATOR_VERSION", "2.0.0")),
        "law_version": str(c.get("LAW_VERSION", "2026-07")),
        "ga4_id": str(c.get("GA4_MEASUREMENT_ID", "")),
    }


def _read_assets_js(extra=()) -> str:
    parts = []
    for f in _JS_ORDER + list(extra):
        p = _ASSETS / f
        parts.append(p.read_text(encoding="utf-8") if p.exists() else "")
    return "\n".join(parts)


def _ub_days_table_js(rows: list) -> str:
    """소정급여일수 행 리스트 → JS 배열 리터럴. months_hi None → Infinity."""
    parts = []
    for r in rows:
        hi = r.get("months_hi")
        hi_js = "Infinity" if hi is None else str(int(hi))
        parts.append(f"{{lo:{int(r['months_lo'])},hi:{hi_js},d:{int(r['days'])}}}")
    return "[" + ",".join(parts) + "]"


# ── JS computeResult 공통 헬퍼 ──────────────────────────────────────────────

def _js_open() -> str:
    """모든 계산기 JS의 공통 시작 줄."""
    return "window.computeResult = function(inputs){\n"


def _js_close() -> str:
    """모든 계산기 JS의 공통 종료 줄 (return out은 각 분기에서 처리)."""
    return "};\n"


def _js_read(field: str, default: int = 0) -> str:
    """inputs에서 단일 필드를 읽는 JS 변수 선언."""
    return f'  var {field} = inputs["{field}"] || {default};\n'


def _js_init_out() -> str:
    """out 객체 + notices 배열 초기화."""
    return "  var out = {};\n  out.notices = [];\n"


def _require_positive_int(value, label: str) -> int:
    """권위 있는 정수 기준값을 반환. None/빈 문자열/비숫자/0/음수는 ValueError(명시적 실패).
    bool(int(True)==1)과 정수가 아닌 실수(int()가 소수를 잘라냄)도 조용히 변환하지 않고 거부한다."""
    if value is None or value == "":
        raise ValueError(f"{label}이(가) 누락되었습니다")
    if isinstance(value, bool) or (isinstance(value, float) and not value.is_integer()):
        raise ValueError(f"{label} 값이 유효하지 않습니다: {value!r}")
    try:
        iv = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} 값이 유효하지 않습니다: {value!r}")
    if iv <= 0:
        raise ValueError(f"{label}은(는) 양수여야 합니다: {iv}")
    return iv


def _compute_js(calc) -> str:
    """계산기별 computeResult(inputs) 생성. 기존 formula/퇴직금 date분기 로직 유지.
    registry의 compute_rules가 있으면 입력 검증(양수/최솟값/최저임금) 코드를 자동 주입한다."""
    if str(calc.get("slug", "")) == "unemployment-benefit":
        ub_reg = (_registry().get("unemployment-benefit") or {})
        ub_periods, ub_pending = _ub_periods(ub_reg)
        periods_js = "[" + ",".join(
            '{from:%s,max:%s,min:%d}' % (json.dumps(p["from"]), json.dumps(p["max"]), p["min"]) for p in ub_periods) + "]"
        bdt = ub_reg.get("benefit_days_table") or {}
        u50_js = _ub_days_table_js(bdt.get("under_50") or [])
        a50_js = _ub_days_table_js(bdt.get("age_50_plus") or [])
        return (
            _js_open()
            + _js_read("avg_daily_wage")
            + _js_read("age")
            + _js_read("employment_months")
            + '  var is_disabled = Number(inputs["is_disabled"]) || 0;\n'
            + '  if (avg_daily_wage <= 0 || age <= 0 || employment_months <= 0) { return null; }\n'
            + _js_init_out()
            + (
            # UB-3/CQ-17: 피보험단위기간 6개월(약 180일) 미만 → 수급 불가 (고용보험법 제40조)
            '  if (employment_months < 6) {\n'
            '    out["daily_benefit"] = 0;\n'
            '    out["benefit_days"] = 0;\n'
            '    out["total_benefit"] = 0;\n'
            '    out.notices.push("입력한 고용 개월 수가 6개월 미만입니다. 구직급여는 이직일 이전 18개월 동안 피보험단위기간(보수 지급의 기초가 된 날)이 180일 이상이어야 합니다 (고용보험법 제40조). 6개월은 180일의 근사치이므로 실제 수급 여부는 고용센터 심사로 확인하세요.");\n'
            '    out._formula = employment_months + "개월 — 6개월 미만으로 수급 불가";\n'
            '    return out;\n'
            '  }\n'
            # D167/CQ-17: 이직일 기준 구간 선택(고용보험법 제45조제4항 — 이직일 당시 최저임금). 빌드 기준일 이후 구간은
            # PERIODS에 없고 PENDING_FROM(시작일)·PENDING_PERIOD(레지스트리 값 그대로)만 남긴다 → 그 이후 이직일은 현행 법 기준으로 계산하고 안내.
            # 요율 변경 감지(pre_build_qa 8단계)가 읽을 수 있게 최신 유효 구간 값을 리터럴 상수로 둔다.
            f'  var DAILY_MAX = {ub_periods[-1]["max"]};\n'
            f'  var DAILY_MIN = {ub_periods[-1]["min"]};\n'
            f'  var PERIODS = {periods_js};\n'
            f'  var PENDING_FROM = {json.dumps(ub_pending["from"] if ub_pending else None)};\n'
            f'  var PENDING_PERIOD = {json.dumps(ub_pending) if ub_pending else "null"};\n'
            '  var separation_date = inputs["separation_date"] || "";\n'
            '  var period = PERIODS[PERIODS.length - 1];\n'
            '  if (separation_date) {\n'
            '    if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(separation_date)) { return null; }\n'
            '    if (PENDING_FROM && separation_date >= PENDING_FROM) {\n'
            '      period = PENDING_PERIOD;\n'
            '      DAILY_MAX = period.max;\n'
            '      DAILY_MIN = period.min;\n'
            '    } else if (PERIODS[0].from && separation_date < PERIODS[0].from) {\n'
            '      out["daily_benefit"] = 0; out["benefit_days"] = 0; out["total_benefit"] = 0;\n'
            '      out.notices.push("이 계산기는 " + PERIODS[0].from + " 이후 이직자 기준만 제공합니다.");\n'
            '      out._formula = "이직일 " + separation_date + " — 지원 기간 이전";\n'
            '      return out;\n'
            '    } else {\n'
            '      for (var pi = 0; pi < PERIODS.length; pi++) {\n'
            '        if (!PERIODS[pi].from || separation_date >= PERIODS[pi].from) { period = PERIODS[pi]; }\n'
            '      }\n'
            '      DAILY_MAX = period.max;\n'
            '      DAILY_MIN = period.min;\n'
            '    }\n'
            '  }\n'
            # AP-8.2: 하한은 이직 전 1일 소정근로시간에 비례한다(고용보험법 제45조제4항·제46조). 1시간 미만은 올리고 8시간까지만 본다
            # (급여기초임금일액 산정규정 제3조). 상한은 시간과 관계없다(시행령 제68조제1항). 비워 두면 8시간으로 종전과 같다.
            '  var daily_work_hours = Number(inputs["daily_work_hours"]) || 8;\n'
            '  if (daily_work_hours < 0) { return null; }\n'
            '  var hours = Math.min(Math.ceil(daily_work_hours), 8);\n'
            '  DAILY_MIN = DAILY_MIN * hours / 8;\n'
            '  var raw_daily = avg_daily_wage * 0.6;\n'
            # D167: 하한 우선(고용보험법 제46조 제2항) — 60% 산정액에 상한을 먼저 적용한 뒤 하한과 비교한다.
            # 하한 <= 상한이면 기존 Math.min(Math.max(...)) 결과와 같고, 하한 > 상한이면 하한이 적용된다.
            '  var daily_benefit = Math.max(Math.min(raw_daily, DAILY_MAX), DAILY_MIN);\n'
            f'  var under50 = {u50_js};\n'
            f'  var age50p = {a50_js};\n'
            # CQ-17: 별표1 '50세 이상 및 장애인' 열 — 장애인은 나이와 관계없이 50세 이상 구간 적용
            '  var table = ((age >= 50) || is_disabled >= 1) ? age50p : under50;\n'
            '  var benefit_days = table[table.length - 1].d;\n'
            '  for (var i = 0; i < table.length; i++) {\n'
            '    if (employment_months >= table[i].lo && employment_months < table[i].hi) {\n'
            '      benefit_days = table[i].d; break;\n'
            '    }\n'
            '  }\n'
            '  var total_benefit = daily_benefit * benefit_days;\n'
            '  out["daily_benefit"] = daily_benefit;\n'
            '  out["benefit_days"] = benefit_days;\n'
            '  out["total_benefit"] = total_benefit;\n'
            # UB-7: notices — 수급 가능 케이스에서만 상한/하한 안내 (180일 미만은 이미 return됨)
            '  if (raw_daily < DAILY_MIN) {\n'
            '    out.notices.push("평균임금의 60% 산정액(" + Math.round(raw_daily).toLocaleString() + "원)이 하한액(최저구직급여일액 " + DAILY_MIN.toLocaleString() + "원)보다 낮아 하한액이 적용됩니다 (고용보험법 제45조제4항·제46조 제2항).");\n'
            '  } else if (raw_daily > DAILY_MAX && DAILY_MIN > DAILY_MAX) {\n'
            '    out.notices.push("하한액(" + DAILY_MIN.toLocaleString() + "원)이 상한액(" + DAILY_MAX.toLocaleString() + "원)보다 높아 하한액이 적용됩니다 (고용보험법 제45조제4항·제46조 제2항).");\n'
            '  } else if (raw_daily > DAILY_MAX) {\n'
            '    out.notices.push("평균임금의 60% 산정액(" + Math.round(raw_daily).toLocaleString() + "원)이 상한액(" + DAILY_MAX.toLocaleString() + "원)을 초과하여 상한액이 적용됩니다 (고용보험법 시행령 제68조제1항).");\n'
            '  }\n'
            # UB-6: _formula — 케이스별(하한/상한/정상) 단계 표시
            '  var _ub_formula;\n'
            '  if (raw_daily < DAILY_MIN || (raw_daily > DAILY_MAX && DAILY_MIN > DAILY_MAX)) {\n'
            '    _ub_formula = "기초일액의 60% " + Math.round(raw_daily).toLocaleString() + "원 → 하한액 적용(" + DAILY_MIN.toLocaleString() + "원) → " + Math.round(daily_benefit).toLocaleString() + "원/일 × " + benefit_days + "일 = " + Math.round(total_benefit).toLocaleString() + "원";\n'
            '  } else if (raw_daily > DAILY_MAX) {\n'
            '    _ub_formula = "기초일액의 60% " + Math.round(raw_daily).toLocaleString() + "원 → 상한액 적용(" + DAILY_MAX.toLocaleString() + "원) → " + daily_benefit.toLocaleString() + "원/일 × " + benefit_days + "일 = " + Math.round(total_benefit).toLocaleString() + "원";\n'
            '  } else {\n'
            '    _ub_formula = "기초일액의 60% " + Math.round(raw_daily).toLocaleString() + "원/일 × " + benefit_days + "일 = " + Math.round(total_benefit).toLocaleString() + "원";\n'
            '  }\n'
            '  out._formula = _ub_formula;\n'
            # D167: 적용 기준 안내(이직일 기준 구간, 1일 8시간 하한 전제)
            '  out.notices.push((period.from ? period.from + " 이후 이직자 기준" + (separation_date ? "" : "(이직일 미입력 시 최신 기준)") + "으로 계산했습니다. " : "")'
            ' + (hours === 8 ? "하한액은 1일 소정근로시간 8시간 기준이며, 단시간 근로자는 소정근로시간에 비례해 낮아집니다."'
            ' : "하한액은 1일 소정근로시간 " + hours + "시간에 비례해 계산했습니다 (고용보험법 제45조제4항). 상한액은 근로시간에 따라 줄지 않습니다 (시행령 제68조제1항)."));\n'
            # CQ-17: 공식 기준 대조에서 확인한 안내 — 수급 요건 심사·근사치·연령 기준·장애인 열
            '  out.notices.push("실제 수급 여부는 이직일 이전 18개월간 피보험단위기간 180일 이상·비자발적 이직 등 요건을 고용센터가 심사해 정합니다 (고용보험법 제40조·제58조). 고용 개월 수는 180일을 약 6개월로 본 근사치입니다. 소정급여일수는 이직일 현재 만 나이와 피보험기간으로 정하며, 장애인은 나이와 관계없이 50세 이상 구간이 적용됩니다 (고용보험법 별표1).");\n'
            # AP-8.2: 화면의 계산 과정에 쓰는 값
            '  out._pay_rate = 0.6;\n'
            '  out._sixty = raw_daily;\n'
            '  out._daily_max = DAILY_MAX;\n'
            '  out._daily_min = DAILY_MIN;\n'
            '  out._hours = hours;\n'
            '  out._limit = daily_benefit > raw_daily ? 1 : daily_benefit < raw_daily ? 2 : 0;\n'
            '  out._over_50 = (age >= 50 || is_disabled >= 1) ? 1 : 0;\n'
            # AP-8.2: 이직 사유는 금액을 바꾸지 않고 안내만 한다(고용보험법 제58조). 2 = 스스로 그만둠
            '  if (Number(inputs["separation_reason"]) === 2) {\n'
            '    out.notices.push("스스로 그만둔 경우에는 원칙적으로 수급 자격이 제한됩니다 (고용보험법 제58조). 임금 체불 등 법령에서 정한 정당한 이직 사유에 해당하는지는 고용센터가 심사합니다 (시행규칙 제101조).");\n'
            '  }\n'
            '  return out;\n};\n'
            )
        )
    if str(calc.get("slug", "")) == "loan-repayment-calculator":
        return _loan_js()
    if str(calc.get("slug", "")) == "four-insurances":
        from datetime import date as _date
        fi_reg = (_registry().get("four-insurances") or {})
        ir = fi_reg.get("insurance_rates") or {}
        NP_RATE  = float(ir.get("np_rate",  0.0475))
        NP_MIN   = int(ir.get("np_min",   410000))
        NP_MAX   = int(ir.get("np_max",   6590000))
        HI_RATE  = float(ir.get("hi_rate",  0.03595))
        LTC_RATE = float(ir.get("ltc_rate", 0.1314))
        EI_RATE  = float(ir.get("ei_rate",  0.009))
        np_pct   = f"{NP_RATE  * 100:g}"
        hi_pct   = f"{HI_RATE  * 100:g}"
        ltc_pct  = f"{LTC_RATE * 100:g}"
        ei_pct   = f"{EI_RATE  * 100:g}"
        # CQ-17-08: 직장가입자 보수월액보험료 월 상·하한(노사 합계). 근로자 부담은 50%다.
        HI_MIN_TOTAL = _require_positive_int(
            ir.get("hi_min_premium", 20160), "four-insurances insurance_rates.hi_min_premium")
        HI_MAX_TOTAL = _require_positive_int(
            ir.get("hi_max_premium", 9183480), "four-insurances insurance_rates.hi_max_premium")
        if HI_MIN_TOTAL % 2 or HI_MAX_TOTAL % 2:
            raise ValueError("four-insurances 보험료 상·하한(노사 합계)은 근로자 50% 분담을 위해 짝수여야 함")
        HI_MIN, HI_MAX = HI_MIN_TOTAL // 2, HI_MAX_TOTAL // 2
        HI_SOURCE = str(ir.get("hi_premium_source") or "보건복지부고시 제2025-222호(2026-01-01 시행)")
        REF_YEAR = int(ir.get("reference_year", 2026))
        # 2027 장기요양 인상안(announced_not_applied)은 시행령 공포 전이라 계산에 쓰지 않는다.
        # 해당 연도 빌드(기준일 >= announced_effective_from)에서만 보류 안내를 붙인다.
        from .registry_loader import rate_as_of as _rate_as_of
        ltc_pending_note = None
        for _a in (fi_reg.get("announced_not_applied") or []):
            if _a.get("key") == "insurance_rates.ltc_rate" and _a.get("announced_effective_from"):
                if _rate_as_of() >= _date.fromisoformat(str(_a["announced_effective_from"])):
                    ltc_pending_note = (
                        f"장기요양보험료율 인상안(건강보험료의 {float(_a.get('announced_value', 0)) * 100:.2f}%)은 "
                        f"시행령 개정·공포 전이어서 현행 {ltc_pct}%로 계산했습니다. 시행령 공포 후 최신 기준을 확인하세요."
                    )
        basis_notice = (
            f"{REF_YEAR}년 기준 요율(국민연금 {np_pct}%, 건강보험 {hi_pct}%, 장기요양 건강보험료의 {ltc_pct}%, 고용보험 {ei_pct}%)로 계산했습니다. "
            f"국민연금 기준소득월액 상·하한({NP_MIN:,}원·{NP_MAX:,}원)은 2026년 7월~2027년 6월 고시 기준이며, "
            "2026년 6월 이전 귀속분은 종전 상·하한(400,000원·6,370,000원)이 적용됩니다. "
            f"건강보험 월 보험료는 최근 고시인 {HI_SOURCE} 기준(노사 합계 상한 {HI_MAX_TOTAL:,}원·하한 {HI_MIN_TOTAL:,}원)이며 근로자는 절반을 부담합니다(국민건강보험법 제69조제6항·시행령 제32조). "
            "장기요양보험료는 건강보험료에 비율을 곱해 산정하며, 2026년 11월분부터 비율을 소수점 다섯째 자리에서 반올림합니다(노인장기요양보험법 제9조제1항·부칙 제3조). "
            "요율과 상·하한은 매년 고시·시행령으로 바뀌므로 최신 기준을 확인하세요."
        )
        # ARCH-X2(D181): 법정 끝수 처리. 요율을 100만분율 정수로 바꿔 정수 연산으로 10원 미만을 버린다
        # (부동소수점 오차로 경계에서 10원이 틀어지는 것을 막음). 고용보험(D184): 고용보험기금은 국고금이므로
        # 국고금 관리법 제47조①(제2조·제3조, 고용보험법 제79조)에 따라 10원 미만을 버린다.
        def _ppm(rate: float) -> int:
            n = int(round(rate * 1_000_000))
            if abs(n / 1_000_000 - rate) > 1e-12:
                raise ValueError(f"four-insurances 요율 {rate}는 100만분율 정수로 표현되지 않음")
            return n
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
    if str(calc.get("slug", "")) == "real-estate-brokerage-fee":
        return _brokerage_js((_registry().get("real-estate-brokerage-fee") or {}).get("brokerage_rules"))
    if str(calc.get("slug", "")) == "jeonse-vs-monthly":
        return _rent_compare_js((_registry().get("jeonse-vs-monthly") or {}).get("rent_conversion_rules"))
    if str(calc.get("slug", "")) == "annual-leave-allowance":
        return _leave_allowance_js()
    if str(calc.get("slug", "")) == "annual-leave-remaining":
        return _leave_remaining_js()
    if str(calc.get("slug", "")) == "military-discharge-date":
        return _military_js((_registry().get("military-discharge-date") or {}).get("service_rules"))
    if str(calc.get("slug", "")) == "hourly-monthly-wage":
        return _wage_convert_js(_registry().get("hourly-monthly-wage") or {})
    if str(calc.get("slug", "")) == "bmi-calculator":
        return _bmi_js((_registry().get("bmi-calculator") or {}).get("bmi_rules"))
    if str(calc.get("slug", "")) == "육아휴직_급여_계산기":
        return _parental_js((_registry().get("육아휴직_급여_계산기") or {}).get("parental_leave_benefit"))
    if str(calc.get("slug", "")) == "연말정산_환급액_계산기":
        return _yearend_js()
    if str(calc.get("slug", "")) == "weekly-holiday-allowance":
        # CQ-17 P0: 주휴수당 전용 생성 경로 — 입력 선언/수식 계약을 고정하고
        # 1일 법정 8시간 기준(주 40시간 상한)과 최저임금 기준일을 Registry에서 읽는다.
        w_reg = (_registry().get("weekly-holiday-allowance") or {})
        w_rules = w_reg.get("compute_rules") or {}
        MIN_HOURS = int(w_rules.get("min_weekly_hours", 15))
        MIN_HOURS_LAW = str(w_rules.get("min_weekly_hours_law") or "근로기준법 제18조제3항")
        MIN_WAGE = _require_positive_int(w_rules.get("min_wage"), "주휴수당 최저임금(min_wage)")
        MIN_WAGE_YEAR = str(w_rules.get("min_wage_year") or "")
        MAX_HOURS = int(w_rules.get("max_weekly_hours", 40))
        AVERAGE_WEEKS = int(w_rules.get("average_period_weeks", 4))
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
    if str(calc.get("slug", "")) == "freelancer-tax-3p3":
        # CQ-17-05: 소득세와 지방소득세(소득세×10%)를 각각 계산해 10원 미만을 절사한 뒤
        # 합산한다(소득세법 제127조·제129조, 지방세법 제103조의13, 국고금 관리법 제47조, 지방회계법 제55조).
        # AP-7.2: 세율은 소득 지급일·소득 유형별 구간(withholding_periods)에서 고른다(법률 제22151호 부칙 제16조).
        fr_reg = (_registry().get("freelancer-tax-3p3") or {})
        wr = fr_reg.get("withholding_rules") or {}
        LOCAL_TAX_RATE = float(wr.get("local_tax_rate_of_income_tax", 0.10))
        ROUND_UNIT = int(wr.get("rounding_unit", 10))
        local_rate_pct = f"{LOCAL_TAX_RATE * 100:g}%"
        periods, default_idx = _fr_periods(fr_reg)
        periods_js = json.dumps([{"from": p["from"], "rates": p["rates"]} for p in periods], ensure_ascii=False)
        default_rate = periods[default_idx]["rates"]["1"]
        upcoming_notice = ""
        if default_idx + 1 < len(periods):
            nxt = periods[default_idx + 1]
            nxt_rate = nxt["rates"]["1"]
            upcoming_notice = (
                f"{nxt['from']} 이후 지급분은 일반 인적용역의 소득세율이 {nxt_rate * 100:g}%"
                f"(지방소득세 포함 {nxt_rate * (1 + LOCAL_TAX_RATE) * 100:g}%)로 바뀝니다. "
                "소득 지급일을 입력하면 그 날짜 기준으로 계산합니다 (소득세법 제129조 제1항 제3호, 법률 제22151호)."
            )
        return (
            _js_open()
            + _js_read("gross_income")
            + '  if (gross_income <= 0) { return null; }\n'
            + '  var income_type = Number(inputs["income_type"]) || 1;\n'
            + '  var payment_date = inputs["payment_date"] || "";\n'
            + f'  var PERIODS = {periods_js};\n'
            + f'  var period = PERIODS[{default_idx}];\n'
            + '  if (payment_date) {\n'
            + '    if (!/^\\d{4}-\\d{2}-\\d{2}$/.test(payment_date) || payment_date < PERIODS[0].from) { return null; }\n'
            + '    for (var pi = 0; pi < PERIODS.length; pi++) {\n'
            + '      if (payment_date >= PERIODS[pi].from) { period = PERIODS[pi]; }\n'
            + '    }\n'
            + '  }\n'
            + '  if (!period.rates.hasOwnProperty(income_type)) { return null; }\n'
            + _js_init_out()
            # 요율 변경 감지(pre_build_qa 8단계)가 읽을 수 있게 기본 구간·일반 유형 세율을 리터럴로 둔다.
            + f'  var INCOME_TAX_RATE = {json.dumps(default_rate)};\n'
            + '  INCOME_TAX_RATE = period.rates[income_type];\n'
            + f'  var LOCAL_TAX_RATE = {json.dumps(LOCAL_TAX_RATE)};\n'
            + f'  var ROUND_UNIT = {ROUND_UNIT};\n'
            + '  var rate_pct = Math.round(INCOME_TAX_RATE * 100) + "%";\n'
            + '  function floorToUnit(value, unit) {\n'
            + '    return Math.floor((value + 1e-9) / unit) * unit;\n'
            + '  }\n'
            + '  var income_tax = floorToUnit(gross_income * INCOME_TAX_RATE, ROUND_UNIT);\n'
            + '  var local_income_tax = floorToUnit(income_tax * LOCAL_TAX_RATE, ROUND_UNIT);\n'
            + '  var withholding = income_tax + local_income_tax;\n'
            + '  var net = gross_income - withholding;\n'
            + '  out["withholding_tax"] = withholding;\n'
            + '  out["net_income"] = net;\n'
            # AP-9.1: 결과에 나누어 보여 주는 값
            + '  out["income_tax"] = income_tax;\n'
            + '  out["local_income_tax"] = local_income_tax;\n'
            + '  out._rate = INCOME_TAX_RATE;\n'
            + '  out._local_rate = LOCAL_TAX_RATE;\n'
            + '  out._from = period.from;\n'
            + '  out._cut = ROUND_UNIT;\n'
            + '  out._old_case = period.from < PERIODS[PERIODS.length - 1].from ? 1 : 0;\n'
            + '  out._kept_case = !out._old_case && income_type !== 1 ? (income_type === 6 ? 2 : 1) : 0;\n'
            + '  out._zero_case = withholding === 0 ? 1 : 0;\n'
            + '  out.notices.push("원천징수액은 최종 세액이 아닙니다. 매년 5월 종합소득세 신고 시 실제 세액으로 정산됩니다 (소득세법 제127조).");\n'
            + '  out.notices.push("본 계산은 인적용역 사업소득 기준입니다. 근로소득이나 일시적 인적용역 기타소득(8.8%)에는 적용되지 않습니다. 인적용역 사업소득은 원천징수세액이 1,000원 미만이어도 원천징수합니다.");\n'
            + f'  out.notices.push("소득세(" + rate_pct + ")와 지방소득세(소득세의 {local_rate_pct})를 각각 계산한 뒤 {ROUND_UNIT}원 미만은 절사했습니다(국고금 관리법 제47조, 지방회계법 제55조).");\n'
            + '  out.notices.push(period.from + " 이후 지급분 기준" + (payment_date ? "" : "(지급일 미입력 시 최신 기준)") + "으로 계산했습니다. 세율은 소득을 실제로 지급한 날짜와 소득 유형에 따라 달라집니다 (소득세법 제129조 제1항 제3호).");\n'
            + (f'  if (!payment_date) {{ out.notices.push({json.dumps(upcoming_notice, ensure_ascii=False)}); }}\n' if upcoming_notice else '')
            + '  out._formula = "총수입 " + gross_income.toLocaleString() + "원 | 소득세 " + income_tax.toLocaleString() + "원(" + rate_pct + "·" + ROUND_UNIT + "원 미만 절사) + 지방소득세 " + local_income_tax.toLocaleString() + "원 = 원천징수 " + withholding.toLocaleString() + "원 | 실수령액 " + net.toLocaleString() + "원";\n'
            + '  return out;\n};\n'
        )
    if _compute_type(calc) == "date_based":   # 날짜 기반(입사일/퇴사일 → total_days)
        return (
            _js_open()
            + '  var s = new Date(inputs["start_date"]); var e = new Date(inputs["end_date"]);\n'
            # SP-3: 날짜 미입력/Invalid Date → null (입력 오류)
            + '  if (isNaN(s.getTime()) || isNaN(e.getTime())) { return null; }\n'
            + '  var total_days = Math.floor((e - s) / (1000*60*60*24));\n'
            # CQ-17-09: 퇴직일이 입사일과 같거나 앞서면 기간 오류 → null (0원 안내로 숨기지 않음)
            + '  if (total_days <= 0) { return null; }\n'
            + _js_read("wages_3m")
            + _js_read("annual_bonus")
            + _js_read("leave_pay")
            + _js_read("monthly_ordinary")
            # AP-9.1: 주 소정근로시간을 비우면 40시간으로 본다
            + '  var weekly_hours = Number(inputs["weekly_hours"]) || 40;\n'
            # SP-4: 임금 0 이하 → null (입력 오류)
            + '  if (wages_3m <= 0 || annual_bonus < 0 || leave_pay < 0 || monthly_ordinary < 0 || weekly_hours < 0) { return null; }\n'
            + _js_init_out()
            # SP-1: 계속근로 1년 미만 → 0원 + notice (근로자퇴직급여보장법 제4조·제8조)
            # D52-a(2026-12-14): 1년은 일수(365)가 아니라 달력으로 판단한다. end_date는 퇴직일
            # (마지막 근무일 다음 날)이므로 입사일의 1년 뒤 같은 날 이상이어야 1년이다.
            # 2/29 입사처럼 대응일이 없으면 민법 제160조 제3항대로 그 달 말일에 만료 → 다음 날(3/1)부터 충족.
            # 날짜 문자열은 UTC 자정으로 파싱되므로 UTC 기준으로 계산한다.
            + '  var _ay = s.getUTCFullYear() + 1, _am = s.getUTCMonth(), _ad = s.getUTCDate();\n'
            + '  var _mlast = new Date(Date.UTC(_ay, _am + 1, 0)).getUTCDate();\n'
            + '  var one_year = (_ad > _mlast) ? new Date(Date.UTC(_ay, _am + 1, 1)) : new Date(Date.UTC(_ay, _am, _ad));\n'
            + '  if (e < one_year) {\n'
            + '    out["severance_pay"] = 0;\n'
            + '    out["service_days"] = total_days;\n'
            + '    out._year_excluded = 1;\n'
            + '    out.notices.push("계속근로기간이 1년 미만이면 법정 퇴직금 지급 의무가 없습니다 (근로자퇴직급여 보장법 제4조·제8조). 다만 취업규칙이나 근로계약에서 지급하기로 한 경우에는 그에 따릅니다.");\n'
            + '    out._detail = [{label:"재직일수", value:total_days + "일 (1년 미만)"}];\n'
            + '    out._formula = total_days + "일 근무 — 계속근로 1년 미만으로 퇴직금 미발생";\n'
            # AP-9.1: 4주 평균 주 15시간 미만은 대상이 아니다(근로자퇴직급여 보장법 제4조제1항 단서)
            + '  } else if (weekly_hours < 15) {\n'
            + '    out["severance_pay"] = 0;\n'
            + '    out["service_days"] = total_days;\n'
            + '    out._hours_excluded = 1;\n'
            + '    out.notices.push("4주간을 평균하여 1주간의 소정근로시간이 15시간 미만인 근로자는 법정 퇴직금 대상이 아닙니다 (근로자퇴직급여 보장법 제4조). 일한 기간 중 일부만 15시간 미만이었다면 결과가 달라질 수 있습니다.");\n'
            + '    out._detail = [{label:"재직일수", value:total_days + "일"}];\n'
            + '    out._formula = "주 " + weekly_hours + "시간 근무 — 15시간 미만으로 퇴직금 미발생";\n'
            + '  } else {\n'
            # AP-9.1: 평균임금 산정기간 = 퇴직일 이전 3개월(근로기준법 제2조제1항제6호). 시작 달에 같은 날이 없으면
            # 고용노동부 퇴직금 계산기와 같게 2월은 3월 1일부터, 그 밖의 달은 말일부터 센다.
            + '    var _y = e.getUTCFullYear(), _m = e.getUTCMonth() - 3, _d = e.getUTCDate();\n'
            + '    var _last = new Date(Date.UTC(_y, _m + 1, 0));\n'
            + '    var from = _d <= _last.getUTCDate() ? new Date(Date.UTC(_y, _m, _d))\n'
            + '      : _last.getUTCMonth() === 1 ? new Date(Date.UTC(_y, _m + 1, 1)) : _last;\n'
            + '    var basis_days = Math.round((e - from) / (1000*60*60*24));\n'
            # 상여금과 연차수당은 12개월 중 3개월분(3/12)을 더한다. 1일 금액은 소수 둘째 자리로 올린다(고용노동부 퇴직금 계산기).
            # 소수 오차가 없도록 전(1/100원) 단위의 정수로 계산한다.
            + '    var avg_jeon = Math.ceil((wages_3m * 4 + annual_bonus + leave_pay) * 25 / basis_days);\n'
            # 통상임금 일급 = 월 통상임금 ÷ 월 기준시간 × 1일 소정근로시간(시행령 제6조제2항제4호·제3항). 주 40시간이면 209시간, 8시간
            + '    var h100 = Math.round(Math.min(weekly_hours, 40) * 100);\n'
            + '    var month_hours = Math.round(h100 * 73 / 1400);\n'
            + '    var ord_jeon = Math.ceil(monthly_ordinary * h100 / (5 * month_hours));\n'
            # 평균임금이 통상임금보다 적으면 통상임금을 평균임금으로 한다(근로기준법 제2조제2항)
            + '    var use_jeon = Math.max(avg_jeon, ord_jeon);\n'
            + '    var pay = Math.round(use_jeon * 3 * total_days / 3650);\n'
            + '    out["severance_pay"] = pay;\n'
            + '    out["average_daily"] = avg_jeon / 100;\n'
            + '    out["ordinary_daily"] = ord_jeon / 100;\n'
            + '    out["service_days"] = total_days;\n'
            + '    out["basis_days"] = basis_days;\n'
            + '    out._daily = use_jeon / 100;\n'
            + '    out._month_hours = month_hours;\n'
            + '    out._day_hours = h100 / 500;\n'
            + '    out._wage_total = wages_3m + (annual_bonus + leave_pay) / 4;\n'
            + '    out._extra = (annual_bonus + leave_pay) / 4;\n'
            + '    out._basis_from = from.toISOString().slice(0, 10);\n'
            + '    out._basis_to = new Date(e - 1000*60*60*24).toISOString().slice(0, 10);\n'
            + '    out._ordinary_case = monthly_ordinary <= 0 ? 2 : ord_jeon > avg_jeon ? 1 : 0;\n'
            + '    out._one_month_case = monthly_ordinary > 0 && wages_3m < monthly_ordinary * 2 ? 1 : 0;\n'
            + '    out._detail = [{label:"재직일수", value:total_days + "일"}];\n'
            + '    out._formula = out._daily.toLocaleString() + "원(1일 " + (ord_jeon > avg_jeon ? "통상임금" : "평균임금") + ") × 30일 × (" + total_days + "÷365) = " + pay.toLocaleString() + "원";\n'
            + '  }\n'
            + '  out.notices.push("퇴직금은 1일 평균임금 × 30일 × (재직일수 ÷ 365)로 계산합니다 (근로자퇴직급여 보장법 제8조). 1일 평균임금은 퇴직일 이전 3개월 동안의 임금 총액을 그 기간의 총일수로 나눈 금액이며, 통상임금보다 적으면 통상임금을 씁니다 (근로기준법 제2조).");\n'
            + '  out.notices.push("퇴직금은 지급사유가 발생한 날부터 14일 이내에 지급해야 합니다 (근로자퇴직급여 보장법 제9조).");\n'
            + '  out.notices.push("육아휴직, 출산휴가, 업무상 부상으로 쉰 기간, 수습 3개월 등이 퇴직 전 3개월에 있으면 그 기간과 임금을 빼고 평균임금을 계산합니다 (근로기준법 시행령 제2조). 이 계산기는 빼지 않습니다.");\n'
            + '  return out;\n};\n'
        )
    if str(calc.get("slug", "")) == "자동차_취등록세_계산기":
        return _car_tax_js((_registry().get("자동차_취등록세_계산기") or {}).get("acquisition_tax_rules"))
    if str(calc.get("slug", "")) == "연금저축_irp_세액공제_계산기":
        # IRP-04: IRP-01~03에서 확정된 공식(700만원/연소득×12% cap은 실제 법령에
        # 없음 — 소득세법 제59조의3 기준 600만/900만 한도, 총급여 5,500만원 기준
        # 15%/12% 2단계 세율)을 unemployment-benefit과 동일한 slug 격리 방식으로
        # 반영한다. 입력 validation은 공용 _compute_validation_js()를 그대로
        # 재사용해 Registry compute_rules(non_negative_inputs) 선언만으로 처리한다.
        slug = str(calc.get("slug", ""))
        # IRP Registry compute_rules는 비어있음(미등록). 비음수 입력 검증을 위해
        # _compute_validation_js에 직접 non_negative_inputs 규칙을 전달한다.
        # Registry 변경을 피하고 검증 계약만 확보한다.
        rules = {"non_negative_inputs": ["annual_income", "pension_contribution", "irp_contribution"]}
        validation = _compute_validation_js(rules, {})
        return (
            _js_open()
            + _js_read("annual_income")
            + _js_read("pension_contribution")
            + _js_read("irp_contribution")
            + _js_init_out()
            + validation
            + (
            '  var PENSION_CAP = 6000000;\n'
            '  var TOTAL_CAP = 9000000;\n'
            '  var INCOME_THRESHOLD = 55000000;\n'
            '  var pension_recognized = Math.min(pension_contribution, PENSION_CAP);\n'
            '  var deductible_amount = Math.min(pension_recognized + irp_contribution, TOTAL_CAP);\n'
            '  var tax_credit_rate = (annual_income <= INCOME_THRESHOLD) ? 0.15 : 0.12;\n'
            '  var estimated_tax_credit = deductible_amount * tax_credit_rate;\n'
            '  out["deductible_amount"] = deductible_amount;\n'
            '  out["estimated_tax_credit"] = estimated_tax_credit;\n'
            '  out._formula = "연금저축 " + pension_recognized.toLocaleString() + "원(한도 600만원 적용) + IRP "'
            ' + irp_contribution.toLocaleString() + "원 → 합산 인정액 " + deductible_amount.toLocaleString()'
            ' + "원(한도 900만원) × 적용 세액공제율 " + (tax_credit_rate * 100) + "%(총급여 5,500만원 기준) = "'
            ' + Math.round(estimated_tax_credit).toLocaleString() + "원";\n'
            '  return out;\n'
            )
            + _js_close()
        )
    if str(calc.get("slug", "")) == "irp-tax-credit-v2":
        # IRP-24: 저장소 구조(IRP-23) 재현성 검증을 위해 처음부터 새로 생성한
        # 계산기. Contract(build_contract)에 지정한 formula는 삼항 조건식(IfExp)을
        # 포함해 안전식 평가기가 거부하므로(_formula_valid=False, "허용되지 않은
        # 식: IfExp") 다른 다수 계산기(unemployment-benefit/four-insurances/
        # 자동차_취등록세_계산기/연금저축_irp_세액공제_계산기)와 동일한 slug 격리
        # 분기 방식으로 실제 계산 로직을 둔다. 법적 근거는 legal_master
        # income_tax_act_137(소득세법 제59조의3)과 동일 — 같은 실존 법령을
        # 인용하는 것이며 기존 IRP 코드/파일을 복사한 것이 아니다.
        slug = str(calc.get("slug", ""))
        # IRP Registry compute_rules는 비어있음(미등록). 비음수 입력 검증을 위해
        # _compute_validation_js에 직접 non_negative_inputs 규칙을 전달한다.
        # Registry 변경을 피하고 검증 계약만 확보한다.
        rules = {"non_negative_inputs": ["annual_income", "pension_contribution", "irp_contribution"]}
        validation = _compute_validation_js(rules, {})
        return (
            _js_open()
            + _js_read("annual_income")
            + _js_read("pension_contribution")
            + _js_read("irp_contribution")
            + _js_init_out()
            + validation
            + (
            '  var PENSION_ANNUAL_CAP = 6000000;\n'
            '  var COMBINED_ANNUAL_CAP = 9000000;\n'
            '  var HIGH_INCOME_LINE = 55000000;\n'
            '  var pension_capped = Math.min(pension_contribution, PENSION_ANNUAL_CAP);\n'
            '  var combined_raw = pension_capped + irp_contribution;\n'
            '  var combined_capped = Math.min(combined_raw, COMBINED_ANNUAL_CAP);\n'
            '  var credit_rate = (annual_income <= HIGH_INCOME_LINE) ? 0.15 : 0.12;\n'
            '  var credit_amount = combined_capped * credit_rate;\n'
            # IRP-25: Gemini REVIEW #2 — 입력액이 한도 초과로 조정된 경우 사용자에게
            # 명시적으로 알린다(기존에는 _formula 상세문구에만 "한도" 언급이 있었고
            # 눈에 띄는 notices 안내가 없었음 — four-insurances의 notices 패턴과 동일하게 추가).
            '  if (pension_contribution > PENSION_ANNUAL_CAP) {\n'
            '    out.notices.push("입력하신 연금저축 납입액(" + pension_contribution.toLocaleString() + "원)이 세액공제 인정 한도(연 600만원)를 초과하여 600만원까지만 인정됩니다 (소득세법 제59조의3).");\n'
            '  }\n'
            '  if (combined_raw > COMBINED_ANNUAL_CAP) {\n'
            '    out.notices.push("연금저축과 IRP 합산 인정액(" + combined_raw.toLocaleString() + "원)이 합산 한도(연 900만원)를 초과하여 900만원까지만 인정됩니다 (소득세법 제59조의3).");\n'
            '  }\n'
            '  out["deductible_amount"] = combined_capped;\n'
            '  out["estimated_tax_credit"] = credit_amount;\n'
            '  out._formula = "연금저축 인정액 " + pension_capped.toLocaleString() + "원(연 600만원 한도) + IRP "'
            ' + irp_contribution.toLocaleString() + "원 = 합산 " + combined_capped.toLocaleString()'
            ' + "원(연 900만원 한도) × 세액공제율 " + (credit_rate * 100) + "%(총급여 5,500만원 기준) = "'
            ' + Math.round(credit_amount).toLocaleString() + "원";\n'
            '  return out;\n'
            )
            + _js_close()
        )
    ins = _input_schema(calc)
    outs = _pj(calc.get("output_schema"), {})
    formula = _pj(calc.get("formula"), calc.get("formula", ""))
    fmap = _formula_map(formula, outs)
    reads = "".join(f'  var {n} = inputs["{n}"] || 0;\n' for n in ins.keys())

    slug = str(calc.get("slug", ""))
    rules = (_registry().get(slug) or {}).get("compute_rules") or {}
    validation = _compute_validation_js(rules, fmap) if rules else ""

    if validation:
        # 검증 블록 있음: reads → notices 초기화 → 검증 → 수식 → _formula → return
        out_key = next(iter(fmap))
        out_expr = _to_js(next(iter(fmap.values())))
        in_keys = list(ins.keys())
        # STEP 28-142: 이 특례는 weekly-holiday-allowance의 실제 수식 형태
        # ("시급 × (주당근로시간÷40×8)")를 그대로 박아둔 것이라, 입력 개수가
        # 우연히 2개라는 이유만으로 다른 계산기(예: bmi-calculator)에도 적용되면
        # 의미 없는 문구가 생성된다(STEP 28-141에서 확정). slug를 명시적으로
        # 확인해 이 계산기 전용으로만 적용한다 — 문구 자체는 한 글자도 바꾸지 않음.
        if len(in_keys) == 2 and slug == "weekly-holiday-allowance":
            # 기존 2-input 계산기(예: 주휴수당) 문구 그대로 유지 — 회귀 방지.
            formula_str = (f"{in_keys[0]}.toLocaleString() + '원 × (' "
                           f"+ {in_keys[1]} + '÷40×8) = ' "
                           f"+ Math.round({out_expr}).toLocaleString() + '원'")
        else:
            # STEP 28-7: 위 2-input 전용 문구("A × (B÷40×8)")는 특정 계산기의 실제
            # 수식 형태를 그대로 박아둔 것이라 입력 개수가 다르면 재사용할 수 없다.
            # 입력 개수/출력 개수에 관계없이 항상 안전하게 동작하도록, 실제 계산식과
            # 다른 가짜 수식을 만드는 대신 입력값·산출값을 라벨과 함께 그대로 나열한다
            # (다중 출력도 첫 번째만이 아니라 전부 포함).
            labels = _effective_labels(calc)
            in_join = (
                " + ', ' + ".join(f"'{_label(k, labels)}: ' + {k}.toLocaleString()" for k in in_keys)
                if in_keys else "''"
            )
            out_join = " + ', ' + ".join(
                f"'{_label(k, labels)}: ' + Math.round({_to_js(expr)}).toLocaleString()"
                for k, expr in fmap.items()
            )
            formula_str = f"({in_join}) + ' → ' + ({out_join})"
        # fmap의 모든 출력 key를 처리 (단일/다중 출력 공통)
        out_lines = "".join(
            f'  out["{k}"] = ({_to_js(expr)});\n' for k, expr in fmap.items()
        )
        body = (
            "  var out = {};\n"
            "  out.notices = [];\n"
            + validation
            + out_lines
            + f'  out._formula = {formula_str};\n'
        )
    else:
        body = "  var out = {};\n" + "".join(
            f'  out["{k}"] = ({_to_js(expr)});\n' for k, expr in fmap.items())

    return "window.computeResult = function(inputs){\n" + reads + body + "  return out;\n};\n"


def _compute_validation_js(rules: dict, fmap: dict) -> str:
    """compute_rules YAML → JS 검증 코드 블록 생성.
    양수(positive_inputs, <=0 거부) → 음수 금지(non_negative_inputs, <0 거부)
    → 필드별 최솟값(min_value, 미만 거부) → 최솟값(주 시간 등) 체크 → 최저임금 경고 순."""
    lines = []
    positive = rules.get("positive_inputs") or []
    if positive:
        cond = " || ".join(f"{n} <= 0" for n in positive)
        lines.append(f"  if ({cond}) {{ return null; }}\n")

    non_negative = rules.get("non_negative_inputs") or []
    if non_negative:
        cond = " || ".join(f"{n} < 0" for n in non_negative)
        lines.append(f"  if ({cond}) {{ return null; }}\n")

    min_value = rules.get("min_value") or {}
    if min_value:
        cond = " || ".join(f"{field} < {thr}" for field, thr in min_value.items())
        lines.append(f"  if ({cond}) {{ return null; }}\n")

    min_hours = rules.get("min_weekly_hours")
    min_hours_field = "weekly_hours"
    min_hours_law = rules.get("min_weekly_hours_law", "")
    if min_hours is not None:
        out_key = next(iter(fmap))
        notice_msg = (f"주 {min_hours}시간 미만 근무 시 주휴수당이 발생하지 않습니다"
                      + (f" ({min_hours_law})." if min_hours_law else "."))
        lines.append(
            f"  if ({min_hours_field} < {min_hours}) {{\n"
            f'    out["{out_key}"] = 0;\n'
            f'    out.notices.push("{notice_msg}");\n'
            f'    out._formula = "주 " + {min_hours_field} + "시간 미만({min_hours}시간 기준) — 주휴수당 미발생";\n'
            f"    return out;\n"
            f"  }}\n"
        )

    min_wage = rules.get("min_wage")
    min_wage_year = rules.get("min_wage_year", "")
    min_wage_field = rules.get("min_wage_field", "")
    if min_wage_field:
        min_wage = _require_positive_int(min_wage, "최저임금 기준값(min_wage)")
        label_str = f"{min_wage_year}년 최저임금({min_wage:,}원)" if min_wage_year else f"최저임금({min_wage:,}원)"
        lines.append(
            f"  if ({min_wage_field} < {min_wage}) {{\n"
            f'    out.notices.push("입력한 시급(" + {min_wage_field}.toLocaleString() + "원)이 {label_str}보다 낮습니다.");\n'
            f"  }}\n"
        )

    return "".join(lines)


def _formula_map(formula, output_schema) -> dict:
    if isinstance(formula, dict):
        return formula
    keys = list((output_schema or {}).keys())
    return {(keys[0] if keys else "result"): formula}


# ── 새 페이지 구조(AP-8.7) ─────────────────────────────────────────
def _display_of(calc: dict, js_only: bool = False):
    """검사를 통과한 표시 정의. 정의가 없는 계산기는 None(지금 화면 그대로).
    js_only: 입출력 항목이 없는 Registry 정보로 엔진만 확인할 때(modules/impact_recheck.py) 형식 검사를 건너뛴다.
    페이지를 만들 때는 generate_html이 언제나 검사한다."""
    from .page_display import load_display, validate_display
    slug = str(calc.get("slug", ""))
    display = load_display(slug)
    if display is None or (js_only and calc.get("input_schema") is None and calc.get("output_schema") is None):
        return display
    return validate_display(slug, display, _input_schema(calc), _pj(calc.get("output_schema"), {}),
                            str(calc.get("article_content") or ""))


# ── JS (design v2: 공통 컴포넌트 모듈 + 계산기별 computeResult) ────
def generate_js(calc: dict, cfg: dict = None) -> str:
    """script.js = 공통 컴포넌트 모듈 + 계산기별 computeResult() + Phase D 동적 설정.
    표시 정의가 있는 계산기(AP-8.7)는 동적 CTA·FAQ 대신 새 화면 동작과 SM_PAGE를 붙인다."""
    display = _display_of(calc, js_only=True)
    if display:
        from .page_display import basis_text, client_config
        page = json.dumps(client_config(display, basis_text(display["basis"])), ensure_ascii=False)
        return "".join([_read_assets_js(["page_v3.js"]), "\n\n", _compute_js(calc),
                        "\nwindow.SM_PAGE = ", page.replace("</", "<\\/"), ";\n"])
    parts = [_read_assets_js(), "\n\n", _compute_js(calc)]
    # Phase D-3: CTA Rule Engine 설정
    cta_js = _cta_rules_js(calc)
    if cta_js:
        parts.append("\n" + cta_js)
    # Phase D-4: Dynamic FAQ 설정
    faq_js = _dynamic_faq_js(calc)
    if faq_js:
        parts.append(faq_js)
    return "".join(parts)


# ── CSS (공개 계산기용 라이트 테마) ───────────────────────────────
def generate_css(calc: dict = None) -> str:
    """style.css = design_system.css(공식 마스터 시안). 모든 계산기 공통(UI 불변)."""
    p = _ASSETS / "design_system.css"
    css = p.read_text(encoding="utf-8") if p.exists() else ""
    if calc and _display_of(calc):   # AP-8.7
        css += (_ASSETS / "page_v3.css").read_text(encoding="utf-8")
    return css


# ── 섹션 빌더 ─────────────────────────────────────────────────────
def _result_html(calc):
    outs = _pj(calc.get("output_schema"), {})
    rows = "".join(f'<div class="r"><span>{_html.escape(_label(k))}</span>'
                   f'<strong id="out_{k}">-</strong></div>' for k in outs)
    return rows or '<div class="r"><span>결과</span><strong id="out_result">-</strong></div>'


def _faq_html(calc):
    faq = _pj(calc.get("faq"), [])
    if not isinstance(faq, list) or not faq:
        return "<p>등록된 FAQ가 없습니다.</p>"
    return "".join(
        f'<details><summary>{_html.escape(str(f.get("question", f.get("q",""))))}</summary>'
        f'<p>{_html.escape(str(f.get("answer", f.get("a",""))))}</p></details>'
        for f in faq if isinstance(f, dict))


def _explanation_html(calc):
    desc = _html.escape(calc.get("seo_desc") or calc.get("seo_description") or "")
    formula = calc.get("formula", "")
    parts = [f"<p>{desc}</p>"] if desc else []
    if formula:
        parts.append(f'<p class="sm-sub">계산식: <code>{_html.escape(str(formula))}</code></p>')
    return "".join(parts) or "<p>입력값을 넣고 계산하기를 누르세요.</p>"


def _related_html(calc):
    """site_mode에 따라 관련계산기/광고/공유/리포트 노출."""
    try:
        from . import site_mode_manager as SM
        ads, related = SM.is_ads_enabled(), SM.is_related_enabled()
        share, report = SM.is_share_enabled(), SM.is_report_enabled()
    except Exception:
        ads = related = share = report = False
    blocks = []
    if ads:
        blocks.append('<section class="sm-card"><div class="sm-ad">광고 영역 (AdSense)</div></section>')
    if related:
        blocks.append('<section class="sm-card sm-related"><h2>관련 계산기</h2>'
                      '<a href="../">CalcMate 계산기 모음 →</a></section>')
    if share:
        blocks.append('<section class="sm-card"><h2>공유</h2>'
                      '<a href="#" onclick="navigator.share&&navigator.share({title:document.title,url:location.href});return false">🔗 공유하기</a></section>')
    if report:
        blocks.append('<section class="sm-card"><h2>상세 리포트</h2>'
                      '<a href="#">📄 PDF 리포트 받기</a></section>')
    return "\n".join(blocks)


# ── 섹션 렌더 함수(show_*=False면 감싸는 태그 포함 전체 생략) ────────
# 원칙: HTML 생성 경로는 generate_html() 하나. 이 함수들은 조각만 반환하고
# generate_html이 플레이스홀더에 조립. show=True 산출물은 기존 템플릿과 byte 동일.
def render_adsense_slot(cfg: dict = None) -> str:
    if not _show_flags(cfg)["show_adsense"]:
        return ""
    return ('  <!-- [광고 슬롯 — 기본 숨김, 대시보드 show_adsense로만 노출] -->\n'
            '  <div class="sm-adsense"><!-- 애드센스 승인 후 활성화 --></div>')


# ── Phase D: Placeholder Engine ───────────────────────────────────────────────
_PH_SCHEMA_CACHE: dict = {}
_CTA_RULES_CACHE: dict = {}


def _load_yaml_cached(path: Path, cache: dict) -> dict:
    key = str(path)
    if key not in cache:
        try:
            cache[key] = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except Exception:
            cache[key] = {}
    return cache[key]


def _placeholder_schema(slug: str) -> dict:
    """계산기별 플레이스홀더 화이트리스트 반환 (expose/formatter/fallback)."""
    all_schemas = _load_yaml_cached(_DOCS_DIR / "placeholder_schemas.yaml", _PH_SCHEMA_CACHE)
    return all_schemas.get(str(slug)) or {}


def _cta_rules(slug: str) -> dict:
    """계산기별 CTA 규칙 반환 (default + rules 리스트)."""
    all_rules = _load_yaml_cached(_DOCS_DIR / "cta_rules.yaml", _CTA_RULES_CACHE)
    return all_rules.get(str(slug)) or {}


def _apply_article_placeholders(article_html: str, slug: str) -> str:
    """article_content 내 {variable} 패턴을 <span data-ph> 로 변환.

    3분기 규칙:
      - 변수 존재 + expose:true  → <span data-ph="var" data-fmt="fmt">fallback</span>
      - 변수 expose:false        → 빌드 오류 로그 + PLACEHOLDER_SECURITY 마킹
      - 변수 미정의(스키마 없음) → 빌드 오류 로그 + PLACEHOLDER_ERROR 마킹
    """
    schema = _placeholder_schema(slug)
    errors = []

    def _replace(m):
        var = m.group(1)
        if var not in schema:
            msg = f"[SP-8] PLACEHOLDER_ERROR: '{{{var}}}' not in schema for '{slug}'"
            _log.error(msg)
            errors.append(msg)
            return f'<span class="sm-ph-error">[PLACEHOLDER_ERROR:{var}]</span>'
        spec = schema[var]
        if not spec.get("expose", True):
            msg = f"[SP-8] PLACEHOLDER_SECURITY: '{{{var}}}' expose=false blocked in '{slug}'"
            _log.error(msg)
            errors.append(msg)
            return f'<span class="sm-ph-error">[PLACEHOLDER_SECURITY:{var}]</span>'
        fmt = str(spec.get("formatter", "text"))
        fallback = _html.escape(str(spec.get("fallback", var)))
        return (f'<span data-ph="{_html.escape(var)}" '
                f'data-fmt="{_html.escape(fmt)}">{fallback}</span>')

    result = re.sub(r'\{([A-Za-z_][A-Za-z0-9_]*)\}', _replace, article_html)
    if errors:
        _log.error("[Phase D] %d placeholder error(s) in '%s': %s", len(errors), slug, errors)
    return result


def _cta_rules_js(calc: dict) -> str:
    """window.SM_CTA_RULES — 계산기별 CTA 룰 JS 객체 생성 (D-3 Rule Engine)."""
    slug = str(calc.get("slug", ""))
    rules_data = _cta_rules(slug)
    if not rules_data:
        return ""
    return f"window.SM_CTA_RULES = {json.dumps(rules_data, ensure_ascii=False)};\n"


def _comma(n) -> str:
    return f"{int(n):,}"


def _dynamic_faq_js(calc: dict) -> str:
    """window.SM_DYNAMIC_FAQ — 계산기별 조건부 FAQ 항목 JS 객체 생성 (D-4).

    우선순위 (여러 조건 겹칠 때):
      1 = 법적 예외 (수급불가 케이스)
      2 = 상한/하한 적용
      3 = 결과 관련 (환급/추가납부/발생/미발생)
      4 = 일반 (정적 FAQ — JS 불필요, HTML에 이미 있음)

    STEP 28-20: 문구 안의 법정수치(구직급여 상한/국민연금 상·하한)는 SSOT
    (legal_basis.master.yaml, _registry() 경유)에서 읽어온다 — 하드코딩 폴백은
    SSOT 조회 실패 시에만 사용된다.
    """
    slug = str(calc.get("slug", ""))
    reg = _registry()
    ub_cap = _ub_cap_text(reg.get(slug) or {}) if slug == "unemployment-benefit" else ""
    fi_reg = reg
    if slug == "연말정산_환급액_계산기":    # 계산과 같은 귀속연도 기준(D63-A)
        from .registry_loader import load_registry, tax_year_rates_as_of
        fi_reg = load_registry(as_of=tax_year_rates_as_of(reg.get(slug) or {}))
    fi_rates = (fi_reg.get("four-insurances") or {}).get("insurance_rates") or {}
    np_max = _comma(fi_rates.get("np_max", 6590000))
    np_min = _comma(fi_rates.get("np_min", 410000))
    hi_max = _comma(fi_rates.get("hi_max_premium", 9183480) // 2)
    hi_min = _comma(fi_rates.get("hi_min_premium", 20160) // 2)
    faq_map = {
        "weekly-holiday-allowance": [
            {"priority": 1, "condition": "outputs.weekly_holiday_pay === 0 && (outputs.notices||[]).length > 0",
             "q": "주 15시간 미만인데 주휴수당이 0원인 이유는?",
             "a": "주휴수당은 1주 소정 근로시간이 15시간 이상인 근로자에게만 발생합니다 (근로기준법 제18조제3항). "
                  "주 15시간 미만 근로자는 주휴수당 지급 의무가 없습니다."},
            {"priority": 3, "condition": "outputs.weekly_holiday_pay > 0",
             "q": "계산된 주휴수당이 실제 지급액과 다를 수 있나요?",
             "a": "본 계산기는 법정 기준으로 산출한 예상치입니다. 실제 지급액은 근로계약서 내용 및 사업장 규정에 따라 달라질 수 있습니다."},
        ],
        "severance-pay": [
            {"priority": 1, "condition": "outputs.severance_pay === 0 && (outputs.notices||[]).length > 0",
             "q": "1년 미만 근무라서 퇴직금이 0원인 이유는?",
             "a": "근로자퇴직급여보장법 제8조에 따라 계속근로기간이 1년 미만인 경우 퇴직금 지급 의무가 없습니다. "
                  "1년 이상 근무 후 퇴직 시 퇴직금이 발생합니다."},
            {"priority": 3, "condition": "outputs.severance_pay > 0",
             "q": "퇴직금 수령 후 실업급여도 받을 수 있나요?",
             "a": "퇴직금과 실업급여는 별개입니다. 퇴직금을 수령한 후에도 고용보험 수급 자격을 충족하면 실업급여를 신청할 수 있습니다."},
        ],
        "annual-leave-allowance": [
            {"priority": 2, "condition": "inputs.unused_days > 25",
             "q": "미사용 연차가 25일을 초과한 경우 수당은 어떻게 계산하나요?",
             "a": "근로기준법 제60조 제4항에 따라 법정 연차는 최대 25일까지 인정됩니다. "
                  "25일 초과분은 취업규칙이나 단체협약에 따른 약정 연차이므로 별도 규정을 확인하세요."},
            {"priority": 3, "condition": "outputs.annual_leave_allowance > 0",
             "q": "연차수당을 받을 때 세금이 공제되나요?",
             "a": "연차수당은 근로소득에 해당하므로 소득세와 4대보험이 공제됩니다. 실수령액은 세후 금액으로 계산하세요."},
        ],
        "unemployment-benefit": [
            # D169/CQ-17: 0원·안내 유무로 상태를 추론하지 않는다 — CTA(docs/cta_rules.yaml, D168)와 같은 판정.
            #   수급요건 미충족 = employment_months < 6 (computeResult가 이직일 구간 판정보다 먼저 판정)
            {"priority": 1, "condition": "outputs.total_benefit === 0 && inputs.employment_months < 6",
             "q": "피보험단위기간 6개월 미만이라 실업급여를 받을 수 없나요?",
             "a": "고용보험법 제40조에 따라 이직 전 18개월 이내에 피보험단위기간이 합산 180일(약 6개월) 이상이어야 구직급여를 수급할 수 있습니다. "
                  "복수의 직장에서 근무한 기간을 합산할 수 있습니다."},
            # D169: 상·하한이 실제로 적용됐다는 안내("…적용됩니다")에만 반응한다. D167의 "하한액은 1일 소정근로시간
            #   8시간 기준…" 안내는 적용 여부와 무관하므로 제외(정상 계산 상태의 기존 FAQ 동작 유지).
            {"priority": 2, "condition": "(outputs.notices||[]).some(function(n){return (n.indexOf('상한')>=0 || n.indexOf('하한')>=0) && n.indexOf('적용됩니다')>=0;})",
             "q": "구직급여 상한액/하한액이 적용됐는데 왜 그런가요?",
             "a": f"구직급여는 1일 상한액({ub_cap})과 하한액(최저임금의 80%)이 법으로 정해져 있습니다(고용보험법 제46조). "
                  "실제 임금과 무관하게 이 범위 내에서 지급됩니다."},
            {"priority": 3, "condition": "outputs.total_benefit > 0",
             "q": "실업급여는 언제부터 받을 수 있나요?",
             "a": "퇴직 후 고용센터에 수급자격 신청(워크넷 구직 등록 후)을 하면 약 7~14일의 처리 기간 이후 지급이 시작됩니다. "
                  "자발적 퇴사는 원칙적으로 실업급여 수급이 불가합니다."},
        ],
        "four-insurances": [
            {"priority": 2, "condition": "(outputs.notices||[]).some(function(n){return n.indexOf('상한')>=0 || n.indexOf('하한')>=0;})",
             "q": "국민연금 기준소득월액 상한/하한이 적용됐는데 왜 그런가요?",
             "a": f"국민연금은 기준소득월액에 상한({np_max}원)과 하한({np_min}원)이 있습니다(국민연금법 시행령 제5조). "
                  "실제 월급과 무관하게 이 범위 내에서 보험료가 산정됩니다."},
            {"priority": 3, "condition": "outputs.total > 0",
             "q": "사업주가 부담하는 4대보험료는 얼마인가요?",
             "a": "사업주는 근로자와 동일하게 국민연금·건강보험·고용보험을 분담합니다. "
                  "산재보험은 사업주가 100% 부담하며 근로자 공제 없습니다."},
        ],
        "연말정산_환급액_계산기": [
            {"priority": 2, "condition": "(outputs.notices||[]).some(function(n){return n.indexOf('상한')>=0 || n.indexOf('하한')>=0;})",
             "q": "4대보험료에도 상한과 하한이 있나요?",
             "a": f"국민연금은 기준소득월액 하한({np_min}원)과 상한({np_max}원) 사이에서 계산합니다. "
                  f"건강보험은 근로자가 내는 월 보험료에 하한({hi_min}원)과 상한({hi_max}원)이 있습니다. "
                  "고용보험에는 상한과 하한이 없습니다."},
            {"priority": 3, "condition": "outputs.estimated_refund > 0",
             "q": "환급금은 언제 받을 수 있나요?",
             "a": "2월 말 연말정산 완료 후 3월 급여일에 환급금이 지급되는 것이 일반적입니다. "
                  "회사마다 지급 시기가 다를 수 있으며, 직접 신고한 경우 5월 종합소득세 신고 후 환급됩니다."},
            {"priority": 3, "condition": "outputs.estimated_refund < 0",
             "q": "추가납부액을 줄이려면 어떻게 해야 하나요?",
             "a": "연금저축·IRP·의료비·교육비·기부금 등 세액공제 항목을 최대한 활용하면 결정세액을 낮출 수 있습니다. "
                  "연간 계획적인 공제 항목 관리가 중요합니다."},
        ],
    }
    items = faq_map.get(slug, [])
    if not items:
        return ""
    # AP-7.13: 본문에 쓰지 못하게 등록한 문구는 이 FAQ에도 쓰지 못한다(빌드 중단).
    from modules.law_ssot import get_forbidden_in_content
    text = " ".join(f"{i['q']} {i['a']}" for i in items)
    bad = sorted({f["value"] for f in get_forbidden_in_content(slug) if f["value"] in text})
    if bad:
        raise ValueError(f"{slug}: 조건부 FAQ에 금지 문구가 있습니다: {', '.join(bad)}")
    return f"window.SM_DYNAMIC_FAQ = {json.dumps(items, ensure_ascii=False)};\n"


# ── Phase E: SEO · Analytics · 수익화 ────────────────────────────────────────

# E-1/E-4 내부링크: 계산기 키워드 → (상대 href, 앵커 텍스트 변형 리스트)
_INTERNAL_LINK_MAP = {
    "weekly-holiday-allowance": (
        "../weekly-holiday-allowance/",
        ["주휴수당 계산기", "주휴수당 계산", "주휴수당 자동 계산"],
    ),
    "severance-pay": (
        "../severance-pay/",
        ["퇴직금 계산기", "퇴직금 계산", "퇴직금 자동 산정"],
    ),
    "annual-leave-allowance": (
        "../annual-leave-allowance/",
        ["연차수당 계산기", "연차수당 계산", "연차수당 자동 산정"],
    ),
    "unemployment-benefit": (
        "../unemployment-benefit/",
        ["실업급여 계산기", "구직급여 계산", "실업급여 자동 계산"],
    ),
    "four-insurances": (
        "../four-insurances/",
        ["4대보험 계산기", "4대보험료 계산", "4대보험 자동 계산"],
    ),
    "연말정산_환급액_계산기": (
        "../연말정산_환급액_계산기/",
        ["연말정산 계산기", "연말정산 환급액 계산", "연말정산 시뮬레이션"],
    ),
    "육아휴직_급여_계산기": (
        "../육아휴직_급여_계산기/",
        ["육아휴직 급여 계산기", "육아휴직 급여 계산", "육아휴직 급여 시뮬레이션"],
    ),
}

# 키워드 → slug 매핑 (길이 내림차순: 긴 키워드 우선 매칭)
_KW_SLUG = [
    ("주휴수당", "weekly-holiday-allowance"),
    ("연차수당", "annual-leave-allowance"),
    ("실업급여", "unemployment-benefit"),
    ("구직급여", "unemployment-benefit"),
    ("4대보험", "four-insurances"),
    ("연말정산", "연말정산_환급액_계산기"),
    ("육아휴직", "육아휴직_급여_계산기"),
    ("퇴직금", "severance-pay"),
]

# _SLUG_ORDER 제거 (P2-2-C) — _auto_internal_links가 _INTERNAL_LINK_MAP에서 직접 도출.


def _auto_internal_links(html: str, cur_slug: str, site_url: str = "") -> str:
    """article_content HTML에서 자매 계산기 첫 출현 키워드를 내부링크로 변환.

    규칙:
      - 현재 계산기 자기 자신 제외
      - 각 타겟 계산기는 첫 출현만 링크 (중복 방지)
      - 기존 <a>…</a> 내부 텍스트는 건드리지 않음
      - 앵커 텍스트는 소스 슬러그 인덱스 기반으로 다양화
    """
    src_idx = list(_INTERNAL_LINK_MAP).index(cur_slug) if cur_slug in _INTERNAL_LINK_MAP else 0
    linked: set = set()
    in_anchor = 0
    base = site_url.rstrip("/") if site_url else ""

    tokens = re.split(r'(<[^>]+>)', html)
    result = []
    for token in tokens:
        if token.startswith('<'):
            tag_lower = token.lower().lstrip('<').split()[0] if token.lstrip('<') else ''
            if tag_lower == 'a':
                in_anchor += 1
            elif tag_lower == '/a':
                in_anchor = max(0, in_anchor - 1)
            result.append(token)
        elif in_anchor > 0:
            result.append(token)
        else:
            for kw, slug in _KW_SLUG:
                if slug == cur_slug or slug in linked or kw not in token:
                    continue
                href_rel, variants = _INTERNAL_LINK_MAP[slug]
                href = f"{base}/{slug}/" if base else href_rel
                anchor = _html.escape(variants[src_idx % len(variants)])
                linked.add(slug)
                # kw 바로 뒤에 " 계산기"가 오면 함께 소비해 anchor 중복 방지
                kw_ext = kw + " 계산기"
                match_kw = kw_ext if kw_ext in token else kw
                token = token.replace(
                    match_kw,
                    f'<a href="{_html.escape(href)}" class="sm-internal-link">{anchor}</a>',
                    1,
                )
            result.append(token)
    return "".join(result)


def _render_ga4_script(cfg: dict = None) -> str:
    """E-1: GA4 gtag.js 스크립트 블록. GA4_MEASUREMENT_ID 미설정 시 빈 문자열."""
    ga4_id = str((cfg or {}).get("GA4_MEASUREMENT_ID", ""))
    if not ga4_id:
        return ""
    return (
        f'<script async src="https://www.googletagmanager.com/gtag/js?id={_html.escape(ga4_id)}"></script>\n'
        f'<script>window.dataLayer=window.dataLayer||[];'
        f'function gtag(){{dataLayer.push(arguments);}}'
        f'gtag("js",new Date());gtag("config","{_html.escape(ga4_id)}");</script>'
    )


def render_canonical(calc: dict, cfg: dict = None) -> str:
    site_url = str((cfg or {}).get("SITE_URL", "https://salarymate.github.io"))
    slug = str(calc.get("slug", ""))
    if not slug:
        return ""
    return f'<link rel="canonical" href="{site_url.rstrip("/")}/{slug}/">'


def render_json_ld(calc: dict, cfg: dict = None) -> str:
    """E-3: JSON-LD 구조화 데이터 (FAQPage + Organization + BreadcrumbList).
    Rich Results Test 통과 기준으로 생성."""
    site_url = str((cfg or {}).get("SITE_URL", "https://salarymate.github.io"))
    slug = str(calc.get("slug", ""))
    name = calc.get("name", "계산기")
    category = calc.get("category", "계산기")
    faq = _pj(calc.get("faq"), [])

    schemas = []

    # ① FAQPage (FAQ 항목이 있을 때만)
    if isinstance(faq, list) and faq:
        entities = []
        for f in faq:
            if not isinstance(f, dict):
                continue
            q = str(f.get("question", f.get("q", "")))
            a = str(f.get("answer",   f.get("a", "")))
            if q and a:
                entities.append({"@type": "Question", "name": q,
                                  "acceptedAnswer": {"@type": "Answer", "text": a}})
        if entities:
            schemas.append({"@context": "https://schema.org", "@type": "FAQPage",
                             "mainEntity": entities})

    # ② Organization
    schemas.append({
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "CalcMate",
        "url": site_url,
        "description": "CalcMate — 실생활 계산기 모음. 필요한 계산을 쉽고 빠르게, 한곳에서 확인하세요.",
    })

    # ③ BreadcrumbList
    calc_url = f"{site_url.rstrip('/')}/{slug}/"
    schemas.append({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "CalcMate", "item": site_url},
            {"@type": "ListItem", "position": 2, "name": category,
             "item": f"{site_url}/#calculators"},
            {"@type": "ListItem", "position": 3, "name": name, "item": calc_url},
        ],
    })

    blocks = []
    for schema in schemas:
        blocks.append(
            '<script type="application/ld+json">\n'
            + json.dumps(schema, ensure_ascii=False, indent=2)
            + '\n</script>'
        )
    return "\n".join(blocks)


def render_adsense_slot_2(cfg: dict = None) -> str:
    """E-6: 2번째 AdSense 슬롯 — 관련글/관련계산기 이후(페이지 하단). CLS 방지 min-height 확보."""
    if not _show_flags(cfg)["show_adsense"]:
        return ""
    return ('  <!-- [광고 슬롯 2 — 페이지 하단, E-6 배치 최적화] -->\n'
            '  <div class="sm-adsense sm-adsense-2"><!-- 애드센스 승인 후 활성화 --></div>')


def render_article(calc: dict, cfg: dict = None) -> str:
    if not _show_flags(cfg)["show_article"]:
        return ""
    name = calc.get("name", "계산기")
    desc = calc.get("seo_description") or calc.get("seo_desc") or f"{name} 자동 계산"
    slug = str(calc.get("slug", ""))
    article = str(calc.get("article_content", "") or "") \
        or f"<h2>{_html.escape(name)}</h2><p>{_html.escape(desc)}</p>"
    # Phase D-1/D-2: {variable} → <span data-ph> 변환 (빌드 시 유효성 검증 포함)
    article = _apply_article_placeholders(article, slug)
    # E-4: 자매 계산기 내부링크 자동화 + 앵커 텍스트 다양화
    article = _auto_internal_links(article, slug, str((cfg or {}).get("SITE_URL", "")))
    return ('  <!-- ⑧ 본문 -->\n'
            '  <section class="sm-card sm-article">\n'
            f'    {article}\n'
            '  </section>')


def render_cpa_slot(cfg: dict = None) -> str:
    if not _show_flags(cfg)["show_cpa"]:
        return ""
    return ('  <!-- [CPA 슬롯 — 기본 숨김, 대시보드 show_cpa로만 노출] -->\n'
            '  <div class="sm-cpa"><!-- 수익화 단계 2 이후 활성화 --></div>')


# ── Phase C: 추가 섹션 렌더 함수 ──────────────────────────────────
_CTA1 = {
    "weekly-holiday-allowance":  ("연차수당도 계산해 보기",   "/annual-leave-allowance/"),
    "severance-pay":             ("실업급여도 계산해 보기",   "/unemployment-benefit/"),
    "unemployment-benefit":      ("퇴직금도 계산해 보기",     "/severance-pay/"),
    "four-insurances":           ("주휴수당도 계산해 보기",   "/weekly-holiday-allowance/"),
    "annual-leave-allowance":    ("연차잔여일도 계산해 보기", "/annual-leave-remaining/"),
    "육아휴직_급여_계산기":      ("실업급여도 확인해 보기",   "/unemployment-benefit/"),
    "연말정산_환급액_계산기":    ("4대보험도 계산해 보기",    "/four-insurances/"),
    "freelancer-tax-3p3":        ("연말정산도 계산해 보기",   "/연말정산_환급액_계산기/"),
    "annual-leave-remaining":    ("연차수당도 계산해 보기",   "/annual-leave-allowance/"),
    "loan-repayment-calculator": ("자동차 취득세도 계산해 보기", "/자동차_취등록세_계산기/"),
}


def render_result_cta(calc: dict, cfg: dict = None) -> str:
    """결과 카드 내 CTA — CA-CTA-1 확정 매핑표 기준 (slug 정확 일치)."""
    slug = str(calc.get("slug", ""))
    _base = str((cfg or {}).get("SITE_URL", "")).rstrip("/")
    def _u(path): return f"{_base}{path}" if _base else path
    cta1 = _CTA1.get(slug)
    if cta1:
        label, path = cta1
        links = [(label, _u(path)), ("전체 계산기 보기", _u("/"))]
        text = label
    else:
        links = [("전체 계산기 보기", _u("/"))]
        text = "더 알아보기"
    link_html = "".join(
        f'<a class="sm-result-cta-link" href="{_html.escape(href)}">{_html.escape(lbl)}</a>'
        for lbl, href in links
    )
    return (
        '    <div id="sm-result-cta" class="sm-result-cta">\n'
        f'      <p class="sm-result-cta-text">{_html.escape(text)}</p>\n'
        f'      <div class="sm-result-cta-links">{link_html}</div>\n'
        '    </div>'
    )


def render_inline_cta(calc: dict, cfg: dict = None) -> str:
    """본문 중간 CTA (Article 섹션 직후)."""
    if not _show_flags(cfg).get("show_article", True):
        return ""
    name = calc.get("name", "계산기")
    short = name.replace(" 계산기", "").replace("계산기", "").strip() or name
    return (
        '  <!-- Phase C: 본문 중간 CTA -->\n'
        '  <div class="sm-inline-cta">\n'
        f'    <p class="sm-inline-cta-title">지금 바로 {_html.escape(short)} 계산해 보세요</p>\n'
        '    <p class="sm-inline-cta-sub">무료 · 회원가입 불필요 · 결과 즉시 확인</p>\n'
        '    <a class="sm-inline-cta-btn" href="#" '
        'onclick="window.scrollTo({top:0,behavior:\'smooth\'});return false;">'
        '계산 바로 하기 ↑</a>\n'
        '  </div>'
    )


def render_related_posts(calc: dict, cfg: dict = None) -> str:
    """관련 글 카드 섹션 — V1: 블로그 미운영, 섹션 비활성."""
    return ""
    slug = str(calc.get("slug", ""))  # noqa: F401 — V2 활성화 시 아래 로직 복원
    posts = _RELATED_POSTS.get(slug, [])
    if not posts:
        return ""
    items = "".join(
        f'      <a class="sm-post-card" href="{_html.escape(p["href"])}">\n'
        f'        <span class="sm-post-tag">{_html.escape(p["tag"])}</span>\n'
        f'        <p class="sm-post-title">{_html.escape(p["title"])}</p>\n'
        f'        <p class="sm-post-desc">{_html.escape(p["desc"])}</p>\n'
        f'      </a>\n'
        for p in posts
    )
    return (
        '  <!-- Phase C: 관련 글 -->\n'
        '  <section class="sm-card" id="related-posts-card">\n'
        '    <h2 class="sm-card-title">관련 글</h2>\n'
        '    <div class="sm-posts-grid">\n'
        f'{items}'
        '    </div>\n'
        '  </section>'
    )


def render_top_nav(cfg: dict = None) -> str:
    """계산기 상세 페이지 상단(Hero) 홈/계산기 목록 링크.
    404 페이지(site_generator.generate_404)와 동일한 경로 관례(SITE_URL/, SITE_URL/#calculators)를 재사용."""
    site_url = str((cfg or {}).get("SITE_URL", "")).rstrip("/")
    home_url = f"{site_url}/" if site_url else "/"
    list_url = f"{site_url}/#calculators" if site_url else "/#calculators"
    return (
        '    <nav class="sm-hero-nav" aria-label="사이트 내비게이션">\n'
        f'      <a class="sm-hero-nav-link" href="{_html.escape(home_url)}">홈</a>\n'
        f'      <a class="sm-hero-nav-link" href="{_html.escape(list_url)}">계산기 목록</a>\n'
        '    </nav>'
    )


# STEP 28-10: Footer 문구 범용화 — _NOTICE_BY_SLUG(line 49)와 동일 원칙.
# 여기 없는 slug는 아래 fallback(기존 노무 문구) 그대로 사용해 다른 계산기에는
# 전혀 영향 없다. 실제 문구 콘텐츠 확정은 별도 콘텐츠 STEP에서 진행 — 이번엔
# override 가능한 구조만 추가하고 각 dict는 비워 둔다(기존 표시 문구 그대로 유지).
_FOOTER_CTA_TITLE_BY_SLUG: dict = {}
_FOOTER_CTA_SUB_BY_SLUG: dict = {}
# STEP 28-178: fallback("본 계산기는 참고용이며 실제 지급액과 다를 수 있습니다.")이
# 급여·노무 도메인 문구라 비급여 계산기(건강/부동산/세금/병역)에 부적절하게 노출되던
# 문제 수정. 급여·노무·보험 계산기는 여기 추가하지 않아 기존 문구를 그대로 유지한다.
_FOOTER_DISCLAIMER_BY_SLUG: dict = {
    "bmi-calculator": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "hourly-monthly-wage": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "jeonse-vs-monthly": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "annual-leave-remaining": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "military-discharge-date": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "real-estate-brokerage-fee": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "freelancer-tax-3p3": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    # 세금/정부혜택 도메인 — 근로계약 fallback 방지
    "자동차_취등록세_계산기": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "연금저축_irp_세액공제_계산기": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    "irp-tax-credit-v2": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    # 기존 계산기 누락 보완 — 노동/급여/복지 도메인 기존 문구 유지
    "annual-leave-allowance": "본 계산 결과는 참고용이며, 실제 연차수당은 통상임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "four-insurances": "본 계산 결과는 참고용이며, 실제 공제액은 매년 고시되는 보험료율 및 관련 법령에 따라 달라질 수 있습니다.",
    "weekly-holiday-allowance": "본 계산 결과는 참고용이며, 실제 주휴수당은 소정근로시간 및 관련 법령에 따라 달라질 수 있습니다.",
    "severance-pay": "본 계산 결과는 참고용이며, 실제 퇴직금은 평균임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "unemployment-benefit": "본 계산 결과는 참고용이며, 실제 수급액은 이직 사유·수급자격 판정 및 관련 법령에 따라 달라질 수 있습니다.",
    # 비노동 계산기 오염 방지
    "연말정산_환급액_계산기": "본 계산 결과는 참고용이며, 실제 환급액(또는 납부액)은 소득·공제 항목 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "육아휴직_급여_계산기": "본 계산 결과는 참고용이며, 정확한 정보는 관련 기관 또는 전문가에게 확인하시기 바랍니다.",
    # 금융/대출 도메인 — 근로계약 fallback 방지
    "loan-repayment-calculator": "본 계산 결과는 참고용이며, 실제 상환 조건은 금융기관별 상품 약관 및 관련 법령에 따라 달라질 수 있습니다.",
}


def render_footer_cta(calc: dict, cfg: dict = None) -> str:
    """페이지 하단 CTA (전체 계산기 목록 및 주요 링크)."""
    site_url = str((cfg or {}).get("SITE_URL", "")).rstrip("/")
    home_url = site_url or "/"
    slug = str((calc or {}).get("slug", ""))
    title = _FOOTER_CTA_TITLE_BY_SLUG.get(slug, "CalcMate — 실생활 계산기 모음")
    sub = _FOOTER_CTA_SUB_BY_SLUG.get(slug, "필요한 계산을 쉽고 빠르게, 한곳에서 확인하세요.")
    return (
        '  <!-- Phase C: 페이지 하단 CTA -->\n'
        '  <div class="sm-footer-cta">\n'
        f'    <p class="sm-footer-cta-title">{_html.escape(title)}</p>\n'
        f'    <p class="sm-footer-cta-sub">{_html.escape(sub)}</p>\n'
        '    <div class="sm-footer-cta-links">\n'
        f'      <a class="sm-footer-cta-link" href="{home_url}">전체 계산기</a>\n'
        f'      <a class="sm-footer-cta-link" href="{home_url}">다른 계산기 보기</a>\n'
        '    </div>\n'
        '  </div>'
    )


def render_site_footer(calc: dict = None, cfg: dict = None) -> str:
    """사이트 공용 footer — 사이트 5페이지와 동일 구조."""
    u = str((cfg or {}).get("SITE_URL", "")).rstrip("/")
    slug = str((calc or {}).get("slug", ""))
    disclaimer = _FOOTER_DISCLAIMER_BY_SLUG.get(slug, "본 계산기는 참고용이며 실제 지급액과 다를 수 있습니다.")
    _ls = "font-size:13px;color:var(--c-text-sub);text-decoration:none"
    links = "".join(
        f'<a href="{u}{path}" style="{_ls}">{label}</a>'
        for path, label in [
            ("/about/", "소개"),
            ("/privacy/", "개인정보처리방침"),
            ("/terms/", "이용약관"),
            ("/contact/", "문의하기"),
        ]
    )
    return (
        '\n  <!-- ⑫ Footer -->\n'
        '  <footer style="text-align:center;padding-top:var(--sp-3);'
        'border-top:1px solid var(--c-border);margin-top:var(--sp-3)">\n'
        '    <p style="font-size:13px;color:var(--c-text-light);margin-bottom:var(--sp-1)">'
        f'{_html.escape(disclaimer)}</p>\n'
        f'    <div style="font-size:16px;font-weight:800;color:var(--c-primary);'
        f'margin-bottom:var(--sp-1)">CalcMate</div>\n'
        f'    <nav style="display:flex;gap:var(--sp-2);justify-content:center;'
        f'flex-wrap:wrap;margin-bottom:var(--sp-1)">{links}</nav>\n'
        '    <p style="font-size:12px;color:var(--c-text-light)">© 2026 CalcMate. All rights reserved.</p>\n'
        '  </footer>'
    )


def render_faq(calc: dict, cfg: dict = None) -> str:
    if not _show_flags(cfg)["show_faq"]:
        return ""
    # Phase D-4: #sm-dynamic-faq 컨테이너를 정적 FAQ 앞에 삽입
    # JS가 SM_DYNAMIC_FAQ 룰을 평가해 우선순위(1법적예외→2상한하한→3결과관련) 순으로 조건부 주입
    return ('  <!-- ⑨ FAQ -->\n'
            '  <section class="sm-card" id="faq-card">\n'
            '    <h2 class="sm-card-title">자주 묻는 질문</h2>\n'
            '    <div id="sm-dynamic-faq"></div>\n'
            f'    {_faq_items_v2(calc)}\n'
            '  </section>')


def _related_blog_items(calc: dict) -> str:
    """계산기 slug → 관련 Golden10 블로그 링크 목록(STEP 16-B).
    content.blog.BLOG_TO_CALCULATOR_SLUG가 유일 소스 — 매핑에 없으면 빈 리스트."""
    from content.blog import get_related_blog_slugs, get_golden10
    cur = str(calc.get("slug", ""))
    items = []
    for blog_slug in get_related_blog_slugs(cur):
        gc = get_golden10(blog_slug)
        if not gc:
            continue
        items.append(
            f'<a class="sm-related-item" href="../blog/{blog_slug}/" target="_self">'
            f'<span class="sm-related-emoji">📖</span>'
            f'<span class="sm-related-name">{_html.escape(gc.title)}</span></a>'
        )
    return "\n".join(items)


def render_related(calc: dict, cfg: dict = None, related_items: str = None) -> str:
    if not _show_flags(cfg)["show_related"]:
        return ""
    items = related_items if related_items is not None else _related_items_v2(calc)
    section = ('  <!-- ⑩ 관련 계산기 -->\n'
               '  <section class="sm-card" id="related-card">\n'
               '    <h2 class="sm-card-title">관련 계산기</h2>\n'
               '    <div class="sm-related-grid">\n'
               f'      {items}\n'
               '    </div>\n'
               '  </section>')

    blog_items = _related_blog_items(calc)
    if blog_items:
        section += ('\n  <!-- ⑩-b 관련 글(Golden10) -->\n'
                     '  <section class="sm-card" id="related-blog-card">\n'
                     '    <h2 class="sm-card-title">관련 글</h2>\n'
                     '    <div class="sm-related-grid">\n'
                     f'      {blog_items}\n'
                     '    </div>\n'
                     '  </section>')
    return section


def _result_body_v3(display: dict) -> str:
    """결과 카드: 결론 → 상태 → 내역 → 이유(접음) → 전제. 값은 page_v3.js가 채운다."""
    r = display["result"]
    rows = "".join(
        f'        <div><dt>{_html.escape(i["label"])}</dt><dd data-out="{_html.escape(i["value"])}">-</dd></div>\n'
        for i in (r.get("breakdown") or {}).get("items") or [])
    return (
        '    <div id="pg-ok">\n'
        '      <p class="pg-label" id="pg-label"></p>\n'
        f'      <p class="pg-main" id="pg-main" data-out="{_html.escape(r["headline"]["value"])}">-</p>\n'
        '      <p class="pg-note" id="pg-note" hidden></p>\n'
        '      <ul class="pg-status" id="pg-status" hidden></ul>\n'
        + (f'      <dl class="pg-rows">\n{rows}      </dl>\n' if rows else "")
        + '      <details class="pg-steps" id="pg-steps" hidden>\n'
        '        <summary>이렇게 계산했습니다</summary>\n'
        '        <ol id="pg-steps-list"></ol>\n'
        '      </details>\n'
        '      <div class="pg-premises"><ul id="pg-premises-list"></ul></div>\n'
        f'      <p class="pg-caution">{_html.escape(r["caution"])}</p>\n'
        '    </div>\n'
        '    <div id="pg-blocked" hidden>\n'
        '      <p class="pg-label">계산할 수 없습니다</p>\n'
        '      <p class="pg-main is-text" id="pg-blocked-text"></p>\n'
        '    </div>')


def _card_v3(card_id: str, title: str, body: str, hidden: bool = False) -> str:
    return (f'  <section class="sm-card" id="{card_id}"{" hidden" if hidden else ""}>\n'
            f'    <h2 class="sm-card-title">{_html.escape(title)}</h2>\n{body}\n  </section>')


def _compare_v3(display: dict) -> str:
    c = display.get("compare")
    if not c:
        return ""
    note = f'\n    <p class="pg-sub">{_html.escape(c["note"])}</p>' if c.get("note") else ""
    return _card_v3("compare-card", c["title"],
                    '    <table class="pg-table"><tbody id="compare-rows"></tbody></table>' + note, hidden=True)


def _next_v3(display: dict) -> str:
    items = "".join(
        "      <li>" + _html.escape(i["text"])
        + (f' <a href="{_html.escape(i["url"])}">{_html.escape(i["link"])}</a>' if i.get("url") else "") + "</li>\n"
        for i in display.get("next") or [])
    return _card_v3("next-card", "다음에 할 일", f'    <ol class="pg-next">\n{items}    </ol>') if items else ""


def _criteria_v3(display: dict, slug: str) -> str:
    from .page_display import basis_text, registry_text
    c, entry = display["criteria"], _registry().get(slug) or {}
    rows = [("적용 기간", basis_text(display["basis"]))] + [
        (i["label"], i.get("text") or registry_text(entry, i)) for i in c.get("items") or []]
    table = "".join(f'<tr><th scope="row">{_html.escape(str(a))}</th><td>{_html.escape(str(b))}</td></tr>' for a, b in rows)
    changes = "".join(f'\n    <p class="pg-sub">{_html.escape(t)}</p>' for t in c.get("changes") or [])
    links = "".join(f'<li><a href="{_html.escape(l["url"])}" rel="noopener">{_html.escape(l["label"])}</a></li>'
                    for l in c["links"])
    return _card_v3("criteria-card", "계산 기준",
                    f'    <table class="pg-table"><tbody>{table}</tbody></table>{changes}\n'
                    f'    <ul class="pg-links">{links}</ul>')


def _related_v3(display: dict, slug: str) -> str:
    reg, items = _registry(), []
    for i in display.get("related") or []:
        e = reg.get(i["slug"])
        if not e or i["slug"] == slug:
            from .page_display import PageDisplayError
            raise PageDisplayError(f"{slug}: 관련 계산기 '{i['slug']}'을(를) 쓸 수 없음")
        items.append(
            f'<a class="sm-related-item" href="../{i["slug"]}/" target="_self">'
            f'<span class="sm-related-emoji" aria-hidden="true">{e.get("emoji") or ""}</span>'
            f'<span class="sm-related-name">{_html.escape(str(e.get("card_label") or e.get("name") or i["slug"]))}</span>'
            f'<span class="pg-reason">{_html.escape(i["reason"])}</span></a>')
    return _card_v3("related-card", "관련 계산기",
                    '    <div class="sm-related-grid">' + "".join(items) + "</div>") if items else ""


def _article_v3(calc: dict, cfg: dict, criteria: str) -> str:
    """본문(적용 대상, 자주 하는 실수)과 계산 기준. 본문에 자리 표시가 있으면 그 자리에, 없으면 본문 뒤에 넣는다."""
    from .page_display import CRITERIA_MARK
    out = []
    pieces = str(calc.get("article_content") or "").split(CRITERIA_MARK) + [""]
    for piece, extra in zip(pieces[:2], (criteria, "")):
        if piece.strip():
            out.append(render_article({**calc, "article_content": piece}, cfg))
        if extra:
            out.append(extra)
    return "\n\n".join(x for x in out if x)


def _generate_html_v3(calc: dict, cfg: dict, display: dict, common: dict) -> str:
    slug, flags = str(calc.get("slug", "")), _show_flags(cfg)
    has_faq = any(isinstance(f, dict) for f in _pj(calc.get("faq"), []) or [])
    from .page_display import basis_text
    repl = {**common,
            "HERO_SUB": _html.escape(display["intro"]), "BASIS": _html.escape(basis_text(display["basis"])),
            "FORM_FIELDS": _form_fields_v3(calc, display), "RESULT_BODY": _result_body_v3(display),
            "CONTACT_URL": _html.escape(str((cfg or {}).get("SITE_URL", "")).rstrip("/") + "/contact/"),
            "COMPARE_SECTION": _compare_v3(display), "NEXT_SECTION": _next_v3(display),
            "ARTICLE_SECTION": _article_v3(calc, cfg, _criteria_v3(display, slug)),
            "FAQ_SECTION": render_faq(calc, cfg) if has_faq else "",
            "RELATED_SECTION": _related_v3(display, slug) if flags["show_related"] else ""}
    html = _TPL_V3.read_text(encoding="utf-8")
    # 한 번에 바꾼다 — 본문에 {{...}} 글자가 있어도 다시 바꾸지 않는다.
    return re.sub(r"\{\{([A-Z0-9_]+)\}\}", lambda m: repl[m.group(1)], html)


# ── HTML (design v2 마스터 시안 치환) ─────────────────────────────
def generate_html(calc: dict, cfg: dict = None) -> str:
    """index.html = calculator_v2.html 시안에 계산기 데이터만 치환. UI는 모든 계산기 동일."""
    name = calc.get("name", "계산기")
    title = calc.get("seo_title") or name
    desc = calc.get("seo_description") or calc.get("seo_desc") or f"{name} 자동 계산"
    ins = _input_schema(calc)
    outs = _pj(calc.get("output_schema"), {})
    labels = _effective_labels(calc)  # registry v3 field_labels primary, _LABELS fallback
    primary = list(outs.keys())[0] if outs else "result"
    plabel, punit = _split_label(primary, labels)
    # 다중 출력: primary 이후 출력들을 결과 카드 내 추가 행으로 표시
    extra_out_keys = list(outs.keys())[1:]
    if extra_out_keys:
        extra_rows_html = '    <div class="sm-result-extra">\n'
        for k in extra_out_keys:
            klabel, kunit = _split_label(k, labels)
            extra_rows_html += (
                f'      <div class="sm-result-extra-row">'
                f'<span class="sm-result-extra-label">{_html.escape(klabel)}</span>'
                f'<span><span class="sm-result-extra-value" id="out_{_html.escape(k)}">-</span>'
                f'<span class="sm-result-extra-unit">{_html.escape(kunit or "원")}</span></span>'
                f'</div>\n'
            )
        extra_rows_html += '    </div>'
    else:
        extra_rows_html = ""
    category = calc.get("category", "") or "계산기"
    emoji = ("💰" if ("급여" in category or "노무" in category)
             else "🏢" if ("보험" in category or "고용" in category) else "🧮")
    short = name.replace(" 계산기", "").replace("계산기", "").strip() or name
    repl = {
        "TITLE": _html.escape(title), "DESCRIPTION": _html.escape(desc),
        "CATEGORY": f"{emoji} {_html.escape(category)}", "NAME": _html.escape(name),
        "TOP_NAV": render_top_nav(cfg),
        "HERO_SUB": _html.escape(desc), "FORM_FIELDS": _form_fields_v2(ins, labels, calc.get("slug", "")),
        "CALC_BTN": _html.escape(f"{short} 계산하기"),
        "RESULT_LABEL": _html.escape(plabel if plabel.startswith("예상") else f"예상 {plabel}"),
        "PRIMARY_OUT": _html.escape(primary), "RESULT_UNIT": _html.escape(punit or "원"),
        "EXTRA_OUTPUT_ROWS": extra_rows_html,
        # STEP 16-Y/17-D: _NOTICE_BY_SLUG에 등록된 계산기만 전용 문구 사용, 나머지는
        # 기존 공용 기본값 그대로(다른 계산기에는 전혀 영향 없음).
        "NOTICE": _NOTICE_BY_SLUG.get(
            calc.get("slug"),
            "본 계산 결과는 참고용이며, 실제 지급액은 근로계약·관련 법령에 따라 달라질 수 있습니다.",
        ),
        # 섹션은 render_* 함수가 조립(show_*=False면 태그 포함 전체 생략)
        "ADSENSE_SLOT": render_adsense_slot(cfg),
        "ARTICLE_SECTION": render_article(calc, cfg),
        "CPA_SLOT": render_cpa_slot(cfg),
        "FAQ_SECTION": render_faq(calc, cfg),
        "RELATED_SECTION": render_related(calc, cfg),
        # Phase C 추가 섹션
        "RESULT_CTA": render_result_cta(calc, cfg),
        "INLINE_CTA": render_inline_cta(calc, cfg),
        "RELATED_POSTS_SECTION": render_related_posts(calc, cfg),
        "FOOTER_CTA": render_footer_cta(calc, cfg),
        "SITE_FOOTER": render_site_footer(calc, cfg),
        # Phase E 추가
        "GA4_SCRIPT": _render_ga4_script(cfg),
        "CANONICAL": render_canonical(calc, cfg),
        "JSON_LD": render_json_ld(calc, cfg),
        "ADSENSE_SLOT_2": render_adsense_slot_2(cfg),
        "SM_CONFIG": json.dumps(_sm_config(calc, cfg), ensure_ascii=False),
    }
    display = _display_of(calc)
    if display:
        return _generate_html_v3(calc, cfg, display, repl)
    if _TPL_V2.exists():
        html = _TPL_V2.read_text(encoding="utf-8")
        for k, v in repl.items():
            html = html.replace("{{" + k + "}}", v)
        return html
    # 폴백(v2 템플릿 없을 때) — 최소 구조
    return (f'<!DOCTYPE html><html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{_html.escape(title)}</title><link rel="stylesheet" href="style.css"></head><body>'
            f'<div class="sm-wrap"><h1>{_html.escape(name)}</h1></div>'
            f'<script>window.SM_CONFIG={repl["SM_CONFIG"]};</script>'
            f'<script src="script.js"></script></body></html>')


def _generate_tier2b(calc: dict, cfg: dict = None) -> dict:
    """Tier2-B 계산기(예: military-discharge-date) 전용 생성 경로.

    표준 폼/수식 기반 생성기를 타지 않는다.
    - 등록된 Tier2-B 스펙: 원천 JS 파일만 읽어 HTML을 만든다. DB 읽기/쓰기 없음.
    - 그 외 Tier2-B: app_templates.html_template을 읽기만 한다.
    DB 템플릿 동기화 쓰기는 명시적 Build/재빌드 경로에서만 일어난다.
    """
    slug = str(calc.get("slug", ""))
    from .app_factory import get_tier2b_spec
    spec = get_tier2b_spec(slug)
    js = ""
    if spec:
        try:
            html = spec["build_html"]()
            _load_js = spec.get("load_js")
            if _load_js is not None:
                js = _load_js()
            msg = "Tier2-B — 원천 JS 파일에서 생성"
        except Exception as e:
            _log.warning("Tier2-B 원천 JS 로드 실패(slug=%s): %s", slug, e)
            html, msg = "", "Tier2-B 원천 JS 로드 실패"
    else:
        html = ""
        tpl_id = calc.get("template_id")
        if tpl_id:
            try:
                from adapters.db.factory import get_template_storage_adapter
                from repositories.template_repository import TemplateRepository
                tpl = TemplateRepository(get_template_storage_adapter(cfg or {})).get_by_id(tpl_id)
                html = (tpl or {}).get("html_template") or ""
            except Exception as e:
                _log.warning("Tier2-B 템플릿 로드 실패(slug=%s): %s", slug, e)
        msg = ("Tier2-B — DB 템플릿 직접 사용(재생성 아님)" if html
               else "Tier2-B 템플릿 로드 실패 — template_id 확인 필요")
    return {
        "index.html": html, "style.css": "", "script.js": js,
        "_formula_valid": bool(html),
        "_formula_msg": msg,
    }


def generate_calculator(calc: dict, cfg: dict = None) -> dict:
    """index.html / style.css / script.js 3파일 dict 반환(+수식 검증). cfg 선택(Form Engine용).
    registry v3의 tier_subtype == "B"(Tier2-B)면 표준 생성기를 건너뛰고
    _generate_tier2b()로 위임 — 표준 계산기 경로는 이 분기와 완전히 무관하게 그대로 동작."""
    from .registry_loader import load_registry_v3
    _slug = str(calc.get("slug", ""))
    if (load_registry_v3().get(_slug) or {}).get("tier_subtype") == "B":
        return _generate_tier2b(calc, cfg)

    ins = _input_schema(calc)
    formula = _pj(calc.get("formula"), calc.get("formula", ""))
    if _validation_mode(calc) == "skip":
        # 날짜기반: _compute_js가 start_date/end_date로 계산(formula 필드 미사용) →
        # 옛 formula의 total_days 등 미존재 변수 참조로 뜨는 불필요 경고 제외(DB formula는 무변경)
        # 분기조건은 registry(validation_mode) 유일 소스(Phase D: 슬러그 하드코딩 폴백 제거됨)
        ok, msg = True, "날짜기반 계산(코드 내장) — 수식 검증 제외"
    else:
        ok, msg = validate_formula(formula, ins, slug=_slug) if formula else (True, "수식 없음")
    # STEP 28-20: G-LEGAL-CURRENT(SSOT 기반 법정수치 최신성 검사)를 공통 진입점에 연결.
    # run_integrity_gates() 전체(G-CALC/G-NUMCON/G-LEGAL/G-CONSISTENCY 등)는 기존에
    # 검증된 적 없는 콘텐츠에서 무관한 항목까지 false positive를 내는 것을 확인해
    # 이번 STEP 범위(법정수치 stale 여부)와 직접 관련된 이 게이트만 연결한다 — 논블로킹
    # (calculator 생성 자체를 막지 않고, 결과만 반환해 호출측이 판단하도록 함).
    try:
        from .content_integrity import check_g_legal_current
        _legal_fails = check_g_legal_current(calc.get("article_content") or "", _slug)
    except Exception as _e:
        _legal_fails = [{"gate": "G-LEGAL-CURRENT", "grade": "error", "detail": f"게이트 실행 오류: {_e}"}]
    return {
        "index.html": generate_html(calc, cfg),
        "style.css": generate_css(calc),
        "script.js": generate_js(calc, cfg),
        "_formula_valid": ok,
        "_formula_msg": msg,
        "_legal_current_passed": not _legal_fails,
        "_legal_current_failures": _legal_fails,
    }


# script.js 참조. 배포 때 붙이는 버전 주소(script.js?v=<해시>)도 같은 참조로 본다(AP-7.3 옛 스크립트 방지).
_SCRIPT_REF = r'src=(["\'])script\.js(?:\?v=[0-9A-Za-z]+)?\1'


def references_script(html: str) -> bool:
    """index.html이 script.js를 참조하는지(버전 주소 포함)."""
    return re.search(_SCRIPT_REF, html or "") is not None


def render_inline_calculator(files: dict) -> str:
    """generate_calculator()의 {index.html, style.css, script.js}를 문서 골격 없는
    자체완결 조각으로 변환. 대시보드 미리보기와 WordPress 삽입이 공유하는 단일 함수.

    - <link rel=stylesheet href=style.css> → 인라인 <style>{css}</style>
    - <script src=script.js> → 인라인 <script>{js}</script>
    - <html>/<head>/<body> 골격 제거, <body> 내부(=sm-wrap 조각 + SM_CONFIG + 스크립트)만 반환.
    """
    html = files.get("index.html", "") or ""
    css = files.get("style.css", "") or ""
    js = files.get("script.js", "") or ""
    # 외부 참조 인라인화(css는 골격 제거 후 <style>로 prepend, js는 그 자리 치환)
    html = html.replace('<link rel="stylesheet" href="style.css">', "")
    html = re.sub(rf"<script {_SCRIPT_REF}></script>", lambda _: f"<script>{js}</script>", html)
    # 문서 골격 제거: <body>...</body> 내부만 취함
    m = re.search(r"<body[^>]*>(.*)</body>", html, re.S)
    inner = m.group(1).strip() if m else html
    return f"<style>{css}</style>\n{inner}"
