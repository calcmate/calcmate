# -*- coding: utf-8 -*-
"""CQ-19: 육아휴직 급여 정답이 지급률·상한·하한·개월 경계의 오류를 잡는지 확인한다."""
import re
import shutil

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_parental_leave

SLUG = "육아휴직_급여_계산기"
JS = (EP._ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
# 금액을 정하는 상수의 모든 숫자. 자녀 나이 기준은 안내문에만 쓰여 제외한다.
NUMBERS = [(line.start() + m.start(), m.group(0), line.group(1))
           for line in re.finditer(r"var (MIN_INSURED|GEN_FLOOR|GEN_TIERS|SP_RATE|SP_MAX_MO|SP_CEILS)\b[^\n]*", JS)
           for m in re.finditer(r"(?<![\w.])\d+(?:\.\d+)?", line.group(0))]


def _changes(num):
    """개월 수는 1씩, 나머지는 10%씩 바꾼다."""
    if "." not in num and int(num) < 100:
        return [str(int(num) + 1), str(int(num) - 1)]
    return [f"{float(num) * f:.6f}".rstrip("0").rstrip(".") for f in (1.1, 0.9)]


def test_answers_recompute():
    results = verify_parental_leave()
    assert len(results) == 77
    assert [r for r in results if not r[3]] == []


def test_every_number_is_listed():
    assert len(NUMBERS) == 18  # 피보험 1, 하한 1, 일반 8, 특례 지급률 1, 특례 개월 1, 특례 상한 6


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_deployed_page_matches():
    assert EP.evaluate_engine_parity(SLUG, JS)["status"] == EP.MATCH


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("pos, num, changed", [(p, n, c) for p, n, _ in NUMBERS for c in _changes(n)],
                         ids=[f"{i}-{name}-{n}-{c}" for i, (_, n, name) in enumerate(NUMBERS) for c in _changes(n)])
def test_any_changed_number_is_caught(pos, num, changed):
    js = JS[:pos] + changed + JS[pos + len(num):]
    status = EP.evaluate_engine_parity(SLUG, js)["status"]
    # 특례 개월을 7로 늘리면 상한 표에 없는 칸을 읽어 숫자가 아닌 값이 나온다. 이때는 판정 불가이며
    # 빌드는 막지 못하고 위의 배포본 일치 검사(CI)가 막는다.
    beyond_table = JS[:pos].endswith("SP_MAX_MO = ") and changed == "7"
    assert status == (EP.UNDETERMINED if beyond_table else EP.MISMATCH)
