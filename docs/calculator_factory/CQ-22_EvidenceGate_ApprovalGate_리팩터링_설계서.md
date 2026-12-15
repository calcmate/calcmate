# CALCMATE-CQ22-EVIDENCE-GATE-REFACTOR-DESIGN-01

## EvidenceGate/ApprovalGate 리팩터링 설계서 — 개정 C (Contract 기반 Spec + 파일 기반 Evidence)

- 문서 ID: CALCMATE-CQ22-EVIDENCE-GATE-REFACTOR-DESIGN-01
- 최초 작성: 2026-10-20 (초안)
- 개정: 2026-10-20 — **개정 C** (CALCMATE-CQ22-DESIGN-DRAFT-REVISION-C-01)
- 상태: **DESIGN DRAFT — 미승인.** 이 문서는 설계 방향 초안이며 구현 승인·운영 정책 확정이 아니다. 각 구현 단계는 별도 승인이 필요하다.
- 근거:
  - CALCMATE-CQ22-EVIDENCE-GATE-UPPER-FLOW-AND-EMPTY-EVIDENCE-READONLY-01 (REPORTED)
  - CALCMATE-CQ22-EVIDENCE-GATE-REFACTOR-DESIGN-REVIEW-01 — 판정 BLOCKED_PENDING_DECISION
  - CALCMATE-CQ22-OPERATING-SPEC-EVIDENCE-SOURCE-DECISION-01 — Spec·Evidence 원천 비교

### 표기 규칙

| 표기 | 의미 |
|---|---|
| CONFIRMED | 실제 코드·데이터에서 확인 |
| REPORTED | 이전 조사 보고에만 존재 |
| UNKNOWN | 근거 부족 |
| UNVERIFIED | 확인하지 않음 |
| BLOCKED_PENDING_DECISION | 사람의 결정·승인 필요. 이 문서에서 확정하지 않음 |

### 개정 이력

| 개정 | 주요 변경 |
|---|---|
| 초안 | EvidenceGate/ApprovalGate 분리, Tier/Risk 게이트 표, `promote_to_ready()` 게이트 삽입, 인메모리 Evidence 승격 API |
| **C** | ① Spec 원천을 Contract instance 우선 + Registry 보완으로 정의(§4) ② Evidence 저장을 파일 기반으로 설계(§5) ③ READY 판정을 fail-closed 계약으로 재정의(§6) ④ 게이트 실행 책임을 `build_calculator()` 한 곳으로 정리(§7) ⑤ 기존 READY 7개 자동 변경 금지(§8) ⑥ 초안의 Tier 표 오류 수정(UIGate·ContentConsistencyGate 누락, Tier C RegressionGate 불일치)(§9) ⑦ 미결정 사항 7건 명시(§10) ⑧ 테스트 계획 보강(§11) |

---

## 1. 설계 목표

| 문제 | 현재 상태 (CONFIRMED) | 목표 상태 |
|---|---|---|
| 운영 경로에 factory 게이트가 없음 | `app_factory.py`·`calculator_service.py`·`routers/calculators.py`에서 `CalculatorSpec`·`QualityGateRunner`·`get_evidence_registry` 사용 0건 | 승격·빌드 경로에서 필수 게이트를 실행하고, 결과가 fail-closed 계약을 통과할 때만 상태 변경 |
| EvidenceGate가 UNVERIFIED를 PASS 처리 | STALE/CONFLICT만 차단(`gates/__init__.py:144-147`) | EvidenceGate는 구조·참조 무결성만, ApprovalGate가 VERIFIED + 승인 기록을 강제 |
| 빈 Evidence 목록이 PASS | `spec.evidence = []`이면 루프가 돌지 않아 PASS | Evidence 필수 여부 정책에 따라 판정(정책 자체는 §10 미결정) |
| VERIFIED 설정 주체·근거 없음 | 생성자·`from_dict()`·필드 대입으로 누구나 VERIFIED 설정 가능, 감사 기록 없음 | 승인 기록이 붙은 VERIFIED만 유효. 승인 API는 파일 저장소에서 잠금·감사와 함께 수행 |
| Evidence가 프로세스 메모리에만 존재 | `_global_registry`가 dict, 재시작 시 유실 | 파일 기반 영속 저장소(§5) |

---

## 2. 현재 사실 요약

