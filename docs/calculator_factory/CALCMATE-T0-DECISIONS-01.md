# T0 미결정 항목 결정 기록

- 문서 ID: **CALCMATE-T0-DECISIONS-01**
- 문서 상태: **ADOPTED — DOCUMENT_ADOPTION: GRANTED (2026-12-16, 결정 기록 문서 채택)**
- 작성일: 2026-12-16
- 작성 근거: 사용자 지시 "T0 결정 기록 보완 및 저장"
- 기준 Git 상태(저장 전, READ_ONLY 확인): `master`, HEAD `9b2cdc3375ae1931e735cdcc43c553dcf8697cee` = `origin/master`, staged 0, `M 17 / ?? 360`
- 관련 문서:
  - [계산기 품질강화 TODO](계산기_품질강화_TODO.md)
  - [계산기 품질강화 로드맵](계산기_품질강화_로드맵.md)
  - [계산기 품질강화 에이전트 규칙](계산기_품질강화_에이전트_규칙.md)
  - [공개안전 배포동결 기록](공개안전_배포동결_기록_2026-10-12.md)

> 이 문서는 **결정 기록 후보 초안**이다. 문서 저장은 이번 지시의 허용 범위였지만, 문서 채택·구현·운영 변경 승인이 아니다.
> 방향에 대한 동의를 구현·커밋·PR·DB 변경 승인으로 해석하지 않는다.

---

## 0. 결정 상태 정의

| 상태 | 의미 |
|---|---|
| `AGREED_DIRECTION` | 진행 방향에 동의한 사항. 구체적 실행 범위 승인은 아님 |
| `APPROVED` | 구체적인 실행 범위까지 승인된 사항 |
| `NOT_GRANTED` | 실행 권한이 부여되지 않은 사항 |
| `PENDING` | 추가 확인 또는 결정이 필요한 사항 |

- 각 결정 항목은 위 상태를 구분해 표시한다. 한 항목 안에 여러 상태가 함께 있을 수 있다.

## 0-1. 공통 승인 경계

| 구분 | 상태 |
|---|---|
| 구현 | `IMPLEMENTATION: NOT_GRANTED` (별도 승인된 범위 제외) |
| 문서 채택 | `DOCUMENT_ADOPTION: GRANTED` (2026-12-16, 이 문서 한정) |
| Registry 갱신 | `REGISTER_UPDATE: NOT_GRANTED` |
| DB 쓰기 | `DB_WRITE: NOT_GRANTED` |
| 커밋·푸시·PR | 승인됨 — P1 CI 검증 범위(1단계 산출물·`ci.yml`) 한정. 그 외는 `NOT_GRANTED` |
| 배포 동결 | `DEPLOY_FREEZE: HOLD` |
| 운영 배포 | 승인 없음 |

- 문서 저장 자체는 이번 지시의 허용 범위다. 문서 저장을 문서 채택이나 구현 승인으로 해석하지 않는다.
- 코드, DB, Registry, 테스트, Git 이력, 배포 설정은 이번 문서 작성에서 변경하지 않았다.

---

## 1. 결정 요약표

