# -*- coding: utf-8 -*-
"""tests/test_cq10_tp_reconciliation.py — CQ-10 TP-B/TP-B reconciliation regression.

DEC-CQ13-01 chose TP-B: total_payment = round(raw_monthly * term_months, currency_unit).
independent_loan.py must follow TP-B, not TP-B (rounded monthly * term).
"""
import json
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GT_PATH = ROOT / "ground_truth" / "loan-repayment-calculator" / "v2.1.0.json"


def _raw_monthly(principal, annual_rate, term_years):
    n = int(term_years) * 12
    with localcontext() as ctx:
        ctx.prec = 50
        p = Decimal(str(principal))
        r = Decimal(str(annual_rate)) / Decimal(1200)
        if r == 0:
            m = p / Decimal(n)
        else:
            f = (Decimal(1) + r) ** n
            m = p * r * f / (f - Decimal(1))
        return m, n


def test_independent_loan_uses_tp_b_total_payment():
    from modules.factory.ground_truth.independent_loan import calculate_independent_loan

    cases = [
        (1000000000000, 5.0, 30),
        (100000000, 1000.0, 30),
        (100000000, 5.0, 100),
    ]
    for P, rate, ty in cases:
        n = ty * 12
        res = calculate_independent_loan(P, rate, n, "0.000001")
        raw, _ = _raw_monthly(P, rate, ty)
        # won-level comparison (GT stores integers)
        tp_b_won = int((raw * Decimal(n)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        tp_e_won = int((raw.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP) * Decimal(n)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        res_won = int(round(res.total_payment))
        assert res_won == tp_b_won, (P, rate, ty, res_won, tp_b_won)
        if tp_b_won != tp_e_won:
            assert res_won != tp_e_won, (P, rate, ty, res_won, tp_e_won)


def test_independent_loan_matches_gt_v21_expected():
    from modules.factory.ground_truth.independent_loan import calculate_independent_loan

    data = json.loads(GT_PATH.read_text(encoding="utf-8"))
    for c in data["cases"]:
        if c["case_id"] not in ("GT6_1조_5%_30년", "GT7_1억_1000%_30년", "GT8_1억_5%_100년"):
            continue
        inp = c["inputs"]
        n = inp["term_years"] * 12
        res = calculate_independent_loan(inp["principal"], inp["annual_rate"], n, inp["currency_unit"])
        exp = c["expected_outputs"]
        for field, key in (("monthly_payment", "monthly_payment"),
                           ("total_payment", "total_payment"),
                           ("total_interest", "total_interest")):
            assert abs(getattr(res, key) - exp[field]) <= 1.0, (c["case_id"], field, getattr(res, key), exp[field])