| 항목 | 내용 | 분류 |
|---|---|---|
| Spec 로더 | `load_spec_from_registry` 없음(ABSENT) | CONFIRMED |
| App Factory 계산기 | `docs/registry/*_af.yaml` 7개, 모두 `status: READY`, `source: app_factory` | CONFIRMED |
| Contract instance | `docs/contract_schema/instances/` 4개(bmi, military, brokerage, irp-v2). READY 7개 중 3개만 해당. irp-v2 파일은 untracked, brokerage 파일은 로컬 수정 상태 | CONFIRMED |
| tier 체계 | Registry: 숫자(`2`, 하위 `B`). Contract: 문자열(`Tier1`, `Tier2-A`, `Tier2-B`). Factory: `S/C/R`. 세 체계 간 매핑 없음 | CONFIRMED |
| risk·complexity | Registry·Contract 모두 해당 필드 없음 | CONFIRMED |
| Contract formula | bmi·military는 `formula: null`인데 `formula_status: operator_confirmed`. 실제 수식의 위치는 다른 원천일 가능성 | CONFIRMED(값) / UNKNOWN(실제 원천) |
| Contract 내부 불일치 | brokerage: instance `formula_status: pending_validation`, index(`registry.yaml`) `operator_confirmed` | CONFIRMED |
| 입력 필드 타입 | Contract·Registry 모두 이름·라벨만 있음. `InputField.type/unit/min/max/enum` 원천 없음(Registry `date_fields`만 날짜 타입 단서) | CONFIRMED |
| Evidence 저장 | `EvidenceRegistry`는 프로세스 내 dict | CONFIRMED |
| GT 저장 선례 | 루트 `ground_truth/` JSON, `os.replace` 원자 쓰기, DRAFT/RELEASED, RELEASED 불변 | CONFIRMED |
| RMS 선례 | 프로세스 간 잠금 파일, `docs/legal_basis.backup/` 백업, `docs/LEGAL_BASIS_AUDIT.md` 감사 | CONFIRMED |
| 운영 DB | `blog_auto.db`에 `calculators`·`app_templates` 등만 있음. Evidence·승인 테이블 없음. Sheets 이중 동기화 어댑터 존재 | CONFIRMED |
| 스냅샷 리뷰 승인 | `review_approval_store` 인메모리, 재시작 시 유실이 의도된 설계 | CONFIRMED |
| HumanReviewGate | 로컬 브랜치(`aa28e88`)에만 존재, master(`e41433c`)에는 없음 | CONFIRMED |

---

## 3. 게이트 책임 재정의

| 게이트 | 책임 | 하지 않는 일 |
|---|---|---|
| **EvidenceGate** (기존 수정) | Spec이 참조하는 Evidence의 **구조·참조 무결성**: ① 참조 ID가 저장소에 존재 ② `validate_evidence()` 통과(필수 필드, content_hash 64자, `effective_to ≥ effective_from`, parameter/calculator ref 존재) ③ STALE·CONFLICT 차단(현행 유지) | 검증 상태(UNVERIFIED/VERIFIED) 판정, Evidence 필수 여부 판정 |
| **ApprovalGate** (신규) | ① 참조 Evidence가 모두 `VERIFIED`이고 **§5.5의 승인 기록이 존재** ② 판정 기준일에 효력 있음 ③ Evidence 필수 정책(§10-D3)이 요구하면 빈 목록 차단 | 구조 검증(EvidenceGate 담당) |

설계 원칙:

- 빈 Evidence 판정은 **한 곳(ApprovalGate)**에서만 한다. 초안은 같은 검사가 `validate_spec()`·EvidenceGate·ApprovalGate 세 곳에 중복돼 EvidenceGate의 "구조만 검사" 경계와 모순됐다.
- 판정 기준일은 `date.today()`가 아니라 `QualityGateContext`로 넘긴다(예: `target_date`). 실행 시점에 따라 결과가 달라지지 않게 하기 위해서다. 필드 이름·기본값은 구현 단계에서 확정한다.
- `verification_status == VERIFIED`라는 값만으로는 통과시키지 않는다. 승인 기록(§5.5)이 없는 VERIFIED는 ApprovalGate에서 FAIL이다. 생성자·`from_dict()`·필드 직접 대입으로 승인을 우회하는 경로를 막기 위해서다.

---

## 4. Spec 원천 — Contract instance 우선 + Registry 보완

### 4.1 구성 방식

`CalculatorSpec`은 저장된 SSoT가 아니라 **게이트 실행 시점에 기존 원천에서 조립하는 읽기 전용 뷰**로 둔다. 새 Spec 파일을 만들지 않으므로 데이터 중복을 늘리지 않는다.

