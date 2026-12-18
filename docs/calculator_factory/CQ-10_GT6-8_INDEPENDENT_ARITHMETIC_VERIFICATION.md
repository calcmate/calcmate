# CQ-10: GT6/GT7/GT8 Independent Arithmetic Verification

Date: 2026-12-18
Scope: Loan ground-truth cases GT6/GT7/GT8 (v2.1.0).
Method: Pure Decimal arithmetic (50-digit precision), ROUND_HALF_UP, independent of mortgagemath.
Existing GT files were NOT modified.

## Formula (independent)
Monthly rate r = annual_rate / 1200 (percent to fraction).
raw_monthly = P * r * (1+r)^n / ((1+r)^n - 1)   [P*r if r=0]
monthly_payment = round(raw_monthly, 0)  (won, HALF_UP)
total_payment = round(raw_monthly * n, 0)   (TP-B: raw sum, not rounded monthly * n)
total_interest = total_payment - principal

## Results

### GT6_1조_5%_30년
- Inputs: principal=1,000,000,000,000, rate=5.0%, term=30y (360m)
- raw monthly = 5,368,216,230.1213898...
- GT monthly_payment = 5,368,216,230  -> MATCH (diff 0)
- GT total_payment = 1,932,557,842,844 -> MATCH (round(raw*term)=1,932,557,842,844, diff 0)
- GT total_interest = 932,557,842,844 -> MATCH (total - principal, diff 0)
- Verdict: CONSISTENT (TP-B)

### GT7_1억_1000%_30년
- Inputs: principal=100,000,000, rate=1000.0%, term=30y (360m)
- raw monthly = 83,333,333.333333...
- GT monthly_payment = 83,333,333 -> MATCH (diff 0)
- GT total_payment = 30,000,000,000 -> MATCH (round(raw*term)=30,000,000,000, diff 0)
- GT total_interest = 29,900,000,000 -> MATCH (total - principal, diff 0)
- Verdict: CONSISTENT (TP-B)

### GT8_1억_5%_100년
- Inputs: principal=100,000,000, rate=5.0%, term=100y (1200m)
- raw monthly = 419,522.906310...
- GT monthly_payment = 419,523 -> MATCH (diff 0)
- GT total_payment = 503,427,488 -> MATCH (round(raw*term)=503,427,488, diff 0)
- GT total_interest = 403,427,488 -> MATCH (total - principal, diff 0)
- Verdict: CONSISTENT (TP-B)

## Key Finding
GT6/GT7/GT8 expected values are arithmetically self-consistent under TP-B
(total_payment = round(raw_monthly * term_months)).
This previously differed from modules/factory/ground_truth/independent_loan.py,
which implemented TP-B (total_payment = rounded_monthly * term_months). The two
disagreed by (monthly rounding error * term). For example GT6: TP-B total
= 1,932,557,842,800 vs GT (TP-B) = 1,932,557,842,844 (diff 44).

Resolved 2026-12-18: independent_loan.py was reconciled to TP-B (DEC-CQ13-01).
No GT file was modified.

## Evidence
- Command: python independent_loan + Decimal 50-digit arithmetic (above).
- No files modified. No tests run that write.
