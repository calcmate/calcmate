# -*- coding: utf-8 -*-
"""
content/calculator/example_builder.py — Deterministic Calculator Example Builder (Phase A)

목적: 계산기 slug별로 "확정된(verified) 계산 예시"와 "외부 사실값(facts)"을
LLM 호출 없이 순수 결정론적으로 생성해 example_context(dict)로 반환한다.
(CALCMATE-BLOG-QUALITY-STEP124~131 감사 결과에 따른 Phase A 구현)

절대 원칙(이 파일 안에서 항상 지켜야 함):
  - LLM을 호출하지 않는다.
  - WordPress API를 호출하지 않는다.
  - DB에 쓰지 않는다(레지스트리/설정 값은 READ만).
  - eval()/exec()를 쓰지 않는다 — 계산 예시는 운영 JS(script.js)를
    modules.js_node_runner로 실행한 결과를 사용한다(S6-2).
  - 네트워크 호출(requests/urllib 등)을 하지 않는다.

호출 경로(Slice 6 조사 기준): modules/calculator_wp_publish.py::publish_calculator_post(),
modules/topic_generation_request.py::build_generation_post(),
api/services/calculator_service.py::generate_calculator_content_body()/
generate_calculator_content_full(). 반환값은 content/calculator/writer.py의
FAQ·본문·검토 프롬프트와 modules/content_integrity.py::check_g_calc()로 전달된다.
calculator_service.py::generate_calculator_content_faq()는 아직 이 모듈을 호출하지 않는다(S6-4).

반환 구조(example_context):
  {
      "verified_examples": [
          {"inputs": {...}, "result": {...}, "formula": "..." (optional)},
          ...
      ],
      "facts": [ {...}, ... ]   # 계산 결과가 아닌 production SSOT 상수/규칙
  }

Provider 함수 시그니처: provider(calc: dict) -> dict
  calc는 CalculatorRepository가 반환하는 계산기 행(dict) 그대로("slug"/"formula"/
  "input_schema"/"output_schema" 등 포함).

SSOT 근거는 각 provider 함수의 docstring에 파일:라인으로 명시한다
(CALCMATE-BLOG-QUALITY-STEP126~131의 코드 추적 결과를 그대로 반영).
"""
import json
import math
from datetime import date


from modules.js_node_runner import run_calculator
from modules.content_gate.fingerprint import is_sha256
from modules.registry_loader import load_registry


# ---------------------------------------------------------------------------
# 공통 유틸리티
# ---------------------------------------------------------------------------

def _parse_formula(raw):
    """calc['formula']/calc['output_schema'] 문자열을 dict 또는 str로 파싱한다.

    modules/formula_engine.py::load_formula()의 내부 헬퍼 _pj()와 동일한 원칙
    (json.loads 시도, 실패 시 원문 그대로 반환)을 이 모듈 전용으로 재구현한다
    (private 헬퍼라 import 불가하므로 동일 로직만 복제 — 원본은 수정하지 않음)."""
    if isinstance(raw, (dict, list)):
        return raw
    if not raw:
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return raw


def _require_positive_int(value, label: str) -> int:
    """레지스트리 정수 기준값을 반환. 누락/None/빈 문자열/비숫자/bool/정수 아닌 실수/0/음수는
    ValueError — 낡은 기본값으로 예시를 만들지 않는다. modules/app_generator.py::
    _require_positive_int()와 같은 규칙을 이 모듈 전용으로 재구현한다
    (private 헬퍼라 import 불가하므로 동일 로직만 복제 — 원본은 수정하지 않음)."""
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


def _example(inputs: dict, result: dict, formula=None) -> dict:
    ex = {"inputs": inputs, "result": result}
    if formula is not None:
        ex["formula"] = formula
    return ex


def _context(examples: list, facts: list | None = None, *, engine_hash=None,
             engine_block_reason=None) -> dict:
    ctx = {"verified_examples": examples, "facts": facts or []}
    # S6-5b: 운영 JS 해시를 예시 컨텍스트 최상위에 provenance로 싣는다.
    # verified_examples 밖에 두어 examples_hash가 엔진 변경에 영향받지 않게 한다.
    if engine_hash is not None or engine_block_reason is not None:
        provenance = {
            "schema": "calcmate-engine-provenance@1",
            "basis": "deployed",
            "hash": engine_hash,
        }
        if engine_block_reason is not None:
            provenance["reason"] = engine_block_reason
        ctx["engine_provenance"] = provenance
    return ctx


