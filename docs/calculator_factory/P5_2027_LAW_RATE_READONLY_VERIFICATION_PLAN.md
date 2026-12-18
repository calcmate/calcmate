# P5 2027년 직전 법령·요율 재확인 — READ_ONLY 계획

- 문서 ID: `CALCMATE-P5-2027-LAW-RATE-READONLY-VERIFICATION-PLAN-01`
- 상태: `PROPOSED` — 실행 전 사용자 승인 필요
- 작성일: 2026-12-17
- 근거: `CALCMATE-T0-DECISIONS-01.md` D-T0-01, 4절 P5, 5절 미확정 항목, 6절 READ_ONLY 확인 사실
- 성격: **READ_ONLY**. 파일·DB·Registry·법령 데이터·배포 설정·Git을 변경하지 않는다. 네트워크는 읽기만 한다.

---

## 1. 목적

2026-12-31 이전에 2027년 적용 법령·요율을 **읽기 전용으로 재확인**해,
저장된 값과 공식 출처를 대조한 결과를 보고한다.
값을 바꾸지 않는다. 값 변경은 P6(2027-01-02 이후 승인된 요율 전환·전체 재빌드)에서 별도 승인 후 한다.

---

## 2. 범위 (검증 대상)

### 2-1. 저장된 2027 관련 값 (READ_ONLY 대조)

| # | 계산기 | 항목 | 저장 값 | 저장 위치 | 현재 상태 |
|---|---|---|---|---|---|
| 1 | four-insurances | 국민연금 근로자 요율 (2027) | 0.05 (5.0%) | `docs/legal_basis.master.yaml` rate_schedule overrides insurance_rates.np_rate | VERIFIED (법률 제20903호) |
| 2 | four-insurances | 건강보험 요율 (2027) | 0.03595 | 같은 파일 | (확인 필요) |
| 3 | four-insurances | 장기요양 보험료율 (2027 발표값) | 0.139 (13.90%) | announced_not_applied | ANNOUNCED_NOT_APPLIED (시행령 미공포) |
| 4 | four-insurances | 고용보험 근로자 요율 (2027) | 0.009 (0.9%, 정부안) | (HOLD) | HOLD (법 개정 미확인) |
| 5 | four-insurances | 기준소득월액 하한·상한 | 410,000 / 6,590,000 (2027-06까지) | 같은 파일 | (확인 필요) |
| 6 | weekly-holiday-allowance | 최저임금 시급 (2027) | 10,700원 | min_wage_hourly (separation_from 2027-01-01) | VERIFIED (고시 제2026-60호) |
| 7 | unemployment-benefit | 최저임금 시급 (2027) | 10,700원 | 같은 항목 | VERIFIED |
| 8 | unemployment-benefit | 일일 상한 (2027-01-01 분리) | 68,100원 | daily_max | CURRENT_LAW_AS_OF_2026-12-15 (재확인 필요) |
| 9 | unemployment-benefit | 구직급여 2027 상·하한 | 미확정 | — | PENDING (미확정) |
| 10 | year-end tax (연말정산) | tax_year | 2026 | `docs/legal_basis.master.yaml` (slug 연말정산_환급액_계산기) | 2027 전환 대상 여부 PENDING |

### 2-2. 공식 출처 (재확인 대상)

| 항목 | 출처 (저장된 URL) | 법령/고시 |
|---|---|---|
| 국민연금 np_rate 0.05 | 국민연금법(법률 제20903호, 2025-04-02 공포, 2026-01-01 시행) 부칙 제4조①2호 | 국민연금법 |
| 건강보험 hi_rate 0.03595 | (저장된 URL 확인) | 국민건강보험법 |
| 장기요양 0.139 | https://www.korea.kr/news/policyNewsView.do?newsId=148974757 | 노인장기요양보험법 시행령 제4조 |
| 고용보험 0.9% | (정부안, 법 개정 미확인) | 고용보험법 |
| 최저임금 10,700 | https://www.moel.go.kr/info/lawinfo/instruction/view.do?bbs_seq=20260800150 (고시 제2026-60호) | 최저임금법 제10조제1항 |
| 구직급여 상·하한 | 고용보험법 시행령 제68조제1항 | 고용보험법 |
| 연말정산 tax_year 2026 | 소득세법 [시행 2026. 7. 1.] | 소득세법 |

### 2-3. 미확정 항목 (5절)

- 구직급여 2027 상·하한
- 장기요양 13.90% 적용 여부
- 고용보험 0.9% 적용 여부
- 연말정산 `tax_year: 2026`의 2027 전환 대상 여부
- 실제 법령 원문으로 확인하지 않은 요율
- (성능 이상치는 P5 범위 밖)

---

## 3. 실행 계획 (READ_ONLY)

### 단계 1 — 저장 값 목록 고정 (로컬, 읽기)
1. `docs/legal_basis.master.yaml`의 2027 관련 키와 값을 추출해 표로 만든다.
2. 각 값의 `status`/`source`/`url`/`legal_basis` 필드를 기록한다.
3. `rate_schedule`의 `effective_from: 2027-01-01` 항목을 모두 나열한다.
4. `announced_not_applied` 항목을 나열한다.

### 단계 2 — 공식 출처 재확인 (네트워크, 읽기)
1. 각 항목의 공식 출처 URL을 읽는다 (`read_url`/`web_search`).
2. 법령 원문(국가법령정보센터)에서 해당 조문을 확인한다.
3. 시행일·공포일·개정 여부를 기록한다.
4. 변경이 감지되면 "변경 후보"로만 기록한다. 적용하지 않는다.

### 단계 3 — 대조 보고서 작성 (읽기)
1. 항목별로 `verified` / `pending` / `changed_candidate` / `unverified` 상태를 기록한다.
2. `status` 필드가 `CURRENT_LAW_AS_OF_2026-12-15`인 항목(구직급여 daily_max 등)은 재확인 결과를 보고한다.
3. `announced_not_applied` 항목은 시행령 공포 여부를 보고한다.
4. `HOLD` 항목은 법 개정 여부를 보고한다.

### 단계 4 — 결과 요약 (읽기)
1. 변경 후보가 있으면 목록과 근거를 정리한다.
2. 미확정 항목의 상태 변화를 기록한다.
3. P6에서 필요한 승인 사항을 정리한다.

---

## 4. 산출물

- READ_ONLY 보고서: `docs/calculator_factory/P5_2027_LAW_RATE_READONLY_VERIFICATION_REPORT.md` (실행 시 생성, 아직 없음).
- 보고서에는 값·출처·상태만 기록한다. 값 변경은 하지 않는다.

---

## 5. 경계 (금지 사항)

- `docs/legal_basis.master.yaml`, `docs/registry*.yaml`, `docs/registry/*.yaml` 수정 금지.
- DB 읽기만. DB 쓰기 금지.
- 법령 데이터 변경 금지.
- 배포 설정 변경 금지.
- Git 커밋·push·PR 금지.
- `_site` 쓰기 금지.
- 자동 적용 금지. 변경 후보는 보고만 한다.

---

## 6. 승인 요청

이 계획을 승인하면 단계 1~4를 READ_ONLY로 실행하고 보고서를 작성한다.
값 변경·커밋·배포는 하지 않는다. 변경 후보가 있으면 별도 승인을 요청한다.