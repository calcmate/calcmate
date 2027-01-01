# -*- coding: utf-8 -*-
"""tests/test_freelancer_tax_compute.py — 프리랜서 3.3% 원천징수 회귀 테스트 (CQ-17-05).

공식 기준:
- 소득세 = 지급액 × 지급일·소득 유형별 세율 (소득세법 제129조 제1항 제3호)
- 지방소득세 = 소득세 × 10% (지방세법 제103조의13)
- 각 세액은 10원 미만 절사 (국고금 관리법 제47조)
- 2027-01-01 이후 지급분 일반 인적용역 2% (법률 제22151호, 2026-12-22 공포, 부칙 제16조)

운영 JS 테스트(_run_operating)는 2026년 빌드(배포본이 2026년이면 배포본)를, 나머지는 새로 생성한 JS를 본다.
"""
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import use_build

ROOT = Path(__file__).resolve().parent.parent
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch, tmp_path):
    use_build(monkeypatch, tmp_path, "2026-12-18")   # 이 파일의 기대값은 2026년 기준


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
    assert any("2027-01-01" in n and "2.2%" in n and ("공포" in n or "제22151호" in n) for n in notices)
    assert "소득세" in out["_formula"] and "지방소득세" in out["_formula"]


# ── AP-7.2: 지급일·소득 유형별 세율 ──────────────────────────────────────────
def _generated(monkeypatch, as_of, **inputs):
    from modules import review_center as RC
    from modules.app_generator import generate_js
    from modules.registry_loader import invalidate, load_registry
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    invalidate()
    js = generate_js(load_registry()["freelancer-tax-3p3"], {})
    status, out = RC._node_compute(js, inputs)
    assert status == "ok", out
    return out


def test_registry_withholding_periods():
    from modules.registry_loader import load_registry
    reg = load_registry()["freelancer-tax-3p3"]
    assert reg["withholding_rules"] == {
        "scope": "인적용역 사업소득", "local_tax_rate_of_income_tax": 0.10, "rounding_unit": 10}
    p26, p27 = reg["withholding_periods"]
    assert (p26["payment_from"], p27["payment_from"]) == ("2026-01-01", "2027-01-01")
    assert p26["rates"] == {1: 0.03, 2: 0.03, 3: 0.03, 4: 0.03, 5: 0.03, 6: 0.20}
    assert p27["rates"] == {1: 0.02, 2: 0.03, 3: 0.03, 4: 0.03, 5: 0.03, 6: 0.20}
    assert "제22151호" in p27["source"] and "부칙 제16조" in p27["source"]
    assert "announced_not_applied" not in reg      # 공포되어 더는 '예고'가 아니다
    # 화면 선택지와 세율표의 소득 유형이 같아야 한다.
    opts = reg["extra_inputs"]["income_type"]["type"].split(":", 1)[1].split(",")
    assert [int(o.split("=", 1)[0]) for o in opts] == sorted(p27["rates"])


@pytest.mark.parametrize("as_of,withholding", [
    ("2026-12-31", 33000), ("2027-01-01", 22000), ("2027-06-01", 22000)])
def test_blank_payment_date_uses_build_date_rate(monkeypatch, as_of, withholding):
    # 화면은 빈 날짜를 ""로, 입력칸이 없으면 값 없이 넘긴다.
    for extra in ({}, {"income_type": 1, "payment_date": ""}, {"income_type": 0}):
        out = _generated(monkeypatch, as_of, gross_income=1000000, **extra)
        assert (out["withholding_tax"], out["net_income"]) == (withholding, 1000000 - withholding)


@pytest.mark.parametrize("as_of", ["2026-12-31", "2027-01-01"])
@pytest.mark.parametrize("payment_date,income_type,withholding", [
    ("2026-12-31", 1, 33000), ("2027-01-01", 1, 22000),
    ("2027-01-01", 2, 33000), ("2027-01-01", 3, 33000), ("2027-01-01", 4, 33000), ("2027-01-01", 5, 33000),
    ("2026-12-31", 6, 220000), ("2027-01-01", 6, 220000)])
def test_payment_date_decides_rate_regardless_of_build_date(monkeypatch, as_of, payment_date, income_type, withholding):
    out = _generated(monkeypatch, as_of, gross_income=1000000, income_type=income_type, payment_date=payment_date)
    assert out["withholding_tax"] == withholding


@pytest.mark.parametrize("extra", [
    {"payment_date": "2025-12-31"}, {"payment_date": "2027/01/01"}, {"income_type": 7}, {"income_type": 1.5}])
def test_invalid_date_or_type_returns_none(monkeypatch, extra):
    assert _generated(monkeypatch, "2027-01-01", gross_income=1000000, **extra) is None


def test_notices_and_formula_follow_applied_rate(monkeypatch):
    out = _generated(monkeypatch, "2026-12-31", gross_income=1000000)
    text = " ".join(out["notices"])
    assert "소득세(3%)" in text and "2027-01-01 이후 지급분" in text and "2.2%" in text and "제22151호" in text
    assert "공포 전" not in text and "예고" not in text
    out = _generated(monkeypatch, "2027-01-01", gross_income=1000000)
    text = " ".join(out["notices"])
    assert "소득세(2%)" in text and "2027-01-01 이후 지급분 기준(지급일 미입력 시 최신 기준)" in text
    assert "(2%·10원 미만 절사)" in out["_formula"] and "3%" not in out["_formula"]


def test_generated_page_has_new_inputs():
    from modules.app_generator import generate_html
    from modules.registry_loader import load_registry
    html = generate_html({**load_registry()["freelancer-tax-3p3"], "input_schema": '{"gross_income": "number"}',
                          "output_schema": '{"withholding_tax": "number", "net_income": "number", "income_tax": "number", '
                                           '"local_income_tax": "number"}'}, {})
    assert '<select class="sm-input" id="in_income_type"' in html and html.count("<option value=") >= 6
    assert '<input class="sm-input" type="date" id="in_payment_date"' in html


@pytest.mark.parametrize("periods", [None, [], [{"payment_from": "2027-01-01", "rates": {1: 0.02}}],
                                     [{"payment_from": "2026-01-01", "rates": {2: 0.03}}]])
def test_missing_or_unusable_periods_fail_closed(periods):
    from modules.app_generator import _fr_periods
    with pytest.raises(ValueError):
        _fr_periods({"withholding_periods": periods})      # 기준일 2026-12-18(_fixed_asof)