def _node_results(slug: str, inputs_list: list):
    """D1-B: 운영 JS(script.js)를 Node 러너로 실행해 결과 목록을 반환한다.
    Node 실패·개별 오류 시 RuntimeError — Python으로 조용히 대체하지 않는다.
    S6-5b: meta의 engine_hash를 함께 반환한다. 유효한 SHA-256이 아니면 fail-closed."""
    results, meta = run_calculator(slug, inputs_list)
    if not meta.get("ok"):
        raise RuntimeError(f"{slug} Node 러너 실행 실패: {meta.get('error') or 'unknown'}")
    out = []
    for r in results:
        if not isinstance(r, dict):
            raise RuntimeError(f"{slug} Node 러너 결과가 dict가 아님: {r!r}")
        if "_error" in r:
            raise RuntimeError(f"{slug} Node 러너 계산 오류: {r.get('_error')}")
        out.append(r)
    engine_hash = meta.get("engine_hash") if isinstance(meta, dict) else None
    engine_block_reason = meta.get("engine_block_reason") if isinstance(meta, dict) else None
    if engine_block_reason is not None or not is_sha256(engine_hash):
        raise RuntimeError(
            f"{slug} 운영 JS 엔진 해시를 확보하지 못했습니다: "
            f"{engine_block_reason or 'INVALID_HASH'}"
        )
    return out, engine_hash


# ---------------------------------------------------------------------------
# Type A — 운영 JS 결과 소비 provider (S6-2: Node 러너 경유)
# ---------------------------------------------------------------------------

def _provide_jeonse_vs_monthly(calc: dict) -> dict:
    """jeonse-vs-monthly: S6-2 — 운영 JS(script.js computeResult) 결과를 소비한다.
    Node 실패 시 Python으로 대체하지 않는다."""
    inputs = {
        "jeonse_deposit": 200_000_000, "wolse_deposit": 30_000_000,
        "wolse_amount": 800_000, "rate": 5,
    }
    results, _engine_hash = _node_results("jeonse-vs-monthly", [inputs])
    r = results[0]
    result = {
        "jeonse_opp_cost": r["jeonse_opp_cost"],
        "wolse_to_jeonse_equiv": r["wolse_to_jeonse_equiv"],
        "monthly_savings": r["monthly_savings"],
    }
    return _context([_example(inputs, result, formula=calc.get("formula"))], engine_hash=_engine_hash)


def _provide_weekly_holiday_allowance(calc: dict) -> dict:
    """weekly-holiday-allowance: S6-2 — 운영 JS(script.js computeResult) 결과를 소비한다.
    Node 실패 시 Python으로 대체하지 않는다."""
    inputs = {"weekly_hours": 40, "hourly_wage": 10_320}
    results, _engine_hash = _node_results("weekly-holiday-allowance", [inputs])
    r = results[0]
    result = {"weekly_holiday_pay": r["weekly_holiday_pay"]}
    return _context([_example(inputs, result, formula=calc.get("formula"))], engine_hash=_engine_hash)

def _provide_annual_leave_allowance(calc: dict) -> dict:
    """annual-leave-allowance: S6-2 — 운영 JS(script.js computeResult) 결과를 소비한다.
    Node 실패 시 Python으로 대체하지 않는다."""
    inputs = {"daily_wage": 100_000, "unused_days": 5}
    results, _engine_hash = _node_results("annual-leave-allowance", [inputs])
    r = results[0]
    result = {"annual_leave_allowance": r["annual_leave_allowance"]}
    return _context([_example(inputs, result, formula=calc.get("formula"))], engine_hash=_engine_hash)


def _provide_bmi_calculator(calc: dict) -> dict:
    """bmi-calculator: S6-2 — 운영 JS(script.js computeResult) 결과를 소비한다.
    Node 실패 시 Python으로 대체하지 않는다."""
    cases = [(170, 65), (170, 70)]
    inputs_list = [{"height_cm": h, "weight_kg": w} for h, w in cases]
    results, _engine_hash = _node_results("bmi-calculator", inputs_list)
    examples = []
    for (h, w), r in zip(cases, results):
        examples.append(_example({"height_cm": h, "weight_kg": w}, {"bmi": r["bmi"]}, formula=calc.get("formula")))
    return _context(examples, engine_hash=_engine_hash)


