# AP-1.4 기준 데이터 v2·v3·엔진 매핑표

- 작업 ID: AP-1.4
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 승인 구분: RO + DOC (READ_ONLY 조사, 문서 작성)
- 조사 범위 (READ_ONLY, 파일 쓰기 없음):
  - `docs/legal_basis.master.yaml` (curated v2 소스)
  - `docs/registry_auto.yaml` (auto v2 소스)
  - `docs/registry/*.yaml` (v3 소스, 7파일)
  - `docs/legal_master/*.yaml` (법령 마스터, 6파일)
  - `engines/rates/np/*` (국민연금 엔진)
  - `modules/registry_loader.py` (`load_registry` v2, `load_registry_v3` v3, `load_legal_master`, `resolve`)
- 자동 삭제 없음. 본 문서는 관찰 결과만 기록한다.

## 1. 소스 정의와 우선순위 (코드 근거)

| 소스 | 로더 함수 | 파일 | slugs/entities |
|---|---|---|---|
| v2 (운영) | `load_registry` | `docs/legal_basis.master.yaml` + `docs/registry_auto.yaml` | 15 slugs (master 8 + auto 7, master 우선) |
| v3 (표시·상태) | `load_registry_v3` | `docs/registry/*.yaml` (7파일) | 15 slugs |
| legal_master | `load_legal_master` | `docs/legal_master/*.yaml` (6파일) | 17 entities |
| np 엔진 | (직접 import) | `engines/rates/np/*` | four-insurances 경로에서 사용 |
| resolve() | `resolve(slug)` | 위 셋을 합친 읽기 호환 뷰 | v2 우선, v3/legal_master로 빈 필드 보완 |

우선순위 규칙 (`resolve` docstring): v2가 운영 소스. v3와 legal_master는 v2에 없는 상태·표시·법령 참조 필드만 채운다. v2에 이미 값이 있는 필드는 덮어쓰지 않는다.

## 2. 소스 커버리지 (slug × 소스)

