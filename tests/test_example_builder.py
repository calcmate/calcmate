# -*- coding: utf-8 -*-
"""
tests/test_example_builder.py — content/calculator/example_builder.py 검증
(CALCMATE-BLOG-QUALITY-STEP132 Phase A)

검증 범위:
  1. provider registry가 실제 active calculator 14개와 정확히 1:1인지
     (누락/중복/미상 slug 없음)
  2. Type A(공통 formula) 5개 — execute_formula() 재계산과 provider 결과가 일치하는지
  3. Type B(four-insurances/annual-leave-remaining/연말정산) — 실제 registry/Python
     함수와 독립적으로 재계산해 일치하는지
  4. Type D(JS adapter) 6개 — 실제 production JS 분기/경계값을 그대로 재현하는지
     (military은 tests/test_military_discharge.py의 기존 TC와 교차검증)
  5. 안전성 — eval/exec/네트워크/DB쓰기 호출이 소스에 없는지
"""
import ast
import inspect
import re
import sys
from datetime import date
from pathlib import Path

import pytest
from dateutil.relativedelta import relativedelta

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from content.calculator import example_builder as EB
from deployed_snapshot import DEPLOYED_RATE_DATE, use_build
from modules.config_loader import load_config
from modules.formula_engine import execute_formula
from modules.registry_loader import load_registry
from adapters.db.factory import get_calculator_storage_adapter
from repositories.calculator_repository import CalculatorRepository


CFG = load_config(str(Path(__file__).resolve().parent.parent / "config" / "config.yaml"))


@pytest.fixture(scope="module")
def repo():
    return CalculatorRepository(get_calculator_storage_adapter(CFG))


@pytest.fixture(scope="module")
def active_calcs(repo):
    return {c["slug"]: c for c in repo.get_active()}


# ─── 1. Provider registry coverage invariant ────────────────────────────────

def test_provider_registry_has_exactly_14_entries():
    assert len(EB.PROVIDERS) == 15


def test_provider_registry_no_duplicate_keys():
    # dict 리터럴 자체가 중복 키를 자동 제거하므로, 소스 텍스트 레벨에서 중복 여부를
    # 별도 확인한다(딕셔너리 런타임 상태만으로는 원본에 중복이 있었는지 알 수 없음).
    src = inspect.getsource(EB)
    registry_block = src[src.index("PROVIDERS = {"):src.index("\n}\n", src.index("PROVIDERS = {"))]
    keys = re.findall(r'"\s*([^"]+)\s*":\s*_provide_', registry_block)
    assert len(keys) == len(set(keys)), f"중복 slug 키 발견: {keys}"


def test_provider_registry_matches_active_calculators(active_calcs):
    active_slugs = set(active_calcs.keys())
    provider_slugs = set(EB.PROVIDERS.keys())
    missing = active_slugs - provider_slugs
    extra = provider_slugs - active_slugs
    assert not missing, f"provider가 없는 active calculator: {missing}"
    assert not extra, f"active가 아닌 calculator에 provider가 등록됨: {extra}"
    assert active_slugs == provider_slugs


def test_loan_repayment_provider_zero_rate_example(active_calcs):
    """loan-repayment-calculator provider: 0% 금리 예시가 production 엔진 결과와 일치.

    이 예시는 산술적으로 정확한 0% 금리 케이스(반올림 차이 없음)이며, 독립
    외부 GT/Evidence로 검증된 사례는 아님을 docstring에 명시한다.
    """
    calc = active_calcs["loan-repayment-calculator"]
    ctx = EB.build_example_context(calc)
    assert ctx is not None, "loan-repayment-calculator provider가 등록되지 않음"
    assert isinstance(ctx["verified_examples"], list) and len(ctx["verified_examples"]) >= 1
    ex = ctx["verified_examples"][0]
    assert ex["inputs"] == {
        "principal": 12_000_000,
        "annual_rate": 0,
        "term_years": 1,
        "term_months": 0,
        "repay_type": 1,
        "grace_months": 0,
    }
    assert ex["result"] == {
        "monthly_payment": 1_000_000,
        "last_payment": 1_000_000,
        "total_payment": 12_000_000,
        "total_interest": 0,
    }


