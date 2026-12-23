# -*- coding: utf-8 -*-
"""CQ-19: BMI 정답이 산식·반올림의 오류를 잡는지, 공개 페이지의 판정 경계가 독립 정답과 같은지 확인한다."""
import json
import re
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_bmi

SLUG = "bmi-calculator"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
FORMULA = 'out["bmi"] = (pyRound(weight_kg / ((height_cm / 100) ** 2), 2));'
WRONG = {
    "센티미터 환산 99": "(pyRound(weight_kg / ((height_cm / 99) ** 2), 2))",
    "센티미터 환산 101": "(pyRound(weight_kg / ((height_cm / 101) ** 2), 2))",
    "제곱하지 않음": "(pyRound(weight_kg / ((height_cm / 100) ** 1), 2))",
    "세제곱": "(pyRound(weight_kg / ((height_cm / 100) ** 3), 2))",
    "소수 한 자리": "(pyRound(weight_kg / ((height_cm / 100) ** 2), 1))",
    "소수 세 자리": "(pyRound(weight_kg / ((height_cm / 100) ** 2), 3))",
    "버림": "(Math.floor(weight_kg / ((height_cm / 100) ** 2) * 100) / 100)",
    "올림": "(Math.ceil(weight_kg / ((height_cm / 100) ** 2) * 100) / 100)",
}
# 별도 에이전트가 대한비만학회 지침의 구간으로 판정한 값. 이름은 페이지의 표기로 적었다.
GRADES = [(18.48, "저체중"), (18.5, "정상체중"), (18.51, "정상체중"), (22.98, "정상체중"), (23.0, "비만전단계"), (23.01, "비만전단계"),
          (24.98, "비만전단계"), (25.0, "1단계 비만"), (29.98, "1단계 비만"), (30.0, "2단계 비만"),
          (34.98, "2단계 비만"), (35.0, "3단계 비만")]


def _status(js):
    return EP.evaluate_engine_parity(SLUG, js)["status"]


def test_answers_recompute():
    results = verify_bmi()
    assert len(results) == 60
    assert [r for r in results if not r[3]] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert _status(JS) == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_wrong_formulas_are_caught():
    assert JS.count(FORMULA) == 1
    with ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda w: _status(JS.replace(FORMULA, f'out["bmi"] = {w};')), WRONG.values()))
    assert [name for name, st in zip(WRONG, found) if st != EP.MISMATCH] == []


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_grade_boundaries():
    body = re.search(r"(?ms)^  function _bmiGrade\(bmi\) \{.*?^  \}", JS).group(0)
    code = f"{body}\nconsole.log(JSON.stringify({json.dumps([v for v, _ in GRADES])}.map(_bmiGrade)))"
    run = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert json.loads(run.stdout) == [name for _, name in GRADES]
