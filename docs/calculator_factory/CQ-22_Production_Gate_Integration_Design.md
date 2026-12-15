# CALCMATE-CQ22-PRODUCTION-GATE-INTEGRATION-DESIGN-01

## 프로덕션 게이트 통합 설계서

- 문서 ID: CALCMATE-CQ22-PRODUCTION-GATE-INTEGRATION-DESIGN-01
- 작성: 2026-10-20
- 상태: **DESIGN DRAFT** — 승인 후 구현 승인 시 구현 착수
- 승인 근거: CALCMATE-CQ22-GATE-PRODUCTION-PATH-PRECHECK-01 조사 결과

---

## 1. 설계 목표

CQ21 조사에서 확인된 문제점을 해결한다.

| 문제 | 현재 상태 | 목표 상태 |
|---|---|---|
| EvidenceGate가 READY/Release 경로에서 실행되지 않음 | QualityGateRunner가 프로덕션 경로 미사용 | READY 승격, 빌드, 배포 경로에서 QualityGateRunner 실행 |
| EvidenceGate가 UNVERIFIED를 PASS 처리 | STALE/CONFLICT만 차단 | EvidenceGate: 구조/참조 무결성만 검증, ApprovalGate: VERIFIED 상태 강제 |
| 빈 Evidence 리스트가 PASS됨 | `spec.evidence = []` → PASS | Evidence 필수 여부 계약에 따라 ApprovalGate에서 차단 |
| VERIFIED 상태 설정 주체/근거 불명 | 코드에 설정 로직 없음 | 승인 프로세스(사람/시스템) 명시, EvidenceRegistry에 승격 API 추가 |

---

## 2. 설계 범위

### 2.1 게이트 재설계

| 게이트 | 책임 | 통과 조건 |
|---|---|---|
| **EvidenceGate** (기존 수정) | EvidenceRecord 구조/참조 무결성 검증 | ① 필수 필드 존재 ② content_hash 64자 ③ effective_from ≤ effective_to ④ parameter_refs/calculator_refs 존재 ⑤ 참조된 evidence_id가 Registry에 존재 ⑥ content_hash가 claim과 일치 (선택적) |
| **ApprovalGate** (신규) | Evidence 검증 상태 및 승인 검증 | ① 모든 참조 Evidence의 `verification_status == VERIFIED` ② `effective_on(target_date)` 모두 유효 ③ CalculatorSpec.evidence 비어 있지 않음 (필수 계약 시) |

### 2.2 게이트 실행 경로 통합

| 경로 | 현재 | 변경 후 |
|---|---|---|
| `promote_to_ready()` | 게이트 미실행 | QualityGateRunner 실행 → SpecGate → EvidenceGate → ApprovalGate → SemanticsGate → GroundTruthGate → ReferenceParityGate → NumericGate → ... |
| `build_calculator()` | 게이트 미실행 | QualityGateRunner 실행 (빌드 게이트) |
| `deploy_calculator()` | 게이트 미실행 | QualityGateRunner 실행 (배포 게이트) |
| `submit_calculator_generation()` | 게이트 미실행 | QualityGateRunner 실행 (생성 게이트) |

### 2.3 Tier/Risk별 게이트 적용 범위

`RiskComplexityMatrix.get_required_gates()` 기반:

| Tier/Risk | SpecGate | EvidenceGate | ApprovalGate | SemanticsGate | GroundTruthGate | ReferenceParityGate | NumericGate | InputValidationGate | LegalGate | RegressionGate | ReleaseGate | HumanReviewGate |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **Tier S / Low Risk** | ✅ | ✅ | ❌ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| **Tier C / Medium Risk** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ | ✅ | ✅ | ❌ |
| **Tier R / High Risk** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Tier R / Critical Risk** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

**ApprovalGate 적용 조건:** Tier C 이상이거나 Risk HIGH/CRITICAL인 계산기

### 2.4 Evidence 필수 여부 계약

