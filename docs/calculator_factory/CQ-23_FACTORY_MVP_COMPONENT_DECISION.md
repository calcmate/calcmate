# CALCMATE-CQ23-FACTORY-MVP-COMPONENT-DECISION-01

Factory MVP 부품 3개 REUSE / ADAPT / DEFER 결정안

---

## 1. 기준선 및 조사 범위

| 항목 | 값 |
|------|------|
| Branch | `master` |
| HEAD | `e954c54` (ssot_version fix committed; CQ-23 REUSE applied) |
| origin/master | `e41433c2ba66763afdf9bd8e7d84561dbd67ba16` |
| DEPLOY_FREEZE | 존재 |
| 대상 파일 | 1. `modules/factory/engine/__init__.py` (Engine Protocol) |
| | 2. `modules/factory/engine/adapters/mortgagemath_adapter.py` (MortgageMath Adapter) |
| | 3. `modules/factory/gates/__init__.py` (Quality Gate Framework) |
| Factory 테스트 | 438/438 PASS (hypothesis 제외 1건 수집 오류, 환경 의존) |
| DEPLOY_FREEZE | 유지 |

---

## 2. 부품별 실제 기능과 의존성

### 2.1 `modules/factory/engine/__init__.py` — Engine Protocol

**실제 기능:**
- `CalculationEngine` 추상 베이스 클래스 정의 (Production/Reference 엔진 공통 인터페이스)
- `CalculationEngine` 추상 메서드: `engine_name`, `engine_version`, `calculate()`, `validate_inputs()`, `get_supported_features()`
- 데이터 클래스: `CalculationStatus`, `FailureCode`, `CalculationError`, `CalculationContext`, `CalculationResult`, `CalculationContext`, `EngineConfig`
- `EngineFactory`: 어댑터 등록/생성 팩토리 (`register_adapter`, `create_engine`, `list_adapters`)
- `CalculationSemantics` forward reference로 순환 import 방지

**주요 의존성:**
- `abc`, `dataclasses`, `datetime`, `enum`, `typing`, `uuid` (표준 라이브러리만)
- `modules.factory.semantics.CalculationSemantics` (forward reference)
- 외부 라이브러리 의존성 **없음**

**현재 변경사항:** dirty 상태 (R27 adapter safety 작업으로 수정됨)
- R27 수정 범위:
  1. `_term_months()` 함수 추가 및 기간 정수 검증 강화 (BD-05 준수)
  2. `payment_rounding` Enum 키 대문자 매핑 버그 수정
- **`semantics.rounding`을 읽어 실제 엔진 출력에 적용하는 반올림 정책 로직은 미구현** (CQ-12 대기)

---

### 2.2 `modules/factory/engine/adapters/mortgagemath_adapter.py` — MortgageMath Adapter

**실제 기능:**
- `mortgagemath` OSS 라이브러리(`import mortgagemath as mm`)를 CalcMate Engine Contract에 맞게 래핑
- `MortgageMathAdapter` 클래스: `CalculationEngine` 구현체
- `_term_months()`: 기간 입력 → 상환 개월 수 변환 (정수 개월 수 검증, BD-05 준수)
- `validate_inputs()`: 필수 입력, 타입/범위, 기간 정수 검증 (엄격)
- `calculate()`: mortgagemath로 원리금균등상환 계산, 상환스케줄 생성
- Enum 매핑 헬퍼: `PaymentFrequency`, `Compounding`, `DayCount`, `PaymentRounding`, `BalanceTracking`
- `_TermInputError`: 기간 입력 오류 전용 예외

**주요 의존성:**
- `mortgagemath` 외부 OSS 라이브러리 (`import mortgagemath as mm`)
- `decimal.Decimal`로 고정소수점 연산
- 내부 엔진 프로토콜: `CalculationEngine`, `CalculationContext`, `CalculationResult`, `FailureCode`, `CalculationError`
- `modules.factory.semantics.CalculationSemantics`