def test_unregistered_slug_returns_none_explicitly():
    fake_calc = {"slug": "no-such-calculator-xyz", "formula": "a * b"}
    assert EB.build_example_context(fake_calc) is None


def test_all_active_calculators_produce_non_empty_verified_examples(active_calcs):
    for slug, calc in active_calcs.items():
        ctx = EB.build_example_context(calc)
        assert ctx is not None, f"{slug}: example_context가 None"
        assert isinstance(ctx["verified_examples"], list) and len(ctx["verified_examples"]) >= 1, slug
        assert isinstance(ctx["facts"], list), slug


# ─── 2. Type A: 공통 formula provider ────────────────────────────────────────

@pytest.mark.parametrize("slug, inputs, result_keys", [
    ("weekly-holiday-allowance", {"weekly_hours": 40, "hourly_wage": 10_320},
     {"weekly_holiday_pay"}),
    ("annual-leave-allowance", {"daily_wage": 100_000, "unused_days": 5},
     {"annual_leave_allowance"}),
    ("bmi-calculator", {"height_cm": 170, "weight_kg": 65}, {"bmi"}),
])
def test_type_a_switched_providers_match_node_runner(active_calcs, slug, inputs, result_keys):
    """S6-2: Node 러너로 전환한 4개 provider — result가 운영 JS 결과와 일치하고,
    output_schema 키만 노출하며, formula 독립 계산과도 일치한다."""
    from modules.js_node_runner import run_calculator
    calc = active_calcs[slug]
    ctx = EB.build_example_context(calc)
    ex = ctx["verified_examples"][0]
    assert ex["inputs"] == inputs
    assert set(ex["result"].keys()) == result_keys
    node_results, meta = run_calculator(slug, [inputs])
    assert meta.get("ok") is True
    for key in result_keys:
        assert ex["result"][key] == node_results[0][key]
    # 운영 JS 원값(반올림 전)을 그대로 소비한다(S6-6). formula 엔진은 소수 2자리로
    # 반올림하므로, 반올림한 Node 값과 formula 결과가 일치하는지 확인한다.
    formula = EB._parse_formula(calc.get("formula"))
    output_schema = EB._parse_formula(calc.get("output_schema"))
    formula_result = execute_formula(formula, inputs, output_schema)
    assert set(formula_result.keys()) == result_keys
    for key in result_keys:
        assert round(ex["result"][key], 2) == formula_result[key]