def _provide_freelancer_tax_3p3(calc: dict) -> dict:
    """freelancer-tax-3p3: S6-2 — 운영 JS(script.js computeResult) 결과를 Node 러너로
    실행해 소비한다. calc['formula']는 withholding_tax만 커버하지만 실제 JS는
    withholding_tax와 net_income을 함께 반환하므로 두 값을 모두 그대로 사용한다.
    Node 실패 시 Python으로 대체하지 않는다."""
    inputs = {"gross_income": 3_000_000}
    results, _engine_hash = _node_results("freelancer-tax-3p3", [inputs])
    r = results[0]
    result = {"withholding_tax": r["withholding_tax"], "net_income": r["net_income"]}
    return _context([_example(inputs, result, formula=calc.get("formula"))], engine_hash=_engine_hash)


# ---------------------------------------------------------------------------
# Type B — formula + registry 상수 결합 / 기존 Python 함수 재사용
# ---------------------------------------------------------------------------

def _provide_four_insurances(calc: dict) -> dict:
    """SSOT: registry["four-insurances"]["insurance_rates"](app_generator.py:560-593).
    예시 결과는 Node 러너(_node_results)로 운영 JS(script.js computeResult)를 실행해 소비한다.
    Node 실패 시 Python으로 대체하지 않는다. 예시의 formula 문자열은 레지스트리 값으로
    조립한 표시용 값이다(calc['formula'] 파싱/재사용 아님 — registry 값으로 새로 조립,
    값 자체는 하드코딩하지 않음)."""
    ir = (load_registry().get("four-insurances") or {}).get("insurance_rates") or {}
    np_rate = float(ir.get("np_rate", 0.045))
    np_min = int(ir.get("np_min", 390_000))
    np_max = int(ir.get("np_max", 6_170_000))
    hi_rate = float(ir.get("hi_rate", 0.03545))
    ltc_rate = float(ir.get("ltc_rate", 0.1296))
    ei_rate = float(ir.get("ei_rate", 0.009))

    inputs = {"monthly_salary": 3_000_000}
    # long_term_care = health_insurance * LTC_RATE → execute_formula는 다른 출력 키를 변수로
    # 참조할 수 없으므로 건강보험료 식을 인라인한다.
    # ARCH-X2(D181): 생성기 JS와 같은 법정 끝수 처리 — 국민연금 기준소득월액 천원 미만 버림,
    # 국민연금·건강·장기요양 10원 미만 버림(round(x,6)으로 부동소수점 잡음을 지운 뒤 int로 버림),
    # 고용보험도 10원 미만 버림(D184, 국고금 관리법 제47조①).
    np_e = (f"int(round(min(max(int(monthly_salary/1000)*1000,{np_min}),{np_max})*{np_rate},6)/10)*10")
    hi_e = f"int(round(monthly_salary*{hi_rate},6)/10)*10"
    ltc_e = f"int(round(({hi_e})*{ltc_rate},6)/10)*10"
    ei_e = f"int(round(monthly_salary*{ei_rate},6)/10)*10"
    formula = {
        "national_pension": np_e,
        "health_insurance": hi_e,
        "long_term_care": ltc_e,
        "employment_insurance": ei_e,
        "total": f"{np_e}+{hi_e}+{ltc_e}+{ei_e}",
    }
    results, _engine_hash = _node_results("four-insurances", [inputs])
    r = results[0]
    result = {
        "national_pension": r["national_pension"],
        "health_insurance": r["health_insurance"],
        "long_term_care": r["long_term_care"],
        "employment_insurance": r["employment_insurance"],
        "total": r["total"],
    }
    return _context([_example(inputs, result, formula=json.dumps(formula, ensure_ascii=False))], engine_hash=_engine_hash)


