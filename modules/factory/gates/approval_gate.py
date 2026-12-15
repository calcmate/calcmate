# -*- coding: utf-8 -*-
"""
modules.factory.gates.approval_gate — Approval Gate

Evidence 검증 상태 및 승인 확인 게이트.
EvidenceGate 통과 후 실행. 모든 필수 Evidence가 VERIFIED여야 PASS.
"""

from __future__ import annotations
from datetime import date
from typing import Any

from modules.factory.evidence import VerificationStatus
from modules.factory.schemas import RiskComplexityMatrix

# Avoid circular import by importing base classes directly
from modules.factory.gates import (
    QualityGate, QualityGateContext, GateResult, GateStatus, GateSeverity
)


class ApprovalGate(QualityGate):
    """Approval Gate — Evidence 검증 상태 및 승인 확인.
    
    EvidenceGate 통과 후 실행. 모든 필수 Evidence가 VERIFIED여야 PASS.
    """
    
    def __init__(self):
        super().__init__("ApprovalGate", "Evidence Approval Validation", GateSeverity.CRITICAL)
    
    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.schemas import RiskComplexityMatrix
        evidence_registry = context.evidence_registry
        spec = context.calculator_spec
        
        if not evidence_registry or not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["Registry/Spec 미제공"])
        
        errors = []
        
        # Evidence 필수 계약 검증
        evidence_required = RiskComplexityMatrix.requires_evidence(spec.tier, spec.risk_level)
        if evidence_required and (not spec.evidence or len(spec.evidence) == 0):
            errors.append("Evidence required but spec.evidence is empty")
        
        for ev_ref in spec.evidence:
            evidence = evidence_registry.get(ev_ref.evidence_id)
            if not evidence:
                errors.append(f"Evidence not found: {ev_ref.evidence_id}")
                continue
            
            # VERIFIED만 통과
            if evidence.verification_status != VerificationStatus.VERIFIED:
                errors.append(f"Evidence not VERIFIED: {evidence.evidence_id} (status: {evidence.verification_status.value})")
            
            # 유효 기간 확인
            if not evidence.is_effective_on(date.today()):
                errors.append(f"Evidence expired or not yet effective: {evidence.evidence_id}")
        
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )


if __name__ == "__main__":
    # 간단 테스트
    print("ApprovalGate module loaded successfully")