# -*- coding: utf-8 -*-
"""
DEPRECATED: one-time migration script. Do not run; loan ground truth is now
maintained as versioned JSON under ground_truth/loan-repayment-calculator/.
Kept for historical reference only.
"""

import json
from pathlib import Path
from datetime import date
from uuid import uuid4

from modules.factory.ground_truth import GroundTruthCase, GroundTruthSource, GroundTruthSuite
from modules.factory.ground_truth.repository import PersistenceGroundTruthRegistry

GT_ROOT = Path(__file__).resolve().parent.parent / "ground_truth"


def create_loan_ground_truth_suite() -> 'GroundTruthSuite':
    """
    Create the Loan Ground Truth Suite with the exact 8 cases from loan_ground_truth_parity.py.
    """
    gt_suite = GroundTruthSuite(
        suite_id='gt-loan-repayment-v1',
        calculator_id='loan-repayment-calculator',
        version='1.0.0',
    )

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
        # semantic_class 보존 (확장 필드로 저장)
        case.semantic_class = tc.get('semantic_class', '')
        gt_suite.add_case(case)

    return gt_suite


def migrate_loan_ground_truth() -> 'GroundTruthSuite':
    """
    Migrate the 8 Loan Ground Truth cases to JSON persistence.
    Creates ground_truth/loan-repayment-calculator/v1.json
    """
    from modules.factory.ground_truth.repository import PersistenceGroundTruthRegistry

    print("Creating Loan Ground Truth Suite...")
    gt_suite = create_loan_ground_truth_suite()

    print(f"Created suite: {gt_suite.suite_id}")
    print(f"Calculator: {gt_suite.calculator_id}")
    print(f"Version: {gt_suite.version}")
    print(f"Cases: {len(gt_suite.cases)}")

    # Class counts
    class_counts = {'A': 0, 'B': 0, 'C': 0, 'D': 0}
    for case in gt_suite.cases:
        class_counts[case.semantic_class] += 1
    print(f"Classification: A={class_counts['A']}, B={class_counts['B']}, C={class_counts['C']}, D={class_counts['D']}")

    # Create registry and add suite
    registry = PersistenceGroundTruthRegistry()

    # Check if suite already exists
    existing = registry.get(gt_suite.suite_id)
    if existing:
        print(f"Suite already exists: {gt_suite.suite_id}")
        print(f"Existing version: {existing.version}, status: {getattr(existing, 'status', 'DRAFT')}")
        return existing

    # Set status to DRAFT (not RELEASED yet - need validation first)
    gt_suite.status = "DRAFT"

    # Add to registry (will create JSON file)
    registry.add(gt_suite)

    # Verify the file was created
    from pathlib import Path
    filepath = Path(__file__).resolve().parent.parent / "ground_truth" / "loan-repayment-calculator" / "v1.0.0.json"
    if filepath.exists():
        print(f"\nMigration successful!")
        print(f"File created: {filepath}")
        print(f"Status: DRAFT (awaiting validation)")
    else:
        raise RuntimeError("Migration failed: file not created")

    return gt_suite


def verify_migration() -> bool:
    """
    Verify the migration by loading the persisted suite and comparing with original.
    """
    from modules.factory.ground_truth.loader import load_suite
    from modules.factory.ground_truth import GroundTruthSource

    print("\nVerifying migration...")

    # Load the persisted suite
    loaded_suite = load_suite("loan-repayment-calculator", "v1.0.0")

    print(f"Loaded suite: {loaded_suite.suite_id}")
    print(f"Calculator: {loaded_suite.calculator_id}")
    print(f"Version: {loaded_suite.version}")
    print(f"Status: {getattr(loaded_suite, 'status', 'DRAFT')}")
    print(f"Cases: {len(loaded_suite.cases)}")

    # Verify each case
    expected_cases = {
        'GT1_1억_5%_30년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'A'},
        'GT2_1천만_6%_1년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'A'},
        'GT3_5천만_15%_5년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'A'},
        'GT4_1200만_0%_1년': {'source': GroundTruthSource.MATHEMATICAL_KNOWN_VALUE, 'semantic_class': 'A'},
        'GT5_3억_4.5%_40년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'A'},
        'GT6_1조_5%_30년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'B'},
        'GT7_1억_1000%_30년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'B'},
        'GT8_1억_5%_100년': {'source': GroundTruthSource.VERIFIED_CALCULATOR, 'semantic_class': 'B'},
    }

    all_ok = True
    for case in loaded_suite.cases:
        expected = expected_cases.get(case.case_id)
        if not expected:
            print(f"ERROR: Unexpected case_id: {case.case_id}")
            all_ok = False
            continue

        if case.source != expected['source']:
            print(f"ERROR: {case.case_id} - source mismatch: {case.source} != {expected['source']}")
            all_ok = False

        if case.semantic_class != expected['semantic_class']:
            print(f"ERROR: {case.case_id} - semantic_class mismatch: {case.semantic_class} != {expected['semantic_class']}")
            all_ok = False

        print(f"  {case.case_id}: source={case.source.value}, class={case.semantic_class} - OK")

    if all_ok:
        print("\nMigration verification: PASSED")
    else:
        print("\nMigration verification: FAILED")

    return all_ok


def main():
    print("=" * 70)
    print("CALCMATE GROUND TRUTH PERSISTENCE - LOAN MIGRATION")
    print("=" * 70)

    try:
        gt_suite = migrate_loan_ground_truth()
        success = verify_migration()

        if success:
            print("\n" + "=" * 70)
            print("MIGRATION COMPLETE - READY FOR VALIDATION")
            print("=" * 70)
        else:
            print("\n" + "=" * 70)
            print("MIGRATION FAILED VERIFICATION")
            print("=" * 70)
            return 1

    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())