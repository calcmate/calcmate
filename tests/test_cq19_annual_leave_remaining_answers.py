# -*- coding: utf-8 -*-
"""CQ-19: 연차 잔여일 정답이 발생·가산·한도 숫자의 오류를 잡는지 확인한다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_annual_leave_remaining

SLUG = "annual-leave-remaining"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index("var full_months")
BODY = JS[START:JS.index('out["total_days"]', START)]
# 일수를 정하는 식의 모든 숫자(0 제외)
NUMBERS = [(START + m.start(), m.group(0), BODY[max(0, m.start() - 16):m.end()])
           for m in re.finditer(r"(?<![\w.])\d+", BODY) if m.group(0) != "0"]
# 바뀌어도 답이 같은 것. 앞쪽의 12: 1년 미만인지는 아래의 다른 조건이 정하고, 1년차는 0년으로 세어도 가산이 없다.
# 11을 12로: 이 식은 11개월까지만 쓰여 12일이 나올 수 없다.
NO_EFFECT = {1: ["(full_months >= 12", "min(full_months, 11"], -1: ["(full_months >= 12"]}


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_annual_leave_remaining()
    assert len(results) == 63
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert [n for _, n, _ in NUMBERS] == ["12", "12", "12", "11", "15", "1", "2", "10"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("step", [1, -1])
def test_any_changed_number_is_caught(step):
    """숫자 하나를 1만 바꿔도 빌드를 막는 MISMATCH가 나온다."""
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda x: _status(JS[:x[0]] + str(int(x[1]) + step) + JS[x[0] + len(x[1]):]), NUMBERS))
    missed = [text for (_, _, text), st in zip(NUMBERS, found) if st != EP.MISMATCH]
    assert len(missed) == len(NO_EFFECT[step]), missed
    assert all(m.endswith(e[-16:]) for m, e in zip(missed, NO_EFFECT[step])), missed


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_boundary_operator_is_caught():
    old = "if (full_months < 12)"
    assert JS.count(old) == 1
    assert _status(JS.replace(old, "if (full_months <= 12)")) == EP.MISMATCH
