# -*- coding: utf-8 -*-
"""자동차 취득세 계산 회귀 시험(AP-9.1). 배포된 script.js를 Node로 실행한다.

정답은 계산기 코드를 보지 않은 별도 에이전트의 계산과 같다(docs/calculator_factory/AP-9.1_4묶음_정답_초안.json).
"""
import copy
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from modules import engine_parity as EP
from scripts.verify_engine_parity_gt import verify_car_tax

SLUG = "자동차_취등록세_계산기"
ROOT = Path(__file__).resolve().parent.parent
JS = (ROOT / "data" / "workspace" / "_site" / SLUG / "script.js").read_text(encoding="utf-8")
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0 if shutil.which("node") else False
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")
KIND = {"car": 1, "light": 2, "biz": 3, "van": 4, "moto_small": 5, "truck": 6, "special": 6, "biz_truck": 7, "light_cargo": 8, "moto_big": 9}


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator(SLUG, cases)
    assert meta.get("ok") is True, meta
    return results


def _in(price=40000000, kind=1, eco=0, kids=0, std=0, vat=2):
    return {"car_price": price, "car_type": kind, "eco_type": eco, "children": kids, "standard_price": std, "vat_type": vat}


def test_confirmed_answers():
    cases = json.loads((ROOT / "docs/calculator_factory/AP-9.1_4묶음_정답_초안.json").read_text(encoding="utf-8"))[SLUG]
    assert len(cases) == 45
    inputs = []
    for c in cases:
        i = c["inputs"]
        inputs.append(_in(i["price"], 10 if i.get("seats7") else KIND[i["kind"]], {"electric": 1, "hydrogen": 2}.get(i.get("eco"), 0),
                          min(3, i.get("kids", 0)), i.get("std", 0), 1 if i.get("vat") else 2))
    for case, out in zip(cases, _run(inputs)):
        e = case["expected"]
        assert (out["tax_base"], out["standard_acquisition_tax"], out["exemption_amount"], out["acquisition_tax"]) \
            == (e["base"], e["standard"], e["exemption"], e["tax"]), case


def test_answers_recompute():
    results = verify_car_tax()
    assert len(results) == 61
    assert [r for r in results if not r[3]] == []


@pytest.mark.parametrize("inputs", [{}, _in(0), _in(-1), _in(kind=0), _in(kind=11), _in(eco=3), _in(kids=1), _in(vat=3), _in(std=-1)])
def test_invalid_inputs_return_none(inputs):
    assert _run([inputs]) == [None]


def test_only_the_largest_exemption_is_used():
    ev, kids, both = _run([_in(eco=1), _in(kids=3), _in(eco=1, kids=3)])
    assert (ev["exemption_amount"], kids["exemption_amount"]) == (900000, 1400000)
    assert both["exemption_amount"] == 1400000 and both["_overlap_case"] == 1


def test_full_exemption_over_two_million_pays_fifteen_percent():
    at, over = _run([_in(40000000, 4, kids=3), _in(50000000, 4, kids=3)])
    assert at["acquisition_tax"] == 0 and at["_part_limit"] == 0
    assert over["acquisition_tax"] == 375000 and over["_part_limit"] == 1


def test_standard_price_is_used_when_higher():
    low, high = _run([_in(10000000, std=9000000), _in(10000000, std=12000000)])
    assert low["tax_base"] == 10000000 and high["tax_base"] == 12000000 and high["_standard_case"] == 1


def test_ignored_choices_are_shown():
    moto, hydrogen, biz = _run([_in(4000000, 5, eco=1), _in(40000000, 5, eco=2), _in(30000000, 3, kids=3)])
    assert moto["_eco_ignored"] == hydrogen["_eco_ignored"] == 1 and moto["exemption_amount"] == hydrogen["exemption_amount"] == 0
    assert biz["_children_ignored"] == 1 and biz["exemption_amount"] == 0


LINE = re.search(r"var RULES = (\{\"free_price\"[^\n]*)", JS)
NUMBERS = [(LINE.start(1) + m.start(1), m.group(1)) for m in re.finditer(r": (\d+)(?=[,}])", LINE.group(1))]


def test_every_number_is_listed():
    assert len(NUMBERS) == 20  # 면세점, 200만원, 85%, 세율 10, 전기, 다자녀 50%, 경차, 수소, 수소 화물, 다자녀 한도 2


@pytest.mark.parametrize("pos, num, changed", [(p, n, c) for p, n in NUMBERS
                                               for c in ((str(int(n) + 1), str(int(n) - 1)) if int(n) < 100 else (str(int(n) * 11 // 10), str(int(n) * 9 // 10)))])
def test_any_changed_number_is_caught(pos, num, changed):
    js = JS[:pos] + changed + JS[pos + len(num):]
    assert EP.evaluate_engine_parity(SLUG, js)["status"] == EP.MISMATCH


def test_missing_rates_stop_the_build():
    from modules.app_generator import _car_tax_js
    from modules.registry_loader import load_registry
    good = load_registry()[SLUG]["acquisition_tax_rules"]
    _car_tax_js(good)
    for key in good:
        with pytest.raises(ValueError, match="자동차 취득세"):
            _car_tax_js({k: v for k, v in good.items() if k != key})
    short = copy.deepcopy(good)
    short["rates"].pop(9)
    with pytest.raises(ValueError, match="자동차 취득세"):
        _car_tax_js(short)
