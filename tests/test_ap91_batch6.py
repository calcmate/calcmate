# -*- coding: utf-8 -*-
"""AP-9.1 6묶음: 군인 전역일, BMI. 정답은 계산기와 따로 계산한 82건이다."""
import copy
import json
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

from modules import app_generator as AG
from modules.engine_parity import _run_node_cases
from modules.page_display import _holds, load_display
from modules.registry_loader import load_registry, load_registry_v3

ROOT = Path(__file__).resolve().parent.parent
MIL, BMI = "military-discharge-date", "bmi-calculator"
ANSWERS = json.loads((ROOT / "docs/calculator_factory/AP-9.1_6묶음_정답_초안.json").read_text(encoding="utf-8"))["cases"]
BEFORE = json.loads((ROOT / "tests/fixtures/ap91_batch6_previous_answers.json").read_text(encoding="utf-8"))
BRANCH = {"army": 1, "marine": 2, "navy": 3, "air_force": 4, "social_service": 5}


def inputs(c):
    """정답 파일의 영어 이름을 선택칸의 번호로 바꾼다."""
    i = dict(c["input"])
    if "branch" in i:
        i["branch"] = BRANCH[i["branch"]]
    if "sex" in i:
        i["sex"] = {"male": 1, "female": 2}[i["sex"]]
    return i


def run(slug, inputs_list, registry=None):
    """계산 결과 목록. 계산하지 않거나 화면이 '계산할 수 없음'을 보이면 None."""
    js = AG.generate_js((registry or load_registry())[slug], {})
    stop = load_display(slug)["result"].get("unavailable") or []
    out = []
    for r in _run_node_cases(js, inputs_list, keep_private=True):
        o = r.get("out") if r.get("ok") and not r.get("returned_null") else None
        out.append(None if not o or any(_holds(u["when"], o) for u in stop) else o)
    return out


@pytest.mark.parametrize("slug,count", [(MIL, 42), (BMI, 40)])
def test_independent_answers(slug, count):
    cases, wrong = ANSWERS[slug], []
    for c, o in zip(cases, run(slug, [inputs(c) for c in cases])):
        e = dict(c["expected"])
        if "error" in e or o is None:
            if ("error" in e) != (o is None):
                wrong.append((c, o))
            continue
        if "abdominal_obesity" in e:
            e["waist_result"] = "복부비만" if e.pop("abdominal_obesity") else "복부비만 아님"
        if {k: o[k] for k in e} != e:
            wrong.append((c, {k: o[k] for k in e}))
    assert len(cases) == count
    assert not wrong


@pytest.mark.parametrize("slug,count", [(MIL, 54), (BMI, 60)])
def test_previous_answers_stay_exactly_the_same(slug, count):
    cases = BEFORE[slug]
    assert len(cases) == count
    for c, o in zip(cases, run(slug, [inputs(c) for c in cases])):
        assert {k: o[k] for k in c["expected"]} == c["expected"], c["input"]


def test_every_start_day_ends_the_day_before_or_at_month_end():
    """입영일 1,500일을 모두 본다. 전역일 다음 날은 입영일과 같은 날짜이거나, 그런 날이 없는 달의 다음 달 1일이다."""
    days = [date(2024, 1, 1) + timedelta(days=n) for n in range(1500)]
    for o, s in zip(run(MIL, [{"enlistment_date": d.isoformat(), "branch": 1, "reference_date": "2027-01-02"} for d in days]), days):
        after = date.fromisoformat(o["discharge_date"]) + timedelta(days=1)
        months = (after.year - s.year) * 12 + after.month - s.month
        assert (after.day == s.day and months == 18) or (after.day == 1 and months == 19 and s.day > 28), s


def test_progress_is_100_only_from_the_last_day():
    base = {"enlistment_date": "2025-01-15", "branch": 1}
    before, last, after = run(MIL, [{**base, "reference_date": d} for d in ("2026-07-13", "2026-07-14", "2026-07-20")])
    assert (before["progress_pct"], before["remaining_days"], before["_capped_limit"]) == (99, 1, 1)
    assert (last["progress_pct"], last["remaining_days"], last["_left_text"]) == (100, 0, "오늘입니다")
    assert (after["progress_pct"], after["remaining_days"], after["_ended_case"]) == (100, -6, 1)


def test_period_still_shrinking_is_not_calculated():
    """단축이 끝나기 하루 전에 시작하면 계산하지 않고, 그날부터는 계산한다."""
    for branch, first in ((1, "2020-06-16"), (2, "2020-06-16"), (3, "2020-04-16"), (4, "2020-03-16"), (5, "2020-03-16")):
        day_before = (date.fromisoformat(first) - timedelta(days=1)).isoformat()
        a, b = run(MIL, [{"enlistment_date": d, "branch": branch, "reference_date": "2027-01-02"} for d in (day_before, first)])
        assert a is None and b["discharge_date"]


def test_social_service_uses_its_own_words():
    o = run(MIL, [{"enlistment_date": "2026-07-06", "branch": 5, "reference_date": "2027-01-02"}])[0]
    assert (o["_start_name"], o["_end_name"]) == ("소집일", "소집해제일")


@pytest.mark.parametrize("bad", [{"enlistment_date": ""}, {"enlistment_date": "2026-02-30"}, {"branch": 9},
                                 {"extra_days": -1}, {"extra_days": 1.5}, {"reference_date": "2027-13-01"}])
def test_bad_military_inputs(bad):
    assert run(MIL, [{"enlistment_date": "2026-07-06", "branch": 1, "reference_date": "2027-01-02", **bad}]) == [None]


