"""Tests for the fail-closed 국민연금 monthly employee contribution calculation.

Scope: 2026-12-13 approved unit — 천원 미만 버림, 하한·상한 by billing month,
year rate, 10원 미만 버림, no fallback outside 2026-01..2027-06.
"""

import ast
import dataclasses
import hashlib
import unittest
from pathlib import Path

from engines.rates.np.e2_np_contribution_calc import (
    INCOME_LIMIT_NOTICES,
    LIMITS_RECORD_FILE_PATH,
    LIMITS_RECORD_FILE_SHA256,
    OPEN_ITEMS,
    ROUNDING_CHECK_RECORD_FILE_PATH,
    ROUNDING_CHECK_RECORD_FILE_SHA256,
    SCOPE_RECORD_FILE_PATH,
    SCOPE_RECORD_FILE_SHA256,
    IncomeLimitNotFoundError,
    calc_np_employee_contribution,
    find_income_limit_notice,
)
from engines.rates.np.e2_np_manual_gazette_record import OPERATIONAL_STATUS
from engines.rates.np.e2_np_rate_lookup import RateLookupError, RateNotFoundError

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO_ROOT / "engines" / "rates" / "np" / "e2_np_contribution_calc.py"


class TestContribution(unittest.TestCase):
    def check(self, income, year, month, standard, applied, contribution):
        r = calc_np_employee_contribution(income, year, month)
        self.assertEqual((r.standard_monthly_income, r.limit_applied, r.contribution_won),
                         (standard, applied, contribution))
        return r

    def test_plain_2026(self):
        r = self.check(3_000_000, 2026, 1, 3_000_000, "none", 142_500)
        self.assertEqual((r.rate_numerator, r.rate_denominator, r.rate_decimal_text),
                         (475, 10000, "0.0475"))

    def test_under_1000_won_dropped_and_under_10_won_dropped(self):
        # 3,333,999 -> 3,333,000; x 475/10000 = 158,317.5 -> 158,310
        self.check(3_333_999, 2026, 3, 3_333_000, "none", 158_310)

    def test_lower_limit_switches_in_july(self):
        r = self.check(300_000, 2026, 6, 400_000, "lower", 19_000)
        self.assertEqual(r.limit_notice, "보건복지부고시 제2025-24호")
        r = self.check(300_000, 2026, 7, 410_000, "lower", 19_470)  # 19,475 -> 19,470
        self.assertEqual(r.limit_notice, "보건복지부고시 제2026-31호")

    def test_upper_limit(self):
        self.check(10_000_000, 2026, 6, 6_370_000, "upper", 302_570)  # 302,575
        self.check(10_000_000, 2026, 7, 6_590_000, "upper", 313_020)  # 313,025
        self.check(10_000_000, 2027, 1, 6_590_000, "upper", 329_500)  # rate 500/10000

    def test_limit_boundaries_are_inclusive(self):
        self.check(400_000, 2026, 1, 400_000, "none", 19_000)
        self.check(399_999, 2026, 1, 400_000, "lower", 19_000)
        self.check(6_370_999, 2026, 1, 6_370_000, "none", 302_570)

    def test_matches_official_mock_calculator(self):
        # 4insure 모의계산 2026-12-13: 근로자 부담금 19,470 / 158,310 (총액 38,940 / 316,620)
        self.check(410_000, 2026, 7, 410_000, "none", 19_470)
        self.check(3_333_999, 2026, 7, 3_333_000, "none", 158_310)

    def test_rounding_open_item_closed(self):
        self.assertFalse(any("끝수" in item for item in OPEN_ITEMS))
        self.assertEqual(len(OPEN_ITEMS), 2)
        r = calc_np_employee_contribution(410_000, 2026, 7)
        self.assertEqual(r.rounding_check_record_file_sha256, ROUNDING_CHECK_RECORD_FILE_SHA256)
        self.assertIn("각각 버림", r.rounding_rule)

    def test_employer_share_and_total(self):
        cases = (
            (410_000, 2026, 7, 19_470, 38_940),      # 공식 모의계산
            (3_333_999, 2026, 7, 158_310, 316_620),  # 공식 모의계산
            (1_060_000, 2026, 1, 50_350, 100_700),   # 공단 안내 예시
            (10_000_000, 2027, 1, 329_500, 659_000),
        )
        for income, year, month, share, total in cases:
            with self.subTest(income=income, year=year, month=month):
                r = calc_np_employee_contribution(income, year, month)
                self.assertEqual((r.contribution_won, r.employer_share_won, r.total_premium_won),
                                 (share, share, total))
                self.assertEqual(r.scope_record_file_sha256, SCOPE_RECORD_FILE_SHA256)

    def test_2027_rate_applies(self):
        self.check(3_000_000, 2027, 6, 3_000_000, "none", 150_000)

    def test_months_outside_coverage_raise(self):
        with self.assertRaises(RateNotFoundError):
            calc_np_employee_contribution(3_000_000, 2025, 12)
        with self.assertRaises(IncomeLimitNotFoundError):
            calc_np_employee_contribution(3_000_000, 2027, 7)
        self.assertTrue(issubclass(IncomeLimitNotFoundError, RateLookupError))

    def test_bad_inputs(self):
        for args, exc in (((3_000_000.0, 2026, 1), TypeError),
                          ((True, 2026, 1), TypeError),
                          ((3_000_000, 2026, 1.0), TypeError),
                          ((-1, 2026, 1), ValueError),
                          ((3_000_000, 2026, 13), ValueError),
                          ((3_000_000, 2026, 0), ValueError)):
            with self.subTest(args=args), self.assertRaises(exc):
                calc_np_employee_contribution(*args)

    def test_result_carries_status_and_references(self):
        r = calc_np_employee_contribution(3_000_000, 2026, 1)
        self.assertEqual(r.operational_status, OPERATIONAL_STATUS)
        self.assertEqual(r.limits_record_file_sha256, LIMITS_RECORD_FILE_SHA256)
        self.assertTrue(r.rate_record_id.startswith("CALCMATE-E2-NP-2026"))
        self.assertFalse(any(isinstance(getattr(r, f.name), float)
                             for f in dataclasses.fields(r)))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            r.contribution_won = 0  # type: ignore[misc]


