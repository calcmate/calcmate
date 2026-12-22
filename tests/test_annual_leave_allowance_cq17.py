# -*- coding: utf-8 -*-
"""CQ-17-02: annual-leave-allowance 공식 기준 대조·안내 회귀 테스트.

- 운영 JS(data/workspace/_site/annual-leave-allowance/script.js)를 Node로 실행해
  독립 기대값(근로기준법 제60조·제61조 기준)과 대조한다.
- 본문·Registry·legal_master의 조항 인용 정합성을 고정한다.
"""
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"

NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    from modules.registry_loader import invalidate
    invalidate()


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("annual-leave-allowance", cases)
    assert meta.get("ok") is True, meta
    return results


# ── 공식 기준 비교 표 ────────────────────────────────────────────────────────
# 근로기준법 제60조제5항: 미사용 연차는 취업규칙 등에서 정한 통상임금 또는 평균임금으로 지급
# 근로기준법 제60조제4항: 법정 연차 총 휴가일수 25일 한도 (초과분은 약정 연차)
OFFICIAL_CASES = [
    # (입력, 기대 수당, 25일 초과 안내 여부, 판정)
    ({"daily_wage": 100_000, "unused_days": 5}, 500_000, False, "일치"),
    ({"daily_wage": 80_000, "unused_days": 12}, 960_000, False, "일치"),
    ({"daily_wage": 136_364, "unused_days": 12}, 1_636_368, False, "일치"),
    ({"daily_wage": 100_000, "unused_days": 25}, 2_500_000, False, "일치 (25일 경계)"),
    ({"daily_wage": 100_000, "unused_days": 26}, 2_600_000, True, "일치 (초과분 약정 연차 + 안내)"),
    ({"daily_wage": 190_476, "unused_days": 25}, 4_761_900, False, "일치 (상한 전부 미사용)"),
    ({"daily_wage": 80_001, "unused_days": 0.5}, 40_000.5, False, "일치 (반일 연차)"),
    ({"daily_wage": 136_364, "unused_days": 12.5}, 1_704_550, False, "일치 (소수 일수)"),
]


def test_official_table_matches_operating_js():
    cases = [c[0] for c in OFFICIAL_CASES]
    results = _run(cases)
    for (inputs, expected, expect_cap_notice, judgment), out in zip(OFFICIAL_CASES, results):
        assert out is not None, inputs
        assert out["annual_leave_allowance"] == expected, (inputs, expected, out)
        has_cap_notice = any("초과" in n for n in out["notices"])
        assert has_cap_notice == expect_cap_notice, (inputs, judgment, out["notices"])
        assert any("제60조제5항" in n and "평균임금" in n for n in out["notices"])


def test_input_validation_returns_none():
    results = _run([
        {"daily_wage": 0, "unused_days": 5},
        {"daily_wage": -1, "unused_days": 5},
        {"daily_wage": 100_000, "unused_days": 0},
        {"daily_wage": 100_000, "unused_days": -1},
    ])
    assert results == [None, None, None, None]


def test_cap_notice_cites_article_60_4_and_contractual_leave():
    out = _run([{"daily_wage": 100_000, "unused_days": 26}])[0]
    assert len(out["notices"]) == 3
    cap = [n for n in out["notices"] if "초과" in n]
    assert len(cap) == 1
    assert "약정 연차" in cap[0]
    assert "근로기준법 제60조제4항" in cap[0]


def test_promotion_notice_has_separate_procedure_under_one_year():
    out = _run([{"daily_wage": 100_000, "unused_days": 5}])[0]
    assert len(out["notices"]) == 2
    promo = [n for n in out["notices"] if "제61조" in n]
    assert len(promo) == 1
    assert "1년 미만" in promo[0]
    assert "근로기준법 제60조제2항" in promo[0]
    assert "별도의 촉진 절차(제61조제2항)" in promo[0]  # AP-7.7: 2020년 신설된 제61조제2항


def test_formula_shows_rounded_display_amount():
    out = _run([{"daily_wage": 80_001, "unused_days": 0.5}])[0]
    assert out["_formula"] == "통상임금(일급) 80,001원 × 0.5일 = 40,001원"


def test_page_copy_citations_are_consistent():
    html = (SITE / "annual-leave-allowance" / "index.html").read_text(encoding="utf-8")
    assert "제60조제5항" in html
    assert "취업규칙 등에서 정한 통상임금 또는 평균임금" in html
    assert "제60조제6항" in html  # 2027-06-10 시행 개정 조항 번호 이동 안내
    assert "제2조 제2항" not in html  # 기존 잘못된 인용 제거
    assert "1년 이상 근무한 근로자 중 미사용 연차가 있는 경우" not in html


def test_registry_and_legal_master_updated():
    import yaml
    from modules.registry_loader import load_legal_master
    lm = load_legal_master()["labor_standards_act_60"]
    assert lm["version"] == "1.2.0"
    assert str(lm["last_verified"]) == "2026-12-22"
    note = lm["writer_note"]
    assert "통상임금 또는" in note and "평균임금" in note
    assert "제61조제2항" in note
    assert "2027. 6. 10." in note and "제6항" in note
    flow = " ".join(lm["calculation_flow"])
    assert "취업규칙 등에서 정하는 기준" in flow
    registry = yaml.safe_load(
        (ROOT / "docs" / "registry" / "labor.yaml").read_text(encoding="utf-8"))
    emphasize = " ".join(registry["annual-leave-allowance"]["writer_context"]["emphasize"])
    assert "평균임금" in emphasize and "제60조제5항" in emphasize
    assert "별도 촉진 절차(제61조제2항)" in emphasize
