"""Tests for the fail-closed 국민연금 employee contribution rate lookup.

Scope: ``E2-NP-RATE-LOOKUP-IMPLEMENTATION-01`` — date lookup, no fallback,
separate verification lookup, registry checks, and no E2 linkage.
"""

import ast
import dataclasses
import unittest
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

from engines.rates.np.e2_np_manual_gazette_record import (
    NP_2026_EMPLOYEE_CONTRIBUTION_RECORD as RECORD,
    OPERATIONAL_STATUS,
    RECORD_FILE_SHA256,
    RECORD_ID,
    RECORD_FILE_SHA256_2027_2032,
    RECORD_ID_2027_2032,
    NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS as YEARLY,
)
from engines.rates.np.e2_np_rate_lookup import (
    NpRateLookupResult,
    RateLookupError,
    RateNotFoundError,
    RecordRegistryError,
    UnknownRecordError,
    check_registry,
    get_np_verification,
    lookup_np_employee_contribution,
)

MODULE_PATH = Path(__file__).resolve().parents[1] / "engines" / "rates" / "np" / "e2_np_rate_lookup.py"


class TestRateLookup(unittest.TestCase):
    def test_period_bounds_return_2026_rate(self):
        for day in (date(2026, 1, 1), date(2026, 7, 1), date(2026, 12, 31)):
            with self.subTest(day=day):
                r = lookup_np_employee_contribution(day)
                self.assertEqual((r.numerator, r.denominator), (475, 10000))
                self.assertEqual(r.decimal_text, "0.0475")
                self.assertEqual(r.as_fraction(), Fraction(475, 10000))

    def test_result_carries_reference_and_status(self):
        r = lookup_np_employee_contribution(date(2026, 3, 1))
        self.assertEqual(r.record_id, RECORD_ID)
        self.assertEqual(r.subject, "국민연금 사업장가입자 기여금(가입자 본인 부담분)")
        self.assertEqual((r.period_start, r.period_end_exclusive),
                         (date(2026, 1, 1), date(2027, 1, 1)))
        self.assertEqual(r.primary_citation,
                         "국민연금법 부칙 <법률 제20903호> 제4조 제1항 제1호")
        self.assertEqual(r.base_version_mst, "280269")
        self.assertEqual(r.record_file_sha256, RECORD_FILE_SHA256)
        self.assertEqual(r.operational_status, OPERATIONAL_STATUS)
        self.assertEqual(r.operational_status, "E2 PASS 아님 / 판정 미실시")

    def test_outside_period_raises_without_fallback(self):
        for day in (date(2025, 12, 31), date(2033, 1, 1), date(2040, 1, 1)):
            with self.subTest(day=day), self.assertRaises(RateNotFoundError):
                lookup_np_employee_contribution(day)
        self.assertTrue(issubclass(RateNotFoundError, RateLookupError))

    def test_2027_to_2032_rates_by_year(self):
        expected = {2027: (500, "0.05"), 2028: (525, "0.0525"), 2029: (550, "0.055"),
                    2030: (575, "0.0575"), 2031: (600, "0.06"), 2032: (625, "0.0625")}
        for year, (num, dec) in expected.items():
            for day in (date(year, 1, 1), date(year, 12, 31)):
                with self.subTest(day=day):
                    r = lookup_np_employee_contribution(day)
                    self.assertEqual((r.numerator, r.denominator, r.decimal_text),
                                     (num, 10000, dec))
                    self.assertEqual((r.period_start, r.period_end_exclusive),
                                     (date(year, 1, 1), date(year + 1, 1, 1)))
                    self.assertEqual(r.record_id, f"{RECORD_ID_2027_2032}/{year}")
                    self.assertEqual(r.record_file_sha256, RECORD_FILE_SHA256_2027_2032)
                    self.assertEqual(r.operational_status, OPERATIONAL_STATUS)
                    self.assertEqual(r.base_version_mst, "280269")

    def test_yearly_periods_are_contiguous(self):
        for year in range(2026, 2032):
            a = lookup_np_employee_contribution(date(year, 12, 31))
            b = lookup_np_employee_contribution(date(year + 1, 1, 1))
            self.assertEqual(a.period_end_exclusive, b.period_start)

    def test_non_date_input_rejected(self):
        for bad in (datetime(2026, 1, 1), "2026-01-01", 2026, None):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                lookup_np_employee_contribution(bad)

    def test_result_is_rate_only_frozen_and_float_free(self):
        r = lookup_np_employee_contribution(date(2026, 1, 1))
        names = {f.name for f in dataclasses.fields(NpRateLookupResult)}
        self.assertFalse(names & {"verification", "inter_version_comparisons",
                                  "gazette_comparisons", "derived_version_search"})
        self.assertFalse(any(isinstance(getattr(r, n), float) for n in names))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            r.decimal_text = "0.09"  # type: ignore[misc]


class TestVerificationLookup(unittest.TestCase):
    def test_returns_record_verification(self):
        self.assertIs(get_np_verification(RECORD_ID), RECORD.verification)
        for r in YEARLY:
            self.assertIs(get_np_verification(r.record_id), r.verification)

    def test_unknown_or_bad_record_id(self):
        with self.assertRaises(UnknownRecordError):
            get_np_verification("UNKNOWN")
        with self.assertRaises(TypeError):
            get_np_verification(None)


class TestRegistry(unittest.TestCase):
    def test_single_record_registry_is_valid(self):
        self.assertEqual(check_registry((RECORD,)), (RECORD,))

    def test_full_registry_is_valid(self):
        self.assertEqual(len(check_registry((RECORD,) + YEARLY)), 7)

    def test_overlapping_periods_rejected(self):
        with self.assertRaisesRegex(RecordRegistryError, "overlapping"):
            check_registry((RECORD, RECORD))

    def test_duplicate_record_id_rejected(self):
        md = dataclasses.replace(
            RECORD.rate_metadata,
            period=dataclasses.replace(RECORD.rate_metadata.period,
                                       start=date(2027, 1, 1), end_exclusive=date(2028, 1, 1)))
        other = dataclasses.replace(RECORD, rate_metadata=md)
        with self.assertRaisesRegex(RecordRegistryError, "duplicate record_id"):
            check_registry((RECORD, other))

    def test_empty_or_wrong_entries_rejected(self):
        for bad in ((), ("x",)):
            with self.subTest(bad=bad), self.assertRaises(RecordRegistryError):
                check_registry(bad)


class TestNoE2Linkage(unittest.TestCase):
    def test_module_imports_only_record_module_and_stdlib(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(("." * node.level) + (node.module or ""))
        self.assertEqual(imported, {"dataclasses", "datetime", "fractions", "typing",
                                    ".e2_np_manual_gazette_record"})
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertNotIn("open", names)


if __name__ == "__main__":
    unittest.main()
