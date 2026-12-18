# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-LOAN-ADAPTER-BUGFIX-01 — Factory MortgageMathAdapter 결함 2건 회귀 테스트.

A. 반올림 모드 이름 매핑: 이전에는 소문자 키를 대문자 입력으로 찾아 어떤 모드를 지정해도 HALF_UP이 됐다.
   지정한 모드가 실제 월 납입금에 적용되는지 확인한다. 알 수 없는 값은 기존 계약대로 HALF_UP.
B. 비정수 상환 개월: 이전에는 1.5년이 검증을 통과한 뒤 int()로 12개월이 됐다. 판단 기준은 연수의
   정수 여부가 아니라 월 환산(term_years × 12) 결과의 정수 여부다 — 정수가 아니면 INVALID_INPUT.

Factory 참조 어댑터만 대상이다(운영 생성기와 별개 경로). 기대값은 손으로 셀 수 있는 산술값만 쓴다
(0% 금리: 원금 ÷ 개월). 반올림 모드의 최종 정책(RD-08)이나 TP-B를 정하지 않는다.
"""
from types import SimpleNamespace

import mortgagemath as mm
import pytest

from modules.factory.engine import CalculationStatus, FailureCode
from modules.factory.engine.adapters.mortgagemath_adapter import MortgageMathAdapter

SEM = SimpleNamespace(version="test")
CTX = SimpleNamespace()


@pytest.fixture
def adapter():
    return MortgageMathAdapter()


def _calc(adapter, **inputs):
    return adapter.calculate(SEM, inputs, CTX, {}, {})


# ── A. 반올림 모드 매핑 ──────────────────────────────────────────────────────

@pytest.mark.parametrize("value,expected", [
    ("ROUND_UP", mm.PaymentRounding.ROUND_UP),
    ("ROUND_DOWN", mm.PaymentRounding.ROUND_DOWN),
    ("ROUND_HALF_UP", mm.PaymentRounding.ROUND_HALF_UP),
    ("ROUND_HALF_EVEN", mm.PaymentRounding.ROUND_HALF_EVEN),
    ("round_down", mm.PaymentRounding.ROUND_DOWN),          # 대소문자 무관
    ("Round_Half_Even", mm.PaymentRounding.ROUND_HALF_EVEN),
])
def test_rounding_mode_names_map_to_library_modes(adapter, value, expected):
    assert adapter._map_payment_rounding(value) is expected


def test_unknown_rounding_mode_keeps_existing_half_up_fallback(adapter):
    assert adapter._map_payment_rounding("bogus") is mm.PaymentRounding.ROUND_HALF_UP


# 원 단위(currency_unit=1), 0% 금리 → 월 납입금 원값 = 원금 ÷ 개월 (손 계산 가능)
#   3,000,006 ÷ 12 = 250,000.5 (정확한 .5 경계), 100,000,000·5%·30년 원값 536,821.62…(경계 아님)
@pytest.mark.parametrize("mode,boundary,ordinary", [
    ("ROUND_UP", 250001, 536822),
    ("ROUND_DOWN", 250000, 536821),
    ("ROUND_HALF_UP", 250001, 536822),
    ("ROUND_HALF_EVEN", 250000, 536822),   # .5 경계에서만 HALF_UP과 다름(짝수 쪽)
])
def test_specified_rounding_mode_is_applied_to_payment(adapter, mode, boundary, ordinary):
    r1 = _calc(adapter, principal=3000006, annual_rate=0, term_months=12, currency_unit="1",
               payment_rounding=mode)
    r2 = _calc(adapter, principal=100000000, annual_rate=5, term_years=30, currency_unit="1",
               payment_rounding=mode)
    assert r1.status is CalculationStatus.SUCCESS and r2.status is CalculationStatus.SUCCESS
    assert r1.outputs["monthly_payment"] == boundary
    assert r2.outputs["monthly_payment"] == ordinary


def test_default_rounding_is_still_half_up(adapter):
    base = dict(principal=3000006, annual_rate=0, term_months=12, currency_unit="1")
    default = _calc(adapter, **base)
    explicit = _calc(adapter, **base, payment_rounding="ROUND_HALF_UP")
    assert default.outputs == explicit.outputs and default.outputs["monthly_payment"] == 250001


def test_negative_principal_is_rejected_before_rounding(adapter):
    """어댑터에는 음수 금액을 반올림하는 경로가 없다 — 음수 원금은 검증에서 거부된다."""
    ok, errors = adapter.validate_inputs(SEM, {"principal": -1000, "annual_rate": 5, "term_years": 1})
    assert ok is False and [e.field_name for e in errors] == ["principal"]


# ── B. 비정수 상환 개월 거부, 정수 개월 유지 ───────────────────────────────────

@pytest.mark.parametrize("term_years,months", [(1 / 12, 1), (0.5, 6), (1.5, 18), (30, 360), ("1.5", 18)])
def test_whole_month_terms_are_accepted_with_exact_month_count(adapter, term_years, months):
    ok, errors = adapter.validate_inputs(SEM, {"principal": 36000000, "annual_rate": 0, "term_years": term_years})
    assert ok is True and errors == []
    r = _calc(adapter, principal=36000000, annual_rate=0, term_years=term_years)
    assert r.status is CalculationStatus.SUCCESS
    assert len(r.schedule) == months                                    # 절삭 없이 정확한 개월 수
    assert r.outputs["monthly_payment"] == 36000000 / months            # 0% 금리 손 계산값(나누어떨어짐)


@pytest.mark.parametrize("inputs,field", [
    ({"term_years": 1.1}, "term_years"),        # 13.2개월
    ({"term_years": 0.0001}, "term_years"),     # 0.0012개월
    ({"term_months": 18.5}, "term_months"),
])
def test_non_whole_month_terms_are_invalid_input_in_validate_and_calculate(adapter, inputs, field):
    full = {"principal": 100000000, "annual_rate": 5, **inputs}
    ok, errors = adapter.validate_inputs(SEM, full)
    assert ok is False
    assert [(e.code, e.field_name) for e in errors] == [(FailureCode.INVALID_INPUT, field)]
    assert "whole number of months" in errors[0].diagnostic
    r = adapter.calculate(SEM, full, CTX, {}, {})
    assert r.status is CalculationStatus.FAILURE and r.outputs == {} and r.schedule == []
    assert [(e.code, e.field_name) for e in r.errors] == [(FailureCode.INVALID_INPUT, field)]


@pytest.mark.parametrize("term,diag", [
    (0, "term_years must be positive"),
    (-1, "term_years must be positive"),
    (float("nan"), "term_years must be an integer"),
    (float("inf"), "term_years must be an integer"),
    ("abc", "term_years must be an integer"),
    (None, "term_years must be an integer"),
])
def test_zero_negative_nan_inf_and_garbage_terms_are_invalid(adapter, term, diag):
    ok, errors = adapter.validate_inputs(SEM, {"principal": 100000000, "annual_rate": 5, "term_years": term})
    assert ok is False and [(e.code, e.diagnostic) for e in errors] == [(FailureCode.INVALID_INPUT, diag)]
    r = _calc(adapter, principal=100000000, annual_rate=5, term_years=term)
    assert r.status is CalculationStatus.FAILURE
    assert [e.code for e in r.errors] == [FailureCode.INVALID_INPUT]


def test_missing_term_keeps_existing_missing_parameter_contract(adapter):
    ok, errors = adapter.validate_inputs(SEM, {"principal": 100000000, "annual_rate": 5})
    assert ok is False
    assert [(e.code, e.field_name) for e in errors] == [(FailureCode.MISSING_PARAMETER, "term_months")]


def test_integer_month_result_unchanged_for_standard_loan(adapter):
    """정수 개월 정상 입력의 기본 결과(currency_unit 0.01, HALF_UP)가 그대로인지 — 수정 전 값과 비교."""
    r = _calc(adapter, principal=100000000, annual_rate=5, term_years=30)
    assert r.status is CalculationStatus.SUCCESS and len(r.schedule) == 360
    assert r.outputs["monthly_payment"] == 536821.62
    assert r.outputs["total_payment"] == 193255783.2
