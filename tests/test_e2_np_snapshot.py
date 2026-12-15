"""Tests for the 국민연금 premium supply snapshot and its export.

Scope: 2026-12-13 approved supply design — per billing month values, legal
basis and record references; deterministic, self-verifying, fail-closed.
"""

import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from engines.rates.np.e2_np_contribution_calc import IncomeLimitNotFoundError, calc_np_employee_contribution
from engines.rates.np.e2_np_manual_gazette_record import OPERATIONAL_STATUS
from engines.rates.np.e2_np_rate_lookup import RateNotFoundError
from engines.rates.np.e2_np_snapshot import SNAPSHOT_SCHEMA, build_np_snapshot, snapshot_json, verify_snapshot
from engines.rates.np.e2_np_snapshot_export import main, write_np_snapshot


def _compute_from_snapshot(snap, income):
    """What a consumer does with the snapshot (integer arithmetic only)."""
    lim, rate = snap["income_limits"], snap["rate"]
    std = min(max(income // 1000 * 1000, lim["lower_won"]), lim["upper_won"])
    share = std * rate["numerator"] // (rate["denominator"] * 10) * 10
    return std, share, share, share + share


def _walk(obj):
    yield obj
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


class TestSnapshotValues(unittest.TestCase):
    def test_2026_06_and_2026_07(self):
        a = build_np_snapshot(2026, 6)
        self.assertEqual(a["schema"], SNAPSHOT_SCHEMA)
        self.assertEqual(a["billing_month"], "2026-06")
        self.assertEqual((a["rate"]["numerator"], a["rate"]["denominator"], a["rate"]["decimal_text"]),
                         (475, 10000, "0.0475"))
        self.assertEqual((a["income_limits"]["lower_won"], a["income_limits"]["upper_won"]),
                         (400_000, 6_370_000))
        self.assertEqual(a["income_limits"]["notice"], "보건복지부고시 제2025-24호")
        b = build_np_snapshot(2026, 7)
        self.assertEqual((b["income_limits"]["lower_won"], b["income_limits"]["upper_won"]),
                         (410_000, 6_590_000))
        self.assertEqual(b["income_limits"]["notice"], "보건복지부고시 제2026-31호")

    def test_2027_rate(self):
        s = build_np_snapshot(2027, 1)
        self.assertEqual((s["rate"]["numerator"], s["rate"]["decimal_text"]), (500, "0.05"))
        self.assertEqual(s["rate"]["legal_basis"],
                         "국민연금법 부칙 <법률 제20903호> 제4조 제1항 제2호")
        self.assertTrue(s["records"][0]["record_id"].endswith("/2027"))

    def test_legal_basis_and_status(self):
        s = build_np_snapshot(2026, 7)
        self.assertEqual(s["rate"]["legal_basis"],
                         "국민연금법 부칙 <법률 제20903호> 제4조 제1항 제1호")
        self.assertIn("시행령 제5조", s["income_limits"]["legal_basis"])
        self.assertIn("제117조", s["rounding_legal_basis"])
        self.assertEqual(s["operational_status"], OPERATIONAL_STATUS)
        self.assertEqual(len(s["records"]), 4)
        for rec in s["records"]:
            self.assertRegex(rec["sha256"], r"^[0-9a-f]{64}$")
            self.assertTrue(rec["path"].startswith("engines/rates/np/records/"))

    def test_no_float(self):
        s = build_np_snapshot(2026, 7)
        self.assertFalse(any(isinstance(v, float) for v in _walk(s)))

    def test_consumer_math_matches_engine(self):
        incomes = (0, 300_000, 399_999, 410_000, 1_060_000, 3_000_000,
                   3_333_999, 6_370_999, 10_000_000)
        months = ((2026, 1), (2026, 6), (2026, 7), (2026, 12), (2027, 1), (2027, 6))
        for y, m in months:
            snap = build_np_snapshot(y, m)
            for income in incomes:
                with self.subTest(month=(y, m), income=income):
                    r = calc_np_employee_contribution(income, y, m)
                    self.assertEqual(_compute_from_snapshot(snap, income),
                                     (r.standard_monthly_income, r.contribution_won,
                                      r.employer_share_won, r.total_premium_won))

    def test_outside_coverage_raises(self):
        with self.assertRaises(RateNotFoundError):
            build_np_snapshot(2025, 12)
        with self.assertRaises(IncomeLimitNotFoundError):
            build_np_snapshot(2027, 7)


class TestSnapshotIntegrity(unittest.TestCase):
    def test_deterministic_and_verifiable(self):
        a, b = build_np_snapshot(2026, 7), build_np_snapshot(2026, 7)
        self.assertEqual(snapshot_json(a), snapshot_json(b))
        self.assertTrue(verify_snapshot(a))
        self.assertTrue(verify_snapshot(json.loads(snapshot_json(a))))

    def test_tampering_detected(self):
        s = json.loads(snapshot_json(build_np_snapshot(2026, 7)))
        s["income_limits"]["upper_won"] = 6_170_000
        self.assertFalse(verify_snapshot(s))
        self.assertFalse(verify_snapshot({}))


class TestExport(unittest.TestCase):
    def test_write_and_read_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "np.json")
            digest = write_np_snapshot(2026, 7, path)
            with open(path, encoding="utf-8") as f:
                text = f.read()
            self.assertTrue(text.endswith("\n"))
            data = json.loads(text)
            self.assertTrue(verify_snapshot(data))
            self.assertEqual(data["snapshot_sha256"], digest)
            self.assertEqual(os.listdir(d), ["np.json"])

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "np.json")
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main(["2026-07", path]), 0)
                self.assertEqual(main(["2027-07", os.path.join(d, "x.json")]), 1)
                self.assertEqual(main(["2026-7", path]), 2)
                self.assertEqual(main([]), 2)
            self.assertEqual(sorted(os.listdir(d)), ["np.json"])


if __name__ == "__main__":
    unittest.main()
