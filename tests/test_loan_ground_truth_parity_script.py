# -*- coding: utf-8 -*-
"""tests/test_loan_ground_truth_parity_script.py — CQ-12 loan_ground_truth_parity.py v2 판정 검증

loan_ground_truth_parity.py의 기대값 parity([5]~[6])는 등록된 v2 suite(gt-loan-repayment-v2, 6건)로
판정하고, 그 결과와 pytest 반환 코드가 최종 종료 판정에 반영되는지 확인한다.
main()은 pytest 재실행·산출물 작성·포트 확인을 하므로 호출하지 않고, 판정 함수만 검증한다.
DB·설정은 사용하지 않는다.
"""
import copy
import dataclasses
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import loan_ground_truth_parity as lgp  # noqa: E402
from modules.factory.engine import CalculationContext  # noqa: E402
from modules.factory.engine.adapters import MortgageMathAdapter  # noqa: E402
from modules.factory.semantics import CalculationSemantics  # noqa: E402

V2_CASE_IDS = [
    "GT1_1억_5%_30년",
    "GT2_1천만_6%_1년",
    "GT3_5천만_15%_5년",
    "GT4_1200만_0%_1년",
    "GT5_3억_4.5%_40년",
    "GT6_1조_5%_30년",
]


def _engines():
    sem = CalculationSemantics(calculator_id="loan-repayment-calculator", version="1.0.0")
    return MortgageMathAdapter(), MortgageMathAdapter(), sem, CalculationContext()


def _variant(suite, cases=None, **changes):
    """원본 suite를 건드리지 않고 사례를 깊은 복사한 변형 suite를 만든다."""
    new_cases = copy.deepcopy(suite.cases if cases is None else cases)
    return dataclasses.replace(suite, cases=new_cases, **changes)


@pytest.fixture
def v2_suite():
    return lgp.load_v2_suite()


@pytest.fixture
def no_parity_run(monkeypatch):
    """fail-closed 거부 시 parity가 실행되지 않아야 한다."""
    def _fail(*a, **k):
        raise AssertionError("fail-closed 대상인데 run_parity_test가 호출됨")
    monkeypatch.setattr(lgp, "run_parity_test", _fail)


# ── v2 정상 판정 ────────────────────────────────────────────────
def test_v2_suite_is_registered_suite(v2_suite):
    assert v2_suite.suite_id == lgp.GT_V2_SUITE_ID == "gt-loan-repayment-v2"
    assert lgp.GT_V2_EXPECTED_CASES == 6
    assert [c.case_id for c in v2_suite.cases] == V2_CASE_IDS


def test_v2_six_cases_pass(v2_suite):
    ref, prod, sem, ctx = _engines()
    ok, report, gate = lgp.evaluate_v2_parity(v2_suite, ref, prod, sem, ctx)
    assert report.total_cases == 6
    assert report.passed_cases == 6
    assert report.failed_cases == 0 and report.error_cases == 0
    assert report.overall_status() == lgp.ParityStatus.PASS
    assert gate.status == lgp.GateStatus.PASS
    assert ok is True


# ── fail-closed 거부 ────────────────────────────────────────────
@pytest.mark.parametrize("quarantined", ["GT7_1억_1000%_30년", "GT8_1억_5%_100년"])
def test_rejects_quarantined_case(v2_suite, no_parity_run, quarantined):
    bad = _variant(v2_suite)
    bad.cases[-1].case_id = quarantined
    with pytest.raises(RuntimeError, match="격리 대상"):
        lgp.evaluate_v2_parity(bad, *_engines())


def test_rejects_case_count_mismatch(v2_suite, no_parity_run):
    bad = _variant(v2_suite, cases=v2_suite.cases[:5])
    with pytest.raises(RuntimeError, match="사례 5건"):
        lgp.evaluate_v2_parity(bad, *_engines())


def test_rejects_duplicate_case_id(v2_suite, no_parity_run):
    bad = _variant(v2_suite)
    bad.cases[1].case_id = bad.cases[0].case_id
    with pytest.raises(RuntimeError, match="중복"):
        lgp.evaluate_v2_parity(bad, *_engines())


@pytest.mark.parametrize("value", [0.000001, None, 1])
def test_rejects_non_string_currency_unit(v2_suite, no_parity_run, value):
    bad = _variant(v2_suite)
    if value is None:
        del bad.cases[2].inputs["currency_unit"]
    else:
        bad.cases[2].inputs["currency_unit"] = value
    with pytest.raises(RuntimeError, match="currency_unit"):
        lgp.evaluate_v2_parity(bad, *_engines())


def test_rejects_other_suite_id(v2_suite, no_parity_run):
    bad = _variant(v2_suite, suite_id="gt-loan-repayment-v1")
    with pytest.raises(RuntimeError, match="suite_id"):
        lgp.evaluate_v2_parity(bad, *_engines())


def test_variants_do_not_mutate_registered_suite(v2_suite):
    bad = _variant(v2_suite)
    bad.cases[0].case_id = "GT7_1억_1000%_30년"
    bad.cases[0].inputs["currency_unit"] = 1
    again = lgp.load_v2_suite()
    assert [c.case_id for c in again.cases] == V2_CASE_IDS
    assert all(c.inputs["currency_unit"] == "0.000001" for c in again.cases)


# ── parity 실패 → parity_ok False ───────────────────────────────
def test_parity_mismatch_gives_parity_not_ok(v2_suite):
    bad = _variant(v2_suite)
    bad.cases[0].expected_outputs["monthly_payment"] += 1000
    ok, report, gate = lgp.evaluate_v2_parity(bad, *_engines())
    assert report.failed_cases >= 1
    assert report.overall_status() != lgp.ParityStatus.PASS
    assert gate.status != lgp.GateStatus.PASS
    assert ok is False


# ── 최종 판정: all_passed and parity_ok and tests_ok ──────────────
@pytest.mark.parametrize("all_passed,parity_ok,loan_rc,factory_rc,expected", [
    (True, True, 0, 0, True),
    (False, True, 0, 0, False),
    (True, False, 0, 0, False),
    (True, True, 1, 0, False),
    (True, True, 0, 1, False),
    (True, True, 5, 0, False),
    (True, True, 0, 2, False),
])
def test_final_success_requires_all(all_passed, parity_ok, loan_rc, factory_rc, expected):
    assert lgp.final_success(all_passed, parity_ok, loan_rc, factory_rc) is expected


def test_final_success_accepts_pytest_exitcode_enum():
    """pytest.main은 ExitCode(IntEnum)를 돌려준다."""
    assert lgp.final_success(True, True, pytest.ExitCode.OK, pytest.ExitCode.OK) is True
    assert lgp.final_success(True, True, pytest.ExitCode.TESTS_FAILED, pytest.ExitCode.OK) is False
