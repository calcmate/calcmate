# -*- coding: utf-8 -*-
"""tests/test_freelancer_tax_compute.py — 프리랜서 3.3% 원천징수 회귀 테스트 (CQ-17-05).

공식 기준:
- 소득세 = 지급액 × 3% (소득세법 제129조 제1항 제3호)
- 지방소득세 = 소득세 × 10% (지방세법 제103조의13)
- 각 세액은 10원 미만 절사 (국고금 관리법 제47조)
- 인적용역 사업소득 한정, 2027년 인하안(2.2%)은 공포 전이라 계산 미반영
"""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()


def _run_operating(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("freelancer-tax-3p3", cases)
    assert meta.get("ok") is True, meta
    return results


@pytest.mark.parametrize("gross,expected_withholding,expected_net", [
    (1, 0, 1),                 # 소득세 0.03원 → 10원 미만 절사 0원
    (333, 0, 333),             # 소득세 9.99원 → 0원
    (334, 10, 324),            # 소득세 10.02원 → 10원, 지방소득세 1원 → 0원
    (999, 20, 979),            # 소득세 29.97원 → 20원
    (1050, 30, 1020),          # 소득세 31.5원 → 30원
    (1004, 30, 974),
    (500000, 16500, 483500),
    (100150, 3300, 96850),     # 3,004.5원 → 3,000원 + 300원
    (100500, 3310, 97190),     # 3,015원 → 3,010원 + 300원 (반올림 3,317원과 다름)
    (1000000, 33000, 967000),
    (1234567, 40730, 1193837), # 37,037.01 → 37,030원 + 3,700원 (반올림 40,741원과 다름)
    (3000000, 99000, 2901000),
    (10000000, 330000, 9670000),
])
def test_withholding_and_net_on_operating_js(gross, expected_withholding, expected_net):
    out = _run_operating([{"gross_income": gross}])[0]
    assert out["withholding_tax"] == expected_withholding
    assert out["net_income"] == expected_net


def test_decimal_gross_income_keeps_decimal_net():
    out = _run_operating([{"gross_income": 1000000.5}])[0]
    assert out["withholding_tax"] == 33000
    assert out["net_income"] == 967000.5


@pytest.mark.parametrize("gross", [0, -1, -1000])
def test_invalid_inputs_return_none(gross):
    out = _run_operating([{"gross_income": gross}])[0]
    assert out is None


def test_notices_and_formula_cover_scope_rounding_and_2027_change():
    out = _run_operating([{"gross_income": 1000000}])[0]
    notices = out["notices"]
    assert any("최종 세액이 아닙니다" in n and "제127조" in n for n in notices)
    assert any("인적용역 사업소득" in n and "근로소득" in n and "8.8%" in n for n in notices)
    assert any("1,000원 미만" in n for n in notices)
    assert any("10원 미만" in n and "제47조" in n for n in notices)
    assert any("2027-01-01" in n and "2.2%" in n and "공포" in n for n in notices)
    assert "소득세" in out["_formula"] and "지방소득세" in out["_formula"]


def test_registry_withholding_rules_and_announced_not_applied():
    from modules.registry_loader import load_registry
    reg = load_registry()["freelancer-tax-3p3"]
    wr = reg["withholding_rules"]
    assert wr["scope"] == "인적용역 사업소득"
    assert wr["income_tax_rate"] == 0.03
    assert wr["local_tax_rate_of_income_tax"] == 0.10
    assert wr["rounding_unit"] == 10
    ann = {a["key"]: a for a in reg["announced_not_applied"]}
    item = ann["withholding_rules.income_tax_rate"]
    assert item["announced_value"] == 0.02
    assert item["announced_effective_from"] == "2027-01-01"
    assert item["status"] == "ANNOUNCED_NOT_APPLIED"


def test_2027_announced_rate_is_not_applied_to_calculation(monkeypatch):
    from modules.app_generator import generate_js
    from modules.registry_loader import load_registry, invalidate
    from modules import review_center as RC
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-06-01")
    invalidate()
    js = generate_js(load_registry(as_of="2027-06-01")["freelancer-tax-3p3"], {})
    status, out = RC._node_compute(js, {"gross_income": 1000000})
    assert status == "ok", out
    # 공포 전 인하안은 계산에 반영하지 않는다.
    assert out["withholding_tax"] == 33000
    assert any("2027-01-01" in n and "예고" in n for n in out["notices"])
