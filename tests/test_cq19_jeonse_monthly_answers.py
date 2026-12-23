# -*- coding: utf-8 -*-
"""CQ-19: 전월세 비교 정답이 산식 숫자와 방향의 오류를 잡는지 확인한다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_jeonse

SLUG = "jeonse-vs-monthly"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index('out["jeonse_opp_cost"]')
BODY = JS[START:JS.index("out._formula", START)]
NUMBERS = [(START + m.start(), m.group(0), BODY[max(0, m.start() - 16):m.end()])
           for m in re.finditer(r"(?<![\w.])\d+", BODY)]


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_jeonse()
    assert len(results) == 39
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert [n for _, n, _ in NUMBERS] == ["100", "12", "1200", "100", "12"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("step", [1, -1])
def test_any_changed_number_is_caught(step):
    """숫자 하나를 1만 바꿔도 빌드를 막는 MISMATCH가 나온다."""
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda x: _status(JS[:x[0]] + str(int(x[1]) + step) + JS[x[0] + len(x[1]):]), NUMBERS))
    assert [text for (_, _, text), st in zip(NUMBERS, found) if st != EP.MISMATCH] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("old, new", [
    ('out["monthly_savings"] = (wolse_amount - (', 'out["monthly_savings"] = -(wolse_amount - ('),   # 유불리 방향
    ('_equiv"] = (wolse_deposit + wolse_amount', '_equiv"] = (wolse_amount'),                          # 월세보증금 누락
])
def test_wrong_rule_is_caught(old, new):
    assert JS.count(old) == 1
    assert _status(JS.replace(old, new)) == EP.MISMATCH