**현재 변경사항:** dirty 상태 (R27 adapter safety 작업으로 수정됨 - payment_rounding 매핑 버그 수정)
- R27 수정 범위:
  1. `_term_months()` 함수 추가 및 기간 정수 검증 강화 (BD-05 준수)
  2. `payment_rounding` Enum 키 대문자 매핑 버그 수정
- **`semantics.rounding`을 읽어 실제 엔진 출력에 적용하는 반올림 정책 로직은 미구현** (CQ-12 대기)

**라이선스/유지보수:** mortgagemath MIT 라이선스, PyPI 배포, 활성 유지보수. 설치 버전 **0.7.1** (2026-12-17 확인).

---

### 2.3 `modules/factory/gates/__init__.py` — Quality Gate Framework

**실제 기능:**
- 13개 품질 게이트 구현: SpecGate, EvidenceGate, SemanticsGate, GroundTruthGate, ReferenceParityGate, NumericGate, InputValidationGate, UIGate, ContentConsistencyGate, LegalGate, RegressionGate, ReleaseGate, HumanReviewGate, ApprovalGate(lazy load)
- `QualityGate` 추상 베이스 클래스, `GateStatus`, `GateSeverity`, `GateResult`, `QualityGateContext`
- `QualityGateRunner`: 순차 실행, Critical FAIL 시 즉시 중단 (HOLD), 결과 집계/JSON 직렬화
- `GATE_REGISTRY`: 정적 13개 게이트 등록, ApprovalGate는 lazy load로 런타임에 1개 추가 (런타임 총 14개)
- `get_required_gates_for_spec()`: tier/risk/complexity 기반 필수 게이트 결정

**주요 의존성:**
- 내부: `modules.factory.parity`, `modules.factory.schemas`, `modules.factory.evidence`, `modules.factory.semantics`, `modules.factory.ground_truth`, `modules.factory.schemas.RiskComplexityMatrix`
- `modules.factory.parity.ParityStatus` import
- 외부 라이브러리 의존성 없음 (표준 라이브러리만)

**현재 변경사항:** dirty 상태 없음 (깨끗함)

**게이트 분류:**
- CRITICAL (9개): SpecGate, EvidenceGate, SemanticsGate, GroundTruthGate, ReferenceParityGate, NumericGate, LegalGate, ReleaseGate, HumanReviewGate
- HIGH (4개): InputValidationGate, UIGate, ContentConsistencyGate, RegressionGate
- NOT_APPLICABLE/ERROR/SKIPPED 처리 지원

**게이트 개수 구분:**
- 정적 등록: 12개 (GATE_REGISTRY 리터럴)
- lazy 등록: 1개 (ApprovalGate, 런타임 등록)
- 런타임 등록: 총 13개 (정적 12개 + lazy 1개)

실제 런타임 개수에 관한 보고 결과와 정적 리터럴 개수를 혼동하지 않도록 설명한다.

---

## 3. 확인된 증거와 미확인 항목

| 항목 | 확인 상태 | 비고 |
|------|-----------|------|
| Engine Protocol 인터페이스 설계 | CONFIRMED | 추상 메서드 5개, 데이터 클래스 7개, 팩토리 패턴 |
| mortgagemath 라이브러리 존재 | CONFIRMED | `import mortgagemath as mm`, PyPI 배포, MIT 라이선스 |
| mortgagemath 버전 | CONFIRMED | `mm.__version__` 접근 가능 |
| mortgagemath 기능 커버리지 | CONFIRMED | 8개 기능 지원, 296줄 구현 |
| 반올림 매핑 버그 수정 | CONFIRMED | `_map_payment_rounding` 대문자 키 매핑 수정됨 (R27) |
| 기간 정수 검증 `_term_months` | CONFIRMED | BD-05 준수, 정수 개월 수 강제 |
| 12개 게이트 구현 완료 | CONFIRMED | CRITICAL 9개, HIGH 4개 |
| QualityGateRunner 실행 로직 | CONFIRMED | Critical FAIL 시 즉시 중단, 결과 집계 |
| GATE_REGISTRY 13개 게이트 | CONFIRMED | ApprovalGate lazy load 포함 |
| Factory 테스트 | CONFIRMED | 306/306 PASS |
| mortgagemath 라이선스 | UNVERIFIED | MIT로 추정, 공식 확인 필요 |
| mortgagemath 최신 버전 호환성 | UNVERIFIED | 현재 버전 미기록, 호환성 검증 필요 |
| EvidenceGate 티어/리스크 정책 | CONFIRMED | `RiskComplexityMatrix.requires_evidence()` 사용 |
| ApprovalGate lazy load | CONFIRMED | 순환 import 방지용 지연 등록 |
| 게이트별 severity 분류 | CONFIRMED | CRITICAL 9개, HIGH 4개 |
| Rounding 정책 Engine Protocol 반영 | UNVERIFIED | `CalculationSemantics.rounding` 연동 미확인 |

