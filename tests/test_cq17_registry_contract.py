# -*- coding: utf-8 -*-
"""CQ-17 Registry·생성기·운영 JS 계약 검사.

- Registry v3의 input_labels/output_labels/field_labels가 실제 입력·출력 키를 덮는지
- SM_CONFIG 입력·출력 키와 운영 JS의 inputs/out 키가 Registry와 일치하는지
- 생성기 JS(Registry 항목 기준)의 computeResult가 운영 _site JS와 동작 동일한지
"""
import json
import re
from pathlib import Path

import pytest

from deployed_snapshot import DEPLOYED_RATE_DATE, deployed_in

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "data" / "workspace" / "_site"
SLUGS = [
    "weekly-holiday-allowance",
    "육아휴직_급여_계산기",
    "자동차_취등록세_계산기",
    "freelancer-tax-3p3",
]


@pytest.fixture(autouse=True)
def _fixed_asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", DEPLOYED_RATE_DATE)
    from modules.registry_loader import invalidate
    invalidate()


def _sm_config(slug):
    html = (SITE / slug / "index.html").read_text(encoding="utf-8")
    m = re.search(r"window\.SM_CONFIG\s*=\s*(\{.*?\});", html, re.S)
    assert m, slug
    return json.loads(m.group(1))


def _engine(text):
    i = text.find("window.computeResult = function")
    j = text.find("\nwindow.SM_CTA_RULES = ", i)
    if j < 0:
        j = len(text)
    return re.sub(r"\s+", "", text[i:j])


@pytest.mark.parametrize("slug", SLUGS)
def test_registry_v3_contract_covers_inputs_outputs(slug):
    from modules.registry_loader import load_registry_v3
    entry = load_registry_v3().get(slug) or {}
    cfg = _sm_config(slug)
    sm_inputs = [x["name"] for x in cfg.get("inputs", [])]
    sm_outputs = [x["key"] for x in cfg.get("outputs", [])]
    assert set(entry.get("input_labels") or []) == set(sm_inputs), slug
    assert set(entry.get("output_labels") or []) == set(sm_outputs), slug
    labels = entry.get("field_labels") or {}
    assert all(k in labels and str(labels[k]).strip() for k in sm_inputs + sm_outputs), slug
    js = (SITE / slug / "script.js").read_text(encoding="utf-8")
    engine = _engine(js)
    read_keys = set(re.findall(r'inputs\["([^"]+)"\]', engine))
    out_keys = set(re.findall(r'out\["([^"]+)"\]\s*=', engine))
    assert read_keys == set(sm_inputs), slug
    assert out_keys == set(sm_outputs), slug


# AP-7.2: 프리랜서(소득 유형·지급일 입력)와 자동차(차종 6~8)는 생성기에만 반영됐고 배포본은 AP-7.3에서 재빌드한다.
# 배포본이 2027년 것이 되면 표시가 저절로 빠지고 일치를 요구한다. 배포본의 2026년 계산값은
# test_engine_parity_advisory.py::test_freelancer_deployed_js_matches_gt_without_new_inputs가 확인한다.
@pytest.mark.parametrize("slug", [
    pytest.param(s, marks=pytest.mark.xfail(strict=True, raises=AssertionError, reason="AP-7.3 재빌드 전"))
    if s in ("freelancer-tax-3p3", "자동차_취등록세_계산기") and deployed_in(2026) else s for s in SLUGS])
def test_generated_js_engine_matches_operating_site(slug):
    from modules.app_generator import generate_js
    from modules.registry_loader import load_registry
    reg = load_registry()
    generated = generate_js(reg[slug], {})
    operating = (SITE / slug / "script.js").read_text(encoding="utf-8")
    assert _engine(generated) == _engine(operating), slug


def test_weekly_four_week_input_from_registry_extra_inputs():
    from modules.app_generator import _input_schema, _effective_labels, generate_js
    from modules.registry_loader import load_registry
    reg = load_registry()["weekly-holiday-allowance"]
    calc = {"slug": "weekly-holiday-allowance",
            "input_schema": {"weekly_hours": "number", "hourly_wage": "number"}}
    assert _input_schema(calc)["four_week_hours"] == "number"
    assert "4주" in _effective_labels(calc)["four_week_hours"]
    assert reg["compute_rules"]["average_period_weeks"] == 4
    js = generate_js(reg, {})
    assert 'inputs["four_week_hours"]' in js


def test_weekly_min_wage_uses_registry_rate_schedule(monkeypatch):
    from modules.app_generator import generate_js
    from modules.registry_loader import load_registry, invalidate
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-18")
    invalidate()
    js26 = generate_js(load_registry()["weekly-holiday-allowance"], {})
    assert "10320" in js26 and "2026년 최저임금" in js26
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-01-01")
    invalidate()
    js27 = generate_js(load_registry()["weekly-holiday-allowance"], {})
    assert "10700" in js27 and "2027년 최저임금" in js27


def test_parental_registry_reference_date_and_constants():
    from modules.app_generator import generate_js
    from modules.registry_loader import load_registry
    reg = load_registry()
    plb = reg["육아휴직_급여_계산기"]["parental_leave_benefit"]
    assert plb["reference_date"] == "2026-09-18"
    assert plb["child_age_limit_months"] == 96
    assert plb["special_child_age_limit_months"] == 18
    extra = reg["육아휴직_급여_계산기"]["extra_inputs"]
    assert extra["child_age_months"]["type"] == "number"
    assert extra["both_parents_used"]["type"] == "boolean"
    tiers = plb["general"]["tiers"]
    assert [(t["max_month"], t["rate"], t["ceiling"]) for t in tiers] == [
        (3, 1.0, 2500000), (6, 1.0, 2000000), (None, 0.8, 1600000)
    ]
    assert plb["special_6plus6"]["monthly_ceilings"] == [2500000, 2500000, 3000000, 3500000, 4000000, 4500000]
    js = generate_js(reg["육아휴직_급여_계산기"], {})
    assert '"reference_date"' not in js
    assert "2500000" in js and "2000000" in js and "1600000" in js
