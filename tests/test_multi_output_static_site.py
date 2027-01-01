# -*- coding: utf-8 -*-
"""tests/test_multi_output_static_site.py — 다중출력 계산기 정적 사이트 생성 E2E 테스트

검증 범위:
  - _compute_js(): validation branch가 formula dict의 모든 출력 key를 생성하는지
  - generate_html(): EXTRA_OUTPUT_ROWS에 secondary 출력 id="out_*" 요소가 있는지
  - 단일 출력 계산기: EXTRA_OUTPUT_ROWS가 비어 있는지(회귀)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from modules.config_loader import load_config
from adapters.db.factory import get_db_adapter
from repositories.calculator_repository import CalculatorRepository
from modules.app_generator import _compute_js, generate_html

_cfg = load_config()
_repo = CalculatorRepository(get_db_adapter(_cfg))
_calcs = {c["slug"]: c for c in _repo.get_all()}


def _get(slug):
    c = _calcs.get(slug)
    assert c is not None, f"{slug} not found in DB"
    return c


# ─── jeonse-vs-monthly: 결과 4개 (AP-9.1) ─────────────────────────────────────
def test_jeonse_compute_js_gives_every_output():
    js = _compute_js(_get("jeonse-vs-monthly"))
    for name in ("jeonse_monthly", "wolse_monthly", "monthly_gap", "two_year_gap"):
        assert f'out["{name}"]' in js, f"{name} 누락"


def test_jeonse_html_has_a_place_for_every_output():
    """월 차이는 결론 문장, 나머지는 내역 줄에 하나씩 있어야 한다."""
    html = generate_html(_get("jeonse-vs-monthly"), _cfg)
    assert html.count('id="pg-main"') == 1
    for name in ("jeonse_monthly", "wolse_monthly", "two_year_gap"):
        assert html.count(f'data-out="{name}"') == 1, f"{name} HTML 요소 누락"


# ─── freelancer-tax-3p3: 4개 출력 ─────────────────────────────────────────────
def test_freelancer_html_has_a_place_for_every_output():
    """freelancer-tax-3p3 새 화면(AP-9.1)에 네 결과의 자리가 하나씩 있어야 함."""
    html = generate_html(_get("freelancer-tax-3p3"), _cfg)
    for name in ("net_income", "income_tax", "local_income_tax", "withholding_tax"):
        assert html.count(f'data-out="{name}"') == 1, f"{name} HTML 요소 누락"


# ─── 단일 출력 계산기 회귀: EXTRA_OUTPUT_ROWS 없음 ───────────────────────────
def test_single_output_calc_no_extra_rows():
    """severance-pay(단일 출력)는 sm-result-extra 컨테이너가 없어야 함."""
    html = generate_html(_get("severance-pay"), _cfg)
    rc_start = html.index('id="result-card"')
    rc_end = html.find('id="result-actions"', rc_start)
    result_card_html = html[rc_start:rc_end]
    assert "sm-result-extra" not in result_card_html, "단일 출력 계산기에 sm-result-extra 삽입됨(회귀)"


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-v"]))