- 우선 입력: `docs/contract_schema/instances/{slug}.yaml`
- 보완 입력: v3 Registry `docs/registry/*_af.yaml`의 해당 slug 항목
- 조립 함수: 신규 어댑터(이름 미정, 예: `build_spec_view(slug)`). 초안의 `load_spec_from_registry`는 존재하지 않으므로 그 이름에 의존하지 않는다.
- 어댑터는 원천 파일을 **읽기만** 한다. Contract·Registry를 수정하지 않는다.

### 4.2 필드별 출처와 우선순위 (제안)

| Spec 필드 | 1순위 | 2순위 | 누락 시 처리 | 분류 |
|---|---|---|---|---|
| `slug` | Contract `slug` | Registry 키 | 둘이 다르면 **조립 실패** | CONFIRMED(필드 존재) |
| `title` | Registry `name` | Contract `name` | 둘 다 없으면 SpecGate FAIL | CONFIRMED |
| `category` | Registry `category` | Contract `category` | 위와 같음 | CONFIRMED |
| `inputs[].name` | Contract `input_fields` | Registry `input_labels` | 목록이 다르면 **조립 실패** | CONFIRMED |
| `inputs[].label` | Registry `field_labels` | — | 없으면 이름을 쓰지 않고 SpecGate FAIL | CONFIRMED |
| `inputs[].type/unit/min/max/enum` | **원천 없음** | Registry `date_fields`는 날짜 타입 단서뿐 | 임의 추정 금지 | **BLOCKED_PENDING_DECISION** |
| `outputs[]` | Contract `output_fields` | Registry `output_labels`·`field_labels` | 목록이 다르면 조립 실패 | CONFIRMED |
| 수식·확정 상태 | **미정** — Contract `formula`가 null인 계산기가 있고, Registry `formula_confirmation`(해시)·DB `calculators.formula`도 존재 | — | 원천 불일치는 조립 실패 | **BLOCKED_PENDING_DECISION** |
| Ground Truth 참조 | 루트 `ground_truth/{slug}/` 저장소 | Contract `test_cases` | 어느 버전을 쓸지 미정, GT6–GT8 격리 상태 보존 필요(§10-D7) | **BLOCKED_PENDING_DECISION** |
| `legal` / `legal_refs` | Registry `legal_refs`·`legal_requirement` | Contract `legal_refs` | 둘이 다르면 조립 실패 | CONFIRMED |
| `evidence` | Evidence 저장소의 `calculator_refs` 역참조 | — | 정책 미정(§10-D3) | BLOCKED_PENDING_DECISION |
| `tier` | **매핑 없음** | — | 임의 매핑 금지 | **BLOCKED_PENDING_DECISION** (§10-D2) |
| `risk_level`, `complexity_level` | **원천 없음** | — | 임의 산정 금지 | **BLOCKED_PENDING_DECISION** (§10-D3) |

### 4.3 충돌·누락 처리 원칙

1. 같은 의미의 값이 두 원천에서 다르면 **어느 쪽도 고르지 않고 조립 실패**로 처리한다. 실패는 SpecGate FAIL로 나타나 READY를 막는다(§6).
2. 필수 필드가 어디에도 없으면 기본값을 채우지 않는다. `CalculatorSpec`의 dataclass 기본값(`tier=C`, `risk_level=MEDIUM` 등)이 조용히 쓰이면 정책 판정이 왜곡되기 때문이다. 어댑터는 이 필드들을 **명시적으로** 채우거나 실패해야 한다.
3. Contract instance와 Contract index(`registry.yaml`)의 상태가 다르면(예: brokerage `formula_status`) 조립 실패로 처리한다. 어느 쪽이 맞는지는 사람이 정한다.
4. Contract가 없는 계산기의 처리는 §10-D1에서 결정한다. 결정 전에는 이 어댑터로 Spec을 만들 수 없다.

---

## 5. Evidence 저장소 — 파일 기반

### 5.1 선택 근거

| 후보 | 판단 |
|---|---|
| A. 운영 DB(`blog_auto.db`) | 새 테이블이 필요하고 보호 파일 변경·Sheets 동기화에 영향 → 채택하지 않음 |
| B. 별도 저장 서비스 | 현재 존재하지 않음 → 후보에서 제외 |
| **C. 파일 기반** | GT 저장소의 원자 쓰기와 RMS의 잠금·감사·백업이 이미 운영 중 → **설계 방향으로 채택(구현 미승인)** |

### 5.2 파일 배치 (제안, 경로는 구현 단계에서 확정)

