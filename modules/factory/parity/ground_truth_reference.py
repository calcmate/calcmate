# -*- coding: utf-8 -*-
"""
modules.factory.parity.ground_truth_reference — Ground Truth → Reference Engine 실행 연결 (CQ-20)

Ground Truth 케이스를 CalculatorSpec 입력으로 변환해 Reference Engine(CQ-19
ReferenceEngineAdapter)으로 계산하고, 기대값과의 비교는 기존 run_parity_test와
CQ-03 필드별 허용오차(_get_field_tolerance)에 그대로 위임한다.

새 비교 로직이나 레지스트리를 만들지 않는다. 이 모듈이 더하는 것은 다음뿐이다.
  - Spec 기준 입력 변환과 사전 점검 (필수 입력 누락·미선언 입력·검증 불가 기대값 → ERROR)
  - BLOCKED / QUARANTINED 케이스 분리 (실행하지 않고 PASS로 집계하지 않음)
  - 판정 집계 (실행 케이스가 0건이면 PASS가 아님)

처분(BLOCKED / QUARANTINED)의 근거는 출처가 있는 기록된 결정(RecordedDisposition)뿐이다.
GroundTruthCase에는 상태 필드가 없고, notes 앞머리 "BLOCKED:" / "QUARANTINED:"는 자유 텍스트라
정식 계약으로 쓰지 않는다. notes 표기는 기록된 결정과의 일치 여부를 확인하는 데만 쓰며,
기록된 결정 없이 notes에만 표기된 케이스는 실행하지 않고 ERROR로 드러낸다.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Any

from modules.factory.engine import CalculationContext, CalculationEngine
from modules.factory.ground_truth import GroundTruthCase, GroundTruthSuite
from modules.factory.parity import (
    CaseParityResult,
    ParityReport,
    ParityStatus,
    run_parity_test,
)
from modules.factory.schemas.calculator_spec import CalculatorSpec, validate_spec
from modules.factory.semantics import CalculationSemantics

# Ground Truth 케이스 처분. 기존 데이터 관례(CQ-10)는 notes 앞머리 "BLOCKED:" / "QUARANTINED:"
DISPOSITION_BLOCKED = "BLOCKED"
DISPOSITION_QUARANTINED = "QUARANTINED"
EXCLUDED_DISPOSITIONS = (DISPOSITION_BLOCKED, DISPOSITION_QUARANTINED)


def case_label(case: GroundTruthCase) -> str:
    """보고용 케이스 이름. 사용자 정의 case_id가 없으면 내부 id."""
    return case.case_id or case.id


def disposition_from_notes(case: GroundTruthCase) -> str | None:
    """notes 앞머리 표기를 읽는다. 처분의 근거가 아니라 기록된 결정과의 대조용이다."""
    head = (case.notes or "").lstrip().upper()
    for disposition in EXCLUDED_DISPOSITIONS:
        if head.startswith(disposition + ":"):
            return disposition
    return None


@dataclass(frozen=True)
class RecordedDisposition:
    """출처가 있는 케이스 처분 결정. case_id 또는 inputs로 케이스를 찾는다.

    inputs로 찾으면 case_id가 다른 GT 사본(이름 / UUID)에도 같은 결정을 적용할 수 있다.
    """
    disposition: str
    source: str
    case_id: str | None = None
    inputs: tuple[tuple[str, Any], ...] | None = None

    def matches(self, case: GroundTruthCase) -> bool:
        if self.case_id is not None and self.case_id in (case.case_id, case.id):
            return True
        return self.inputs is not None and dict(self.inputs) == case.inputs


_CQ10_RECORDS = (
    "Notion 🧪 계산기 품질강화: CALCMATE-CQ10-GT6-GT8-RESOLUTION-01, "
    "CALCMATE-CQ10-GT-REMAINING-RESOLUTION-01 (2026-10-15)"
)

# Loan Ground Truth v1.0.0의 기록된 처분. 기대값 출처·반올림 근거가 미확정이라 정상 판정에서 제외한다.
LOAN_RECORDED_DISPOSITIONS: tuple[RecordedDisposition, ...] = (
    RecordedDisposition(  # GT6
        DISPOSITION_BLOCKED, _CQ10_RECORDS,
        inputs=(("principal", 1000000000000), ("annual_rate", 5.0), ("term_years", 30)),
    ),
    RecordedDisposition(  # GT7
        DISPOSITION_QUARANTINED, _CQ10_RECORDS,
        inputs=(("principal", 100000000), ("annual_rate", 1000.0), ("term_years", 30)),
    ),
    RecordedDisposition(  # GT8
        DISPOSITION_QUARANTINED, _CQ10_RECORDS,
        inputs=(("principal", 100000000), ("annual_rate", 5.0), ("term_years", 100)),
    ),
)


@dataclass
class ExcludedCase:
    """실행하지 않은 BLOCKED / QUARANTINED 케이스."""
    case_id: str
    disposition: str
    source: str
    notes_annotation: str | None = None  # notes 앞머리 표기(대조 결과 기록용)

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "disposition": self.disposition,
            "source": self.source,
            "notes_annotation": self.notes_annotation,
        }


@dataclass
class GroundTruthReferenceRun:
    """Ground Truth → Reference Engine 실행 결과.

    parity_report는 실행한 케이스만 담는다. excluded는 PASS/FAIL 어디에도 집계하지 않는다.
    """
    calculator_id: str
    suite_id: str
    suite_version: str
    engine_name: str
    parity_report: ParityReport | None = None
    excluded: list[ExcludedCase] = field(default_factory=list)
    setup_errors: list[str] = field(default_factory=list)

    def case_statuses(self) -> dict[str, str]:
        statuses: dict[str, str] = {}
        if self.parity_report:
            for result in self.parity_report.case_results:
                statuses[result.case_id] = result.status.value
        for excluded in self.excluded:
            statuses[excluded.case_id] = excluded.disposition
        return statuses

    def counts(self) -> dict[str, int]:
        report = self.parity_report
        return {
            "executed": report.total_cases if report else 0,
            "passed": report.passed_cases if report else 0,
            "failed": report.failed_cases if report else 0,
            "error": report.error_cases if report else 0,
            "blocked": sum(1 for e in self.excluded if e.disposition == DISPOSITION_BLOCKED),
            "quarantined": sum(1 for e in self.excluded if e.disposition == DISPOSITION_QUARANTINED),
        }

    def overall_status(self) -> ParityStatus:
        """PASS는 실행 케이스가 1건 이상이고 모두 PASS일 때만. 제외 케이스는 판정에 쓰지 않는다."""
        if self.setup_errors:
            return ParityStatus.ERROR
        report = self.parity_report
        if report is None or report.total_cases == 0:
            return ParityStatus.SKIPPED
        if report.failed_cases or report.error_cases:
            return ParityStatus.FAIL
        if report.passed_cases == report.total_cases:
            return ParityStatus.PASS
        return ParityStatus.SKIPPED

    def to_dict(self) -> dict:
        return {
            "calculator_id": self.calculator_id,
            "suite_id": self.suite_id,
            "suite_version": self.suite_version,
            "engine_name": self.engine_name,
            "overall_status": self.overall_status().value,
            "counts": self.counts(),
            "case_statuses": self.case_statuses(),
            "excluded": [e.to_dict() for e in self.excluded],
            "setup_errors": list(self.setup_errors),
            "parity_report": self.parity_report.to_dict() if self.parity_report else None,
        }


def _precheck_case(case: GroundTruthCase, spec: CalculatorSpec) -> tuple[GroundTruthCase | None, str | None]:
    """Spec 기준으로 GT 입력·기대값을 점검하고 엔진 입력용 케이스를 만든다.

    반환: (실행할 케이스, None) 또는 (None, ERROR 사유)
    """
    declared_inputs = {f.name for f in spec.inputs}
    required_inputs = {f.name for f in spec.inputs if f.required}
    declared_outputs = {f.name for f in spec.outputs}

    missing = sorted(required_inputs - set(case.inputs))
    if missing:
        return None, f"required inputs missing from Ground Truth case: {missing}"
    undeclared = sorted(set(case.inputs) - declared_inputs)
    if undeclared:
        return None, f"Ground Truth inputs not declared in Spec: {undeclared}"

    unverifiable = sorted(set(case.expected_outputs) - declared_outputs)
    if unverifiable:
        return None, f"expected outputs not declared in Spec outputs: {unverifiable}"
    # 필수 출력의 기대값이 없으면 run_parity_test가 Reference끼리 비교하게 되어 검증이 아니다.
    no_expected = sorted(set(spec.result_contract.required_outputs) - set(case.expected_outputs))
    if no_expected:
        return None, f"required outputs without Ground Truth expected value: {no_expected}"

    return replace(case, inputs={k: case.inputs[k] for k in case.inputs if k in declared_inputs}), None


def run_ground_truth_reference(
    suite: GroundTruthSuite,
    spec: CalculatorSpec,
    reference_engine: CalculationEngine,
    recorded_dispositions: tuple[RecordedDisposition, ...] | list[RecordedDisposition] = (),
    context: CalculationContext | None = None,
) -> GroundTruthReferenceRun:
    """Ground Truth 스위트를 Reference Engine으로 계산하고 기존 Parity 계약으로 판정한다.

    Args:
        suite: Ground Truth 스위트 (원본은 수정하지 않는다)
        spec: 입력·출력·결과 계약의 기준이 되는 CalculatorSpec
        reference_engine: CQ-19 ReferenceEngineAdapter 등 CalculationEngine
        recorded_dispositions: 출처가 있는 처분 결정. notes 표기와 다르면 설정 오류로 처리한다.
        context: 계산 컨텍스트

    Returns:
        GroundTruthReferenceRun. 비교 결과는 run_parity_test의 ParityReport를 그대로 담는다.
    """
    run = GroundTruthReferenceRun(
        calculator_id=suite.calculator_id,
        suite_id=suite.suite_id,
        suite_version=suite.version,
        engine_name=reference_engine.engine_name,
    )

    valid, spec_errors = validate_spec(spec)
    if not valid:
        run.setup_errors.extend(f"spec: {e}" for e in spec_errors)
        return run

    for record in recorded_dispositions:
        if record.disposition not in EXCLUDED_DISPOSITIONS:
            run.setup_errors.append(f"invalid recorded disposition: {record.disposition} ({record.source})")
        if not record.source:
            run.setup_errors.append(f"recorded disposition without source: {record}")
    if run.setup_errors:
        return run

    active: list[GroundTruthCase] = []
    precheck_errors: list[CaseParityResult] = []
    for case in suite.cases:
        label = case_label(case)
        noted = disposition_from_notes(case)
        matched = [r for r in recorded_dispositions if r.matches(case)]
        if len(matched) > 1:
            run.setup_errors.append(f"multiple recorded dispositions match {label}")
            continue
        if matched:
            record = matched[0]
            if noted and noted != record.disposition:
                run.setup_errors.append(
                    f"disposition conflict for {label}: notes={noted}, recorded={record.disposition}"
                )
                continue
            run.excluded.append(ExcludedCase(label, record.disposition, record.source, noted))
            continue
        if noted:
            # notes에만 있는 표기는 근거가 확인되지 않았으므로 실행도 PASS 집계도 하지 않는다
            precheck_errors.append(CaseParityResult(
                case_id=label, status=ParityStatus.ERROR,
                error_message=f"unconfirmed disposition annotation in notes ({noted}); no recorded decision",
            ))
            continue

        prepared, error = _precheck_case(case, spec)
        if error:
            precheck_errors.append(CaseParityResult(case_id=label, status=ParityStatus.ERROR, error_message=error))
            continue
        # ParityReport는 case.id로 결과를 적으므로 보고용 이름으로 맞춘다
        active.append(replace(prepared, id=label))

    if run.setup_errors:
        return run

    semantics = CalculationSemantics(calculator_id=spec.id or suite.calculator_id, version=suite.spec_version)
    # CQ-19 ReferenceEngineAdapter는 semantics.spec으로 Spec 계약을 읽는다(hasattr 기반)
    semantics.spec = spec

    active_suite = GroundTruthSuite(
        suite_id=suite.suite_id,
        calculator_id=suite.calculator_id,
        version=suite.version,
        spec_version=suite.spec_version,
        status=suite.status,
        cases=active,
    )
    # Ground Truth와 Reference Engine의 비교이므로 production 자리에도 같은 엔진을 넣는다.
    # 기대값이 있는 필드는 run_parity_test가 기대값 기준으로 판정한다. 같은 엔진끼리의
    # schedule 일치는 독립 검증 증거가 아니다.
    report = run_parity_test(active_suite, reference_engine, reference_engine, semantics, {}, {}, context)

    for result in precheck_errors:
        report.case_results.append(result)
        report.error_cases += 1
        report.total_cases += 1
    run.parity_report = report
    return run
