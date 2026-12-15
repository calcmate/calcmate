# CALCMATE-CQ17-GT8-CORRECTION-PROPOSAL-AND-APPROVAL-GATE-01

## GT8 수정 제안서 및 승인 게이트

- 문서 ID: CALCMATE-CQ17-GT8-CORRECTION-PROPOSAL-AND-APPROVAL-GATE-01
- 작성: 2026-10-19
- 상태: **PROPOSAL DRAFT** — 승인 전 검토용. 이 문서는 결정 사항이 아니며, 모든 수정은 별도 명시적 승인 후 수행한다.
- 참조 기록: CQ14, CQ15, CQ16, CQ13 (이미 확인된 사실만 인용)

---

## 1. 현재 상태 요약 (CQ14~CQ16 재확인)

### 1.1 GT8 현재 값 (v1.0.0 / v1.1.0 동일)

| 필드 | 값 |
|------|-----|
| principal | 100,000,000 |
| annual_rate | 5.0% |
| term_years | 100 |
| payment_count (n) | 1,200 |
| monthly_payment | 416,667 |
| total_payment | 500,000,400,000 |
| total_interest | 400,000,400,000 |
| source | VERIFIED_CALCULATOR |
| source_reference | test_loan_calculator.py::test_compute_result_extreme_values Case 3 |
| evidence_ref | null |
| tolerance (monthly) | 10.0 |
| tolerance_interest | 5,000.0 |
| tolerance_total_payment | 5,000.0 |
| semantic_class | B |
| notes (v1.1.0) | "Preserved from v1.0.0. Provenance: VERIFIED_CALCULATOR... Independent mathematical verification pending. Expected monthly_payment (416667) differs from independent..." |

### 1.2 확인된 산술 불일치 (CQ16 재확인)

| 관계 | GT 값 | 정합성 |
|------|------|--------|
| monthly_payment × 1,200 | 416,667 × 1,200 = **500,000,400** | total_payment(500,000,400,000)과 **1000배 차이** |
| total_payment - principal | 500,000,400,000 - 100,000,000 = **499,900,400,000** | total_interest(400,000,400,000)와 **99.9억 차이** |
| interest-only 계산 | 100,000,000 × 0.05 / 12 = **416,666.67** | monthly_payment(416,667)과 **일치** |
| 표준 원리금균등 (독립 계산) | 월 419,523 / 총 503,427,488 / 이자 403,427,488 | 세 필드 모두 **불일치** |

**결론:** 세 필드가 서로 다른 계산 규칙으로 생성되어 산술 정합성이 없음.

### 1.3 출처 및 검증 상태

| 항목 | 상태 | 비고 |
|------|------|------|
| source | VERIFIED_CALCULATOR | 테스트가 구체적 값 미검증 |
| source_reference | test_compute_result_extreme_values Case 3 | `monthly_payment > 0`만 검증 |
| evidence_ref | null | Evidence 연결 없음 |
| tolerance | 월 10.0 / 이자 5,000 / 총액 5,000 | 실제 차이(수천억) 커버 불가 |
| quarantine | v1.1.0 notes에 "QUARANTINED" 명시 | GT7과 동일 격리 필요 |

---

## 2. 계산 계약 비교 — 선택지 A vs B

### 선택지 A — 표준 원리금균등 상환 (Standard Amortization)

**계산식:**
```
r = annual_rate / 12 / 100  (월 이율)
n = term_years × 12         (납부 횟수)
factor = (1 + r)^n
monthly_payment = principal × r × factor / (factor - 1)
total_payment = monthly_payment × n
total_interest = total_payment - principal
```

**GT8 입력에 대한 독립 계산 결과 (Decimal 고정밀):**
| 필드 | 값 (정수 반올림) |
|------|-----------------|
| monthly_payment | 419,523 |
| total_payment | 503,427,488 |
| total_interest | 403,427,488 |