def test_both_ends_of_the_normal_range_are_normal():
    """예전 범위는 아래쪽 끝이 저체중이거나 위쪽 끝이 실제보다 작았다. 키 100~220cm를 0.5cm마다 본다."""
    heights = [100 + n / 2 for n in range(241)]
    ranges = [(h, o["normal_min_kg"], o["normal_max_kg"]) for h, o in zip(heights, run(BMI, [{"height_cm": h, "weight_kg": 60} for h in heights]))]
    edges = [{"height_cm": h, "weight_kg": w} for h, a, b in ranges for w in (round(a - .1, 1), a, b, round(b + .1, 1))]
    grades = [o["grade"] for o in run(BMI, edges)]
    assert [grades[i:i + 4] for i in range(0, len(grades), 4)] == [["저체중", "정상체중", "정상체중", "비만전단계"]] * len(heights)


def test_grade_uses_the_value_before_rounding():
    o = run(BMI, [{"height_cm": 147, "weight_kg": 49.7}])[0]
    assert (o["bmi"], o["grade"], o["_near_case"], o["_near_cut"]) == (23, "정상체중", 1, 23)
    assert Fraction("49.7") / Fraction("1.47") ** 2 < 23


def test_waist_needs_sex():
    both, no_sex, no_waist = run(BMI, [{"height_cm": 170, "weight_kg": 65, **x} for x in (
        {"sex": 1, "waist_cm": 90}, {"sex": 0, "waist_cm": 90}, {"sex": 2})])
    assert (both["waist_result"], both["_waist_over"]) == ("복부비만", 1)
    assert (no_sex["waist_result"], no_sex["_sex_missing_case"]) == ("확인 안 함", 1)
    assert (no_waist["waist_result"], no_waist["_sex_missing_case"]) == ("확인 안 함", 0)


@pytest.mark.parametrize("slug,key,path", [
    (MIL, "service_rules", ("branches", 3, "months")), (MIL, "service_rules", ("branches", 5)),
    (MIL, "service_rules", ("branches", 1, "from")), (BMI, "bmi_rules", ("waist", "female")),
    (BMI, "bmi_rules", ("grades", 2, "below")), (BMI, "bmi_rules", ("grades",))])
def test_missing_registry_value_stops_the_build(slug, key, path, monkeypatch):
    registry = copy.deepcopy(load_registry())
    node = registry[slug][key]
    for p in path[:-1]:
        node = node[p]
    del node[path[-1]]
    monkeypatch.setattr(AG, "_registry", lambda: registry)
    with pytest.raises(ValueError, match="Registry"):
        AG.generate_js(registry[slug], {})


def test_registry_change_reaches_the_result(monkeypatch):
    registry = copy.deepcopy(load_registry())
    registry[MIL]["service_rules"]["branches"][1]["months"] = 15
    registry[BMI]["bmi_rules"]["grades"][1]["below"] = 24
    monkeypatch.setattr(AG, "_registry", lambda: registry)
    assert run(MIL, [{"enlistment_date": "2026-07-06", "branch": 1, "reference_date": "2027-01-02"}], registry)[0]["discharge_date"] == "2027-10-05"
    assert run(BMI, [{"height_cm": 170, "weight_kg": 68}], registry)[0]["grade"] == "정상체중"


def test_page_text_says_the_same_as_the_registry():
    """선택칸의 개월 수, 본문의 표, 적용되는 입영일은 글이라 계산값을 따라 바뀌지 않는다."""
    rules = load_registry()[MIL]["service_rules"]["branches"]
    rows = {c["slug"]: c for c in json.loads((ROOT / "config/ci_dryrun_calculators.json").read_text(encoding="utf-8"))}
    options = json.loads(rows[MIL]["input_schema"])["branch"].split(":", 1)[1].split(",")
    assert options == [f"{k}={r['name']} ({r['months']}개월)" for k, r in rules.items()]
    when = next(i["text"] for i in load_display(MIL)["criteria"]["items"] if i["label"] == "적용되는 입영일")
    for r in rules.values():
        d = date.fromisoformat(r["from"])
        assert r["name"] in when and f"{d.year}년 {d.month}월 {d.day}일부터" in when
    article = json.loads((ROOT / f"docs/calculator_factory/AP-9.1_본문_FAQ_교체안/{BMI}.json").read_text(encoding="utf-8"))["article_content"]
    grades, low = load_registry()[BMI]["bmi_rules"]["grades"], None
    for g in grades:
        high = g.get("below")
        span = " ".join(x for x in (f"{low} 이상" if low else "", f"{high} 미만" if high else "") if x)
        assert f"<tr><td>{span}</td><td>{g['name']}</td>" in article
        low = high


def test_military_uses_the_common_generator():
    from modules.app_factory import get_tier2b_spec
    entry = load_registry_v3()[MIL]
    assert "tier_subtype" not in entry and "html_source" not in entry
    assert get_tier2b_spec(MIL) is None


def test_smoke_inputs_cover_every_field():
    from modules.review_center import CODE_BASED_SLUGS, CODE_BASED_SMOKE_INPUTS
    rows = {c["slug"]: c for c in json.loads((ROOT / "config/ci_dryrun_calculators.json").read_text(encoding="utf-8"))}
    for slug in (MIL, BMI):
        assert slug in CODE_BASED_SLUGS
        assert set(CODE_BASED_SMOKE_INPUTS[slug]) == set(json.loads(rows[slug]["input_schema"]))
