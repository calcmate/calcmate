"""tests/test_loan_gt7_parity.py — Loan GT7 parity test: Reference Engine vs Production JS.

CALCMATE-LOAN-GT7-PRODUCTION-JS-ADAPTER-AND-PARITY-TEST-IMPLEMENTATION-01

검증 대상:
- Suite: gt-loan-repayment-v1 (v1.0.0)
- Case: GT7 (principal=100000000, annual_rate=1000.0, term_years=30)
- Fields: monthly_payment, total_payment, total_interest

Reference Engine: ReferenceEngineAdapter (mortgagemath 기반)
Production Engine: ProductionJSAdapter (실제 script.js의 window.computeResult)
"""
import json
from pathlib import Path

import pytest

from modules.factory.ground_truth.loader import load_suite
from modules.factory.parity import run_parity_test, ParityStatus
from modules.factory.engine.adapters import ReferenceEngineAdapter, ProductionJSAdapter
from modules.factory.semantics import CalculationSemantics, RoundingPolicy, RoundingMode
from modules.factory.engine import CalculationContext
from modules.factory.ground_truth import GroundTruthSuite


ROOT = Path(__file__).resolve().parent.parent
LOAN_GT_PATH = ROOT / "modules" / "factory" / "ground_truth" / "loan-repayment-calculator" / "v1.0.0.json"

# GT7 입력값으로 케이스 식별 (UUID는 로더 소스에 따라 다를 수 있음)
GT7_INPUTS = {
    "principal": 100000000,
    "annual_rate": 1000.0,
    "term_years": 30,
}

# Loan용 Semantics 구성 (RoundingPolicy 포함 — CQ-12 계약 반영)
LOAN_SEMANTICS = CalculationSemantics(
    calculator_id="loan-repayment-calculator",
    version="1.0.0",
    rounding=RoundingPolicy(
        mode=RoundingMode.HALF_UP,
        precision=0,  # 정수 원 단위
        apply_to=["monthly_payment"],
    ),
)


def _load_gt7_case():
    """GT suite에서 GT7 케이스만 로드 (입력값으로 식별)."""
    if not LOAN_GT_PATH.is_file():
        pytest.fail(f"Ground Truth file not found: {LOAN_GT_PATH}")

    suite = load_suite("loan-repayment-calculator", "v1.0.0")
    assert suite.suite_id == "gt-loan-repayment-v1", f"Unexpected suite_id: {suite.suite_id}"
    assert suite.version == "1.0.0", f"Unexpected version: {suite.version}"

    gt7_case = None
    for case in suite.cases:
        inputs = case.inputs
        if (inputs.get("principal") == GT7_INPUTS["principal"] and
            float(inputs.get("annual_rate")) == GT7_INPUTS["annual_rate"] and
            inputs.get("term_years") == GT7_INPUTS["term_years"]):
            gt7_case = case
            break

    if gt7_case is None:
        pytest.fail(f"GT7 case not found in suite with inputs: {GT7_INPUTS}")

    # 기대값 검증
    expected = gt7_case.expected_outputs
    assert "monthly_payment" in expected
    assert "total_payment" in expected
    assert "total_interest" in expected

    print(f"Loaded GT7 case: {gt7_case.id}")
    return gt7_case


