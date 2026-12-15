# -*- coding: utf-8 -*-
"""
CQ-20 — Ground Truth → Reference Engine → CalculationResult → Parity 연결 테스트.

오류 경로는 스텁 엔진으로, 실제 Loan Ground Truth는 ReferenceEngineAdapter(mortgagemath)로 검증한다.
"""

import dataclasses
from pathlib import Path

import pytest

from modules.factory.engine import (
    CalculationContext,
    CalculationEngine,
    CalculationResult,
    CalculationStatus,
    CalculationError,
    FailureCode,
)
from modules.factory.gates import GateStatus, QualityGateContext, ReferenceParityGate
from modules.factory.ground_truth import GroundTruthCase, GroundTruthSuite, GroundTruthSource
from modules.factory.parity import ParityStatus
from modules.factory.parity.ground_truth_reference import (
    DISPOSITION_BLOCKED,
    DISPOSITION_QUARANTINED,
    LOAN_RECORDED_DISPOSITIONS,
    RecordedDisposition,
    disposition_from_notes,
    run_ground_truth_reference,
)
from modules.factory.schemas.calculator_spec import (
    CalculatorSpec,
    InputField,
    OutputField,
    ResultContract,
    RoundingPolicyRef,
)
from modules.factory.semantics import CalculationSemantics

REPO_ROOT = Path(__file__).resolve().parents[3]
CALCULATOR_ID = "loan-repayment-calculator"
OUTPUTS = ["monthly_payment", "total_interest", "total_payment"]


def loan_spec(**overrides) -> CalculatorSpec:
    values = dict(
        slug=CALCULATOR_ID,
        title="대출 상환 계산기",
        category="금융/대출",
        inputs=[
            InputField(name="principal", label="대출원금", type="number", unit="원"),
            InputField(name="annual_rate", label="연이율", type="number", unit="%"),
            InputField(name="term_years", label="대출기간", type="integer", unit="년"),
        ],
        outputs=[OutputField(name=n, label=n, type="number", unit="원") for n in OUTPUTS],
        result_contract=ResultContract(required_outputs=list(OUTPUTS)),
        # CQ-12 계약: 월 상환액만 HALF_UP 원 단위
        rounding=RoundingPolicyRef(mode="HALF_UP", precision=0, apply_to=["monthly_payment"]),
    )
    values.update(overrides)
    return CalculatorSpec(**values)


def gt_case(case_id="C1", expected=None, notes="", inputs=None, **tolerances) -> GroundTruthCase:
    return GroundTruthCase(
        case_id=case_id,
        calculator_id=CALCULATOR_ID,
        inputs=inputs if inputs is not None else {"principal": 100, "annual_rate": 5.0, "term_years": 1},
        expected_outputs=expected or {"monthly_payment": 10, "total_interest": 20, "total_payment": 120},
        source=GroundTruthSource.MATHEMATICAL_KNOWN_VALUE,
        notes=notes,
        tolerance=tolerances.get("tolerance", 0.0),
        tolerance_interest=tolerances.get("tolerance_interest"),
        tolerance_total_payment=tolerances.get("tolerance_total_payment"),
    )


def suite_of(*cases) -> GroundTruthSuite:
    return GroundTruthSuite(suite_id="s1", calculator_id=CALCULATOR_ID, cases=list(cases))


def recorded(case_id, disposition, source="TEST-DECISION-01"):
    return RecordedDisposition(disposition, source, case_id=case_id)


class StubEngine(CalculationEngine):
    """정해진 출력이나 실패를 돌려주는 엔진. 호출 횟수를 센다."""

    def __init__(self, outputs=None, fail=False):
        self.outputs = outputs if outputs is not None else {"monthly_payment": 10, "total_interest": 20, "total_payment": 120}
        self.fail = fail
        self.calls = 0

    @property
    def engine_name(self):
        return "stub"

    @property
    def engine_version(self):
        return "0"

    def get_supported_features(self):
        return []

    def validate_inputs(self, semantics, inputs):
        return True, []

    def calculate(self, semantics, inputs, context, parameters, evidence):
        self.calls += 1
        if self.fail:
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                errors=[CalculationError(code=FailureCode.CALCULATION_ERROR, user_message="x", diagnostic="stub failure")],
            )
        return CalculationResult(status=CalculationStatus.SUCCESS, outputs=dict(self.outputs))