| ID | 항목 | 방향 | 결정 상태 | 결정 주체 |
|---|---|---|---|---|
| D-T0-01 | 2027 요율 전환 일정 | 2027-01-02(KST) 이후 승인된 요율 전환·전체 재빌드 | `AGREED_DIRECTION` / 실행 `NOT_GRANTED` / 법령 재확인 `PENDING` | 사용자(프로젝트 책임자) |
| D-T0-02 | CI 검증 | 원격 PR로 `full-regression`·fail-closed 확인 | `AGREED_DIRECTION` / 원격 검증 PASS(PR #47, 2026-12-16) / P1 커밋·push·PR 승인 범위 | 사용자(승인), 구현 담당(준비) |
| D-T0-03 | 배포 동결 | 동결 유지, 표식 복원·해제는 별도 승인 | `AGREED_DIRECTION` / `DEPLOY_FREEZE: HOLD` / 복원·해제 `NOT_GRANTED` | 사용자(배포 책임자) |
| D-T0-04 | 성능 기준선 | 현 JSON은 전환 전 초안, 전환·재빌드 후 5회 재측정 | `AGREED_DIRECTION` / 재측정·최종 확정 `NOT_GRANTED` | 사용자(확정), 측정 담당(실행) |
| D-T0-05 | 계약 불일치 4건 | 구현·DB 실제 의미 기준 Contract 정합화 제안 | `AGREED_DIRECTION` / READ_ONLY 조사 가능 / 파일·DB·JS 수정 `NOT_GRANTED` / BMI 동등성 확인 `PENDING` | 사용자(기준 승인), 검증 담당(근거) |
| D-T0-06 | QA 공백·GT | 현 상태 유지, T1-A에서 실제 JS 검증 체계 개선 가능 | `AGREED_DIRECTION` / QA 코드·GT 변경 `NOT_GRANTED` | 사용자(범위 결정) |
| D-T0-07 | Registry v2/v3 소유권 | v3=상태·표시, v2=요율·`rate_schedule` | `AGREED_DIRECTION` / 데이터 변경·이관 `NOT_GRANTED` / T1-A 설계·호환 구조 별도 승인 | 사용자(아키텍처 결정) |
| D-T0-08 | 요율 변경 감지 시스템 선행 구현 | 운영과 분리된 독립 구현·테스트 | `AGREED_DIRECTION` / 독립 구현·테스트 별도 승인 / 운영 변경 `NOT_GRANTED` | 사용자(구현 범위 승인) |

---

## 2. 항목별 결정 기록

### D-T0-01 2027 요율 전환 일정

- **진행 방향:** 2027-01-02(KST) 이후 실제 요율 전환과 전체 재빌드를 진행한다.
- **결정 상태:** `AGREED_DIRECTION`. 요율 변경, 재빌드, PR, 병합은 각각 실행 전 `NOT_GRANTED`이며 별도 승인이 필요하다. 법령 원문·시행일 재확인은 `PENDING`.
- **결정 주체:** 사용자(프로젝트 책임자). 구현 담당은 재확인 자료를 준비한다.
- **근거:** 법정 요율 적용일 준수 책임이 사용자에게 있다. 법령·요율 데이터 변경은 에이전트 규칙상 별도 승인 사항이다.
- **적용 범위:** 2027 요율이 걸린 계산기(`four-insurances`, `weekly-holiday-allowance` 등, READ_ONLY 조사 기준)와 전체 재빌드.
- **선행 작업:** 2026-12-31 이전 법령 원문과 시행일을 READ_ONLY로 재확인한다. 미확정 요율은 확정값으로 기록하지 않는다(6절 참조).
- **T1과의 관계:** T1 전체를 2027년 이후로 미루지 않는다. T1-A(구조 개선·독립 검증)는 별도 승인 범위 내에서 2026년 12월부터 선행할 수 있다. T1-B(계산기 적용·통합 완료)는 2027 전환·재빌드·회귀·성능 기준선 확보 후 별도 승인으로 시작한다.
- **별도 승인 필요 작업:** 요율 데이터 변경, 전체 재빌드, 기준선 재생성, Git 커밋·push·PR·병합.

### D-T0-02 CI 검증

- **진행 방향:** 원격 PR을 통해 `full-regression`과 fail-closed 동작을 검증한다.
- **결정 상태:** `AGREED_DIRECTION`. 2026-12-16 사용자 승인으로 P1 CI 검증 범위(1단계 산출물·`ci.yml`·관련 테스트)의 커밋·push·PR을 진행했다. 원격 검증 결과는 **PASS**다(PR #47, run `49806168419`, commit `355a26c`). 원격 검증 PASS는 구현·병합 승인이 아니다.
- **결정 주체:** 사용자(승인), 구현 담당(커밋 전 로컬 확인 준비).
- **근거:** 수정된 `.github/workflows/ci.yml`의 `needs: full-regression`과 실패 시 Summary 실패 처리는 원격 PR에서만 확인된다.
- **적용 범위:** `.github/workflows/ci.yml`, `tests/test_tier2b_template_drift_check.py`, 1단계 산출물, `tests/test_step28_20_ssot_wiring.py`, `tests/test_step28_24_content_ssot_prompt_wiring.py`.
- **원격 검증 기록 (2026-12-16):**
  - PR #47: https://github.com/calcmate/calcmate/pull/47 (base `master`, head `ci/2026-12-16-tier2b-full-regression`). 커밋 `d94066b`(1단계 산출물·`ci.yml`), `58d8e84`(결정 기록 채택), `355a26c`(테스트 ppm 표기 수정).
  - 1차 run `49804926121` (commit `58d8e84`): Fast Unit Tests PASS, Quality Gates PASS, Ground Truth & Parity PASS, Full Regression FAIL. 실패 2건은 `four-insurances` 생성기가 D181(커밋 `dc7d478`)부터 요율을 100만분율 정수(`47500`)로 내보내는데 테스트가 리터럴 `0.0475`를 검사하던 master 기존 실패다. CI Summary는 `full-regression` 실패를 받아 종료 코드 1로 닫혔다(fail-closed 확인).
  - 수정(사용자 승인): PR #46과 같은 방식으로 두 테스트를 레지스트리 기반 ppm 표기 검사로 고쳤다(commit `355a26c`). 로컬 두 파일 재실행 18 passed, 1 warning.
  - 2차 run `49806168419` (commit `355a26c`): Fast Unit Tests PASS, Full Regression PASS, Ground Truth & Parity PASS, Quality Gates PASS, CI Summary PASS.
- **현재 상태:** PR #47은 열린 상태다. 병합은 별도 승인 사항이다.
- **별도 승인 필요 작업:** PR 병합, 추가 구현, 배포.

### D-T0-03 배포 동결

- **진행 방향:** 배포 동결을 유지한다.
- **결정 상태:** `AGREED_DIRECTION`, `DEPLOY_FREEZE: HOLD`. 표식 복원과 동결 해제는 `NOT_GRANTED`이며 별도 승인 사항이다. 표식 부재를 동결 해제로 해석하지 않는다.
- **결정 주체:** 사용자(배포 책임자).
- **근거:** 품질강화 기간 동안 계산기 공개·덮어쓰기 경로를 동결하는 정책이 유지된다. 현재 표식이 없어 서버 플래그 기준 동결이 꺼져 있다.
- **적용 범위:** `data/workspace/DEPLOY_FREEZE`, `.github/workflows/deploy.yml`, `.github/deploy_freeze_baseline.json`, `scripts/deploy_freeze_guard.py` 기준선. 작업 트리의 `data/workspace/_site/military-discharge-date/` dirty 2건을 포함한 기존 dirty·untracked 산출물.
- **구분:** HEAD 기준 guard 통과(`FREEZE_GUARD_OK 43 calculator files identical`, READ_ONLY 확인)와 작업 트리 보호 상태(`DEPLOY_FREEZE` 표식 없음, `is_frozen()=False`)를 구분해 기록한다. guard 통과는 작업 트리가 보호된다는 뜻이 아니다.
- **보존:** 기존 dirty·untracked 산출물은 정리·덮어쓰기·복원하지 않는다.
- **별도 승인 필요 작업:** `DEPLOY_FREEZE` 표식 생성·복원, 동결 해제, 배포 설정 변경, 배포.

### D-T0-04 성능 기준선

- **진행 방향:** 현재 JSON은 2026년 전환 전 초안으로 유지한다. 2027년 전환·재빌드 후 같은 환경에서 5회 재측정한다.
- **결정 상태:** `AGREED_DIRECTION`. 재측정 실행과 최종 기준선 확정은 `NOT_GRANTED`이며 별도 승인 사항이다.
- **결정 주체:** 사용자(최종 확정), 측정 담당(실행).
- **근거:** 현 기준선은 2027 요율 전 코드 기준이다. 군인은 `script.js` 스냅숏이 없어 응답 측정을 할 수 없다. 실업급여 p95 4,045ms는 이상치다.
- **적용 범위:** `docs/calculator_factory/perf_baseline_20261216.json`(5회, 15개, READ_ONLY 확인), `scripts/perf_baseline.py`.
- **작업 성격:** `scripts/perf_baseline.py`는 `build_calculator()`를 호출하므로 재실행 시 `_site`에 쓸 수 있다. READ_ONLY 작업으로 취급하지 않는다.
- **기록할 주석:** 군인 스냅숏 누락과 실업급여 p95 이상치는 최종 처리 방침이 정해질 때까지 별도 주석 대상으로 기록한다(6절 참조).
- **현재 상태:** 초안 파일 존재. 최종 기준선 아님.
- **별도 승인 필요 작업:** 재측정 실행, 최종 기준선 확정, 기준선 파일을 Git에 반영하는 작업.

### D-T0-05 계약 불일치 4건

- **진행 방향:** 구현·DB의 실제 의미와 출력 계약을 대조하고, 계산 결과를 임의로 변경하지 않는 방향으로 Contract 정합성을 제안한다.
- **결정 상태:** `AGREED_DIRECTION`. READ_ONLY 조사·분석은 가능하다. Contract 파일 수정, DB·JS 변경, 테스트 변경은 `NOT_GRANTED`이며 별도 승인 사항이다. BMI는 동등성 확인 전까지 `PENDING`.
- **결정 주체:** 사용자(기준 승인), 도메인 검증 담당(근거 제시).
- **근거:** 아래 4건은 READ_ONLY 조사 기준으로 Contract와 실제 출력이 다르다. 계산 결과를 바꾸지 않는 방향이 안전하다.
- **대상과 기록 기준(제안, 미승인):**
  - `real-estate-brokerage-fee`: Contract 출력 `applied_rate_pct`와 DB/JS 출력 `brokerage_fee`만 있는 차이를 기록한다. `formula_status`는 실제 운영 계산 공식 검증 여부와 참고용 공식 상태를 혼동하지 않도록 기록한다(현재 Contract `pending_validation`, v3 `contract_source.formula_status: operator_confirmed`). Contract `formula`와 실제 JS 분기가 다르다는 기존 관찰도 함께 기록한다.
  - `unemployment-benefit`: JS `benefit_days`와 DB `output_schema` 2개 항목의 차이를 기록한다. `benefit_days`는 내부 계산 필드와 공개 출력 필드를 구분해 기록한다.
  - `bmi-calculator`: Contract `formula: null`과 DB formula 존재 차이를 기록한다. 실제 JS·DB 결과 동등성을 확인하기 전까지 Contract 수정을 확정하지 않는다.
  - `military-discharge-date`: Tier2-B 스펙의 QA 15케이스를 기준 후보로 삼는다. Contract `test_cases` 0건과의 차이를 기록하고, 기준을 중복 정의하지 않는다.
- **지금 가능한 작업:** READ_ONLY 조사, 필드 의미 분석, 소비자 추적, 계약 정합성 제안.
- **별도 승인 필요 작업:** Contract 파일 수정, DB·JS 변경, 테스트 변경. 실제 계산 결과와 운영 동작을 바꾸는 작업은 별도 검증 후 승인한다.

### D-T0-06 QA 공백 및 GT

- **진행 방향:** 현 상태를 유지하고, 실제 운영 JS 실행을 통한 검증 체계 개선을 T1-A 선행 작업으로 허용한다.
- **결정 상태:** `AGREED_DIRECTION`. GT 확충과 QA 코드 변경은 `NOT_GRANTED`이며 구체적인 범위별 승인을 받는다.
- **결정 주체:** 사용자(범위 결정).
- **근거:** 2027 전환 우선 원칙과 기존 테스트 약화 금지 원칙. 현 QA는 커스텀 계산기 5개를 Step 6에서 DB formula로 재현해 실제 운영 JS 실행과 다르다.
- **적용 범위:**
  - GT 보유 현황: 15개 중 8개 보유, 7개 미보유(`NO_GT`). `NO_GT`와 `PASS`를 구분한다. GT 미보유를 PASS로 기록하지 않는다.
  - 커스텀 JS 5개 계산기(`unemployment-benefit`, `real-estate-brokerage-fee`, `annual-leave-allowance`, `annual-leave-remaining`, `freelancer-tax-3p3`)가 `CODE_BASED_SLUGS`에 없어 Step 6이 DB formula를 재현하는 문제.
  - `engine_parity`는 BMI·부동산 2개만 ADVISORY 대상.
- **정책 경계:** GT가 없다는 이유만으로 모든 빌드를 일괄 차단하지 않는다. 법률·요율 검증 HOLD는 별도의 필수 게이트로 유지한다.
- **T1-A 허용 방향:** 실제 운영 JS 실행을 통한 QA 검증 체계 개선은 T1-A 선행 작업으로 별도 승인 범위 내에서 진행할 수 있다.
- **별도 승인 필요 작업:** QA 코드·테스트 변경, GT 추가·수정.

### D-T0-07 Registry v2/v3 소유권

- **진행 방향:** v3와 v2의 역할을 나눈다.
- **결정 상태:** `AGREED_DIRECTION`. 실제 Registry 데이터 변경, 이관, 법령 데이터 수정은 `NOT_GRANTED`이며 별도 승인 사항이다. T1-A의 읽기 전용 통합 뷰·호환 구조 구현은 별도 구현 승인이 필요하다.
- **결정 주체:** 사용자(아키텍처 결정).
- **근거:** 전환 전 실제 요율 소스는 v2 `rate_schedule`이다. v3는 상태·표시 메타데이터로 한정하면 데이터 이관 없이 읽기 호환 계층을 설계할 수 있다.
- **역할 분담:**
  - v3(`docs/registry/*.yaml`): 상태, tier, 법령 참조, 표시 메타데이터.
  - v2(`docs/registry_auto.yaml`, `docs/legal_basis.master.yaml`): 요율, `rate_schedule`.
- **지금 가능한 작업:** 양쪽 Registry의 READ_ONLY 조사, 필드 소유권 비교, 충돌 목록 작성, 읽기 호환 계층 설계.
- **T1-A 범위(별도 승인):** 읽기 전용 통합 뷰와 호환 구조 구현.
- **원칙:** 읽기 호환 계층은 원본 데이터를 임의로 변경하지 않는다.
- **별도 승인 필요 작업:** Registry 데이터 변경, 이관, 법령 데이터 수정.

### D-T0-08 요율 변경 감지 시스템 선행 구현

- **진행 방향:** 2026년 12월부터 운영 요율과 분리된 독립 구현과 테스트를 진행한다.
- **결정 상태:** `AGREED_DIRECTION`. 독립 구현·테스트는 별도 승인 범위 내에서만 진행한다(`IMPLEMENTATION: NOT_GRANTED`). 운영 요율·DB·공식·자동 적용·배포는 `NOT_GRANTED`.
- **결정 주체:** 사용자(구현 범위 승인). 구현 담당은 독립 테스트 환경에서 검증한다.
- **근거:** 요율 변경 감지·영향 추적을 운영 전환과 분리해 먼저 검증할 수 있다. 실제 법령 데이터 수집 정확성과 법적 효력 검증은 2027년 실제 전환 시 별도로 확인한다.
- **구현·검증 항목:**
  - 실제 운영 요율과 분리된 테스트 데이터 사용.
  - 과거 요율과 가상 변경 요율을 이용한 변경 감지 검증.
  - 공포일·시행일 구분.
  - 법령 출처 및 조문 검증.
  - 변경 후보와 운영 적용값 분리.
  - 승인 전 자동 적용 차단.
  - 계산기별 영향 범위 추적.
  - 변경 전후 회귀 테스트.
  - 오류 후보 주입 및 복구 검증.
- **작업 경계:** 운영 요율 변경 금지, 운영 DB 변경 금지, 기존 계산 공식 변경 금지, 자동 적용 금지, 배포 금지. 독립 테스트 환경에서만 검증한다.
- **T1과의 관계:** 이 항목은 T1과 독립적으로 진행할 수 있다. 실행 순서 P3에서 별도 승인 범위로 진행한다.
- **별도 승인 필요 작업:** 독립 구현 범위 확정, 테스트 코드 작성·실행, 실제 법령 데이터 반영.

---

## 3. T1 착수 게이트

T1을 T1-A와 T1-B로 나눈다. 두 단계 모두 별도 구현 승인이 필요하다.

### T1-A: 구조 개선 및 독립 검증

- **시작 조건:** 2026년 12월부터 선행 가능. 별도 승인 범위 내에서만 실행한다.
- **조건:**
  1. P0 보호 상태 확인.
  2. 별도 테스트 경로 사용.
  3. 기존 운영 계산기와 산출물 보존.
  4. 기존 결과와 변경 결과의 동등성 검증.
  5. 실제 구현은 별도 승인 범위 내에서만 진행.
- **대상:**
  1. Registry v2/v3 읽기 호환 계층.
  2. 중복 실행 경로 조사 및 공통화.
  3. 공통 Node 실행 엔진.
  4. QA 실제 JS 실행 검증 체계.
  5. 엔진 간 데이터 계약 정리.
  6. 콘텐츠 엔진과 검증된 계산 결과 연결 구조.
  7. App Generator 중복 책임 분석 및 통합 설계.

### T1-B: 계산기 적용 및 통합 완료

- **시작 조건(모두 충족 후):**
  1. 2027 법정 요율 전환 확인.
  2. 승인된 요율 반영.
  3. 전체 재빌드 및 회귀 검증.
  4. 전환 후 성능 기준선 확보.
  5. T1-B 구체적 구현 범위 승인.
- **대상:**
  - 계산기별 실행 경로 전환.
  - 계산 결과 계약 통합.
  - 콘텐츠 엔진 연동 완료.
  - App Generator 통합.
  - 전체 파이프라인 통합 검증.

---

## 4. 전체 실행 순서

| 순서 | 내용 | 비고 |
|---|---|---|
| P0 | 보호 상태 확인 | READ_ONLY. 기존 dirty·untracked 보존 |
| P1 | CI 원격 검증 준비 및 승인 대기 | 커밋·push·PR은 별도 승인. 원격 검증 전 완료 아님 |
| P2 | 계약·QA·Registry 기준 READ_ONLY 정리 | D-T0-05·06·07. 파일·DB 변경 없음 |
| P3 | 요율 변경 감지 시스템 독립 구현 및 테스트 | D-T0-08. 별도 승인 범위, 운영 분리 |
| P4 | T1-A 구조 개선 및 독립 검증 | 별도 승인 범위, 별도 테스트 경로 |
| P5 | 2027년 직전 법령·요율 재확인 | 2026-12-31 이전 READ_ONLY |
| P6 | 2027-01-02 이후 승인된 요율 전환·전체 재빌드 | 각 단계 별도 승인 |
| P7 | 회귀 검증 및 성능 기준선 재측정 | `_site` 쓰기 가능, 별도 승인 |
| P8 | T1-B 착수 | P6·P7 및 T1-B 범위 승인 후 |

- 실제 일정은 법령 확인과 승인 상태에 따라 조정할 수 있다.

---

## 5. 미확정 항목

아래 항목은 확정된 값으로 기록하지 않는다. 2026-12-31 이전 READ_ONLY 재확인 대상으로 유지한다.

- 구직급여 2027 상·하한.
- 장기요양 13.90% 적용 여부.
- 고용보험 0.9% 적용 여부.
- 연말정산 `tax_year: 2026`의 2027 전환 대상 여부.
- 실제 법령 원문으로 확인하지 않은 요율.
- 성능 이상치 및 측정 누락의 최종 처리 방침.

---

## 6. READ_ONLY 확인 사실 (2026-12-16 기준)

이 절의 내용은 정적 조사·READ_ONLY 확인 결과다. 런타임 검증을 대신하지 않는다.

| 항목 | 확인 내용 |
|---|---|
| Git | `master`, HEAD `9b2cdc3375ae1931e735cdcc43c553dcf8697cee` = `origin/master`, staged 0, `M 17 / ?? 360` |
| 이 문서 저장 전 | 대상 파일 없음, `.gitignore` 미적용(`NOT_IGNORED`), `docs/calculator_factory/` 존재 |
| 배포 동결 | `DEPLOY_FREEZE` 표식 없음, `is_frozen()=False`. guard HEAD 기준 `FREEZE_GUARD_OK`(계산기 파일 43개) |
| 보호 대상 | `data/workspace/_site/military-discharge-date/index.html` modified, `script.js` untracked |
| 2027 전환 대상(예정) | `four-insurances` 2027 np_rate 0.05, `weekly-holiday-allowance` 최저임금 10,700원. 구직급여 상·하한·장기요양·고용보험은 HOLD·미적용 |
| 연말정산 | `tax_year: 2026` |
| CI | PR #47 원격 검증 PASS(run `49806168419`, commit `355a26c`): Fast Unit·Full Regression·Ground Truth & Parity·Quality Gates·CI Summary 모두 통과. 1차 run `49804926121`에서 Summary fail-closed 동작 확인 |
| 성능 기준선 | `perf_baseline_20261216.json` 존재(15개, 5회). 군인 `script.js` 스냅숏 누락, 실업급여 p95 4,045ms 이상치 |
| 계약 불일치 | `real-estate-brokerage-fee`, `unemployment-benefit`, `bmi-calculator`, `military-discharge-date` 4건 |
| QA·GT | `CODE_BASED_SLUGS` 누락 5개, GT 보유 8/15·미보유 7/15, `engine_parity` BMI·부동산 2개 ADVISORY |
| Registry | v3 `docs/registry/*.yaml`, v2 `docs/registry_auto.yaml`·`docs/legal_basis.master.yaml` |

---

## 7. 변경 이력

| 날짜 | 내용 | 상태 |
|---|---|---|
| 2026-12-16 | T0 미결정 항목 결정 기록 초안 작성(대화 내 초안) | DRAFT |
| 2026-12-16 | 보완 및 `docs/calculator_factory/CALCMATE-T0-DECISIONS-01.md` 저장. D-T0-01~08, 결정 상태 구분, T1-A/T1-B 분리, P0~P8 순서, 공통 승인 경계, 미확정 항목 반영 | DRAFT — DOCUMENT_ADOPTION: NOT_GRANTED |
| 2026-12-16 | 사용자 승인("승인한다")으로 결정 기록 문서 채택 및 P1 CI 검증 커밋·PR 범위 승인. T1-A·D-T0-08 구현 범위는 미지정 | ADOPTED — DOCUMENT_ADOPTION: GRANTED |
| 2026-12-16 | D-T0-02 원격 CI 검증 결과 기록: PR #47 1차 run FAIL(four-insurances 리터럴 검사 2건, Summary fail-closed 확인) → 테스트 ppm 표기 수정(`355a26c`) → 2차 run PASS(4개 잡+Summary) | ADOPTED |