| 경로 | 내용 |
|---|---|
| `evidence/records/{evidence_id}.json` | Evidence 레코드 1건 = 파일 1개(`EvidenceRecord.to_dict()` 형식) |
| `evidence/approvals/{evidence_id}.jsonl` | 승인·거부·상태 전이 이력. 추가만 가능(append-only) |
| `evidence/AUDIT.md` 또는 `.jsonl` | 저장소 전체 감사 로그(RMS `LEGAL_BASIS_AUDIT.md` 방식) |
| `evidence/backup/` | 덮어쓰기 직전 원본 바이트 백업(RMS 방식, 자동 삭제 안 함) |
| `evidence/.lock` | 프로세스 간 쓰기 잠금 |

- 루트의 기존 `EV-GT8-001.json`은 **이동·수정하지 않는다.** 저장소로 편입할지는 별도 결정이다. 현재 UNVERIFIED이며 Evidence Phase 1 HOLD 대상이다.

### 5.3 쓰기 계약

1. 모든 쓰기는 `.lock`을 잡은 상태에서만 한다. 잠금 획득에 실패하면 즉시 실패하고 재시도는 호출자가 결정한다(RMS와 같음).
2. 쓰기 순서: ① 기존 파일 바이트를 `backup/`에 저장하고 해시를 감사 로그에 기록 ② 새 내용을 `*.tmp`에 기록 ③ `os.replace`로 교체 ④ 감사 로그 추가.
3. 어느 단계든 실패하면 결과를 `ERROR`(교체 전) 또는 `PARTIAL`(교체 후 후속 단계 실패)로 구분해 반환한다. 파일을 자동으로 되돌리지 않는다(RMS와 같음).
4. 읽기는 잠금 없이 해도 된다. `os.replace`가 원자적이라 읽는 쪽은 교체 전이나 교체 후 파일 중 하나만 본다.

### 5.4 상태 전이

| 전이 | 허용 | 필요 기록 |
|---|---|---|
| (신규) → UNVERIFIED | 허용 | 생성자, 생성 시각 |
| UNVERIFIED → VERIFIED | **승인 API로만** | §5.5 승인 기록 |
| UNVERIFIED → CONFLICT | 충돌 확인 시 | 사유, 충돌 대상 |
| VERIFIED → STALE | 효력 종료·근거 개정 시 | 사유 |
| VERIFIED → UNVERIFIED | 근거 변경으로 재검증이 필요할 때 | 사유, 이전 승인 기록 보존 |
| STALE·CONFLICT → UNVERIFIED | 근거 보완 후 재검토 | 사유 |
| 그 밖의 전이 | 거부 | — |

- 초안의 `reject_evidence()`는 거부를 CONFLICT로 기록했다. 거부와 충돌은 의미가 달라 그대로 쓰지 않는다. 거부를 별도 상태로 둘지, UNVERIFIED + 거부 이력으로 둘지는 구현 설계에서 정한다(UNKNOWN).
- 상태값을 저장소 밖에서 바꾼 파일(직접 편집 등)은 다음 감사 시 승인 기록과 대조해 불일치로 보고한다.

### 5.5 승인 기록 (필수 필드)

`evidence_id`, `from_status`, `to_status`, `approver`, `approver_role`, `approved_at`, `basis`(근거 설명), `content_hash_at_approval`.

- 승인 시점의 `content_hash`와 현재 레코드의 `content_hash`가 다르면 그 승인은 무효로 본다. 스냅샷 리뷰 승인의 해시 귀속 원칙과 같다.
- `approver`·`approver_role`로 허용되는 주체는 §10-D4에서 결정한다. 이 문서는 특정 승인자를 정하지 않는다.

### 5.6 백업·복구

- 복구는 `backup/`의 바이트와 감사 로그의 해시를 대조해 사람이 수행한다. 자동 복구는 하지 않는다.
- 저장소 파일을 Git으로 추적할지(이력 이중화)는 구현 단계에서 결정한다(UNKNOWN).

---

## 6. READY 판정 계약 — fail-closed

### 6.1 판정 규칙 (제안)

1. 게이트 실행 **전에** 필수 게이트 목록을 확정해 결과와 함께 저장한다.
2. 필수 게이트마다 결과가 정확히 하나 있어야 한다.
3. 다음 중 하나라도 해당하면 **READY 차단**:
   - `FAIL` — 게이트 등급(CRITICAL·HIGH 등)과 관계없이
   - `ERROR` — 게이트 실행 중 예외 포함
   - `SKIPPED`
   - 필수 목록에 있는데 `GATE_REGISTRY`에 등록되지 않은 게이트
   - 필수 목록에 있는데 결과가 없는 게이트(러너가 앞에서 중단한 경우 포함)
   - Spec 조립 실패(§4.3)