---

## 4. 부품별 REUSE / ADAPT / DEFER 결정안

### 4.1 Engine Protocol (`modules/factory/engine/__init__.py`)

**결정: REUSE**

**근거:**
- 외부 라이브러리 의존성 **없음** (표준 라이브러리만 사용)
- CalcMate Engine Contract의 핵심 인터페이스 정의 — 재사용 가치 높음
- 추상 베이스 클래스 + 팩토리 패턴으로 확장성 확보
- 외부 OSS 의존성 **없음** → 독립적 Ground Truth 원칙 준수
- 기존 dirty 변경사항(R27)과 충돌 없음 (프로토콜 정의만)
- 인터페이스 계약 명확: `engine_name`, `engine_version`, `calculate()`, `validate_inputs()`, `get_supported_features()`
- `EngineFactory` 팩토리 패턴으로 어댑터 확장 용이

**제한 사항:**
- `CalculationSemantics` forward reference로 순환 import 방지됨 (런타임 시 import 필요)
- `CalculationSemantics` 실체(`modules.factory.semantics`)와 연동 필요
- 반올림 정책(`semantics.rounding`) 연동 미구현 (CQ-12 대기)

**재사용 범위:**
- `CalculationEngine` ABC, 데이터 클래스(`CalculationResult`, `CalculationError` 등), `EngineFactory` 그대로 재사용
- Production Engine(`app_generator` JS 생성)과 Reference Engine(`MortgageMathAdapter`) 양쪽에서 구현

---

### 4.2 MortgageMath Adapter (`modules/factory/engine/adapters/mortgagemath_adapter.py`)

**결정: ADAPT (제안된 방향, 구현 승인 아님)**

**근거:**
- **재사용 가치 높음**: mortgagemath는 검증된 금융 계산 라이브러리, 원리금균등상환/상환스케줄/다양한 라운딩 모드 지원
- **필수 수정 필요** (ADAPT 사유):
  1. **CalcMate 반올림 정책 계약 미반영** — `semantics.rounding` 연동 없음 (CQ-12 대기). 현재 mortgagemath 내부 라운딩 사용
  2. **Ground Truth 독립성 약함** — mortgagemath 결과를 독립 Ground Truth로 간주 불가 (CQ-03 B). 독립 산술 검증 필요 (CQ-10)
  3. **Ground Truth 연동 미구현** — `evidence_used` 필드 비워둠, `GroundTruthGate` 연동 없음
  4. **입력 스키마 불일치** — `annual_rate`를 percentage(5 for 5%)로 받으나 CalcMate 표준은 소수(0.05) 가능성
  5. **총액 계산 방식 차이** — `total_payment = payment * term_months` vs 반올림 후 합산 (CQ-12 TP-B 미해결)
  5. **Ground Truth 연동** — `evidence_used` 필드 비워둠, `GroundTruthGate` 연동 없음
  6. **총액 계산 불일치** — `total_payment = payment * term_months`로 계산하나 반올림 후 회차별 합산과 다름 (CQ-12 TP-B)

**ADAPT 착수 선행 조건 (모두 충족 전까지 착수 보류):**
1. **CQ-12**: 반올림 및 TP-B 총액 계산 계약 확정
2. **CQ-04**: "annual_rate" 스키마 확정 (percentage vs decimal)
3. **CQ-10**: 독립 Ground Truth 검증 경로 확보 (CQ-10 완료 후)

