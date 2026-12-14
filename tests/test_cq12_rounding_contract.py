# -*- coding: utf-8 -*-
"""CQ-12 반올림·허용오차 계약 — 경계값 테스트 (계약 문서:
docs/calculator_factory/CQ-12_반올림_허용오차_계약.md).

이 테스트는 계산기 출력을 바꾸지 않는다. 현재 동작을 계약으로 고정하고,
계약과 다른 알려진 차이(D75 Python round)는 "차이가 있다"는 사실로 고정해
누가 고치면 계약 문서도 함께 갱신하도록 신호를 준다.

- C1 표시: 정수 원 = JS Math.round (0.5는 +∞ 쪽). 음수 .5는 0 쪽(-2.5 → -2).
- C2 소수 표시(BMI): pyRound(x, d) = 10진 표현 기준 HALF_UP(양수).
- C3 -0 표시 금지.
- C4 Python 검증 경로 round(x, 2)는 이진 표현 기준이라 10진 tie에서 JS와 다르다(D75 GAP).
- C5 GT 허용오차: 기본 1원, 1원 초과는 문서 표에 근거가 있어야 한다.
"""
import json
import re
import shutil
import subprocess
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ROOT / "templates" / "calculators" / "assets" / "components.js"
GT_DIR = ROOT / "ground_truth"

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node 미설치 — JS 경계값 검증 불가")


def _run_js(body: str):
    """components.js를 DOM 스텁으로 로드한 뒤 body를 실행해 JSON 결과를 받는다."""
    src = COMPONENTS.read_text(encoding="utf-8")
    m = re.search(r"function comma\(n, decimals\) \{.*?\n  \}\n", src, re.S)
    assert m, "components.js에서 comma()를 찾지 못함 — 계약 테스트 갱신 필요"
    script = (
        "var window = {}; var document = {readyState: 'loading', addEventListener: function(){}};\n"
        + src
        + "\nvar pyRound = window.pyRound;\n"
        + m.group(0)
        + "\n"
        + body
    )
    out = subprocess.run([NODE, "-e", script], capture_output=True, text=True, timeout=30, encoding="utf-8")
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def _half_up_decimal(x: float, d: int) -> float:
    return float(Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP))


# ── C1 정수 표시 ──────────────────────────────────────────────
INT_CASES = [
    (0.5, 1), (1.5, 2), (2.5, 3), (1373.5, 1374), (0.49999999999999994, 0),
    (-0.5, 0), (-1.5, -1), (-2.5, -2), (-1847.5, -1847), (-1847.51, -1848),
    (1e15 + 0.5, 1e15 + 1),
]


@needs_node
def test_c1_integer_display_is_math_round():
    vals = [v for v, _ in INT_CASES]
    got = _run_js("console.log(JSON.stringify(%s.map(function(v){return Math.round(v);})));" % json.dumps(vals))
    for (v, want), g in zip(INT_CASES, got):
        assert g == want, (v, g, want)


# ── C2 소수 표시 pyRound ──────────────────────────────────────
DEC_CASES = [
    (22.495, 2), (1.005, 2), (1373.145, 2), (895.525, 2), (0.105, 2),
    (37.45, 1), (23.715, 2), (271948.095, 2), (12.045, 2), (0.0, 2), (99.995, 2),
]


@needs_node
def test_c2_pyround_is_decimal_half_up_for_non_negative():
    got = _run_js(
        "console.log(JSON.stringify(%s.map(function(c){return pyRound(c[0], c[1]);})));" % json.dumps(DEC_CASES)
    )
    for (v, d), g in zip(DEC_CASES, got):
        assert g == _half_up_decimal(v, d), (v, d, g)


@needs_node
def test_c2_pyround_negative_tie_goes_toward_positive_infinity():
    # 계약 C2-음수: JS 동작 기준. Decimal HALF_UP(0에서 멀어짐)과 다르다.
    got = _run_js("console.log(JSON.stringify([pyRound(-6.145, 2), pyRound(-2.5, 0), pyRound(-0.105, 2)]));")
    assert got == [-6.14, -2, -0.1]


