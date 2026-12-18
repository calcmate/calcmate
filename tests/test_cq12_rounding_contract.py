# -*- coding: utf-8 -*-
"""CQ-12 반올림·허용오차 계약 — 경계값 테스트 (계약 문서:
docs/calculator_factory/CQ-12_반올림_허용오차_계약.md).

공개 계산기(JS) 출력은 바꾸지 않는다. JS 동작을 계약으로 고정하고,
Python 검증 경로가 같은 값을 내는지 확인한다.

- C1 표시: 정수 원 = JS Math.round (0.5는 +∞ 쪽). 음수 .5는 0 쪽(-2.5 → -2).
- C2 소수 표시(BMI): pyRound(x, d) = 10진 표현 기준 HALF_UP(양수).
- C3 -0 표시 금지.
- C4 Python 검증 경로(formula_engine.contract_round)는 JS(Math.round·pyRound)와 같은 값을 낸다(D75 실행).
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
    out = subprocess.run([NODE], input=script, capture_output=True, text=True, timeout=60, encoding="utf-8")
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


# ── C4 Python 검증 경로 = JS (D75 실행, 2026-12-14) ─────────────
TIE_VALUES = [1373.145, 895.525, 25.125, 287.145, 0.105, 12.045, 271948.095, 1.005, 22.495, 99.995]
NEG_VALUES = [-6.145, -2.5, -0.105, -1847.5, -1847.51, -0.5]


def _random_values(n=3000, seed=12):
    import random

    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        base = rnd.choice([rnd.uniform(-1e6, 1e6), rnd.uniform(-100, 100), rnd.uniform(0, 1e12)])
        # 10진 tie를 많이 만들기 위해 소수 3자리(…5)로 자른 값도 섞는다.
        out.append(round(base, rnd.choice([3, 3, 4, 6, 10])))
    return out


@needs_node
@pytest.mark.parametrize("digits", [0, 1, 2])
def test_c4_contract_round_matches_js(digits):
    from modules.formula_engine import contract_round

    vals = TIE_VALUES + NEG_VALUES + [0.49999999999999994, 1e15 + 0.5] + _random_values()
    js_fn = "Math.round(v)" if digits == 0 else "pyRound(v, %d)" % digits
    got = _run_js(
        "console.log(JSON.stringify(%s.map(function(v){var r=%s; return r + 0;})));" % (json.dumps(vals), js_fn)
    )
    mism = [(v, contract_round(v, digits), g) for v, g in zip(vals, got) if contract_round(v, digits) != g]
    assert mism == [], mism[:5]


def test_c4_contract_round_ties_are_decimal_half_up():
    from modules.formula_engine import contract_round

    for v in TIE_VALUES:
        assert contract_round(v, 2) == _half_up_decimal(v, 2), v
    assert contract_round(-6.145, 2) == -6.14  # 음수 tie는 +∞ 쪽(JS 기준)
    assert contract_round(-2.5) == -2 and contract_round(2.5) == 3


def test_c4_execute_formula_uses_contract_round():
    from modules.formula_engine import execute_formula

    assert execute_formula({"x": "a * 1"}, {"a": 1373.145})["x"] == 1373.15
    assert execute_formula("a * 1", {"a": 0.105})["result"] == 0.11
    # 수식 안의 round()도 JS 변환(round(x)→Math.round, round(x, n)→pyRound)과 같다.
    assert execute_formula({"y": "round(a)"}, {"a": 2.5})["y"] == 3
    assert execute_formula({"y": "round(a, 2)"}, {"a": 1.005})["y"] == 1.01


# ── C5 GT 허용오차 인벤토리 ───────────────────────────────────
# 계약 문서 §4 표와 같아야 한다. 1원 초과 값은 표에 근거 또는 재산정·보강 대상 표시가 있다.
TOLERANCE_TABLE = {
    "severance-pay/v1.json": {("tolerance", 1.0)},
    "unemployment-benefit/v1.json": {("tolerance", 1.0)},
    "four-insurances/v1.json": {("tolerance", 1.0)},  # D78: 실측 최대 차이 3e-11원 → 10/40원에서 축소
    "연말정산_환급액_계산기/v1.json": {("tolerance", 10.0)},
}
LOAN_RECALC_TARGET = "loan-repayment-calculator/v2.0.0.json"  # D73: 근거 없는 큰 허용오차 → 재산정 대상
LOAN_V21_TARGET = "loan-repayment-calculator/v2.1.0.json"  # CQ-10: GT7/GT8 정정본 포함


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


@pytest.mark.parametrize("target", [LOAN_RECALC_TARGET, LOAN_V21_TARGET])
def test_c5_loan_gt_tolerances_one_won(target):
    tol = _tolerances(GT_DIR / target)
    # 재산정 완료(2026-12-17): 모든 필드 허용오차가 1원 이하(GT4는 0원).
    over_one = {t for t in tol if t[1] > 1.0}
    assert over_one == set(), over_one
    assert ("tolerance", 1.0) in tol


def test_c5_compare_values_is_absolute_only():
    from modules.factory.parity import compare_values

    # 판정은 절대오차(diff <= tolerance)만 쓴다. rel_diff는 기록용이며 판정에 쓰이지 않는다.
    assert compare_values(100_000_000.0, 100_000_000.5, 1.0).passed is True
    assert compare_values(1.0, 2.5, 1.0).passed is False
    big = compare_values(1e12, 1e12 + 2, 1.0)
    assert big.passed is False  # 상대오차 2e-12여도 절대오차 2 > 1 이라 FAIL


def test_c5_d74_caveat_present_in_components_for_gt_calculators():
    src = COMPONENTS.read_text(encoding="utf-8")
    gt_slugs = ["severance-pay", "unemployment-benefit", "four-insurances", "연말정산_환급액_계산기", "loan-repayment-calculator"]
    for slug in gt_slugs:
        assert slug in src, slug
    assert "법정 절사 미적용" in src
    assert "_D74_SLUGS" in src


def test_d74_gating_list_is_exactly_gt_slugs():
    """D74 notice must be gated to exactly the 5 GT-holding slugs (no more, no less)."""
    src = COMPONENTS.read_text(encoding="utf-8")
    m = re.search(r"var _D74_SLUGS = \[(.*?)\];", src, re.S)
    assert m, "_D74_SLUGS array not found in components.js"
    slugs = re.findall(r'"([^"]+)"', m.group(1))
    expected = ["severance-pay", "unemployment-benefit", "four-insurances", "연말정산_환급액_계산기", "loan-repayment-calculator"]
    assert slugs == expected, (slugs, expected)
    assert "if (_D74_SLUGS.indexOf(CFG.slug) >= 0)" in src
    # notice push must sit inside the guard block
    guard_idx = src.index("if (_D74_SLUGS.indexOf(CFG.slug) >= 0)")
    push_idx = src.index('outputs.notices.push("본 계산 결과는 반올림')
    assert push_idx > guard_idx, "D74 notice push is not gated by _D74_SLUGS"


def test_c5_loan_gt_v21_has_eight_cases():
    import json
    data = json.loads((GT_DIR / LOAN_V21_TARGET).read_text(encoding="utf-8"))
    case_ids = [c["case_id"] for c in data["cases"]]
    assert len(case_ids) == 8
    assert "GT7_1억_1000%_30년" in case_ids
    assert "GT8_1억_5%_100년" in case_ids
