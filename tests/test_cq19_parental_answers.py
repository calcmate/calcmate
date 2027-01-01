# -*- coding: utf-8 -*-
"""CQ-19: 육아휴직 급여 정답이 지급률·상한·하한·개월 경계의 오류를 잡는지 확인한다."""
import re
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_parental_leave

SLUG = "육아휴직_급여_계산기"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
LINE = re.search(r"var RULES = (\{\"tiers\"[^\n]*)", JS)
# 안내문에만 쓰는 값(가입 일수, 자녀 개월 수)과 입력 상한(18개월)은 금액을 바꾸지 않아 제외한다.
SKIP = {"insured", "age", "max_months"}
NUMBERS = [(LINE.start(1) + m.start(2), m.group(2)) for part in re.finditer(r'"(\w+)": (\[.*?\](?=, "|\})|\d+)', LINE.group(1))
           if part.group(1) not in SKIP for m in re.finditer(r"()(\d+)", part.group(2))
           for m in [re.compile(r"()(\d+)").match(LINE.group(1), part.start(2) + m.start())]]


def _changes(num):
    """개월 수는 1씩, 나머지는 10%씩 바꾼다."""
    n = int(num)
    return [str(n + 1), str(n - 1)] if n < 50 else [str(n * 11 // 10), str(n * 9 // 10)]


def test_answers_recompute():
    results = verify_parental_leave()
    assert len(results) == 40
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert len(NUMBERS) == 19  # 일반 8(구간 끝 없음 제외), 하한 1, 부모 상한 6, 부모 지급률 1, 한부모 1, 12개월, 3개월


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("pos, num, changed", [(p, n, c) for p, n in NUMBERS for c in _changes(n)],
                         ids=[f"{i}-{n}-{c}" for i, (_, n) in enumerate(NUMBERS) for c in _changes(n)])
def test_any_changed_number_is_caught(pos, num, changed):
    js = JS[:pos] + changed + JS[pos + len(num):]
    assert EP.evaluate_engine_parity(SLUG, js)["status"] == EP.MISMATCH
