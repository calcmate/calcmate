# -*- coding: utf-8 -*-
"""tests/test_irp_tax_credit_compute.py — STEP IRP-04

연금저축·IRP 세액공제 계산기(slug=연금저축_irp_세액공제_계산기)의 계산 로직을
검증한다. IRP-01~03에서 확정된 공식(소득세법 제59조의3 기준: 연금저축 600만원/
합산 900만원 한도, 총급여 5,500만원 기준 15%/12% 세액공제율, "연소득×12%" cap은
실재하지 않는 조건이므로 완전 제거)이 modules.app_generator._compute_js()의
slug 격리 분기(unemployment-benefit과 동일한 패턴)에 정확히 반영됐는지 확인한다.

기존 test_step28_193_car_tax_compute.py와 동일한 안전 설계: 순수 dict(fake calc)를
generate_js()에 전달하고, 실제 생성된 JS 번들을 Node.js로 직접 실행해 결과만
확인한다 — DB read/write, Registry 쓰기, 실제 배포 어느 것도 호출하지 않는다.
(단, _compute_js() 내부에서 slug로 Registry v3의 compute_rules를 읽으므로 실제
Registry 파일의 IRP 항목 — 이번 STEP에서 legal_refs/compute_rules를 추가한 그
항목 — 을 읽기 전용으로 참조한다.)
"""
import json
import subprocess
import sys
import tempfile
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

SLUG = "연금저축_irp_세액공제_계산기"

CALC = {
    "slug": SLUG,
    "name": "연금저축·IRP 세액공제 계산기",
    "input_schema": {"annual_income": "number", "pension_contribution": "number", "irp_contribution": "number"},
    "output_schema": {"deductible_amount": "number", "estimated_tax_credit": "number"},
    "formula": {},
}


def _node_available() -> bool:
    try:
        subprocess.run(["node", "--version"], capture_output=True, timeout=5)
        return True
    except FileNotFoundError:
        return False


pytestmark = pytest.mark.skipif(not _node_available(), reason="Node.js 미설치 환경 — 스킵")

_DOM_STUB = (
    "globalThis.window = globalThis;\n"
    "globalThis.document = {\n"
    "  getElementById: function () { return null; },\n"
    "  querySelector: function () { return null; },\n"
    "  querySelectorAll: function () { return []; },\n"
    "  createElement: function () { return { classList: { add: function () {}, remove: function () {} }, style: {} }; },\n"
    "  addEventListener: function () {},\n"
    "  readyState: 'complete',\n"
    "};\n"
    "globalThis.addEventListener = function () {};\n"
    "globalThis.requestAnimationFrame = function () {};\n"
    "globalThis.localStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };\n"
    "globalThis.navigator = { userAgent: 'node-test' };\n"
    "globalThis.location = { pathname: '/test', href: 'http://localhost/test' };\n"
)


def _exec(js_src: str, inputs_json: str):
    harness = (
        _DOM_STUB + "\n" + js_src + "\n"
        + f"var out = window.computeResult({inputs_json});\n"
        + "process.stdout.write(JSON.stringify(out));\n"
    )
    fd, path = tempfile.mkstemp(suffix=".js")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        r = subprocess.run(["node", path], capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=10)
        assert r.returncode == 0, f"Node 실행 오류: {r.stderr}"
        out = r.stdout.strip()
        return json.loads(out) if out not in ("null", "") else None
    finally:
        try:
            os.unlink(path)
        except Exception:
            pass


def _run(annual_income, pension_contribution, irp_contribution):
    from modules.app_generator import generate_js

    js = generate_js(CALC, {})
    payload = json.dumps({
        "annual_income": annual_income,
        "pension_contribution": pension_contribution,
        "irp_contribution": irp_contribution,
    })
    return _exec(js, payload)


# ── A. 기본 계산 ──────────────────────────────────────────────
def test_a_basic_calculation():
    out = _run(50_000_000, 6_000_000, 3_000_000)
    assert out is not None
    assert out["deductible_amount"] == 9_000_000
    assert out["estimated_tax_credit"] == 1_350_000  # 9,000,000 * 0.15


