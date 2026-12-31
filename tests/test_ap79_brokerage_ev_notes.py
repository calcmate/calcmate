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
def test_rent_examples_match_rule_and_operating_js():
    from modules.js_node_runner import run_calculator
    found = re.findall(r"보증금 ([\d,]+)만원, 월세 ([\d,]+)만원</h3>\s*<p>.*?거래 금액에 ([\d,]+)원을 넣으면 상한은 <strong>([\d,]+)원",
                       _page(F.BROKERAGE), re.S)
    rows = [[int(v.replace(",", "")) for v in row] for row in found]
    assert len(rows) == 2
    assert {d + r * 100 >= 5_000 for d, r, _, _ in rows} == {True, False}  # 두 방법을 모두 보여 준다
    results, meta = run_calculator(F.BROKERAGE, [{"deal_type": 2, "deal_amount": row[2]} for row in rows])
    assert meta["ok"], meta
    for (deposit, rent, amount, fee), out in zip(rows, results):
        assert _deal_amount(deposit * 10_000, rent * 10_000) == amount
        assert out["brokerage_fee"] == fee


def test_exemption_deadlines_match_engine_and_appear_in_article_and_faq():
    script = (SITE / F.CAR / "script.js").read_text(encoding="utf-8")
    ends = dict(re.findall(r'"(electric|hydrogen)": \{[^}]*?"ends": "([\d-]+)"', script))
    assert ends == {"electric": "2029-12-31", "hydrogen": "2027-12-31"}      # 법률 제22178호
    if not deployed_in(2026):
        return    # 2027년 문구는 AP-7.2 교체안을 따른다(test_ap72_transition_2027.py)
    # 본문 1곳, 화면 FAQ 1곳, 구조화 데이터 1곳
    assert _page(F.CAR).count("전기자동차가 2026년 12월 31일(제66조제4항), 수소전기자동차가 2027년 12월 31일") == 3