| 계산기 유형 | Evidence 필수 여부 | 근거 |
|---|---|---|
| **Tier R / Risk HIGH/CRITICAL** | **필수** (빈 리스트 불가) | 법적/금전적 영향 큼, `RiskComplexityMatrix` 판단 |
| **Tier C / Risk MEDIUM** | **권장** (빈 리스트 허용, 경고만) | 상업적 계산기, Evidence 권장 |
| **Tier S / Risk LOW** | **선택** | 단순 변환/단위 계산기 |

**구현 방식:** `CalculatorSpec`에 `evidence_required: bool` 필드 추가 (기본값: `RiskComplexityMatrix` 판단 결과). Spec 생성/검증 시 `evidence_required == True`이고 `evidence == []`이면 `validate_spec()`에서 FAIL.

---

## 3. 변경 파일 및 변경 내용

### 3.1 신규 파일

| 파일 | 내용 |
|---|---|
| `modules/factory/gates/approval_gate.py` | `ApprovalGate` 클래스 구현 |

### 3.2 수정 파일

| 파일 | 변경 내용 |
|---|---|
| `modules/factory/gates/__init__.py` | `ApprovalGate` import, `GATE_REGISTRY` 등록, 게이트 순서 조정 |
| `modules/factory/gates/__init__.py` | `EvidenceGate` 수정: `UNVERIFIED` 통과, 구조/참조 무결성만 검증 |
| `modules/factory/schemas/calculator_spec.py` | `CalculatorSpec`에 `evidence_required: bool` 필드 추가, `validate_spec()`에서 빈 Evidence 검증 추가, `get_required_gates_for_spec()`에 `ApprovalGate` 조건부 추가 |
| `modules/factory/gates/__init__.py` | `QualityGateRunner.run()` 실행 로직 검증 (fail-fast 정상 작동 확인) |
| `modules/app_factory.py` | `promote_to_ready()` → `QualityGateRunner` 실행 추가 (READY 승격 게이트화) |
| `modules/factory/evidence/__init__.py` | `EvidenceRecord.verification_status` 승격 API 추가 (`approve_evidence()`, `reject_evidence()`) |
| `modules/factory/evidence/registry.py` (신규) | `EvidenceRegistry` 영구 저장소 어댑터 인터페이스 (MVP는 인메모리 유지, 인터페이스만 정의) |

### 3.3 게이트 실행 경로 통합

| 파일 | 통합 지점 | 게이트 리스트 결정 방식 |
|---|---|---|
| `modules/app_factory.py` | `promote_to_ready()` | `get_required_gates_for_spec(spec)` → SpecGate → EvidenceGate → ApprovalGate → ... |
| `api/services/calculator_service.py` | `build_calculator()`, `deploy_calculator()` | 동일, 빌드/배포용 게이트셋 사용 |
| `api/services/calculator_service.py` | `submit_calculator_generation()` | 생성용 게이트셋 사용 |

---

## 4. 상세 구현 사양

### 4.1 EvidenceGate 수정 (`modules/factory/gates/__init__.py`)

```python
class EvidenceGate(QualityGate):
    """Evidence Gate — 증거 자료 구조/참조 무결성 검증.
    
    verification_status는 검증하지 않음 (ApprovalGate 담당).
    """
    
    def execute(self, context: QualityGateContext) -> GateResult:
        from modules.factory.evidence import validate_evidence
        evidence_registry = context.evidence_registry
        spec = context.calculator_spec
        
        if not evidence_registry or not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["EvidenceRegistry or CalculatorSpec not provided"])
        
        errors = []
        for ev_ref in spec.evidence:
            evidence = evidence_registry.get(ev_ref.evidence_id)
            if not evidence:
                errors.append(f"Evidence not found: {ev_ref.evidence_id}")
                continue
            
            valid, ev_errors = validate_evidence(evidence)
            if not valid:
                errors.extend([f"{evidence.evidence_id}: {e}" for e in ev_errors])
            
            # STALE/CONFLICT만 차단 (UNVERIFIED/VERIFIED는 통과)
            if evidence.verification_status in (VerificationStatus.STALE, VerificationStatus.CONFLICT):
                errors.append(f"Evidence {evidence.verification_status.value}: {evidence.evidence_id}")
        
        # evidence_required=True인데 spec.evidence가 빈 리스트인 경우
        if getattr(spec, 'evidence_required', False) and not spec.evidence:
            errors.append("Evidence required but spec.evidence is empty")
        
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )
```