def adapter_with(engine):
    from modules.factory.engine.adapters import ReferenceEngineAdapter
    adapter = ReferenceEngineAdapter()
    adapter._engine = engine
    return adapter


class TestConnectorContract:
    def test_matching_outputs_pass(self):
        run = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), StubEngine())
        assert run.overall_status() == ParityStatus.PASS
        assert run.case_statuses() == {"C1": "PASS"}

    def test_invalid_spec_is_error_and_nothing_runs(self):
        engine = StubEngine()
        run = run_ground_truth_reference(suite_of(gt_case()), loan_spec(slug=""), engine)
        assert run.overall_status() == ParityStatus.ERROR
        assert any("slug is required" in e for e in run.setup_errors)
        assert engine.calls == 0

    def test_engine_failure_is_case_error(self):
        run = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), adapter_with(StubEngine(fail=True)))
        assert run.case_statuses() == {"C1": "ERROR"}
        assert run.overall_status() == ParityStatus.FAIL

    def test_missing_required_output_is_result_contract_error(self):
        # ResultContract(어댑터) 책임: 필수 출력 누락 → 엔진 결과 FAILURE → Parity ERROR
        adapter = adapter_with(StubEngine(outputs={"monthly_payment": 10, "total_interest": 20}))
        run = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), adapter)
        assert run.case_statuses() == {"C1": "ERROR"}
        result = run.parity_report.case_results[0].reference_result
        assert [e.field_name for e in result.errors] == ["total_payment"]

    def test_wrong_value_is_parity_fail_not_error(self):
        # Parity 책임: 출력은 다 있지만 값이 틀림 → FAIL
        adapter = adapter_with(StubEngine(outputs={"monthly_payment": 11, "total_interest": 20, "total_payment": 120}))
        run = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), adapter)
        assert run.case_statuses() == {"C1": "FAIL"}

    def test_missing_required_input_is_error(self):
        engine = StubEngine()
        case = gt_case(inputs={"principal": 100, "annual_rate": 5.0})
        run = run_ground_truth_reference(suite_of(case), loan_spec(), engine)
        assert run.case_statuses() == {"C1": "ERROR"}
        assert "term_years" in run.parity_report.case_results[0].error_message
        assert engine.calls == 0

    def test_undeclared_input_is_error(self):
        case = gt_case(inputs={"principal": 100, "annual_rate": 5.0, "term_years": 1, "fee": 1})
        run = run_ground_truth_reference(suite_of(case), loan_spec(), StubEngine())
        assert run.case_statuses() == {"C1": "ERROR"}

    def test_required_output_without_expected_is_error(self):
        case = gt_case(expected={"monthly_payment": 10, "total_interest": 20})
        run = run_ground_truth_reference(suite_of(case), loan_spec(), StubEngine())
        assert run.case_statuses() == {"C1": "ERROR"}

    def test_field_tolerances_follow_cq03_mapping(self):
        # total_interest 30 차이, total_payment 4 차이
        engine = StubEngine(outputs={"monthly_payment": 10, "total_interest": 50, "total_payment": 124})
        loose = gt_case(tolerance=0.0, tolerance_interest=30.0, tolerance_total_payment=4.0)
        tight_interest = gt_case(case_id="C2", tolerance=0.0, tolerance_interest=29.0, tolerance_total_payment=4.0)
        tight_payment = gt_case(case_id="C3", tolerance=0.0, tolerance_interest=30.0, tolerance_total_payment=3.0)
        run = run_ground_truth_reference(suite_of(loose, tight_interest, tight_payment), loan_spec(), engine)
        assert run.case_statuses() == {"C1": "PASS", "C2": "FAIL", "C3": "FAIL"}

    def test_field_tolerance_none_falls_back_to_case_tolerance(self):
        engine = StubEngine(outputs={"monthly_payment": 10, "total_interest": 22, "total_payment": 122})
        run = run_ground_truth_reference(suite_of(gt_case(tolerance=2.0)), loan_spec(), engine)
        assert run.case_statuses() == {"C1": "PASS"}

    def test_invalid_tolerance_is_error_not_pass(self):
        run = run_ground_truth_reference(suite_of(gt_case(tolerance_interest=-1.0)), loan_spec(), StubEngine())
        assert run.case_statuses() == {"C1": "ERROR"}

    def test_reference_parity_gate_consumes_report(self):
        ok = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), StubEngine())
        bad = run_ground_truth_reference(suite_of(gt_case()), loan_spec(), StubEngine(fail=True))
        gate = ReferenceParityGate()
        assert gate.execute(QualityGateContext(parity_report=ok.parity_report)).status == GateStatus.PASS
        assert gate.execute(QualityGateContext(parity_report=bad.parity_report)).status == GateStatus.FAIL


