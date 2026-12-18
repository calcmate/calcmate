# -*- coding: utf-8 -*-
"""modules.factory.engine.adapters.independent_decimal_loan_adapter — Independent Decimal Loan Adapter.

CQ-10 ADAPT 5: mortgagemath와 독립된 순수 Decimal 계산 경로.
Engine Registry에 'independent-decimal' 이름으로 등록된다.
"""

from __future__ import annotations
from typing import Any

from modules.factory.engine import (
    CalculationEngine,
    CalculationContext,
    CalculationResult,
    CalculationStatus,
    FailureCode,
    CalculationError,
)
from modules.factory.semantics import CalculationSemantics
from modules.factory.ground_truth.independent_loan import calculate_independent_loan


class IndependentDecimalLoanAdapter(CalculationEngine):
    @property
    def engine_name(self) -> str:
        return "independent-decimal"

    @property
    def engine_version(self) -> str:
        return "1.0.0"

    def get_supported_features(self) -> list[str]:
        return ["amortization", "cent_precision"]

    def validate_inputs(self, semantics, inputs):
        errors = []
        try:
            principal = inputs.get("principal")
            if principal is None:
                errors.append(CalculationError(FailureCode.MISSING_PARAMETER, "principal missing", "principal required", "principal"))
            rate = inputs.get("annual_rate")
            if rate is None:
                errors.append(CalculationError(FailureCode.MISSING_PARAMETER, "annual_rate missing", "annual_rate required", "annual_rate"))
            has_tm = "term_months" in inputs
            has_ty = "term_years" in inputs
            if not (has_tm or has_ty):
                errors.append(CalculationError(FailureCode.MISSING_PARAMETER, "term missing", "term_months or term_years required", "term_months"))
        except Exception as e:
            errors.append(CalculationError(FailureCode.INVALID_INPUT, str(e), str(e)))
        return (len(errors) == 0, errors)

    def calculate(self, semantics, inputs, context, parameters, evidence):
        import time
        start = time.perf_counter()
        try:
            principal = inputs.get("principal")
            rate = inputs.get("annual_rate")
            unit = inputs.get("annual_rate_unit")
            from modules.factory.engine.adapters.mortgagemath_adapter import _normalize_annual_rate
            rate_pct = _normalize_annual_rate(rate, unit)
            if "term_months" in inputs:
                n = int(float(inputs["term_months"]))
            else:
                n = int(float(inputs["term_years"]) * 12)
            cu = inputs.get("currency_unit", "0.000001")
            res = calculate_independent_loan(principal, rate_pct, n, cu)
            ms = (time.perf_counter() - start) * 1000.0
            return CalculationResult(
                status=CalculationStatus.SUCCESS,
                outputs={
                    "monthly_payment": res.monthly_payment,
                    "total_payment": res.total_payment,
                    "total_interest": res.total_interest,
                },
                schedule=[],
                diagnostics=[],
                parameters_used={"principal": str(principal), "annual_rate": str(rate), "term_months": str(n)},
                evidence_used=list(evidence.keys()) if evidence else [],
                engine_version=self.engine_version,
                semantics_version=semantics.version,
                execution_time_ms=ms,
                errors=[],
            )
        except Exception as e:
            ms = (time.perf_counter() - start) * 1000.0
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                outputs={},
                schedule=[],
                diagnostics=[str(e)],
                parameters_used={},
                evidence_used=[],
                engine_version=self.engine_version,
                semantics_version=semantics.version,
                execution_time_ms=ms,
                errors=[CalculationError(FailureCode.CALCULATION_ERROR, "calc error", str(e))],
            )


def register_independent_decimal_loan_adapter():
    from modules.factory.engine import EngineFactory
    EngineFactory.register_adapter("independent-decimal", IndependentDecimalLoanAdapter)