**정책 요소:**
- **반올림:** 내부 고정밀 유지, 표시 시 HALF_UP 원 단위 (DEC-CQ13-03 승인)
- **총상환액:** 내부 정밀도 월상환액 × n (DEC-CQ13-01, 02 승인)
- **총이자:** total_payment - principal (DEC-CQ13-03 승인)
- **100년 기간:** 현재 상한 없음, 기술적 오버플로 시 "계산 범위 초과" 메시지 (DEC-CQ13-05, 07)

### 선택지 B — 이자만 납부 별도 계약 (Interest-Only)

**계산식:**
```
monthly_payment = principal × annual_rate / 12 / 100  (이자만)
total_payment = monthly_payment × n × 1000  (현재 GT 값과 일치하려면 1000배 필요)
total_interest = total_payment - principal  (또는 별도 정의 필요)
```

**GT8 현재 값과의 비교:**
| 필드 | GT8 현재 | 이자만 납부 계산 | 차이 |
|------|---------|----------------|------|
| monthly_payment | 416,667 | 416,667 | **일치** |
| total_payment | 500,000,400,000 | 416,667 × 1,200 = 500,000,400 | **1000배 차이** |
| total_interest | 400,000,400,000 | 미정 (정의 필요) | - |

**문제점:** 현재 GT8의 total_payment는 이자만 납부 월액 × 1000 × 회차로만 설명 가능. 1000배 승수의 출처 불명.

---

## 3. 수정 제안서

### 3.1 권고 계산 계약 — 선택지 A (표준 원리금균등)

**결정:** GT8을 표준 원리금균등 상환 계약으로 수정 (선택지 A 채택)

**근거:**
1. `semantic_class: B`가 "변환 가능(단위 변환만 필요)"로 분류됨 → 원리금균등 전제
2. 대출 계산기의 기본 계약은 원리금균등 (CQ12, CQ13 승인)
3. 이자만 납부는 별도 상품으로 명시 필요 (현재 GT8은 의도 불명)
4. CQ13에서 이미 승인된 DEC-CQ13-01~05 계약과 일관성 유지

### 3.2 제안 기대값 (PENDING 승인)

| 필드 | 현재 GT8 | 제안값 (표준 원리금균등, 정수 반올림) | 차이 |
|------|---------|-----------------------------------|------|
| monthly_payment | 416,667 | **419,523** | +2,856 |
| total_payment | 500,000,400,000 | **503,427,488** | -499,496,972,512 |
| total_interest | 400,000,400,000 | **403,427,488** | -399,596,972,512 |

**주의:** 제안값은 표준 원리금균등 공식(Decimal 고정밀) + HALF_UP 정수 반올림 결과. 승인 후 v1.2.0 등 새 버전에 반영.

### 3.3 출처 라벨 및 Evidence 정책

| 현재 | 제안 | 비고 |
|------|------|------|
| VERIFIED_CALCULATOR | **MATHEMATICAL_KNOWN_VALUE** | 표준 공식 독립 계산으로 검증 가능 |
| evidence_ref: null | **새 Evidence ID 부여** | 독립 산술 근거 문서화 후 연결 |
| source_reference: test_loan_calculator.py | **제거 또는 보완** | 테스트는 값 미검증 |

**Evidence 요건 제안:**
- 출처 라벨별 의미 표준화:
  - `MATHEMATICAL_KNOWN_VALUE`: 표준 수학 공식으로 독립 재현 가능
  - `VERIFIED_CALCULATOR`: 운영 엔진과 동일 로직으로 검증된 값 (테스트가 구체적 값 검증 시)
  - `OFFICIAL_SOURCE`: 법령·공식 고시·권위 있는 표에서 직접 발췌
- `evidence_ref` 필수화: 출처 라벨과 1:1 매핑되는 Evidence 문서 ID

### 3.4 허용오차 재설정