### 4.2 ApprovalGate 신규 (`modules/factory/gates/approval_gate.py`)

```python
class ApprovalGate(QualityGate):
    """Approval Gate — Evidence 검증 상태 및 승인 확인.
    
    EvidenceGate 통과 후 실행. 모든 Evidence가 VERIFIED여야 PASS.
    """
    
    def __init__(self):
        super().__init__("ApprovalGate", "Evidence Approval Validation", GateSeverity.CRITICAL)
    
    def execute(self, context: QualityGateContext) -> GateResult:
        evidence_registry = context.evidence_registry
        spec = context.calculator_spec
        
        if not evidence_registry or not spec:
            return GateResult(self.gate_id, self.name, self.severity, GateStatus.FAIL,
                              diagnostics=["Registry/Spec 미제공"])
        
        errors = []
        
        # Evidence 필수 계약 검증
        if getattr(spec, 'evidence_required', False) and not spec.evidence:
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
            from datetime import date
            if not evidence.is_effective_on(date.today()):
                errors.append(f"Evidence expired or not yet effective: {evidence.evidence_id}")
        
        return GateResult(
            self.gate_id, self.name, self.severity,
            GateStatus.PASS if not errors else GateStatus.FAIL,
            diagnostics=errors,
        )
```

### 4.3 CalculatorSpec 증거 필수 필드 추가

```python
@dataclass
class CalculatorSpec:
    # ... 기존 필드들 ...
    evidence_required: bool = field(default=False)  # RiskComplexityMatrix에서 자동 설정
    evidence: list[EvidenceRef] = field(default_factory=list)
```

`validate_spec()`에 추가:

```python
# evidence_required인데 evidence가 비어 있는 경우
if spec.evidence_required and not spec.evidence:
    errors.append("evidence_required=True이지만 spec.evidence가 비어 있습니다")
```

### 4.4 게이트 리스트 조건부 추가

```python
@staticmethod
def get_required_gates_for_spec(spec: CalculatorSpec) -> list[str]:
    gates = ["SpecGate", "EvidenceGate"]
    
    # ApprovalGate: Tier C 이상 또는 Risk HIGH/CRITICAL
    if spec.tier in (CalculatorTier.C, CalculatorTier.R) or spec.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        gates.append("ApprovalGate")
    
    gates.extend(["SemanticsGate", "GroundTruthGate", "ReferenceParityGate", "NumericGate", "InputValidationGate"])
    
    if spec.tier == CalculatorTier.R or spec.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL):
        gates.extend(["LegalGate", "RegressionGate"])
    if spec.tier in (CalculatorTier.C, CalculatorTier.R):
        gates.append("ReleaseGate")
    if RiskComplexityMatrix.requires_human_approval(spec.tier, spec.risk_level):
        gates.append("HumanReviewGate")
    return gates
```

### 4.5 promote_to_ready() 게이트 실행 통합

```python
def promote_to_ready(slug: str, current_formula=_FORMULA_NOT_PROVIDED) -> tuple:
    # ... 기존 검증들 ...
    
    # Spec 로드
    from modules.factory.schemas import load_spec_from_registry
    spec = load_spec_from_registry(slug)  # 신규 헬퍼 함수 필요
    
    # 게이트 실행
    runner = QualityGateRunner()
    context = QualityGateContext(
        calculator_spec=spec,
        evidence_registry=get_evidence_registry(),
        # ... 기타 컨텍스트 필드
    )
    results = runner.run(context)
    
    if runner.has_critical_fail():
        fail_msgs = [r.diagnostics for r in runner.get_results() if r.status == GateStatus.FAIL]
        return False, f"Quality Gates 실패: {fail_msgs}"
    
    # ... 기존 READY 전환 로직 ...
```