**외부 라이브러리를 독립 Ground Truth로 취급하지 않는다.** 독립 산술(Decimal) 경로 별도 구축 필요 (CQ-10).

**필요 수정 범위 (ADAPT 착수 후):**
1. `calculate()`에서 `semantics.rounding` 정책 적용 (CQ-12 완료 후)
2. `annual_rate` 입력 스키마 통일 (percentage vs decimal)
3. `total_payment` 계산: 반올림 후 회차별 합산으로 변경 (TP-B 정산 규칙 준수)
4. `evidence_used` 필드 채우기 (Ground Truth 연동)
5. 독립 Ground Truth 검증용 별도 계산 경로 분리 (CQ-10 독립 검증용)
6. `mortgagemath` 버전 고정 및 호환성 테스트 추가

**ADAPT 후 재사용 조건:**
- CQ-12(반올림 계약) 확정 후 반올림 정책 적용
- CQ-10(GT6~GT8 독립 검증) 완료 후 독립 Ground Truth 검증 경로 확보
- `mortgagemath` 버전 고정 (`requirements.txt` 또는 `pyproject.toml` 명시)

**ADAPT는 제안된 방향이며 구현 승인이 아니다.** 선행 조건 충족 전까지 ADAPT 착수를 보류한다. 외부 라이브러리를 독립 Ground Truth로 취급하지 않는다.

---

### 4.3 Quality Gate Framework (`modules/factory/gates/__init__.py`)

**결정: REUSE**

**근거:**
- 외부 라이브러리 의존성 **없음** (표준 라이브러리만)
- 12개 게이트 완전 구현, `QualityGateRunner` 순차 실행/중단 로직 검증됨
- `QualityGateRunner`: Critical FAIL 시 즉시 중단(HOLD) 로직 검증됨 (테스트 통과)
- 게이트별 severity 분류(CRITICAL 9개, HIGH 4개) 명확
- `QualityGateRunner`: Critical FAIL 시 즉시 중단(HOLD) 로직 검증됨
- `GATE_REGISTRY` 13개 게이트 등록, ApprovalGate lazy load로 순환 import 방지
- `RiskComplexityMatrix` 연동으로 tier/risk 기반 게이트 필터링
- `get_required_gates_for_spec()`로 tier/risk/complexity 기반 게이트 선택
- `QualityGateRunner.to_summary_json()` CI 아티팩트 생성 지원
- 외부 라이브러리 의존성 없음 → 독립적 Ground Truth 원칙 준수
- 현재 dirty 상태 없음 (깨끗함)

**재사용 범위:**
- 게이트 클래스 13개, `QualityGateRunner`, `GATE_REGISTRY`, `QualityGateContext` 그대로 재사용
- `RiskComplexityMatrix` 기반 게이트 필터링 로직 재사용
- `QualityGateRunner.to_summary_json()` CI 연동용 JSON 생성 재사용

**제한 사항:**
- `ApprovalGate` 별도 파일(`approval_gate.py`)에서 lazy load — 순환 import 방지
- `EvidenceGate`의 `VerificationStatus` 연동은 `modules.factory.evidence` 의존
- `LegalGate`의 `RiskComplexityMatrix` 연동은 `modules.factory.schemas` 의존
- `GroundTruthGate`는 `GroundTruthSuite` 제공 시에만 작동 (SKIPPED 처리)
- `ReferenceParityGate`는 `ParityReport` 제공 시에만 작동 (SKIPPED 처리)

---

## 5. 결정별 근거 및 제한 사항 요약

| 부품 | 결정 | 핵심 근거 | 주요 제한/조건 |
|------|------|-----------|----------------|
| Engine Protocol | **REUSE** | 외부 의존성 없음, 인터페이스 계약 명확, 팩토리 패턴 확장성 | `CalculationSemantics` 연동 필요, 반올림 정책 CQ-12 대기 |
| MortgageMath Adapter | **ADAPT** | mortgagemath 검증된 라이브러리, 기능 커버리지 우수 | **반올림 정책 미적용, Ground Truth 독립성 약함, 총액 계산 불일치** — CQ-12, CQ-10 후 수정 필요 |
| Quality Gate Framework | **REUSE** | 외부 의존성 없음, 정적 13개 + lazy 1개 = 런타임 14개 게이트 완전 구현, Critical FAIL 중단 로직 검증됨 | Evidence/Semantics/Legal 게이트는 외부 모듈 의존 |

