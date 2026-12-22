# -*- coding: utf-8 -*-
"""CQ-17-08 four-insurances 운영 JS·생성기·문서 정합 테스트.

2026-12-19 기준 공식 기준:
- 국민연금 근로자 4.75%, 기준소득월액 410,000~6,590,000원(2026-07~2027-06)
- 건강보험 근로자 3.595%, 직장 보수월액보험료 월 상한 9,183,480원·하한 20,160원
  (노사 합계, 근로자 절반 4,591,740원·10,080원, 고시 제2025-222호)
- 장기요양 건강보험료의 13.14%, 2026년 11월분부터 비율 소수점 다섯째 자리 반올림
- 고용보험 0.9%
- 산재 사업주 전액 부담(보험료징수법 제13조제5항)
"""
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import DEPLOYED_RATE_DATE, deployed_in

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()
    yield
    invalidate()


def _build_and_run(asof, salary):
    import os
    from modules.registry_loader import load_registry, invalidate
    from modules.app_generator import generate_js
    from modules import review_center as RC
    # generate_js는 _registry()를 읽으므로 환경 기준일도 함께 바꾼다(테스트 종료 시 monkeypatch가 복원).
    os.environ["CALCMATE_RATE_AS_OF"] = asof
    invalidate()
    reg = load_registry(as_of=asof)
    js = generate_js(reg["four-insurances"], {})
    status, out = RC._node_compute(js, {"monthly_salary": salary})
    assert status == "ok", out
    return js, out


def test_operating_js_matches_generated(monkeypatch):
    from modules.registry_loader import invalidate, load_registry
    from modules.app_generator import generate_js
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", DEPLOYED_RATE_DATE)
    invalidate()
    generated = generate_js(load_registry()["four-insurances"], {})
    operating = (SITE / "four-insurances" / "script.js").read_text(encoding="utf-8")
    assert generated == operating
    assert "0.139" not in operating
    if deployed_in(2026):                    # 2027년 빌드는 인상안을 안내 문구로만 알린다
        assert "13.90%" not in operating


@pytest.mark.parametrize("asof,expect_pending", [
    ("2026-12-18", False),
    ("2026-12-31", False),
    ("2027-01-01", True),
])
def test_ltc_pending_notice_from_2027_only(asof, expect_pending):
    js, out = _build_and_run(asof, 3_000_000)
    assert "0.139" not in js
    # 계산값은 현행 요율(국민연금 2027년 5.0%, 장기요양 13.14%) 유지
    assert out["health_insurance"] == 107_850
    assert out["long_term_care"] == 14_170
    assert out["employment_insurance"] == 27_000
    pending = [n for n in out["notices"] if "장기요양보험료율 인상안" in n]
    if expect_pending:
        assert out["national_pension"] == 150_000
        assert len(pending) == 1
        assert "13.90%" in pending[0] and "현행 13.14%" in pending[0]
        assert "시행령" in pending[0]
        assert any("2027년 기준 요율" in n for n in out["notices"])
    else:
        assert out["national_pension"] == 142_500
        assert not pending


def test_index_html_official_basis_and_caps():
    html = (SITE / "four-insurances" / "index.html").read_text(encoding="utf-8")
    assert "상한은 없습니다" not in html
    assert "산업재해보상보험법 제13조" not in html
    assert "보험료징수 등에 관한 법률 제13조제5항" in html
    assert "9,183,480원" in html and "20,160원" in html
    assert "4,591,740원" in html and "10,080원" in html
    assert "2026년 11월분부터" in html and "부칙 제3조" in html
    assert "보건복지부고시 제2025-222호" in html
    if deployed_in(2026):                    # 2027년 문구는 AP-7.2 교체안을 따른다
        assert "2026년 7월~2027년 6월" in html
        assert "400,000원" in html and "6,370,000원" in html
        assert "13.90%" in html and "시행령 개정·공포 전" in html


def test_registry_and_legal_master_2026_values():
    from modules.registry_loader import load_registry
    reg = load_registry(as_of="2026-12-19")
    calc = reg["four-insurances"]
    ir = calc["insurance_rates"]
    assert ir["np_rate"] == 0.0475 and ir["np_min"] == 410_000 and ir["np_max"] == 6_590_000
    assert ir["hi_rate"] == 0.03595 and ir["ltc_rate"] == 0.1314 and ir["ei_rate"] == 0.009
    assert ir["hi_min_premium"] == 20_160 and ir["hi_max_premium"] == 9_183_480
    assert "제2025-222호" in ir["hi_premium_source"]
    assert "2027" in ir["hi_premium_recheck"]
    related = " ".join(calc.get("related_articles") or [])
    assert "국민연금법 제88조" in related
    assert "국민건강보험법 제69조" in related
    assert "노인장기요양보험법 제9조" in related
    assert "보험료징수 등에 관한 법률 제13조" in related
    master = (ROOT / "docs" / "legal_master" / "insurance.yaml").read_text(encoding="utf-8")
    assert "2024년 기준" not in master
    assert "4.75%" in master and "3.595%" in master and "13.14%" in master
    assert "2026년 7월~2027년 6월" in master
    assert "9,183,480원" in master and "20,160원" in master
    assert "제13조제5항" in master


def test_statutory_reference_applies_health_caps():
    from modules import statutory_reference as SR
    low = SR.four_insurances(200_000, 2026)
    assert (low["national_pension"], low["health_insurance"], low["long_term_care"],
            low["employment_insurance"], low["total"]) == (19_470, 10_080, 1_320, 1_800, 32_670)
    high = SR.four_insurances(200_000_000, 2026)
    assert high["health_insurance"] == 4_591_740
    assert high["long_term_care"] == 603_350
    assert high["total"] == 313_020 + 4_591_740 + 603_350 + 1_800_000
    # legal_rounding=False(연말정산 기준) 경로는 기존 산식 유지
    plain = SR.four_insurances(200_000, 2026, legal_rounding=False)
    assert plain["health_insurance"] == pytest.approx(7_190.0)
