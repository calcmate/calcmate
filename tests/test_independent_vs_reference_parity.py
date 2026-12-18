# -*- coding: utf-8 -*-
"""Parity: independent-decimal adapter vs reference (mortgagemath) adapter on v2.1.0."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest

from modules.factory.engine.adapters import (
    IndependentDecimalLoanAdapter,
    ReferenceEngineAdapter,
    register_independent_decimal_loan_adapter,
    register_reference_engine_adapter,
)
from modules.factory.engine import CalculationContext, EngineFactory, EngineConfig
from modules.factory.ground_truth.loader import load_suite
from modules.factory.semantics import CalculationSemantics

register_independent_decimal_loan_adapter()
register_reference_engine_adapter()


SEM = CalculationSemantics(calculator_id="loan-repayment-calculator", version="2.1.0")
SUITE = load_suite("loan-repayment-calculator", "2.1.0")


@pytest.fixture(scope="module")
def adapters():
    return IndependentDecimalLoanAdapter(), ReferenceEngineAdapter()


def test_parity_all_v21_cases(adapters):
    indep, ref = adapters
    ctx = CalculationContext()
    for case in SUITE.cases:
        inputs = dict(case.inputs)
        r_i = indep.calculate(SEM, inputs, ctx, {}, {})
        r_r = ref.calculate(SEM, inputs, ctx, {}, {})
        assert r_i.status == r_r.status, case.case_id
        for field in ("monthly_payment", "total_payment", "total_interest"):
            assert field in r_i.outputs and field in r_r.outputs, case.case_id
            diff = abs(r_i.outputs[field] - r_r.outputs[field])
            assert diff <= 1.0, (case.case_id, field, diff)


def test_parity_case_count():
    assert len(SUITE.cases) == 8