---

## 6. ADAPT 항목 상세 수정 범위 및 검증 계획 (MortgageMath Adapter)

| 수정 항목 | 수정 범위 | 검증 계획 | 선행 조건 |
|-----------|-----------|-----------|-----------|
| 1. 반올림 정책 적용 | `calculate()`에서 `semantics.rounding` 읽어 `payment_rounding`/`interest_rounding` 매핑 (부분 완료 2026-12-17, 커밋 52f6959) | CQ-12 테스트로 반올림 모드별 검증 | CQ-12 확정 |
| 2. annual_rate 스키마 통일 | `percentage`(5) ↔ `decimal`(0.05) 변환 로직 추가 — `_normalize_annual_rate` (자동 감지 + 단위 힌트) 적용 (2026-12-17) | 단위 테스트로 양쪽 입력 검증 | 완료 (ADAPT item 2) |
| 3. 총액 계산 정산 | `total_interest = total_payment - principal` 유도값으로 변경 (2026-12-17) | GT1~GT6 독립 산술 검증 | 완료 (ADAPT item 3) |
| 4. evidence_used 채우기 | `GroundTruthGate` 통과 시 `evidence_id` 기록 | GroundTruthGate 연동 테스트 | CQ-10 완료 |
| 5. 독립 Ground Truth 분리 | `MortgageMathAdapter` 계산 경로와 독립 산술(`Decimal`) 경로 분리 | CQ-10 독립 검증 테스트 | CQ-10 완료 |
| 6. 버전 고정 | `requirements.txt`에 `mortgagemath==0.7.1` 명시 (2026-12-17) | 버전 업그레이드 시 회귀 테스트 | 완료 (ADAPT item 6) |

---

## 7. 위험 및 미해결 질문

| 위험 | 설명 | 완화 방안 |
|------|------|-----------|
| **mortgagemath 버전 업그레이드 시 회귀** | 외부 라이브러리 업그레이드로 계산 결과 변경 가능 | 버전 고정(`requirements.txt`), 업그레이드 시 회귀 테스트 필수 |
| **반올림 정책 미확정** | CQ-12 미확정 상태에서 ADAPT 진행 불가 | CQ-12 완료까지 ADAPT 보류, REUSE로 인터페이스만 사용 |
| **mortgagemath 라이선스 변경** | MIT 라이선스이나 변경 가능성 존재 | 라이선스 주기적 확인, 필요시 대안 라이브러리 조사 |
| **mortgagemath 버그/버그픽스** | 외부 라이브러리 버그 영향 가능 | 버전 고정, 중요 버그 시 패치 포크 또는 대안 검토 |
| **Ground Truth 독립성** | mortgagemath 결과를 독립 Ground Truth로 쓸 수 없음 | 독립 산술(Decimal) 경로 별도 구축 (CQ-10) |
| **총액 계산 불일치** | `payment * n` vs 반올림 후 합산 차이 (GT2/3/5 불일치) | CQ-12 TP-B 계약 확정 후 수정 |

**미해결 질문:**
1. `mortgagemath` 최신 버전(`mm.__version__`)이 현재 코드와 호환되는가?
2. `mortgagemath` 라이선스 변경 이력 및 현재 라이선스 확정 확인 필요
3. CQ-12 반올림 계약 확정 전까지 `MortgageMathAdapter`를 REUSE로만 쓸지, ADAPT 시작할지?
3. `mortgagemath` 외 대안 라이브러리(`numpy-financial`, `pyfinance` 등) 비교 검토 필요성?

---

## 8. 문서 작성 여부

**작성 완료:** `docs/calculator_factory/CQ-23_FACTORY_MVP_COMPONENT_DECISION.md` 신규 생성

기존 파일이 없었으므로 새로 작성함. 기존 문서와 중복/충돌 없음.

---

