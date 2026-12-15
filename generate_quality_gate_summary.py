# -*- coding: utf-8 -*-
"""
CI용 Quality Gate Summary 생성 스크립트
quality-gate-summary.json 생성
"""

from modules.factory.schemas import CalculatorSpec, CalculatorTier, RiskLevel, ComplexityLevel, InputField, OutputField, Definition, EvidenceRef, EngineConfig, ParameterRef
from modules.factory.evidence import EvidenceRecord, SourceType, VerificationStatus, EvidenceRegistry
from modules.factory.semantics import CalculationSemantics, FormulaAST, Definition as SemDef, RoundingMode, RoundingPolicy
from modules.factory.ground_truth import GroundTruthCase, GroundTruthSuite, GroundTruthSource, GroundTruthRegistry
from modules.factory.engine import CalculationEngine, CalculationContext, CalculationResult, CalculationStatus
from modules.factory.parity import ParityRunner, ParityStatus, run_parity_test
from modules.factory.gates import QualityGateRunner, QualityGateContext, get_required_gates_for_spec, GateStatus, GateSeverity
from modules.factory.release import ReleaseManifest, VersionBundle
from modules.artifact_hash import compute_artifact_hash
from pathlib import Path
from datetime import date
from modules.factory.engine.adapters import MortgageMathAdapter, FormualizerAdapter
import dataclasses

# D-1·D-1a 승인(CQ-10/CQ-12): GT7·GT8은 기대값 내부 산술 불일치로 QUARANTINE한다.
# 영속 GT suite(ground_truth/loan-repayment-calculator/v1.0.0.json)를 쓸 때만 parity 판정
# 분모에서 제외하고, 제외 내역은 로그와 quality-gate-summary.json의 "parity_quarantine"에
# 별도로 남긴다. v1.0.0.json은 수정하지 않으며, 제외 케이스는 PASS로 집계하지 않는다.
QUARANTINED_GT_CASE_IDS = ("GT7_1억_1000%_30년", "GT8_1억_5%_100년")
QUARANTINE_EXPECTED_JUDGED_CASES = 6
QUARANTINE_BASIS = "D-1/D-1a (CQ-10/CQ-12)"

# CQ-12 A-1·B-1 승인: 계약(U-1/H-UP/TP-B/I-1)으로 재계산한 v2 suite(GT1~GT6, 6건)를 명시 선택한다.
# v2가 있으면 6건 전체를 parity와 GroundTruthGate에 쓰고, 위 GT7·GT8 격리는 v1 경로에만 적용한다.
GT_V2_SUITE_ID = "gt-loan-repayment-v2"
GT_V2_EXPECTED_CASES = 6
GT_V2_CURRENCY_UNIT = "0.000001"
GT_V2_BASIS = "CQ-12 A-1/B-1"


def _check_v2_suite(suite) -> None:
    """v2 suite fail-closed 검사. 하나라도 어긋나면 parity를 실행하지 않는다."""
    case_ids = [c.case_id for c in suite.cases]
    if len(case_ids) != GT_V2_EXPECTED_CASES:
        raise RuntimeError(f"GT v2 fail-closed: 사례 {len(case_ids)}건 (기대 {GT_V2_EXPECTED_CASES}건)")
    if len(set(case_ids)) != len(case_ids):
        raise RuntimeError("GT v2 fail-closed: 중복 case_id가 있음")
    included = [cid for cid in QUARANTINED_GT_CASE_IDS if cid in case_ids]
    if included:
        raise RuntimeError(f"GT v2 fail-closed: 격리 대상 case_id 포함: {included}")
    bad = [c.case_id for c in suite.cases
           if not isinstance(c.inputs.get("currency_unit"), str)]
    if bad:
        raise RuntimeError(f"GT v2 fail-closed: currency_unit이 문자열이 아님: {bad}")