def test_gt7_reference_vs_production_parity():
    """GT7 케이스에 대해 Reference Engine과 Production JS parity 테스트 실행."""
    gt7_case = _load_gt7_case()

    # Reference Engine: mortgagemath 기반
    reference_engine = ReferenceEngineAdapter()

    # Production Engine: 실제 script.js 실행
    production_engine = ProductionJSAdapter()

    # Context 및 파라미터
    context = CalculationContext()
    parameters = {}
    evidence = {}

    # Parity 테스트 실행 (단일 케이스)
    # run_parity_test는 suite를 받으므로 단일 케이스 suite 구성
    from modules.factory.ground_truth import GroundTruthSuite
    single_suite = GroundTruthSuite(
        suite_id="gt-loan-repayment-v1",
        calculator_id="loan-repayment-calculator",
        version="1.0.0",
        cases=[gt7_case],
    )

    report = run_parity_test(
        suite=single_suite,
        reference_engine=reference_engine,
        production_engine=production_engine,
        semantics=LOAN_SEMANTICS,
        parameters=parameters,
        evidence=evidence,
        context=context,
    )

    # 리포트 검증
    assert report.calculator_id == "loan-repayment-calculator"
    assert report.suite_id == "gt-loan-repayment-v1"
    assert report.reference_engine == "reference(mortgagemath)"
    assert report.production_engine == "production-js"
    assert report.total_cases == 1

    case_result = report.case_results[0]
    assert case_result.case_id == gt7_case.id

    # Reference와 Production 모두 성공해야 비교 가능
    assert case_result.reference_result is not None, "Reference engine result missing"
    assert case_result.production_result is not None, "Production engine result missing"
    assert case_result.reference_result.is_success(), f"Reference engine failed: {case_result.reference_result.errors}"
    assert case_result.production_result.is_success(), f"Production engine failed: {case_result.production_result.errors}"

    # 세 필드 모두 비교되었는지 확인
    field_names = {c.field_name for c in case_result.comparisons}
    required_fields = {"monthly_payment", "total_payment", "total_interest"}
    assert required_fields.issubset(field_names), f"Missing field comparisons: {required_fields - field_names}"

    # 비교 결과 출력 (리포트용)
    print("\n=== GT7 Parity Comparison Results ===")
    for comp in case_result.comparisons:
        print(f"  {comp.field_name}: ref={comp.reference_value}, prod={comp.production_value}, "
              f"tolerance={comp.tolerance}, diff={comp.difference}, passed={comp.passed}")

    # GT7은 QUARANTINED 상태이므로 FAIL이 예상됨 (total_payment, total_interest 약 100배 차이)
    # 하지만 monthly_payment는 일치할 것으로 예상됨
    monthly_comp = next(c for c in case_result.comparisons if c.field_name == "monthly_payment")
    total_payment_comp = next(c for c in case_result.comparisons if c.field_name == "total_payment")
    total_interest_comp = next(c for c in case_result.comparisons if c.field_name == "total_interest")

    # monthly_payment는 tolerance(100) 내에서 MATCH 예상
    assert monthly_comp.passed, f"monthly_payment mismatch: ref={monthly_comp.reference_value}, prod={monthly_comp.production_value}, diff={monthly_comp.difference}"

    # total_payment, total_interest는 MISMATCH 예상 (QUARANTINED 사유)
    # 이 테스트는 parity가 FAIL로 드러나는지 확인하는 것이 목적
    print(f"\nCase status: {case_result.status.value}")
    print(f"monthly_payment: {'PASS' if monthly_comp.passed else 'FAIL'} (diff={monthly_comp.difference})")
    print(f"total_payment: {'PASS' if total_payment_comp.passed else 'FAIL'} (diff={total_payment_comp.difference})")
    print(f"total_interest: {'PASS' if total_interest_comp.passed else 'FAIL'} (diff={total_interest_comp.difference})")

    # 케이스 전체는 FAIL이어야 함 (QUARANTINED 검증)
    assert case_result.status == ParityStatus.FAIL, f"Expected FAIL for GT7 (quarantined), got {case_result.status.value}"

    # 전체 리포트도 FAIL
    assert report.overall_status() == ParityStatus.FAIL, f"Expected overall FAIL, got {report.overall_status().value}"
    assert report.failed_cases == 1
    assert report.passed_cases == 0


def test_gt7_production_js_outputs_present():
    """Production JS가 세 필드를 모두 반환하는지 개별 검증 (파리티와 별도)."""
    gt7_case = _load_gt7_case()

    production_engine = ProductionJSAdapter()
    context = CalculationContext()
    parameters = {}
    evidence = {}

    # 단일 케이스 실행
    results = production_engine.calculate_batch(
        semantics=LOAN_SEMANTICS,
        inputs_list=[gt7_case.inputs],
        context=context,
        parameters=parameters,
        evidence=evidence,
    )

    assert len(results) == 1
    result = results[0]

    # 실행 성공 확인
    assert result.is_success(), f"Production JS failed: {result.errors}"

    # 세 필드 모두 존재하고 유한한 숫자인지 확인
    required_fields = ["monthly_payment", "total_payment", "total_interest"]
    for field in required_fields:
        assert field in result.outputs, f"Missing output field: {field}"
        value = result.outputs[field]
        assert isinstance(value, (int, float)), f"Field {field} is not numeric: {type(value)}"
        assert value == value and value != float('inf') and value != float('-inf'), f"Field {field} is non-finite: {value}"
        print(f"  {field}: {value}")

    # GT7 기대값과의 차이 기록 (참고용)
    expected = gt7_case.expected_outputs
    for field in required_fields:
        expected_val = expected[field]
        actual_val = result.outputs[field]
        diff = abs(expected_val - actual_val)
        print(f"  {field}: expected={expected_val}, actual={actual_val}, diff={diff}")


def test_gt7_reference_engine_outputs_present():
    """Reference Engine이 세 필드를 모두 반환하는지 개별 검증."""
    gt7_case = _load_gt7_case()

    reference_engine = ReferenceEngineAdapter()
    context = CalculationContext()
    parameters = {}
    evidence = {}

    result = reference_engine.calculate(
        semantics=LOAN_SEMANTICS,
        inputs=gt7_case.inputs,
        context=context,
        parameters=parameters,
        evidence=evidence,
    )

    assert result.is_success(), f"Reference engine failed: {result.errors}"

    required_fields = ["monthly_payment", "total_payment", "total_interest"]
    for field in required_fields:
        assert field in result.outputs, f"Missing output field: {field}"
        value = result.outputs[field]
        assert isinstance(value, (int, float)), f"Field {field} is not numeric: {type(value)}"
        print(f"  {field}: {value}")

    # 기대값과의 차이 기록
    expected = gt7_case.expected_outputs
    for field in required_fields:
        expected_val = expected[field]
        actual_val = result.outputs[field]
        diff = abs(expected_val - actual_val)
        print(f"  {field}: expected={expected_val}, actual={actual_val}, diff={diff}")


if __name__ == "__main__":
    # 직접 실행 시 간단 테스트
    pytest.main([__file__, "-v", "-s"])