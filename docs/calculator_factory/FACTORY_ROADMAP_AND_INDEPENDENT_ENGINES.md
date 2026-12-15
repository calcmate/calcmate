# Calculator Factory 개선 로드맵 및 독립 엔진 개발 계획

- 문서 ID: CALCMATE-FACTORY-ROADMAP-AND-INDEPENDENT-ENGINES-01
- 작성: 2026-10-26
- 상태: **계획 문서 — 구현 승인 아님.** 이 문서는 작업 순서와 작업 공간을 구분하는 기준이며, 코드 수정·엔진 개발·통합·테스트·커밋·푸시·배포·`DEPLOY_FREEZE` 해제를 승인하지 않는다.
- 근거 조사: CALCMATE-FACTORY-ASSET-AND-WORKSPACE-MATRIX-01(2026-10-26, 읽기 전용 정적 조사), [데이터 수집 인벤토리](../CALCMATE-DATA-COLLECTION-INVENTORY-01_REPORT.md), [로드맵](계산기_품질강화_로드맵.md) §9.6b·§10, [TODO](계산기_품질강화_TODO.md) FD-01~FD-10, [CQ-22 프로덕션 게이트 통합 설계서](CQ-22_Production_Gate_Integration_Design.md), [CQ-23 부품 결정안](CQ-23_FACTORY_MVP_COMPONENT_DECISION.md), `D:\law-rate-engine\docs\P2_CONTRACT_DECISIONS.md`
- 관계: 기존 로드맵·TODO의 CQ·FD·R 번호와 상태를 **대체하지 않는다.** 이 문서의 L(기존 라인)·E(독립 엔진) 단계는 기존 항목을 묶어 순서를 정하는 상위 계획이다. 상태의 정본은 TODO다.

### 표기

| 표기 | 의미 |
|---|---|
| **[확인]** | 2026-10-26 조사에서 코드·파일을 직접 읽어 확인(정적 증거, 실행 아님) |
| **[기존]** | 기존 보고서·문서에서 가져온 사실(이번에 재검증하지 않음) |
| **[미확인]** | 근거 없음 또는 확인하지 못함 |
| **[제안]** | 이 문서의 계획·권고 |

---

## 1. 기준선 (문서 작성 시점)

[확인] 2026-10-26T01:54Z — 저장소 `C:\Users\연수\Desktop\블로그자동_v12`, branch `docs/quality-roadmap`, HEAD `1915c51ca73dc1afa6e6aefcefe669501d1f1020`, staged 13 / tracked modified 86 / untracked 528(`--exclude-standard` 기준), `DEPLOY_FREEZE` ACTIVE(SHA-256 `8d1cc9a4…`). origin/master `e41433c`와 분기 [기존].

이 값은 작성 시점 기록이다. 이후 작업은 시작할 때 기준선을 다시 확인한다.

---

## 2. 원칙