def _provide_annual_leave_remaining(calc: dict) -> dict:
    """SSOT: app_generator.py:666-686(JS 분기).
    calc['formula']는 12개월 이상(≥1년) 케이스만 담고 있고, 실제 JS에는 12개월 미만
    전용 분기(min(months,11))가 별도로 있어 formula 필드만으로는 불완전
    (STEP126에서 최초 발견, CQ-17-03에서 full_months=floor 적용). 예시 결과는 Node 러너(_node_results)로 운영 JS
    (script.js computeResult)를 12개월 미만·이상 두 케이스 모두 실행해 소비한다.
    Node 실패 시 Python으로 대체하지 않는다."""

    cases = [(6, 2), (36, 5)]
    inputs_list = []
    for months, used_days in cases:
        inputs_list.append({"months_of_service": months, "used_days": used_days})
    results, _engine_hash = _node_results("annual-leave-remaining", inputs_list)
    examples = []
    for (months, used_days), r in zip(cases, results):
        inputs = {"months_of_service": months, "used_days": used_days}
        examples.append(_example(inputs, {"total_days": r["total_days"], "remaining_days": r["remaining_days"]}))
    return _context(examples, engine_hash=_engine_hash)


def _provide_yearend_tax_refund(calc: dict) -> dict:
    """SSOT: data/workspace/_site/연말정산_환급액_계산기/script.js 의
    window.computeResult (D1-C: Node 러너 경유). 운영 계산은 modules.js_node_runner 를
    사용하며, Node 실패 시 Python 미러로 대체하지 않는다."""
    from modules.income_tax_calculator import compute_year_end_settlement_node

    inputs = {"total_salary": 40_000_000, "family_count": 2, "paid_tax": 1_500_000}
    settlement, meta = compute_year_end_settlement_node(**inputs)
    if not meta.get("ok") or not isinstance(settlement, dict):
        raise RuntimeError(f"연말정산 Node 러너 실행 실패: {meta.get('error') or 'unknown'}")
    _engine_hash = meta.get("engine_hash") if isinstance(meta, dict) else None
    _engine_reason = meta.get("engine_block_reason") if isinstance(meta, dict) else None
    if _engine_reason is not None or not is_sha256(_engine_hash):
        raise RuntimeError(f"연말정산 운영 JS 엔진 해시를 확보하지 못했습니다: {_engine_reason or 'INVALID_HASH'}")
    # output_schema는 estimated_refund 하나뿐 — 내부 11단계 breakdown은 노출하지 않는다.
    return _context([_example(inputs, {"estimated_refund": settlement["estimated_refund"]})], engine_hash=_engine_hash)


# ---------------------------------------------------------------------------
# Type D — 운영 JS 결과 소비 provider (Node 러너 경유)
# ---------------------------------------------------------------------------

def _provide_severance_pay(calc: dict) -> dict:
    """SSOT: app_generator.py:992-1015(JS, compute_type="date_based").
    total_days = floor((end-start)/일), 계속근로 1년 미만이면 0원+notice, 아니면
    1일 금액(평균임금과 통상임금 중 큰 쪽) × 30 × (재직일수/365). 예시 결과는 Node 러너(_node_results)로
    운영 JS(script.js computeResult)를 실행해 소비한다. Node 실패 시 Python으로
    대체하지 않는다."""

    cases = [
        (date(2025, 1, 1), date(2025, 6, 1), 9_000_000),   # <365일
        (date(2024, 1, 1), date(2025, 6, 1), 9_000_000),   # >=365일
    ]
    inputs_list = []
    inputs_by_idx = []
    for start, end, wage in cases:
        inputs = {"wages_3m": wage, "start_date": start.isoformat(), "end_date": end.isoformat()}
        inputs_list.append(inputs)
        inputs_by_idx.append(inputs)
    results, _engine_hash = _node_results("severance-pay", inputs_list)
    examples = []
    for inputs, r in zip(inputs_by_idx, results):
        examples.append(_example(inputs, {"severance_pay": r["severance_pay"]}))
    return _context(examples, engine_hash=_engine_hash)


