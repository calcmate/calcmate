# -*- coding: utf-8 -*-
"""AP-7.8: 자동 작성이 참고하는 기준 자료에 AP-7.7에서 고친 옛 설명이 남아 있지 않다."""
import re
from pathlib import Path

import yaml

DOCS = Path(__file__).resolve().parent.parent / "docs"
SOURCES = sorted((DOCS / "registry").glob("*.yaml")) + sorted((DOCS / "legal_master").glob("*.yaml")) \
    + [DOCS / "legal_basis.master.yaml"]
WRONG = re.compile(r"촉진\s*대상(에서|이)?\s*(제외|아니)|두\s*번째(로)?\s*사용(하는)?\s*부모|부모\s*합산")


def _load(*parts):
    return yaml.safe_load(DOCS.joinpath(*parts).read_text(encoding="utf-8"))


def test_sources_have_no_corrected_errors():
    assert len(SOURCES) > 3
    for path in SOURCES:
        found = WRONG.search(path.read_text(encoding="utf-8"))
        assert not found, f"{path.name}: {found.group(0)}"


def test_leave_promotion_cites_paragraph_2():
    master = _load("legal_basis.master.yaml")["annual-leave-allowance"]["writer_note"]
    note = _load("legal_master", "labor.yaml")["labor_standards_act_60"]["writer_note"]
    for text in (master, note):
        assert "별도의 촉진 절차가 적용된다(제61조제2항)" in re.sub(r"\s+", " ", text)


def test_parental_special_applies_to_each_parent():
    flow = " ".join(_load("legal_master", "employment.yaml")["employment_insurance_act_70"]["calculation_flow"])
    ssot = _load("legal_basis.master.yaml")["육아휴직_급여_계산기"]["content_ssot"]
    story = " ".join(_load("registry", "employment.yaml")["육아휴직_급여_계산기"]["writer_context"]["calculation_story"])
    for text in (flow, ssot["items"][0]["exceptions"], story):
        assert "부모 각각의" in text


def test_motorcycle_rate_has_displacement_condition():
    text = (DOCS / "legal_master" / "tax.yaml").read_text(encoding="utf-8")
    assert "125cc 이하이거나" in text and "125cc 이하 또는 12kW 이하 기준" in text