1. 기존 계산기 생성 라인을 전면 재작성하지 않는다(로드맵 §10 `PARTIAL_REDESIGN_RECOMMENDED`와 같은 방향).
2. 현재 코드와 도구를 먼저 쓴다. Factory 25개 모듈을 한꺼번에 통합하거나 재작성하지 않는다.
3. 기존 라인 개선(L)과 독립 엔진 개발(E)을 분리한다.
4. 독립 엔진은 별도 작업 공간에서 개발·검증한 뒤, 인터페이스와 검증 결과가 확정되었을 때만 승인된 경로로 연결한다.
5. 판정은 [최소 필수조건 PASS 원칙](#부록-b-판정-원칙)(CALCMATE-MINIMUM-PASS-POLICY-01)을 따른다.
6. 구현·통합·커밋·푸시·배포·동결 해제는 단계마다 별도 승인한다.

---

## 3. 현재 구조 요약

### 3.1 기존 생성 라인 [확인]

| 경로 | 흐름 | 판정·차단 |
|---|---|---|
| 생성 | `api/routers/calculators.py` → `calculator_service` → `app_factory.save_app()` | 계약·검증 후 저장 |
| Build | `build_calculator()` → `app_generator.generate_calculator()` → `review_center.pre_build_qa()`(10단계) → `site_snapshot.write_site_snapshot()` | 수식 Hard Gate + HTML/JS 완결성 + QA 전부 통과 시만 스냅샷 |
| READY | `calculator_service` → `app_factory.promote_to_ready()` | 체크리스트 critical 항목, Mode A 수식 확정 해시, `legal_requirement`만 확인 |
| Deploy | `deploy_calculator()` | 동결 → HOLD → `legal_gate` → Build → `ReviewApprovalStore` 승인 해시 |
| 계산 | 운영 JS: `app_generator.generate_js()`·`_compute_js()`(slug 전용 분기: 대출·육아휴직·연말정산·자동차·IRP·BMI·주휴) / Python 미러: `formula_engine.execute_formula()`(AST 화이트리스트) | Build QA Step 6에서 미러 재현 |
| 법령 데이터 | `docs/legal_master/*.yaml` → `legal_basis.master.yaml`(RMS) → `registry_loader` → `app_generator`·`law_ssot` [기존: 인벤토리] | `legal_gate`, RMS 승격(회귀 = `pytest tests/` 전체) |

### 3.2 Factory [확인]

- 위치: `modules/factory/`(schemas·evidence·semantics·ground_truth·engine·adapters·parity·gates·release·ui·content).
- **운영 연결 없음:** `api/`·`modules/`(Factory 밖)·`scripts/`에서 `modules.factory` import 0건. 저장소 루트 일회성 스크립트 6개와 CI 스크립트만 사용.
- 연결 후보: `engine/adapters/production_js_adapter.py`(배포된 `script.js`를 Node로 실행, 미추적), `reference_engine_adapter.py`(CQ-19), `parity/ground_truth_reference.py`(CQ-20), `gates/approval_gate.py`(미추적).

### 3.3 READY 계산기 [확인]

v3 Registry `status: READY` 7개: `military-discharge-date`(defense_af), `annual-leave-remaining`·`자동차_취등록세_계산기`·`bmi-calculator`·`loan-repayment-calculator`(labor_af), `jeonse-vs-monthly`·`real-estate-brokerage-fee`(realty_af).

---

## 4. 기존 계산기 생성 라인 개선 로드맵 (L0~L6)

> 각 단계의 "기존 항목"은 이미 TODO·로드맵에 있는 작업이다. 이 문서는 새 번호를 부여하지 않고 순서만 묶는다.

### L0. 기준선과 기존 변경사항 보호

- **목표:** branch·HEAD·staged·modified·untracked 상태를 보존하고, 기존 변경사항의 소유권과 목적을 확인할 계획을 세운다.
- **현재 사실:** staged 13 [확인]. 미커밋 구현이 이미 있다 — CQ-05·CQ-06 수정, Factory 승인 게이트·GT 참조·반올림 테스트, SQLite-primary 스토리지 어댑터(staged) [기존: 작업 메모리 2026-10-24]. 배포 동결 구현(`modules/deploy_freeze.py`, `scripts/deploy_freeze_guard.py`, `.github/deploy_freeze_baseline.json`)이 git 미추적인데 수정된 `deploy.yml`이 가드 스크립트를 참조한다 [확인].
- **기존 항목:** FD-09(미커밋 구현의 승인 상태 확인).
- **선행 조건:** 실제 시작 기준선 재확인. 변경사항 처리 방침은 별도 승인.
- **완료 조건:** 삭제·초기화 없이, 파일 묶음별 소유 작업·승인 상태·커밋 여부 결정이 정리된 목록.
- **주의:** 이전 조사의 파일 수를 현재 상태로 간주하지 않는다. 이후 L1~L3 구현은 기준선이 정리된 뒤 시작하는 것을 권장한다 [제안].

### L1. READY 승격 계약 확정

- **목표:** `promote_to_ready()`의 READY 조건을 정의하고, 엔진 검증·GT·Parity·법령 근거·필수 게이트의 관계를 정한다.
- **현재 사실:** READY 조건에 엔진 결과·GT·Parity·게이트 결과·승인 대상 버전 결속이 없다 [확인]. 이미 READY인 엔트리는 조기 반환으로 승격 게이트를 다시 거치지 않는다 [확인].
- **기존 항목:** FD-03(DEC-06 게이트 필수성·ERROR/SKIPPED/NOT_APPLICABLE 매핑), FD-04(READY 완전 조건·승인 버전 결속), FD-10(통합 결정 패키지), [CQ-22 통합 설계서](CQ-22_Production_Gate_Integration_Design.md) §4.5(`promote_to_ready()`에서 `QualityGateRunner` 실행, **DESIGN DRAFT·미승인**).
- **반드시 다룰 항목:**
  1. 필수 검사 목록(계산기 유형·Tier별)
  2. 결과 처리 규칙 — PASS만 통과. FAIL·ERROR·SKIPPED·결과 누락은 READY 차단. NOT_APPLICABLE은 적용 제외 근거가 기록된 경우에만 허용 [제안, DEC-06 결정 대상]
  3. 필수 검사 하나라도 미통과면 READY 차단
  4. 예외·복구 경로는 HOLD로 처리(자동 READY 금지)
  5. 기존 READY 7개의 재검증 범위(L5로 연결)
  6. DEC-06, PC-06/07, Q1(`GateStatus` 유지 + 별도 `verdict`)과의 정합
- **완료 조건:** READY 필수 조건과 실패 상태 처리 계약이 결정안으로 정리되어 승인 준비 완료.

### L2. 기존 엔진과 Factory 검증 경로 연결 설계

- **목표:** 운영 JS 계산 엔진을 Factory에서 검증할 수 있는 경로를 설계한다.
- **검토 대상:** `app_generator.generate_js`·`_compute_js`, `production_js_adapter`, GT 모델·로더, Parity·Reference 검증, Build QA Step 6·7.
- **현재 사실:** Step 6은 Python 미러로 재현하므로 CODE_BASED 4개(`자동차_취등록세_계산기`, `연금저축_irp_세액공제_계산기`, `irp-tax-credit-v2`, `loan-repayment-calculator`)는 재현할 수 없다 [확인: `review_center.py:36`]. Step 7은 결과 None을 PASS로 처리한다 [기존: CQ-24]. 운영 JS를 직접 실행하는 테스트는 있으나 Build·READY에 연결되어 있지 않다 [기존].
- **기존 항목:** CQ-07(실제 엔진 비교 결과를 Build QA에 연결), CQ-19(Reference 독립성·결과 계약), CQ-20(Notion: GT→Reference 연결), CQ-24(첫 계산기 E2E).
- **중점 확인:**
  1. 검증 대상이 실제 배포되는 운영 JS인가(미러가 아님)
  2. 정답 데이터(GT)와 비교 가능한가
  3. 검사 누락·None이 PASS가 되지 않는가
  4. 운영 엔진 입출력과 Factory `CalculationResult`·`ResultContract`의 계약이 맞는가
- **완료 조건:** 연결 지점, 입출력 계약, 오류 처리, 검증 방법이 설계안으로 확정.

### L3. 기존 라인의 필수 품질 결함 보완

- **전제:** L1·L2 계약 확정 + 항목별 구현 승인.
- **우선 검토 항목:**

| # | 항목 | 근거 수준 | 기존 항목 |
|---|---|---|---|
| 1 | `promote_to_ready` 검증 조건 강화 | [확인] 조건 부재 | FD-04, CQ-22 설계 §4.5 |
| 2 | Build QA Step 6 검사 누락 보완 | [확인] CODE_BASED 재현 불가 | CQ-07 |
| 3 | Build QA Step 7 None→PASS 보완 | [기존] CQ-24 | CQ-05·CQ-07 |
| 4 | 법령·요율 누락 시 오래된 값 대체(M-4) | [기존] 인벤토리 / **[미확인] 정확한 코드 위치** | 인벤토리 6.2 P0-1 |
| 5 | CQ-05 orphan recovery HOLD 조건 검증 | [기존] HOLD(복구 경로 불안전) | CQ-05 |
| 6 | 콘텐츠 예시값↔엔진 결과 불일치 | [기존] D2, `check_g_calc`는 예시 하나 일치로 통과 [확인] | CQ-11, CQ-20(TODO 정의) |
| 7 | 승인 해시·배포 동결 조건 유지 | [확인] 현재 동작 | — |

- **주의:** M-4는 위험 후보다. 구현 전에 코드 위치와 현재 동작을 재확인한다. 조사되지 않은 문제를 확인된 결함으로 단정하지 않는다. 각 수정은 개별 승인·검증 기록을 남긴다.
- **완료 조건:** 승인된 수정이 개별 테스트와 관련 회귀를 통과. 미해결 항목은 READY 허용 여부와의 관계를 명시.

### L4. 승인·증거·데이터 관리 보완 (L1~L3과 병행 검토 가능)

| 검토 항목 | 현재 사실 | 기존 항목 |
|---|---|---|
| `ReviewApprovalStore` 지속성 | 메모리 저장, 재시작 시 유실(코드 주석상 의도적), 감사 기록 없음 [확인] | — (신규 검토 후보) |
| GT 단일 기준본 | 사본 3개: 정본 `ground_truth/…/v1.0.0.json`(로컬 전용 커밋), `modules/factory/ground_truth/…`(미추적, CQ-10 처분 notes), CI 스크립트 내장값 [기존] | CQ-10, FD-07 |
| 법령·요율 출처·적용 기간·버전 | `legal_master` 시행일 필드 0건, 레지스트리 `evidence_ref` 0건 [기존: FD-07] | FD-07, R4 |
| RMS·Registry 영향 범위 중복 | `rms.IMPACT_MAP` 하드코딩 ↔ `registry_loader` 역인덱스 [기존: 인벤토리] | 인벤토리 6.2 P2-9 |
| Factory Evidence와 실제 증거 연결 | Evidence 모델은 메모리, `docs/evidence/` 없음 [기존] | FD-07·FD-08, Evidence Phase 1 HOLD |

- **완료 조건:** 단일 기준 데이터, 증거 추적, 승인 지속성 결정이 문서화. 구현 우선순위는 READY 안전성과 데이터 무결성 영향 순.
- **주의:** 데이터 무결성에 영향을 주는 변경은 별도 승인.

### L5. 기존 READY 계산기 재검증

- **대상:** 3.3의 READY 7개(Registry와 운영 상태를 실행 시점에 재확인해 확정).
- **비교:** 운영 JS 결과, GT, 법령 근거, Parity, 회귀 결과.
- **기존 항목:** FD-05(HOLD — 상태 자동 변경 금지, FD-04 선행).
- **완료 조건:** 계산기별 PASS / FAIL / HOLD / BLOCKED가 근거와 함께 기록. 미검증 계산기를 검증 완료로 간주하지 않는다.
- **선행:** L1 계약, L2 경로, L3 필수 수정의 검증.

### L6. 출시 승인

- **조건:** 필수 게이트 통과, 증거·승인 기록 확인, 데이터·법령 근거 확인, 회귀 완료, `DEPLOY_FREEZE` 해제 권한과 절차 확인([동결 기록](공개안전_배포동결_기록_2026-10-12.md) §7).
- 구현·커밋·푸시·동결 해제·배포는 각각 별도 승인.

---

## 5. 별도 작업 공간 독립 엔진 (E1~E5)

> 어떤 엔진도 신규 구현이 확정된 것으로 간주하지 않는다. 검증 결과와 인터페이스가 확정되기 전에는 기존 라인에 연결하지 않는다.

| ID | 엔진 | 작업 공간 | 현재 판단 | 착수 선행 조건 |
|---|---|---|---|---|
| E1 | 독립 기준 계산 엔진 | 기존 라인과 분리된 독립 공간(위치 미정) | **NEW_ENGINE_REQUIRED 후보** | 계산 계약, 독립 출처, GT, 경계값·반올림 규칙 확정 |
| E2 | 법령·요율 데이터 엔진 | `D:\law-rate-engine` | 기존 구현 재사용·확장 | git 관리 방침, P2 미결 결정, 데이터 전달 계약 |
| E3 | 법령·요율 수집 엔진 | `D:\law-rate-engine`(collector) | 실제 수집 미검증 | E2 데이터 계약·출처별 수집 정책 |
| E4 | 법령·요율 스냅샷·승격 엔진 | `D:\law-rate-engine`(snapshot) | `P2_IMPLEMENTATION_HOLD` | 스냅샷 계약, `legal_basis.draft`·RMS 전달 계약, 승격·롤백 조건 |
| E5 | 외부 계산 라이브러리 어댑터 | `modules/factory/engine/adapters`(격리 유지) | 비교 검토 대상, 필수 아님 | 기능·라이선스·정밀도·추가 가치 검토 |

> **[2026-12-16 정정, D175]** 아래 E2·E3·E4의 "현재 사실"은 2026-10-26 기준이며 지금과 다르다.
> - `D:\law-rate-engine`은 현재 **git 저장소**다 (커밋 9개, 원격 없음, HEAD `648a19c`). `sources.yaml`, `src/law_rate_engine/`, `docs/P2_CONTRACT_DECISIONS.md`는 존재하지 않는다.
> - 내용은 E2 코어(`src/e2/`, 설계 미채택·구현 미승인)와 E2-NP(국민연금 요율·상하한·끝수·스냅샷, 관보 대조 기록)다.
> - 2026-12-16 원본 전체를 로컬 압축 보관하고, E2-NP를 v12 `engines/rates/np/`로 이관한다 (D177). E2 코어는 이관하지 않는다.
> - 이후 E2(데이터)·E3(수집)·E4(스냅샷·승격)는 v12 안의 독립 요율 엔진으로 진행한다: [통합 아키텍처 v1](계산기_통합아키텍처_v1.md) 6·7절.

### E1. 독립 기준 계산 엔진

- **목적:** 운영 엔진과 독립적인 방식으로 계산 결과를 검증한다.
- **근거:** 현재 Reference(`ReferenceEngineAdapter`)는 mortgagemath를 감싸며, 검산 대부분이 운영과 같은 공식을 따라 공식 자체의 정확성을 증명하지 못한다 [기존: CQ-10·CQ-19 기록]. Loan 공식 산식 출처(OD-01) 미확보 [기존]. 독립 고정밀 산술(IV-02)이 CQ-12 설계 초안의 제안이다 [기존].
- **필요 조건:** 공식 또는 명확한 계산 계약, 독립 구현 방식(Decimal·Fraction 등), 검증 가능한 GT, 경계값·반올림 규칙, 운영 엔진과의 비교 인터페이스(Factory `CalculationEngine`·`CalculationResult`).
- **독립 개발 조건 검토 [제안]:** 입출력 계약 정의 가능 ○, 운영 코드 비의존 테스트 ○, 정답·증거 확보 △(공식 출처 미확보), 버전·의존성 관리 ○(표준 라이브러리), 승인 경로 연결 ○(Parity 경유).
- **주의:** 운영 엔진 공식을 그대로 복제한 구현은 독립 검증 근거로 인정하지 않는다. 착수는 계산 계약과 정답 기준 확정 후 별도 승인.

### E2. 법령·요율 데이터 엔진

- **현재 사실 [확인]:** git 저장소 아님(`.git` 없음). `sources.yaml`(공식 출처 8곳: 법제처 법령정보·생활법령, 행안부 정부24, 국세청, 고용노동부, 통계청 KOSIS, 한국은행 ECOS, 보건복지부), `src/law_rate_engine/registry`(P0 Source Registry), 테스트 6개 파일, `data/` 비어 있음, 기존 라인 코드 참조 0건.
- **재사용:** `sources.yaml`, P0 Source Registry, 설계 문서(`docs/P2_*`), [데이터 수집 인벤토리](../CALCMATE-DATA-COLLECTION-INVENTORY-01_REPORT.md).
- **필요 작업:** git 관리 방침과 기준선 확정, P2 미결 결정 정리, 기존 라인(`legal_basis.draft`·RMS)과의 데이터 전달 계약 정의.
- **주의:** 기존 구현 폐기·재작성 승인 없음. 작업 공간 범위와 접근 권한 확인 전 파일 변경 없음.

### E3. 법령·요율 수집 엔진

- **현재 사실 [확인]:** `collector/`(mock 응답 기반), `tests/test_p1_collector.py`. 실제 수집의 완전성·신뢰성 [미확인].
- **선행 조건:** 출처별 수집 정책, 허용된 접근 방식(이용 약관·API 여부), 오류·누락 처리, 출처·시행일·수집 시각 추적, 실제 수집 결과 검증.
- **방침:** E2 데이터 계약과 출처 정책 확정 후 개발 여부 결정.

### E4. 법령·요율 스냅샷·승격 엔진

- **현재 사실 [확인]:** `snapshot/`(models·storage·utils), P2 테스트 4개 파일. `P2_CONTRACT_DECISIONS.md`가 결정 과제 3건(snapshot_id 누락 정책, 불완전 저장 후 재시도, 빈 체인+정상 인덱스)을 제안 상태로 두고 `P2_IMPLEMENTATION_HOLD` 유지.
- **선행 조건:** 스냅샷 모델·저장 방식, 데이터 무결성·버전 계약, `legal_basis.draft`·RMS 전달 계약, 승격·롤백 조건.
- **방침:** 선행 결정 완료 전 구현 시작하지 않음.

### E5. 외부 계산 라이브러리 어댑터

| 라이브러리 | 현재 상태 | 판단 |
|---|---|---|
| MortgageMath | Factory 어댑터 존재(수정됨), CQ-23 결정 **ADAPT**(CQ-12 확정 후) [기존], 반올림 결함 수정 테스트 미추적 [확인] | 비교용 재사용 후보. Reference로만, 운영 경로 연결 금지 |
| Formualizer | Factory 어댑터 존재, eval·라이선스 미확인·HALF_EVEN 차이로 운영 사용 금지 [기존] | 보류 |

- **방침:** 신규 필수 엔진으로 확정하지 않는다. 비교 검토 결과에 따라 재사용 / 실험용 격리 / 보류 중 하나로 결정. 검토 전 운영 계산 경로 연결 금지.

---

## 6. Factory 공통 품질 계층

Factory는 독립 엔진과 구분되는 **공통 검증·승인 계층**이다. 실제 호출 관계와 필요성을 확인한 뒤 단계별로 연결한다.

| 우선 | 항목 | 관련 모듈 [확인] | 연결 단계 |
|---|---|---|---|
| 1 | READY 필수 게이트 계약 | `gates/__init__.py`(정적 13 + 지연 등록 `ApprovalGate` [기존: FD-02]), `approval_gate.py` | L1 |
| 2 | 운영 JS 어댑터 연결 | `production_js_adapter.py` | L2 |
| 3 | GT·Parity 검증 | `ground_truth/`, `parity/`, `ground_truth_reference.py`, `reference_engine_adapter.py` | L2·L3 |
| 4 | 실패·누락·생략 상태 처리 | `GateStatus`, `ParityStatus`, DEC-06 | L1 |
| 5 | 증거 추적·승인 관리 | `evidence/`(메모리), `release/`(메모리) | L4 |
| 6 | Release·UI·Content 재사용 여부 | `release/`, `ui/`, `content/` — 운영은 `app_generator`가 담당해 기능 중복 [확인] | 재사용 여부 검토(DEFERRED) |

---

## 7. 의존 관계

```
L0 ─▶ L1 ─▶ L2 ─▶ L3 ─▶ L5 ─▶ L6
        │      │      ▲
        └──────┴─▶ L4 ┘   (L4는 L1~L3과 병행 검토, 무결성 영향 변경은 별도 승인)

E1 : 계산 계약·정답 기준 확정 ─▶ 독립 개발 ─▶ (검증 후) Parity 경유 연결 ─▶ L2·L5
E2 : git 방침·P2 결정 ─▶ E3·E4 순서 결정 ─▶ (검증 후) legal_basis.draft·RMS 경유 연결 ─▶ L4
E5 : 비교 검토 ─▶ 재사용/격리/보류 결정 (운영 경로 연결 없음)
```

- L1·L2 계약 확정 후에 READY·Build QA 구현을 승인한다.
- E1~E5는 검증 결과와 인터페이스 확정 전 기존 라인에 연결하지 않는다.
- L5는 필수 수정·연결이 검증된 뒤, L6는 모든 출시 조건과 별도 승인 후.

### 병렬 가능 [제안]

| 묶음 | 병렬 가능 여부 |
|---|---|
| L1 결정안 작성 ↔ L2 설계 | 설계는 병행 가능, 구현은 L1 승인 후 |
| E2(git 방침·P2 결정) ↔ L1·L2 | 독립 공간이므로 병행 가능 |
| E1 계산 계약 정리 ↔ L1·L2 | 병행 가능, 구현은 계약·정답 확정 후 |
| L3 개별 수정 | 항목별 승인 후 순차 권장(회귀 범위 분리) |

---

## 8. 별도 승인 지점

1. L0 기존 변경사항 처리 방침(커밋·보존·분리)
2. L1 결정 패키지(FD-03·FD-04, FD-10)
3. L2 설계 승인 및 L3 항목별 구현
4. L4 데이터 무결성 영향 변경(GT 정본, 승인 저장 방식, 법령 데이터)
5. L5 재검증 실행과 결과에 따른 상태 변경(FD-05)
6. E1 착수, E2 git 관리 시작·P2 구현, E3 실제 수집, E4 구현, E5 채택 여부
7. 독립 엔진의 기존 라인 연결
8. 커밋·푸시·배포·`DEPLOY_FREEZE` 해제

---

## 9. 미확인·보류 항목

| 항목 | 담당 단계 | 선행 조건 | 위험도 | 확인 방법 |
|---|---|---|---|---|
| `calculator_3way_sync.py`(1,044줄) 역할·호출 관계 | L2 | — | 중 | 정적 호출 추적 |
| 콘텐츠 G-gate 12개 실행 흐름·차단 여부 | L3-6 | — | 중 | `content_integrity`·`calculator_pipeline` 호출 추적 |
| CI 워크플로 세부 작업과 READY 연계 | L1 | — | 중 | `ci.yml` job별 정적 검토 |
| 기존 계산기 slug ↔ App Factory 항목 매핑 | L5 | — | 중 | Registry·DB·`_site` 대조 |
| M-4 요율 폴백 코드 위치·현재 동작 | L3-4 | — | **높음**(잘못된 요율 가능성) | `app_generator` 요율 조회 경로 정적 추적 |
| `QualityGateRunner` 게이트 수·필수성 계약 | L1 | FD-02 | 중 | 코드 `GATE_REGISTRY` 대조 |
| GT 기준본·사본 정리 방침 | L4 | 사용자 결정 | 높음 | 결정 기록 |
| `D:\law-rate-engine` git 관리 방침 | E2 | 사용자 결정 | 중 | 결정 기록 |
| 기존 변경사항 소유권·커밋 승인 상태 | L0 | — | 높음 | FD-09 진행 |
| E1 작업 공간 위치 | E1 | 사용자 결정 | 낮음 | 결정 기록 |

---

## 10. 기존 문서와의 충돌·불일치 (수정하지 않고 표시만)

| # | 내용 | 위치 |
|---|---|---|
| C-1 | TODO의 CQ-07 선행 조건은 CQ-04인데, CQ-04는 2026-10-21 "PASS (제한 범위)"가 되었으나 CQ-07은 BLOCKED로 남아 있음 | TODO 요약표 CQ-07·CQ-04 |
| C-2 | CQ-19·CQ-20·CQ-21의 정의가 TODO(결과 계약 어댑터 / Engine-Driven Content / Release Manifest)와 Notion 실행 기록(Reference 엔진 계약 어댑터 / GT→Reference 연결 / 첫 계산기 준비도)에서 다름. 이 문서는 TODO 정의를 기준으로 쓰고 Notion 명칭은 괄호로 병기함 | TODO, Notion 「🧪 계산기 품질강화」 |
| C-3 | CQ-18 Spec 확장 필드가 코드(`calculator_spec.py`)에 이미 있으나 로드맵은 "CQ-18 진입 조건 C18-1~C18-6 UNRESOLVED", TODO는 BLOCKED | 로드맵 §9.6b·§10, TODO |
| C-4 | CQ-22 통합 설계서는 DESIGN DRAFT(미승인)인데 그 일부(`approval_gate.py`)가 미추적 코드로 존재 | 설계서, `modules/factory/gates/approval_gate.py` |
| C-5 | Factory `ui`·`content` 패키지는 CQ-23 보고상 REUSE이나 운영 사용처 0건 | CQ-23 결정안, 코드 |
| C-6 | 게이트 수 12/13/14 표기 불일치 | FD-02 |

---

## 부록 A. 근거 위치 [확인]

- `modules/app_factory.py:385` `promote_to_ready`, `:1922` `save_app`
- `api/services/calculator_service.py:178`(READY), `:678`(Build), `:709`(pre_build_qa), `:725`(스냅샷), `:810`(Deploy), `:842`(legal_gate)
- `modules/review_center.py:36` `CODE_BASED_SLUGS`, `:547` `_js_smoke_test`, `:643` `pre_build_qa`
- `modules/formula_engine.py:25` `CUSTOM_COMPUTE_SLUGS`, `:99` `execute_formula`
- `modules/app_generator.py:525` `_compute_js`, `:1384` `generate_js`, `:2193` `generate_calculator`
- `api/services/review_approval_store.py:44` `ReviewApprovalStore`(in-memory)
- `modules/content_integrity.py:138` `check_g_calc`
- `D:\law-rate-engine\sources.yaml`, `src/law_rate_engine/{registry,collector,snapshot}`, `docs/P2_CONTRACT_DECISIONS.md`

## 부록 B. 판정 원칙

CALCMATE-MINIMUM-PASS-POLICY-01(2026-10-24): 단계별로 적용 가능한 최소 필수조건(정확성·데이터 무결성·보안·필수 회귀·법령/요율/출처)만 선언하고 증거를 연결한다. 충족하면 PASS 또는 PASS — LIMITED SCOPE(미검증 경계 명시)로 종결하고, 현재 게이트의 필수가 아닌 강화는 DEFER로 백로그에 둔다. 필수조건 실패·핵심 증거 누락·무결성 위험·심각한 보안 문제·기준선 드리프트가 있는 영향 범위만 HOLD한다. 검증하지 않은 경계를 통과로 간주하지 않는다.
