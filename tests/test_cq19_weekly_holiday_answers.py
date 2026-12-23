# -*- coding: utf-8 -*-
"""CQ-19: 주휴수당 정답이 시간 기준·한도·산식 숫자의 오류를 잡는지 확인한다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_weekly_holiday

SLUG = "weekly-holiday-allowance"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index("window.computeResult = function")
# 금액을 정하는 숫자가 있는 식. 안내문에만 쓰이는 숫자(최저임금, 40시간 초과 안내)는 제외한다.
PARTS = ["(four_week_hours / 4)", "if (effective_hours < 15)", "Math.min(effective_hours, 40)", "(applied_hours / 40) * 8"]
NUMBERS = [(JS.index(part, START) + m.start(), m.group(0), part) for part in PARTS for m in re.finditer(r"\d+", part)]


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_weekly_holiday()
    assert len(results) == 60
    assert [r for r in results if not r[3]] == []


def test_every_part_appears_once():
    assert [JS.count(part, START) for part in PARTS] == [1, 1, 1, 1]
    assert [n for _, n, _ in NUMBERS] == ["4", "15", "40", "40", "8"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("step", [1, -1])
def test_any_changed_number_is_caught(step):
    """숫자 하나를 1만 바꿔도 빌드를 막는 MISMATCH가 나온다."""
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda x: _status(JS[:x[0]] + str(int(x[1]) + step) + JS[x[0] + len(x[1]):]), NUMBERS))
    assert [part for (_, _, part), st in zip(NUMBERS, found) if st != EP.MISMATCH] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("old, new", [
    ("if (effective_hours < 15)", "if (effective_hours <= 15)"),                                    # 정확히 15시간은 지급
    ("use_four_week ? (four_week_hours / 4) : weekly_hours", "weekly_hours || (four_week_hours / 4)"),   # 4주 합계가 우선
])
def test_wrong_rule_is_caught(old, new):
    assert JS.count(old) == 1
    assert _status(JS.replace(old, new)) == EP.MISMATCH
