# -*- coding: utf-8 -*-
"""육아휴직 급여 계산 회귀 시험. 배포된 script.js를 Node로 실행한다.

AP-9.1: 휴직 전체 기간의 합계. 고용보험법 시행령 제95조·제95조의3.
정답은 계산기 코드를 보지 않은 별도 에이전트의 계산과 같다(docs/calculator_factory/AP-9.1_4묶음_정답_초안.json).
"""
import json
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE_AVAILABLE = subprocess.run(["node", "--version"], capture_output=True).returncode == 0
pytestmark = pytest.mark.skipif(not NODE_AVAILABLE, reason="Node.js not installed")
KIND = {"general": 1, "both": 2, "single": 3}


def _run(cases):
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("육아휴직_급여_계산기", cases)
    assert meta.get("ok") is True, meta
    return results


def _in(wage=3000000, months=12, kind=1, spouse=0, **more):
    return {"monthly_wage": wage, "leave_months": months, "situation": kind, "spouse_months": spouse, **more}


def test_confirmed_answers():
    answers = json.loads((ROOT / "docs/calculator_factory/AP-9.1_4묶음_정답_초안.json").read_text(encoding="utf-8"))
    cases = answers["육아휴직_급여_계산기"]
    assert len(cases) == 32
    outs = _run([_in(c["inputs"]["monthly_wage"], c["inputs"]["months"], KIND[c["inputs"]["situation"]], c["inputs"]["spouse_months"]) for c in cases])
    for case, out in zip(cases, outs):
        assert out["total_benefit"] == case["expected"]["total"], case
        assert out["_monthly"] == case["expected"]["monthly"], case


def test_earlier_monthly_answers_still_hold():
    """한 달씩 계산하던 예전 정답 77건. 예전의 '6+6 적용'은 배우자도 오래 쉰 경우다."""
    cases = json.loads((ROOT / "tests/fixtures/parental_leave_monthly_cases.json").read_text(encoding="utf-8"))
    assert len(cases) == 77
    inputs = [_in(c["input"]["monthly_wage"], c["input"]["leave_month"], 2 if c["input"]["use_6plus6"] else 1,
                  18 if c["input"]["use_6plus6"] else 0, short_insured=int(c["input"]["insured_days"] < 180)) for c in cases]
    for case, out in zip(cases, _run(inputs)):
        got = 0 if out.get("_insured_excluded") else out["_monthly"][case["input"]["leave_month"] - 1]
        assert got == case["expected"], case


@pytest.mark.parametrize("inputs", [
    {}, _in(wage=0), _in(wage=-1), _in(months=0), _in(months=-1), _in(months=2.5), _in(months=19),
    _in(kind=2, spouse=-1), _in(kind=2, spouse=1.5), _in(kind=2, spouse=19), _in(kind=4),
])
def test_invalid_inputs_return_none(inputs):
    assert _run([inputs]) == [None]


def test_high_ceiling_covers_only_the_months_both_used():
    three, six, none = _run([_in(5000000, 6, 2, s) for s in (3, 6, 0)])
    assert three["_monthly"] == [2500000, 2500000, 3000000, 2000000, 2000000, 2000000]
    assert six["_monthly"] == [2500000, 2500000, 3000000, 3500000, 4000000, 4500000]
    assert none["_monthly"] == [2500000] * 3 + [2000000] * 3 and none["_spouse_case"] == 1
    assert three["_extra"] == 500000 and three["_both_part"] == 1


def test_child_over_eighteen_months_gets_the_regular_pay():
    a, b = _run([_in(5000000, 6, 2, 6, child_over=1), _in(5000000, 6)])
    assert a["total_benefit"] == b["total_benefit"] and a["_age_case"] == 1


def test_longer_than_twelve_months_needs_a_reason():
    no, two, three, single, disabled = _run([
        _in(months=13), _in(months=13, kind=2, spouse=2), _in(months=13, kind=2, spouse=3),
        _in(months=13, kind=3), _in(months=18, disabled_child=1)])
    for out in (no, two):
        assert out["_months_excluded"] == 1 and out["total_benefit"] == 0
    for out in (three, single, disabled):
        assert "_months_excluded" not in out and out["total_benefit"] > 0


def test_single_parent_ceiling_is_for_the_first_three_months():
    assert _run([_in(4000000, 7, 3)])[0]["_monthly"] == [3000000] * 3 + [2000000] * 3 + [1600000]


def test_parts_add_up():
    for out in _run([_in(2345678, m, k, 6) for m in (1, 3, 4, 7, 12) for k in (1, 2, 3)]):
        assert out["total_benefit"] == out["early_benefit"] + out["middle_benefit"] + out["late_benefit"] == sum(out["_monthly"])


def test_missing_basis_data_stops_the_build():
    from modules.app_generator import _parental_js
    from modules.registry_loader import load_registry
    good = load_registry()["육아휴직_급여_계산기"]["parental_leave_benefit"]
    assert "3000000" in _parental_js(good)
    for key in ("general", "special_6plus6", "single_parent", "max_months"):
        with pytest.raises(ValueError, match="육아휴직"):
            _parental_js({k: v for k, v in good.items() if k != key})
    with pytest.raises(ValueError, match="육아휴직"):
        _parental_js(None)
