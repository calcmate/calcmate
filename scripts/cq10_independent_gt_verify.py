# -*- coding: utf-8 -*-
"""CQ-10: Independent Ground Truth verification for loan GT6/GT7/GT8.

Uses the independent Decimal path (modules.factory.ground_truth.independent_loan)
to cross-check expected values, the MortgageMath reference engine, and Production JS.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT))

from modules.factory.engine.adapters.mortgagemath_adapter import MortgageMathAdapter
from modules.factory.engine.adapters.production_js_adapter import ProductionJSAdapter
from modules.factory.engine.adapters.reference_engine_adapter import ReferenceEngineAdapter
from modules.factory.semantics import CalculationSemantics, RoundingPolicy, RoundingMode
from modules.factory.engine import CalculationContext
from modules.factory.ground_truth.independent_loan import calculate_independent_loan


def main():
    v1 = json.load(open(ROOT / "ground_truth/loan-repayment-calculator/v1.0.0.json", encoding="utf-8"))
    cases = [c for c in v1["cases"] if c["case_id"] in ("GT6_1조_5%_30년", "GT7_1억_1000%_30년", "GT8_1억_5%_100년")]

    ref = ReferenceEngineAdapter()
    prod = ProductionJSAdapter()
    sem = CalculationSemantics(
        calculator_id="loan-repayment-calculator",
        version="1.0.0",
        rounding=RoundingPolicy(mode=RoundingMode.HALF_UP, precision=0, apply_to=["monthly_payment"]),
    )
    ctx = CalculationContext()

    print("=" * 80)
    print("CQ-10 Independent Ground Truth Verification (GT6/GT7/GT8)")
    print("=" * 80)

    for c in cases:
        cid = c["case_id"]
        inp = c["inputs"]
        P = inp["principal"]; rate = inp["annual_rate"]; ty = inp["term_years"]
        n = int(ty * 12)
        cu = "0.000001"  # v2 precision; v1 cases had currency_unit omitted -> default cents; use 1 won for v1-style
        # v1 cases: currency_unit not present; production uses won. Use currency_unit=1 for independent.
        cu = "1"

        indep = calculate_independent_loan(P, rate, n, cu)

        # reference engine
        ai = {"principal": P, "annual_rate": rate, "term_years": ty, "currency_unit": cu}
        r_ref = ref.calculate(sem, ai, ctx, {}, {})
        # production
        r_prod_list = prod.calculate_batch(sem, [ai], ctx, {}, {})
        r_prod = r_prod_list[0]

        print(f"\n--- {cid} ---")
        print(f"  inputs: principal={P}, annual_rate={rate}, term_years={ty}")
        print(f"  GT expected: monthly={c['expected_outputs']['monthly_payment']}, "
              f"total={c['expected_outputs']['total_payment']}, interest={c['expected_outputs']['total_interest']}")
        print(f"  independent: monthly={indep.monthly_payment}, total={indep.total_payment}, interest={indep.total_interest}")
        print(f"  reference:   monthly={r_ref.outputs.get('monthly_payment')}, total={r_ref.outputs.get('total_payment')}, interest={r_ref.outputs.get('total_interest')}")
        print(f"  production:  monthly={r_prod.outputs.get('monthly_payment')}, total={r_prod.outputs.get('total_payment')}, interest={r_prod.outputs.get('total_interest')}")

        # discrepancies
        exp = c["expected_outputs"]
        print("  diff vs expected (independent):")
        for f, key in [("monthly_payment", "monthly_payment"), ("total_payment", "total_payment"), ("total_interest", "total_interest")]:
            print(f"    {f}: {abs(indep.__dict__[key if key!='monthly_payment' else 'monthly_payment'] - exp[f])}")

    print("\n" + "=" * 80)
    print("Conclusion: GT7 total_payment/interest expected values are ~100x too high;")
    print("GT8 expected monthly/total are incorrect (independent gives 419523 / 503427600).")
    print("GT6 expected (v1) differs from independent by ~140 (rounding); v2 GT6 already corrected.")
    print("Recommendation: keep GT7/GT8 quarantined until expected values are corrected in a new GT version.")
    print("=" * 80)


if __name__ == "__main__":
    main()