---

## 5. Evidence 승격 API

### 5.1 EvidenceRegistry 확장

```python
class EvidenceRegistry:
    # ... 기존 메서드들 ...
    
    def approve_evidence(self, evidence_id: str, approver: str, role: str) -> EvidenceRecord:
        """Evidence를 VERIFIED로 승격. 사람 승인 기록."""
        evidence = self.get(evidence_id)
        if not evidence:
            raise KeyError(f"Evidence not found: {evidence_id}")
        if evidence.verification_status == VerificationStatus.VERIFIED:
            return evidence
        
        evidence.verification_status = VerificationStatus.VERIFIED
        evidence.metadata = evidence.metadata or {}
        evidence.metadata["approved_by"] = approver
        evidence.metadata["approved_role"] = role
        evidence.metadata["approved_at"] = datetime.utcnow().isoformat()
        self.update(evidence)
        return evidence
    
    def reject_evidence(self, evidence_id: str, reason: str) -> EvidenceRecord:
        evidence = self.get(evidence_id)
        evidence.verification_status = VerificationStatus.CONFLICT
        evidence.metadata = evidence.metadata or {}
        evidence.metadata["rejected_reason"] = reason
        evidence.metadata["rejected_at"] = datetime.utcnow().isoformat()
        self.update(evidence)
        return evidence
```

---

## 6. 테스트 계획

### 6.1 단위 테스트 (신규/수정)

| 테스트 | 대상 | 검증 내용 |
|---|---|---|
| `test_evidence_gate_structure_only` | EvidenceGate | UNVERIFIED/VERIFIED PASS, STALE/CONFLICT FAIL |
| `test_evidence_gate_empty_evidence` | EvidenceGate | `evidence_required=True` + 빈 리스트 → FAIL |
| `test_approval_gate_verified_pass` | ApprovalGate | 모든 Evidence VERIFIED → PASS |
| `test_approval_gate_unverified_fail` | ApprovalGate | UNVERIFIED 포함 → FAIL |
| `test_approval_gate_stale_fail` | ApprovalGate | STALE Evidence → FAIL |
| `test_approval_gate_missing_evidence` | ApprovalGate | Evidence 누락 → FAIL |
| `test_approval_gate_tier_s_skip` | ApprovalGate | Tier S 계산기 → SKIP (게이트 미적용) |
| `test_quality_gate_runner_critical_fail` | QualityGateRunner | Critical FAIL 시 즉시 중단 |
| `test_promote_to_ready_gates` | promote_to_ready | 게이트 실행 → Critical FAIL 시 차단 |
| `test_evidence_registry_approve` | EvidenceRegistry | `approve_evidence()` → VERIFIED 승격 |
| `test_calculator_spec_evidence_required` | validate_spec | `evidence_required=True` + 빈 evidence → FAIL |

### 6.2 통합 테스트

| 테스트 | 시나리오 |
|---|---|
| `test_full_promote_flow_tier_c` | Tier C 계산기: EvidenceGate PASS → ApprovalGate PASS → READY 승격 |
| `test_full_promote_flow_tier_c_unverified` | Tier C: Evidence UNVERIFIED → ApprovalGate FAIL → READY 차단 |
| `test_full_promote_flow_tier_s` | Tier S 계산기: ApprovalGate 미적용 → READY 승격 가능 |
| `test_promote_reject_unverified` | UNVERIFIED Evidence 가진 계산기 promote_to_ready 차단 확인 |

### 6.3 회귀 테스트

- 기존 `test_factory_mvp.py` 모든 테스트 통과
- `test_loan_gt7_parity.py`, `test_js_engine_expected_parity.py` 통과
- 기존 계산기 READY 승격/배포 플로우 정상 동작

---

## 6. 변경 영향도 분석