4. `NOT_APPLICABLE`은 **게이트별로 별도 정책이 허용한 경우에만** 통과로 본다. 허용 목록은 §10에서 결정한다. 결정 전에는 차단으로 본다.
5. `PASS`만 무조건 통과다.

### 6.2 현재 러너와의 차이 (CONFIRMED)

- `QualityGateRunner`는 CRITICAL 등급의 FAIL에서만 멈추고, `has_critical_fail()`만 노출한다. 예외는 `ERROR`, 미등록 게이트도 `ERROR`가 되며 둘 다 critical fail로 세지 않는다(`gates/__init__.py:511-528`).
- 따라서 초안의 `if runner.has_critical_fail(): 차단`으로는 위 규칙을 만족하지 못한다. 판정은 러너의 `has_critical_fail()`이 아니라 **§6.1 규칙을 구현한 별도 판정 함수**로 한다.
- 초안 §8의 "ApprovalGate를 HIGH로 시작"은 6.1-3과 충돌한다. 등급과 관계없이 FAIL이면 차단하므로, 등급 조정은 차단 여부를 바꾸는 수단으로 쓰지 않는다.
- 초안 §4.4처럼 `QualityGateRunner()`를 인자 없이 호출하면 Tier와 무관하게 등록된 게이트가 모두 실행된다. 반드시 6.1-1에서 확정한 목록을 넘긴다.

### 6.3 상태 변경과의 원자성

- `promote_to_ready()`는 현재 기존 검사(체크리스트 → formula 확정 → 법률 분류)를 마친 뒤 `_atomic_write_text`로 Registry에 READY를 기록한다(CONFIRMED). 게이트 판정은 **법률 분류 검사 뒤, Registry 기록 바로 앞**에 둔다.
- 게이트가 실패하면 Registry 파일을 쓰지 않는다. 판정과 기록 사이에 다른 분기를 두지 않는다.
- 게이트 결과(필수 목록, 각 결과, 판정)는 감사 목적으로 남긴다. 저장 위치는 구현 단계에서 정한다(UNKNOWN).

---

## 7. 게이트 실행 경로와 책임

| 경로 | 현재 (CONFIRMED) | 개정 제안 |
|---|---|---|
| `promote_to_ready()` | 체크리스트·formula 확정(호출자가 formula를 넘길 때만)·법률 분류 검사 후 READY 기록. **이미 READY면 검사 없이 성공 반환** | §6.3 위치에서 판정. 이미 READY인 경우의 동작은 §8 |
| `build_calculator()` | Formula Hard Gate, HTML/JS 완결성, pre_build_qa | **게이트 판정의 단일 책임 지점.** 판정 실패 시 빌드 중단 |
| `deploy_calculator()` | DEPLOY_FREEZE → HOLD(`source==app_factory`만) → 법률 게이트 → `build_calculator()` 재사용 | 순서 유지. 게이트는 build 내부에서 한 번만 실행되므로 deploy에서 다시 실행하지 않음 |
| `submit_calculator_generation()` | 생성·HOLD 저장 | **게이트 적용 안 함.** 생성 시점에는 Contract·Evidence가 확정되지 않음 |

- 기존 HOLD, 법률, formula 확정, 체크리스트, DEPLOY_FREEZE 검사는 게이트보다 **먼저** 실행하며 어떤 경우에도 우회하지 않는다.
- 비 App Factory 계산기(`source != app_factory`)를 대상으로 할지는 UNKNOWN이다. 현재 deploy의 HOLD 검사도 App Factory 계산기에만 적용된다.

---

## 8. 이미 READY인 계산기 7개

- 별도 재검증 정책이 결정되기 전까지 **상태를 자동으로 바꾸지 않는다.** HOLD로 되돌리거나, build·deploy를 막거나, Registry를 수정하지 않는다.
- 이 7개는 `promote_to_ready()`의 조기 반환 때문에 승격 경로로는 새 게이트를 거치지 않는다(CONFIRMED). §7처럼 build에 게이트를 넣으면 이 7개의 build·deploy가 막힐 수 있다. 그래서 build 경로에 판정을 적용하는 시점은 §10-D5 결정 이후로 미룬다.
- 재검증 방식(읽기 전용 감사, 결과 연결 방식)은 §10-D5에서 결정한다.

---

## 9. Tier/Risk별 게이트 적용 범위 — 제안(미확정)

### 9.1 현행 코드 기준 (CONFIRMED, `RiskComplexityMatrix.get_required_gates`)

