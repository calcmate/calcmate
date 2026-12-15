"""Tests for the 국민연금 2026 manual gazette record value bundle.

Scope: ``E2-NP-MANUAL-GAZETTE-ENGINE-IMPLEMENTATION-01`` — the recorded values
match the approved record file, the invariants reject bad values, and the
record stays unlinked from E2 verdicts. Nothing here asserts a field, schema
or storage contract beyond this unit.
"""

import ast
import dataclasses
import hashlib
import unittest
from datetime import date, datetime
from fractions import Fraction
from pathlib import Path

from engines.rates.np.e2_np_manual_gazette_record import (
    NP_2026_EMPLOYEE_CONTRIBUTION_RECORD as RECORD,
    OPERATIONAL_STATUS,
    RECORD_FILE_PATH,
    RECORD_FILE_SHA256,
    RECORD_FILE_PATH_2027_2032,
    RECORD_FILE_SHA256_2027_2032,
    RECORD_ID,
    RECORD_ID_2027_2032,
    NP_2027_2032_EMPLOYEE_CONTRIBUTION_RECORDS as YEARLY,
    ROLE_BASE,
    ROLE_CURRENT_REFERENCE,
    ROLE_GAZETTE_COMPARISON,
    ApplicablePeriod,
    ComparisonResult,
    RateValue,
    RecordInvariantError,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = REPO_ROOT / "engines" / "rates" / "np" / "e2_np_manual_gazette_record.py"


def _iter_values(obj):
    yield obj
    if dataclasses.is_dataclass(obj):
        for f in dataclasses.fields(obj):
            yield from _iter_values(getattr(obj, f.name))
    elif isinstance(obj, tuple):
        for item in obj:
            yield from _iter_values(item)


class TestRecordValues(unittest.TestCase):
    def test_subject_is_employee_contribution_only(self):
        md = RECORD.rate_metadata
        self.assertEqual(md.subject, "국민연금 사업장가입자 기여금(가입자 본인 부담분)")
        self.assertEqual(md.excluded_subjects, ("사용자 부담금", "사업장 합계"))

    def test_legal_basis(self):
        lb = RECORD.rate_metadata.legal_basis
        self.assertEqual(lb.primary_citation,
                         "국민연금법 부칙 <법률 제20903호> 제4조 제1항 제1호")
        self.assertEqual(lb.primary_text, "2026년은 1만분의 475")
        self.assertEqual(lb.supporting_citation, "국민연금법 제88조 제3항")
        self.assertIn("요율 산출 근거가 아니며", lb.supporting_role)

    def test_rate_is_exact_integer_ratio_with_decimal_string(self):
        rate = RECORD.rate_metadata.rate
        self.assertEqual(rate.original_text, "1만분의 475")
        self.assertEqual((rate.numerator, rate.denominator), (475, 10000))
        self.assertIs(type(rate.numerator), int)
        self.assertIs(type(rate.denominator), int)
        self.assertEqual(rate.decimal_text, "0.0475")
        self.assertEqual(rate.as_fraction(), Fraction(475, 10000))
        self.assertEqual(rate.evidence_class, "DIRECTLY_STATED")

    def test_period_is_half_open_two_dates(self):
        p = RECORD.rate_metadata.period
        self.assertEqual(p.original_text, "2026년은")
        self.assertEqual((p.start, p.end_exclusive), (date(2026, 1, 1), date(2027, 1, 1)))
        self.assertTrue(p.contains(date(2026, 1, 1)))
        self.assertTrue(p.contains(date(2026, 12, 31)))
        self.assertFalse(p.contains(date(2025, 12, 31)))
        self.assertFalse(p.contains(date(2027, 1, 1)))

    def test_versions(self):
        md = RECORD.rate_metadata
        expected = {
            ROLE_BASE: ("280269", "제21203호", date(2025, 12, 16), date(2026, 1, 1)),
            ROLE_GAZETTE_COMPARISON: ("270511", "제20903호", date(2025, 4, 2), date(2026, 1, 1)),
            ROLE_CURRENT_REFERENCE: ("291347", "제22096호", date(2026, 10, 20), date(2026, 10, 20)),
        }
        for role, (mst, num, prom, eff) in expected.items():
            v = md.version(role)
            self.assertEqual((v.mst, v.law_number, v.promulgation_date, v.effective_date),
                             (mst, num, prom, eff))
            self.assertEqual(v.law_id, "001781")

    def test_verification_results(self):
        vr = RECORD.verification
        self.assertFalse(vr.base_version_directly_compared_with_gazette)
        self.assertTrue(all(c.result == "MATCH"
                            for c in vr.inter_version_comparisons + vr.gazette_comparisons))
        g = {c.name: c for c in vr.gazette_comparisons}
        item1 = g["제4조 제1항 제1호 — 관보 텍스트 레이어 대 API"]
        self.assertEqual(item1.sha256, "8f57c694e3a6d9a7")
        self.assertTrue(item1.sha256_is_prefix)
        self.assertIn("구조적 항·호 노드 비교 아님", item1.method)
        self.assertIn("진본확인 미실시(V0)", item1.limitations)
        para1 = g["제4조 제1항 전체 — 관보 텍스트 레이어 대 API"]
        self.assertEqual((para1.char_count, para1.sha256), (202, "b02daf0d92ea0333"))
        art4 = g["제4조 전체 — 관보 텍스트 레이어 대 API"]
        self.assertEqual(art4.char_count, 412)
        self.assertEqual(art4.sha256,
                         "1567485265861626e08ba184aad82b9227ec53db7eb83f1b1cff625db943d295")
        ident = vr.gazette_identification
        self.assertEqual(ident.gazette_issue, "관보 제20965호 별권1권")
        self.assertFalse(ident.reconfirmed)

    def test_g11(self):
        g11 = RECORD.verification.derived_version_search
        self.assertEqual(g11.result, "NO_MATCH_IN_INSPECTED_SCOPE")
        self.assertEqual(g11.inspected_law_numbers,
                         ("제21100호", "제21146호", "제21203호",
                          "제21689호", "제21931호", "제22096호"))
        self.assertEqual(g11.candidate_set_completeness, "UNVERIFIED")

    def test_status_and_open_items(self):
        self.assertEqual(RECORD.operational_status, "E2 PASS 아님 / 판정 미실시")
        self.assertEqual(len(RECORD.unverified), 8)
        self.assertEqual(len(RECORD.open_items), 8)
        self.assertIn("수행자와 수행 시점의 기록 형식", RECORD.open_items)

    def test_record_file_reference(self):
        self.assertEqual(RECORD.record_file_path, RECORD_FILE_PATH)
        self.assertEqual(RECORD.record_file_sha256,
                         "2d1bc57d3ce3d18c76cefbdcc8932ed1478f80794cda43fb9625a3bbd253eb2c")
        self.assertEqual(RECORD.record_file_sha256, RECORD_FILE_SHA256)

    def test_record_file_on_disk_matches_reference(self):
        path = REPO_ROOT / RECORD_FILE_PATH
        if not path.is_file():
            self.skipTest("record file not present in this checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), RECORD_FILE_SHA256)


class TestInvariants(unittest.TestCase):
    def test_no_float_anywhere(self):
        self.assertFalse(any(isinstance(v, float) for v in _iter_values(RECORD)))

    def test_record_is_frozen(self):
        with self.assertRaises(dataclasses.FrozenInstanceError):
            RECORD.operational_status = "PASS"  # type: ignore[misc]

    def test_operational_status_rejects_e2_verdicts_and_hold(self):
        for bad in ("PASS", "FAIL", "INDETERMINATE", "NOT_RUN", "HOLD", "E2 PASS", ""):
            with self.subTest(bad=bad), self.assertRaises(RecordInvariantError):
                dataclasses.replace(RECORD, operational_status=bad)

    def test_rate_rejects_float_bool_and_mismatch(self):
        rate = RECORD.rate_metadata.rate
        for changes in ({"numerator": 475.0}, {"denominator": 10000.0},
                        {"numerator": True}, {"decimal_text": "0.475"},
                        {"decimal_text": "abc"}, {"decimal_text": "NaN"},
                        {"evidence_class": "DERIVED"}, {"denominator": 0}):
            with self.subTest(changes=changes), self.assertRaises(RecordInvariantError):
                dataclasses.replace(rate, **changes)

    def test_rate_accepts_equivalent_decimal_string(self):
        rate = dataclasses.replace(RECORD.rate_metadata.rate, decimal_text="0.04750")
        self.assertEqual(rate.as_fraction(), Fraction(475, 10000))

    def test_period_rejects_bad_bounds(self):
        p = RECORD.rate_metadata.period
        for changes in ({"end_exclusive": date(2026, 1, 1)},
                        {"start": datetime(2026, 1, 1)},
                        {"start": "2026-01-01"}):
            with self.subTest(changes=changes), self.assertRaises(RecordInvariantError):
                dataclasses.replace(p, **changes)

    def test_base_version_must_not_be_marked_gazette_compared(self):
        vr = dataclasses.replace(RECORD.verification,
                                 base_version_directly_compared_with_gazette=True)
        with self.assertRaises(RecordInvariantError):
            dataclasses.replace(RECORD, verification=vr)

    def test_gazette_comparison_must_target_270511(self):
        vr = RECORD.verification
        wrong = dataclasses.replace(vr.gazette_comparisons[0], right="MST 280269")
        vr2 = dataclasses.replace(vr, gazette_comparisons=(wrong,) + vr.gazette_comparisons[1:])
        with self.assertRaises(RecordInvariantError):
            dataclasses.replace(RECORD, verification=vr2)

    def test_comparison_rejects_non_match_and_bad_hash(self):
        c = RECORD.verification.gazette_comparisons[0]
        for changes in ({"result": "PASS"}, {"sha256": c.sha256.upper()},
                        {"sha256_is_prefix": True}, {"normalization": "R1-연결"}):
            with self.subTest(changes=changes), self.assertRaises(RecordInvariantError):
                dataclasses.replace(c, **changes)

    def test_record_file_sha_must_be_full_lowercase_hex(self):
        for bad in (RECORD_FILE_SHA256[:16], RECORD_FILE_SHA256.upper()):
            with self.subTest(bad=bad), self.assertRaises(RecordInvariantError):
                dataclasses.replace(RECORD, record_file_sha256=bad)


class TestRecords2027To2032(unittest.TestCase):
    EXPECTED = {
        2027: (2, 500, "0.05", "5e8ddff446165961"),
        2028: (3, 525, "0.0525", "350597ba233e21f2"),
        2029: (4, 550, "0.055", "5ce7f5336685cee0"),
        2030: (5, 575, "0.0575", "da14434ac00bbfc2"),
        2031: (6, 600, "0.06", "29c456eedccff504"),
        2032: (7, 625, "0.0625", "bb6fec6d513cad24"),
    }

    def test_values_per_year(self):
        self.assertEqual(len(YEARLY), 6)
        for r in YEARLY:
            year = r.rate_metadata.period.start.year
            item, num, dec, sha16 = self.EXPECTED[year]
            with self.subTest(year=year):
                md = r.rate_metadata
                self.assertEqual(md.legal_basis.primary_citation,
                                 f"국민연금법 부칙 <법률 제20903호> 제4조 제1항 제{item}호")
                self.assertEqual(md.legal_basis.primary_text, f"{year}년은 1만분의 {num}")
                self.assertEqual((md.rate.numerator, md.rate.denominator, md.rate.decimal_text),
                                 (num, 10000, dec))
                self.assertEqual(md.rate.as_fraction(), Fraction(num, 10000))
                self.assertEqual(md.period.original_text, f"{year}년은")
                self.assertEqual((md.period.start, md.period.end_exclusive),
                                 (date(year, 1, 1), date(year + 1, 1, 1)))
                self.assertEqual(md.subject, RECORD.rate_metadata.subject)
                self.assertEqual(md.versions, RECORD.rate_metadata.versions)
                item_cmp = r.verification.gazette_comparisons[-1]
                self.assertEqual((item_cmp.sha256, item_cmp.sha256_is_prefix), (sha16, True))
                self.assertIn("호 단위 직접 대조 아님", item_cmp.method)
                self.assertIs(r.verification.gazette_comparisons[0],
                              RECORD.verification.gazette_comparisons[0])
                self.assertEqual(r.operational_status, OPERATIONAL_STATUS)
                self.assertEqual(r.record_id, f"{RECORD_ID_2027_2032}/{year}")
                self.assertEqual(r.record_file_path, RECORD_FILE_PATH_2027_2032)
                self.assertEqual(r.record_file_sha256, RECORD_FILE_SHA256_2027_2032)
                self.assertIn("호 단위 관보 직접 대조 미실시(제4조 전체 일치로부터 도출)",
                              r.unverified)
                self.assertIn("2027년 이후 적용 기준 판본 결정", r.open_items)
                self.assertFalse(any(isinstance(v, float) for v in _iter_values(r)))

    def test_2026_record_unchanged(self):
        self.assertEqual(RECORD.record_id, RECORD_ID)
        self.assertEqual(RECORD.record_file_sha256, RECORD_FILE_SHA256)
        self.assertNotIn("2027년 이후 적용 기준 판본 결정", RECORD.open_items)

    def test_record_file_2027_2032_on_disk_matches_reference(self):
        path = REPO_ROOT / RECORD_FILE_PATH_2027_2032
        if not path.is_file():
            self.skipTest("record file not present in this checkout")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         RECORD_FILE_SHA256_2027_2032)

    def test_record_path_must_be_project_record_markdown(self):
        for bad in ("RECORD.md", "engines/rates/np/records/x.txt", ""):
            with self.subTest(bad=bad), self.assertRaises(RecordInvariantError):
                dataclasses.replace(RECORD, record_file_path=bad)


class TestNoE2Linkage(unittest.TestCase):
    def test_module_does_not_import_e2_or_do_io(self):
        tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(("." * node.level) + (node.module or ""))
        self.assertFalse(any("e2" in name.split(".") for name in imported), imported)
        self.assertFalse(any(name.startswith(".") for name in imported), imported)
        self.assertTrue(imported <= {"re", "dataclasses", "datetime", "decimal",
                                     "fractions", "typing"}, imported)
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        self.assertNotIn("open", names)


if __name__ == "__main__":
    unittest.main()