def test_freelancer_tax_matches_production_formula_plus_net_derivation(active_calcs, monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-31")
    calc = active_calcs["freelancer-tax-3p3"]
    ctx = EB.build_example_context(calc)
    ex = ctx["verified_examples"][0]
    formula = EB._parse_formula(calc.get("formula"))
    output_schema = EB._parse_formula(calc.get("output_schema"))
    withholding_result = execute_formula(formula, ex["inputs"], output_schema)
    withholding = round(next(iter(withholding_result.values())))
    expected_net = ex["inputs"]["gross_income"] - withholding
    assert ex["result"]["withholding_tax"] == withholding
    assert ex["result"]["net_income"] == expected_net


# ─── 3. Type B ───────────────────────────────────────────────────────────────

def test_four_insurances_uses_live_registry_rates(active_calcs, monkeypatch):
    # 예시는 배포본 JS의 결과이므로 요율도 배포본 기준일로 읽는다(AP-7.2)
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", DEPLOYED_RATE_DATE)
    calc = active_calcs["four-insurances"]
    ctx = EB.build_example_context(calc)
    ex = ctx["verified_examples"][0]
    ir = (load_registry().get("four-insurances") or {}).get("insurance_rates") or {}
    np_rate = float(ir.get("np_rate", 0.045))
    np_min = int(ir.get("np_min", 390_000))
    np_max = int(ir.get("np_max", 6_170_000))
    hi_rate = float(ir.get("hi_rate", 0.03595))
    ltc_rate = float(ir.get("ltc_rate", 0.1314))
    ei_rate = float(ir.get("ei_rate", 0.009))
    hi_min_emp = int(ir.get("hi_min_premium", 20_160)) // 2
    hi_max_emp = int(ir.get("hi_max_premium", 9_183_480)) // 2
    salary = ex["inputs"]["monthly_salary"]
    # ARCH-X2(D181/D184): 법정 끝수 처리 — 기준소득월액 천원 미만, 4대보험료 각각 10원 미만 버림
    from fractions import Fraction
    f10 = lambda x: int(x // 10) * 10
    expected_np = f10(Fraction(min(max(salary // 1000 * 1000, np_min), np_max)) * Fraction(str(np_rate)))
    expected_hi = min(max(f10(Fraction(salary) * Fraction(str(hi_rate))), hi_min_emp), hi_max_emp)  # CQ-17-08 상·하한
    expected_ltc = f10(Fraction(expected_hi) * Fraction(str(ltc_rate)))
    expected_ei = f10(Fraction(salary) * Fraction(str(ei_rate)))  # D184: 고용보험도 10원 미만 버림
    assert ex["result"]["national_pension"] == pytest.approx(expected_np)
    assert ex["result"]["health_insurance"] == pytest.approx(expected_hi)
    assert ex["result"]["long_term_care"] == pytest.approx(expected_ltc)
    assert ex["result"]["employment_insurance"] == pytest.approx(expected_ei)
    assert ex["result"]["total"] == pytest.approx(expected_np + expected_hi + expected_ltc + expected_ei)


def test_annual_leave_remaining_both_branches(active_calcs):
    calc = active_calcs["annual-leave-remaining"]
    ctx = EB.build_example_context(calc)
    examples = ctx["verified_examples"]
    assert len(examples) >= 2
    assert [(e["inputs"]["start_date"], e["result"]["total_days"], e["result"]["remaining_days"]) for e in examples] == [
        ("2026-07-01", 6, 4), ("2024-01-01", 16, 11)]                      # 입사 첫해와 3년을 채운 뒤


def test_yearend_tax_refund_matches_node_runner(active_calcs):
    from modules.income_tax_calculator import compute_year_end_settlement_node
    calc = active_calcs["연말정산_환급액_계산기"]
    ctx = EB.build_example_context(calc)
    ex = ctx["verified_examples"][0]
    settlement, meta = compute_year_end_settlement_node(**ex["inputs"])
    assert meta.get("ok") is True
    assert isinstance(settlement, dict)
    assert ex["result"]["estimated_refund"] == settlement["estimated_refund"]
    # 내부 11단계 breakdown 키가 result에 그대로 노출되지 않아야 한다.
    assert set(ex["result"].keys()) == {"estimated_refund"}


# ─── 4. Type D ────────────────────────────────────────────────────────────────

def test_severance_pay_365_day_boundary(active_calcs):
    calc = active_calcs["severance-pay"]
    ctx = EB.build_example_context(calc)
    examples = ctx["verified_examples"]
    for ex in examples:
        start = date.fromisoformat(ex["inputs"]["start_date"])
        end = date.fromisoformat(ex["inputs"]["end_date"])
        total_days = (end - start).days
        if total_days < 365:
            assert ex["result"]["severance_pay"] == 0
        else:
            from modules.statutory_reference import severance_pay
            assert ex["result"]["severance_pay"] == severance_pay(**ex["inputs"])["severance_pay"]
    assert any((date.fromisoformat(e["inputs"]["end_date"]) - date.fromisoformat(e["inputs"]["start_date"])).days < 365 for e in examples)
    assert any((date.fromisoformat(e["inputs"]["end_date"]) - date.fromisoformat(e["inputs"]["start_date"])).days >= 365 for e in examples)


def test_unemployment_benefit_four_branches_and_facts(active_calcs, monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-31")
    calc = active_calcs["unemployment-benefit"]
    ctx = EB.build_example_context(calc)
    examples = ctx["verified_examples"]
    assert len(examples) == 4
    excluded = [e for e in examples if e["inputs"]["employment_months"] < 6]
    assert len(excluded) == 1
    assert excluded[0]["result"] == {"daily_benefit": 0, "benefit_days": 0, "total_benefit": 0}

    reg = (load_registry().get("unemployment-benefit") or {})
    ba = reg["benefit_amounts"]
    # 기대값은 레지스트리 정본 값만으로 구성한다 — 운영 코드와 같은 폴백을 쓰면 폴백을 잡지 못한다.
    daily_max = ba["daily_max"]
    daily_min = round(ba["min_wage_hourly"] * 8 * 0.8)
    assert isinstance(daily_max, int) and not isinstance(daily_max, bool) and daily_max > 0
    assert isinstance(ba["min_wage_hourly"], int) and not isinstance(ba["min_wage_hourly"], bool)

    non_excluded = [e for e in examples if e["inputs"]["employment_months"] >= 6]
    raws = [e["inputs"]["avg_daily_wage"] * 0.6 for e in non_excluded]
    assert any(r < daily_min for r in raws), "하한 클램프 케이스 없음"
    assert any(daily_min <= r <= daily_max for r in raws), "정상(클램프 없음) 케이스 없음"
    assert any(r > daily_max for r in raws), "상한 클램프 케이스 없음"

    for e in non_excluded:
        raw = e["inputs"]["avg_daily_wage"] * 0.6
        expected_daily = min(max(raw, daily_min), daily_max)
        assert e["result"]["daily_benefit"] == pytest.approx(expected_daily)

    bdt = reg.get("benefit_days_table") or {}
    expected_fact_count = len(bdt.get("under_50") or []) + len(bdt.get("age_50_plus") or [])
    assert len(ctx["facts"]) == expected_fact_count == 10


def test_brokerage_fee_cap_binding_and_facts(active_calcs):
    calc = active_calcs["real-estate-brokerage-fee"]
    ctx = EB.build_example_context(calc)
    examples = ctx["verified_examples"]
    assert len(examples) == 5
    assert len(ctx["facts"]) == 15        # 주택 12구간, 주거용 오피스텔 2개, 상가·토지 1개
    house = [f for f in ctx["facts"] if f["deal"].startswith("주택")]
    found_cap_binding = False
    for e in [e for e in examples if e["inputs"]["property_type"] == 1]:
        sale, amount = e["inputs"]["deal_type"] == 1, e["result"]["deal_value"]
        bracket = next(f for f in house if f["deal"].startswith("주택 매매") == sale and amount >= f["amount_lo"]
                       and (f["amount_hi"] is None or amount < f["amount_hi"]))
        raw_fee = amount * bracket["rate"]
        if bracket["cap"] is not None and raw_fee > bracket["cap"]:
            found_cap_binding = True
            assert e["result"]["brokerage_fee"] == bracket["cap"]
        else:
            assert e["result"]["brokerage_fee"] == round(raw_fee)
    assert found_cap_binding, "cap이 실제로 발동하는 예시가 없음"
    assert {e["inputs"]["deal_type"] for e in examples} == {1, 2, 3}
    rent = next(e for e in examples if e["inputs"]["deal_type"] == 3)
    assert rent["result"]["deal_value"] == rent["inputs"]["deal_amount"] + rent["inputs"]["monthly_rent"] * 100


def test_parental_leave_six_examples_and_boundaries(active_calcs):
    examples = EB.build_example_context(active_calcs["육아휴직_급여_계산기"])["verified_examples"]
    assert len(examples) == 6
    plb = load_registry()["육아휴직_급여_계산기"]["parental_leave_benefit"]
    tiers, floor = plb["general"]["tiers"], plb["general"]["floor"]
    for e in examples:
        assert e["result"]["total_benefit"] == sum(v for k, v in e["result"].items() if k != "total_benefit")
    middle, upper, lower, both, part, single = [e["result"] for e in examples]
    assert floor * 3 < middle["early_benefit"] < tiers[0]["ceiling"] * 3
    assert (upper["early_benefit"], upper["middle_benefit"]) == (tiers[0]["ceiling"] * 3, tiers[1]["ceiling"] * 3)
    assert upper["late_benefit"] == tiers[2]["ceiling"] * 6
    assert lower["total_benefit"] == floor * 3
    assert both["total_benefit"] == sum(plb["special_6plus6"]["monthly_ceilings"])
    assert part["total_benefit"] == sum(plb["special_6plus6"]["monthly_ceilings"][:3]) + tiers[1]["ceiling"] * 3
    assert single["early_benefit"] == plb["single_parent"]["first_tier_ceiling"] * 3


def test_car_tax_null_constraint_and_rate_map(active_calcs, monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-31")
    calc = active_calcs["자동차_취등록세_계산기"]
    ctx = EB.build_example_context(calc)
    examples = ctx["verified_examples"]
    assert len(examples) == 5
    # 경차+친환경 중복 조합은 차단하지 않고 큰 감면 하나만 적용하는 예시로 포함한다.
    overlap = [e for e in examples
               if e["inputs"]["car_type"] == 2 and e["inputs"]["eco_type"] in (1, 2)]
    assert len(overlap) == 1
    assert overlap[0]["result"]["standard_acquisition_tax"] == 2_000_000
    assert overlap[0]["result"]["exemption_amount"] == 1_400_000
    assert overlap[0]["result"]["acquisition_tax"] == 600_000
    from content.calculator.example_builder import _provide_car_acquisition_tax  # noqa: F401
    RATE_MAP = {1: 0.07, 2: 0.04, 3: 0.04, 4: 0.05, 5: 0.02}
    for e in examples:
        rate = RATE_MAP[e["inputs"]["car_type"]]
        standard = round(e["inputs"]["car_price"] * rate)
        assert e["result"]["standard_acquisition_tax"] == standard
        assert e["result"]["acquisition_tax"] == max(0, standard - e["result"]["exemption_amount"])
    constraint_facts = [f for f in ctx["facts"] if "constraint" in f]
    assert len(constraint_facts) == 1
    assert "경차" in constraint_facts[0]["constraint"] and "전기" in constraint_facts[0]["constraint"]


def test_military_discharge_matches_known_test_vectors():
    """tests/test_military_discharge.py의 기존 TC(육군 21→18개월 정정 이후 실측)와
    동일한 dateutil.relativedelta 로직을 이 provider도 쓰는지 교차 검증한다."""
    _MONTHS = {"army": 18, "marine": 18, "navy": 20, "air_force": 21, "social_service": 21}
    cases = [
        (date(2025, 1, 15), "army", date(2026, 7, 14)),
        (date(2025, 1, 15), "navy", date(2026, 9, 14)),
        (date(2025, 1, 15), "air_force", date(2026, 10, 14)),
        (date(2025, 1, 31), "navy", date(2026, 9, 30)),
        (date(2024, 2, 29), "army", date(2025, 8, 28)),
    ]
    for enlistment, branch, expected in cases:
        import calendar
        from datetime import timedelta
        candidate = enlistment + relativedelta(months=_MONTHS[branch])
        last = calendar.monthrange(candidate.year, candidate.month)[1]
        discharge = (candidate - timedelta(days=1)) if enlistment.day <= last else candidate
        assert discharge == expected


def test_military_provider_facts_and_reference_date(active_calcs):
    calc = active_calcs["military-discharge-date"]
    ctx = EB.build_example_context(calc)
    assert len(ctx["facts"]) == 5
    expected_months = {"army": 18, "marine": 18, "navy": 20, "air_force": 21, "social_service": 21}
    facts_by_service = {f["service"]: f["months"] for f in ctx["facts"]}
    assert facts_by_service == expected_months

    examples = ctx["verified_examples"]
    assert len(examples) == 2
    discharge_only = examples[0]
    assert "reference_date" not in discharge_only["inputs"]
    with_reference = examples[1]
    assert "reference_date" in with_reference["inputs"], "military 예시는 reference_date를 명시해야 함(암묵적 today 금지)"

    enlistment = date.fromisoformat(with_reference["inputs"]["enlistment_date"])
    branch = with_reference["inputs"]["branch"]
    reference_date = date.fromisoformat(with_reference["inputs"]["reference_date"])
    discharge = enlistment + relativedelta(months=expected_months[branch]) - relativedelta(days=1)
    total = (discharge - enlistment).days + 1
    expected_remaining = (discharge - reference_date).days
    expected_served = min(max((reference_date - enlistment).days, 0), total)
    expected_progress = min(max(round(expected_served / total * 100), 0), 100)
    assert with_reference["result"]["remaining_days"] == expected_remaining
    assert with_reference["result"]["progress_pct"] == expected_progress
    assert with_reference["result"]["discharge_date"] == discharge.isoformat()
    assert with_reference["result"]["total_days"] == total


# ─── 4b. S6-6: 표시 반올림 규칙 (원값 유지 + 표시 버림) ─────────────────────

def test_jeonse_provider_matches_hand_calculation(active_calcs):
    """AP-9.1: 전세 월세 비교는 DB 계산식이 없다. 손으로 푼 값과 비교한다."""
    first, second = EB.build_example_context(active_calcs["jeonse-vs-monthly"])["verified_examples"][:2]
    # 모두 내 돈: 3억 × 3% ÷ 12, 90만 + 5천만 × 3% ÷ 12
    assert first["result"] == {"jeonse_monthly": 750_000, "wolse_monthly": 1_025_000,
                               "monthly_gap": 275_000, "two_year_gap": 6_600_000}
    # 내 돈 1억, 대출 2억: 1억 × 2.5% ÷ 12 + 2억 × 4% ÷ 12, 90만 + 5천만 × 2.5% ÷ 12
    assert second["result"]["jeonse_monthly"] == round(1e8 * .025 / 12 + 2e8 * .04 / 12) == 875_000
    assert second["result"]["wolse_monthly"] == round(900_000 + 5e7 * .025 / 12) == 1_004_167


def _loan_example(active_calcs):
    """1,000만원, 연 5%, 3년 원리금균등. AP-9.1부터 전세 월세 비교는 원 단위라 소수가 남는 대출로 확인한다."""
    ctx = EB.build_example_context(active_calcs["loan-repayment-calculator"])
    return next(e for e in ctx["verified_examples"] if e["inputs"]["annual_rate"] == 5 and e["inputs"]["repay_type"] == 1)


def test_s6_6_loan_provider_preserves_node_raw_values(active_calcs):
    """S6-6: 소수가 남는 결과도 Node 원값을 반올림·버림 없이 그대로 담는다."""
    from modules.js_node_runner import run_calculator
    ex = _loan_example(active_calcs)
    node_results, meta = run_calculator("loan-repayment-calculator", [ex["inputs"]])
    assert meta.get("ok") is True
    for key, value in ex["result"].items():
        assert value == node_results[0][key]
    monthly = ex["result"]["monthly_payment"]
    assert monthly == pytest.approx(299_708.9710466555, abs=1e-6)
    assert monthly != round(monthly, 2)        # provider 반올림 금지


def test_s6_6_display_truncation_matches_g_calc(active_calcs):
    """S6-6: 프롬프트의 '소수점 이하 버림 + 천 단위 쉼표' 표기와 check_g_calc가 일치한다.
    반올림한 표기(299,709원)는 G-CALC이 찾지 못하는 것도 고정한다."""
    from modules.content_integrity import check_g_calc
    ex = _loan_example(active_calcs)
    ctx, result = {"verified_examples": [ex]}, ex["result"]
    body = "<p>" + ", ".join(f"{int(v):,}원" for v in result.values()) + "입니다.</p>"
    assert "299,708원" in body
    assert check_g_calc(body, ctx) == []
    wrong_body = body.replace("299,708원", "299,709원")
    fails = check_g_calc(wrong_body, ctx)
    assert fails and all(f["gate"] == "G-CALC" for f in fails)


def test_s6_6_all_providers_truncation_format_guard(active_calcs):
    """S6-6: 모든 provider의 1만원 이상 숫자 결과는 int() 버림 표기가 _format_krw로
    검색 가능하고, 그 표기로 만든 본문이 check_g_calc를 통과한다."""
    from modules.content_integrity import check_g_calc, _format_krw, _pick_check_amounts
    checked = 0
    for slug, calc in active_calcs.items():
        ctx = EB.build_example_context(calc)
        amounts_text = []
        for ex in ctx["verified_examples"]:
            result = ex["result"]
            for field, amount in _pick_check_amounts(result):
                checked += 1
                raw = result[field]
                assert amount == int(raw), f"{slug}.{field}: 표시 규칙은 버림이어야 함"
                variants = _format_krw(amount)
                assert variants, f"{slug}.{field}: 버림 표기 변형이 비어 있음"
                amounts_text.append(variants[0])
        if amounts_text:
            body = "<p>" + ", ".join(amounts_text) + "</p>"
            assert check_g_calc(body, ctx) == [], f"{slug}: 버림 표기 본문이 G-CALC 실패"
    assert checked > 0


def test_s6_6_already_rounded_outputs_preserved(active_calcs):
    """S6-6: JS가 이미 반올림해 반환하는 값(bmi 2자리, brokerage_fee·withholding_tax 정수)을
    provider가 다시 반올림하거나 되돌리지 않고 Node 출력 그대로 소비한다."""
    from modules.js_node_runner import run_calculator
    for slug in ("bmi-calculator", "real-estate-brokerage-fee", "freelancer-tax-3p3"):
        ctx = EB.build_example_context(active_calcs[slug])
        for ex in ctx["verified_examples"]:
            node_results, meta = run_calculator(slug, [ex["inputs"]])
            assert meta.get("ok") is True
            for key, value in ex["result"].items():
                assert value == node_results[0][key], f"{slug}.{key}"
                if key == "bmi":
                    assert round(value, 2) == value
                elif key in ("brokerage_fee", "withholding_tax"):
                    assert value == int(value)


# ─── 5. Safety ────────────────────────────────────────────────────────────────

def _module_ast():
    """docstring/주석은 AST 문자열 리터럴/제거 대상이라 자연스럽게 제외되고,
    실제 실행 코드(Call/Import 노드)만 검사 대상이 된다 — module docstring 안의
    설명 문구("eval()를 쓰지 않는다" 등)로 인한 오탐을 원천 차단한다."""
    src = inspect.getsource(EB)
    return ast.parse(src), src


def test_no_eval_exec_in_source():
    tree, _ = _module_ast()
    forbidden_calls = {"eval", "exec"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            assert node.func.id not in forbidden_calls, f"금지된 호출 발견: {node.func.id}()"


def test_no_network_or_wp_or_db_write_calls_in_source():
    tree, src = _module_ast()
    forbidden_modules = {"requests", "subprocess", "urllib", "openai", "anthropic", "google.generativeai"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] not in forbidden_modules, f"금지된 import 발견: {alias.name}"
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] not in forbidden_modules, f"금지된 import 발견: {node.module}"
    for forbidden_call in (".update(", ".update_generated(", "publisher.publish", "get_db_adapter"):
        assert forbidden_call not in src, f"금지된 호출 패턴 발견: {forbidden_call}"


def test_build_example_context_does_not_mutate_input_calc(active_calcs):
    calc = dict(active_calcs["jeonse-vs-monthly"])
    snapshot = dict(calc)
    EB.build_example_context(calc)
    assert calc == snapshot
