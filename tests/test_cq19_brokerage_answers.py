# -*- coding: utf-8 -*-
"""CQ-19: 중개보수 정답이 모든 구간과 한도액의 오류를 잡는지 확인한다. AP-9.1에서 오피스텔·상가·월세 환산까지 넓혔다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_real_estate

SLUG = "real-estate-brokerage-fee"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index("var RULES = ")
# 요율, 한도액, 구간 경계, 월세 환산, 부가세에 쓰인 모든 숫자
NUMBERS = [(START + m.start(), m.group(0), i)
           for i, m in enumerate(re.finditer(r'(?<![\w".])\d+(?![\w"])', JS[START:JS.index("\n", START)]))]


def test_answers_recompute():
    results = verify_real_estate()
    assert len(results) == 74
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert len(NUMBERS) == 33  # 경계 10, 요율 12, 한도액 4, 오피스텔 2, 그 밖 1, 환산 3, 부가세 1


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("factor", [1.1, 0.9])
def test_any_changed_number_is_caught(factor):
    """숫자 하나를 10% 바꾸면 빌드를 막는 MISMATCH가 나온다."""
    def status(x):
        pos, num, _ = x
        changed = f"{float(num) * factor:.10f}".rstrip("0").rstrip(".")
        return EP.evaluate_engine_parity(SLUG, JS[:pos] + changed + JS[pos + len(num):])["status"]
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(status, NUMBERS))
    assert [(i, n) for (_, n, i), st in zip(NUMBERS, found) if st != EP.MISMATCH] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("old, new", [
    ("value < RULES.small_below", "value <= RULES.small_below"),             # 딱 5천만원
    ("value < r[0]", "value <= r[0]"),                                      # 구간 경계
    ("Math.min(plain, cap)", "plain"),                                      # 한도액 무시
    ("rate / 1000), fee", "rate / 1000) + 1, fee"),                         # 1원 차이
])
def test_wrong_rule_is_caught(old, new):
    assert JS.count(old) == 1
    assert EP.evaluate_engine_parity(SLUG, JS.replace(old, new))["status"] == EP.MISMATCH
