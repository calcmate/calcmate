# -*- coding: utf-8 -*-
"""CQ-19: 연말정산 정답이 공제·세율·보험료·한도 숫자의 오류를 잡는지 확인한다."""
import re
import shutil
from concurrent.futures import ThreadPoolExecutor

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_year_end

SLUG = "연말정산_환급액_계산기"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
# 계산 함수(computeResult) 안에서 결과를 정하는 상수와 표의 모든 숫자(0 제외). 화면용 공통 코드는 뺀다
ENGINE = JS.index("window.computeResult = function")
NUMBERS = [(line.start() + m.start(), m.group(0), line.group(0)[max(0, m.start() - 12):m.end()].strip())
           for line in re.finditer(r"  var (?!UNIT)(?:[A-Z][A-Z0-9_]+|C) = [^\n]*", JS) if line.start() > ENGINE
           for m in re.finditer(r"(?<![\w.])\d+(?:\.\d+)?", line.group(0))
           if float(m.group(0)) and '"year":' not in line.group(0)[max(0, m.start() - 7):m.start()]]
# 바뀌어도 답이 같은 숫자: 총급여 약 500만원 이하에만 쓰이고, 그 구간은 기본공제만으로 세금이 0원이다.
NO_EFFECT = {"ar NP_MIN = 410000", "NP_MIN_H1 = 400000", "ar HI_MIN = 10080", '2026,"ld":[[5000000', '":[[5000000,70'}


def test_answers_recompute():
    results = verify_year_end()
    assert len(results) == 100
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert len(NUMBERS) == 83
    assert NO_EFFECT <= {text for _, _, text in NUMBERS}


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("factor", [1.1, 0.9])
def test_any_changed_number_is_caught(factor):
    """숫자 하나를 10% 바꾸면 빌드를 막는 MISMATCH가 나온다."""
    def status(item):
        pos, num, text = item
        changed = f"{float(num) * factor:.8f}".rstrip("0").rstrip(".")
        return text, EP.evaluate_engine_parity(SLUG, JS[:pos] + changed + JS[pos + len(num):])["status"]

    with ThreadPoolExecutor(4) as pool:
        missed = [text for text, st in pool.map(status, NUMBERS) if st != EP.MISMATCH]
    assert sorted(missed) == sorted(NO_EFFECT)
