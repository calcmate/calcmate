# -*- coding: utf-8 -*-
"""D35(2026-12-13): 날짜형·CODE_BASED 계산기 Step 6 = 실제 script.js Node 실행 검증.

생성기는 호출되지 않는다(files 직접 전달). 운영 DB·_site·네트워크 미접근.
"""
import copy
import math
import shutil

import pytest

import modules.app_generator as AG
import modules.review_center as RC

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="Node.js 미설치")

SLUG = "four-insurances"          # CODE_BASED_SLUGS 소속
OUTS = {"a_out": "number", "b_out": "number"}


def _js(body):
    return "/* shared */ var GMIN = 15;\nwindow.computeResult = function(inputs){\n" + body + "\n};\n"


def _files(js):
    return {"index.html": "<html></html>", "style.css": "body{}", "script.js": js,
            "_formula_valid": True, "_formula_msg": "OK"}


def _calc(**extra):
    c = {"id": "c35", "slug": SLUG, "name": "d35",
         "input_schema": {"monthly_salary": "number"}, "output_schema": OUTS, "formula": ""}
    c.update(extra)
    return c


@pytest.fixture(autouse=True)
def no_generate(monkeypatch):
    def _boom(calc, cfg=None):
        raise AssertionError("files 가 주어졌는데 generate_calculator 가 호출됨")
    monkeypatch.setattr(AG, "generate_calculator", _boom)


def _step6(calc, js):
    res = RC.pre_build_qa(calc, {}, files=copy.deepcopy(_files(js)))
    return [r for r in res if r["step"] == 6][0]


# ── 판정 함수 ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("result,ok", [
    ({"a_out": 1, "b_out": 2.5}, True),
    ({"a_out": -560457, "b_out": 0}, True),           # 음수(추가 납부)도 정상
    ({"a_out": 0, "b_out": 0}, False),                # 전부 0
    ({"a_out": 1}, False),                            # 출력 누락
    ({"a_out": True, "b_out": 1}, False),             # bool 은 수치 아님
    ({"a_out": "1", "b_out": 1}, False),              # 문자열
    ({"a_out": math.inf, "b_out": 1}, False),
    ({"a_out": 1, "b_out": 1, "_error": "overflow"}, False),
    (None, False),
    ([1, 2], False),
])
def test_check_js_outputs(result, ok):
    assert RC._check_js_outputs(result, OUTS)[0] is ok


@pytest.mark.parametrize("day,word,number,ok", [
    ("2028-01-05", "정상체중", 1, True),
    ("2028-02-30", "정상체중", 1, False), ("20280105", "정상체중", 1, False), (20280105, "정상체중", 1, False), (None, "정상체중", 1, False),
    ("2028-01-05", "", 1, False), ("2028-01-05", " ", 1, False), ("2028-01-05", "undefined", 1, False), ("2028-01-05", 3, 1, False),
    ("2028-01-05", "정상체중", 0, False), ("2028-01-05", "정상체중", "1", False),
])
def test_check_js_outputs_date_and_text(day, word, number, ok):
    """AP-9.1: 날짜와 글자로 나오는 결과도 형식을 확인한다. 수가 모두 0이면 통과시키지 않는다."""
    outs = {"day": "date", "word": "string", "n": "number"}
    assert RC._check_js_outputs({"day": day, "word": word, "n": number}, outs)[0] is ok


def test_check_js_outputs_empty_schema_fails():
    assert RC._check_js_outputs({"x": 1}, {})[0] is False


# ── 대표 입력 ────────────────────────────────────────────────────────────────

def test_smoke_inputs_use_placeholders_and_extras():
    inp, miss = RC._smoke_inputs("loan-repayment-calculator",
                                 {"principal": "number", "annual_rate": "number", "term_years": "number"})
    assert miss == [] and inp["principal"] > 0 and inp["term_years"] > 0
    inp, miss = RC._smoke_inputs(SLUG, {"monthly_salary": "number"})
    assert miss == [] and isinstance(inp["monthly_salary"], (int, float)) and inp["monthly_salary"] > 0


def test_smoke_inputs_report_unknown_fields():
    inp, miss = RC._smoke_inputs(SLUG, {"monthly_salary": "number", "zz_unknown": "number"})
    assert miss == ["zz_unknown"]


def test_every_code_based_db_input_is_resolvable():
    """CODE_BASED_SMOKE_INPUTS 에 등록한 slug 는 그 필드가 모두 해석된다."""
    for slug, extra in RC.CODE_BASED_SMOKE_INPUTS.items():
        _, miss = RC._smoke_inputs(slug, {k: "number" for k in extra})
        assert miss == [], slug


# ── pre_build_qa 통합 ───────────────────────────────────────────────────────

@needs_node
def test_step6_passes_on_real_js_numbers():
    js = _js('return {"a_out": inputs["monthly_salary"] * 0.045, "b_out": 7};')
    s = _step6(_calc(), js)
    assert (s["passed"], s["skipped"]) == (True, False)
    assert "실제 JS 계산" in s["detail"]


@needs_node
def test_step6_fails_when_compute_returns_null():
    s = _step6(_calc(), _js("return null;"))
    assert (s["passed"], s["skipped"]) == (False, False)


@needs_node
def test_step6_fails_on_nan_output():
    s = _step6(_calc(), _js('return {"a_out": 0/0, "b_out": 1};'))
    assert (s["passed"], s["skipped"]) == (False, False)


@needs_node
def test_step6_fails_on_js_exception():
    s = _step6(_calc(), _js('throw new Error("boom");'))
    assert (s["passed"], s["skipped"]) == (False, False)
    assert "실패" in s["detail"]


def test_step6_missing_inputs_is_blocking_skip():
    s = _step6(_calc(input_schema={"zz_unknown": "number"}), _js("return {};"))
    assert (s["passed"], s["skipped"], s.get("skip_reason")) == (False, True, "smoke_inputs_missing")


def test_step6_no_node_is_blocking_skip(monkeypatch):
    monkeypatch.setattr(RC, "_node_compute", lambda js, inp: ("no_node", "Node.js 미설치"))
    s = _step6(_calc(), _js("return {};"))
    assert (s["passed"], s["skipped"], s.get("skip_reason")) == (False, True, "node_unavailable")


def test_new_skip_reasons_are_not_gate_exceptions():
    """새 skip_reason 은 CQ-05 게이트의 비차단 예외가 아니다(SKIP = 차단)."""
    from api.services.calculator_service import evaluate_build_qa_gate
    base = [{"step": n, "passed": True, "skipped": False} for n in range(1, 11) if n != 6]
    for reason in ("smoke_inputs_missing", "node_unavailable"):
        steps = base + [{"step": 6, "passed": False, "skipped": True, "skip_reason": reason}]
        for absent in (True, False):
            ok, _ = evaluate_build_qa_gate(steps, snapshot_dir_absent=absent)
            assert ok is False, (reason, absent)
