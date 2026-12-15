# -*- coding: utf-8 -*-
"""
CALCMATE-FACTORY-M1-GATE-RUNNER-FAIL-CLOSED-01 — QualityGateRunner fail-closed 회귀 테스트

정책 (사용자 승인):
  - CRITICAL 게이트의 FAIL / ERROR / SKIPPED 는 모두 HOLD (SKIPPED 예외 없음)
  - CRITICAL ERROR 는 실행 중단
  - Spec 의 필수 게이트가 하나라도 실행되지 않으면 HOLD
  - 미등록 게이트 ID 는 ERROR + HOLD
  - 필수 게이트를 확인할 Spec 이 없으면 PASS 로 취급하지 않음 (HOLD)
  - HIGH 이하 게이트의 SKIPPED 는 기존 동작 유지 (HOLD 아님)

대역 게이트는 GATE_REGISTRY 에 등록해 실제 QualityGateRunner.run() / 판정 / 요약 코드를
그대로 통과시킨다. 판정 로직 자체는 대역으로 바꾸지 않는다.
운영 DB / Registry / _site / 네트워크에 접근하지 않는다.
"""

import pytest

from modules.factory.gates import (
    GATE_REGISTRY,
    GateResult,
    GateSeverity,
    GateStatus,
    QualityGate,
    QualityGateContext,
    QualityGateRunner,
    get_required_gates_for_spec,
)
from modules.factory.schemas import (
    CalculatorSpec,
    CalculatorTier,
    ComplexityLevel,
    InputField,
    OutputField,
    RiskLevel,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _make_gate(gate_id, severity=GateSeverity.CRITICAL, status=GateStatus.PASS,
               raises=False, calls=None):
    """지정한 결과를 내는 대역 게이트 클래스. 판정은 실제 Runner 가 한다."""

    class _FakeGate(QualityGate):
        def __init__(self):
            super().__init__(gate_id, f"fake:{gate_id}", severity)

        def execute(self, context):
            if calls is not None:
                calls.append(gate_id)
            if raises:
                raise RuntimeError(f"boom in {gate_id}")
            return GateResult(self.gate_id, self.name, self.severity, status)

    return _FakeGate


def _spec():
    """Tier C / Risk MEDIUM — 필수 게이트: 기본 9개 + ReleaseGate."""
    return CalculatorSpec(
        id="m1-test-calc",
        slug="m1-test-calculator",
        title="M1 테스트 계산기",
        category="테스트",
        description="fail-closed 회귀 테스트용",
        tier=CalculatorTier.C,
        risk_level=RiskLevel.MEDIUM,
        complexity_level=ComplexityLevel.MEDIUM,
        inputs=[InputField(name="a", label="A", type="number", required=True, min=0)],
        outputs=[OutputField(name="r", label="R", type="number", precision=0)],
    )


def _register_all_required_pass(monkeypatch, spec, overrides=None, calls=None):
    """Spec 의 필수 게이트 전부를 PASS 대역으로 등록. overrides 로 일부만 바꾼다."""
    overrides = overrides or {}
    required = get_required_gates_for_spec(spec)
    for gid in required:
        real_severity = GATE_REGISTRY[gid]().severity
        kwargs = {"severity": real_severity, "status": GateStatus.PASS, "calls": calls}
        kwargs.update(overrides.get(gid, {}))
        monkeypatch.setitem(GATE_REGISTRY, gid, _make_gate(gid, **kwargs))
    return required


def _hold(runner):
    return runner.to_dict()["hold_required"]


def _status(runner):
    return runner.to_summary_json()["status"]


# ---------------------------------------------------------------------------
# 1. CRITICAL + FAIL -> HOLD (기존 동작 유지: 실행 중단)
# ---------------------------------------------------------------------------

def test_critical_fail_holds_and_stops(monkeypatch):
    spec, calls = _spec(), []
    required = _register_all_required_pass(
        monkeypatch, spec, calls=calls,
        overrides={"SemanticsGate": {"status": GateStatus.FAIL}})
    runner = QualityGateRunner(required)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    assert results[-1].gate_id == "SemanticsGate"
    assert results[-1].status == GateStatus.FAIL
    assert "GroundTruthGate" not in calls          # 중단됨
    assert runner.has_critical_fail() is True
    assert _hold(runner) is True
    assert _status(runner) != "PASS"


# ---------------------------------------------------------------------------
# 2. CRITICAL + ERROR -> HOLD + 실행 중단
# ---------------------------------------------------------------------------

def test_critical_error_holds_and_stops(monkeypatch):
    spec, calls = _spec(), []
    required = _register_all_required_pass(
        monkeypatch, spec, calls=calls,
        overrides={"SemanticsGate": {"raises": True}})
    runner = QualityGateRunner(required)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    assert results[-1].gate_id == "SemanticsGate"
    assert results[-1].status == GateStatus.ERROR
    assert results[-1].severity == GateSeverity.CRITICAL
    assert "GroundTruthGate" not in calls          # ERROR 뒤 게이트는 실행되지 않음
    assert runner.has_critical_fail() is True
    assert _hold(runner) is True
    assert _status(runner) != "PASS"


# ---------------------------------------------------------------------------
# 3. CRITICAL + SKIPPED -> HOLD (예외 없음)
# ---------------------------------------------------------------------------

def test_critical_skipped_holds(monkeypatch):
    spec = _spec()
    required = _register_all_required_pass(
        monkeypatch, spec,
        overrides={"GroundTruthGate": {"status": GateStatus.SKIPPED}})
    runner = QualityGateRunner(required)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    skipped = [r for r in results if r.gate_id == "GroundTruthGate"][0]
    assert skipped.status == GateStatus.SKIPPED
    assert skipped.severity == GateSeverity.CRITICAL
    assert runner.has_critical_fail() is True
    assert _hold(runner) is True
    assert _status(runner) != "PASS"


def test_real_critical_gates_skipping_without_inputs_hold():
    """실제 게이트로 결함 재현: GT / Parity / Semantics 입력 없이 실행하면
    GroundTruthGate·ReferenceParityGate·NumericGate 가 CRITICAL SKIPPED 를 낸다.
    수정 전에는 이 상태가 hold_required=False, status=PASS 였다."""
    runner = QualityGateRunner(["GroundTruthGate", "ReferenceParityGate", "NumericGate"])
    results = runner.run(QualityGateContext(calculator_spec=_spec()))

    assert [r.status for r in results] == [GateStatus.SKIPPED] * 3
    assert all(r.severity == GateSeverity.CRITICAL for r in results)
    assert _hold(runner) is True
    assert _status(runner) != "PASS"


# ---------------------------------------------------------------------------
# 4. 필수 게이트 누락 -> HOLD
# ---------------------------------------------------------------------------

def test_missing_required_critical_gate_holds(monkeypatch):
    spec = _spec()
    required = _register_all_required_pass(monkeypatch, spec)
    subset = [g for g in required if g != "ReferenceParityGate"]   # 호출자가 임의 생략
    runner = QualityGateRunner(subset)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    assert all(r.status == GateStatus.PASS for r in results)       # 실행된 것은 전부 PASS
    assert _hold(runner) is True                                   # 그래도 HOLD
    assert _status(runner) != "PASS"
    assert "ReferenceParityGate" in runner.to_dict()["missing_required_gates"]


# ---------------------------------------------------------------------------
# 5. 미등록 게이트 ID -> ERROR + HOLD
# ---------------------------------------------------------------------------

def test_unregistered_gate_id_errors_and_holds(monkeypatch):
    spec, calls = _spec(), []
    required = _register_all_required_pass(monkeypatch, spec, calls=calls)
    runner = QualityGateRunner(["NoSuchGate"] + required)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    assert len(results) == 1
    assert results[0].gate_id == "NoSuchGate"
    assert results[0].status == GateStatus.ERROR
    assert calls == []                                             # 이후 게이트 미실행
    assert _hold(runner) is True
    assert _status(runner) != "PASS"


# ---------------------------------------------------------------------------
# 6. HIGH 이하 SKIPPED -> 기존 정책 유지 (HOLD 아님)
# ---------------------------------------------------------------------------

def test_high_severity_skipped_does_not_hold(monkeypatch):
    spec = _spec()
    required = _register_all_required_pass(
        monkeypatch, spec,
        overrides={"UIGate": {"status": GateStatus.SKIPPED},
                   "ContentConsistencyGate": {"status": GateStatus.SKIPPED}})
    assert GATE_REGISTRY["UIGate"]().severity == GateSeverity.HIGH
    runner = QualityGateRunner(required)
    runner.run(QualityGateContext(calculator_spec=spec))

    assert runner.has_critical_fail() is False
    assert _hold(runner) is False
    assert _status(runner) == "PASS"
    assert runner.to_dict()["skipped"] == 2


def test_high_severity_error_is_not_pass_but_not_critical_hold(monkeypatch):
    """HIGH ERROR 의 기존 동작: 실행은 계속, 전체 상태는 ERROR (PASS 아님)."""
    spec, calls = _spec(), []
    required = _register_all_required_pass(
        monkeypatch, spec, calls=calls, overrides={"UIGate": {"raises": True}})
    runner = QualityGateRunner(required)
    runner.run(QualityGateContext(calculator_spec=spec))

    assert "ContentConsistencyGate" in calls       # HIGH ERROR 는 중단하지 않음
    assert runner.has_critical_fail() is False
    assert _status(runner) == "ERROR"


# ---------------------------------------------------------------------------
# 7 / 8. hold_required ↔ 전체 상태 ↔ JSON 요약 일관성
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("scenario", [
    "all_pass", "critical_fail", "critical_error", "critical_skipped",
    "missing_required", "unregistered", "no_spec", "high_skipped",
])
def test_hold_and_summary_are_consistent(monkeypatch, scenario):
    spec = _spec()
    overrides = {
        "critical_fail": {"NumericGate": {"status": GateStatus.FAIL}},
        "critical_error": {"NumericGate": {"raises": True}},
        "critical_skipped": {"NumericGate": {"status": GateStatus.SKIPPED}},
        "high_skipped": {"UIGate": {"status": GateStatus.SKIPPED}},
    }.get(scenario, {})
    required = _register_all_required_pass(monkeypatch, spec, overrides=overrides)
    gate_ids = list(required)
    if scenario == "missing_required":
        gate_ids.remove("SpecGate")
    if scenario == "unregistered":
        gate_ids.append("NoSuchGate")
    context = QualityGateContext(calculator_spec=None if scenario == "no_spec" else spec)

    runner = QualityGateRunner(gate_ids)
    runner.run(context)
    d = runner.to_dict()
    s = runner.to_summary_json()

    expect_hold = scenario not in ("all_pass", "high_skipped")
    assert d["hold_required"] is expect_hold
    assert runner.is_hold_required() is expect_hold
    assert s["summary"]["hold_required"] is expect_hold
    assert (s["status"] == "PASS") is (not expect_hold)            # HOLD 인데 PASS 인 경로 없음
    if expect_hold:
        assert d["hold_reasons"], "HOLD 사유가 기록돼야 한다"
    else:
        assert d["hold_reasons"] == []


# ---------------------------------------------------------------------------
# 9. 모든 필수 게이트 PASS -> 정상 통과
# ---------------------------------------------------------------------------

def test_all_required_gates_pass_is_ready(monkeypatch):
    spec = _spec()
    required = _register_all_required_pass(monkeypatch, spec)
    runner = QualityGateRunner(required)
    results = runner.run(QualityGateContext(calculator_spec=spec))

    assert [r.gate_id for r in results] == required
    assert all(r.status == GateStatus.PASS for r in results)
    assert runner.has_critical_fail() is False
    assert _hold(runner) is False
    assert _status(runner) == "PASS"
    assert runner.to_dict()["missing_required_gates"] == []


# ---------------------------------------------------------------------------
# 10. Spec 없는 호출 — run() 반환 계약은 유지, 판정은 안전하게 HOLD
# ---------------------------------------------------------------------------

def test_no_spec_keeps_result_contract_but_never_passes(monkeypatch):
    monkeypatch.setitem(GATE_REGISTRY, "OnlyGate", _make_gate("OnlyGate"))
    runner = QualityGateRunner(["OnlyGate"])
    results = runner.run(QualityGateContext())                     # spec 없음

    # 기존 계약: run() 은 실행된 게이트의 GateResult 리스트만 돌려준다 (합성 결과 없음)
    assert len(results) == 1
    assert results[0].status == GateStatus.PASS
    assert runner.get_results() == results
    assert runner.has_critical_fail() is False                     # 게이트 자체는 실패 아님
    # 그러나 필수 게이트를 확인할 수 없으므로 PASS 가 아니다
    assert _hold(runner) is True
    assert _status(runner) == "HOLD"


def test_state_is_reset_between_runs(monkeypatch):
    """같은 runner 를 다시 실행하면 이전 실행의 HOLD 사유가 남지 않는다."""
    spec = _spec()
    required = _register_all_required_pass(monkeypatch, spec)
    runner = QualityGateRunner(required)
    runner.run(QualityGateContext())                               # no spec -> HOLD
    assert _hold(runner) is True
    runner.run(QualityGateContext(calculator_spec=spec))           # 정상
    assert _hold(runner) is False
    assert _status(runner) == "PASS"