# ── B. 연금저축 600만원 초과 → 600만원까지만 인정 ──────────────────
def test_b_pension_over_cap_is_clamped():
    out = _run(50_000_000, 8_000_000, 0)
    assert out["deductible_amount"] == 6_000_000


# ── C. 합산 900만원 초과 → 900만원까지만 인정 ──────────────────────
def test_c_combined_over_cap_is_clamped():
    out = _run(50_000_000, 6_000_000, 5_000_000)
    assert out["deductible_amount"] == 9_000_000


# ── D. 소득 기준 경계값(55,000,000원) ───────────────────────────
def test_d1_income_exactly_at_threshold_gets_15_percent():
    out = _run(55_000_000, 6_000_000, 3_000_000)
    assert out["estimated_tax_credit"] == 1_350_000  # 9,000,000 * 0.15


def test_d2_income_one_won_over_threshold_gets_12_percent():
    out = _run(55_000_001, 6_000_000, 3_000_000)
    assert out["estimated_tax_credit"] == 1_080_000  # 9,000,000 * 0.12


# ── E. 음수 입력 → validation 실패(Registry compute_rules 재사용) ───
@pytest.mark.parametrize("income,pension,irp", [
    (-1, 6_000_000, 3_000_000),
    (50_000_000, -1, 3_000_000),
    (50_000_000, 6_000_000, -1),
])
def test_e_negative_inputs_rejected(income, pension, irp):
    out = _run(income, pension, irp)
    assert out is None, "음수 입력은 Registry non_negative_inputs 규칙으로 거부돼야 한다"


# ── F. 0 입력은 허용(정상 케이스) ─────────────────────────────────
def test_f_zero_inputs_allowed():
    out = _run(0, 0, 0)
    assert out is not None
    assert out["deductible_amount"] == 0
    assert out["estimated_tax_credit"] == 0


# ── G. 과거 "연소득×12%" cap 제거 확인 ─────────────────────────────
def test_g_high_income_no_longer_capped_by_income_percentage():
    """고소득(1억원)이어도 900만원 한도까지 전액 인정돼야 한다 —
    옛 공식(min(..., 0.12*annual_income))이었다면 1억*0.12=12,000,000으로
    한도에 걸리지 않았겠지만, 이 케이스는 실제로 옛 공식이 잘못 만들던
    낮은 소득 구간(예: 5천만원 → 0.12*5000만=600만원으로 과소 계산되던 문제)의
    반대쪽도 함께 검증하기 위해 사용된 예시다. 핵심은 income 항이 deductible_amount
    산식에 전혀 등장하지 않는 것(세율에만 영향)이다."""
    out = _run(100_000_000, 6_000_000, 3_000_000)
    assert out["deductible_amount"] == 9_000_000
    assert out["estimated_tax_credit"] == 1_080_000  # income>55M → 0.12


def test_g2_old_bug_would_have_reduced_this_case():
    """옛 공식(min(700만, 합산, 0.12*연소득))이 남아있었다면 이 케이스에서
    0.12*40,000,000=4,800,000으로 잘못 축소됐을 것 — 새 공식은 900만원 그대로."""
    out = _run(40_000_000, 6_000_000, 3_000_000)
    assert out["deductible_amount"] == 9_000_000  # 옛 공식이면 4,800,000이 됐을 값


# ── H. 설명 문자열(_formula) 검증 ──────────────────────────────────
def test_h_formula_string_has_no_stale_wording_and_shows_actual_rate():
    out = _run(50_000_000, 6_000_000, 3_000_000)
    formula = out["_formula"]
    assert "700만" not in formula
    assert "연소득" not in formula or "12%" not in formula.replace("5,500만원", "")
    assert "15%" in formula
    assert "600만원" in formula
    assert "900만원" in formula


def test_h2_formula_string_shows_12_percent_for_high_income():
    out = _run(60_000_000, 6_000_000, 3_000_000)
    formula = out["_formula"]
    assert "12%" in formula
    assert "700만" not in formula
