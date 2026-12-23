# -*- coding: utf-8 -*-
"""CQ-19: 전역일 정답이 복무 개월 수와 말일 처리의 오류를 잡는지 확인한다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_military

SLUG = "military-discharge-date"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
START = JS.index("var MONTHS = {")
MONTHS = [(START + m.start(1), m.group(1)) for m in re.finditer(r":(\d+)", JS[START:JS.index("}", START)])]


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_military()
    assert len(results) == 54
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("step", [1, -1])
def test_any_changed_month_is_caught(step):
    """군별 복무 개월 수를 1만 바꿔도 빌드를 막는 MISMATCH가 나온다."""
    assert [n for _, n in MONTHS] == ["18", "18", "20", "21", "21"]
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda x: _status(JS[:x[0]] + str(int(x[1]) + step) + JS[x[0] + len(x[1]):]), MONTHS))
    assert found == [EP.MISMATCH] * 5


WRONG = {
    "말일이 없는 달에 다음 달로 넘어감": ("Math.min(d.getUTCDate(), daysInMonth(ny, nm))", "d.getUTCDate()"),
    "말일에서 하루를 더 뺌": ("    dc = cand;", "    dc = new Date(cand.getTime() - 86400000);"),
    "하루를 빼지 않음": ("dc.setUTCDate(dc.getUTCDate() - 1);", ""),
    "입영일을 세지 않음": ("(dc.getTime() - en.getTime()) / 86400000) + 1;", "(dc.getTime() - en.getTime()) / 86400000);"),
    "지난 전역일을 0으로 자름": ("var remaining = Math.round(", "var remaining = Math.max(0, "),
    "진행률 버림": ("Math.round(served / total * 100)", "Math.floor(served / total * 100)"),
    "진행률에 기준일을 더함": ("(ref.getTime() - en.getTime()) / 86400000)", "(ref.getTime() - en.getTime()) / 86400000 + 1)"),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_wrong_rules_are_caught():
    assert {name: JS.count(old) for name, (old, _) in WRONG.items()} == {name: 1 for name in WRONG}
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda w: _status(JS.replace(*w)), WRONG.values()))
    assert [name for name, st in zip(WRONG, found) if st != EP.MISMATCH] == []