def _provide_unemployment_benefit(calc: dict) -> dict:
    """SSOT: app_generator.py:498-557(JS) + registry["unemployment-benefit"]
    (benefit_amounts/benefit_days_table). daily_benefit=clamp(wage*0.6, min, max),
    benefit_days=연령대×가입기간 구간표 조회, employment_months<6이면 전액 0.
    예시 결과는 Node 러너(_node_results)로 운영 JS(script.js computeResult)를
    실행해 소비하고, facts는 registry 구간표에서 만든다. Node 실패 시 Python으로
    대체하지 않는다."""
    reg = (load_registry().get("unemployment-benefit") or {})
    ba = reg.get("benefit_amounts")
    if not isinstance(ba, dict) or not ba:
        raise ValueError("unemployment-benefit: benefit_amounts가 레지스트리에 없습니다")
    daily_max = _require_positive_int(ba.get("daily_max"), "unemployment-benefit benefit_amounts.daily_max")
    min_wage = _require_positive_int(ba.get("min_wage_hourly"), "unemployment-benefit benefit_amounts.min_wage_hourly")
    daily_min = round(min_wage * 8 * 0.8)
    bdt = reg.get("benefit_days_table") or {}
    under_50 = bdt.get("under_50") or []
    age_50_plus = bdt.get("age_50_plus") or []

    # 임계값을 레지스트리 라이브 값 기준으로 산출 — 요율이 바뀌어도 각 예시가
    # 항상 목표 분기(하한/정상/상한)에 들어가도록 algebraic 하게 wage를 역산한다.
    excluded_wage = round(daily_min / 0.6)
    lower_wage = round((daily_min / 0.6) * 0.8)
    normal_wage = round(((daily_min + daily_max) / 2) / 0.6)
    upper_wage = round((daily_max / 0.6) * 1.3)

    cases = [
        (excluded_wage, 30, 3),     # 6개월 미만 → 수급 불가
        (lower_wage, 30, 24),       # 하한 클램프
        (normal_wage, 35, 24),      # 정상(클램프 없음)
        (upper_wage, 55, 48),       # 상한 클램프
    ]
    inputs_list = [{"avg_daily_wage": w, "age": a, "employment_months": m} for w, a, m in cases]
    results, _engine_hash = _node_results("unemployment-benefit", inputs_list)
    examples = [
        _example({"avg_daily_wage": w, "age": a, "employment_months": m},
                 {"daily_benefit": r["daily_benefit"], "benefit_days": r["benefit_days"], "total_benefit": r["total_benefit"]})
        for (w, a, m), r in zip(cases, results)
    ]

    facts = []
    for group_name, table in (("under_50", under_50), ("age_50_plus", age_50_plus)):
        for row in table:
            facts.append({
                "age_group": group_name,
                "employment_months_lo": row["months_lo"],
                "employment_months_hi": row.get("months_hi"),
                "benefit_days": row["days"],
            })
    return _context(examples, facts, engine_hash=_engine_hash)


def _provide_real_estate_brokerage_fee(calc: dict) -> dict:
    """SSOT: app_generator.py:610-645(JS). registry 미사용 — 요율/한도표가 JS 코드에
    직접 리터럴로 존재하는 케이스(STEP130/131 확인). 예시 결과는 Node 러너
    (_node_results)로 운영 JS(script.js computeResult)를 실행해 소비한다. Node 실패 시
    Python으로 대체하지 않는다. facts의 요율표(_BRACKETS)는 JS 리터럴을 provider
    안에서 전사한 값이므로, JS 리터럴이 바뀌면 함께 갱신해야 한다."""
    # (deal_type, lo, hi(None=무제한), rate, cap(None=무제한))
    _BRACKETS = [
        (1, 0, 50_000_000, 0.006, 250_000),
        (1, 50_000_000, 200_000_000, 0.005, 800_000),
        (1, 200_000_000, 900_000_000, 0.004, None),
        (1, 900_000_000, 1_200_000_000, 0.005, None),
        (1, 1_200_000_000, 1_500_000_000, 0.006, None),
        (1, 1_500_000_000, None, 0.007, None),
        (2, 0, 50_000_000, 0.005, 200_000),
        (2, 50_000_000, 100_000_000, 0.004, 300_000),
        (2, 100_000_000, 600_000_000, 0.003, None),
        (2, 600_000_000, 1_200_000_000, 0.004, None),
        (2, 1_200_000_000, 1_500_000_000, 0.005, None),
        (2, 1_500_000_000, None, 0.006, None),
    ]

    cases = [
        (1, 500_000_000),   # 매매·교환, cap 없는 구간(uncapped 대표)
        (2, 300_000_000),   # 임대차, cap 없는 구간(uncapped 대표)
        (1, 45_000_000),    # cap-binding(raw=270,000 > cap=250,000)
    ]
    inputs_list = [{"deal_type": dt, "deal_amount": amt} for dt, amt in cases]
    results, _engine_hash = _node_results("real-estate-brokerage-fee", inputs_list)
    examples = [
        _example({"deal_type": dt, "deal_amount": amt}, {"brokerage_fee": r["brokerage_fee"]})
        for (dt, amt), r in zip(cases, results)
    ]
    facts = [
        {"deal_type": dt, "amount_lo": lo, "amount_hi": hi, "rate": rate, "cap": cap}
        for dt, lo, hi, rate, cap in _BRACKETS
    ]
    return _context(examples, facts, engine_hash=_engine_hash)