| 필드 | 현재 tolerance | 제안 tolerance | 근거 |
|------|---------------|---------------|------|
| monthly_payment | 10.0 | **1.0** | 정수 반올림 오차 ±1원 |
| total_payment | 5,000.0 | **1.0** | monthly × n 정합성 보장 |
| total_interest | 5,000.0 | **1.0** | total_payment - principal 정합성 보장 |

**원칙:** tolerance는 반올림/정밀도 오차만 흡수. 계산 계약 차이를 tolerance로 흡수 금지 (CQ13 승인).

### 3.5 테스트 제안 (신규/보완)

| 테스트 ID | 목적 | 검증 내용 |
|-----------|------|----------|
| `test_gt8_monthly_payment` | 월상환액 정확성 | 기대값 419,523 ± 1 |
| `test_gt8_total_payment` | 총상환액 정확성 | 기대값 503,427,488 ± 1 |
| `test_gt8_total_interest` | 총이자 정확성 | 기대값 403,427,488 ± 1 |
| `test_gt8_arithmetic_consistency` | 산술 정합성 | monthly × 1200 = total_payment, total - principal = interest |
| `test_gt8_term_boundary` | 100년 경계 | n=1200 정수 검증, 오버플로 없음 |
| `test_gt8_provenance` | 출처 검증 | evidence_ref 존재, 라벨 MATHEMATICAL_KNOWN_VALUE |

**기존 테스트 변경 금지:** `test_compute_result_extreme_values`는 `monthly_payment > 0`만 유지 (경계값 생존 확인용).

### 3.5 버전 관리 및 격리 해제

| 항목 | 제안 |
|------|------|
| **v1.0.0** | **보존** (변경 금지, 격리 상태 유지) |
| **v1.1.0 DRAFT** | GT7만 수정, GT6/GT8 보존 (현 상태 유지) |
| **v1.2.0 (신규)** | GT8 표준 원리금균등 값으로 수정, GT6/GT7은 별도 결정 대기 |
| **격리 해제 조건** | ① 계산 계약 확정 ② 독립 산술 검증 ③ Evidence ID 연결 ④ 허용오차 재설정 ⑤ 테스트 통과 ⑥ 사람 승인 |

**GT6/GT7 영향:** GT8 수정은 GT6(140원 차이), GT7(100배 오류)과 독립. 각각 별도 승인 게이트 유지.

---

## 4. 의사결정 표

| 결정 항목 | 제안 | 근거 | 미확정 사항 | 필요한 승인 |
|-----------|------|------|------------|------------|
| **계산 계약** | **선택지 A (표준 원리금균등)** | CQ13 승인 계약과 일관, semantic_class B 해석 | 이자만 납부 별도 계약이 필요한지 | **필요** (정책 결정) |
| **월상환액 기대값** | **419,523** | 표준 공식 + HALF_UP 반올림 | 반올림 정책이 HALF_UP 확정인가 | **필요** (CQ13-03 확인) |
| **총상환액 기대값** | **503,427,488** | 월상환액 × 1200 정합성 | - | **필요** (연동 승인) |
| **총이자 기대값** | **403,427,488** | 총액 - 원금 정합성 | - | **필요** (연동 승인) |
| **반올림 정책** | **HALF_UP 정수** | CQ13-03 승인 (DEC-CQ13-03) | SRC-03 미확인이나 현재 동작 유지 | **이미 승인** (확인만) |
| **허용오차** | **모두 1.0** | 정합성 보장, 계약 차이 흡수 금지 | - | **필요** |
| **provenance 라벨** | **MATHEMATICAL_KNOWN_VALUE** | 독립 산술 재현 가능 | Evidence ID 발급 프로세스 | **필요** |
| **Evidence 요건** | evidence_ref 필수, 라벨별 Evidence ID | 출처 라벨 표준화 | Evidence 문서 템플릿 | **필요** |
| **새 GT 버전** | **필요 (v1.2.0)** | GT8 수정 위해 | v1.1.0 DRAFT 유지, v1.0.0 보존 | **필요** |
| **quarantine 해제** | **조건부 보류** | 위 5개 조건 모두 충족 시 | GT6/GT7 별도 게이트 | **필요** |

