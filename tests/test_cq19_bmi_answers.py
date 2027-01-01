# -*- coding: utf-8 -*-
"""CQ-19: BMI 정답이 산식·반올림·판정 경계·정상체중 범위의 오류를 잡는지 확인한다."""
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_bmi

SLUG = "bmi-calculator"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
ROUND = "Math.round(g * 10000000 / area) / 100"
WRONG = {
    "센티미터 환산 99": ("Math.round(height_cm * 100)", "Math.round(height_cm * 99)"),
    "센티미터 환산 101": ("Math.round(height_cm * 100)", "Math.round(height_cm * 101)"),
    "제곱하지 않음": ("area = h * h", "area = h * 10000"),
    "세제곱": ("area = h * h", "area = h * h * h / 10000"),
    "소수 한 자리": (ROUND, "Math.round(g * 1000000 / area) / 10"),
    "소수 세 자리": (ROUND, "Math.round(g * 100000000 / area) / 1000"),
    "버림": (ROUND, "Math.floor(g * 10000000 / area) / 100"),
    "올림": (ROUND, "Math.ceil(g * 10000000 / area) / 100"),
    "반올림한 값으로 판정": ("return g * 100000 >= cut * area;", "return Math.round(g * 10000000 / area) / 100 >= cut;"),
    "경계값을 아래 단계로 봄": ("return g * 100000 >= cut * area;", "return g * 100000 > cut * area;"),
    "아래쪽 끝을 반올림": ("Math.ceil(RULES.cuts[0] * area / 10000000)", "Math.round(RULES.cuts[0] * area / 10000000)"),
    "위쪽 끝을 22.9로 계산": ("Math.ceil(RULES.cuts[1] * area / 10000000) - 1", "Math.round(22.9 * area / 10000000)"),
    "허리둘레 경계를 빼먹음": ("waist_cm >= limit ? \"복부비만\"", "waist_cm > limit ? \"복부비만\""),
    "남녀 허리둘레를 바꿈": ('"1": 90, "2": 85', '"1": 85, "2": 90'),
    **{f"{a}을(를) {b}로": (f"{a},", f"{b},") for a, b in (("[18.5", "[18"), (" 23", " 22.9"), (" 25", " 24.9"), (" 30", " 29.9"))},
}
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_bmi()
    assert len(results) == 81
    assert [r for r in results if not r[3]] == []


@needs_node
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@needs_node
def test_wrong_formulas_are_caught():
    at = JS.index("window.computeResult = function")
    end = JS.index("\n};", at)
    engine = JS[at:end]
    assert {name: engine.count(old) for name, (old, _) in WRONG.items()} == {name: 1 for name in WRONG}
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda w: _status(JS[:at] + engine.replace(*w) + JS[end:]), WRONG.values()))
    assert [name for name, st in zip(WRONG, found) if st != EP.MISMATCH] == []
