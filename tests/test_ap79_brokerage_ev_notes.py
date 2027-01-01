# -*- coding: utf-8 -*-
"""AP-7.9: 월세 환산 예시가 규칙·운영 JS 결과와 같고, 전기·수소차 감면 기한이 본문과 FAQ에 있다."""
import html
import re
import subprocess
from pathlib import Path

import pytest

from deployed_snapshot import deployed_in

from scripts import add_brokerage_ev_notes as F

SITE = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"
NODE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0


def _page(slug):
    return html.unescape((SITE / slug / "index.html").read_text(encoding="utf-8"))


def _deal_amount(deposit, rent):
    """공인중개사법 시행규칙 제20조제5항제1호."""
    amount = deposit + rent * 100
    return amount if amount >= 50_000_000 else deposit + rent * 70


@pytest.mark.skipif(not NODE, reason="Node.js not installed")
def test_rent_conversion_matches_rule_on_both_sides_of_the_limit():
    """AP-9.1부터 월세를 넣으면 계산기가 거래금액을 환산한다. 두 방법과 경계(딱 5천만원, 1원 모자람)를 확인한다."""
    from modules.js_node_runner import run_calculator
    rows = [(50_000_000, 900_000), (5_000_000, 400_000), (10_000_000, 400_000), (9_999_999, 400_000), (0, 500_000), (0, 499_999)]
    results, meta = run_calculator(F.BROKERAGE, [
        {"property_type": 1, "deal_type": 3, "deal_amount": d, "monthly_rent": r} for d, r in rows])
    assert meta["ok"], meta
    assert [out["deal_value"] for out in results] == [_deal_amount(d, r) for d, r in rows]
    assert {d + r * 100 >= 50_000_000 for d, r in rows} == {True, False}


def test_exemption_deadlines_match_engine_and_appear_in_article_and_faq():
    script = (SITE / F.CAR / "script.js").read_text(encoding="utf-8")
    ends = dict(re.findall(r'"(electric|hydrogen)": \{[^}]*?"ends": "([\d-]+)"', script))
    assert ends == {"electric": "2029-12-31", "hydrogen": "2027-12-31"}      # 법률 제22178호
    if not deployed_in(2026):
        return    # 2027년 문구는 AP-7.2 교체안을 따른다(test_ap72_transition_2027.py)
    # 본문 1곳, 화면 FAQ 1곳, 구조화 데이터 1곳
    assert _page(F.CAR).count("전기자동차가 2026년 12월 31일(제66조제4항), 수소전기자동차가 2027년 12월 31일") == 3