- 모든 계산기: SpecGate, EvidenceGate, SemanticsGate, GroundTruthGate, ReferenceParityGate, NumericGate, InputValidationGate, **UIGate, ContentConsistencyGate**
- Tier R 또는 Risk HIGH/CRITICAL: + LegalGate, RegressionGate
- Tier C 또는 R: + ReleaseGate
- `requires_human_approval`(Tier R 또는 Risk HIGH/CRITICAL): + HumanReviewGate(로컬 브랜치에만 존재)

### 9.2 초안 표 정정

- 초안 표는 UIGate·ContentConsistencyGate를 뺐다. 현행 계약에 있는 게이트를 설계에서 임의로 빼지 않는다.
- 초안 표는 Tier C/Medium의 RegressionGate를 ✅로 표시했지만, 현행 코드는 Tier R 또는 Risk HIGH/CRITICAL에만 적용한다. 바꾸려면 별도 결정이 필요하다.
- `get_required_gates_for_spec`은 현재 `gates/__init__.py:574`의 함수이고 `RiskComplexityMatrix.get_required_gates`에 위임한다. 초안처럼 `CalculatorSpec`의 staticmethod로 옮기지 않고, **목록 결정의 SSoT는 `RiskComplexityMatrix` 하나**로 유지한다.

### 9.3 ApprovalGate·Evidence 필수 여부

초안의 다음 제안은 **근거가 없어(UNKNOWN) 확정하지 않는다** → §10-D3.

| 제안 | 위험 |
|---|---|
| Tier S: ApprovalGate 미적용, Evidence 선택 | UNVERIFIED·빈 Evidence로 READY 가능 |
| Tier C: ApprovalGate 적용, Evidence 권장(빈 목록 허용) | 빈 목록이면 ApprovalGate가 비교할 대상이 없어 자동 PASS. 대출 계산기처럼 Tier C 후보가 Evidence 없이 통과 가능 |
| Tier R / Risk HIGH·CRITICAL: Evidence 필수 | 방향은 타당해 보이나 Tier·Risk 원천 자체가 미정(§10-D2·D3) |

- 초안의 `evidence_required: bool`(기본값 `False`) 필드는 "Matrix 판단으로 자동 설정"이라는 설명과 기본값이 모순된다. 필드를 둘지, Matrix에서 계산할지는 §10-D3 결정 뒤 정한다.

---

## 10. 미결정 사항 — BLOCKED_PENDING_DECISION

| ID | 항목 | 선택지 | 근거 | 위험 | 필요한 결정 |
|---|---|---|---|---|---|
| D1 | Contract가 없는 4개 계산기(`annual-leave-remaining`, `자동차_취등록세_계산기`, `jeonse-vs-monthly`, `loan-repayment-calculator`)의 Spec 원천 | ① Contract를 먼저 작성 ② 게이트 대상에서 명시적 제외 ③ Registry만으로 부분 Spec | READY 7개 중 Contract는 3개(CONFIRMED) | ①은 작성 범위가 크고 Loan은 GT 문제로 HOLD 중. ②는 검증 공백. ③은 §4.3 원칙과 충돌 | 계산기별 처리 방식, Loan의 별도 처리 |
| D2 | tier 매핑 | Registry 숫자 tier / Contract `TierN-X` / Factory `S/C/R` 간 대응표 | 세 체계 공존, 매핑 없음(CONFIRMED) | 잘못된 매핑은 필수 게이트 목록 자체를 바꿈 | 대응표 승인 또는 단일 체계 선택 |
| D3 | risk·complexity 원천과 산정 규칙, Evidence 필수 여부 | ① Contract·Registry에 필드 추가 ② 별도 정책 파일 ③ 카테고리·법률 요구에서 유도 | 현재 원천 없음(CONFIRMED) | dataclass 기본값이 조용히 쓰이면 정책 왜곡 | 원천, 산정 규칙, Tier별 Evidence 필수 정책, NOT_APPLICABLE 허용 목록 |
| D4 | VERIFIED 승인 권한과 기존 승인 체계의 관계 | ① Evidence 승인 별도 운영 ② HumanReviewGate·스냅샷 리뷰 승인과 통합 ③ RMS 승인 흐름 확장 | 사람 승인 기록이 세 곳에 따로 있음(CONFIRMED) | 승인 중복·불일치, 자동화 주체의 자기 승인 | 승인 주체·역할, 기존 체계와의 우선순위 |
| D5 | 이미 READY인 7개의 재검증과 build·deploy 차단 | ① 읽기 전용 감사만 ② 감사 결과로 build 차단 ③ 감사 결과로 HOLD 전환 | 조기 반환으로 승격 게이트를 거치지 않음(CONFIRMED) | ②·③은 운영 중 계산기에 직접 영향, DEPLOY_FREEZE와 상호작용 | 정책과 적용 시점 |
| D6 | 구현 기준 브랜치와 미커밋 Spec 변경 | ① master(`e41433c`) 기준 ② 로컬 `docs/quality-roadmap` 기준 | `calculator_spec.py` 미커밋 +168줄, HumanReviewGate는 로컬에만 존재(CONFIRMED) | ①은 HumanReviewGate·CQ-18 변경 부재, ②는 master와 충돌 위험(`gates/__init__.py` ReleaseGate 구현 차이 포함) | 기준 브랜치, 미커밋 변경의 커밋·이관 방식 |
| D7 | GT v1.1.0/v1.2.0 DRAFT의 "QUARANTINED lifted" 메모 | ① 메모를 격리 유지 원칙에 맞게 정정 ② DRAFT 파일 보류·격리 ③ 격리 상태를 데이터 필드로 명시 | untracked DRAFT 파일 메모에 GT7·GT8 "QUARANTINED lifted" 기재. 운영 기준은 GT6–GT8 HOLD/UNRESOLVED·격리 유지. 격리 표시는 데이터 필드 없이 메모에만 존재(CONFIRMED) | GT 저장소가 최신 버전을 고르면 v1.2.0이 기본 선택될 수 있음(UNKNOWN) | 메모·파일 처리 방식. **이 문서는 해당 파일과 격리 상태를 변경하지 않는다** |

