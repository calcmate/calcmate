# -*- coding: utf-8 -*-
"""CQ-19: 중개보수 정답이 모든 구간과 한도액의 오류를 잡는지 확인한다."""
import re
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_real_estate

SLUG = "real-estate-brokerage-fee"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index("window.computeResult = function")
BODY = JS[START:JS.index("var raw_fee", START)]
# 요율, 한도액, 구간 경계에 쓰인 모든 숫자
NUMBERS = [(START + m.start(1), m.group(1), m.group(0))
           for m in re.finditer(r"(?:deal_amount < |rate = |cap = )(\d[\d.]*)", BODY) if float(m.group(1))]


def test_answers_recompute():
    results = verify_real_estate()
    assert len(results) == 38
    assert [r for r in results if not r[3]] == []


def test_every_band_is_listed():
    assert len(NUMBERS) == 26  # 경계 10, 요율 12, 한도액 4


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("pos, num, text", NUMBERS, ids=[f"{i}-{n[2]}" for i, n in enumerate(NUMBERS)])
@pytest.mark.parametrize("factor", [1.1, 0.9])
def test_any_changed_number_is_caught(pos, num, text, factor):
    """숫자 하나를 10% 바꾸면 빌드를 막는 MISMATCH가 나온다."""
    changed = f"{float(num) * factor:.10f}".rstrip("0").rstrip(".")
    js = JS[:pos] + changed + JS[pos + len(num):]
    assert EP.evaluate_engine_parity(SLUG, js)["status"] == EP.MISMATCH, text
