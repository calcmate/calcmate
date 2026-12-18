# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-INDEPENDENT-DECIMAL-LOAN-ADAPTER — registry wiring tests."""

import pytest

from modules.factory.engine import CalculationContext, CalculationStatus, EngineConfig, EngineFactory
from modules.factory.engine.adapters import (
    IndependentDecimalLoanAdapter,
    register_independent_decimal_loan_adapter,
)
from modules.factory.semantics import CalculationSemantics


SEM = CalculationSemantics(calculator_id="loan-repayment-calculator", version="1.0.0")


@pytest.fixture
def adapter():
    return IndependentDecimalLoanAdapter()


def _calc(adapter, **inputs):
    return adapter.calculate(SEM, inputs, CalculationContext(), {}, {})


def test_engine_identity(adapter):
    assert adapter.engine_name == "independent-decimal"
    assert adapter.engine_version == "1.0.0"


def test_register_and_create():
    register_independent_decimal_loan_adapter()
    assert "independent-decimal" in EngineFactory.list_adapters()
    eng = EngineFactory.create_engine(EngineConfig(adapter_name="independent-decimal"))
    assert isinstance(eng, IndependentDecimalLoanAdapter)


def test_calculate_basic(adapter):
    r = _calc(adapter, principal=100000000, annual_rate=5.0, term_years=30, currency_unit="0.000001")
    assert r.status is CalculationStatus.SUCCESS
    assert abs(r.outputs["monthly_payment"] - 536821.623012) < 1e-6
    assert abs(r.outputs["total_payment"] - 193255784.28432) < 1e-3
    assert abs(r.outputs["total_interest"] - 93255784.28432) < 1e-3
    assert r.evidence_used == []


def test_evidence_used_recorded(adapter):
    r = adapter.calculate(SEM, {"principal": 100000000, "annual_rate": 5.0, "term_years": 1}, CalculationContext(), {}, {"ev1": {}})
    assert r.evidence_used == ["ev1"]


def test_validate_inputs_missing(adapter):
    ok, errs = adapter.validate_inputs(SEM, {"principal": 100000000})
    assert ok is False
    assert len(errs) > 0


def test_decimal_rate_unit(adapter):
    r1 = _calc(adapter, principal=100000000, annual_rate=5.0, term_years=30, currency_unit="0.000001")
    r2 = _calc(adapter, principal=100000000, annual_rate=0.05, term_years=30, currency_unit="0.000001", annual_rate_unit="decimal")
    assert r1.outputs == r2.outputs


def test_term_months_input(adapter):
    r = _calc(adapter, principal=100000000, annual_rate=5.0, term_months=360, currency_unit="0.000001")
    assert r.status is CalculationStatus.SUCCESS
    assert abs(r.outputs["monthly_payment"] - 536821.623012) < 1e-6