---

## 11. 테스트 계획 (개정)

테스트 실행은 구현 승인 뒤 별도 승인으로 진행한다.

### 11.1 게이트 단위

| 테스트 | 검증 계약 |
|---|---|
| EvidenceGate 구조·참조 회귀 | 참조 누락, `validate_evidence` 실패, STALE·CONFLICT → FAIL. UNVERIFIED·VERIFIED → 구조만 맞으면 PASS |
| EvidenceGate가 빈 목록을 판정하지 않음 | 빈 Evidence → EvidenceGate는 PASS(판정은 ApprovalGate) |
| ApprovalGate 상태별 | VERIFIED+승인 기록 → PASS. UNVERIFIED·STALE·CONFLICT·누락 → FAIL |
| ApprovalGate 우회 차단 | 생성자·`from_dict()`·필드 대입으로 만든 VERIFIED(승인 기록 없음) → FAIL |
| 승인 해시 귀속 | 승인 뒤 `content_hash` 변경 → FAIL |
| 판정 기준일 고정 | context의 기준일로 효력 판정(실행 날짜와 무관) |
| 미적용 게이트 상태 | 실제 상태값 `NOT_APPLICABLE`로 검증(초안의 "SKIP" 표현 정정) |

### 11.2 판정 계약 (§6)

| 테스트 | 검증 계약 |
|---|---|
| 모두 PASS → 허용 | 기본 정상 경로 |
| FAIL(등급별: CRITICAL·HIGH·MEDIUM·LOW) → 차단 | 등급과 관계없이 차단 |
| 게이트 예외 → ERROR → 차단 | 예외가 통과로 바뀌지 않음 |
| 미등록 게이트 → 차단 | 이름 오타·누락 등록 |
| 결과 누락 → 차단 | 러너가 앞에서 중단해 뒤 게이트 결과가 없음 |
| SKIPPED → 차단 | |
| NOT_APPLICABLE 허용 목록 밖 → 차단 | |
| Spec 조립 실패 → 차단 | §4.3 충돌·누락 |

### 11.3 경로·상태 변경

| 테스트 | 검증 계약 |
|---|---|
| 판정 실패 시 Registry 바이트 불변 | `promote_to_ready()` 실패 후 `*_af.yaml` 해시 동일 |
| 기존 검사 우선 | 체크리스트·formula·법률 실패가 게이트보다 먼저 반환됨 |
| 이미 READY인 계산기 | 상태 자동 변경 없음(§8) |
| build·deploy 단일 실행 | deploy 1회 호출에 게이트 판정 1회 |
| DEPLOY_FREEZE 우선 | 동결 상태에서 게이트 실행 전에 차단 |

### 11.4 Spec 어댑터 (§4)

| 테스트 | 검증 계약 |
|---|---|
| Contract·Registry 일치 → 조립 성공 | |
| slug·입출력 목록·legal_refs 불일치 → 조립 실패 | 어느 쪽도 고르지 않음 |
| Contract instance·index 상태 불일치 → 조립 실패 | brokerage 사례 |
| tier·risk 원천 없음 → 기본값 사용 금지 | dataclass 기본값이 쓰이지 않음 |
| 원천 파일 불변 | 조립 전후 Contract·Registry 해시 동일 |

