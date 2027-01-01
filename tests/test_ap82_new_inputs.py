# -*- coding: utf-8 -*-
"""AP-8.2: 4대보험(비과세 금액·나이·65세 이후 새 취업)과 실업급여(하루 근무시간·그만둔 이유)의 새 입력.

금액 정답은 계약(docs/contract_schema)의 test_cases가 맡는다. 여기서는 기본값이면 종전과 같은지,
계산하지 않는 경우와 안내가 맞는지, 운영 표시 정의가 엔진과 맞는지를 본다."""
import pytest

from _ap87_pages import CFG, calculators
from modules import app_generator as AG, page_display as PD
from modules.engine_parity import _run_node_cases
from modules.registry_loader import invalidate, load_registry

FI, UB = "four-insurances", "unemployment-benefit"


@pytest.fixture(autouse=True)
def _asof(monkeypatch):
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2027-01-01")
    invalidate()


def _run(slug, cases):
    js = AG.generate_js(load_registry()[slug], {})
    return [r["out"] for r in _run_node_cases(js, cases, keep_private=True)]


def test_defaults_keep_the_old_result():
    base = [{"monthly_salary": x} for x in (1000, 300000, 3000000, 7000000, 200000000)]
    assert _run(FI, base) == _run(FI, [{**b, "nontaxable": 0, "age": 0, "hired_after_65": 0} for b in base])
    base = [{"avg_daily_wage": w, "age": a, "employment_months": m, "separation_date": d}
            for w in (50000, 115000, 150000) for a in (35, 50) for m in (3, 24, 120)
            for d in ("", "2025-12-31", "2026-12-31", "2027-03-01")]
    assert _run(UB, base) == _run(UB, [{**b, "daily_work_hours": 8, "separation_reason": 3} for b in base])


def test_nontaxable_not_below_salary_is_not_calculated():
    for nontaxable in (3000000, 3000001):
        out = _run(FI, [{"monthly_salary": 3000000, "nontaxable": nontaxable}])[0]
        assert out["_no_taxable"] == 1 and out["total"] == 0 and "비과세" in out["notices"][0]
    assert _run(FI, [{"monthly_salary": 3000000, "nontaxable": -1}]) == [None]


def test_age_rules_are_explained():
    a, b, c, d = _run(FI, [{"monthly_salary": 3000000, "age": 60}, {"monthly_salary": 3000000, "age": 17},
                           {"monthly_salary": 3000000, "age": 65, "hired_after_65": 1},
                           {"monthly_salary": 3000000, "hired_after_65": 1}])
    assert a["national_pension"] == 0 and any("제8조제1항" in n for n in a["notices"])
    assert b["national_pension"] == 150000 and any("제8조제2항" in n for n in b["notices"])
    assert c["employment_insurance"] == 0 and any("제10조제3항" in n for n in c["notices"])
    assert d["employment_insurance"] == 30000 and d["_hired_ignored"] == 1      # 나이가 없으면 반영하지 않고 알린다


def test_separation_reason_changes_the_notice_only():
    base = {"avg_daily_wage": 115000, "age": 35, "employment_months": 24}
    own, company = _run(UB, [{**base, "separation_reason": 2}, {**base, "separation_reason": 1}])
    assert any("제58조" in n and "스스로 그만둔" in n for n in own["notices"])
    assert not any("스스로 그만둔" in n for n in company["notices"])
    assert {k: v for k, v in own.items() if k != "notices"} == {k: v for k, v in company.items() if k != "notices"}


def test_work_hours_move_the_floor_only():
    short, full = _run(UB, [{"avg_daily_wage": 200000, "age": 35, "employment_months": 24, "daily_work_hours": h} for h in (4, 8)])
    assert short["_daily_min"] * 2 == full["_daily_min"] and short["_daily_max"] == full["_daily_max"]
    assert short["daily_benefit"] == full["daily_benefit"]


@pytest.mark.parametrize("slug", [FI, UB])
def test_operating_definition_matches_the_engine(slug):
    c = calculators()[slug]
    files = AG.generate_calculator(c, CFG)
    assert PD.engine_problems(PD.load_display(slug), AG._input_schema(c), files["script.js"]) == []


def test_registry_entry_builds_js_but_not_a_page():
    entry = load_registry()[FI]                      # 입출력 항목이 없다
    assert "SM_PAGE" in AG.generate_js(entry, {})
    with pytest.raises(PD.PageDisplayError):
        AG.generate_html(entry, CFG)
