# -*- coding: utf-8 -*-
"""tests/test_loan_calculator_js_runtime.py — CQ-12 대출 계산 계약 실제 JS 실행 검증

승인된 계약(CQ-12): RD-09=U-1(내부 무반올림, 표시 시 원 단위 1회), RD-08=H-UP(0 이상 사사오입),
D-2/TP-E=TP-B(총액 = 반올림 전 월 상환액 × 회차), RD-05=I-1(총이자 = 반올림 전 총액 − 원금),
원금은 정수 원만 허용.

Python 재구현이 아니라 실제 생성 JS(modules/app_generator.py::_compute_js)와
실제 표시 함수(templates/calculators/assets/components.js의 comma)를 Node로 실행한다.
DB·설정은 사용하지 않는다.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
COMPONENTS_JS = ROOT / "templates" / "calculators" / "assets" / "components.js"

sys.path.insert(0, str(ROOT))

from modules.app_generator import _compute_js  # noqa: E402

LOAN_SLUG = "loan-repayment-calculator"


def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")


def _run_node(source: str):
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(source)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        return json.loads(r.stdout.strip())
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _run_loan(inputs: dict, extra_js: str = "") -> dict:
    """생성된 대출 computeResult를 실행하고 결과와 요청한 추가 값을 돌려준다."""
    source = (
        "global.window = global;\n"
        + _compute_js({"slug": LOAN_SLUG}) + "\n"
        + f"var inputs = {json.dumps(inputs)};\n"
        + "var out = window.computeResult(inputs);\n"
        + "var extra = {};\n"
        + extra_js
        + "process.stdout.write(JSON.stringify({out: out, extra: extra}));\n"
    )
    return _run_node(source)


def _comma_source() -> str:
    """components.js의 comma() 원문을 그대로 추출한다(파일 수정 없이 실제 표시 함수를 검증)."""
    src = COMPONENTS_JS.read_text(encoding="utf-8")
    m = re.search(r"function comma\(n, decimals\) \{.*?\n  \}\n", src, re.S)
    assert m, "components.js에서 comma()를 찾지 못함"
    return m.group(0)


# T-2: 소수 원금 거부 + 안내
def test_non_integer_principal_is_rejected_with_notice():
    res = _run_loan({"principal": 100000000.5, "annual_rate": 5, "term_years": 30})["out"]
    assert res is not None
    assert res["monthly_payment"] == 0
    assert res["total_payment"] == 0
    assert res["total_interest"] == 0
    assert "대출 원금은 1원 단위의 정수로 입력해 주세요." in res["notices"]


# T-3: TP-B / I-1 (반올림 전 값 관계)
@pytest.mark.parametrize("principal,annual_rate,term_years", [
    (100000000, 5, 30),
    (10000000, 6, 1),
    (300000000, 4.5, 40),
])
def test_integer_principal_satisfies_tp_b_and_i_1(principal, annual_rate, term_years):
    got = _run_loan(
        {"principal": principal, "annual_rate": annual_rate, "term_years": term_years},
        extra_js=(
            "extra.tp_b = (out.total_payment === out.monthly_payment * (inputs.term_years * 12));\n"
            "extra.i_1 = (out.total_interest === out.total_payment - inputs.principal);\n"
        ),
    )
    res = got["out"]
    assert res is not None and res["monthly_payment"] > 0
    assert "대출 원금은 1원 단위의 정수로 입력해 주세요." not in res["notices"]
    assert got["extra"]["tp_b"] is True
    assert got["extra"]["i_1"] is True


# T-4: 표시 H-UP 경계값
def test_display_rounding_is_half_up():
    source = (
        _comma_source()
        + "process.stdout.write(JSON.stringify([comma(2.5), comma(2.4999), comma(0.5)]));\n"
    )
    assert _run_node(source) == ["3", "2", "1"]