### 11.5 Evidence 저장소 (§5)

| 테스트 | 검증 계약 |
|---|---|
| 원자 쓰기 | 교체 중 실패 시 기존 파일 유지, `*.tmp` 처리 |
| 잠금 | 동시 쓰기 한쪽 즉시 실패 |
| 감사·백업 | 쓰기마다 백업 파일과 감사 항목 생성 |
| 허용되지 않은 상태 전이 거부 | §5.4 표 밖의 전이 |
| 재시작 후 유지 | 새 프로세스(새 인스턴스)에서 승인 기록 조회 |

### 11.6 회귀

- 기존 `modules/factory/tests/test_factory_mvp.py`
- 게이트 목록 회귀: UIGate·ContentConsistencyGate가 필수 목록에서 빠지지 않음
- Tier × Risk 12개 조합의 필수 목록 표(§10-D2·D3 결정 뒤 기대값 확정)
- Loan 관련 테스트는 GT6–GT8 격리 상태를 바꾸지 않는 범위에서만 사용

---

## 12. 구현 순서 (제안) — 각 단계 별도 승인

| 단계 | 작업 | 선행 조건 |
|---|---|---|
| 0 | §10 결정(D1–D7) | 사람 결정 |
| 1 | EvidenceGate 수정 + ApprovalGate 신규 + §6 판정 함수 (운영 경로 미연결) | D3·D4·D6 |
| 2 | 파일 기반 Evidence 저장소 + 승인 기록 | D4·D6 |
| 3 | Spec 어댑터(읽기 전용) | D1·D2·D3 |
| 4 | `promote_to_ready()` 판정 연결 | 1–3 |
| 5 | `build_calculator()` 판정 연결 | 4 + D5 |
| 6 | 테스트 작성·실행 | 단계별 승인 |

---

## 13. 안전장치

| 위험 | 대응 |
|---|---|
| 기존 READY 계산기 운영 중단 | §8: 자동 변경 금지, build 연결은 D5 결정 뒤 |
| 게이트 결과 무시·우회 | §6 fail-closed 판정 함수, 판정 실패 시 Registry 미기록 |
| 승인 우회 | §3·§5.5: 승인 기록 없는 VERIFIED는 무효 |
| Evidence 저장소 손상 | §5.3 원자 쓰기·백업·감사, 자동 복구 없음 |
| 정책값 임의 생성 | §4.3: 기본값 사용 금지, 원천 충돌 시 조립 실패 |
| 격리·HOLD 상태 변경 | 이 설계는 GT6–GT8 HOLD/UNRESOLVED·격리, CQ-02/CQ-05 HOLD, Evidence Phase 1 HOLD, DEPLOY_FREEZE를 바꾸지 않음 |

- 초안의 "긴급 시 `evidence_required=False` 오버라이드 허용"은 fail-closed 계약을 우회하는 경로라 채택하지 않는다. 긴급 대응 절차가 필요하면 §10-D4·D5와 함께 별도로 정한다.

---

## 14. 승인 요청 사항

이 개정안은 다음 **방향**에 대한 검토를 요청한다. 승인은 구현 승인이 아니다.

1. EvidenceGate·ApprovalGate 책임 분리(§3)
2. Contract instance 우선 + Registry 보완의 읽기 전용 Spec 뷰(§4)
3. 파일 기반 Evidence 저장소(§5)
4. fail-closed READY 판정 계약(§6)
5. 게이트 실행 책임의 build 단일화와 generate 제외(§7)
6. 기존 READY 7개 자동 변경 금지(§8)

§10의 D1–D7은 이 승인과 별개로 결정이 필요하다.

---

## 15. 기준선 (개정 C 작성 시점)

| 항목 | 값 |
|---|---|
| Branch | `docs/quality-roadmap` (upstream 없음) |
| HEAD | `1915c51ca73dc1afa6e6aefcefe669501d1f1020` |
| origin/master | `e41433c2ba66763afdf9bd8e7d84561dbd67ba16` |
| staged / modified / untracked | 0 / 88 / 412 (파일 단위 474) |
| DEPLOY_FREEZE | 존재 |
| Registry 9개·`blog_auto.db` 해시 | 개정 전후 동일 |

초안의 "untracked 499"는 재현되지 않았다(UNKNOWN). 위 값은 `git status --porcelain` 기준이다.