# ── C3 -0 표시 금지 ───────────────────────────────────────────
@needs_node
def test_c3_negative_zero_is_normalized_in_display():
    got = _run_js(
        "console.log(JSON.stringify([comma(-0.4), comma(-0.0), comma(-0.004, 2), comma(0.4)]));"
    )
    assert got == ["0", "0", "0", "0"]


# ── C4 Python 검증 경로 차이 (D75 GAP, 코드 변경 없음) ──────────
GAP_VALUES = [1373.145, 895.525, 25.125, 287.145, 0.105, 12.045, 271948.095]


def test_c4_python_round_differs_from_contract_on_decimal_ties():
    """formula_engine.execute_formula의 round(x, 2)는 10진 tie에서 계약(HALF_UP)보다 작다.

    이 차이를 고치면(D75 실행) 이 테스트를 '일치' 단언으로 바꾸고 계약 문서의 GAP 표를 닫는다.
    """
    for v in GAP_VALUES:
        assert round(v, 2) != _half_up_decimal(v, 2), v
        assert round(v, 2) < _half_up_decimal(v, 2), v


def test_c4_execute_formula_still_uses_builtin_round():
    from modules.formula_engine import execute_formula

    out = execute_formula({"x": "a * 1"}, {"a": 1373.145})
    assert out["x"] == 1373.14  # 계약값 1373.15와 다름 — GAP 고정


# ── C5 GT 허용오차 인벤토리 ───────────────────────────────────
# 계약 문서 §4 표와 같아야 한다. 1원 초과 값은 표에 근거 또는 재산정·보강 대상 표시가 있다.
TOLERANCE_TABLE = {
    "severance-pay/v1.json": {("tolerance", 1.0)},
    "unemployment-benefit/v1.json": {("tolerance", 1.0)},
    "four-insurances/v1.json": {("tolerance", 10.0), ("tolerance_total", 40.0)},
    "연말정산_환급액_계산기/v1.json": {("tolerance", 10.0)},
}
LOAN_RECALC_TARGET = "loan-repayment-calculator/v2.0.0.json"  # D73: 근거 없는 큰 허용오차 → 재산정 대상


def _tolerances(path: Path):
    data = json.loads(path.read_text(encoding="utf-8"))
    found = set()
    for case in data.get("cases", []):
        for k, v in case.items():
            if "tol" in k and isinstance(v, (int, float)) and not isinstance(v, bool):
                found.add((k, float(v)))
    return found


@pytest.mark.parametrize("rel", sorted(TOLERANCE_TABLE))
def test_c5_statutory_gt_tolerances_match_contract_table(rel):
    assert _tolerances(GT_DIR / rel) == TOLERANCE_TABLE[rel]


def test_c5_loan_gt_has_unjustified_tolerances_flagged_for_recalc():
    tol = _tolerances(GT_DIR / LOAN_RECALC_TARGET)
    over_one = {t for t in tol if t[1] > 1.0}
    # 재산정 전까지 큰 값이 남아 있음을 고정한다. 재산정하면 이 테스트와 계약 문서 §4를 함께 갱신.
    assert ("tolerance_interest", 500.0) in over_one
    assert ("tolerance_interest", 5000.0) in over_one


def test_c5_compare_values_is_absolute_only():
    from modules.factory.parity import compare_values

    # 판정은 절대오차(diff <= tolerance)만 쓴다. rel_diff는 기록용이며 판정에 쓰이지 않는다.
    assert compare_values(100_000_000.0, 100_000_000.5, 1.0).passed is True
    assert compare_values(1.0, 2.5, 1.0).passed is False
    big = compare_values(1e12, 1e12 + 2, 1.0)
    assert big.passed is False  # 상대오차 2e-12여도 절대오차 2 > 1 이라 FAIL
