# -*- coding: utf-8 -*-
"""CALCMATE-FACTORY-M4C-L2-STEP06-BOOL-A1-IMPLEMENTATION-01 — pre_build_qa Step 6 의 passed 는 실제 bool.

A-1 성공 규칙: execute_formula 가 예외 없이 끝나고, 결과가 dict 이며 항목이 1개 이상이고,
모든 값이 bool 이 아닌 int/float 이고 유한 수일 때만 passed=True. 그 밖에는 passed=False.

- 성공·실패 경로는 실제 pre_build_qa → 실제 formula_engine.execute_formula 를 거친다.
- 실제 엔진은 항상 round(float(...), 2) 를 돌려주므로 int/bool/str 결과값은 만들 수 없다.
  그 세 경우에만 execute_formula 의 반환값을 대역으로 바꾼다(Step 6 판정 코드는 실제 코드).
- 생성기는 호출되면 실패하는 대역(files=G1 전달), 운영 DB·_site·네트워크·git 미접근(레지스트리 YAML 읽기만).
"""
import copy

import pytest

import modules.app_generator as AG
import modules.formula_engine as FE
import modules.registry_loader as RL
import modules.review_center as RC
from modules.calc_webapp_pipeline import _qa_strict_pass

SLUG = "step06-bool-test"
G1 = {
    "index.html": '<html><input id="in_a"><div id="out_result"></div></html>',
    "style.css": "body{}",
    "script.js": "",
    "_formula_valid": True, "_formula_msg": "OK",
}


def _calc(formula, **extra):
    c = {"id": "calc_s6", "slug": SLUG, "name": "Step6 bool",
         "input_schema": {"a": {"type": "number", "label": "A", "default": 3}},
         "output_schema": {"result": {"label": "결과"}},
         "formula": formula}
    c.update(extra)
    return c


@pytest.fixture(autouse=True)
def no_generate(monkeypatch):
    calls = []

    def _boom(calc, cfg=None):
        calls.append(calc.get("slug"))
        raise AssertionError("files 가 주어졌는데 generate_calculator 가 호출됨")
    monkeypatch.setattr(AG, "generate_calculator", _boom)
    return calls


def _run(calc, files=None):
    return {r["step"]: r for r in RC.pre_build_qa(calc, {}, files=copy.deepcopy(G1) if files is None else files)}


def _step6(formula, **extra):
    return _run(_calc(formula, **extra))[6]


# ── 성공 ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("formula", [
    {"result": "a * 2"},          # dict 수식(실제 엔진)
    "a + 1",                      # 단일 식(실제 엔진)
    "a / 7",                      # 실수 결과(실제 엔진, 0.43 등)
])
def test_normal_formula_passed_is_true(formula):
    s = _step6(formula)
    assert s["passed"] is True and s["skipped"] is False
    assert s["detail"].startswith("✅ 계산 성공:")


def test_integer_result_value_passed_is_true(monkeypatch):
    monkeypatch.setattr(FE, "execute_formula", lambda f, i, o=None: {"result": 3})
    s = _step6("a")
    assert s["passed"] is True
    assert "계산 성공" in s["detail"] and "'result': 3" in s["detail"]


def test_float_result_value_passed_is_true(monkeypatch):
    monkeypatch.setattr(FE, "execute_formula", lambda f, i, o=None: {"result": 1.25, "other": -0.5})
    assert _step6("a")["passed"] is True


# ── 실패(실제 엔진) ──────────────────────────────────────────────────────────

@pytest.mark.parametrize("formula,detail_prefix", [
    ({}, "계산 결과 이상: {}"),                       # 빈 dict
    ("b * 2", "계산 오류:"),                           # 미정의 변수
    ("pow(a, 2)", "계산 오류:"),                       # 허용되지 않는 함수
    ("a << 1", "계산 오류:"),                          # 허용되지 않는 연산자
    ("a / 0", "계산 오류:"),                           # 0 나누기
    ("", "계산 오류:"),                                # 빈 수식
])
def test_failure_and_exception_passed_is_false(formula, detail_prefix):
    s = _step6(formula)
    assert s["passed"] is False and s["skipped"] is False
    assert s["detail"].startswith(detail_prefix), s["detail"]