범례: M = legal_basis.master.yaml(curated) / A = registry_auto.yaml(auto) / V3 = docs/registry/*.yaml / LM = legal_master entity 참조 / NP = np 엔진 사용.

| slug | M | A | V3 | LM refs | NP |
|---|---|---|---|---|---|
| annual-leave-allowance | O | | O | labor_standards_act_60 | |
| annual-leave-remaining | | O | O | labor_standards_act_60 | |
| bmi-calculator | | O | O | (없음) | |
| four-insurances | O | | O | four_major_insurances | O |
| freelancer-tax-3p3 | O | | O | income_tax_act_127 | |
| jeonse-vs-monthly | | O | O | (없음) | |
| loan-repayment-calculator | | O | O | (없음) | |
| military-discharge-date | | O | O | military_service_act_18, _30 | |
| real-estate-brokerage-fee | | O | O | real_estate_agent_act_rule_20 | |
| severance-pay | O | | O | worker_retirement_benefit_act_8 | |
| unemployment-benefit | O | | O | employment_insurance_act_40 | |
| weekly-holiday-allowance | O | | O | labor_standards_act_55 | |
| 연말정산_환급액_계산기 | O | | O | income_tax_act_137 | |
| 육아휴직_급여_계산기 | O | | O | employment_insurance_act_70 | |
| 자동차_취등록세_계산기 | | O | O | local_tax_act_12, _decree_23, special_act_67, _66_4, _180, local_tax_act_17 | |

관찰:
- M(curated) 커버: 8개 (weekly, severance, annual-leave, unemployment, four-insurances, 연말정산, 육아휴직, freelancer).
- A(auto) 커버: 7개 (jeonse, annual-leave-remaining, military, real-estate, 자동차, bmi, loan).
- V3: 15개 전부.
- LM: 12개 slug이 1개 이상 참조. 3개(bmi, jeonse, loan)는 참조 없음.
- NP 엔진: four-insurances 1개.

## 3. slug × 핵심 필드 매핑 (v2 vs v3)

공통 필드(양쪽 모두 존재)는 13~14개. v2 전용 필드(법령·요율·운영)와 v3 전용 필드(표시·상태·UI)는 서로 분리되어 있다.

### 3-1. v2 전용 필드 (v3에 없음) — 법령·요율·운영 원천

| 필드 | 의미 | 해당 slug |
|---|---|---|
| law | 법령명 | curated 8개 |
| article | 조문 | curated 8개 |
| related_articles | 관련 조문 | curated 8개 |
| authority | 권한기관 | curated 8개 |
| confidence | 신뢰도 | curated 8개 |
| last_verified | 검증일 | curated 8개 |
| verification_source | 검증 출처 | curated 8개 |
| needs_human_legal | 사람 확인 필요 | curated 8개 |
| writer_note | 작성자 메모 | curated 8개 |
| reviewer_expectation | 검수 기대 | curated 8개 |
| forbidden_articles | 금지 조문 | curated 8개 |
| forbidden_phrases | 금지 문구 | curated 8개 |
| rate_schedule | 연도별 요율 전환 | four-insurances, weekly-holiday |
| insurance_rates / insurance_rates_as_of | 보험료율 | four-insurances |
| benefit_amounts / benefit_days_table / benefit_periods | 실업급여표 | unemployment |
| income_tax_brackets / labor_deduction_table / personal_deduction / tax_credit_limits / tax_year | 세율표 | 연말정산 |
| parental_leave_benefit | 육아휴직 급여율 | 육아휴직 |
| withholding_rules | 원천징수 규칙 | freelancer |
| announced_not_applied | 미적용 고시 | four-insurances, freelancer |
| content_ssot | 콘텐츠 SSOT 해시 | 일부 |
| compute_rules | 계산 규칙 | freelancer, weekly, jeonse(registry_auto) |
| extra_inputs | 추가 입력 | unemployment, weekly, 육아휴직 |
| article (law text) | 법령 본문 | curated 8개 |

### 3-2. v3 전용 필드 (v2에 없음) — 표시·상태·UI

| 필드 | 의미 | 비고 |
|---|---|---|
| card_desc | 카드 설명 | 15개 전부 |
| card_label | 카드 라벨 | 15개 전부 |
| display_order | 표시 순서 | 15개 전부 |
| input_labels / output_labels / field_labels | 입출력 라벨 | 15개 전부 |
| status | READY 등 | af 계산기 (military, annual-leave-remaining, bmi, jeonse, loan, real-estate, 자동차) |
| tier / tier_subtype | 티어 | af 계산기 |
| source | app_factory | af 계산기 |
| contract_source | 계약 출처 | 일부 |
| html_source | HTML 출처 | military |
| legal_refs | 법령 엔티티 ID 목록 | 15개 전부 (bmi/jeonse/loan은 빈 배열) |
| legal_refs_excluded_pending_review | 보류 법령 | 자동차 |
| legal_requirement | 법적 요구사항 | loan |
| review_checklist | 검수 체크리스트 | af 계산기 일부 |
| writer_context | 작성 컨텍스트 | 15개 전부 |
| content | 콘텐츠 메타 (evergreen, update_cycle, content_caveat) | 15개 전부 |

### 3-3. 공통 필드 (양쪽 모두 존재, 13~14개)

name, slug, category, emoji, compute_type, date_fields, validation_mode, difficulty, difficulty_status, content(메타), related_slugs, field_labels(일부), legal_refs(일부).

## 4. 중복·충돌 목록 (자동 삭제 없음)

### 4-1. 필드값 충돌 (같은 필드, 다른 값)

| slug | 필드 | v2 값 | v3 값 | 판정 |
|---|---|---|---|---|
| annual-leave-allowance | field_labels | {} (빈) | {daily_wage, unused_days, annual_leave_allowance} | v3 우세 (v2 비어 있음) |
| severance-pay | field_labels | {} | {employment_period_months, average_wage, severance_pay} | v3 우세 |
| unemployment-benefit | field_labels | {} | {daily_wage, insurance_period, daily_benefit, benefit_days, total_benefit} | v3 우세 |
| weekly-holiday-allowance | field_labels | {} | {hourly_wage, weekly_hours, weekly_holiday_pay} | v3 우세 |
| 육아휴직_급여_계산기 | field_labels | {} | {monthly_ordinary_wage, leave_months, monthly_benefit} | v3 우세 |
| 연말정산_환급액_계산기 | field_labels | {} | {total_salary, family_count, paid_tax, estimated_refund} | v3 우세 |
| four-insurances | field_labels | {} | {monthly_salary, national_pension, health_insurance, ...} | v3 우세 |
| freelancer-tax-3p3 | field_labels | {} | {income, withholding_tax, net_payment} | v3 우세 |
| 연말정산_환급액_계산기 | content.evergreen | False | True | 충돌 (사람 확인) |
| 연말정산_환급액_계산기 | content.update_cycle | yearly | None | 충돌 |
| 연말정산_환급액_계산기 | content.content_caveat | None | crude_estimate | v3 우세 |
| jeonse-vs-monthly | content.evergreen | None | True | v3 우세 |
| jeonse-vs-monthly | content.update_cycle | None | None | 일치 |
| jeonse-vs-monthly | related_slugs | ['real-estate-brokerage-fee'] | [] | 충돌 (v2에만 관계 있음) |
| military-discharge-date | content.evergreen | None | True | v3 우세 |
| military-discharge-date | compute_type | date_based | date_based_custom | v3 더 구체적 |
| 자동차_취등록세_계산기 | content | (law text 없음) | {evergreen, update_cycle, content_caveat} | v3 보유, v2 없음 |

### 4-2. 중복 소스 (같은 정보가 두 소스에 존재)

- 15개 slug 모두 v2와 v3 양쪽에 존재 (v2 운영 + v3 표시). resolve()가 v2 우선으로 병합.
- legal_basis.master.yaml(curated)과 registry_auto.yaml(auto)는 v2 내부에서 master 우선 (auto는 master에 없는 7개만).
- legal_master entity와 registry v3 legal_refs: 17개 entity 모두 참조됨 (미참조 entity 0건).

### 4-3. 법령 참조 충돌

- 없음. 12개 slug의 legal_refs가 모두 legal_master에 존재 (MISSING 0건).

## 5. 누락 목록 (자동 삭제 없음, 보고만)

### 5-1. 법령 참조 누락 (legal_refs 빈 배열)

| slug | 사유 | 비고 |
|---|---|---|
| bmi-calculator | 표준 건강 공식 (WHO BMI), 한국 법령 해당 없음 | 법령 참조 불필요 (H1 아님) |
| jeonse-vs-monthly | 주택임대차보호법 제7조의2 관련이나 legal_refs 비어 있음 | 법령 연결 누락 후보 (H2) |
| loan-repayment-calculator | 표준 원리금균등 공식, 한국 법령 해당 없음 | 법령 참조 불필요 |

### 5-2. curated v2 (legal_basis.master.yaml) 미등록 slug (7개)

jeonse-vs-monthly, annual-leave-remaining, military-discharge-date, real-estate-brokerage-fee, 자동차_취등록세_계산기, bmi-calculator, loan-repayment-calculator.

이 7개는 auto v2 (registry_auto.yaml) + v3 + legal_master로만 구성된다. curated 검증(law/article/authority/confidence 등)이 없음.

### 5-3. np 엔진 매핑

- `engines/rates/np/*`는 four-insurances 계산 경로에서만 사용 (국민연금 기여금).
- np 엔진은 registry에 slug로 매핑되지 않음 (계산기 내부 구현 의존).
- rate_schedule 보유 slug: four-insurances, weekly-holiday-allowance (2개).

### 5-4. DB↔registry 불일치 (참고, AP-1.1 연계)

- DB `calculators` 테이블의 15개 slug와 registry v2/v3의 15개 slug는 동일 (slug 집합 일치).
- DB updated_at이 registry 파일보다 오래된 경우가 다수 (AP-1.1에서 기록).

## 6. resolve() 동작 요약 (코드 근거)

- v2 엔트리 복사 → legal_master entity 필드로 빈 값 보완 → v3 상태·표시 필드로 빈 값 보완.
- v2에 이미 값이 있는 필드는 덮어쓰지 않음 (v2 우선).
- legal_master entity가 v3 legal_refs를 통해 연결됨.
- 결과: slug당 약 30~40개 필드를 가진 통합 뷰.

## 7. 완료 기준 대조 (AP-1.4)

- slug × 필드 매핑표: 완료 (섹션 2, 3).
- 중복·충돌·누락 목록: 완료 (섹션 4, 5).
- 자동 삭제 없음: 준수 (READ_ONLY).
- 변경 범위: 문서 1개 (이 파일). DB/Registry/GT/코드 변경 없음.

## 8. 증거

- 로더: `modules/registry_loader.py` (`load_registry`, `load_registry_v3`, `load_legal_master`, `resolve`, `find_impacted`).
- 파일: `docs/legal_basis.master.yaml`, `docs/registry_auto.yaml`, `docs/registry/*.yaml` (7), `docs/legal_master/*.yaml` (6), `engines/rates/np/*`.
- 조사 스크립트: Python REPL (저장소 밖, READ_ONLY).
- 본 문서는 READ_ONLY 조사 결과이며 DB/Registry/GT/코드 변경 없음.