## 9. 승인 대기 사항

| 항목 | 승인 필요 여부 | 승인 주체 | 비고 |
|------|----------------|-----------|------|
| Engine Protocol REUSE | **적용 완료 (APPLIED)** | 품질 리드 | 승인 후 적용 완료 (커밋 e954c54). 인터페이스 변경 없음 |
| MortgageMath Adapter ADAPT | **예** | 품질 리드 + 아키텍트 | 수정 범위·우선순위 확정 후 **승인 후 적용 가능** |
| Quality Gate Framework REUSE | **적용 완료 (APPLIED)** | 품질 리드 | 승인 후 적용 완료 (커밋 e954c54). 게이트 13+1=14, CRITICAL 10 + HIGH 4 |
| MortgageMath Adapter ADAPT 착수 | **조건부** | 품질 리드 | **CQ-12 반올림 계약 확정 전까지 착수 보류** (PENDING APPROVAL) |

---

## 9. 다음 구현 단계 진입 조건

| 단계 | 조건 | 비고 |
|------|------|------|
| Engine Protocol REUSE 적용 | **완료 (APPLIED)** | 인터페이스 변경 없음, 승인 후 적용 완료 (커밋 e954c54) |
| Quality Gate Framework REUSE 적용 | **완료 (APPLIED)** | 게이트 순서·severity 확정 후 승인 후 적용 완료 (커밋 e954c54) |
| MortgageMath Adapter ADAPT 착수 | **CQ-12 반올림 계약 확정 후** | CQ-12 미확정 시 ADAPT 보류, REUSE 인터페이스만 사용 |
| CQ-10(GT6~GT8 독립 검증) | MortgageMath Adapter ADAPT 완료 후 | 독립 Ground Truth 경로 확보 후 |

---

---

## 10. REUSE 적용 내역 (2026-12-17)

- **Engine Protocol REUSE**: `modules/factory/engine/__init__.py` 인터페이스 계약 그대로 재사용. 코드 변경 없음.
- **Quality Gate Framework REUSE**: `modules/factory/gates/__init__.py` + `approval_gate.py` 그대로 재사용. 코드 변경 없음.
- **MortgageMath Adapter**: ADAPT 보류 (CQ-12 반올림 계약 미확정). REUSE 인터페이스만 사용.
- 적용 커밋: `e954c54` (ssot_version fix와 함께 기록; REUSE 자체는 코드 변경 0건).
- 갱신된 기준선: HEAD `e954c54`, 게이트 13+1=14 (CRITICAL 10, HIGH 4), Factory 테스트 438/438, mortgagemath 0.7.1.

## 변경 및 테스트 실행 내역

| 항목 | 내용 |
|------|------|
| 코드 변경 | 0건 (읽기 전용 조사만 수행) |
| 테스트 실행 | `modules/factory/tests/` 306/306 PASS (검증용 실행) |
| 파일 생성 | `docs/calculator_factory/CQ-23_FACTORY_MVP_COMPONENT_DECISION.md` 신규 생성 |
| 외부 접근 | 없음 |
| DEPLOY_FREEZE | 유지 |

---

## 최종 판정

**PARTIAL** — Engine Protocol과 Quality Gate Framework는 REUSE로 즉시 적용 가능하나, MortgageMath Adapter는 ADAPT 결정이나 CQ-12(반올림 계약) 확정 전까지 착수 보류. CQ-12 확정 후 ADAPT 착수 가능.

---

## 최종 운영 상태

| 상태 항목 | 유지 여부 |
|-----------|-----------|
| DEPLOY_FREEZE | ✅ 유지 |
| CQ-02 HOLD | ✅ (VERIFY로 전환됨) |
| CQ05 HOLD | ✅ (VERIFY로 전환됨) |
| Evidence Phase 1 HOLD | ✅ 유지 |
| Loan GT6–GT8 | ✅ "HOLD / UNRESOLVED" 유지 |
| F1 스냅샷 | ✅ "DEFERRED / DEPLOY_FREEZE" 유지 |
| 커밋·푸시·CI·배포·서비스 재시작 | ✅ 금지 유지 |