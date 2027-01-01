# -*- coding: utf-8 -*-
"""T1-A actual JS QA tests for five code-based calculators.

These tests execute the real JavaScript produced by
modules.app_generator._compute_js() through Node.js. They do not use the DB
formula path, so they guard the slug-specific calculation branches.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules import app_generator as AG
from modules import review_center as RC


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    """이 파일의 기대값은 2026년 기준이다. 전역으로 고정하면 함께 도는 다른 검사의 날짜까지 바뀐다."""
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-31")


NODE_AVAILABLE = subprocess.run(
    ["node", "--version"], capture_output=True
).returncode == 0

pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


def _run(slug: str, inputs: dict):
    js = AG._compute_js({"slug": slug})
    status, result = RC._node_compute(js, inputs)
    if status == "no_node":
        pytest.skip("Node.js not available")
    assert status == "ok", f"{slug}: JS execution failed: {result!r}"
    return result


# ── unemployment-benefit ──────────────────────────────────────────────────────

def test_unemployment_benefit_invalid_inputs_return_none():
    assert _run("unemployment-benefit", {"avg_daily_wage": 0, "age": 40, "employment_months": 24}) is None
    assert _run("unemployment-benefit", {"avg_daily_wage": 100000, "age": 0, "employment_months": 24}) is None
    assert _run("unemployment-benefit", {"avg_daily_wage": 100000, "age": 40, "employment_months": 0}) is None


def test_unemployment_benefit_under_six_months_is_ineligible():
    out = _run("unemployment-benefit", {"avg_daily_wage": 100000, "age": 40, "employment_months": 3})
    assert out["daily_benefit"] == 0
    assert out["benefit_days"] == 0
    assert out["total_benefit"] == 0


def test_unemployment_benefit_normal_case():
    out = _run("unemployment-benefit", {"avg_daily_wage": 100000, "age": 40, "employment_months": 24})
    assert out["daily_benefit"] == 66048
    assert out["benefit_days"] == 150
    assert out["total_benefit"] == 9907200


def test_unemployment_benefit_upper_clamp_case():
    out = _run("unemployment-benefit", {"avg_daily_wage": 200000, "age": 55, "employment_months": 72})
    assert out["daily_benefit"] == 68100
    assert out["benefit_days"] == 240
    assert out["total_benefit"] == 16344000


# ── real-estate-brokerage-fee ─────────────────────────────────────────────────

def test_real_estate_brokerage_fee_invalid_inputs_return_none():
    assert _run("real-estate-brokerage-fee", {"deal_type": 1, "deal_amount": 0}) is None
    assert _run("real-estate-brokerage-fee", {"deal_type": 3, "deal_amount": 100000000}) is None


def test_real_estate_brokerage_fee_sale_case():
    out = _run("real-estate-brokerage-fee", {"deal_type": 1, "deal_amount": 100000000})
    assert out["brokerage_fee"] == 500000


def test_real_estate_brokerage_fee_lease_case():
    out = _run("real-estate-brokerage-fee", {"deal_type": 2, "deal_amount": 50000000})
    assert out["brokerage_fee"] == 200000


# ── annual-leave-allowance ────────────────────────────────────────────────────

def test_annual_leave_allowance_invalid_inputs_return_none():
    assert _run("annual-leave-allowance", {"daily_wage": 0, "unused_days": 5}) is None
    assert _run("annual-leave-allowance", {"daily_wage": 80000, "unused_days": 0}) is None


def test_annual_leave_allowance_basic_case():
    out = _run("annual-leave-allowance", {"daily_wage": 80000, "unused_days": 5})
    assert out["annual_leave_allowance"] == 400000
    assert any("제61조" in n for n in out["notices"])


def test_annual_leave_allowance_twenty_six_days_is_statutory():
    """AP-9.1: 첫해 11일 + 1년을 마친 다음 날 15일. 법정 한도를 넘었다고 알리지 않는다."""
    out = _run("annual-leave-allowance", {"daily_wage": 80000, "unused_days": 26})
    assert out["annual_leave_allowance"] == 80000 * 26
    assert not any("초과" in n for n in out["notices"]) and out["_many_case"] == 0


# ── annual-leave-remaining ────────────────────────────────────────────────────

def _leave(start, **more):
    return _run("annual-leave-remaining", {"start_date": start, "as_of": "2027-01-01", **more})


def test_annual_leave_remaining_invalid_inputs_return_none():
    assert _leave("2027-01-02") is None
    assert _leave("2026-01-01", used_days=-1) is None


def test_annual_leave_remaining_boundary_values():
    for start, total in (("2027-01-01", 0), ("2026-02-01", 11), ("2026-01-01", 15), ("2006-01-01", 25)):
        assert _leave(start)["total_days"] == total
    assert _leave("2025-01-01", used_days=5)["remaining_days"] == 10
    over = _leave("2026-01-01", used_days=20)
    assert over["remaining_days"] == -5 and over["_over_case"] == 1


# ── freelancer-tax-3p3 ────────────────────────────────────────────────────────

def test_freelancer_tax_invalid_input_returns_none():
    assert _run("freelancer-tax-3p3", {"gross_income": 0}) is None


def test_freelancer_tax_basic_case():
    out = _run("freelancer-tax-3p3", {"gross_income": 1000000})
    assert out["withholding_tax"] == 33000
    assert out["net_income"] == 967000