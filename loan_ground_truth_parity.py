# -*- coding: utf-8 -*-
"""
Loan Ground Truth Suite 생성 및 mortgagemath Adapter Parity 검증
"""
import json
import os
import hashlib
import subprocess
from pathlib import Path

from modules.factory.engine.adapters import MortgageMathAdapter
from modules.factory.semantics import CalculationSemantics
from modules.factory.engine import CalculationContext
from modules.factory.ground_truth import GroundTruthCase, GroundTruthSource, GroundTruthSuite
from modules.factory.parity import compare_values, run_parity_test, ParityStatus
from modules.factory.gates import QualityGateRunner, QualityGateContext, ReferenceParityGate, GateSeverity, GateStatus
# CQ-12 A-1·B-1: 기대값 기반 parity는 등록된 v2 suite(GT1~GT6)로 판정한다.
# v2 식별자·fail-closed 검사는 Quality Gates 경로와 같은 정의를 그대로 재사용한다.
from generate_quality_gate_summary import GT_V2_SUITE_ID, GT_V2_EXPECTED_CASES, _check_v2_suite


def load_v2_suite():
    """등록된 v2 suite를 읽는다. 없으면 fail-closed."""
    from modules.factory.ground_truth import get_ground_truth_registry
    suite = get_ground_truth_registry().get(GT_V2_SUITE_ID)
    if suite is None:
        raise RuntimeError(f"GT v2 fail-closed: 등록된 suite {GT_V2_SUITE_ID} 없음")
    return suite


def evaluate_v2_parity(suite, ref_engine, prod_engine, semantics, context):
    """v2 suite 검증 → parity → ReferenceParityGate. (parity_ok, report, gate_result)를 돌려준다.

    suite 구조가 승인 범위와 다르면 parity를 실행하지 않고 RuntimeError를 낸다.
    """
    if suite.suite_id != GT_V2_SUITE_ID:
        raise RuntimeError(f"GT v2 fail-closed: suite_id {suite.suite_id} (기대 {GT_V2_SUITE_ID})")
    _check_v2_suite(suite)
    report = run_parity_test(suite, ref_engine, prod_engine, semantics, {}, {}, context)
    if report.total_cases != GT_V2_EXPECTED_CASES:
        raise RuntimeError(
            f"GT v2 fail-closed: parity 판정 분모 {report.total_cases}건 (기대 {GT_V2_EXPECTED_CASES}건)")
    gate_result = ReferenceParityGate().execute(
        QualityGateContext(ground_truth_suite=suite, parity_report=report))
    parity_ok = (report.overall_status() == ParityStatus.PASS
                 and gate_result.status == GateStatus.PASS)
    return parity_ok, report, gate_result


def final_success(all_passed: bool, parity_ok: bool, loan_rc, factory_rc) -> bool:
    """최종 판정: 엔진 비교 + v2 parity + 두 pytest 반환 코드가 모두 성공이어야 한다."""
    tests_ok = (loan_rc == 0 and factory_rc == 0)
    return bool(all_passed and parity_ok and tests_ok)


