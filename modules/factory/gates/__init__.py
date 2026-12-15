# -*- coding: utf-8 -*-
"""
modules.factory.gates — Quality Gate Framework

12개 게이트 계층화. Critical FAIL 시 HOLD. 자동 수정 금지.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any
from uuid import UUID, uuid4

from modules.factory.parity import ParityStatus


class GateStatus(str, Enum):
    """게이트 실행 결과 상태."""
    PASS = "PASS"
    FAIL = "FAIL"
    SKIPPED = "SKIPPED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    ERROR = "ERROR"


class GateSeverity(str, Enum):
    """게이트 중요도."""
    CRITICAL = "CRITICAL"   # 실패 시 HOLD
    HIGH = "HIGH"           # 실패 시 경고, 진행 가능
    MEDIUM = "MEDIUM"       # 정보성
    LOW = "LOW"             # 권장사항


@dataclass
class GateResult:
    """단일 게이트 실행 결과."""
    gate_id: str
    name: str
    severity: GateSeverity
    status: GateStatus
    diagnostics: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)  # evidence_id 리스트
    metadata: dict[str, Any] = field(default_factory=dict)
    executed_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    def is_critical_fail(self) -> bool:
        return self.severity == GateSeverity.CRITICAL and self.status == GateStatus.FAIL

    def to_dict(self) -> dict:
        return {
            "gate_id": self.gate_id,
            "name": self.name,
            "severity": self.severity.value,
            "status": self.status.value,
            "diagnostics": self.diagnostics,
            "evidence": self.evidence,
            "metadata": self.metadata,
            "executed_at": self.executed_at,
            "is_critical_fail": self.is_critical_fail(),
        }


@dataclass
class QualityGateContext:
    """게이트 실행 컨텍스트."""
    calculator_spec: Any = None  # CalculatorSpec
    semantics: Any = None        # CalculationSemantics
    ground_truth_suite: Any = None  # GroundTruthSuite
    evidence_registry: Any = None   # EvidenceRegistry
    reference_engine: Any = None    # CalculationEngine
    production_engine: Any = None   # CalculationEngine
    parity_report: Any = None       # ParityReport
    ui_schema: Any = None           # UI Schema
    content_package: Any = None     # ContentPackage
    release_manifest: Any = None    # ReleaseManifest
    existing_calculators: list = field(default_factory=list)  # 회귀 테스트용
    # 현재 Release 대상 산출물의 실제 해시 (M3). 외부에서 전달받는다 — 게이트는 계산하지 않는다.
    # 없으면 ReleaseGate FAIL -> HOLD.
    release_artifact_hash: str | None = None


# M3: Manifest·실제 대상 해시 형식 (64자리 소문자 SHA-256 hex, 정규화 없이 정확 일치 비교)
import re as _re
_ARTIFACT_HASH_RE = _re.compile(r"[0-9a-f]{64}")


def _is_valid_artifact_hash(value: Any) -> bool:
    return isinstance(value, str) and _ARTIFACT_HASH_RE.fullmatch(value) is not None


class QualityGate(ABC):
    """품질 게이트 추상 베이스 클래스."""

    def __init__(self, gate_id: str, name: str, severity: GateSeverity = GateSeverity.CRITICAL):
        self.gate_id = gate_id
        self.name = name
        self.severity = severity

    @abstractmethod
    def execute(self, context: QualityGateContext) -> GateResult:
        """게이트 실행."""
        pass

    def is_applicable(self, context: QualityGateContext) -> bool:
        """이 게이트가 현재 컨텍스트에 적용 가능한지 확인."""
        return True


class SpecGate(QualityGate):
    """Spec Gate — Calculator Spec 완전성/유효성 검증."""
    def __init__(self):
        super().__init__("SpecGate", "Calculator Spec Validation", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.schemas import validate_spec
        spec = context.calculator_spec
        if not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["CalculatorSpec not provided"])

        valid, errors = validate_spec(spec)
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if valid else GateStatus.FAIL,
            diagnostics=errors,
        )


class EvidenceGate(QualityGate):
    """Evidence Gate — 증거 자료 구조/참조 무결성 검증.
    
    verification_status는 검증하지 않음 (ApprovalGate 담당).
    필수 Evidence 누락만 차단 (Tier/Risk 정책 기반).
    """
    
    def __init__(self):
        super().__init__("EvidenceGate", "Evidence Validation", GateSeverity.CRITICAL)
    
    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.evidence import validate_evidence, VerificationStatus
        from modules.factory.schemas import RiskComplexityMatrix
        evidence_registry = context.evidence_registry
        spec = context.calculator_spec
        
        if not evidence_registry or not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["EvidenceRegistry or CalculatorSpec not provided"])
        
        # Evidence 필수 여부 판정 (Tier/Risk 정책)
        evidence_required = RiskComplexityMatrix.requires_evidence(spec.tier, spec.risk_level)
        
        errors = []
        
        # evidence_required인데 evidence 리스트가 비어 있는 경우
        if spec.evidence is not None and len(spec.evidence) == 0:
            if RiskComplexityMatrix.requires_evidence(spec.tier, spec.risk_level):
                errors.append("Evidence required but spec.evidence is empty")
        
        for ev_ref in spec.evidence:
            evidence = evidence_registry.get(ev_ref.evidence_id)
            if not evidence:
                errors.append(f"Evidence not found: {ev_ref.evidence_id}")
                continue
            
            valid, ev_errors = validate_evidence(evidence)
            if not valid:
                errors.extend([f"{evidence.evidence_id}: {e}" for e in ev_errors])
            
            # STALE/CONFLICT만 차단 (UNVERIFIED/VERIFIED는 통과)
            if evidence.verification_status == VerificationStatus.STALE:
                errors.append(f"Evidence stale: {evidence.evidence_id}")
            elif evidence.verification_status == VerificationStatus.CONFLICT:
                errors.append(f"Evidence conflict: {evidence.evidence_id}")
        
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class SemanticsGate(QualityGate):
    """Semantics Gate — Calculation Semantics 완결성/순환참조 검증."""
    def __init__(self):
        super().__init__("SemanticsGate", "Calculation Semantics Validation", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.semantics import validate_semantics
        semantics = context.semantics
        if not semantics:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["CalculationSemantics not provided"])

        valid, errors = validate_semantics(semantics)
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if valid else GateStatus.FAIL,
            diagnostics=errors,
        )


class GroundTruthGate(QualityGate):
    """Ground Truth Gate — 모든 케이스 통과 (tolerance 내)."""
    def __init__(self):
        super().__init__("GroundTruthGate", "Ground Truth Validation", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.ground_truth import validate_ground_truth_case
        suite = context.ground_truth_suite
        if not suite:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.SKIPPED,
                              diagnostics=["GroundTruthSuite not provided"])

        errors = []
        for case in suite.cases:
            valid, case_errors = validate_ground_truth_case(case)
            if not valid:
                errors.extend([f"{case.id}: {e}" for e in case_errors])

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class ReferenceParityGate(QualityGate):
    """Reference Parity Gate — Reference ≡ Production (tolerance 내)."""
    def __init__(self):
        super().__init__("ReferenceParityGate", "Reference-Production Parity", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        parity_report = context.parity_report
        if not parity_report:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.SKIPPED,
                              diagnostics=["ParityReport not provided"])

        overall = parity_report.overall_status()
        if overall == ParityStatus.PASS:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.PASS)

        diagnostics = []
        if parity_report.failed_cases > 0:
            diagnostics.append(f"Parity check failed: {parity_report.failed_cases} cases failed")
            for case in parity_report.case_results:
                if case.status.value == "FAIL":
                    for comp in case.comparisons:
                        if not comp.passed:
                            diagnostics.append("  {}: ref={} vs prod={} (diff={})".format(
                                comp.field_name, comp.reference_value, comp.production_value, comp.difference))
        if parity_report.error_cases > 0:
            diagnostics.append("Parity check errors: {} cases errored".format(parity_report.error_cases))
            for case in parity_report.case_results:
                if case.status.value == "ERROR":
                    diagnostics.append("  Case {}: {}".format(case.case_id, case.error_message))

        return GateResult(
            self.gate_id, self.name, self.severity, GateStatus.FAIL,
            diagnostics=diagnostics,
        )


class NumericGate(QualityGate):
    """Numeric Gate — 정밀도/반올림/정산 정책 준수."""
    def __init__(self):
        super().__init__("NumericGate", "Numeric Policy Compliance", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        semantics = context.semantics
        if not semantics:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.SKIPPED,
                              diagnostics=["CalculationSemantics not provided"])

        errors = []
        # 반올림 정책 확인
        if not semantics.rounding.apply_to and semantics.rounding.precision < 0:
            errors.append("Invalid rounding precision")

        # 정산 규칙 확인
        for rule in semantics.reconciliation:
            if rule.rule_type.value == "LAST_PERIOD_ADJUST" and not rule.target_variable:
                errors.append(f"Reconciliation rule missing target_variable: {rule.rule_type.value}")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class InputValidationGate(QualityGate):
    """Input Validation Gate — 입력 스키마 검증, 범위 체크."""
    def __init__(self):
        super().__init__("InputValidationGate", "Input Validation", GateSeverity.HIGH)

    def execute(self, context: QualityGateContext) -> GateResult:
        spec = context.calculator_spec
        if not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["CalculatorSpec not provided"])

        errors = []
        for inp in spec.inputs:
            if inp.type in ("number", "integer") and inp.min is not None and inp.max is not None:
                if inp.min > inp.max:
                    errors.append(f"Input '{inp.name}': min > max")
            if inp.type == "select" and inp.enum and len(inp.enum) == 0:
                errors.append(f"Input '{inp.name}': empty enum")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class UIGate(QualityGate):
    """UI Gate — Default/Custom 렌더링 동작, 접근성."""
    def __init__(self):
        super().__init__("UIGate", "UI Rendering Validation", GateSeverity.HIGH)

    def execute(self, context: QualityGateContext) -> GateResult:
        ui_schema = context.ui_schema
        if not ui_schema:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.SKIPPED,
                              diagnostics=["UI Schema not provided"])

        errors = []
        if "inputs" not in ui_schema:
            errors.append("UI schema missing 'inputs'")
        else:
            for inp in ui_schema["inputs"]:
                if "name" not in inp or "label" not in inp:
                    errors.append(f"UI input missing name/label: {inp}")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class ContentConsistencyGate(QualityGate):
    """Content Consistency Gate — Engine 결과 = 콘텐츠 내 숫자."""
    def __init__(self):
        super().__init__("ContentConsistencyGate", "Content-Engine Consistency", GateSeverity.HIGH)

    def execute(self, context: QualityGateContext) -> GateResult:
        content_package = context.content_package
        # 실제 구현에서는 content_package의 숫자들을 engine 결과와 비교
        # MVP에서는 구조만 검증
        if not content_package:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.SKIPPED,
                              diagnostics=["ContentPackage not provided"])

        errors = []
        required_fields = ["title", "description", "formula_explanation", "worked_example"]
        for field in required_fields:
            if not getattr(content_package, field, None):
                errors.append(f"ContentPackage missing required field: {field}")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class LegalGate(QualityGate):
    """Legal Gate — 법령 준수, 승인 필요 여부 (R/R+ 필수)."""
    def __init__(self):
        super().__init__("LegalGate", "Legal Compliance", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        spec = context.calculator_spec
        if not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["CalculatorSpec not provided"])

        # Tier R이거나 Risk High/Critical인 경우만 엄격 적용
        from modules.factory.schemas import CalculatorTier, RiskLevel
        if spec.tier != CalculatorTier.R and spec.risk_level not in (RiskLevel.HIGH, RiskLevel.CRITICAL):
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.NOT_APPLICABLE)

        # 승인 정보는 ReleaseManifest 만 기준으로 본다 (M3). spec.release 는 판정에 쓰지 않는다.
        # approved_by 존재는 필수 메타데이터 검사일 뿐 승인 증명이 아니다 (HumanReviewGate 참조).
        errors = []
        manifest = context.release_manifest
        if spec.legal.approval_required and not manifest:
            errors.append("Legal approval required but ReleaseManifest not provided")
        if spec.legal.approval_required and manifest and not manifest.approved_by:
            errors.append("ReleaseManifest missing approved_by")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class RegressionGate(QualityGate):
    """Regression Gate — 기존 계산기 대비 회귀 없음."""
    def __init__(self):
        super().__init__("RegressionGate", "Regression Test", GateSeverity.HIGH)

    def execute(self, context: QualityGateContext) -> GateResult:
        existing = context.existing_calculators
        if not existing:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.NOT_APPLICABLE)

        errors = []
        # 실제로는 기존 계산기 결과와 비교
        # MVP에서는 구조만 검증
        for calc in existing:
            if not calc.get("formula"):
                errors.append(f"Existing calculator missing formula: {calc.get('slug', 'unknown')}")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


class ReleaseGate(QualityGate):
    """Release Gate — Manifest 완전성, 버전 일관성."""
    def __init__(self):
        super().__init__("ReleaseGate", "Release Manifest Validation", GateSeverity.CRITICAL)

    def execute(self, context: QualityGateContext) -> GateResult:
        manifest = context.release_manifest
        if not manifest:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["ReleaseManifest not provided"])

        errors = []
        # 하위 버전 8개는 manifest.versions(VersionBundle)에 있다
        required_versions = [
            "spec_version", "semantics_version", "evidence_version",
            "parameter_version", "engine_version", "ui_version",
            "content_version", "validation_version",
        ]
        versions = getattr(manifest, "versions", None)
        for v in required_versions:
            if not getattr(versions, v, None):
                errors.append(f"Missing version: {v}")
        if not getattr(manifest, "release_version", None):
            errors.append("Missing version: release_version")

        if not manifest.calculator_id:
            errors.append("Missing calculator_id")
        if not manifest.released_at:
            errors.append("Missing released_at")
        if not manifest.approved_by:
            errors.append("Missing approved_by")

        # M3 — 대상 식별: Manifest 가 지금 판정 중인 Spec 의 것인지 확인
        spec = context.calculator_spec
        if not spec:
            errors.append("CalculatorSpec not provided: release target identity cannot be verified")
        else:
            if not manifest.slug:
                errors.append("Missing slug")
            if manifest.calculator_id and manifest.calculator_id != spec.id:
                errors.append(f"Calculator ID mismatch: manifest='{manifest.calculator_id}' spec='{spec.id}'")
            if manifest.slug and manifest.slug != spec.slug:
                errors.append(f"Slug mismatch: manifest='{manifest.slug}' spec='{spec.slug}'")

        # M3 — 산출물 해시 결속: 계산하지 않고, 받은 두 값의 형식과 정확 일치만 본다
        manifest_hash = getattr(manifest, "artifact_hash", "")
        actual_hash = context.release_artifact_hash
        hash_ok = True
        if not manifest_hash:
            errors.append("Manifest hash missing: ReleaseManifest.artifact_hash is empty")
            hash_ok = False
        elif not _is_valid_artifact_hash(manifest_hash):
            errors.append("Hash format invalid: ReleaseManifest.artifact_hash must match ^[0-9a-f]{64}$")
            hash_ok = False
        if actual_hash is None or actual_hash == "":
            errors.append("Actual artifact hash missing: release_artifact_hash not provided")
            hash_ok = False
        elif not _is_valid_artifact_hash(actual_hash):
            errors.append("Hash format invalid: release_artifact_hash must match ^[0-9a-f]{64}$")
            hash_ok = False
        if hash_ok and manifest_hash != actual_hash:
            errors.append("Artifact hash mismatch: ReleaseManifest.artifact_hash != release_artifact_hash")
            hash_ok = False

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
            # 해시 일치는 승인 증명이 아니다 — 승인 증명은 별도이며 현재 검증되지 않는다.
            metadata={"artifact_hash_match": hash_ok, "approval_proof": "NOT_VERIFIED"},
        )


class HumanReviewGate(QualityGate):
    """Human Review Gate — 승인 프로세스 강제."""
    def __init__(self):
        super().__init__("HumanReviewGate", "Human Review", GateSeverity.CRITICAL)

    def is_applicable(self, context: QualityGateContext) -> bool:
        spec = context.calculator_spec
        if not spec:
            return False
        from modules.factory.schemas import RiskComplexityMatrix
        return RiskComplexityMatrix.requires_human_approval(spec.tier, spec.risk_level)

    def execute(self, context: QualityGateContext) -> GateResult:
        spec = context.calculator_spec
        if not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["CalculatorSpec not provided"])

        manifest = context.release_manifest
        if not manifest:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["ReleaseManifest required for Human Review"])

        errors = []
        if not manifest.approved_by:
            errors.append("Human Review not completed: missing approved_by")
        elif manifest.approved_by.strip().lower() in {"auto", "ai", "llm", "bot", "script", "automated", "test"}:
            errors.append(f"Human Review not valid: approved_by='{manifest.approved_by}' appears to be automated")

        if not manifest.approval_role:
            errors.append("Human Review not completed: missing approval_role")
        elif manifest.approval_role not in {"legal_reviewer", "product_owner", "admin"}:
            errors.append(f"Human Review not valid: invalid approval_role='{manifest.approval_role}'")

        if not manifest.released_at:
            errors.append("Human Review not valid: missing released_at for this Release")

        # 위 검사는 Manifest 메타데이터(문자열) 검사일 뿐이다. 이름 블랙리스트·역할 화이트리스트는
        # 승인자 인증이나 권한 확인이 아니며, 특정 Manifest 에 대한 실제 승인 행위를 증명하지 못한다.
        # Factory 에는 승인 증명 수단이 없으므로, 승인 증명 방식이 결정될 때까지 이 게이트는
        # 적용 대상에서 항상 FAIL 한다 (M3 사용자 결정, CRITICAL FAIL -> M1 HOLD).
        errors.append(
            "APPROVAL_PROOF_UNAVAILABLE: no verifiable approval proof exists for this ReleaseManifest "
            "(approved_by/approval_role strings are metadata, not proof)")

        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
            metadata={"approval_proof": "UNAVAILABLE"},
        )


# 게이트 레지스트리
GATE_REGISTRY: dict[str, type[QualityGate]] = {
    "SpecGate": SpecGate,
    "EvidenceGate": EvidenceGate,
    "SemanticsGate": SemanticsGate,
    "GroundTruthGate": GroundTruthGate,
    "ReferenceParityGate": ReferenceParityGate,
    "NumericGate": NumericGate,
    "InputValidationGate": InputValidationGate,
    "UIGate": UIGate,
    "ContentConsistencyGate": ContentConsistencyGate,
    "LegalGate": LegalGate,
    "RegressionGate": RegressionGate,
    "ReleaseGate": ReleaseGate,
    "HumanReviewGate": HumanReviewGate,
}


def _register_approval_gate():
    """Lazy register ApprovalGate to avoid circular import."""
    from .approval_gate import ApprovalGate
    GATE_REGISTRY["ApprovalGate"] = ApprovalGate


# Register ApprovalGate lazily
_register_approval_gate()


class QualityGateRunner:
    """품질 게이트 실행기 — 순차 실행, fail-closed 판정.

    HOLD 조건 (CALCMATE-FACTORY-M1-GATE-RUNNER-FAIL-CLOSED-01):
      - CRITICAL 게이트의 FAIL / ERROR / SKIPPED (SKIPPED 예외 없음)
      - 미등록 게이트 ID (CRITICAL ERROR)
      - Spec의 필수 게이트 중 실행되지 않은 게이트
      - 필수 게이트를 확인할 수 없는 상태 (Spec 없음, 필수 목록 산출 실패, 미실행)
    CRITICAL FAIL / ERROR 는 즉시 중단한다. HIGH 이하의 SKIPPED 는 HOLD 가 아니다.
    """

    # CRITICAL 게이트에서 HOLD 를 일으키는 상태
    _CRITICAL_BLOCKING_STATUSES = (GateStatus.FAIL, GateStatus.ERROR, GateStatus.SKIPPED)

    def __init__(self, gate_ids: list[str] | None = None):
        self.gate_ids = gate_ids or list(GATE_REGISTRY.keys())
        self._results: list[GateResult] = []
        self._executed: bool = False
        self._missing_required: list[str] = []
        self._required_check_error: str | None = None

    @classmethod
    def _is_critical_blocking(cls, result: GateResult) -> bool:
        return (result.severity == GateSeverity.CRITICAL
                and result.status in cls._CRITICAL_BLOCKING_STATUSES)

    def _check_required_gates(self, context: QualityGateContext) -> None:
        """Spec의 필수 게이트가 모두 실행됐는지 확인. 확인 불가도 기록한다 (PASS 아님)."""
        self._missing_required = []
        self._required_check_error = None
        spec = getattr(context, "calculator_spec", None)
        if not spec:
            self._required_check_error = (
                "CalculatorSpec not provided: required gates cannot be verified")
            return
        try:
            required = list(get_required_gates_for_spec(spec))
        except Exception as e:
            self._required_check_error = f"Required gates could not be determined: {e}"
            return
        executed_ids = {r.gate_id for r in self._results}
        self._missing_required = [g for g in required if g not in executed_ids]

    def run(self, context: QualityGateContext) -> list[GateResult]:
        """모든 게이트 순차 실행. Critical FAIL / ERROR 시 즉시 중단 (HOLD)."""
        self._results = []
        self._executed = False
        self._missing_required = []
        self._required_check_error = None

        for gate_id in self.gate_ids:
            gate_class = GATE_REGISTRY.get(gate_id)
            if not gate_class:
                result = GateResult(gate_id, f"Unknown Gate: {gate_id}",
                                    GateSeverity.CRITICAL, GateStatus.ERROR,
                                    diagnostics=[f"Gate class not registered: {gate_id}"])
                self._results.append(result)
                break

            gate = gate_class()
            if not gate.is_applicable(context):
                result = GateResult(gate.gate_id, gate.name, gate.severity, GateStatus.NOT_APPLICABLE)
                self._results.append(result)
                continue

            try:
                result = gate.execute(context)
            except Exception as e:
                result = GateResult(gate.gate_id, gate.name, gate.severity, GateStatus.ERROR,
                                    diagnostics=[f"Gate execution error: {e}"])

            self._results.append(result)

            # Critical FAIL / ERROR 시 즉시 중단 (Critical SKIPPED 는 HOLD 이지만 계속 실행)
            if result.severity == GateSeverity.CRITICAL and result.status in (
                    GateStatus.FAIL, GateStatus.ERROR):
                break

        self._executed = True
        self._check_required_gates(context)
        return self._results

    def has_critical_fail(self) -> bool:
        """CRITICAL 게이트가 FAIL / ERROR / SKIPPED 인 결과가 하나라도 있으면 True."""
        return any(self._is_critical_blocking(r) for r in self._results)

    def get_missing_required_gates(self) -> list[str]:
        return list(self._missing_required)

    def get_hold_reasons(self) -> list[str]:
        """HOLD 사유 목록. 비어 있을 때만 READY/PASS 로 진행할 수 있다."""
        if not self._executed:
            return ["Gates not executed"]
        reasons = [
            f"CRITICAL gate {r.gate_id}: {r.status.value}"
            for r in self._results if self._is_critical_blocking(r)
        ]
        reasons.extend(f"Required gate not executed: {g}" for g in self._missing_required)
        if self._required_check_error:
            reasons.append(self._required_check_error)
        return reasons

    def is_hold_required(self) -> bool:
        return bool(self.get_hold_reasons())

    def get_results(self) -> list[GateResult]:
        return self._results

    def to_dict(self) -> dict:
        hold_reasons = self.get_hold_reasons()
        return {
            "total_gates": len(self._results),
            "passed": sum(1 for r in self._results if r.status == GateStatus.PASS),
            "failed": sum(1 for r in self._results if r.status == GateStatus.FAIL),
            "skipped": sum(1 for r in self._results if r.status == GateStatus.SKIPPED),
            "not_applicable": sum(1 for r in self._results if r.status == GateStatus.NOT_APPLICABLE),
            "errors": sum(1 for r in self._results if r.status == GateStatus.ERROR),
            "critical_failures": sum(1 for r in self._results if r.is_critical_fail()),
            "critical_blocking": sum(1 for r in self._results if self._is_critical_blocking(r)),
            "missing_required_gates": list(self._missing_required),
            "hold_reasons": hold_reasons,
            "hold_required": bool(hold_reasons),
            "results": [r.to_dict() for r in self._results],
        }

    def to_summary_json(self) -> dict:
        """CI artifact용 요약 JSON 생성. HOLD 조건이 있으면 PASS 가 될 수 없다."""
        overall_status = "PASS"
        if any(r.status == GateStatus.FAIL for r in self._results):
            overall_status = "FAIL"
        elif any(r.status == GateStatus.ERROR for r in self._results):
            overall_status = "ERROR"
        elif self.is_hold_required():
            # FAIL/ERROR 결과는 없지만 HOLD: CRITICAL SKIPPED, 필수 게이트 누락, 확인 불가
            overall_status = "HOLD"

        return {
            "status": overall_status,
            "summary": self.to_dict(),
            "gates": [r.to_dict() for r in self._results],
        }


def get_required_gates_for_spec(spec: Any) -> list[str]:
    """CalculatorSpec의 tier/risk/complexity에 따른 필수 게이트 목록 반환.

    Evidence가 필수인 Spec(RiskComplexityMatrix.requires_evidence)에는 Evidence 검증 상태를
    확인하는 ApprovalGate를 EvidenceGate 바로 뒤에 한 번만 추가한다 (M2). Evidence가 필수가
    아니면 매트릭스 결과를 그대로 반환한다. RiskComplexityMatrix 정책 자체는 바꾸지 않는다.
    """
    from modules.factory.schemas import RiskComplexityMatrix, CalculatorTier, RiskLevel, ComplexityLevel
    gates = list(RiskComplexityMatrix.get_required_gates(spec.tier, spec.risk_level, spec.complexity_level))
    if RiskComplexityMatrix.requires_evidence(spec.tier, spec.risk_level) and "ApprovalGate" not in gates:
        if "EvidenceGate" in gates:
            gates.insert(gates.index("EvidenceGate") + 1, "ApprovalGate")
        else:
            gates.append("ApprovalGate")
    return gates