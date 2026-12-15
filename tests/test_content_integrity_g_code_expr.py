# -*- coding: utf-8 -*-
"""tests/test_content_integrity_g_code_expr.py — CALCMATE-BLOG-FORMULA-PRESENTATION-IMPLEMENT-01

G-CODE-EXPR: 블로그 raw 본문에 내부 계산식 표현(영문 snake_case 변수명, 함수 호출형,
파이썬 **)이 남으면 major로 차단하는지 검증한다. 실제 AI/DB/WP 호출 없음.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.content_integrity import check_g_code_expr, run_integrity_gates, _ALL_GATES


def _gates(fails):
    return {f["gate"] for f in fails}


# ── PASS: 사람이 읽는 정상 표현 ────────────────────────────────────────────

@pytest.mark.parametrize("body", [
    "<p>국민연금 = 기준소득월액 × 4.75%</p>",
    "<p>3,000,000 × 0.0475 = 142,500원</p>",
    "<p>총 공제액: <strong>142,500 + 107,850 + 14,171 + 27,000 = 291,521원</strong></p>",
    "<p>건강보험료는 월급의 3.595%이며, 장기요양보험료는 건강보험료의 13.14%입니다.</p>",
    "<p>BMI = 체중(kg) ÷ 키(m)²</p>",
    '<h2>계산 방법</h2><dl><dt>질문</dt><dd>답변 (예: 1년 이상 근무)</dd></dl>',
    '<p>자세한 내용은 <a href="https://www.nps.or.kr/some_path/page_view" target="_blank">국민연금공단</a>을 참고하세요.</p>',
    "<p>관련 기관: https://www.nhis.or.kr/nhis/policy_info_page 참고</p>",
])
def test_normal_presentation_passes(body):
    assert check_g_code_expr(body) == []


# ── FAIL: 내부 계산식 표현 ─────────────────────────────────────────────────

@pytest.mark.parametrize("body", [
    "<p>국민연금 = monthly_salary × 4.75%</p>",
    "<p>장기요양보험 = health_insurance × 13.14%</p>",
    "<p>BMI = weight_kg ÷ 키</p>",
    "<p>키(height_cm)를 입력합니다</p>",
    "<p>국민연금 = clamp(기준소득월액, 410000, 6590000) × 4.75%</p>",
    "<p>min(급여, 6590000)</p>",
    "<p>max(급여, 410000)</p>",
    "<p>BMI = 체중 / (키 ** 2)</p>",
])
def test_code_expression_is_major(body):
    fails = check_g_code_expr(body)
    assert _gates(fails) == {"G-CODE-EXPR"}
    assert all(f["grade"] == "major" for f in fails)


# ── 실제 노출 사례 fixture ──────────────────────────────────────────────

_WP604_FORMULA_SECTION = (
    "<h2>계산 방법</h2>\n"
    "<p>국민연금 = clamp(monthly_salary, 410000, 6590000) * 0.0475</p>\n"
    "<p>건강보험 = monthly_salary * 0.03595</p>\n"
    "<p>장기요양보험 = health_insurance * 0.1314</p>\n"
    "<p>고용보험 = monthly_salary * 0.009</p>\n"
)

_WP585_FAQ_ANSWER = (
    "<dl><dt>BMI는 어떻게 계산하나요?</dt>"
    "<dd>체질량지수(BMI)는 신체의 체중(kg)을 신장의 제곱(m²)으로 나누어 계산합니다. "
    "공식은 BMI = weight_kg / ((height_cm / 100) ** 2)입니다.</dd></dl>"
)


def test_real_case_wp604_blocked():
    fails = check_g_code_expr(_WP604_FORMULA_SECTION)
    assert _gates(fails) == {"G-CODE-EXPR"}
    detail = fails[0]["detail"]
    assert "monthly_salary" in detail and "clamp(" in detail


def test_real_case_wp585_blocked():
    fails = check_g_code_expr(_WP585_FAQ_ANSWER)
    assert _gates(fails) == {"G-CODE-EXPR"}
    assert "weight_kg" in fails[0]["detail"] and "**" in fails[0]["detail"]


# ── run_integrity_gates() 등록 확인 ──────────────────────────────────────

def test_registered_in_all_gates():
    assert "G-CODE-EXPR" in _ALL_GATES


def test_run_integrity_gates_reports_code_expr_as_failed():
    _, failed = run_integrity_gates(_WP604_FORMULA_SECTION, slug="four-insurances")
    code = [f for f in failed if f["gate"] == "G-CODE-EXPR"]
    assert len(code) == 1 and code[0]["grade"] == "major"


def test_run_integrity_gates_lists_code_expr_as_passed_for_clean_body():
    passed, failed = run_integrity_gates("<p>국민연금 = 기준소득월액 × 4.75%</p>", slug="four-insurances")
    assert "G-CODE-EXPR" in passed
    assert all(f["gate"] != "G-CODE-EXPR" for f in failed)