class TestSpecConnection:
    """CQ-19 어댑터는 semantics.spec을 hasattr로 읽는다. 그 연결이 실제로 쓰이는지 확인한다."""

    def test_semantics_has_no_spec_field(self):
        assert "spec" not in {f.name for f in dataclasses.fields(CalculationSemantics)}
        with pytest.raises(TypeError):
            CalculationSemantics(calculator_id=CALCULATOR_ID, spec=loan_spec())

    def test_attached_spec_is_enforced_by_adapter(self):
        adapter = adapter_with(StubEngine(outputs={"monthly_payment": 10}))
        args = ({"principal": 1}, CalculationContext(), {}, {})

        plain = CalculationSemantics(calculator_id=CALCULATOR_ID)
        assert adapter.calculate(plain, *args).status == CalculationStatus.SUCCESS  # spec 없으면 계약 검증 없음

        with_spec = CalculationSemantics(calculator_id=CALCULATOR_ID)
        with_spec.spec = loan_spec()
        assert adapter.calculate(with_spec, *args).status == CalculationStatus.FAILURE

    def test_attached_spec_rounding_is_applied(self):
        adapter = adapter_with(StubEngine(outputs={"monthly_payment": 10.5, "total_interest": 20.4, "total_payment": 120.6}))
        semantics = CalculationSemantics(calculator_id=CALCULATOR_ID)
        semantics.spec = loan_spec()
        result = adapter.calculate(semantics, {}, CalculationContext(), {}, {})
        # apply_to=["monthly_payment"]만 HALF_UP 원 단위
        assert result.outputs == {"monthly_payment": 11.0, "total_interest": 20.4, "total_payment": 120.6}


