# -*- coding: utf-8 -*-
"""P0-2(2026-12-13): pre_build_qa 게이트 오탐 제거 회귀 테스트.

1) Step 8 상수 추출은 계산기별 computeResult 블록부터만 본다 — 공통 컴포넌트
   (components.js BMI 게이지 GMIN/GMAX)가 요율 변경으로 오탐되지 않는다.
2) DB formula를 쓰지 않는 slug 분기 계산기 3종이 CODE_BASED_SLUGS에 있다.
3) CODE_BASED_SLUGS의 모든 slug는 evidence가 있다(extract_checklist KeyError 방지).
"""
from modules import review_center as RC

_ASSETS = "/* components.js */\nvar GMIN = 15, GMAX = 40;\n"
_COMPUTE = (
    "window.computeResult = function(inputs){\n"
    "  var NP_RATE = 0.045;\n"
    "  var DAILY_MAX = 66000;\n"
    "  return {};\n"
    "};\n"
)


def test_extract_ignores_shared_component_constants():
    c = RC._extract_rate_constants(_ASSETS + _COMPUTE)
    assert "GMIN" not in c and "GMAX" not in c
    assert c == {"NP_RATE": "0.045", "DAILY_MAX": "66000"}


def test_extract_without_compute_marker_scans_whole_text():
    # Tier2-B index.html 등 computeResult 정의가 없는 입력은 기존대로 전체를 본다.
    assert RC._extract_rate_constants("var FOO_MAX = 3;") == {"FOO_MAX": "3"}
    assert RC._extract_rate_constants("") == {}
    assert RC._extract_rate_constants(None) == {}


def test_shared_component_change_alone_is_not_a_rate_change():
    old = "/* old components */\n" + _COMPUTE
    new = _ASSETS + _COMPUTE
    assert RC._extract_rate_constants(old) == RC._extract_rate_constants(new)


def test_real_rate_change_still_detected():
    old = _ASSETS + _COMPUTE
    new = _ASSETS + _COMPUTE.replace("0.045", "0.0475")
    assert RC._extract_rate_constants(old)["NP_RATE"] != RC._extract_rate_constants(new)["NP_RATE"]


def test_slug_branch_calculators_are_code_based():
    for slug in ("four-insurances", "연말정산_환급액_계산기", "육아휴직_급여_계산기"):
        assert slug in RC.CODE_BASED_SLUGS


def test_every_code_based_slug_has_evidence():
    for slug in RC.CODE_BASED_SLUGS:
        ev = RC.CODE_BASED_EVIDENCE.get(slug)
        assert ev, slug
        assert ev.get("formula_accuracy") and ev.get("rate_constant"), slug


def test_extract_checklist_does_not_raise_for_code_based():
    for slug in sorted(RC.CODE_BASED_SLUGS):
        items = RC.extract_checklist({"slug": slug, "formula": ""})
        ids = {i["id"] for i in items}
        assert {"formula_accuracy", "rate_constant"} <= ids, slug