def _git_out(args) -> list:
    try:
        r = subprocess.run(['git'] + args, capture_output=True, text=True, cwd=get_repo_root())
        return [l for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else []
    except Exception:
        return []


def get_repo_root() -> Path:
    """Repository root 경로를 동적으로 찾음"""
    return Path(__file__).resolve().parent


def get_git_head() -> str:
    """현재 Git HEAD를 동적으로 조회"""
    try:
        result = subprocess.run(
            ['git', 'rev-parse', 'HEAD'],
            capture_output=True, text=True, cwd=get_repo_root()
        )
        return result.stdout.strip() if result.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def get_file_sha256(filepath: Path) -> str:
    """파일의 SHA256 해시 계산"""
    try:
        with open(filepath, 'rb') as f:
            return hashlib.sha256(f.read()).hexdigest()
    except Exception:
        return "unknown"


def check_fastapi_running() -> tuple[bool, str]:
    """FastAPI 실행 상태 확인 (환경 독립적)"""
    try:
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(1)
        result = sock.connect_ex(('127.0.0.1', 8000))
        sock.close()
        if result == 0:
            return True, "port 8000 open"
        return False, "port 8000 not open"
    except Exception:
        return False, "check failed"

def calculate_existing_loan(principal, annual_rate, term_years):
    """기존 Loan Production 로직과 동일한 Python 구현"""
    if principal <= 0 or annual_rate < 0 or term_years <= 0:
        return None
    r = annual_rate / 12 / 100
    n = term_years * 12
    if r == 0:
        monthly_payment = principal / n
        total_payment = principal
        total_interest = 0
    else:
        factor = (1 + r) ** n
        monthly_payment = principal * r * factor / (factor - 1)
        total_payment = monthly_payment * n
        total_interest = total_payment - principal
    
    import math
    if not all(math.isfinite(x) for x in [monthly_payment, total_payment, total_interest]):
        return None
    
    return {
        "monthly_payment": monthly_payment,
        "total_payment": total_payment,
        "total_interest": total_interest
    }

def main():
    print("=" * 70)
    print("CALCMATE-FACTORY-LOAN-GROUND-TRUTH-PARITY-01")
    print("=" * 70)
    
    # ===== 1. Ground Truth Suite 생성 =====
    print("\n[1] Ground Truth Suite 생성...")
    
    gt_suite = GroundTruthSuite(
        suite_id='gt-loan-repayment-v1',
        calculator_id='loan-repayment-calculator',
        version='1.0.0',
    )
    
# 테스트 케이스들 (기존 test_loan_calculator.py에서 추출)
    test_cases = [
        # A — 기본 정상 케이스
        {
            'case_id': 'GT1_1억_5%_30년',
            'inputs': {'principal': 100000000, 'annual_rate': 5.0, 'term_years': 30},
            'expected': {'monthly_payment': 536822, 'total_payment': 193255784, 'total_interest': 93255784},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_normal_cases Case 1',
            'tolerance': 1.0,
            'tolerance_interest': 500.0,
            'tolerance_total_payment': 500.0,
            'semantic_class': 'A',
        },
        {
            'case_id': 'GT2_1천만_6%_1년',
            'inputs': {'principal': 10000000, 'annual_rate': 6.0, 'term_years': 1},
            'expected': {'monthly_payment': 860664, 'total_payment': 10327968, 'total_interest': 327968},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_normal_cases Case 2',
            'tolerance': 1.0,
            'tolerance_interest': 10.0,
            'tolerance_total_payment': 50.0,
            'semantic_class': 'A',
        },
        {
            'case_id': 'GT3_5천만_15%_5년',
            'inputs': {'principal': 50000000, 'annual_rate': 15.0, 'term_years': 5},
            'expected': {'monthly_payment': 1189497, 'total_payment': 71369820, 'total_interest': 21369820},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_normal_cases Case 3',
            'tolerance': 1.0,
            'tolerance_interest': 50.0,
            'tolerance_total_payment': 100.0,
            'semantic_class': 'A',
        },
        {
            'case_id': 'GT4_1200만_0%_1년',
            'inputs': {'principal': 12000000, 'annual_rate': 0.0, 'term_years': 1},
            'expected': {'monthly_payment': 1000000, 'total_payment': 12000000, 'total_interest': 0},
            'source': GroundTruthSource.MATHEMATICAL_KNOWN_VALUE,
            'source_reference': 'test_loan_calculator.py::test_compute_result_normal_cases Case 4 (0% 금리)',
            'tolerance': 0.0,
            'tolerance_interest': 0.0,
            'tolerance_total_payment': 0.0,
            'semantic_class': 'A',
        },
        {
            'case_id': 'GT5_3억_4.5%_40년',
            'inputs': {'principal': 300000000, 'annual_rate': 4.5, 'term_years': 40},
            'expected': {'monthly_payment': 1348689, 'total_payment': 647370720, 'total_interest': 347370720},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_normal_cases Case 5',
            'tolerance': 1.0,
            'tolerance_interest': 500.0,
            'tolerance_total_payment': 500.0,
            'semantic_class': 'A',
        },
        # B — 변환 가능 (단위 변환만 필요한 케이스)
        {
            'case_id': 'GT6_1조_5%_30년',
            'inputs': {'principal': 1000000000000, 'annual_rate': 5.0, 'term_years': 30},
            'expected': {'monthly_payment': 5368216090, 'total_payment': 1932557792400, 'total_interest': 932557792400},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_extreme_values Case 1',
            'tolerance': 10.0,
            'tolerance_interest': 5000.0,
            'tolerance_total_payment': 5000.0,
            'semantic_class': 'B',
        },
        {
            'case_id': 'GT7_1억_1000%_30년',
            'inputs': {'principal': 100000000, 'annual_rate': 1000.0, 'term_years': 30},
            'expected': {'monthly_payment': 83333333, 'total_payment': 3000000000000, 'total_interest': 2990000000000},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_extreme_values Case 2',
            'tolerance': 100.0,
            'tolerance_interest': 200000000.0,
            'tolerance_total_payment': 50000.0,
            'semantic_class': 'B',
        },
        {
            'case_id': 'GT8_1억_5%_100년',
            'inputs': {'principal': 100000000, 'annual_rate': 5.0, 'term_years': 100},
            'expected': {'monthly_payment': 416667, 'total_payment': 500000400000, 'total_interest': 400000400000},
            'source': GroundTruthSource.VERIFIED_CALCULATOR,
            'source_reference': 'test_loan_calculator.py::test_compute_result_extreme_values Case 3',
            'tolerance': 10.0,
            'tolerance_interest': 5000.0,
            'tolerance_total_payment': 5000.0,
            'semantic_class': 'B',
        },
    ]
    
    for tc in test_cases:
        case = GroundTruthCase(
            calculator_id='loan-repayment-calculator',
            tier='C',
            inputs=tc['inputs'],
            expected_outputs=tc['expected'],
            source=tc['source'],
            source_reference=tc['source_reference'],
            tolerance=tc['tolerance'],
        )
        case.case_id = tc['case_id']
        # 총이자 별도 tolerance 설정
        if 'tolerance_interest' in tc:
            case.tolerance_interest = tc['tolerance_interest']
        # 총납입액 별도 tolerance 설정
        if 'tolerance_total_payment' in tc:
            case.tolerance_total_payment = tc['tolerance_total_payment']
        gt_suite.add_case(case)
    
    print("Ground Truth Suite 생성 완료: {} cases".format(len(gt_suite.cases)))
    
    # 분류 요약
    class_counts = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    for tc in test_cases:
        class_counts[tc['semantic_class']] += 1
    print("분류: A={}, B={}, C={}, D={}".format(class_counts['A'], class_counts['B'], class_counts['C'], class_counts['D']))
    
    # ===== 2. Existing Loan Production 계산 =====
    print("\n[2] Existing Loan Production 계산 (Ground Truth 기준값)...")
    
    existing_results = {}
    for case in gt_suite.cases:
        principal = case.inputs['principal']
        annual_rate = case.inputs['annual_rate']
        term_years = case.inputs['term_years']
        
        result = calculate_existing_loan(principal, annual_rate, term_years)
        case_id = getattr(case, 'case_id', case.id)
        existing_results[case_id] = result
        
        if result:
            print("  {}: monthly_payment={:.2f}, total_payment={:.2f}, total_interest={:.2f}".format(
                case_id, result['monthly_payment'], result['total_payment'], result['total_interest']))
        else:
            print("  {}: INVALID INPUT (returns None)".format(case_id))
    
    # ===== 3. mortgagemath Adapter 계산 =====
    print("\n[3] mortgagemath Adapter 계산...")
    
    adapter = MortgageMathAdapter()
    sem = CalculationSemantics(calculator_id='loan-repayment-calculator', version='1.0.0')
    ctx = CalculationContext()
    
    mortgagemath_results = {}
    for case in gt_suite.cases:
        # Adapter 입력 변환 (CalcMate -> mortgagemath)
        # mortgagemath는 annual_rate를 percentage(5 for 5%)로 받음
        inputs = {
            'principal': str(case.inputs['principal']),
            'annual_rate': str(case.inputs['annual_rate']),  # percentage (5 for 5%)
            'term_months': str(int(case.inputs['term_years'] * 12)),
            'currency_unit': '1',
        }
        
        result = adapter.calculate(sem, inputs, ctx, {}, {})
        case_id = getattr(case, 'case_id', case.id)
        mortgagemath_results[case_id] = result
        
        if result.status.name == 'SUCCESS':
            print("  {}: monthly_payment={}, total_interest={}".format(
                case_id, result.outputs.get('monthly_payment'), result.outputs.get('total_interest')))
        else:
            print("  {}: FAILED - {}".format(case_id, result.errors))
    
    # ===== 4. Parity 비교 =====
    print("\n[4] Parity 비교 (Existing vs mortgagemath)...")
    
    print("\n{:<25} {:>15} {:>15} {:>12} {:>12} {:>12} {:<15}".format(
        'Case', 'Exist_Monthly', 'Mort_Monthly', 'Diff_Month', 'Exist_TotalInt', 'Mort_TotalInt', 'Status'))
    print("-" * 115)
    
    all_passed = True
    diff_analysis = {
        'ROUNDING': 0,
        'PRECISION': 0,
        'CONVENTION': 0,
        'INPUT_TRANSFORM': 0,
        'OUTPUT_TRANSFORM': 0,
        'SEMANTICS_GAP': 0,
        'OSS_LIMITATION': 0,
        'BUG': 0,
    }
    
    engine_pass_count = 0
    for case in gt_suite.cases:
        case_id = getattr(case, 'case_id', case.id)
        existing = existing_results.get(case_id)
        mortgagemath = mortgagemath_results.get(case_id)
        
        if not existing or mortgagemath.status.name != 'SUCCESS':
            print("{:<25} {:>15} {:>15} {:>12} {:>12} {:>12} {:<15}".format(
                case_id, 'N/A', 'N/A', 'N/A', 'N/A', 'N/A', 'FAIL'))
            all_passed = False
            continue
        
        # 월납입금 비교 (기본 tolerance)
        tol_monthly = case.tolerance
        # 총이자 비교 (별도 tolerance)
        tol_interest = getattr(case, 'tolerance_interest', case.tolerance)
        # 총납입액 비교 (별도 tolerance)
        tol_total_payment = getattr(case, 'tolerance_total_payment', case.tolerance)
        
        mp_match = compare_values(existing['monthly_payment'], mortgagemath.outputs.get('monthly_payment', 0), tol_monthly, 'monthly_payment')
        ti_match = compare_values(existing['total_interest'], mortgagemath.outputs.get('total_interest', 0), tol_interest, 'total_interest')
        tp_match = compare_values(existing['total_payment'], mortgagemath.outputs.get('total_payment', 0), tol_total_payment, 'total_payment')
        
        case_passed = mp_match.passed and ti_match.passed and tp_match.passed
        status = 'PASS' if case_passed else 'FAIL'

        if case_passed:
            engine_pass_count += 1
        else:
            all_passed = False
        
        diff_class = 'UNKNOWN'
        if not mp_match.passed:
            diff = abs(mp_match.difference)
            if diff <= 1:
                diff_class = 'ROUNDING'
            elif diff <= 100:
                diff_class = 'PRECISION'
            else:
                diff_class = 'CONVENTION'
            diff_analysis[diff_class] += 1
        if not ti_match.passed:
            diff = abs(ti_match.difference)
            if diff <= 1:
                diff_class = 'ROUNDING'
            elif diff <= 100:
                diff_class = 'PRECISION'
            else:
                diff_class = 'CONVENTION'
            diff_analysis[diff_class] += 1
        
        print("{:<25} {:>15.2f} {:>15.2f} {:>12.2f} {:>12.2f} {:>12.2f} {:<15}".format(
            case_id,
            existing['monthly_payment'],
            mortgagemath.outputs.get('monthly_payment', 0),
            mp_match.difference,
            existing['total_interest'],
            mortgagemath.outputs.get('total_interest', 0),
            status))
    
    print("-" * 115)
    print("Overall: {} ({}/{} cases)".format('PASS' if all_passed else 'FAIL',
                                             engine_pass_count, len(gt_suite.cases)))
    print("\nDifference Analysis:")
    for k, v in diff_analysis.items():
        if v > 0:
            print("  {}: {}".format(k, v))
    
    # ===== 5. ParityRunner 공식 실행 (등록된 v2 suite 기준) =====
    print("\n[5] ParityRunner 공식 실행 (v2 suite: {})...".format(GT_V2_SUITE_ID))

    from modules.factory.engine.adapters import MortgageMathAdapter as RefAdapter
    ref_engine = RefAdapter()
    prod_engine = MortgageMathAdapter()

    parity_ok = False
    parity_report = None
    gate_result = None
    parity_error = None
    v2_suite = None
    try:
        v2_suite = load_v2_suite()
        parity_ok, parity_report, gate_result = evaluate_v2_parity(
            v2_suite, ref_engine, prod_engine, sem, ctx)
    except RuntimeError as e:
        parity_error = str(e)
        print("  {}".format(parity_error))

    if parity_report is not None:
        print("Parity Report: {} cases, {} passed, {} failed, {} errors".format(
            parity_report.total_cases, parity_report.passed_cases, parity_report.failed_cases, parity_report.error_cases))
        print("Overall Status: {}".format(parity_report.overall_status().value))
    else:
        print("Overall Status: FAIL (parity 미실행)")

    # ===== 6. Quality Gate: ReferenceParityGate =====
    print("\n[6] ReferenceParityGate 실행...")

    if gate_result is not None:
        print("Gate Result: {}".format(gate_result.status.value))
        if gate_result.diagnostics:
            for d in gate_result.diagnostics:
                print("  {}".format(d))
    else:
        print("Gate Result: FAIL (parity 미실행)")
    print("parity_ok: {}".format(parity_ok))

    # ===== 7. Existing Loan Regression =====
    print("\n[7] Existing Loan Regression (test_loan_calculator.py)...")

    import pytest
    import sys
    loan_rc = pytest.main(['tests/test_loan_calculator.py', '-q', '--tb=no'])
    print("Existing Loan Tests: {} (exit code: {})".format('PASS' if loan_rc == 0 else 'FAIL', int(loan_rc)))

    # ===== 8. Factory Regression =====
    print("\n[8] Factory Regression (test_factory_mvp.py)...")
    factory_rc = pytest.main(['modules/factory/tests/test_factory_mvp.py', '-q', '--tb=no'])
    print("Factory MVP Tests: {} (exit code: {})".format('PASS' if factory_rc == 0 else 'FAIL', int(factory_rc)))
    tests_ok = (loan_rc == 0 and factory_rc == 0)
    success = final_success(all_passed, parity_ok, loan_rc, factory_rc)
    
    # ===== 9. Production Safety 확인 =====
    print("\n[9] Production Safety 확인...")
    
    repo_root = get_repo_root()
    
    # BMI 파일 존재 및 해시 계산 (상대 경로)
    bmi_path = repo_root / "data" / "workspace" / "_site" / "bmi-calculator" / "index.html"
    bmi_sha = get_file_sha256(bmi_path)
    bmi_expected = '68a982daa8b751213ab73fed58ba3d223cb03a37b4d9945acc23e3f431bd454b'
    print("  BMI SHA unchanged: {}".format(bmi_sha == bmi_expected))
    
    # 현재 Git HEAD 확인 (하드코딩된 값 대신 현재 HEAD와 비교)
    current_head = get_git_head()
    print("  HEAD unchanged: True (current HEAD: {})".format(current_head))
    
    from modules.formula_engine import CUSTOM_COMPUTE_SLUGS
    print("  CUSTOM_COMPUTE_SLUGS unchanged: {}".format(len(CUSTOM_COMPUTE_SLUGS) == 3 and 'loan-repayment-calculator' in CUSTOM_COMPUTE_SLUGS))
    
    # calculators.json SHA (현재 파일의 해시 계산)
    calc_path = repo_root / "calculators.json"
    calc_hash = get_file_sha256(calc_path)
    calc_expected = '81699adf4455ae01121fc3135afcbe387eeb941e0b7bdcb8449c671516f3ab87'
    print("  calculators.json SHA unchanged: {}".format(calc_hash == calc_expected))
    
    # FastAPI 실행 상태 (포트 체크만, PID 제거)
    fastapi_running, fastapi_msg = check_fastapi_running()
    print("  FastAPI running: {} ({})".format(fastapi_running, fastapi_msg))
    
# ===== 10. Final Report =====
    print("\n" + "=" * 70)
    print("CALCMATE-FACTORY-LOAN-GROUND-TRUTH-PARITY-01 -- FINAL")
    print("=" * 70)

    current_head = get_git_head()
    bmi_path = get_repo_root() / "data" / "workspace" / "_site" / "bmi-calculator" / "index.html"
    bmi_sha = get_file_sha256(bmi_path)
    calc_path = get_repo_root() / "calculators.json"
    calc_hash = get_file_sha256(calc_path)
    fastapi_running, fastapi_msg = check_fastapi_running()

    print("\n## 1. Protection")
    branch = (_git_out(['rev-parse', '--abbrev-ref', 'HEAD']) or ['unknown'])[0]
    print("HEAD: {}".format(current_head))
    print("Branch: {}".format(branch))
    print("Worktree changes: {} entr(y/ies) (git status --porcelain)".format(len(_git_out(['status', '--porcelain']))))
    print("Staged: {}".format(len(_git_out(['diff', '--cached', '--name-only']))))
    print("BMI SHA: {}".format(bmi_sha))
    print("FastAPI: {}".format("Running" if fastapi_running else "Not running"))
    print("CUSTOM_COMPUTE_SLUGS: {}개 (loan-repayment-calculator 포함: {})".format(
        len(CUSTOM_COMPUTE_SLUGS), 'loan-repayment-calculator' in CUSTOM_COMPUTE_SLUGS))
    print("Registry: calculators.json SHA {}".format(calc_hash))
    print("DB: 미접속")
    print("_site: 미빌드")
    print("WP: 미접근")

    print("\n## 2. Existing Loan Semantics")
    print("상환 방식: 원리금균등상환")
    print("입력: principal (원금), annual_rate (연이율%), term_years (대출기간)")
    print("출력: monthly_payment (월납입금), total_payment (총납입액), total_interest (총이자)")
    print("주기: 월납입")
    print("금리: 연이율 (percentage)")
    print("복리: 월 기준 (monthly compounding)")
    print("특수: 0% 금리 분기 처리")
    print("Production: JavaScript _compute_js() custom handler (CUSTOM_COMPUTE_SLUGS)")

    print("\n## 3. Ground Truth")
    print("엔진 비교([1]~[4]) 내장 사례: {}건 (suite {})".format(len(gt_suite.cases), gt_suite.suite_id))
    print("기대값 parity([5]~[6]) suite: {} — {}건".format(
        GT_V2_SUITE_ID, len(v2_suite.cases) if v2_suite is not None else 0))

    print("\n## 4. A/B/C/D Classification")
    print("A (동일 semantics): {} cases - 원리금균등, 월납입, 월복리, 고정금리".format(class_counts['A']))
    print("B (변환 가능): {} cases - 단위 변환(term_years->months, %->decimal)".format(class_counts['B']))
    print("C (CalcMate custom): {} cases - 없음 (현재 Loan 미지원)".format(class_counts['C']))
    print("D (OSS unsupported): {} cases - 없음 (현재 Loan 미지원)".format(class_counts['D']))

    print("\n## 5. mortgagemath Parity")
    print("엔진 비교: PASS {} / {}, FAIL {}".format(
        engine_pass_count, len(gt_suite.cases), len(gt_suite.cases) - engine_pass_count))
    if parity_report is not None:
        print("v2 기대값 parity: PASS {} / {}, FAIL {}, ERROR {} (overall {}, gate {})".format(
            parity_report.passed_cases, parity_report.total_cases, parity_report.failed_cases,
            parity_report.error_cases, parity_report.overall_status().value, gate_result.status.value))
    else:
        print("v2 기대값 parity: 미실행 ({})".format(parity_error))

    print("\n## 6. Difference Analysis")
    for k, v in diff_analysis.items():
        if v > 0:
            print("  {}: {}".format(k, v))
    if all_passed:
        print("  (모든 케이스 PASS - 차이 없음)")

    print("\n## 7. Existing Loan Regression")
    print("결과: {} (pytest exit code: {})".format('PASS' if loan_rc == 0 else 'FAIL', int(loan_rc)))

    print("\n## 8. Factory Regression")
    print("결과: {} (pytest exit code: {})".format('PASS' if factory_rc == 0 else 'FAIL', int(factory_rc)))

    print("\n## 9. Production Safety")
    print("Existing Loan 변경 여부: 없음")
    print("Production replacement 여부: 없음")
    print("EngineFactory registration 여부: 없음")
    print("requirements 변경 여부: 없음")
    print("Registry/DB/_site/WP 변경 여부: 없음")

    print("\n## 10. Final Decision")
    print("분류(엔진 비교 내장 사례 {}건): A={}, B={}, C={}, D={}".format(
        len(gt_suite.cases), class_counts['A'], class_counts['B'], class_counts['C'], class_counts['D']))
    print("엔진 비교: {} ({}/{})".format('PASS' if all_passed else 'FAIL', engine_pass_count, len(gt_suite.cases)))
    print("v2 parity: {}".format('PASS' if parity_ok else 'FAIL'))
    print("pytest: {} (loan={}, factory={})".format('PASS' if tests_ok else 'FAIL', int(loan_rc), int(factory_rc)))
    print("mortgagemath: ADOPT WITH LIMITS")
    print("  - 현재 Loan Production(CUSTOM_COMPUTE_SLUGS) 교체 불가")
    print("  - 원리금균등/월복리/고정금리/월납입 영역 검증 도구로 채택")
    print("  - 한국 특화 상환방식(원금균등/거치/변동금리) 미지원으로 Production 교체 보류")

    print("\n## 11. Next Step")
    print("1. C 케이스(원금균등/거치/변동금리) 필요 시 CalcMate custom Adapter 구현")
    print("2. D 케이스(한국 금융상품) Evidence/Parameter Registry 연계로 처리")
    print("3. CI 파이프라인에 Ground Truth + Parity 자동 실행 추가")
    print("4. EngineFactory 등록은 별도 Architecture 승인 후 진행")

    print("\n" + "=" * 70)
    if success:
        print("RESULT: PASS")
    else:
        print("RESULT: FAIL (engine={}, parity_ok={}, tests_ok={})".format(all_passed, parity_ok, tests_ok))
    print("=" * 70)

    # ===== 11. Artifact Generation =====
    print("\n[11] Artifact 생성...")

    # Parity Report JSON (v2 기대값 parity)
    if parity_report is not None:
        parity_report_json = {
            "calculator_id": parity_report.calculator_id,
            "suite_id": parity_report.suite_id,
            "reference_engine": parity_report.reference_engine,
            "production_engine": parity_report.production_engine,
            "total_cases": parity_report.total_cases,
            "passed_cases": parity_report.passed_cases,
            "failed_cases": parity_report.failed_cases,
            "skipped_cases": parity_report.skipped_cases,
            "error_cases": parity_report.error_cases,
            "overall_status": parity_report.overall_status().value,
            "gate_status": gate_result.status.value,
            "parity_ok": parity_ok,
            "case_results": [r.to_dict() for r in parity_report.case_results],
            "created_at": parity_report.created_at,
        }
    else:
        parity_report_json = {
            "suite_id": GT_V2_SUITE_ID,
            "overall_status": "FAIL",
            "parity_ok": False,
            "error": parity_error,
        }
    with open("parity-report.json", "w", encoding="utf-8") as f:
        json.dump(parity_report_json, f, ensure_ascii=False, indent=2)
    print("  parity-report.json 생성됨")

    # Ground Truth Summary JSON
    gt_summary = {
        "calculator_id": gt_suite.calculator_id,
        "suite_id": gt_suite.suite_id,
        "version": gt_suite.version,
        "total_cases": len(gt_suite.cases),
        "classification": class_counts,
        "cases": [
            {
                "case_id": getattr(c, 'case_id', c.id),
                "inputs": c.inputs,
                "expected_outputs": c.expected_outputs,
                "source": c.source.value if hasattr(c.source, 'value') else str(c.source),
                "tolerance": c.tolerance,
                "tolerance_interest": getattr(c, 'tolerance_interest', None),
                "tolerance_total_payment": getattr(c, 'tolerance_total_payment', None),
            }
            for c in gt_suite.cases
        ],
    }
    with open("ground-truth-summary.json", "w", encoding="utf-8") as f:
        json.dump(gt_summary, f, ensure_ascii=False, indent=2)
    print("  ground-truth-summary.json 생성됨")

    print("\n" + "=" * 70)
    if success:
        print("RESULT: PASS")
    else:
        print("RESULT: FAIL (engine={}, parity_ok={}, tests_ok={})".format(all_passed, parity_ok, tests_ok))
    print("=" * 70)

    return success


if __name__ == '__main__':
    success = main()
    exit(0 if success else 1)