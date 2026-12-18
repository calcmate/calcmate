# -*- coding: utf-8 -*-
"""Independent loan calculation using pure Decimal arithmetic (CQ-10).

This module provides a second, independent computation path for the loan
repayment calculator. It does NOT use mortgagemath, so it can serve as an
independent Ground Truth check against the MortgageMath reference engine.

CQ-12 contract (DEC-CQ13-01, TP-B): total_payment = round(raw_monthly * term_months, currency_unit),
total_interest = total_payment - principal. Intermediate precision is kept
at full Decimal precision; the monthly payment is rounded to the currency
unit for display, but the total uses the unrounded monthly value (TP-B),
not the rounded monthly value (old TP-E).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, localcontext, ROUND_HALF_UP
from typing import Any


@dataclass
class IndependentLoanResult:
    monthly_payment: float
    total_payment: float
    total_interest: float
    term_months: int


def calculate_independent_loan(
    principal: Any,
    annual_rate_percent: Any,
    term_months: int,
    currency_unit: Any = "0.000001",
) -> IndependentLoanResult:
    """Compute loan repayment using pure Decimal arithmetic.

    annual_rate_percent: annual interest rate as a percentage (5 for 5%).
    """
    P = Decimal(str(principal))
    rate = Decimal(str(annual_rate_percent))
    n = int(term_months)
    cu = Decimal(str(currency_unit))

    r = rate / Decimal(1200)  # monthly rate fraction
    with localcontext() as ctx:
        ctx.prec = 50
        if r == 0:
            raw_payment = P / Decimal(n)
        else:
            factor = (Decimal(1) + r) ** n
            raw_payment = P * r * factor / (factor - Decimal(1))
        mp = raw_payment.quantize(cu, rounding=ROUND_HALF_UP)
        # TP-B (DEC-CQ13-01): total uses unrounded raw monthly * term, not rounded monthly * term
        tp = (raw_payment * Decimal(n)).quantize(cu, rounding=ROUND_HALF_UP)
        ti = tp - P
    return IndependentLoanResult(
        monthly_payment=float(mp),
        total_payment=float(tp),
        total_interest=float(ti),
        term_months=n,
    )