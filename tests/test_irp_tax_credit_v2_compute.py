# -*- coding: utf-8 -*-
"""tests/test_irp_tax_credit_v2_compute.py — IRP-24

irp-tax-credit-v2(신규 생성 계산기, 저장소 구조(IRP-23) 재현성 검증용)의 계산
로직을 검증한다. 소득세법 제59조의3 기준(연금저축 600만원/합산 900만원 한도,
총급여 5,500만원 기준 15%/12% 세액공제율)이 modules.app_generator._compute_js()의
slug 격리 분기(irp-tax-credit-v2)에 정확히 반영됐는지 확인한다.

기존 test_irp_tax_credit_compute.py/test_step28_193_car_tax_compute.py와 동일한
안전 설계: 순수 dict(fake calc)를 generate_js()에 전달하고, 실제 생성된 JS
번들을 Node.js로 직접 실행해 결과만 확인한다 — DB read/write, Registry 쓰기,
실제 배포 어느 것도 호출하지 않는다(단, _compute_js() 내부에서 slug로 Registry v3의
compute_rules를 읽으므로 실제 Registry 파일의 이 slug 항목을 읽기 전용으로 참조한다).
"""
import json
import subprocess
import sys
import tempfile
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8")

SLUG = "irp-tax-credit-v2"

CALC = {
    "slug": SLUG,
    "name": "IRP·연금저축 세액공제 모의계산기",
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


# ── Contract test_cases(build_contract) 재확인 ───────────────────
def test_contract_case_1():
    out = _run(40_000_000, 5_000_000, 3_000_000)
    assert out["deductible_amount"] == 8_000_000
    assert out["estimated_tax_credit"] == 1_200_000


def test_contract_case_2_pension_only_over_cap():
    out = _run(30_000_000, 7_000_000, 0)
    assert out["deductible_amount"] == 6_000_000
    assert out["estimated_tax_credit"] == 900_000


def test_contract_case_3_high_income():
    out = _run(60_000_000, 6_000_000, 3_000_000)
    assert out["deductible_amount"] == 9_000_000
    assert out["estimated_tax_credit"] == 1_080_000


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


# ── G. 연금저축만 납입 / IRP만 납입 / 조합 ─────────────────────────
def test_g1_pension_only():
    out = _run(40_000_000, 4_000_000, 0)
    assert out["deductible_amount"] == 4_000_000
    assert out["estimated_tax_credit"] == 600_000  # 4,000,000 * 0.15


def test_g2_irp_only():
    out = _run(40_000_000, 0, 4_000_000)
    assert out["deductible_amount"] == 4_000_000
    assert out["estimated_tax_credit"] == 600_000


# ── H. "연소득×12%" 식의 잘못된 cap이 존재하지 않음을 확인 ─────────
def test_h_no_income_percentage_cap_exists():
    """고소득(1억원)이어도 900만원 한도까지 전액 인정돼야 한다 — income 항이
    deductible_amount 산식에 전혀 등장하지 않는다(세율에만 영향)."""
    out = _run(100_000_000, 6_000_000, 3_000_000)
    assert out["deductible_amount"] == 9_000_000
    assert out["estimated_tax_credit"] == 1_080_000  # income>55M → 0.12


# ── I. 설명 문자열(_formula) 검증 ──────────────────────────────────
def test_i_formula_string_shows_actual_rate_and_caps():
    out = _run(50_000_000, 6_000_000, 3_000_000)
    formula = out["_formula"]
    assert "15%" in formula
    assert "600만원" in formula
    assert "900만원" in formula


def test_i2_formula_string_shows_12_percent_for_high_income():
    out = _run(60_000_000, 6_000_000, 3_000_000)
    formula = out["_formula"]
    assert "12%" in formula


# ── J. IRP-25 Gemini REVIEW #2 — 한도 초과 시 notices 안내 ──────────
# (재발 방지: 이 안내가 삭제/누락되면 아래 테스트가 즉시 실패해야 한다.)
def test_j1_pension_over_cap_shows_notice():
    """연금저축 납입액이 600만원을 초과하면 notices에 한도 초과 안내가 있어야 한다."""
    out = _run(50_000_000, 8_000_000, 0)
    assert any("600만원" in n and "초과" in n for n in out["notices"]), \
        f"연금저축 한도초과 안내 누락: {out['notices']}"


def test_j2_combined_over_cap_shows_notice():
    """연금저축+IRP 합산액이 900만원을 초과하면 notices에 합산 한도 초과 안내가 있어야 한다."""
    out = _run(50_000_000, 6_000_000, 5_000_000)
    assert any("900만원" in n and "초과" in n for n in out["notices"]), \
        f"합산 한도초과 안내 누락: {out['notices']}"


def test_j3_pension_at_exact_cap_no_notice():
    """정확히 한도값(600만원/900만원 이하)이면 초과 안내가 없어야 한다(오탐 방지)."""
    out = _run(50_000_000, 6_000_000, 3_000_000)  # 정확히 600만/합산 900만
    assert out["notices"] == [], f"한도 이내인데 불필요한 안내가 표시됨: {out['notices']}"


def test_j4_pension_over_cap_but_combined_under_cap_only_one_notice():
    """연금저축 단독은 한도 초과지만(600만→8백만 캡됨) 합산은 900만 이내인 경우
    연금저축 초과 안내만 표시되고 합산 초과 안내는 없어야 한다(과잉 알림 방지)."""
    out = _run(50_000_000, 8_000_000, 0)  # pension_capped=6M, combined_raw=6M(<=9M)
    notices = out["notices"]
    assert any("600만원" in n for n in notices)
    assert not any("900만원" in n and "합산" in n for n in notices)


def test_j5_both_over_cap_shows_both_notices():
    """연금저축도 600만원 초과, 합산도 900만원 초과인 경우 두 안내가 모두 표시돼야 한다."""
    out = _run(50_000_000, 8_000_000, 3_000_000)  # pension_capped=6M, combined_raw=9M(=cap, 초과 아님)
    # combined_raw = min(8M,6M)+3M = 6M+3M = 9M → 정확히 한도이므로 합산 초과는 아님(단독만 초과)
    notices = out["notices"]
    assert any("600만원" in n for n in notices)
    assert not any("900만원" in n and "합산" in n for n in notices)

    out2 = _run(50_000_000, 8_000_000, 4_000_000)  # combined_raw = 6M+4M = 10M(>9M) → 둘 다 초과
    notices2 = out2["notices"]
    assert any("600만원" in n for n in notices2)
    assert any("900만원" in n for n in notices2)


# ── K. IRP-25 Gemini REVIEW #1 — 법적 소득 기준 스코프 고정 ──────────
def test_k_income_field_is_wage_income_only_by_design():
    """소득세법 제59조의3의 15%/12% 판정 기준은 "총급여 5,500만원↓ 또는 종합소득
    4,500만원↓"(OR 조건)이다. 이 계산기는 입력 필드가 annual_income(총급여) 1개뿐이며
    종합소득금액 기준은 의도적으로 다루지 않는다 — 근로소득만 있는 급여소득자(연말정산
    대상)를 스코프로 하며, 이는 기존 READY IRP(연금저축_irp_세액공제_계산기)와 동일한
    스코프다(IRP-25 Gemini REVIEW #1 재검증 결론: 결함 아님, 의도된 범위).
    이 테스트는 그 결정을 고정한다 — input_schema에 종합소득 필드가 추가되면
    스코프가 바뀐 것이므로 이 테스트를 의도적으로 갱신해야 한다."""
    assert set(CALC["input_schema"].keys()) == {
        "annual_income", "pension_contribution", "irp_contribution",
    }