@pytest.mark.parametrize("formula", [
    "1e308 * 10 - 1e308 * 10",    # NaN
    "1e308 * 10",                 # +inf
    "-1e308 * 10",                # -inf
    {"result": "a * 2", "bad": "1e308 * 10"},   # 유한값과 비유한값 혼재
])
def test_non_finite_result_passed_is_false(formula):
    s = _step6(formula)
    assert s["passed"] is False and s["skipped"] is False
    assert s["detail"].startswith("계산 결과 이상:")


# ── 실패(숫자형이 아닌 결과값: 실제 엔진으로는 만들 수 없어 반환값만 대역) ─────────────

@pytest.mark.parametrize("value", [True, False, "12", None, [1], {"x": 1}])
def test_non_numeric_or_bool_result_value_passed_is_false(monkeypatch, value):
    monkeypatch.setattr(FE, "execute_formula", lambda f, i, o=None: {"result": value})
    s = _step6("a")
    assert s["passed"] is False
    assert s["detail"].startswith("계산 결과 이상:")


def test_non_dict_result_passed_is_false(monkeypatch):
    monkeypatch.setattr(FE, "execute_formula", lambda f, i, o=None: [("result", 1.0)])
    assert _step6("a")["passed"] is False


# ── 구조·회귀 ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("formula", [{"result": "a * 2"}, "a / 7", {}, "b", "a / 0", "", "1e308 * 10"])
def test_step6_passed_type_is_exactly_bool(formula):
    s = _step6(formula)
    assert type(s["passed"]) is bool and type(s["skipped"]) is bool


# D35(2026-12-13): 날짜형·CODE_BASED 계산기는 더 이상 SKIP 이 아니라 실제 script.js 를
# Node 로 실행해 판정한다(tests/test_d35_step6_real_js.py). 여기서는 script.js 가 비어 있으면
# 검증 불가 → FAIL(skipped=False) 인지만 확인한다.
def test_date_based_step6_empty_script_fails():
    s = _step6({"result": "a * 2"}, compute_type="date_based")
    assert s["skipped"] is False and s["passed"] is False
    assert "날짜형" in s["detail"] and "script.js" in s["detail"]


def test_code_based_step6_empty_script_fails():
    slug = sorted(RC.CODE_BASED_SLUGS)[0]
    s = _run(_calc({"result": "a * 2"}, slug=slug))[6]
    assert s["skipped"] is False and s["passed"] is False
    assert "CODE_BASED_SLUGS" in s["detail"] and "script.js" in s["detail"]


def test_tier2b_step6_still_skipped(monkeypatch):
    real = RL.load_registry_v3

    def _v3(force=False):
        d = dict(real(force=force))
        d[SLUG] = {"tier_subtype": "B"}
        return d
    monkeypatch.setattr(RL, "load_registry_v3", _v3)
    s = _step6({"result": "a * 2"})
    assert s["skipped"] is True and s["passed"] is False
    assert "Tier2-B" in s["detail"]


def test_files_given_no_regeneration_and_g1_unchanged(no_generate):
    g1 = copy.deepcopy(G1)
    before = copy.deepcopy(g1)
    s = _run(_calc({"result": "a * 2"}), files=g1)[6]
    assert s["passed"] is True
    assert no_generate == []
    assert g1 == before


def test_strict_pass_unchanged_rejects_dict_passed_accepts_bool_step6():
    s6 = _step6({"result": "a * 2"})
    assert _qa_strict_pass([s6]) is True                                    # Step 6 은 더 이상 차단 사유 아님
    assert _qa_strict_pass([dict(s6, passed={"result": 6.0})]) is False      # dict passed 는 계속 거부
    assert _qa_strict_pass([dict(s6, passed={})]) is False
    assert _qa_strict_pass([dict(s6, skipped=True)]) is False                # SKIPPED 거부 유지


def test_full_result_still_blocked_by_other_skips():
    """Step 6 수정은 자동 경로 개방을 뜻하지 않는다: 최초 생성(Step 8) SKIPPED 는 그대로이고,
    표준 경로 script.js 공백은 M4C D5 7-d 에 따라 FAIL."""
    results = RC.pre_build_qa(_calc({"result": "a * 2"}), {}, files=copy.deepcopy(G1))
    by = {r["step"]: r for r in results}
    assert by[6]["passed"] is True
    assert by[7]["passed"] is False and by[7]["skipped"] is False
    assert by[8]["skipped"] is True and by[8]["skip_reason"] == "no_prior_snapshot"
    assert _qa_strict_pass(results) is False