class TestNotices(unittest.TestCase):
    def test_notice_values(self):
        a, b = INCOME_LIMIT_NOTICES
        self.assertEqual((a.lower_won, a.upper_won, a.first_month, a.last_month),
                         (400_000, 6_370_000, (2025, 7), (2026, 6)))
        self.assertEqual((b.lower_won, b.upper_won, b.first_month, b.last_month),
                         (410_000, 6_590_000, (2026, 7), (2027, 6)))
        self.assertIs(find_income_limit_notice(2026, 6), a)
        self.assertIs(find_income_limit_notice(2026, 7), b)

    def test_record_file_on_disk_matches_reference(self):
        path = REPO_ROOT / LIMITS_RECORD_FILE_PATH
        if not path.is_file():
            self.skipTest("record file not present in this checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         LIMITS_RECORD_FILE_SHA256)

    def test_rounding_record_on_disk_matches_reference(self):
        path = REPO_ROOT / ROUNDING_CHECK_RECORD_FILE_PATH
        if not path.is_file():
            self.skipTest("record file not present in this checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         ROUNDING_CHECK_RECORD_FILE_SHA256)

    def test_scope_record_on_disk_matches_reference(self):
        path = REPO_ROOT / SCOPE_RECORD_FILE_PATH
        if not path.is_file():
            self.skipTest("record file not present in this checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         SCOPE_RECORD_FILE_SHA256)

    def test_module_has_no_e2_import_or_io(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(("." * node.level) + (node.module or ""))
        self.assertEqual(imported, {"dataclasses", "datetime", "typing",
                                    ".e2_np_manual_gazette_record", ".e2_np_rate_lookup"})
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertNotIn("open", names)


if __name__ == "__main__":
    unittest.main()