def main():
    """Quality Gate 실행 및 summary JSON 생성"""
    print("=" * 60)
    print("Quality Gate Summary Generation")
    print("=" * 60)

    # Calculator Spec 구성 (Loan Calculator용)
    spec = CalculatorSpec(
        id='loan-repayment-calculator',
        slug='loan-repayment-calculator',
        title='대출 상환 계산기',
        category='금융/대출',
        description='원리금균등상환 방식의 대출 상환 계산기',
        tier=CalculatorTier.C,
        risk_level=RiskLevel.MEDIUM,
        risk_financial=True,
        risk_user_impact='금융 상품 선택 참고용',
        complexity_level=ComplexityLevel.MEDIUM,
        scope_included=['원리금균등상환', '월납입금', '총이자', '상환스케줄'],
        scope_excluded=['원금균등상환', '변동금리', '거치기간', '중도상환'],
        inputs=[
            InputField(name='principal', label='대출원금', type='number', unit='원', required=True, min=0),
            InputField(name='annual_rate', label='연이율', type='number', unit='%', required=True, min=0, max=20),
            InputField(name='term_years', label='대출기간', type='integer', unit='년', required=True, min=1, max=50),
        ],
        outputs=[
            OutputField(name='monthly_payment', label='월납입금', type='number', unit='원', precision=0),
            OutputField(name='total_payment', label='총납입액', type='number', unit='원', precision=0),
            OutputField(name='total_interest', label='총이자', type='number', unit='원', precision=0),
        ],
        definitions=[
            Definition(name='monthly_rate', expression='annual_rate / 12 / 100', dependencies=[]),
            Definition(name='num_payments', expression='term_years * 12', dependencies=[]),
        ],
        parameters=[
            ParameterRef(parameter_id='param-monthly-rate', name='월이율', bind_to='monthly_rate'),
            ParameterRef(parameter_id='param-num-payments', name='납입횟수', bind_to='num_payments'),
        ],
        evidence=[
            EvidenceRef(evidence_id='ev-loan-amortization', claim='원리금균등상환 공식', parameter_refs=['param-monthly-rate', 'param-num-payments']),
        ],
        engine=EngineConfig(formula='formualizer', decimal='larzmoney', finance='mortgagemath'),
    )

    # Evidence Registry
    evidence_registry = EvidenceRegistry()
    evidence = EvidenceRecord(
        evidence_id='ev-loan-amortization',
        source_type=SourceType.OTHER,
        source_url='https://en.wikipedia.org/wiki/Amortization',
        source_title='Amortization - Wikipedia',
        publisher='Wikipedia',
        retrieved_at=None,
        effective_from=date(2026, 1, 1),
        effective_to=None,
        version='1.0.0',
        content_hash='a' * 64,
        claim='원리금균등상환 공식: M = P * r(1+r)^n / ((1+r)^n - 1)',
        parameter_refs=['monthly_rate', 'num_payments'],
        calculator_refs=['loan-repayment-calculator'],
        verification_status=VerificationStatus.VERIFIED,
    )
    evidence_registry.add(evidence)

    # Semantics
    semantics = CalculationSemantics(
        semantics_id='sem-loan-amortization',
        calculator_id='loan-repayment-calculator',
        version='1.0.0',
        formulas=[
            FormulaAST(expression='monthly_payment = principal * monthly_rate * (1 + monthly_rate) ** num_payments / ((1 + monthly_rate) ** num_payments - 1)', dependencies=['principal', 'monthly_rate', 'num_payments']),
            FormulaAST(expression='total_payment = monthly_payment * num_payments', dependencies=['monthly_payment', 'num_payments']),
            FormulaAST(expression='total_interest = total_payment - principal', dependencies=['total_payment', 'principal']),
        ],
        definitions=[
            SemDef(name='monthly_rate', formula=FormulaAST(expression='annual_rate / 12 / 100', dependencies=['annual_rate'])),
            SemDef(name='num_payments', formula=FormulaAST(expression='term_years * 12', dependencies=['term_years'])),
        ],
        rounding=RoundingPolicy(mode=RoundingMode.HALF_UP, precision=0),
    )

    # Ground Truth
    gt_suite = GroundTruthSuite(
        suite_id='gt-loan-repayment-v1',
        calculator_id='loan-repayment-calculator',
        version='1.0.0',
    )
    # 3개 기본 케이스
    case1 = GroundTruthCase(
        calculator_id='loan-repayment-calculator',
        tier='C',
        inputs={'principal': 100000000, 'annual_rate': 5.0, 'term_years': 30},
        expected_outputs={'monthly_payment': 536822, 'total_payment': 193255784, 'total_interest': 93255784},
        source=GroundTruthSource.VERIFIED_CALCULATOR,
        source_reference='test_loan_calculator.py',
        tolerance=1000.0,  # mortgagemath rounding 차이 허용
    )
    gt_suite.add_case(case1)

    case2 = GroundTruthCase(
        calculator_id='loan-repayment-calculator',
        tier='C',
        inputs={'principal': 10000000, 'annual_rate': 6.0, 'term_years': 1},
        expected_outputs={'monthly_payment': 860664, 'total_payment': 10327968, 'total_interest': 327968},
        source=GroundTruthSource.VERIFIED_CALCULATOR,
        source_reference='test_loan_calculator.py',
        tolerance=100.0,  # mortgagemath rounding 차이 허용
    )
    gt_suite.add_case(case2)

    case3 = GroundTruthCase(
        calculator_id='loan-repayment-calculator',
        tier='C',
        inputs={'principal': 12000000, 'annual_rate': 0.0, 'term_years': 1},
        expected_outputs={'monthly_payment': 1000000, 'total_payment': 12000000, 'total_interest': 0},
        source=GroundTruthSource.MATHEMATICAL_KNOWN_VALUE,
        source_reference='Mathematical definition',
        tolerance=0.0,
    )
    gt_suite.add_case(case3)

    # Engines
    ref_engine = FormualizerAdapter()
    prod_engine = MortgageMathAdapter()

    # Parity 실행
    parity_runner = ParityRunner()
    context = CalculationContext()
    parameters = {}
    evidence_dict = {}

    print("[1] Parity 실행 중...")
    from modules.factory.ground_truth import get_ground_truth_registry
    gt_registry = get_ground_truth_registry()
    v2_suite = gt_registry.get(GT_V2_SUITE_ID)
    existing_suite = None if v2_suite else gt_registry.get(gt_suite.suite_id)
    parity_quarantine = None
    parity_suite_info = None
    if v2_suite:
        # v2 경로: 6건 전체를 parity와 GroundTruthGate에 그대로 전달한다(격리 미적용).
        _check_v2_suite(v2_suite)
        gt_suite = v2_suite
        parity_report = run_parity_test(
            v2_suite, ref_engine, prod_engine, semantics, parameters, evidence_dict, context,
        )
        if parity_report.total_cases != GT_V2_EXPECTED_CASES:
            raise RuntimeError(
                f"GT v2 fail-closed: parity 판정 분모 {parity_report.total_cases}건 "
                f"(기대 {GT_V2_EXPECTED_CASES}건)")
        residuals = {}
        for cr in parity_report.case_results:
            for cmp in cr.comparisons:
                residuals.setdefault(cr.case_id, {})[cmp.field_name] = cmp.difference
        diffs = [d for fields in residuals.values() for d in fields.values() if d is not None]
        parity_suite_info = {
            "basis": GT_V2_BASIS,
            "suite_id": v2_suite.suite_id,
            "suite_version": v2_suite.version,
            "judged_cases": len(v2_suite.cases),
            "currency_unit": GT_V2_CURRENCY_UNIT,
            "max_abs_residual": max(diffs) if diffs else None,
            "residuals": residuals,
        }
    elif existing_suite:
        # 영속 suite 경로: QUARANTINE 케이스를 뺀 suite 객체로 parity를 직접 실행한다.
        # ParityRunner.run(suite_id=...)은 레지스트리에서 suite를 다시 읽어 필터링을 무시하므로 쓰지 않는다.
        source_ids = [c.case_id for c in existing_suite.cases]
        if len(set(source_ids)) != len(source_ids):
            raise RuntimeError("QUARANTINE fail-closed: 영속 suite에 중복 case_id가 있음")
        missing_ids = [cid for cid in QUARANTINED_GT_CASE_IDS if cid not in source_ids]
        if missing_ids:
            raise RuntimeError(f"QUARANTINE fail-closed: 영속 suite에 격리 대상 case_id가 없음: {missing_ids}")
        judged_cases = [c for c in existing_suite.cases if c.case_id not in QUARANTINED_GT_CASE_IDS]
        if not judged_cases or len(judged_cases) != QUARANTINE_EXPECTED_JUDGED_CASES:
            raise RuntimeError(
                f"QUARANTINE fail-closed: 판정 케이스 {len(judged_cases)}건 "
                f"(기대 {QUARANTINE_EXPECTED_JUDGED_CASES}건)")
        # GroundTruthGate에는 원본 8건 suite를, parity에는 격리 케이스를 뺀 6건 suite를 쓴다.
        gt_suite = existing_suite
        parity_suite = dataclasses.replace(existing_suite, cases=judged_cases)
        parity_quarantine = {
            "basis": QUARANTINE_BASIS,
            "suite_id": existing_suite.suite_id,
            "suite_version": existing_suite.version,
            "source_cases": len(source_ids),
            "excluded_case_ids": list(QUARANTINED_GT_CASE_IDS),
            "excluded_count": len(QUARANTINED_GT_CASE_IDS),
            "judged_cases": len(judged_cases),
            "note": "excluded cases are not part of the parity denominator and are not counted as PASS",
        }
        parity_report = run_parity_test(
            parity_suite, ref_engine, prod_engine, semantics, parameters, evidence_dict, context,
        )
        if parity_report.total_cases != QUARANTINE_EXPECTED_JUDGED_CASES:
            raise RuntimeError(
                f"QUARANTINE fail-closed: parity 판정 분모 {parity_report.total_cases}건 "
                f"(기대 {QUARANTINE_EXPECTED_JUDGED_CASES}건)")
    else:
        # 영속 suite가 없으면 기존 3건 내장 suite 경로를 그대로 쓴다(격리 미적용).
        gt_registry.add(gt_suite)

        parity_report = parity_runner.run(
            suite_id=gt_suite.suite_id,
            reference_engine=ref_engine,
            production_engine=prod_engine,
            semantics=semantics,
            parameters=parameters,
            evidence=evidence_dict,
            context=context,
        )
    print(f"   Parity Report: {parity_report.total_cases} cases, "
          f"passed={parity_report.passed_cases}, failed={parity_report.failed_cases}, "
          f"errors={parity_report.error_cases}")
    if parity_quarantine is not None:
        print(f"   QUARANTINE excluded: {parity_quarantine['excluded_count']} "
              f"({', '.join(parity_quarantine['excluded_case_ids'])}) — "
              f"judged {parity_quarantine['judged_cases']} of {parity_quarantine['source_cases']} "
              f"[{parity_quarantine['basis']}]")
    if parity_suite_info is not None:
        print(f"   GT suite: {parity_suite_info['suite_id']} v{parity_suite_info['suite_version']} — "
              f"judged {parity_suite_info['judged_cases']}, "
              f"max |residual|={parity_suite_info['max_abs_residual']} [{parity_suite_info['basis']}]")

    # Quality Gates 실행
    print("[2] Quality Gates 실행 중...")
    
    # 최소한의 ReleaseManifest 생성 (ReleaseGate 통과용)
    # CI 시연용 artifact_hash 결속: 추적 중인 대출 계산기 배포 파일(_site)로 해시를 계산해
    # manifest와 실제 해시 양쪽에 넣는다. 승인·배포 증명이 아니라 ReleaseGate의 해시 결속
    # 경로가 CI에서 매번 실제로 동작하는지 확인하기 위한 것이다.
    site_dir = Path(__file__).resolve().parent / "data" / "workspace" / "_site" / spec.slug
    site_files = {}
    for name in ("index.html", "script.js", "style.css"):
        fp = site_dir / name
        if fp.exists():
            site_files[name] = fp.read_bytes().decode("utf-8")
    release_artifact_hash = compute_artifact_hash(site_files)
    print(f"    artifact_hash (CI 시연, {spec.slug}): {release_artifact_hash[:12]}…")
    version_bundle = VersionBundle(
        spec_version="1.0.0",
        semantics_version="1.0.0",
        evidence_version="1.0.0",
        parameter_version="1.0.0",
        engine_version="1.0.0",
        ui_version="1.0.0",
        content_version="1.0.0",
        validation_version="1.0.0",
    )
    release_manifest = ReleaseManifest(
        calculator_id=spec.id,
        slug=spec.slug,
        release_version="1.0.0",
        versions=version_bundle,
        approved_by="CI",
        approval_role="automated",
        artifact_hash=release_artifact_hash,
    )
    
    gate_context = QualityGateContext(
        calculator_spec=spec,
        semantics=semantics,
        ground_truth_suite=gt_suite,
        evidence_registry=evidence_registry,
        reference_engine=ref_engine,
        production_engine=prod_engine,
        parity_report=parity_report,
        ui_schema=None,
        content_package=None,
        release_manifest=release_manifest,
        release_artifact_hash=release_artifact_hash,
        existing_calculators=[],
    )

    runner = QualityGateRunner()
    results = runner.run(gate_context)

    # Summary JSON 생성
    summary = runner.to_summary_json()
    if parity_quarantine is not None:
        summary['parity_quarantine'] = parity_quarantine
    if parity_suite_info is not None:
        summary['parity_suite'] = parity_suite_info

    # JSON 파일로 저장
    import json
    with open('quality-gate-summary.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("[3] Quality Gate Summary 생성 완료")
    print(f"   Status: {summary['status']}")
    print(f"   Total Gates: {summary['summary']['total_gates']}")
    print(f"   Passed: {summary['summary']['passed']}")
    print(f"   Failed: {summary['summary']['failed']}")
    print(f"   Skipped: {summary['summary']['skipped']}")
    print(f"   Not Applicable: {summary['summary']['not_applicable']}")
    print(f"   Errors: {summary['summary']['errors']}")

    for gate in summary['gates']:
        print(f"   - {gate['name']}: {gate['status']}")

    print("\nquality-gate-summary.json 생성 완료")
    return summary['status'] == 'PASS'


if __name__ == '__main__':
    import json
    success = main()
    exit(0 if success else 1)