| 영역 | 영향도 | 비고 |
|---|---|---|
| **기존 Tier S 계산기** | 낮음 | ApprovalGate 미적용, 기존 동작 유지 |
| **기존 Tier C/R 계산기** | 중간 | Evidence UNVERIFIED → ApprovalGate FAIL로 READY 차단 (의도된 변경) |
| **Evidence UNVERIFIED 계산기** | 높음 | READY 승격 차단 → Evidence 승격 필요 |
| **빈 Evidence 계산기** | 높음 | `evidence_required=True` 계산기는 READY 차단 |
| **기존 테스트** | 낮음 | `test_factory_mvp.py` Evidence VERIFIED로 생성되므로 통과 유지 |

---

## 7. 구현 순서 및 게이트

| 단계 | 작업 | 승인 필요 | 산출물 |
|---|---|---|---|
| **1단계** | EvidenceGate 수정 + ApprovalGate 신규 구현 | 설계 승인 후 | `gates/__init__.py`, `gates/approval_gate.py` |
| **2단계** | CalculatorSpec 증거 필수 필드 + 게이트 리스트 조건부 추가 | 1단계 완료 후 | `schemas/calculator_spec.py`, `gates/__init__.py` |
| **3단계** | promote_to_ready() 게이트 실행 통합 | 2단계 완료 후 | `app_factory.py` |
| **4단계** | EvidenceRegistry 승격 API 추가 | 1단계 완료 후 | `evidence/__init__.py` |
| **5단계** | 프로덕션 경로 게이트 실행 통합 (promote/build/deploy/generate) | 3단계 완료 후 | `calculator_service.py`, `app_factory.py` |
| **6단계** | 단위/통합 테스트 작성 및 실행 | 5단계 완료 후 | `test_factory_mvp.py` 확장 |
| **7단계** | 전체 회귀 테스트 및 수동 검증 | 6단계 완료 후 | 테스트 리포트 |

**각 단계 완료 시 코드 수정 승인 필요. 테스트 실행 승인 별도.**

---

## 8. 안전장치 및 롤백 계획

| 위험 | 대응 |
|---|---|
| 기존 Tier C 계산기 READY 차단 | Evidence VERIFIED 승격 가이드 제공, 긴급 시 `evidence_required=False` 오버라이드 허용 |
| ApprovalGate 버그로 정상 계산기 차단 | `ApprovalGate` 기본적으로 `GateSeverity.HIGH`로 시작, 검증 후 `CRITICAL` 승격 |
| 게이트 실행 순서 오류 | `QualityGateRunner` 단위 테스트로 순서 검증, fail-fast 동작 확인 |
| Evidence 승격 API 남용 | `approve_evidence()` 감사 로그 필수, 승인자/역할/시점 기록 강제 |

---

## 8. 승인 요청 사항

이 설계서의 다음 항목에 대한 승인을 요청한다:

1. **게이트 재설계** (EvidenceGate 수정 + ApprovalGate 신규) — 승인 시 1단계 착수
2. **CalculatorSpec 증거 필수 필드 추가** — 승인 시 2단계 착수
3. **promote_to_ready() 게이트 실행 통합** — 승인 시 3단계 착수
4. **프로덕션 경로 게이트 실행 통합** — 승인 시 5단계 착수
5. **Tier/Risk별 Evidence 필수 여부 계약** — 위 표 기준으로 승인

---

## 9. 기준선 및 무결성

| 항목 | 값 |
|---|---|
| Branch | docs/quality-roadmap |
| HEAD | 1915c51ca73dc1afa6e6aefcefe669501d1f1020 |
| origin/master | e41433c2ba66763afdf9bd8e7d84561dbd67ba16 |
| staged/modified/untracked | 0/88/508 |
| DEPLOY_FREEZE | 존재 |
| 보호 파일 해시 | 모두 일치 |

---

**다음 단계:** 이 설계서에 대한 승인 후 1단계(게이트 구현) 착수. 각 단계별 별도 코드 수정 승인 필요. 구현 전 테스트 계획 검토 및 승인 별도 필요.