def _provide_parental_leave_benefit(calc: dict) -> dict:
    """SSOT: app_generator.py:693-778(JS). CALCMATE-BLOG-QUALITY-STEP129에서
    modules/parental_leave_calculator.py가 실제 JS와 입력필드명·registry 경로·출력
    구조가 전부 달라(DIVERGED) 재사용 불가로 확정됨 — 이 provider는 그 Python 모듈을
    전혀 사용하지 않는다. 예시 결과는 Node 러너(_node_results)로 운영 JS
    (script.js computeResult)를 실행해 소비한다. Node 실패 시 Python으로 대체하지
    않는다."""
    plb = (load_registry().get("육아휴직_급여_계산기") or {}).get("parental_leave_benefit") or {}
    min_insured = int(plb.get("min_insured_days", 180))
    gen = plb.get("general") or {}
    tiers = list(gen.get("tiers") or [
        {"max_month": 3, "rate": 1.00, "ceiling": 2_500_000},
        {"max_month": 6, "rate": 1.00, "ceiling": 2_000_000},
        {"max_month": None, "rate": 0.80, "ceiling": 1_600_000},
    ])
    gen_floor = int(gen.get("floor", 700_000))
    # 일반 예시는 3개월차(첫 구간) 기준 상한/지급률에서 역산한다.
    tier0 = next((t for t in tiers if t.get("max_month") is None or 3 <= t["max_month"]), tiers[-1])
    gen_rate = float(tier0["rate"])
    gen_ceil = int(tier0["ceiling"])
    sp = plb.get("special_6plus6") or {}
    sp_rate = float(sp.get("rate", 1.00))
    sp_max_mo = int(sp.get("max_months", 6))
    sp_ceils = list(sp.get("monthly_ceilings") or [2_000_000, 2_500_000, 3_000_000, 3_500_000, 4_000_000, 4_500_000])

    # 클램프 경계를 registry 라이브 값에서 대수적으로 역산(레지스트리 변경에도 분기 유지).
    baseline_wage = round((gen_floor + gen_ceil) / 2 / gen_rate)
    upper_wage = round((gen_ceil / gen_rate) * 1.3)
    lower_wage = round((gen_floor / gen_rate) * 0.5)
    sp_month3_wage = round((sp_ceils[2] / sp_rate) * 0.6)

    cases = [
        # (label, monthly_wage, insured_days, use_6plus6, leave_month, child_age_months, both_parents_used)
        ("insured_days_below_180", baseline_wage, 150, 0, 3, 24, 0),
        ("general_baseline", baseline_wage, 200, 0, 3, 24, 0),
        ("general_upper_clamp", upper_wage, 200, 0, 3, 24, 0),
        ("general_lower_clamp", lower_wage, 200, 0, 3, 24, 0),
        ("special_6plus6_month3", sp_month3_wage, 200, 1, 3, 12, 1),
        ("special_to_general_month7_transition", baseline_wage, 200, 1, 7, 12, 1),
    ]
    cases_inputs = [
        {"monthly_wage": wage, "insured_days": insured_days,
         "use_6plus6": use6, "leave_month": month,
         "child_age_months": child_age, "both_parents_used": both_parents}
        for _label, wage, insured_days, use6, month, child_age, both_parents in cases
    ]
    results, _engine_hash = _node_results("육아휴직_급여_계산기", cases_inputs)
    examples = [
        _example(inputs, {"monthly_allowance": r["monthly_allowance"]})
        for inputs, r in zip(cases_inputs, results)
    ]
    return _context(examples, engine_hash=_engine_hash)


