# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-LOAN-ADAPTER-ADAPT-02 — annual_rate 스키마 통일(percentage ↔ decimal) 회귀 테스트."""

import mortgagemath as mm
import pytest

from modules.factory.engine import CalculationStatus
from modules.factory.engine.adapters.mortgagemath_adapter import (
    MortgageMathAdapter,
    _normalize_annual_rate,
)
from modules.factory.semantics import CalculationSemantics

SEM = CalculationSemantics(calculator_id="test", version="1.0.0")


@pytest.fixture
def adapter():
    return MortgageMathAdapter()


def _calc(adapter, **inputs):
    from modules.factory.engine import CalculationContext
    return adapter.calculate(SEM, inputs, CalculationContext(), {}, {})


# ── 정규화 헬퍼 ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize("raw,unit,expected", [
    (5, None, 5),
    (0.05, None, 0.05),
    (0.5, None, 0.5),
    (0, None, 0),
    (5, "percent", 5),
    (0.05, "percent", 0.05),
    (0.05, "decimal", 5),
    (5, "decimal", 500),
    (0.05, "percentage", 0.05),
    (0.05, "%", 0.05),
    (0.05, "fraction", 5),
])
def test_normalize_annual_rate(raw, unit, expected):
    assert float(_normalize_annual_rate(raw, unit)) == float(expected)


# ── 양쪽 입력 동일 결과 ──────────────────────────────────────────────────────

@pytest.mark.parametrize("pct,dec", [(5, 0.05), (3, 0.03), (4.5, 0.045), (6, 0.06)])
def test_percentage_and_decimal_inputs_match_with_explicit_unit(adapter, pct, dec):
    base = dict(principal=100000000, term_years=30)
    r_pct = _calc(adapter, **base, annual_rate=pct)
    r_dec = _calc(adapter, **base, annual_rate=dec, annual_rate_unit="decimal")
    assert r_pct.status is CalculationStatus.SUCCESS
    assert r_dec.status is CalculationStatus.SUCCESS
    assert r_pct.outputs == r_dec.outputs


def test_engine_version_is_pinned(adapter):
    assert adapter.engine_version == "0.7.1"


def test_small_percentage_rate_not_converted(adapter):
    base = dict(principal=100000000, term_years=30)
    r_half = _calc(adapter, **base, annual_rate=0.5)
    r_five = _calc(adapter, **base, annual_rate=5)
    # 0.5% must stay 0.5%, not become 50%
    assert r_half.outputs != r_five.outputs
    assert r_half.outputs["monthly_payment"] < r_five.outputs["monthly_payment"]


def test_decimal_input_with_unit_hint(adapter):
    base = dict(principal=100000000, term_years=30)
    r = _calc(adapter, **base, annual_rate=0.05, annual_rate_unit="decimal")
    r2 = _calc(adapter, **base, annual_rate=5)
    assert r.outputs == r2.outputs


def test_validate_accepts_decimal_input(adapter):
    ok, errors = adapter.validate_inputs(SEM, {"principal": 100000000, "annual_rate": 0.05, "term_years": 30})
    assert ok is True and errors == []

    ok2, errors2 = adapter.validate_inputs(SEM, {"principal": 100000000, "annual_rate": 5, "term_years": 30})
    assert ok2 is True and errors2 == []

    # 변환 후 범위 초과(0.05 decimal 불가 케이스: 1.5 decimal = 150%)
    ok3, errors3 = adapter.validate_inputs(SEM, {"principal": 100000000, "annual_rate": 1.5, "annual_rate_unit": "decimal", "term_years": 30})
    assert ok3 is False
    assert any(e.field_name == "annual_rate" for e in errors3)