---

## 5. 구현 범위 (승인 후)

### 승인 후에만 수행할 작업:
1. **GT v1.2.0 JSON 생성** — `ground_truth/loan-repayment-calculator/v1.2.0.json`
   - GT8: 선택지 A 값으로 수정, `source: MATHEMATICAL_KNOWN_VALUE`, `evidence_ref: EV-GT8-001`
   - GT6/GT7: v1.1.0 값 보존 (별도 승인 대기)
   - `notes`에 수정 이력 기록

2. **Evidence 문서 생성** — `docs/evidence/EV-GT8-001.md`
   - 표준 원리금균등 공식, 독립 계산 과정, 반올림 규칙 문서화

3. **테스트 추가** — `tests/test_gt8_correction.py`
   - 위 3.5 표의 6개 테스트 케이스

4. **기존 GT v1.0.0 notes 보완** — 격리 사유 명시 유지

### 수행하지 않는 작업:
- GT v1.0.0, v1.1.0 수정
- GT6, GT7 값 변경
- Engine, Adapter, Registry 코드 변경
- quarantine 강제 해제

---

## 6. 다음 승인 게이트

| 게이트 | 조건 | 상태 |
|--------|------|------|
| **Gate 1: 계산 계약 확정** | 선택지 A/B/기타 결정 | **대기** |
| **Gate 2: 기대값 승인** | 월상환액/총액/총이자 3개 값 확정 | **대기** (Gate 1 종속) |
| **Gate 3: 출처·Evidence 정책** | 라벨 표준화, Evidence ID 체계 | **대기** |
| **Gate 4: 허용오차·테스트** | tolerance 재설정, 테스트 케이스 승인 | **대기** (Gate 2 종속) |
| **Gate 5: 버전 생성·격리 해제** | v1.2.0 생성, GT8 quarantine 해제 | **대기** (Gate 1~4 종속) |

**모든 게이트 통과 전까지:** GT8 `FAIL / QUARANTINED` 유지, 모든 HOLD 게이트 유지.

---

## 7. 기준선 및 무결성 확인

| 항목 | 값 |
|------|-----|
| Branch | docs/quality-roadmap |
| HEAD | 1915c51ca73dc1afa6e6aefcefe669501d1f1020 |
| origin/master | e41433c2ba66763afdf9bd8e7d84561dbd67ba16 |
| staged/modified/untracked | 0 / 88 / 495 |
| DEPLOY_FREEZE | 존재 |
| 보호 파일 해시 | 모두 일치 (bmi, engine, release, semantics) |
| GT8 파일 해시 | v1.0.0: E93810E9..., v1.1.0: 4FE1E503..., factory copy: 459AC83F... |

**변경 없음, drift 없음, 사용자 변경 보존됨.**

---

## 8. 요약 및 다음 단계

**GT8 핵심 문제:** 세 필드가 서로 다른 계산 규칙(이자만 납부 월액, 1000배 증폭된 총액, 정합성 없는 이자)으로 생성되어 산술 정합성 없음.

**권고:** 표준 원리금균등 계약(선택지 A)로 수정 → 월 419,523 / 총 503,427,488 / 이자 403,427,488 (HALF_UP 정수 반올림).

**필수 선행 승인 5개 게이트:** 계산 계약 → 기대값 → 출처/Evidence → 허용오차/테스트 → 버전 생성/격리 해제.

**현 상태 유지:** GT8 QUARANTINED, GT6/GT7 HOLD, 모든 CQ HOLD, DEPLOY_FREEZE 유지.

---

**작성 완료.** 이 문서는 제안서이며, 별도 명시적 승인 전까지 어떤 수정도 수행하지 않는다.