def _provide_car_acquisition_tax(calc: dict) -> dict:
    """SSOT: app_generator.py:1018-1071(JS). registry 미사용 — RATE_MAP이 JS 코드에
    직접 리터럴로 존재(real-estate-brokerage-fee와 동일한 유지보수 주의사항 적용).
    예시 결과는 Node 러너(_node_results)로 운영 JS(script.js computeResult)를 실행해
    소비한다. Node 실패 시 Python으로 대체하지 않는다. facts의 요율표(_RATE_MAP)는
    JS 리터럴을 provider 안에서 전사한 값이므로, JS 리터럴이 바뀌면 함께 갱신해야 한다."""
    _RATE_MAP = {1: 0.07, 2: 0.04, 3: 0.04, 4: 0.05, 5: 0.02, 6: 0.05, 7: 0.04, 8: 0.04}
    _CAR_TYPE_LABEL = {1: "비영업 승용차", 2: "경차(승용)", 3: "영업용(화물·특수 제외)", 4: "승합차", 5: "이륜차",
                       6: "화물·특수차(비영업)", 7: "화물·특수차(영업용)", 8: "경형 승합·화물차"}
    _ECO_TYPE_LABEL = {0: "일반", 1: "전기", 2: "수소"}

    cases = [
        (1, 0, 30_000_000),   # 일반 승용, 무감면
        (2, 0, 20_000_000),   # 경차 감면(부분 — 한도 750,000 적용)
        (1, 1, 50_000_000),   # 비경차 친환경 감면(전기)
        (4, 0, 40_000_000),   # 다른 요율(승합) 대표
        (2, 1, 50_000_000),   # 경차+전기 중복 — 큰 감면 하나만 적용
    ]
    cases_inputs = [{"car_price": price, "car_type": car_type, "eco_type": eco_type}
                    for car_type, eco_type, price in cases]
    results, _engine_hash = _node_results("자동차_취등록세_계산기", cases_inputs)
    examples = [
        _example(inputs, {
            "standard_acquisition_tax": r["standard_acquisition_tax"],
            "exemption_amount": r["exemption_amount"],
            "acquisition_tax": r["acquisition_tax"],
        })
        for inputs, r in zip(cases_inputs, results)
    ]

    facts = [
        {"car_type": k, "label": _CAR_TYPE_LABEL[k], "rate": v} for k, v in _RATE_MAP.items()
    ] + [
        {"eco_type": k, "label": v} for k, v in _ECO_TYPE_LABEL.items()
    ] + [
        {"constraint": "car_type=2(경차)와 eco_type이 1(전기) 또는 2(수소)로 겹치면 "
                        "두 감면을 합산하지 않고 감면액이 큰 하나만 적용한다"
                        "(지방세특례제한법 제180조)."}
    ]
    return _context(examples, facts, engine_hash=_engine_hash)


