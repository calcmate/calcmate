# -*- coding: utf-8 -*-
"""연말정산 Python mirror vs Node runner parity 검증 (D1-C).

- 기존 테스트 케이스, 1원 경계 케이스, 반올림 경계 케이스 포함.
- Node 실패 시 fallback 없이 명시적 오류.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest

from modules.income_tax_calculator import (
    compute_year_end_settlement,
    compute_year_end_settlement_node,
)

pytestmark = pytest.mark.skipif(
    __import__("shutil").which("node") is None,
    reason="node 미설치",
)


def _assert_parity(total_salary, family_count, paid_tax):
    py = compute_year_end_settlement(total_salary, family_count, paid_tax)
    js, meta = compute_year_end_settlement_node(total_salary, family_count, paid_tax)
    assert meta.get("ok") is True, meta.get("error")
    assert js is not None
    assert py["estimated_refund"] == js["estimated_refund"], (total_salary, py["estimated_refund"], js["estimated_refund"])


# 기존 테스트 케이스
EXISTING_CASES = [
    (40_000_000, 2, 2_500_000),
    (70_000_000, 1, 2_000_000),
    (50_000_000, 1, 0),
    (500_000_000, 1, 0),
    (50_000_000, 1, 2_000_000),
    (60_000_000, 3, 3_000_000),
]


@pytest.mark.parametrize("ts,fc,pt", EXISTING_CASES)
def test_parity_existing_cases(ts, fc, pt):
    _assert_parity(ts, fc, pt)


# 1원 경계 케이스 (Math.round vs int 절삭 차이 발생 지점)
def test_parity_one_won_boundary_case():
    # 총급여 7000만, 1인, 기납부 200만 → JS/Python 모두 -3,347,174(AP-9.1: 과세표준 1원 미만 버림)
    _assert_parity(70_000_000, 1, 2_000_000)
    py = compute_year_end_settlement(70_000_000, 1, 2_000_000)
    assert py["estimated_refund"] == -3_347_174
    assert py["gross_tax"] == 6_007_174


# 반올림 경계 케이스 (지방소득세 10% 반올림)
@pytest.mark.parametrize("ts,fc,pt", [
    (60_000_000, 3, 3_000_000),
    (30_000_000, 1, 500_000),
    (80_000_000, 2, 5_000_000),
])
def test_parity_rounding_boundaries(ts, fc, pt):
    py = compute_year_end_settlement(ts, fc, pt)
    js, meta = compute_year_end_settlement_node(ts, fc, pt)
    assert meta.get("ok") is True
    assert py["estimated_refund"] == js["estimated_refund"]


OPTIONAL = [
    (20_000_000, 1, 300_000, {}),
    (40_000_000, 3, 1_200_000, {"child_count": 1}),
    (55_000_001, 1, 3_500_000, {"pension_saving": 7_000_000, "irp": 4_000_000}),
    (65_000_000, 4, 4_500_000, {"child_count": 3, "birth_order": 3, "card_deduction": 2_000_000, "other_credit": 800_000}),
    (200_000_000, 2, 0, {"birth_order": 1}),
]


@pytest.mark.parametrize("ts,fc,pt,extra", OPTIONAL)
def test_parity_optional_inputs(ts, fc, pt, extra):
    py = compute_year_end_settlement(ts, fc, pt, **extra)
    js, meta = compute_year_end_settlement_node(ts, fc, pt, **extra)
    assert meta.get("ok") is True, meta.get("error")
    assert (py["determined_tax"], py["estimated_refund"]) == (js["determined_tax"], js["estimated_refund"])


def test_family_count_is_required():
    assert compute_year_end_settlement(40_000_000, 0, 0) is None
    js, _ = compute_year_end_settlement_node(40_000_000, 0, 0)
    assert js is None


def test_node_failure_no_fallback(monkeypatch):
    import modules.js_node_runner as r
    def fake(slug, inputs_list, timeout=30):
        return [None] * len(inputs_list), {"ok": False, "process_calls": 0, "elapsed_ms": 0.0, "error": "boom"}
    monkeypatch.setattr(r, "run_calculator", fake)
    # re-import binding inside module
    import modules.income_tax_calculator as m
    monkeypatch.setattr(m, "run_calculator", fake, raising=False)
    res, meta = compute_year_end_settlement_node(70_000_000, 1, 2_000_000)
    assert res is None
    assert meta.get("ok") is False
    assert "boom" in (meta.get("error") or "")
    # Python mirror still available as comparison reference
    assert compute_year_end_settlement(70_000_000, 1, 2_000_000)["estimated_refund"] == -3_347_174