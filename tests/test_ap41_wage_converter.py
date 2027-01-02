# -*- coding: utf-8 -*-
"""AP-4.1: 시급 월급 계산기. 정답은 제작하지 않은 에이전트가 명세만 보고 계산한 62건이다."""
import copy
import json
from pathlib import Path

import pytest

from modules import app_generator as AG
from modules import registry_loader as RL
from modules.engine_parity import _run_node_cases

ROOT = Path(__file__).resolve().parent.parent
SLUG = "hourly-monthly-wage"
CASES = json.loads((ROOT / "docs/calculator_factory/AP-4.1_시급월급_정답.json").read_text(encoding="utf-8"))["cases"]


def run(inputs_list, entry=None):
    # entry를 주면 그 값으로, 아니면 배포하는 코드 그대로 만든다
    js = AG._wage_convert_js(entry) if entry else AG.generate_js(RL.load_registry()[SLUG], {})
    return [r.get("out") if r.get("ok") and not r.get("returned_null") else None
            for r in _run_node_cases(js, inputs_list, keep_private=True)]


def one(**kw):
    return run([{"direction": 1, "amount": 12000, "weekly_hours": 40, "probation": 0, **kw}])[0]


def test_independent_answers():
    assert len(CASES) == 62
    wrong = []
    for c, o in zip(CASES, run([c["input"] for c in CASES])):
        got = {k: o[k] for k in c["expected"]}
        flags = {"below": o["_below_case"], "edge": o["_edge_case"]}
        if got != c["expected"] or flags != c["flags"]:
            wrong.append((c, got, flags))
    assert not wrong


def test_official_monthly_minimum():
    """최저임금위원회 연도별 최저임금 결정현황의 월급(209시간 기준)."""
    assert one(amount=10700)["monthly_wage"] == 2236300
    o = run([{"direction": 2, "amount": 2156880, "weekly_hours": 40, "probation": 0}], RL.load_registry(as_of="2026-12-31")[SLUG])[0]
    assert (o["min_monthly"], o["hourly_wage"], o["_below_case"], o["_year"]) == (2156880, 10320, 0, "2026")


def test_rounding_notices():
    """주 40시간이 아니면 월 기준시간의 반올림으로 생기는 차이를 숨기지 않는다."""
    down = one(amount=10700, weekly_hours=20)          # 104.29시간 → 104시간
    assert (down["monthly_wage"], down["_exact_monthly"], down["_round_down_case"]) == (1112800, 1115858, 1)
    assert one(weekly_hours=35)["_round_down_case"] == 0   # 182.5시간 → 183시간
    assert one()["_round_down_case"] == 0                  # 209시간은 고시에 있는 값


@pytest.mark.parametrize("bad", [
    {"direction": 0}, {"direction": 3}, {"amount": 0}, {"amount": -1}, {"amount": 10700.5}, {"amount": 1000000001},
    {"weekly_hours": 0}, {"weekly_hours": 0.99}, {"weekly_hours": 20.005}, {"weekly_hours": 169}, {"probation": 2},
])
def test_invalid_input_is_not_calculated(bad):
    assert one(**bad) is None


def test_over_forty_hours_shows_reason():
    o = one(weekly_hours=41)
    assert o["_hours_excluded"] == 1 and o["monthly_wage"] == 0
    assert one(weekly_hours=40).get("_hours_excluded") is None


def test_minimum_wage_is_shared_with_weekly_holiday():
    """최저임금을 두 곳에 적지 않는다. 주휴수당의 값을 기준일까지 그대로 따른다."""
    raw = RL._read_yaml(ROOT / "docs/registry_auto.yaml")[SLUG]
    assert "minimum_wage" not in raw and "10700" not in json.dumps(raw)
    for day, wage in (("2026-12-31", 10320), ("2027-01-01", 10700)):
        reg = RL.load_registry(as_of=day)
        assert reg[SLUG]["minimum_wage"] == reg["weekly-holiday-allowance"]["compute_rules"]
        assert reg[SLUG]["minimum_wage"]["min_wage"] == wage


def test_shared_values_do_not_leak_or_hide_missing():
    src = {"a": {"rules": {"x": 1}}, "b": {"shared_values": {"r": "a.rules", "none": "a.nothing.deep", "gone": "zzz.rules"}}}
    before = copy.deepcopy(src)
    out = RL._share_values(src)
    out["b"]["r"]["x"] = 9
    assert src == before and out["a"] is src["a"]
    assert "none" not in out["b"] and "gone" not in out["b"]


@pytest.mark.parametrize("key", ["min_wage", "min_wage_year", "min_weekly_hours", "max_weekly_hours"])
def test_missing_registry_value_stops(key):
    entry = copy.deepcopy(RL.load_registry()[SLUG])
    del entry["minimum_wage"][key]
    with pytest.raises(ValueError):
        AG._wage_convert_js(entry)


def test_missing_probation_rule_stops():
    entry = copy.deepcopy(RL.load_registry()[SLUG])
    del entry["wage_rules"]
    with pytest.raises(ValueError):
        AG._wage_convert_js(entry)


def test_year_is_text():
    """숫자로 넘기면 화면에 "2,027년"으로 나온다."""
    assert one()["_year"] == "2027"


def test_edge_amount_is_not_called_fine():
    o = one(direction=2, amount=1115000, weekly_hours=20)
    assert (o["_ok"], o["_edge_case"], o["_clear_ok"]) == (1, 1, 0)
    assert one()["_clear_ok"] == 1
    below = one(direction=2, amount=1955000, weekly_hours=35)      # 반올림하면 적고, 하지 않으면 적지 않다
    assert (below["_below_case"], below["_edge_case"], below["_clear_below"]) == (1, 1, 0)


def test_wrong_direction_is_pointed_out():
    for o in (one(amount=2508000), one(direction=2, amount=12000)):
        assert (o["_direction_check"], o["_clear_ok"], o["_clear_below"]) == (1, 0, 0)
    assert one()["_direction_check"] == 0 and one(amount=107000)["_direction_check"] == 0


def test_rounding_notice_is_not_shown_below_minimum():
    o = one(amount=10000, weekly_hours=20)
    assert (o["_below_case"], o["_round_down_case"]) == (1, 0)


def test_page_keeps_the_written_words():
    """자동 링크가 본문 낱말을 계산기 이름으로 바꾸지 않았는지 배포 파일로 확인한다."""
    page = (ROOT / "data/workspace/_site" / SLUG / "index.html").read_text(encoding="utf-8")
    assert "<td>기본급과 주휴수당</td>" in page
    assert 'class="sm-internal-link">주휴수당 계산기</a>를 쓰세요' in page


def test_shared_name_must_not_overwrite():
    with pytest.raises(ValueError):
        RL._share_values({"a": {"r": {"x": 1}}, "b": {"r": 1, "shared_values": {"r": "a.r"}}})