def _provide_military_discharge_date(calc: dict) -> dict:
    """SSOT: modules/app_factory.py:786-811(_build_tier2b_app가 생성하는 JS, "Tier2-B").
    예시 결과는 Node 러너(_node_results)로 운영 JS(script.js computeResult)를 실행해
    소비한다. Node 실패 시 Python으로 대체하지 않는다. discharge_date/total_days는
    오늘 날짜와 무관하게 deterministic하다. remaining_days/progress_pct는 실제 JS가
    'today = new Date()'를 암묵적으로 참조하므로(STEP131에서 확인된 determinism 문제),
    이 provider는 reference_date를 명시적 입력으로 받아 example_context에 함께
    기록한다(암묵적 today 사용 금지)."""
    _MONTHS = {"army": 18, "marine": 18, "navy": 20, "air_force": 21, "social_service": 21}
    _NAMES = {"army": "육군", "marine": "해병대", "navy": "해군", "air_force": "공군", "social_service": "사회복무요원"}

    enlistment = date(2026, 1, 15)
    branch = "army"
    reference_date = date(2026, 6, 15)

    example_1_inputs = {"enlistment_date": enlistment.isoformat(), "branch": branch}
    example_2_inputs = {
        "enlistment_date": enlistment.isoformat(), "branch": branch,
        "reference_date": reference_date.isoformat(),
    }
    results, _engine_hash = _node_results("military-discharge-date", [example_1_inputs, example_2_inputs])
    r1, r2 = results[0], results[1]

    example_1 = _example(
        example_1_inputs,
        {"discharge_date": r1["discharge_date"], "total_days": r1["total_days"]},
    )

    example_2 = _example(
        example_2_inputs,
        {
            "discharge_date": r2["discharge_date"],
            "total_days": r2["total_days"],
            "remaining_days": r2["remaining_days"],
            "progress_pct": r2["progress_pct"],
        },
    )
    example_2["_note"] = (
        "remaining_days/progress_pct는 reference_date(" + reference_date.isoformat() +
        ") 기준으로 계산됨 — production 웹앱은 조회 시점의 실제 오늘 날짜를 사용하므로 "
        "본문 생성 시점의 실제 날짜와 다르면 이 두 값만 달라질 수 있음(discharge_date/"
        "total_days는 날짜 무관 고정값)."
    )

    facts = [
        {"service": svc, "months": months, "name": _NAMES[svc]}
        for svc, months in _MONTHS.items()
    ]
    return _context([example_1, example_2], facts, engine_hash=_engine_hash)


def _provide_loan_repayment_calculator(calc: dict) -> dict:
    """loan-repayment-calculator: 원리금균등상환 0% 금리 단일 예시 (D1-B: Node 러너 경유)."""
    cases = [
        (12_000_000, 0, 1),
        (10_000_000, 5, 3),
    ]
    inputs_list = [{"principal": p, "annual_rate": rate, "term_years": term} for p, rate, term in cases]
    results, _engine_hash = _node_results("loan-repayment-calculator", inputs_list)
    examples = []
    for (p, rate, term), r in zip(cases, results):
        result = {
            "monthly_payment": r["monthly_payment"],
            "total_payment": r["total_payment"],
            "total_interest": r["total_interest"],
        }
        examples.append(_example(
            {"principal": p, "annual_rate": rate, "term_years": term},
            result,
            formula="원리금균등상환: 월상환액 = 원금 ÷ (상환기간 × 12) (0% 금리)" if rate == 0 else None,
        ))
    return _context(examples, engine_hash=_engine_hash)


# ---------------------------------------------------------------------------
# Provider registry — 14개 active calculator와 정확히 1:1
# ---------------------------------------------------------------------------

PROVIDERS = {
    "jeonse-vs-monthly": _provide_jeonse_vs_monthly,
    "weekly-holiday-allowance": _provide_weekly_holiday_allowance,
    "annual-leave-allowance": _provide_annual_leave_allowance,
    "freelancer-tax-3p3": _provide_freelancer_tax_3p3,
    "bmi-calculator": _provide_bmi_calculator,
    "loan-repayment-calculator": _provide_loan_repayment_calculator,
    "four-insurances": _provide_four_insurances,
    "annual-leave-remaining": _provide_annual_leave_remaining,
    "연말정산_환급액_계산기": _provide_yearend_tax_refund,
    "severance-pay": _provide_severance_pay,
    "unemployment-benefit": _provide_unemployment_benefit,
    "real-estate-brokerage-fee": _provide_real_estate_brokerage_fee,
    "육아휴직_급여_계산기": _provide_parental_leave_benefit,
    "자동차_취등록세_계산기": _provide_car_acquisition_tax,
    "military-discharge-date": _provide_military_discharge_date,
}


def build_example_context(calc: dict) -> dict | None:
    """calc(계산기 행 dict)에 등록된 provider가 있으면 example_context를 만들어
    반환하고, 없으면 명시적으로 None을 반환한다(암묵적 fallback 금지 — STEP127/132
    지시에 따라 'formula가 있으니 알아서 계산' 같은 자동 추론을 하지 않는다)."""
    slug = calc.get("slug", "")
    provider = PROVIDERS.get(slug)
    if provider is None:
        return None
    return provider(calc)