class TestDispositions:
    def test_notes_annotation_is_parsed_for_cross_check(self):
        assert disposition_from_notes(gt_case(notes="BLOCKED: x")) == DISPOSITION_BLOCKED
        assert disposition_from_notes(gt_case(notes="  quarantined: y")) == DISPOSITION_QUARANTINED
        assert disposition_from_notes(gt_case(notes="see BLOCKED: later")) is None

    def test_recorded_cases_do_not_run_or_pass(self):
        engine = StubEngine()
        cases = [gt_case("A"), gt_case("B"), gt_case("Q")]
        run = run_ground_truth_reference(
            suite_of(*cases), loan_spec(), engine,
            recorded_dispositions=[recorded("B", DISPOSITION_BLOCKED), recorded("Q", DISPOSITION_QUARANTINED)],
        )
        assert run.case_statuses() == {"A": "PASS", "B": "BLOCKED", "Q": "QUARANTINED"}
        assert run.counts() == {"executed": 1, "passed": 1, "failed": 0, "error": 0, "blocked": 1, "quarantined": 1}
        assert {e.source for e in run.excluded} == {"TEST-DECISION-01"}
        # run_parity_test는 케이스당 ref·prod 자리로 2번 호출한다
        assert engine.calls == 2

    def test_notes_only_annotation_is_not_trusted(self):
        engine = StubEngine()
        run = run_ground_truth_reference(suite_of(gt_case("B", notes="BLOCKED: unverified")), loan_spec(), engine)
        assert run.case_statuses() == {"B": "ERROR"}
        assert run.overall_status() == ParityStatus.FAIL
        assert engine.calls == 0

    def test_notes_matching_recorded_decision_is_kept(self):
        run = run_ground_truth_reference(
            suite_of(gt_case("B", notes="BLOCKED: x")), loan_spec(), StubEngine(),
            recorded_dispositions=[recorded("B", DISPOSITION_BLOCKED)],
        )
        assert run.excluded[0].notes_annotation == DISPOSITION_BLOCKED

    def test_notes_conflicting_with_recorded_decision_is_error(self):
        run = run_ground_truth_reference(
            suite_of(gt_case("B", notes="BLOCKED: x")), loan_spec(), StubEngine(),
            recorded_dispositions=[recorded("B", DISPOSITION_QUARANTINED)],
        )
        assert run.overall_status() == ParityStatus.ERROR

    def test_recorded_by_inputs(self):
        case = gt_case("X", inputs={"principal": 7, "annual_rate": 1.0, "term_years": 2})
        record = RecordedDisposition(DISPOSITION_QUARANTINED, "TEST", inputs=(("principal", 7), ("annual_rate", 1.0), ("term_years", 2)))
        run = run_ground_truth_reference(suite_of(case), loan_spec(), StubEngine(), recorded_dispositions=[record])
        assert run.case_statuses() == {"X": "QUARANTINED"}

    def test_invalid_or_unsourced_record_is_error(self):
        for bad in (recorded("X", "PASS"), recorded("X", DISPOSITION_BLOCKED, source="")):
            run = run_ground_truth_reference(suite_of(gt_case("X")), loan_spec(), StubEngine(), recorded_dispositions=[bad])
            assert run.overall_status() == ParityStatus.ERROR

    def test_multiple_matching_records_is_error(self):
        records = [recorded("X", DISPOSITION_BLOCKED), recorded("X", DISPOSITION_QUARANTINED)]
        run = run_ground_truth_reference(suite_of(gt_case("X")), loan_spec(), StubEngine(), recorded_dispositions=records)
        assert run.overall_status() == ParityStatus.ERROR

    def test_all_excluded_is_not_pass(self):
        run = run_ground_truth_reference(
            suite_of(gt_case("B"), gt_case("Q")), loan_spec(), StubEngine(),
            recorded_dispositions=[recorded("B", DISPOSITION_BLOCKED), recorded("Q", DISPOSITION_QUARANTINED)],
        )
        assert run.overall_status() == ParityStatus.SKIPPED

    def test_empty_suite_is_not_pass(self):
        run = run_ground_truth_reference(suite_of(), loan_spec(), StubEngine())
        assert run.overall_status() == ParityStatus.SKIPPED


def _real_reference_engine():
    pytest.importorskip("mortgagemath")
    pytest.importorskip("formualizer")
    from modules.factory.engine.adapters import ReferenceEngineAdapter
    return ReferenceEngineAdapter()


EXPECTED_LOAN = {
    "GT1": "PASS", "GT2": "PASS", "GT3": "PASS", "GT4": "PASS", "GT5": "PASS",
    "GT6": "BLOCKED", "GT7": "QUARANTINED", "GT8": "QUARANTINED",
}


def _by_gt_number(suite, statuses):
    """case_id(이름 또는 UUID)를 스위트 순서 GT1~GT8로 바꾼다."""
    labels = [c.case_id or c.id for c in suite.cases]
    return {f"GT{i}": statuses[label] for i, label in enumerate(labels, start=1)}


def _annotated_suite():
    from modules.factory.ground_truth.loader import _load_suite_from_file
    path = REPO_ROOT / "modules" / "factory" / "ground_truth" / CALCULATOR_ID / "v1.0.0.json"
    if not path.exists():
        pytest.skip(f"annotated Ground Truth copy not present: {path}")
    return _load_suite_from_file(path, CALCULATOR_ID, "v1.0.0")


def _canonical_suite():
    from modules.factory.ground_truth.loader import LoaderError, load_suite
    try:
        return load_suite(CALCULATOR_ID, "v1.0.0")
    except LoaderError as exc:
        pytest.skip(f"canonical Ground Truth not available: {exc}")


class TestLoanGroundTruth:
    def test_canonical_suite_with_recorded_dispositions(self):
        """정본(ground_truth/, 로더 기본 경로). notes 표기는 없고 기록된 결정으로 처분한다."""
        engine = _real_reference_engine()
        suite = _canonical_suite()
        run = run_ground_truth_reference(suite, loan_spec(), engine, recorded_dispositions=LOAN_RECORDED_DISPOSITIONS)

        assert _by_gt_number(suite, run.case_statuses()) == EXPECTED_LOAN
        assert run.counts() == {"executed": 5, "passed": 5, "failed": 0, "error": 0, "blocked": 1, "quarantined": 2}
        assert run.overall_status() == ParityStatus.PASS
        assert all(e.notes_annotation is None for e in run.excluded)
        gate = ReferenceParityGate().execute(QualityGateContext(parity_report=run.parity_report))
        assert gate.status == GateStatus.PASS
        # 실제 경로에서 Spec 반올림이 적용됐는지 (semantics.spec 연결)
        diagnostics = run.parity_report.case_results[0].reference_result.diagnostics
        assert any("Applied rounding" in d for d in diagnostics)

    def test_annotated_copy_notes_agree_with_recorded_dispositions(self):
        """CQ-10이 notes를 남긴 사본(추적되지 않음). notes 표기가 기록된 결정과 일치해야 한다."""
        engine = _real_reference_engine()
        suite = _annotated_suite()
        run = run_ground_truth_reference(suite, loan_spec(), engine, recorded_dispositions=LOAN_RECORDED_DISPOSITIONS)

        assert run.setup_errors == []
        assert _by_gt_number(suite, run.case_statuses()) == EXPECTED_LOAN
        assert [e.notes_annotation for e in run.excluded] == [e.disposition for e in run.excluded]
        assert run.overall_status() == ParityStatus.PASS

    def test_annotated_copy_without_records_does_not_trust_notes(self):
        engine = _real_reference_engine()
        suite = _annotated_suite()
        run = run_ground_truth_reference(suite, loan_spec(), engine)
        statuses = _by_gt_number(suite, run.case_statuses())
        assert [statuses[f"GT{i}"] for i in range(6, 9)] == ["ERROR", "ERROR", "ERROR"]
        assert run.overall_status() == ParityStatus.FAIL

    def test_canonical_without_records_gt6_to_gt8_fail_rather_than_pass(self):
        """처분 없이 돌리면 GT6~8은 FAIL로 드러난다(격리가 실패를 숨기지 않음)."""
        engine = _real_reference_engine()
        suite = _canonical_suite()
        run = run_ground_truth_reference(suite, loan_spec(), engine)
        statuses = _by_gt_number(suite, run.case_statuses())
        assert [statuses[f"GT{i}"] for i in range(1, 6)] == ["PASS"] * 5
        assert [statuses[f"GT{i}"] for i in range(6, 9)] == ["FAIL", "FAIL", "FAIL"]
        assert run.overall_status() == ParityStatus.FAIL
