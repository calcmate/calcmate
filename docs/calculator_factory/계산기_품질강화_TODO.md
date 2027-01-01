# 계산기 품질강화 — 실행 Todo

- 문서 ID: CALCMATE-CALCULATOR-QUALITY-TODO-01
- 작성: 2026-10-10 (CALCMATE-CALCULATOR-QUALITY-DOCS-SETUP-01)
- 역할: **이 프로젝트 실행 상태의 기준 문서.** 작업 상태는 이 파일에서만 갱신한다.
- 함께 읽을 문서: [로드맵](계산기_품질강화_로드맵.md), [에이전트 규칙](계산기_품질강화_에이전트_규칙.md)

## 상태 정의

| 상태 | 의미 |
|---|---|
| BLOCKED | 선행 조건 미충족 |
| READY | 실행 조건 충족 (승인 필요 항목은 승인 후 실행) |
| IN_PROGRESS | 작업 중 |
| VERIFY | 완료 여부 검증 중 (증거는 기록됐고 확인 대기) |
| PASS | 완료 기준과 증거 확인 완료 |
| HOLD | 실패·불확실성·승인 필요로 중단 |

- **PASS는 에이전트의 자기 선언만으로 부여할 수 없다.** 실제 검증 증거(실행 명령과 출력, 파일 경로·해시, 사람의 확인)가 기록되어야 한다. 증거가 없으면 HOLD 또는 미완료 상태를 유지한다.
- 정적 조사(코드 읽기)로 얻은 근거는 "정적 증거"로 표시하며, 런타임 검증을 대신하지 않는다.
- 상태를 바꿀 때는 아래 [변경 이력](#변경-이력)에 날짜·Todo·이전→이후 상태·근거를 한 줄로 남긴다.

## 요약표

| ID | 단계 | 작업명 | 상태 | 선행 | 승인 필요 |
|---|---|---|---|---|---|
| CQ-01 | P0 | 기준선·보호 대상 확인 | PASS | — | — |
| CQ-02 | P0 | Production JS ↔ 독립 GT 비교 테스트 계획·범위 확정 | PASS (제한된 CQ-02 parity/evidence scope — Loan GT1–GT5 관찰 전용, 전체 품질 PASS 아님) | CQ-01 | 승인됨 (CALCMATE-CQ23-DECISION-01, 2026-10-21) |
| CQ-03 | P0 | Factory 비교 유틸리티·GT 재사용성 확인 | PASS (제한 범위 — 조사·판정 완료, `QualityGateRunner` = DEFER, 구현·운영 준비 PASS 아님) | CQ-01 | 승인됨 (CQ23-NEXT-STEP-32 결정 1, 2026-10-21) |
| CQ-04 | P0 | 실제 불일치·테스트 부족·판정 불가 식별 | PASS (제한 범위 — D3=B 완료 기준, CQ-02·CQ-03 제한 PASS, HEAD `1915c51` 격리 회귀 262 PASS. 계산 정확성·GT 독립성 PASS 아님) | CQ-02, CQ-03 | 승인됨 (CQ23-NEXT-STEP-34, 2026-10-21) |
| CQ-05 | P0 | SKIPPED·빈 테스트 세트의 PASS 처리 경로 | PASS (제한 범위 — 2026-12-14 확장: 계산기별 재빌드 QA·날짜형/Tier2-B 실제 검사 포함, Step 8 인라인 요율 제외) | CQ-01 | 예 (차단 정책) |
| CQ-06 | P0 | YAML 파싱 실패의 법률·HOLD 게이트 우회 | PASS (제한 범위 — 원본 저장소 32 passed, 예외 전파·RegistryTypeError·이중 가드·캐시 오염 없음·운영 레지스트리 10개 무변경; 커밋 fc14da4·push·CI success) | CQ-01 | 예 (적용 범위) |
| CQ-07 | P1 | 실제 엔진 비교 결과를 Build QA에 연결 | PASS (제한 범위 — 2026-12-17: ADVISORY 구현 검증 완료. engine_parity_advisory + pre_build_qa step7/8/10 테스트 101 passed (원본 저장소). GT 독립성·tolerance 0.0 임시값은 미해결 위험으로 유지) | CQ-04 | 예 |
| CQ-08 | P1 | 신규 계산기 필수 명세·테스트 정책 | PASS (제한 범위 — 2026-12-17: 정책 문서 승인 + validate_calculator_cq08() 구현, save_app Mode B Hard Gate 연결; Mode A는 CQ-19에서 다룸) | CQ-04, CQ-05 | 예 |
| CQ-09 | P1 | 필수 검증 실패·누락 시 차단 정책 | PASS (제한 범위 — 2026-12-17: 기존 게이트 차단 증명 테스트 4건 추가 (tests/test_cq09_block_policy.py). build/deploy/promote 경로에서 formula·HTML·QA·HOLD·legal·checklist·content gate 차단 확인) | CQ-05, CQ-06, CQ-07, CQ-08 | 예 |
| CQ-10 | P1 | Loan GT 미해결 사례(GT6/GT7/GT8) 독립 검증 | PASS (제한 범위 — 2026-12-18: GT6/GT7/GT8 독립 Decimal 검증 TP-B CONSISTENT; independent_loan.py TP-B→TP-B 조정; 회귀 테스트 test_cq10_tp_reconciliation.py 2 passed + test_loan_ground_truth_v2.py 24 passed. GT 파일 미수정) | CQ-04 | 승인됨 (2026-12-18) |
| CQ-11 | P1 | 콘텐츠 예제 ↔ Production Engine 결과 비교 | PASS (제한 범위 — 2026-12-17: detector result-only + decimal extraction + 0.5% 허용오차; verified_examples 없으면 skip; writer 저장 경로 blocking gate 배선; tests/test_cq11_content_parity.py 7 passed + test_cq11_writer_blocking.py 2 passed + test_step28_26_db_save_gate.py 14 passed. 한계: 숫자 집합 교집합 기반 휴리스틱, NLP 미사용, ARCH-S1(example_builder→Node) 미적용) | CQ-04 | 예 |
| CQ-12 | P1 | 반올림 및 허용오차 계약 (Python·JavaScript 반올림 정책·회귀 위험) | PASS (제한 범위 — 2026-12-14 사용자 확정. Loan GT 허용오차 재산정 완료(v2.1.0); D74 배치 결정 완료(결과 notice)) | CQ-04 | 승인됨 (2026-12-14) |
| CQ-13 | P2 | 법령·요율 적용일과 버전 관리 | PASS (2026-12-18: effective_from/effective_to/version added; expiry helpers + pre-build QA blocking; tests/test_cq13_legal_master_expiry.py 10 passed) | CQ-09 | 승인됨 (2026-12-18) |
| CQ-14 | P2 | 변경 감지와 영향 계산기 식별 | PASS (2026-12-18: find_impacted + detect_legal_changes + impacted_by_legal_change; 3 tests passed) | CQ-13 | 예 |
| CQ-15 | P2 | 변경 계산기 회귀 테스트·새 버전 후보 | PASS (2026-12-18: run_regression_for_impacted; 3 tests passed) | CQ-07, CQ-14 | 예 |
| CQ-16 | P2 | 사람 검토·승인 큐 | PASS (2026-12-18: API·UI 구현, 백엔드 8 + 프론트 5 passed, 프리뷰 승인/거부 흐름 확인; 커밋 2a951f8) | CQ-09 | 승인됨 (2026-12-18) |
| CQ-17 | P2 | 위험도 기반 기존 계산기 순차 개선 | IN_PROGRESS (2026-12-18: 상위 10개 READ_ONLY 사전조사·재평가 완료, 최종 목록 승인 대기; tests 8 passed) | CQ-04, CQ-09 | 승인됨 (2026-12-18) |
| CQ-18 | P1 | Contract의 Spec 확장 (classification·semantics·validation·evidence 참조) | BLOCKED | CQ-08 | 예 |
| CQ-19 | P1 | Reference 독립성 기준 + `computeResult` 결과 계약 어댑터 | BLOCKED | CQ-04, CQ-22 | 예 |
| CQ-20 | P2 | Engine-Driven Content (예제·FAQ 수치 = 엔진 결과) | BLOCKED | CQ-07, CQ-11 | 예 |
| CQ-21 | P2 | Release Manifest 기록 + 배포 경로 단일화 | BLOCKED | CQ-09 | 예 |
| CQ-22 | P0 | 테스트 실행 경로 확보 (CQ-04 격리 러너 colorama/ctypes 또는 Node 전용 하네스) | PASS — LIMITED SCOPE (Node 권한 검증 범위 한정 — 전체 원본·운영 경로 접근 차단·OS 격리 UNVERIFIED, Docker STEP 6–21 DEFER) | CQ-01 | 승인됨 (CALCMATE-CQ22-LIMITED-PASS-PROMOTION-01, 2026-10-24) |
| CQ-23 | P0 | Factory MVP 차용 기준 (dirty 파일 처리, 부품별 REUSE/ADAPT/DEFER) | PASS (제한 범위 — 2026-12-17: Engine Protocol REUSE, Quality Gate Framework REUSE, MortgageMath Adapter ADAPT(보류, CQ-12 선행). 근거: CQ-23_FACTORY_MVP_COMPONENT_DECISION.md) | — | 예 |

다음 작업 (2026-10-12 갱신; 2026-10-25 주석: CQ-02·CQ-03·CQ-04·CQ-22는 이후 제한 범위 PASS로 확정되어 위 "사람 확인" 대기는 해소됨 — 상태는 위 표 행이 기준이며 CQ-07 BLOCKED는 변경 없음): **CQ-02·CQ-03·CQ-04·CQ-22 사람 확인(VERIFY → PASS 여부)** — CQ-02는 격리 재검증 계획만 준비됨(재실행 미승인). 그다음 부동산 중개보수 관통 사례(로드맵 9.4, 정책 결정 3건 대기), CQ-05·CQ-06. CQ-07·10·11·12·19는 CQ-04 PASS 전까지 BLOCKED. 이 표의 "BLOCKED (조사 대기/설계 대기)"는 선행 조건 미충족 상태를 뜻하며 별도 상태값이 아니다.

**배포 동결 (2026-10-12~):** 품질강화 기간 동안 계산기 공개·덮어쓰기 경로를 동결했다 — 서버 플래그(`data/workspace/DEPLOY_FREEZE`, P1 Deploy·P2 전체 재빌드·P7 calc_webapp 차단)와 CI 가드(`scripts/deploy_freeze_guard.py`, 기준선 `cec8f727` `_site` 계산기 파일 43개), 블로그 배포 Task 정지. 기준 커밋 `f5ae296`, 상세는 [공개안전_배포동결_기록_2026-10-12.md](공개안전_배포동결_기록_2026-10-12.md). 품질강화 완료는 배포 재개 승인이 아니다(해제는 별도 승인).

CQ-18~CQ-23은 2026-10-11 로드맵 9절(Factory 최종 아키텍처 정렬 보강)에 따라 등록했다. 첫 관통 사례는 부동산 중개보수(로드맵 9.4)이며, 실행은 CQ-22 결정 후 진행한다.

---

## P0 — 실제 계산 정확성과 검증 누락

### CQ-01 기준선·보호 대상 확인
- **목적:** 이후 모든 작업의 비교 기준과 보호 대상을 고정한다.
- **상태:** PASS (2026-10-10T06:40:05Z 재측정 결과가 기록과 전부 일치 — 사용자 지시 CALCMATE-CALCULATOR-QUALITY-CQ01-CQ03-01의 판정 조건 충족)
- **선행 Todo:** 없음
- **승인 필요:** 없음 (판정 조건은 위 지시에서 위임)
- **허용 범위:** 읽기 전용 Git 상태 조회, 해시 계산, health 조회
- **완료 기준:** ① 브랜치·HEAD·origin/master 기록 ② staged/modified/untracked 수와 untracked digest 기록 ③ dirty 파일 경로·해시 기록 ④ 보호 정책 목록화
- **검증 방법:** `git rev-parse HEAD origin/master`, `git diff --cached --name-only | wc -l`, `git diff --name-only`, `git status --porcelain | grep -c '^??'`, `git status --porcelain | grep '^??' | md5sum`, `sha256sum <dirty 파일>`
- **검증 결과와 증거 (2026-10-10T06:07:12Z, 문서 작성 전):**
  - master / HEAD `46517e8eeff8ab44c728d7f10df6ebc7e4bcf4a6` / origin/master `f47f8356dfe2a482673a29de076ef7348e1283f4` (origin 대비 로컬 4커밋 ahead, 원격 전용 0)
  - staged 0 / modified 4 / untracked 304 (`git status --porcelain` 기준. 디렉터리를 펼친 `ls-files --others` 기준은 325)
  - untracked digest `3de27bed41e379146bc0126a55ffd77b`
  - dirty 파일 sha256 앞 16자리: `data/workspace/_site/bmi-calculator/index.html` 68a982daa8b75121, `modules/factory/engine/__init__.py` 993fe157998e1089, `modules/factory/release/__init__.py` cf2ff5c99bda11f3, `modules/factory/semantics/__init__.py` 27f7d4d99960586d
  - 보호 정책: Evidence Phase 1 HOLD, Loan 공개 의도 UNRESOLVED, 로컬 4커밋 push 금지, dirty·untracked 보존
  - 문서 생성 후 기준선 (2026-10-10T06:10:55Z): HEAD·origin/master·staged·modified·dirty 해시 동일. untracked 305 (+1 = `docs/calculator_factory/`), 신규 항목을 제외하면 digest `3de27bed…`로 이전과 동일. **이후 작업 기준 untracked digest `66bc5272b3ea26781bc6c5b232786d3d`.** 루트 `CLAUDE.md`(untracked)에 참조 섹션이 추가되어 내용 해시가 `4543809a…` → `3828166a…`로 바뀜(untracked 목록 digest에는 영향 없음).
  - **재측정 (2026-10-10T06:40:05Z, CQ01-CQ03-01):** master / HEAD `46517e8…` / origin/master `f47f835…` / ahead 4·behind 0 / staged 0 / modified 4 / untracked 305 / digest `66bc5272b3ea26781bc6c5b232786d3d` / `docs/calculator_factory/` 제외 digest `3de27bed41e379146bc0126a55ffd77b` (제외 방식: `git status --porcelain | grep '^??' | grep -v '^?? docs/calculator_factory/$' | md5sum`) / dirty 4개 해시 동일.
  - Git 추적 상태: `.kilo/kilo.jsonc`(sha256 `b8a6c7354da46a3f`), `CLAUDE.md`(`3828166ac3062e65`), 품질강화 문서 3개 모두 **untracked** (`.kilo/`, `CLAUDE.md`, `docs/calculator_factory/`가 각각 untracked 항목 1개). 무시(ignored) 대상 아님.
  - **재측정 (2026-10-11T11:17:37Z, CALCMATE-QUALITY-CQ04-STATIC-EVIDENCE-AND-DOC-CORRECTION-01) — 위 PASS 판정(06:40:05Z 측정)은 그대로 두고 별도 기록:** master / HEAD `46517e8eeff8ab44c728d7f10df6ebc7e4bcf4a6` / origin/master `f47f8356dfe2a482673a29de076ef7348e1283f4` / ahead 4·behind 0 / staged 0 / modified 15 / untracked 305 → **312** / digest `ca53c0a679d7b56c4497383ded5e2dec` (같은 명령 `git status --porcelain | grep '^??' | md5sum`).
    - 기존 dirty 4개 해시 **유지**(앞 16자리 재확인: 68a982daa8b75121, 993fe157998e1089, cf2ff5c99bda11f3, 27f7d4d99960586d).
    - 추가 modified 11개(앞 16자리, 직접 측정). 출처는 이 세션의 작업 기록으로 확인된 것만 적는다: `docs/registry/labor_af.yaml` a4da03fc100f167b (R10 승인된 Registry 수정), `modules/review_center.py` 4a2cdd684a21bbcc (검증 근거 문구 정정 작업, 2026-10-10T23:44~23:57Z 편집 기록), `adapters/db/dual_adapter.py` 19b486510b5d5b13·`adapters/db/factory.py` 81ba81999c87064e·`adapters/db/sqlite_adapter.py` 6174fe0965d5bde2·`adapters/db/sqlite_first_adapter.py` fd70ba6d19fa891a (R27 adapter safety), `tests/test_topic_generation_request.py` d72271a3fcc8643c (R30), `tests/conftest.py` 99c9ce0d8137ecb8·`tests/test_pending_sync_retry.py` ffd2b4cff1329ade·`tests/test_pending_sync_retry_isolated_e2e.py` 655fbd0a66afc025·`tests/test_test_isolation_guard.py` 917e6703af4a5b4c (R34·R42 등 테스트 격리 작업 — 파일별 작업 ID는 세부 기록 미대조).
    - untracked 순증 7개(모두 현재 `??` 확인): `tests/test_js_engine_expected_parity.py`(CQ-02), `tests/test_calculator_storage_adapter.py`(R27), `scripts/test_integrity_snapshot.py`, `docs/testing/`, `tests/test_integrity_snapshot_tool.py`, `conftest.py`(루트), `scripts/run_external_integrity_tests.py`(외부 무결성 도구·테스트·runbook·가드, R44~R49). `tests/test_blog_faq_fallback_code_expr.py`는 기존 untracked 파일을 수정한 것(R31)이라 순증에 포함하지 않음. 305 + 7 = 312.
    - **이후 작업 기준:** modified 15 / untracked 312 / digest `ca53c0a679d7b56c4497383ded5e2dec` / 위 15개 dirty 해시. 이 문서(TODO) 자체는 untracked 디렉터리 안에 있어 digest에 영향 없음.
- **변경 파일:** 없음
- **미해결 위험:** 기준 파일들이 untracked라 Git으로 이력·복구 불가(커밋 여부는 사용자 결정)
- **다음 작업 ID:** CQ-02, CQ-03

### CQ-02 Production JS ↔ 독립 GT 비교 테스트 계획·범위 확정
- **목적:** 사용자가 실제로 받는 `script.js`(`window.computeResult`) 결과를 독립 기대값과 비교하는 보고 전용 테스트의 범위를 확정한다.
- **상태:** PASS — 제한된 CQ-02 parity/evidence scope (2026-10-21, 사용자 승인 CALCMATE-CQ23-DECISION-01 선택지 A. 근거 CQ23-NEXT-STEP-23·25·26. 2026-10-19 Notion HOLD 결정 CALCMATE-CQ05-CQ02-HOLD-DECISION-01을 이 승인으로 해제)
  - **범위:** 비교 테스트 범위·재현성 확정 + BMI 5건·부동산 중개보수 5건 기대값의 공식 출처 독립 재산출(10/10 일치)
  - **한계:** 전체 계산기 품질 PASS 아님. Loan GT1–GT5는 **관찰 전용** — CQ-02 공식 PASS/FAIL 집계와 기대값 정확성 입증에 쓰지 않으며, 독립성·숫자 정확성은 PASS가 아님(CQ-10·CQ-19에서 계속 추적). Loan GT6–GT8 HOLD/UNRESOLVED 유지, IRP v2 제외 유지, 부동산 Contract `formula` 충돌은 CQ-18·로드맵 9.4에서 계속 추적
  - (이전 상태: VERIFY — 테스트 작성·실행 완료 보고, 사용자 검토 대기)
- **선행 Todo:** CQ-01
- **승인 필요:** 승인됨 — CALCMATE-CALCULATOR-QUALITY-CQ02-JS-PARITY-TEST-01 (신규 테스트 파일 1개 작성과 해당 파일만 pytest 실행)
- **허용 범위 (승인 시):** 신규 `tests/test_js_engine_expected_parity.py` 1개 작성, 해당 테스트와 기존 테스트 실행. 운영 코드·Registry·DB·배포 설정 변경 금지. 커밋 금지.
- **초안 범위 (정적 조사 근거):**
  - Contract 기대값: bmi-calculator 5건, real-estate-brokerage-fee 5건, irp-tax-credit-v2 3건 (`docs/contract_schema/instances/*.yaml`)
  - Factory GT: loan-repayment-calculator v1.0.0 8건 중 6건 판정, GT7/GT8은 QUARANTINED로 기록만
  - 실행 방식: `modules/app_generator.generate_calculator()` 생성물을 `review_center._js_smoke_test`와 같은 DOM 스텁으로 Node 실행
  - 비교: `modules.factory.parity.compare_values`. tolerance는 Contract·GT에 명시된 값만 사용하고, 없으면 정확 일치
- **CQ-03 조사로 갱신된 범위 (2026-10-10):** 사례별 연결 가능성은 CQ-03의 "D. 사례 연결표" 참고. 요약: BMI 5건·부동산 5건은 기존 `_site` 스냅샷 `script.js`로 실행 가능, IRP 3건은 스냅샷 없음(DB 기반 생성 필요, 미확인), Loan 8건 중 GT6·GT7·GT8은 기대값 산술 불일치로 판정 제외 후보.
- **승인 전 필요한 결정 (CQ-03 결과):**
  1. **JS 출처:** (a) `data/workspace/_site/<slug>/script.js` 스냅샷(현재 빌드·배포 대상, DB 불필요) / (b) `app_generator.generate_js(calc)` 재생성(다음 빌드 결과, DB 읽기 필요) / 둘 다
  2. **Loan tolerance 해석:** GT에는 `tolerance`와 필드별 `tolerance_interest`·`tolerance_total_payment`가 있으나 `run_parity_test`는 `tolerance`만 사용. 어느 값을 쓸지 결정 필요(결정 전에는 두 방식 결과를 모두 기록만)
  3. **판정 제외 목록:** GT7·GT8(기존 QUARANTINED) + GT6(이번 조사에서 월 상환액 불일치 발견) 처리 방식
- **승인된 결정 (Notion「🧪 계산기 품질강화」2026-10-10 CQ-02 승인 범위):** ① JS 대상은 추적된 `_site` 스냅샷만 ② Loan은 단일·필드별 tolerance를 모두 기록하되 공식 판정에 쓰지 않음 ③ GT6·GT7·GT8은 결과만 기록하고 집계 제외 ④ IRP v2 제외
- **완료 기준:** 대상·기대값 출처·tolerance 출처·제외 케이스·실행 환경(Node v24.17.0 확인됨)이 문서로 확정되고 사용자 승인을 받음
- **검증 방법:** 사용자 승인 기록, 테스트 실행 명령과 출력
- **검증 결과와 증거 (에이전트 완료 보고 기준 — CQ02-JS-PARITY-TEST-01, 2026-10-10T06:51Z~06:54Z. 이 TODO 갱신 작업에서 독립 재실행은 하지 않음):**
  - 테스트 파일: `tests/test_js_engine_expected_parity.py` (sha256 `efc55fa47d774cd5…`)
  - 명령: `env -u LOCAL_MODE .venv/Scripts/python.exe -m pytest tests/test_js_engine_expected_parity.py -s -q -p no:cacheprovider` (해당 파일만, 전체 pytest 미실행)
  - 최종 결과: **4 passed**. 첫 실행은 테스트 파일의 보고 출력 인코딩 오류(cp949)로 2 failed → 같은 파일에서 출력만 ASCII 이스케이프로 수정 후 재실행
  - 대상 JS: `data/workspace/_site/{bmi-calculator,real-estate-brokerage-fee,loan-repayment-calculator}/script.js` (스냅샷 해시 작업 전후 동일 보고)
  - **BMI:** Contract 5/5가 배포 JS 결과와 정확 일치(tolerance 미정의 → 0)
  - **부동산 중개보수:** Contract 5/5가 배포 JS 결과와 정확 일치. Contract `formula`와 실제 JS가 다른 문제(CQ-03 D)는 그대로 남음
  - **Loan GT1~GT5:** 월 상환액은 두 tolerance 방식 모두 일치(차이 ≤ 0.5). 총 상환액·총이자는 단일 `tolerance` 기준 6건 불일치(GT2 3.6, GT3 29.7, GT5 234.2), 필드별 tolerance 기준 15/15 일치 → **허용오차 정책 미확정 문제**(CQ-04·CQ-12). 공식 판정 없음
  - **Loan GT6~GT8:** 관찰 결과만 기록, PASS/FAIL 집계 제외(GT6 월 상환액 차이 140.1, GT7 총 상환액 약 100배, GT8 월 상환액 차이 2,855.9·총 상환액 약 1000배). JS 출력은 CQ-03 독립 산술 검산값과 일치
  - **IRP v2:** `_site` 스냅샷 미확보로 검증 범위에서 제외(UNRESOLVED). 스냅샷이 생기면 테스트가 실패해 범위 재검토를 요구
  - **검증하지 않은 것:** UI 표시 형식(`toLocaleString`, `comma()`)과 실제 DOM 동작 — DOM 스텁으로 `computeResult` 반환값만 확인
  - 실행·출력 문제(예외, null, NaN/Infinity, 필드 누락, 파싱 오류): 0건 보고
- **증거 보강 (2026-10-21, CALCMATE-CQ23-NEXT-STEP-23·25·26):**
  - 독립 재실행(NEXT-STEP-23): 같은 테스트 파일(sha256 `efc55fa47d774cd5`)을 `env -u CALCMATE_DASHBOARD_LOCAL_MODE`, `-p no:cacheprovider`, 저장소 밖 `--basetemp`로 1회 실행 → **4 passed, exit 0**. 사례별 결과가 위 기록과 동일, 실행 전후 보호 해시·git status(520) 동일
  - Git 이력(NEXT-STEP-25): BMI test_cases는 `2e65e2ae`(2026-08-29), 부동산 test_cases는 `252c77c1`(2026-08-26)에서 최초 추가 후 변경 없음(부동산 Contract working tree 변경은 test_cases 외 필드만). 이력만으로는 원출처 미입증
  - 기대값 출처 — BMI 5건: CDC "Calculating BMI"(https://www.cdc.gov/growth-chart-training/hcp/using-bmi/calculating-bmi.html, 2024-06-18) 산식 `kg / m²`로 운영 코드 없이 Decimal 수기 재산출 → 5/5 일치(22.49, 19.53, 30.86, 13.33, 37.5). 소수 2자리는 공식 출처가 아닌 제품 표시 규격(Registry `labor_af.yaml` review_checklist `round(…, 2)`)이며, 5건 모두 HALF_UP·HALF_EVEN·절사 결과가 같아 반올림 모드 영향 없음
  - 기대값 출처 — 부동산 5건: 공인중개사법 시행규칙 제20조①·[별표 1] 주택 중개보수 상한요율(2021.10.19 신설, 국토교통부령 제1611호 2026.8.28 시행본, law.go.kr 확인)로 독립 재산출 → 5/5 일치(매매 3천만 0.6%=180,000 / 매매 5천만 0.5%=250,000 / 매매 3억 0.4%=1,200,000 / 임대차 3천만 0.5%=150,000 / 임대차 2억 0.3%=600,000, 한도액 미도달). 별표 1에 원 단위 반올림 규정 없음(5건 모두 정수). 금액은 법정 **상한**이며 실제 보수는 시·도 조례 범위 내 협의(제20조①)
  - 별도 결함(CQ-02 완료 조건 아님): 부동산 Contract `formula`(`min(deal_amount×0.004, 800000)`)는 별표 1과 다르고 5건 모두 기대값과 불일치 — CQ-03 D 기존 기록과 같음. 로드맵 9.4 순서 5·CQ-18에서 처리. `deal_type` 1=매매·교환, 2=임대차 해석은 생성기 주석(`app_generator.py:689`) 기준 입력 인코딩
  - 판정: CQ-02 완료 기준(대상·기대값 출처·tolerance 출처·제외 케이스·실행 환경 확정 + 범위 승인 ①–④) 전 항목 증거 확보 → **PASS 판정 근거 확보, 사람 확인 후 상태 변경**. 독립 정확성 범위는 BMI·부동산 각 5건에 한정되며, Loan GT 독립성(CQ-10·19)·GT6–8(HOLD)·IRP(제외)는 CQ-02 범위 밖으로 유지
- **변경 파일:** `tests/test_js_engine_expected_parity.py` (신규, untracked)
- **미해결 위험:** Contract 기대값의 출처(LLM 생성 여부) 미기록. Loan GT의 "VERIFIED_CALCULATOR" 출처는 운영 공식의 Python 사본이라 독립성이 약함(CQ-03 B) — 테스트 일치가 독립 정답 확립을 뜻하지 않음. 테스트가 dirty 파일 `modules/factory/engine/__init__.py`를 import 경로로 읽음(`compare_values` 재사용).
- **다음 작업 ID:** CQ-04, CQ-10, CQ-12

### CQ-03 Factory 비교 유틸리티·GT 재사용성 확인
- **목적:** Factory MVP 중 기존 라인에 그대로 쓸 수 있는 부분과 제약을 확정한다.
- **상태:** PASS — 제한 범위 (2026-10-21, 사용자 승인 CQ23-NEXT-STEP-32 결정 1·3. 근거: 아래 정적 조사 + NEXT-STEP-30 현재 소스 재확인)
  - **판정 유지:** `compare_values` = REUSE(숫자 출력 전용, tolerance 명시 필수, bool·문자열 기대값 금지) / GT loader·validator = REUSE(격리 목록 명시, 출처 독립성 별도 표시) / `run_parity_test`·`ParityReport` = 직접 사용 안 함 / `_js_smoke_test` = 테스트 하네스 패턴만 재사용 / **`QualityGateRunner` = DEFER**
  - **한계:** CQ-03의 조사·판정 완료일 뿐, DEFER 대상의 구현 완료·Quality Gate Framework 완성·운영 준비·전체 품질 PASS가 아님. CQ-23의 Quality Gate Framework REUSE 제안은 미승인 제안으로 유지(결정 3=A)
  - (이전 상태: VERIFY — 정적 조사 완료, 런타임 동작은 미검증, 사용자 검토 대기)
- **선행 Todo:** CQ-01
- **승인 필요:** 아니오 (읽기 전용)
- **허용 범위:** 코드·데이터 읽기, 정적 분석
- **완료 기준:** `compare_values`, GT loader/validator, `QualityGateRunner`의 입출력 계약·실패 처리·운영 import 가능 여부를 REUSE/ENHANCE/DEFER로 기록
- **검증 방법:** 코드 경로·함수 시그니처 인용
- **검증 결과와 증거 (정적 증거, 2026-10-10 감사):** `compare_values`는 절대 오차만 사용(`parity/__init__.py:117-153`). `GroundTruthGate`는 케이스 구조만 검사(`gates/__init__.py:176-199`). Runner는 SKIPPED/NOT_APPLICABLE을 실패로 집계하지 않음(`:519-570`). 운영 코드 import 0건. 상대 오차·모드별 비교의 운영 적합성은 미확인.
- **CQ01-CQ03-01 상세 조사 (2026-10-10T06:40Z~, 정적 증거 + 순수 산술 검산, 프로젝트 코드·테스트 미실행):**
  - **A. `compare_values(ref_val, prod_val, tolerance: float, field_name="") -> ParityComparison`** (`modules/factory/parity/__init__.py:117-153`)
    - 반환: `ParityComparison(field_name, reference_value, production_value, tolerance, passed, difference, relative_diff)` (`:29-50`)
    - None: 둘 다 None이면 PASS, 한쪽만 None이면 FAIL (`:125-128`)
    - bool: 어느 한쪽이 bool이면 `bool(a)==bool(b)` — 예: 기대 `True`와 실제 `0.5`도 PASS (`:131-133`) → 숫자 출력에 bool 기대값을 쓰면 안 됨
    - 문자열: 어느 한쪽이 str이면 `str(a)==str(b)` — `"1,000"`과 `1000`은 FAIL (`:136-138`)
    - 숫자: `abs(ref-prod) <= tolerance` (절대 오차만). `relative_diff`는 계산만 하고 판정에 쓰지 않음 (`:141-148`)
    - NaN/Infinity: 차이가 NaN이 되어 FAIL. 다만 JS `JSON.stringify`는 NaN·Infinity를 `null`로 바꾸므로 Node 출력은 None으로 들어옴 → 기대값이 있으면 FAIL
    - 비교 불가 타입·`tolerance=None`: `TypeError`를 잡아 `ref == prod` 정확 일치로 대체 (`:150-153`) — 허용 오차 누락이 조용히 정확 일치가 됨
    - 반올림: 없음. tolerance 음수 검증 없음
    - **Contract의 tolerance 경로: 없음.** Contract 4개 모두 `tolerance`·`rounding` 필드가 없음(`docs/contract_schema/instances/*.yaml` 키 목록 확인)
  - **A'. `run_parity_test`** (`:156-268`): `case.tolerance > 0`이 아니면 `default_tolerance=1e-9` 사용(0이 "정확 일치"가 아님, `:194`). **필드별 `tolerance_interest`·`tolerance_total_payment`는 사용하지 않음.** 비교 대상 필드는 Reference·Production 출력 키의 합집합이라 **기대값에만 있는 필드는 비교되지 않음**(`:222-238`). 엔진 프로토콜(`CalculationEngine`)이 필요해 Node JS 출력에 바로 쓰기 어려움. `ParityReport.overall_status()`는 케이스 0건이면 PASS(`:93-98`). 이 모듈 import 시 dirty 파일 `modules/factory/engine/__init__.py`가 함께 로드됨.
  - **B. Ground Truth**
    - 모델: `GroundTruthCase`/`GroundTruthSuite` (`modules/factory/ground_truth/__init__.py:27-146`). 필드: id, case_id, calculator_id, tier, inputs, expected_outputs, source, source_reference, evidence_ref, tolerance(기본 1e-9), tolerance_interest, tolerance_total_payment, effective_date/from/to, semantic_class, notes
    - 진입점: `loader.load_suite(calculator_id, version)`·`load_latest` (`loader.py:100,126`), `validator.validate_suite_file`·`validate_all` (`validator.py:102,145`), `repository.PersistenceGroundTruthRegistry` (`repository.py:25`). `__init__.py`의 `get_ground_truth_registry`는 하단 import(`repository`)로 덮어써짐(`:186` vs 하단 export)
    - `validate_ground_truth_case`(`:193-215`): 필수 inputs·expected_outputs·tolerance≥0 확인, 소수 15자리 초과 값을 "AI 생성 의심"으로 표시. 산술 일관성 검사는 없음
    - Loan `v1.0.0.json`: suite `gt-loan-repayment-v1`, status `DRAFT`. JSON의 `case_id`는 UUID이고 GT1~GT8 라벨은 `migrate_loan.py`에만 있음(파일 순서로 대응)
    - **격리 표시는 데이터·코드 어디에도 없음.** GT7·GT8 QUARANTINED는 Notion 설계 기록에만 있으므로 테스트에서 UUID 명시 목록으로 제외해야 함
    - **출처 독립성 약함:** GT1~3·5~8의 source `VERIFIED_CALCULATOR`가 가리키는 `tests/test_loan_calculator.py::test_compute_result_*`는 운영 JS와 같은 공식을 Python으로 다시 쓴 함수다(`:60-84`). 그 테스트가 실제로 단언하는 값은 Case1 3개 필드(±1), Case2 월 상환액(±1), Case3 월 상환액(±50), Case4 3개 필드(정확), Case5 월 상환액(±5000)뿐이고, GT6~8에 해당하는 극단값 테스트는 `monthly_payment > 0`만 확인한다(`:163-203`). 나머지 기대값의 출처는 기록되지 않음
    - **순수 산술 검산** (표준 원리금균등 공식, Decimal 60자리, 프로젝트 코드 미사용):

      | GT | 입력 | 월 상환액 차이(공식−기대) | 총 상환액 차이 | 기대 총액−원금 = 기대 총이자 | 판단 |
      |---|---|---|---|---|---|
      | GT1 | 1억·5%·30년 | −0.38 | +0.3 | 일치 | tol 1 이내 |
      | GT2 | 1천만·6%·1년 | +0.30 | +3.6 | 일치 | 총액은 tol 1 초과, tol_total 50 이내 |
      | GT3 | 5천만·15%·5년 | −0.50 | −29.7 | 일치 | 총액은 tol 1 초과, tol_total 100 이내 |
      | GT4 | 1200만·0%·1년 | 0 | 0 | 일치 | 정확 |
      | GT5 | 3억·4.5%·40년 | −0.49 | −234.2 | 일치 | 총액은 tol 1 초과, tol_total 500 이내 |
      | **GT6** | 1조·5%·30년 | **+140.12** | +50,443.7 | 일치 | **월 상환액이 tol 10 초과 — 기대값 의심(신규 발견)** |
      | **GT7** | 1억·1000%·30년 | +0.33 | **−2,970,000,000,000** | **불일치** | 총액이 약 100배 — 기존 QUARANTINED |
      | **GT8** | 1억·5%·100년 | **+2,855.91** | **−499,496,972,512** | **불일치** | 월 상환액도 틀리고 총액은 약 1000배 — 기존 QUARANTINED |

      총 상환액 기대값 관례도 섞여 있음: GT1은 반올림 전 월 상환액×회차, GT2·3·5·6은 반올림한 월 상환액×회차. 반올림 계약 필요(CQ-12)
  - **C. `review_center._js_smoke_test(js_content, ins, date_fields) -> (passed: bool|None, detail: str)`** (`modules/review_center.py:542-626`)
    - 호출 위치: `pre_build_qa` Step 7 한 곳(`:851`)
    - 실행: DOM 스텁 + 전체 번들을 임시 `.js` 파일로 써서 `node`로 실행, `window.computeResult(dummy)` 결과를 `JSON.stringify`로 stdout 출력(`:562-606`)
    - 입력: 스키마 기본값 또는 1000/날짜 더미만 사용. 임의 입력을 받는 인자가 없음
    - 결과: 파싱된 값을 `detail` 문자열에 앞 150자만 넣고 구조화된 값은 반환하지 않음 → **기대값 비교에 직접 재사용 불가.** 실행 성공만 판정(`:544` "반환값의 정확성은 검증하지 않음")
    - 실패 처리: returncode≠0 → False / stdout JSON 파싱 실패 → False / timeout 10초 → False / Node 없음(`FileNotFoundError`) → **None(=skip, Build에서 통과로 취급)**
    - DOM 스텁 한계: `getElementById`가 null 반환, 이벤트·렌더링 미실행 → UI 표시값(`toLocaleString`, `comma()`)은 검증 못 함. `computeResult` 반환값만 검증 가능
    - 중복: 같은 하네스가 `tests/test_round_precision.py:187`, `tests/test_nan_infinity_guard.py:204`, `tests/test_step28_164_bmi_detail.py:44`, `tests/test_step28_168_bmi_finite_guard.py:95`에 따로 있음. 테스트 쪽은 `generate_js(calc)`를 DB에서 읽은 계산기로 재생성하며(`test_nan_infinity_guard.py:192-201`) 구조화된 dict를 반환 → **재사용 후보는 테스트 쪽 패턴**
    - 실행 환경: Node v24.17.0 설치 확인
  - **D. 사례 연결표**

    | 계산기 | 사례 | 입력 | 독립 기대값 | 실제 JS 결과 연결 | 상태 |
    |---|---|---|---|---|---|
    | BMI | 5 | Contract `test_cases[].input` | Contract `expected.bmi`(소수 2자리), 출처 미기록 | `_site/bmi-calculator/script.js`(tracked, 깨끗) 또는 `generate_js` | 연결 가능. tolerance 미정의 → 정확 일치 |
    | 부동산 중개보수 | 5 | Contract | Contract `expected.brokerage_fee`, 출처 미기록 | `_site/real-estate-brokerage-fee/script.js`(구간·상한 분기, `app_generator.py:654`) | 연결 가능. 출력 `Math.round` 정수. `applied_rate_pct` 기대값 없음 |
    | IRP 세액공제 v2 | 3 | Contract | Contract 기대값, 출처 미기록 | **`_site` 스냅샷 없음.** `app_generator.py:1150` 분기를 `generate_js`로 만들려면 DB 레코드 필요(존재 미확인). Registry(`docs/registry/tax_af.yaml`)·Contract 모두 untracked | **미해결** |
    | Loan | 8 | GT `inputs` | GT `expected_outputs`(독립성 약함, 위 B) | `_site/loan-repayment-calculator/script.js`(반올림 없는 float 출력) | GT1~5 연결 가능, GT6~8 판정 제외 후보 |

    추가 관찰: 부동산 Contract의 `formula`(`min(deal_amount*0.004, 800000)`, `deal_type` 미사용)는 자기 test_cases **5건 모두**와 맞지 않음(수기 산술 — 2026-10-11 정정, 아래 표). 실제 JS는 별도 구간 분기라 test_cases와 맞을 것으로 보이나 미실행. 이 계산기는 `CODE_BASED_SLUGS`에 없어 Build QA Step 6은 DB formula로 검사함 → QA 검사 대상과 실제 계산이 다름

    **정정 (2026-10-11, CALCMATE-QUALITY-CQ04-STATIC-EVIDENCE-AND-DOC-CORRECTION-01):** 기존 "5건 중 4건"은 오기. 현재 `docs/contract_schema/instances/real-estate-brokerage-fee.yaml`(sha256 앞 16자리 2845b82b82c29286)의 formula와 test_cases를 직접 읽어 다시 산술함:

    | 사례 (deal_type, deal_amount) | 단순 formula `min(금액×0.004, 800000)` | Contract 기대값 `brokerage_fee` |
    |---|---|---|
    | 매매(1), 30,000,000 | 120,000 | 180,000 |
    | 매매(1), 50,000,000 | 200,000 | 250,000 |
    | 매매(1), 300,000,000 | 800,000 | 1,200,000 |
    | 임대(2), 30,000,000 | 120,000 | 150,000 |
    | 임대(2), 200,000,000 | 800,000 | 600,000 |

    한계: ① Contract 안의 단순 formula와 test_cases 기대값을 비교한 것이다. ② 실제 JS가 법령상 올바른 값을 내는지 검증한 결과가 아니다(법령 원문 대조 미실시). ③ 기대값 출처·독립성은 확인되지 않았다(Contract·JS 분기·`legal_master/realty.yaml`이 같은 커밋 `252c77c`에서 함께 추가됨). ④ CQ-02의 스냅샷 JS 5/5 정확 일치는 과거 실행 기록(2026-10-10T06:54Z, 에이전트 보고)이며 이번에 재실행하지 않았다. ⑤ Contract의 `formula_status: operator_confirmed`(샘플 전부 일치 시 부여되는 값)와 5/5 불일치의 모순은 **원인 미확인**으로 유지한다.
- **REUSE 판정:** `compare_values` = REUSE(제약: 숫자 출력에만 사용, tolerance 명시 필수, bool·문자열 기대값 금지) / GT 데이터·loader = REUSE(제약: 격리 목록을 테스트에 명시, 출처 독립성 별도 표시) / `run_parity_test`·`ParityReport` = 사용 안 함(엔진 프로토콜 필요, 필드별 tolerance 무시, 0건 PASS) / `_js_smoke_test` = 직접 재사용 불가, 테스트 쪽 하네스 패턴 재사용 / `QualityGateRunner` = DEFER
- **현재 소스 재확인 (2026-10-21, CALCMATE-CQ23-NEXT-STEP-30, 읽기 전용):** 위 인용은 working tree에서도 유효 — 줄 번호만 이동. `compare_values` 본문은 HEAD와 동일(`parity/__init__.py:118`, `import math` 추가로 +1). `GroundTruthGate`는 여전히 케이스 구조 검사만(`gates/__init__.py:192-215`). `QualityGateRunner`(`:524-`)는 SKIPPED·NOT_APPLICABLE을 실패로 집계하지 않고 `hold_required`는 CRITICAL FAIL만 반영. `gates/__init__.py`의 미커밋 변경은 EvidenceGate·GATE_REGISTRY(ApprovalGate lazy 등록)뿐. 운영 코드(`api`·`modules` 비-factory·`adapters`·`content`·`main.py`·`dashboard.py`)의 `modules.factory` import 0건 유지
  - 참고(결정 대기): `docs/calculator_factory/CQ-23_FACTORY_MVP_COMPONENT_DECISION.md`(미승인 제안)는 Quality Gate Framework를 REUSE로 제안해 이 Todo의 `QualityGateRunner = DEFER`와 다름. CQ-23 승인 전까지 이 Todo 판정을 유지
- **변경 파일:** 없음
- **미해결 위험:** 절대 오차만 있는 비교가 금액 규모가 다른 계산기에 적합한지 미정(D6 정책). GT6 신규 의심. Loan GT 독립성 약함. IRP 연결 미확인. Contract 기대값 출처 미기록
- **다음 작업 ID:** CQ-02 (결정 3건 후 승인), CQ-10 (GT6~8)

### CQ-04 실제 불일치·테스트 부족·판정 불가 식별
- **목적:** 실제 JS 결과와 기대값의 불일치, 기대값이 없는 계산기, 판정할 수 없는 케이스를 목록화한다.
- **상태:** PASS — 제한 범위 (2026-10-21, 사용자 승인 CQ23-NEXT-STEP-34. 근거: NEXT-STEP-33 원본 증거 대조 — D3=B 완료 기준 ①~⑥ 충족)
  - **범위:** D3=B 완료 기준에 한정 — ① CQ-02 비교 결과(제한 PASS, Loan GT1–GT5 관찰 전용) ② 기대값 없는 계산기 목록 A ③ 판정 불가 목록 B ④ HEAD `1915c51` 격리 회귀 262 PASS(D1=A 제한 증거) ⑤ 기준선 유지 ⑥ 독립성 과제의 CQ-10·CQ-11·CQ-19 이관. 선행 CQ-02·CQ-03 제한 PASS(`QualityGateRunner` = DEFER 유지)
  - **한계:** 262개 통과는 기존 테스트 기대값과의 일치일 뿐 계산 정확성·GT 독립성 증명이 아님(운영 JS를 직접 실행하는 테스트는 262개 중 23개). 전체 계산기 정확성·독립 Ground Truth 검증 완료가 아님. Loan GT1–GT5 독립성(CQ-10·CQ-19), GT6–GT8 HOLD, IRP v2 RETIRED, 부동산 Contract formula 충돌(CQ-18)은 계속 추적
  - **증거 보존:** `C:\Users\연수\CalcMate_evidence\CQ23_CQ02-CQ04_evidence_2026-10-21\` (`cq02_rerun_23/`·`cq04_head_1915c51/` 189개 파일, `SHA256SUMS.txt` 189/189 OK)
  - (이전 상태: BLOCKED — 2026-10-12 범위 확정(D3=B)과 증거 기록 완료, 회귀 검증 미완료로 BLOCKED 유지)
- **범위 결정 (사용자 결정, 2026-10-12):**
  - **D1=A** HEAD 범위 262 PASS를 **제한된 회귀 증거**로만 수용한다(테스트 기대값과의 일치이며 계산 정확성·기대값 독립성 증명이 아님). 개별 nodeid 수준의 v4↔HEAD 동등성은 미확인으로 남긴다.
  - **D2=A** `tests/test_step28_193_car_tax_compute.py`(33개, 어떤 git ref에도 없음)는 HEAD 회귀 범위에서 제외하되 파일·v4 증거는 보존한다(폐기 아님).
  - **D3=B** CQ-04는 확인된 범위와 누락·판정 불가 목록을 남기고 종료한다. 계산기별 독립 기대값 검증은 CQ-10(Loan GT6~8)·CQ-11(콘텐츠 예제)·CQ-19(독립성 기준·결과 계약)로 넘긴다.
  - **IRP v1·v2 RETIRED** (2026-10-12): `test_irp_tax_credit_compute.py`·`test_irp_tax_credit_v2_compute.py`(untracked)는 회귀 범위에서 제외. 실패 원인은 커밋 5cb8800의 Registry 항목 삭제(CONFIRMED).
- **선행 Todo:** CQ-02 (승인), CQ-03
  - **선행 조건 현황 (2026-10-21, CALCMATE-CQ23-NEXT-STEP-30):** CQ-02 = PASS(제한 범위, Loan GT1–GT5 관찰 전용) / CQ-03 = VERIFY(인용 현재 소스 재확인 완료, 사람 확인 대기) / 완료 기준 ④ 회귀 증거 = v5 262 PASS는 HEAD `fae11676` 추출본 기준 — 이후 커밋 `27fdfef`(문서)·`1915c51`(`docs/registry/labor_af.yaml`·`docs/registry_auto.yaml` Loan 항목 변경)은 미포함. 2026-10-12 D1=A 수용과 2026-10-13 "회귀 검증 미완료" BLOCKED 정정이 공존하므로 현재 HEAD 기준 회귀 증거가 필요한지 사람 결정 필요 / CQ-04 자체 사람 확인 미완료
  - **회귀 재검증 준비 (2026-10-21, CQ23-NEXT-STEP-31, 읽기 전용):** v5 원본 증거는 `C:\Users\연수\CalcMate_evidence\CQ-22_isolated_runner_2026-10-12\`에 보존 — `sha256sum -c SHA256SUMS.txt` 18/18 OK, 러너 `run_head_v5.py` sha256 `ce3cbdacb495bcf4…`(기록과 일치). `fae11676`→`1915c51` 차이는 `docs/registry/labor_af.yaml`(Loan `compute_rules` 3줄 삭제)·`docs/registry_auto.yaml`(Loan `field_labels`)·문서 1개뿐이며 v5 대상 테스트 12개 파일은 두 커밋에서 동일. 재실행 계획은 Notion NEXT-STEP-31 기록 — **실행 미승인**
  - **선행 조건 갱신 (2026-10-21, CQ23-NEXT-STEP-32):** CQ-02 = PASS(제한) / CQ-03 = PASS(제한, Runner DEFER) / 완료 기준 ④ = HEAD `1915c51` 격리 회귀 262 PASS(아래 회귀 실행 증거 표, 승인된 1회 실행) → **선행 조건 충족**. 남은 것은 CQ-04 자체 사람 확인뿐이며, 그 전까지 상태는 BLOCKED 표기 유지(전환은 사용자 결정)
- **승인 필요:** 예 (CQ-02 승인 범위로 실행)
- **허용 범위:** CQ-02에서 승인된 테스트 실행
- **완료 기준:** 계산기별 비교표(입력 / 기대 / JS 출력 / 차이 / 판정), 기대값 없는 계산기 목록, 판정 불가 사유 목록. 기존 테스트 회귀 없음. 기준선 유지.
  - **D3=B 적용 후 완료 기준 (2026-10-12):** ① 확인된 범위의 비교 결과(CQ-02: BMI·부동산·Loan) ② 기대값 없는 계산기 목록(A) ③ 판정 불가 사유 목록(B) ④ HEAD 범위 회귀 증거(D1=A, 제한적) ⑤ 기준선 유지 ⑥ 미해결 독립성 과제의 후속 Todo 이관 기록. 전체 계산기 비교표·기대값 독립 출처는 이 Todo의 완료 기준이 아니다(CQ-10·11·19).
- **검증 방법:** pytest 실행 명령과 출력 원문, 실행 전후 기준선 비교
- **검증 결과와 증거:** 부분 결과만 있음 — CQ-02 테스트 보고서의 계산기별 비교표(BMI·부동산·Loan). 아래 완료 기준 미충족 항목 때문에 상태는 BLOCKED 유지(선행 CQ-02·CQ-03이 VERIFY)
  - 미충족: ① 기대값 없는 계산기 목록 미작성(Contract 없는 READY 계산기 3개, legacy 8개) ② 판정 불가 사유 정리 미완료(IRP v2 스냅샷 없음, Loan GT6~GT8) ③ "기존 테스트 회귀 없음" 미확인(기존 테스트 미실행)
  - **정적 목록 (2026-10-11T11:20Z, CALCMATE-QUALITY-CQ04-STATIC-EVIDENCE-AND-DOC-CORRECTION-01, 저장소 파일 읽기 전용 조사 — 테스트·DB 미사용).** 현황 기록일 뿐 READY/HOLD·Gate 판정을 바꾸지 않는다. 위 ①·②의 작성 근거이며, ③(회귀)은 여전히 미충족이므로 상태는 BLOCKED 유지.
    - 근거 상태: CONFIRMED(현재 파일·기존 기록에서 직접 확인) / HISTORICAL(과거 보고에만 있음) / UNVERIFIED(근거 부족) / NOT_APPLICABLE(적용 대상 아님이 확인됨)
    - **A. 기대값이 없는 계산기** — v3 Registry는 `modules/registry_loader.py`가 `docs/registry/*.yaml`을 병합한 결과(15개, 파일 직접 읽음). `docs/registry/tax_af.yaml`은 주석만 있고 항목 0개. Contract는 `docs/contract_schema/instances/`의 4개 파일(bmi-calculator, irp-tax-credit-v2, military-discharge-date, real-estate-brokerage-fee)만 존재.

      | slug | 이름 | Registry 파일 | 구분(source/status) | Contract | 다른 기대값 출처 | 근거 상태 |
      |---|---|---|---|---|---|---|
      | `military-discharge-date` | 군인 전역일 계산기 | `defense_af.yaml` | app_factory / READY | 있음, `test_cases: []`(`not_generated`) | 없음(확인 범위 내) | CONFIRMED (기대값 0건) |
      | `annual-leave-remaining` | 연차 잔여일 계산기 | `labor_af.yaml` | app_factory / READY | **없음** | slug를 언급하는 테스트 파일 있음, 기대값 여부 미조사 | Contract 부재 CONFIRMED / 테스트 기대값 UNVERIFIED |
      | `자동차_취등록세_계산기` | 자동차 취등록세 계산기 | `labor_af.yaml` | app_factory / READY | **없음** | `review_center.py`가 slug 전용 테스트(`tests/test_step28_193_car_tax_compute.py` 등)를 언급, 실행 결과 미연결 | Contract 부재 CONFIRMED / 테스트 기대값 UNVERIFIED |
      | `jeonse-vs-monthly` | 전세 vs 월세 비교 계산기 | `realty_af.yaml` | app_factory / READY | **없음** | 미조사 | Contract 부재 CONFIRMED / 기타 UNVERIFIED |
      | `loan-repayment-calculator` | 대출 상환 계산기 | `labor_af.yaml` | app_factory / READY | **없음** | Factory GT v1.0.0 8건(독립성 약함, GT6~8 UNRESOLVED) | Contract 부재 CONFIRMED / GT 존재 CONFIRMED |
      | `unemployment-benefit` | 실업급여 계산기 | `employment.yaml` | legacy(source·status 필드 없음) | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `육아휴직_급여_계산기` | 육아휴직 급여 계산기 | `employment.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `four-insurances` | 4대보험 계산기 | `insurance.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `weekly-holiday-allowance` | 주휴수당 계산기 | `labor.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `severance-pay` | 퇴직금 계산기 | `labor.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `annual-leave-allowance` | 연차수당 계산기 | `labor.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `연말정산_환급액_계산기` | 연말정산 환급액 계산기 | `tax.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `freelancer-tax-3p3` | 프리랜서 3.3% 원천징수 계산기 | `tax.yaml` | legacy | **없음** | 미조사 | Contract 부재 CONFIRMED |
      | `bmi-calculator`, `real-estate-brokerage-fee` | — | `labor_af.yaml`, `realty_af.yaml` | app_factory / READY | 있음(각 5건) | — | NOT_APPLICABLE(기대값 있음. 출처·독립성은 B-4) |

      집계(현재 파일 기준): app_factory READY 7개 중 Contract 없음 4개(그중 Loan은 Factory GT 있음 → Contract·GT 모두 없는 READY는 3개: annual-leave-remaining, 자동차_취등록세_계산기, jeonse-vs-monthly), Contract는 있으나 기대값 0건 1개(military-discharge-date). legacy 8개 모두 Contract 없음. 기존 기록의 "READY 3개, legacy 8개"는 위 해석(Contract·GT 모두 없음) 기준으로 현재 파일과 일치. slug 전용 pytest의 하드코딩 기대값은 이번에 조사하지 않음(UNVERIFIED).
    - **B. 판정 불가 사례**

      | # | 대상 | 사유 | 근거 상태 |
      |---|---|---|---|
      | B-1 | `irp-tax-credit-v2` (**2026-10-12 RETIRED** — 사용자 결정, 회귀 범위 제외) | `_site/irp-tax-credit-v2/` 스냅샷 없음, v3 Registry 미등록(`tax_af.yaml` 항목 0개). Contract 3건은 존재(`docs/contract_schema/registry.yaml` 인덱스에 포함). DB 레코드 존재 여부 미확인 | 스냅샷·Registry 부재 CONFIRMED / DB UNVERIFIED |
      | B-2 | Loan GT6·GT7·GT8 | 기대값 산술 불일치·출처 미확인으로 UNRESOLVED(CQ-03 B, `CQ-14_Loan_정책결정_기록.md` §3) | CONFIRMED(기록) / JS 관찰값은 HISTORICAL(CQ-02) |
      | B-3 | Loan 총 상환액·총이자 | tolerance(단일 vs 필드별)·반올림(RD-08)·총액 정의(TP-B) 미확정. CQ-14 문서의 후보는 `PROPOSED — AWAITING HUMAN APPROVAL`, 최종 승인 기록 공란 | CONFIRMED |
      | B-4 | BMI·부동산 Contract 기대값 | **갱신 (2026-10-21, CQ23-NEXT-STEP-26·34):** ① 공식 출처 확인 — BMI 5건은 CDC 산식(kg/m²), 부동산 5건은 공인중개사법 시행규칙 제20조①·별표 1(2026.8.28 시행본)로 운영 코드 없이 독립 재산출해 10/10 일치. ② 제품 규격 — BMI 소수 2자리는 공식 출처가 아닌 제품 표시 규격(Registry `round(…, 2)`), 5건은 반올림 모드 영향 없음. ③ 미해결 — Contract에 출처 필드 없음(원 작성 경로·LLM 생성 여부 미기록), 부동산은 기대값·JS 분기·legal_master가 같은 커밋 `252c77c`(원 작성 경로의 독립성은 미입증), 5건 범위 밖 구간·경계는 B-7. (이전: 출처 필드 없음, BMI 공식 산술 일치·출처 미기록 — 출처 부재 CONFIRMED / 독립성 UNVERIFIED) | 공식 출처 대조 CONFIRMED(5+5건) / Contract 출처 메타데이터 부재 CONFIRMED / 원 작성 경로 독립성 UNVERIFIED |
      | B-5 | Loan GT 전체 | `VERIFIED_CALCULATOR` 출처가 운영 공식의 Python 재현(`tests/test_loan_calculator.py`) → 독립성 약함 | CONFIRMED(CQ-03 B) |
      | B-6 | 실행 결과 판정 불가 조건 | Node 없음·timeout·비정상 종료·결과 마커/JSON 오류·결과 개수 불일치(테스트 INCOMPLETE 실패), 예외·`null` 반환·NaN/Infinity·필드 누락·비숫자(사례별 문제 표시) — `tests/test_js_engine_expected_parity.py`(efc55fa47d774cd5)에 정의. CQ-02 실행에서 발생 0건 | 정의 CONFIRMED / 발생 0건 HISTORICAL |
      | B-7 | 부동산 기대값의 검증 범위 | 5건 중 한도액이 실제 적용되는 사례 0건, 9억 이상·임대 5천만~1억 구간 사례 없음, 5천만 경계는 `<`/`<=` 변경을 구분하지 못함 → 해당 구간·경계는 판정 불가 | CONFIRMED(정적 산술) |
      | B-8 | `military-discharge-date` | 기대값 0건, `_site/military-discharge-date/`에 `script.js` 없음(`index.html`만) → JS 비교 경로 미확인 | 기대값·파일 CONFIRMED / 비교 경로 UNVERIFIED |
      | B-9 | BMI의 Build 생성 JS | DB formula에서 생성되므로 Build 결과와 `_site` 스냅샷의 동일성 미확인(DB 미접근) | UNVERIFIED |
- **후속 과제 (CQ-02 결과에서 도출):**
  - Loan 총 상환액·총이자: 단일 `tolerance`와 필드별 tolerance(`tolerance_total_payment`·`tolerance_interest`) 중 어느 것을 판정 기준으로 쓸지 **미확정**. 필드별 허용오차 정책은 CQ-12에서 정하기 전까지 공식 판정에 쓰지 않음
  - 차이 원인 추정: 기대값은 "반올림한 월 상환액 × 회차", JS는 반올림 전 값 × 회차로 총액 계산(정적 확인, CQ-12에서 계약으로 확정 필요)
- **회귀 실행 증거 (2026-10-12, CQ-22 격리 러너, scratchpad — 운영 경로 접근 0, 위반 0, 토큰 불변식 성립, temp JS 잔여 0, 실행 전후 기준선 동일):**

  | 실행 | 입력 | 수집 | 결과 | 결과 JSON SHA-256 |
  |---|---|---|---|---|
  | v3 body | working tree 복제(dirty 5 + IRP 포함) | 331 | 325 PASS / 6 FAIL(IRP v1·v2 `test_e_negative_inputs_rejected`) | `74ebea72…` |
  | v4 collect / body | working tree 복제, IRP 제외 | 295 | 295 PASS | `4787d66d…` / `c80cf13e…` |
  | **v5 collect / body** | **HEAD `fae11676` `git archive` 추출본(174개 blob 일치)**, step28 NOT_IN_HEAD | **262** (T1/T2/T3 = 194/23/45) | **262 PASS / 0 / 0 / 0, NOT_RUN 0** | `4fd7b4e6…` / `2b0c3267…` |
  | **2026-10-21 collect / body** (CQ23-NEXT-STEP-32, 사용자 승인 1회) | **HEAD `1915c51` `git archive` 추출본(174개 blob 일치, `core.autocrlf=false`)**. v5 추출본과의 차이는 `docs/registry/labor_af.yaml`·`docs/registry_auto.yaml` 2개뿐. 러너 = 보존본 v5(`ce3cbdac…`) + 승인된 3개 수정(FULL_SHA, manifest 재생성, `CALCMATE_DASHBOARD_LOCAL_MODE` 미설정 확인) → `f9e20e8d…` | **262** (194/23/45), collect_check MATCH | **262 PASS / 0 / 0 / 0, NOT_RUN 0**, pytest exit 0, 위반 0, 토큰 25/25, temp JS 24/24 제거, 추출본 전후 변경 0 | `7e508e38…` / `724b2e90…` |

  - 2026-10-21 실행 위치: 세션 scratchpad `cq04_head_1915c51/` (manifest `aec2324a…`, tar `5c010aaf…`). 실행 전후 저장소 git status(520, 목록 해시 `cd38ccdc…`)·DEPLOY_FREEZE·운영 DB·config·TODO 해시 동일, 보존본 SHA256SUMS 18/18 유지. 러너 판정 `regression_success_declarable=false`(v5와 동일 — 테스트 기대값 일치일 뿐 계산 정확성·독립성 증명 아님, D1=A 제한 유지)

  - v4↔HEAD 비교는 파일 단위만 가능(v4 JSON에 nodeid 없음): 공통 12개 파일 집계 동일. 차이는 step28 33개(NOT_IN_HEAD)뿐.
  - 검증 범위: 운영 JS를 Node로 직접 실행한 테스트는 262개 중 23개(annual-leave-remaining)뿐. 67개는 JS 텍스트·Python 경로 검사, 172개(T1)는 Python mirror(정적 분류).
  - 남은 한계: 기대값 독립 출처 UNVERIFIED, pytest·pyyaml 버전 미고정, HEAD 추출본 LF vs working tree CRLF.
- **변경 파일:** (CQ-02에서) `tests/test_js_engine_expected_parity.py`
- **미해결 위험:** 공개 중인 Loan에서 불일치가 나오면 즉시 보고(HOLD). 현재 GT1~GT5 월 상환액은 일치, GT6~GT8은 기대값 쪽 의심. Loan은 목록에서 숨겨졌지만 직접 URL은 공개 중(2026-10-12 확인, HTTP 200)
- **다음 작업 ID:** 사람 확인(VERIFY → PASS), 이후 CQ-07, CQ-10, CQ-11, CQ-12, CQ-19

### CQ-05 SKIPPED·빈 테스트 세트의 PASS 처리 경로
- **목적:** 실행되지 않은 검사나 빈 증거 목록이 통과로 처리되는 경로를 확정한다.
- **상태:** PASS (제한 범위, 2026-12-13 사용자 승인 D3) — 단일 Build·전체 재빌드 트리거 게이트에 한정. 계산기별 재빌드 QA·Tier2-B 정책·Step 8 인라인 요율은 범위 밖
- **선행 Todo:** CQ-01
- **승인 필요:** 예 (차단 정책은 사용자 결정)
- **허용 범위:** 읽기 전용 분석. 코드 변경 금지.
- **완료 기준:** 경로 목록 + 각 경로의 재현 증거 + 신규/기존 계산기별 차단 정책 후보
- **검증 방법:** 코드 인용, (승인 시) 재현 테스트
- **검증 결과와 증거 (정적 증거):**
  - `build_calculator`: `qa_ok = all(passed or skipped)` (`api/services/calculator_service.py:519`)
  - 날짜형·`CODE_BASED_SLUGS`·Tier2-B는 Step 3–6 skip, Node 미설치 시 Step 7 skip (`modules/review_center.py:712-855`)
  - Mode B: test_cases 0건이어도 `all_samples_pass=True` (`calculator_service.py:1035-1039`)
  - `promote_to_ready`: 체크리스트가 비어 있으면 통과 (`modules/app_factory.py:296-303`)
  - Mode A: Contract가 없으면 formula 확정 게이트 미적용 (`app_factory.py:1831`)
  - `check_hold_rules`는 경고만 (`app_factory.py:392`)
- **변경 파일:** 없음
- **미해결 위험:** 재현 테스트 미실행
- **비고 (2026-10-25, 상태 변경 없음):** 위 "허용 범위: 읽기 전용 분석. 코드 변경 금지"와 달리 `calculator_service.py` 등에 CQ-05 성격의 미커밋 변경이 존재한다(2026-10-15~16 Kilo 에이전트 세션, 일반 위임 아래 작성, 중단 후 테스트·결과 보고·Notion 기록 없음; 차단 정책 자체의 승인 기록 미발견). 상태는 VERIFY로 유지하며 충돌은 해소되지 않았다(FD-09).
- **비고 (2026-12-13, 상태 VERIFY 유지 — PASS 승격은 사용자 결정 대기):** 사용자 승인 정책 5건(빈 qa_steps 차단, 비차단 skip은 스냅샷 디렉터리가 없을 때의 (8, no_prior_snapshot)만, Mode B test_cases 0건은 확정 불가, 빈 체크리스트 promote 거부, Mode A formula 확정 필요; `check_hold_rules`는 Soft 유지)에 따라 구현·테스트·커밋 완료.
  - 단일 Build와 전체 재빌드가 공통 함수 `evaluate_build_qa_gate()`로 판정(`api/services/calculator_service.py`, `api/services/site_rebuild_service.py`). 전체 재빌드는 `prev_files`를 전달한다.
  - `tests/test_app_factory_ai_02.py`의 옛 기대(test_cases 0건 확정·저장 허용)를 정책 3에 맞게 수정, 재빌드 게이트 테스트 15건 추가(`tests/test_gap_01_03.py`).
  - 커밋 `e5577c3`(+ 의존 작업 CQ-06·07·24·배포동결·저장소 정책 동봉), `5233ded`, `fdc285d`. 미push, CI 미실행.
  - 증거: `git archive HEAD` 격리 추출본에서 CQ-05 관련 테스트 전부 통과(gap_01_03 58, cq05_safe_batch 35, build_gate_skip_policy 35, app_factory_ai_02 51, mode_a_formula_confirm 13, pre_build_qa 3개 파일, calculator_auto_build_e2e 5 등).
  - 남은 범위(별도 작업): 전체 재빌드의 계산기별 QA, Tier2-B 정책(직접 Build 차단 유지), Step 8 인라인 요율 미감지. 운영 절차는 `운영재개_런북.md`.
- **비고 (2026-12-13, PASS 승격):** 사용자 승인(D3: CQ-05 → PASS 제한 범위)으로 VERIFY → PASS(제한 범위). 근거는 위 2026-12-13 비고의 구현·커밋·격리 테스트 증거. 운영 CI(push 후) 결과는 아직 없음.
- **비고 (2026-12-14, 상태 변경 없음 — 범위 확장은 사용자 확인 필요):** 위 "범위 밖" 항목 중 두 가지가 구현·병합됨. ① 계산기별 재빌드 QA 게이트(P0-1, 커밋 `ae51bbc`, PR #11 병합) ② 날짜형·Tier2-B 계산기 Step 3–7·9 실제 검사(D42, 커밋 `49c79fc`, PR #12 병합 — Tier2-B는 Node에서 인라인 스크립트를 실행해 Python 기준 구현과 대조, 케이스 없으면 차단 skip). 두 PR 모두 CI(Fast Unit·Ground Truth & Parity·Quality Gates) 통과. 로컬 전체 재빌드(운영 DB 사본, 읽기 전용) 게이트 15/15 PASS(2026-12-14). Step 8 인라인 요율 감지는 이번에 따로 확인하지 않았다(미확인).
- **비고 (2026-12-14, 범위 확장 — 사용자 승인):** 사용자가 "CQ-05 범위 확장: 승인"으로 지시(문구에 "(또는 보류)"가 함께 남아 있어 승인으로 해석, 보고에 명시). PASS(제한 범위)를 ① 계산기별 재빌드 QA 게이트(P0-1, PR #11) ② 날짜형·Tier2-B Step 3–7·9 실제 검사(D42, PR #12)까지 넓힌다. 근거는 위 2026-12-14 비고(CI 통과, 로컬 재빌드 15/15). Step 8 인라인 요율 감지는 계속 범위 밖.
- **다음 작업 ID:** CQ-08, CQ-09

### CQ-06 YAML 파싱 실패의 법률·HOLD 게이트 우회
- **목적:** 근거·Registry 파일 손상 시 게이트가 열리는지 확정하고 안전한 차단 방식을 정한다.
- **상태:** PASS (제한 범위, 2026-12-17 사용자 승인) — 원본 저장소 `tests/test_registry_loader_type_safety.py` 32 passed / 0 failed / 1 warning (2.91s). `_read_yaml` 예외 전파 + `RegistryTypeError` 거부 + `add_auto_entry`/`remove_auto_entry` 원본 보존 + `_read_dir` non-dict 거부 + `legal_gate` legacy 우회 방지 + `app_factory._write_registry_v3` 이중 가드 + 실패 후 캐시 오염 없음 + 운영 레지스트리 10개 무변경. 커밋·push·CI 완료(fc14da4, CI success)
- **선행 Todo:** CQ-01
- **승인 필요:** 예 (적용 범위가 모든 계산기 배포 경로에 영향)
- **허용 범위:** 읽기 전용 분석
- **완료 기준:** 우회 여부 재현 증거 + 안전한 차단 방식 후보 + 기존 계산기 영향 평가
- **검증 방법:** 코드 인용, (승인 시) 임시 사본 기반 재현 테스트
- **검증 결과와 증거 (정적 증거):** `_read_yaml`이 모든 예외를 삼키고 `{}` 반환 (`modules/registry_loader.py:23-35`). 이 경우 `legal_gate`가 legacy 경로에서 `needs_human_legal` 없음 → 통과 (`:155-161`). `deploy_calculator`의 HOLD 판정도 `{}` 기준 (`calculator_service.py:619-626`).
- **변경 파일:** 없음
- **미해결 위험:** 커밋·push·CI 완료(fc14da4, CI success). 운영 레지스트리 변경 없음(읽기 전용 검증). 차단으로 바꾼 경로가 기존 계산기 배포를 멈출 수 있어 배포 동결 유지.
- **비고 (2026-10-25, 상태 변경 없음):** `modules/registry_loader.py`의 예외 전파 수정과 `tests/test_registry_loader_type_safety.py`가 미커밋으로 존재하며 격리 사본에서 32 passed(사용자 보고). 원본 저장소 실행과 커밋·승인은 미확인이므로 VERIFY 유지.
- **비고 (2026-12-17, PASS 승격):** 사용자 "진행해줘" 승인. 원본 저장소 실행 완료: `env -u CALCMATE_DASHBOARD_LOCAL_MODE .venv/Scripts/python.exe -m pytest tests/test_registry_loader_type_safety.py -q -p no:cacheprovider` → 32 passed, 1 warning, 2.91s. 운영 레지스트리 10개 무변경(`test_production_registry_files_unchanged` 통과). 코드·테스트 변경 없음(상태 기록만). 커밋·push·CI 완료(fc14da4, CI success).
- **다음 작업 ID:** CQ-09

### CQ-22 테스트 실행 경로 확보
- **목적:** 운영 파일에 닿지 않는 격리 환경에서 실제 생성 JS 검증과 기존 계산기 테스트(CQ-04 ③)를 실행할 수 있게 한다.
- **상태:** PASS — LIMITED SCOPE (2026-10-24, CALCMATE-CQ22-LIMITED-PASS-PROMOTION-01. 이전: TODO VERIFY (2026-10-12 — 실행 기록 확보, 사람 확인 대기) / Notion HOLD) · **선행:** CQ-01 · **승인 필요:** 승인됨 (2026-10-24)
- **제한 범위 PASS 근거와 한계 (2026-10-24):** 근거 — CALCMATE-CQ22-NODE-PERMISSION-CLOSE-02(Node `--permission` 강제 차단: 원본 worktree 읽기 `ERR_ACCESS_DENIED` 거부, 허용 경로 대조군 성공, HEAD `1915c51` 격리 회귀 262 PASS·위반 0·node 실행 24/24 권한 모드, 보호 대상 8,152개 내용 해시 전후 동일)와 CALCMATE-CQ22-LIMITED-PASS-EVIDENCE-VERIFY-01(`EVIDENCE VERIFIED — LIMITED SCOPE`). 증거 폴더 `C:\Users\연수\CalcMate_evidence\CQ-22_node_permission_2026-10-24\`(`final_snapshot.json` SHA-256 `6b4f47c144c595dbdb48b321e2f2417acd691aae3cfd87b5c17c6caa1c77d5a4`). 한계 — 전체 원본·운영 경로 접근 차단 `UNVERIFIED`, OS 수준 격리·네이티브 애드온·Node 외부 프로세스 경계 `UNVERIFIED`, Docker STEP 6–21 `DEFER`, `DEPLOY_FREEZE` `ACTIVE`. 이 판정은 OS 전체 격리나 모든 경로의 접근 0건을 의미하지 않는다.
- **배경 (2026-10-11 기록):** CQ-04 격리 러너(scratchpad `cq04_run/`, `--noconftest` + audit hook)에서 pytest 시작 단계의 `_pytest/capture.py:78 _colorama_workaround()`가 colorama → ctypes → `kernel32` 로드를 일으켜 `ctypes.dlopen` 차단에 걸림. 테스트 0건 실행(CQ04-ISOLATED-REGRESSION-RUN-01, CTYPES-DIAGNOSTIC-RUN-01, COLORAMA-IMPORTER-TRACE-01).
- **선택지:** ① colorama import만 `ImportError`로 거절하는 `sys.meta_path` finder를 둔 새 러너(설계 완료: COLORAMA-IMPORT-BLOCK-DESIGN-01, 차단 규칙 무변경) ② pytest 없이 Node만으로 GT와 스냅샷 JS를 비교하는 하네스 ③ 별도 OS 격리
- **완료 기준:** 선택한 경로로 audit 위반 0건, 원본·운영 경로 접근 0건, 보호 기준선 불변이 증명된 1회 실행 기록
- **검증 결과와 증거:** 없음(설계·진단만) · **변경 파일:** 없음
  - **갱신 (2026-10-12):** 선택지 ①(colorama 거절 finder) 계열로 해결. 격리 러너 v3(pending-token + temp-JS 상태 머신) → v4(IRP 제외) → v5(HEAD `git archive` 추출본, 추출본 해시 사전·사후 검증, 모듈 출처 검사, 사전조건 실패 시 결과 JSON 미생성)로 실행. 각 실행에서 audit 위반 0, 원본·운영 경로 접근 0, 토큰 issued = consumed, temp JS 잔여 0, 실행 전후 보호 기준선 동일. 결과는 CQ-04 "회귀 실행 증거" 표. 러너·결과는 세션 scratchpad에 있으며 저장소에 포함하지 않음(v5 러너 SHA-256 `ce3cbdac…`).
- **미해결 위험:** audit hook·finder는 보안 경계가 아님. pytest 버전 미고정. 러너가 저장소 밖(scratchpad)에 있어 재현하려면 재작성 또는 저장소 편입 결정 필요. v3/v4의 사전조건 실패 시 결과 JSON 생성 결함은 v5에서만 수정됨
- **비고 (2026-10-25, 상태 변경 없음):** Notion 허브의 2026-10-13~10-24 기록에 남은 `VERIFY / EVIDENCE_INSUFFICIENT / HOLD` 표기는 STALE이며, 2026-10-24 PROMOTION-01과 2026-10-25 CONFIRM-01로 PASS — LIMITED SCOPE가 유효하다. CQ-22 게이트 설계서(개정 C·통합 설계서)는 `DESIGN DRAFT — 미승인`이며 이 상태와 별개다(FD-09).
- **다음 작업 ID:** CQ-04, CQ-19

### CQ-23 Factory MVP 차용 기준
- **목적:** `modules/factory/` 부품을 기존 라인에 연결하기 전에 부품별 REUSE/ADAPT/DEFER와 dirty 파일 처리 방침을 정한다.
- **상태:** READY (결정 필요) · **선행:** — · **승인 필요:** 예 (dirty 파일 처리·커밋 여부)
- **현재 사실 (2026-10-11):** 운영 코드의 `modules.factory` import 0건. dirty 파일 3개(`engine/__init__.py`, `release/__init__.py`, `semantics/__init__.py`)는 CQ-01 기록 해시 그대로. `parity` import 시 dirty `engine` 모듈이 함께 로드됨.
- **완료 기준:** 부품별 차용 판정표 + dirty 파일 처리 결정 기록
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **비고 (2026-10-25, 상태 변경 없음):** `docs/calculator_factory/CQ-23_FACTORY_MVP_COMPONENT_DECISION.md`의 REUSE(Engine Protocol, Quality Gate Framework)/ADAPT(MortgageMath, CQ-12 확정 전 착수 보류)는 "승인 대기"로 기록되어 있으며 승인 기록은 확인되지 않았다. 게이트 수 표기는 문서마다 12/13/14로 달라 정합화 대상이다(FD-02, FD-09).
- **다음 작업 ID:** CQ-18, CQ-19, CQ-20, CQ-21

---

## P1 — 기존 제작 라인 품질 게이트 통합

### CQ-07 실제 엔진 비교 결과를 Build QA에 연결
- **목적:** CQ-04 비교를 `review_center.pre_build_qa`의 ADVISORY 단계로 연결한다(표시만, 차단 안 함).
- **상태:** BLOCKED · **선행:** CQ-04 · **승인 필요:** 예
- **허용 범위:** 승인 시 `pre_build_qa`에 단계 추가. 기존 10단계 판정 무변경.
- **완료 기준:** 모든 계산기 Build 결과에 비교 단계가 표시되고, 기존 Build 통과 여부가 바뀌지 않음(회귀 테스트로 증명)
- **검증 방법:** 기존·신규 테스트 실행 결과, 전 계산기 Build dry-run 비교
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** Build 시간 증가, Node 의존성
- **비고 (2026-10-25, 상태 변경 없음):** 위 "변경 파일: 없음"은 미갱신 상태다. 2026-10-25 사용자 결정 6개(CALCMATE-CQ07-ENGINE-PARITY-ADVISORY-DECISIONS-AND-IMPLEMENTATION-INSTRUCTION-01)에 따라 `modules/engine_parity.py`, `tests/test_engine_parity_advisory.py`(미추적)와 `api/services/calculator_service.py`의 3 hunk(+11줄)가 ADVISORY(blocking=false)로 구현되었다. 결정 6에 따라 TODO·CQ 상태는 변경하지 않았고 BLOCKED를 유지한다. 테스트는 격리 사본 기준(56 passed)이며 원본 저장소 실행은 UNVERIFIED, GT 독립성 UNVERIFIED, tolerance 0.0은 임시값.
- **다음 작업 ID:** CQ-09, CQ-15

### CQ-08 신규 계산기 필수 명세·테스트 정책
- **목적:** 신규 계산기에 기대값 test_cases·tolerance·반올림 명시를 필수로 한다(Mode A 포함).
- **상태:** BLOCKED · **선행:** CQ-04, CQ-05 · **승인 필요:** 예 (정책 결정)
- **허용 범위:** 정책 문서화 → 승인 후 `save_app`·`submit_calculator_generation` 보완
- **완료 기준:** 정책 승인 기록 + 기대값 없는 신규 계산기 저장 차단을 테스트로 증명 + 기존 계산기 무영향
- **검증 방법:** 신규·회귀 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** LLM 생성 기대값을 독립 GT로 오인할 위험 — 출처 필드 필요
- **다음 작업 ID:** CQ-09

### CQ-09 필수 검증 실패·누락 시 차단 정책
- **목적:** SKIPPED·빈 목록·파싱 실패·엔진 불일치가 READY·배포를 막도록 한다. 신규 계산기 우선.
- **상태:** BLOCKED · **선행:** CQ-05, CQ-06, CQ-07, CQ-08 · **승인 필요:** 예
- **허용 범위:** 승인 시 `build_calculator`, `promote_to_ready`, `registry_loader`, 배포 경로
- **완료 기준:** 각 실패 시나리오가 차단됨을 테스트로 증명. 기존 계산기 처리 방침(유지·HOLD·검토)이 승인됨.
- **검증 방법:** 실패 주입 테스트, 기존 계산기 회귀
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** 배포 경로 P2–P5의 승인 확인 부재(H-NEW-03, 미등록)
- **다음 작업 ID:** CQ-13, CQ-16, CQ-17

### CQ-10 Loan GT 미해결 사례 독립 검증
- **목적:** GT6/GT7/GT8 기대값의 원인을 독립 근거로 정리하고 새 GT 버전을 만든다.
- **상태:** PASS (제한 범위 — 2026-12-18: GT6/GT7/GT8 TP-B CONSISTENT, independent_loan.py TP-B 조정, 회귀 테스트 통과) · **선행:** CQ-04 · **승인 필요:** 예 (승인 완료 2026-12-18)
- **비고 (2026-12-18):** GT6/GT7/GT8 독립 Decimal 검증 완료. 3건 모두 TP-B 기준 CONSISTENT. TP-B(DEC-CQ13-01)를 정답으로 확정하고 independent_loan.py를 TP-B→TP-B로 조정(총액 = round(raw*n, cu)). semantics/__init__.py 주석도 TP-B로 정정. 회귀 테스트 tests/test_cq10_tp_reconciliation.py 2 passed. GT 파일 미수정. deploy freeze LIFTED (2026-12-18).
- **허용 범위:** 독립 근거 조사, 승인 시 새 GT 버전 파일 추가(기존 버전 덮어쓰기 금지)
- **조사 항목:**
  1. GT6~GT8 기대값의 독립적인 산술 검증(공식 근거 포함)
  2. GT7·GT8의 규모 차이(총 상환액 약 100배·1000배)와 단위·기간·원금 해석 검토
  3. GT6의 월 상환액(차이 140.1)·총 상환액(차이 50,443.7) 차이 원인 검토
  4. 기존 Python 테스트(`tests/test_loan_calculator.py`)와 운영 JavaScript가 같은 공식을 공유하는 독립성 문제 — GT1~GT5 포함
  5. 공식 근거와 독립 계산을 확보하기 전에는 GT 데이터(`v1.0.0.json`)·Contract·계산식·운영 데이터 수정 금지
- **완료 기준:** 각 케이스의 출처·산식·tolerance 근거 기록 + 사람 승인
- **검증 방법:** 독립 재현 계산, 산술 검토
- **검증 결과와 증거:** 관찰 자료만 있음 — CQ-03 산술 검산표, CQ-02 테스트의 GT6~GT8 JS 출력(집계 제외). 독립 GT는 아직 없음 · **변경 파일:** 없음
- **미해결 위험:** 독립 오라클 BLOCKED, H-06 adapter 결함
- **다음 작업 ID:** CQ-12

### CQ-11 콘텐츠 예제 ↔ Production Engine 결과 비교
- **목적:** 본문·FAQ 예시 수치가 실제 JS 결과와 일치하는지 검사한다. 미연결된 `content_quality_qa` 연결을 함께 검토한다.
- **상태:** BLOCKED · **선행:** CQ-04 · **승인 필요:** 예
- **허용 범위:** 승인 시 `content_qa`/`generate_calculator_content_full` 보완
- **완료 기준:** 불일치 예시가 저장 전 검출됨을 테스트로 증명
- **검증 방법:** 신규·회귀 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** 본문에서 수치를 추출하는 방식의 오탐
- **2027년 상한액 처리 (AP-7.2, 2026-12-23):** 실업급여 본문이 현행 상한액·하한액을 바른 이름으로 적은 금액은 비교에서 뺀다. 일치로 세지 않는다. 맞는 숫자가 하나라도 있으면 나머지 틀린 숫자를 잡지 못하는 한계는 그대로이며 CQ-20에서 다룬다. 상태는 바꾸지 않는다.
- **확인된 실사례 (CQ24-D2, 2026-12-15 등록 → 같은 날 정정·배포 완료):** `loan-repayment-calculator` 본문이 엔진 결과와 불일치. ① "계산 예시"(1,000만원·연 5%·3년): 본문 월 상환액 약 29만원·총상환액 1,040만원·총이자 40만원 ↔ 엔진 299,709원(299,708.97)·10,789,523원·789,523원. ② FAQ "대출 상환금은 어떻게 계산하나요?" 답변의 같은 조건 "월 상환액은 약 29만원". 2026-12-15 calcmate.kr 공개 페이지 렌더링에서 노출 확인(받은 HTML = 로컬 `_site`, 12-14 재빌드 `2ee916c`). CQ24-D3 콘텐츠 숫자 게이트(관찰 모드)는 이 문장을 "검증 안 됨"으로만 분류. 정정에는 콘텐츠 수정·재빌드·배포(Cloudflare Pages) 승인 필요. **정정·배포 완료(D142~D144):** DB `article_content` 문장 2곳 교체(content 추적 필드 갱신, 사전 DB 백업) → `build_calculator` 단일 빌드(`index.html` 2줄만 변경) → 기준선 갱신 → PR #36 병합 `d265d0f` → Cloudflare Pages 운영 배포. calcmate.kr 공개 응답 `index.html`·`script.js`·`style.css` 해시가 커밋과 일치(`484c5dea01`·`536e8ac14d`·`aa0e8286a6`), 틀린 수치 0건. 현행 QA(`run_generation_qa`·G-LEGAL-CURRENT)는 정정 전 문구도 통과시켰음 — 검출 게이트 공백은 CQ-11 범위로 남음.
- **다음 작업 ID:** CQ-15

### CQ-12 Python·JavaScript 반올림 정책·회귀 위험
- **목적:** 검증용 Python 엔진과 운영 JS 엔진의 반올림·형변환 차이와 비교 허용오차를 계산기별 계약으로 정리한다.
- **상태:** PASS — 제한 범위 (2026-12-14 사용자 확정: "CQ-12: PASS 확정 (제한 범위 — Python 반올림·GT 허용오차는 후속)". 근거: 계약 문서·경계값 테스트·출력 변화 목록, PR #18 CI 통과) · **선행:** CQ-04 · **승인 필요:** 예
  - **한계:** 적용 범위는 GT 보유 5개 계산기. Loan GT 허용오차 재산정 완료(v2.1.0). D74 안내 문구 구현 완료(components.js 결과 notice).
  - **후속 D78 (2026-12-14, `bc51a06`·PR #19로 커밋됨):** ① D75 실행 — `formula_engine.contract_round`(JS `Math.round`/`pyRound`와 동일)로 내장 `round()` 교체, 출력 소수 2자리와 수식 `round()` 모두. JS와 무작위 3,000여 값 × 0·1·2자리 일치 ② 4대보험 GT 허용오차 10원/합계 40원 → 1원(실측 최대 차이 3e-11원, `tolerance_total` 삭제). 테스트 15 passed
- **계약 문서:** `docs/calculator_factory/CQ-12_반올림_허용오차_계약.md` — 범위 GT 보유 5개 계산기(D71-A), 원값 비교(D72-A), 절대오차 기본 1원·초과 시 근거(D73-A), 법정 절사 미구현+안내(D74-A), 반올림 기준 = JS 동작(정수 `Math.round`, 소수 `pyRound` 10진 HALF_UP, 음수 tie는 +∞ 쪽)(D75-A). 기존 DEC-CQ13-03(Loan 표시 HALF_UP)과 같은 원칙
- **검증 결과 (2026-12-14):** `env -u CALCMATE_DASHBOARD_LOCAL_MODE python -m pytest tests/test_cq12_rounding_contract.py` → 12 passed (JS 5건은 실제 `templates/calculators/assets/components.js`를 Node로 실행). 출력 변화 목록: 이번 변경으로 바뀐 공개 출력 0. D75 실행 시 Python `round(x, 2)` → 10진 HALF_UP 교체 영향은 소수 둘째 자리 0.01, 무작위 입력 기준 계산기별 0~1.78%, 화면(정수 원) 영향 없음
- **발견:** ① `formula_engine.execute_formula`의 `round(x, 2)`가 10진 tie에서 JS와 다름(GAP, 테스트로 고정) ② 4대보험 GT 허용오차 10원/40원 근거 미기록 ③ Loan GT v2.0.0 사례별 허용오차 0~5,000원 근거 미기록 — ②③은 근거 보강·재산정 대상
- **비고 (2026-12-14, 상태 판정 근거 아님):** P1-6·D66 법정 Ground Truth(`ground_truth/{severance-pay,unemployment-benefit,four-insurances,연말정산_환급액_계산기}/v1.json`)는 suite별 허용오차(1원·10원, 4대보험 합계 40원)를 쓴다. 이는 해당 suite의 판정값일 뿐 CQ-12 반올림 계약이 아니다.
- **최소 검토 항목:**
  1. 월 상환액 반올림 시점(중간 계산 / 표시 / 저장)
  2. 총 상환액·총이자 산출 방식(반올림 전 값 × 회차 vs 반올림한 월 상환액 × 회차, 마지막 회차 보정)
  3. 필드별 허용오차 정의(Loan GT의 `tolerance`·`tolerance_total_payment`·`tolerance_interest` 해석 포함)
  4. 절대 허용오차와 상대 허용오차의 적용 기준(`compare_values`는 현재 절대 오차만 판정)
  5. 경계값과 소액·고액 입력 사례(0% 금리, 1조 원, 장기·고금리)
  6. Ground Truth 기대값 산출 근거
  - 공식 정책이 승인되기 전에는 임의의 허용오차를 확정하거나 테스트에 강제하지 않는다.
- **허용 범위:** 분석 → 승인 시 `formula_engine.execute_formula`, `app_generator._to_js`, `pyRound`
- **완료 기준:** 계산기별 반올림 계약 + 기존 출력 변화 목록 + 사용자 승인
- **검증 방법:** 경계값(.5, 음수, 소수 자릿수) 비교 테스트
- **검증 결과와 증거 (정적 증거):** Python은 `round(x, 2)`(은행가 반올림, `formula_engine.py:105`), JS는 미반올림 값 + `Math.round`(0.5 올림, `app_generator.py:30`)
- **변경 파일:** `docs/calculator_factory/CQ-12_반올림_허용오차_계약.md`, `tests/test_cq12_rounding_contract.py`, `.github/workflows/ci.yml`(PR #18 `d3a7fe3`). D78: `modules/formula_engine.py`, `ground_truth/four-insurances/v1.json`(`bc51a06`·PR #19). JS 생성기·템플릿 변경 없음
- **미해결 위험:** D78로 Mode B 샘플 검증·Step 6·콘텐츠 예제의 소수 둘째 자리가 10진 tie에서 0.01 바뀜(공개 화면 영향 없음)
- **다음 작업 ID:** CQ-10

### CQ-18 Contract의 Spec 확장
- **목적:** 아키텍처 Spec 항목을 새 저장소 없이 Contract YAML에 단계적으로 추가해 SSoT를 하나로 유지한다(로드맵 9.1 원칙 9).
- **상태:** BLOCKED · **선행:** CQ-08 · **승인 필요:** 예
- **범위 후보:** classification(risk·complexity·tier), semantics(반올림·reconciliation·경계 규칙), validation(GT 경로·tolerance·판정 3상태), evidence 참조(`legal_master` 키·시행일). 신규 계산기부터 적용
- **완료 기준:** 확장 스키마 승인 + 첫 관통 사례(부동산) Contract에 적용 + 기존 계산기 무영향 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** 기존 Contract formula(부동산 5/5 불일치) 처리 방침 미정
- **다음 작업 ID:** CQ-20

### CQ-19 Reference 독립성 기준과 결과 계약 어댑터
- **목적:** 기대값·Reference의 독립성 기준을 정하고, 배포 JS `computeResult` 결과를 구조화된 계약(status·values·warnings·applied_parameters)으로 감싸 비교·콘텐츠에 쓰게 한다. JS는 재작성하지 않는다.
- **상태:** BLOCKED · **선행:** CQ-04, CQ-22 · **승인 필요:** 예
- **판정 계약:** MATCH / MISMATCH / UNDETERMINED (UNDETERMINED는 PASS도 FAIL도 아님). NaN·Infinity는 직렬화 전 판별, null과 구분
- **완료 기준:** 기준 문서 승인 + 어댑터 격리 테스트(정상·null·비유한값·필드 누락)
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **다음 작업 ID:** CQ-07, CQ-20

---

## P2 — 품질 확장 및 운영 자동화

### CQ-13 법령·요율 적용일과 버전 관리
- **목적:** `legal_master`에 `effective_from`/`effective_to`/version을 호환 방식으로 추가한다.
- **상태:** IN_PROGRESS (first slice 2026-12-18: effective_from/effective_to/version added to all legal_master entities; expiry helpers is_legal_basis_expired/legal_basis_effective/expired_legal_bases added; tests/test_cq13_legal_master_expiry.py 6 passed) · **선행:** CQ-09, Evidence Phase 1 HOLD 해제 여부 확인 · **승인 필요:** 예 (승인 완료)
- **비고 (2026-12-18, first slice):** legal_master 6개 파일의 모든 엔티티에 effective_from/effective_to/version 추가. registry_loader에 is_legal_basis_expired/legal_basis_effective/expired_legal_bases 헬퍼 추가. tests/test_cq13_legal_master_expiry.py 6 passed. deploy freeze LIFTED (2026-12-18).
- **완료 기준:** 스키마 승인 + 만료 근거 차단 테스트 · **검증 방법:** 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** Evidence 설계(M-7, Claim Overlay)와의 정합 · **다음:** CQ-14
- **비고 (2026-12-14, 상태 변경 없음 — 선행 CQ-09 미충족):** 관련 구현이 `legal_master`가 아닌 운영 레지스트리(`docs/legal_basis.master.yaml`)에 먼저 들어갔다. ① `rate_schedule`(effective_from + overrides) — 빌드 기준일(KST, `CALCMATE_RATE_AS_OF`)에 따라 2027 요율 적용(4대보험·최저임금), 미확정 값(고용보험 요율·구직급여 상·하한)은 HOLD(D56~D59, 커밋 `f088382`, PR #15) ② 연말정산 `tax_year` — 귀속연도 말일 기준 요율, 2026 귀속 값은 소득세법 [시행 2026. 7. 1.] 본문 대조(D63~D66, 커밋 `b5dce2b`, PR #16). 만료 근거 차단 테스트·`legal_master` 스키마는 아직 없다. 이 구현을 CQ-13 완료 기준에 포함할지는 사용자 결정.

### CQ-14 변경 감지와 영향 계산기 식별
- **목적:** `find_impacted`(`registry_loader.py:106`)를 보완해 근거 변경 시 영향 계산기를 산출한다.
- **상태:** PASS (2026-12-18: `find_impacted` v2+v3 합집합, `detect_legal_changes`, `impacted_by_legal_change`; tests/test_cq14_find_impacted.py 3 passed; 커밋 d7be552·d696187) · **선행:** CQ-13 · **승인 필요:** 예
- **완료 기준:** 근거 변경 → 영향 목록이 테스트로 재현 · **검증 방법:** 테스트
- **검증 결과와 증거:** `python -m pytest tests/test_cq14_find_impacted.py -q` → 3 passed · **변경 파일:** `modules/registry_loader.py`, `tests/test_cq14_find_impacted.py`, 이 TODO · **미해결 위험:** legacy 계산기 `legal_refs` 누락 · **다음:** CQ-15
- **다음 작업 ID:** CQ-15

### CQ-15 변경 계산기 회귀 테스트·새 버전 후보 생성
- **목적:** 영향 계산기에 CQ-07 비교를 자동 재실행하고, 승인 버전을 덮어쓰지 않는 새 버전 후보를 만든다.
- **상태:** PASS (2026-12-18: `make_version_candidate`, `regression_candidates`, `run_regression_for_impacted`, `run_regression_with_engine_parity`, `persist_regression_results`; tests/test_cq15_candidate_generation.py 4 passed + tests/test_cq15_integration_parity.py 1 passed; 영향 테스트 5개 파일 합계 20 passed; 커밋 f766d7e~cbd2f2d) · **선행:** CQ-07, CQ-14 · **승인 필요:** 예
- **완료 기준:** 후보 생성·회귀 결과 기록이 테스트로 재현 · **검증 방법:** 테스트
- **검증 결과와 증거:** `python -m pytest tests/test_cq15_candidate_generation.py tests/test_cq15_integration_parity.py tests/test_cq14_find_impacted.py tests/test_cq13_legal_master_expiry.py tests/test_cq10_tp_reconciliation.py -q` → 20 passed · **변경 파일:** `modules/registry_loader.py`, `modules/review_center.py`, `modules/app_factory.py`, `tests/test_cq15_candidate_generation.py`, `tests/test_cq15_integration_parity.py`, 이 TODO · **미해결 위험:** 기존 승인 해시 체계와의 중복 금지 · **다음:** CQ-16
- **다음 작업 ID:** CQ-16

### CQ-16 사람 검토·승인 큐
- **목적:** HOLD·후보·불일치 항목을 사람이 검토하는 큐를 React/FastAPI에 제공한다(Streamlit 금지, `CLAUDE.md`).
- **상태:** PASS (2026-12-18: API·UI 구현, 백엔드 8 passed + 프론트 5 passed + 빌드 성공, 프리뷰에서 승인/거부 흐름 확인; 커밋 2a951f8) · **선행:** CQ-09 · **승인 필요:** 예 (승인 완료)
- **완료 기준:** API·UI 구현과 승인 흐름 테스트 · **검증 방법:** 테스트, 프리뷰 확인
- **검증 결과와 증거 (2026-12-18):**
  - 백엔드: `python -m pytest tests/test_cq16_review_queue.py -q` → 8 passed (HOLD·후보·불일치 수집, approve/reject 기록, 승인 버전·Registry 무변경, 401/403/422/404, 감사 이벤트)
  - 프론트: `npx vitest run src/__tests__/ReviewQueue.test.jsx` → 5 passed (목록·카운트·승인 호출·빈 상태·오류 상태); `npm run build` → 성공
  - 프리뷰(2026-12-18): 8000 포트의 기존 FastAPI(PID 22604)는 관리자 권한 없이 중지할 수 없어 그대로 두고, 새 FastAPI(127.0.0.1:8001, `CALCMATE_DASHBOARD_LOCAL_MODE=1`) + 임시 Vite 프록시(127.0.0.1:5174)로 `/review-queue` 확인. CQ-15 `run_regression_for_impacted`+`persist_regression_results`로 만든 임시 회귀 결과(후보 1건·불일치 1건, 저장소 밖 temp 경로)로 2건 목록과 카운트(대기 2) 표시 확인. 승인 클릭 → POST 200, 카운트(대기 1·승인 1)·상태 `approved`·actor `local-admin`·`overwrite_approved=false` 확인. 거부 클릭 → 카운트(대기 0·승인 1·거부 1)·상태 `rejected` 확인. Registry 파일 변경 없음(`git status` 확인). 임시 프록시·서버·데이터 정리 완료
  - 기존 `App.test.jsx`는 이 변경 전부터 있던 allowlist 외 write 함수 13개·`/scheduler` 테스트 실패로 전체 통과하지 않음(이번 변경의 `postReviewQueueDecision`은 allowlist에 추가함)
- **변경 파일:** `api/services/review_queue.py`, `api/routers/review_queue.py`, `api/main.py`, `frontend/src/pages/ReviewQueue.jsx`, `frontend/src/App.jsx`, `frontend/src/components/Sidebar.jsx`, `frontend/src/api/client.js`, `tests/test_cq16_review_queue.py`, `frontend/src/__tests__/ReviewQueue.test.jsx`, `frontend/src/__tests__/App.test.jsx`, 이 TODO
- **미해결 위험:** IA3 미구현(신원 보증). 결정은 in-memory라 재시작 시 유실. 회귀 결과 JSON 경로(`CALCMATE_REVIEW_QUEUE_REGRESSION_PATH`, 기본 `data/workspace/review_queue/regression_results.json`)에 아직 저장소 내 실제 데이터 없음. 8000 포트의 기존 FastAPI(PID 22604)는 이전 코드로 계속 실행 중 — 재시작하면 새 `/api/review-queue` 라우트가 활성화됨 · **다음:** CQ-17

### CQ-17 위험도 기반 기존 계산기 순차 개선
- **목적:** 위험도·사용량·의존성·변경 빈도로 기존 계산기 개선 순서를 정하고 순차 보완한다.
- **상태:** IN_PROGRESS (2026-12-18: 1차 우선순위 목록·하위 Todo 초안 작성 후, 상위 10개 READ_ONLY 사전조사·우선순위 재평가 완료; P0 3개 계산기 수정 반영; 최종 목록 승인 대기) · **선행:** CQ-04, CQ-09 · **승인 필요:** 예 (승인 완료)
- **완료 기준:** 우선순위 목록 승인 + 계산기별 하위 Todo 생성
- **검증 방법:** 계산기별 비교 결과
- **검증 결과와 증거 (2026-12-18):**
  - `env -u CALCMATE_DASHBOARD_LOCAL_MODE python -m pytest tests/test_cq17_priority.py -q -p no:cacheprovider` → 8 passed (위험도 판정, 기대값 출처 탐지, 의존성 계산, 정렬·사용량 동률 처리, 변경 빈도 파싱, 실제 15개 목록·하위 Todo 생성·읽기 전용 확인, Markdown 렌더링)
  - 우선순위 목록·계산기별 비교 근거·하위 Todo 초안: `docs/calculator_factory/CQ-17_기존_계산기_개선_우선순위.md` (15개 계산기, 1~15위; 상위 6위: weekly-holiday-allowance, annual-leave-allowance, annual-leave-remaining, 자동차_취등록세_계산기, freelancer-tax-3p3, 육아휴직_급여_계산기)
  - 변경 빈도: `git log --since=2026-06-18` 기준 slug 경로 커밋 수(`data/workspace/` 생성물 제외). 사용량 데이터 소스 없음 → 전 계산기 미측정(0)으로 두고 순위에 쓰지 않음
  - 실제 엔진 비교는 이번 단계에서 실행하지 않음 — 각 하위 Todo의 첫 작업
  - 2026-12-18 보완(READ_ONLY 사전조사·재평가): `docs/calculator_factory/CQ-17_상위10개_사전조사_및_우선순위_재평가.md` 작성. 상위 10개에 대해 공식·실행 경로, 엔진 입출력, verified_examples 검증 범위, 법적 출처·기준일, 경계값·예외, 기존 테스트 범위, 실제 엔진 비교 필요 항목 조사
  - 산정 기준 명시: 위험도는 금전·법률 **영향 범위**이며 오류 확률·확인된 결함 순위가 아님. 사용량은 전 계산기 미측정 유지(임의 추정 없음). GT DRAFT는 검증 완료 출처와 구분. git 변경 빈도는 보조 지표로만 사용. 출처 없음은 오류 확인으로 취급하지 않음
  - 재평가 잠정 순위: 1 `weekly-holiday-allowance`, 2 `육아휴직_급여_계산기`, 3 `자동차_취등록세_계산기`, 4 `freelancer-tax-3p3`, 5 `annual-leave-allowance`, 6 `annual-leave-remaining`, 7 `unemployment-benefit`, 8 `four-insurances`, 9 `severance-pay`, 10 `연말정산_환급액_계산기`. 기존 1차 순위 대비 2·3·4·5·6위가 조정됨. 실제 엔진 비교 전이므로 최종 위험 순위로 확정하지 않음
  - 조사 중 확인한 테스트 공백(오류 증거 아님): `test_weekly_holiday_compute.py` 미러는 최저임금 10,030원·출력 키 `weekly_allowance`로 현재 운영 JS(10,320원·`weekly_holiday_pay`)와 불일치; `test_unemployment_benefit_compute.py` 미러는 2025 상수(66,000/10,030) 사용. 운영 JS와 GT DRAFT 대조 테스트 `tests/test_p1_6_statutory_ground_truth.py`는 4개(실업급여·4대보험·퇴직금·연말정산)에 존재
  - 하위 Todo 보완: 기존 `CQ-17-01`~`CQ-17-15` ID·제목 유지, 상위 10개에만 조사 반영 확인 항목 추가(보고서 4절 표). 실행 순서는 재평가 순위를 따름
  - 이번 단계 변경 없음: 계산기 소스·`modules/improvement_priority.py`·테스트·Registry·DB·Ground Truth 변경 없음, git add/commit/push 없음
- **변경 파일:** `modules/improvement_priority.py`, `tests/test_cq17_priority.py`, `docs/calculator_factory/CQ-17_기존_계산기_개선_우선순위.md`, `docs/calculator_factory/CQ-17_상위10개_사전조사_및_우선순위_재평가.md`, `modules/app_generator.py`, `modules/calculator_seed.py`, `modules/review_center.py`, `content/calculator/example_builder.py`, `docs/legal_basis.master.yaml`, `docs/legal_master/employment.yaml`, `docs/legal_master/tax.yaml`, `docs/registry/*.yaml`, `docs/registry_auto.yaml`, `data/workspace/_site/*`, `docs/reference_cases/freelancer_tax_3p3.md`, `tests/test_freelancer_tax_compute.py`, 해당 테스트, 이 TODO
- **미해결 위험:** 사용량 데이터 소스 없음(미측정). 변경 빈도는 slug 경로 기반 git 커밋 수 proxy. 기존 자체 테스트는 독립 기대값 출처로 세지 않음. 실제 엔진 비교는 하위 Todo에서 수행. GT DRAFT 4개는 미승인. 실제 엔진 비교 전이므로 최종 위험 순위 미확정. 레거시 8개 계산기 테스트 실행 여부 미확인 · **다음:** 없음 (CQ-17-01~15 완료)
- **비고 (2026-12-18):** 사용자 "Cq17진행해줘" 승인으로 CQ-17 착수. 우선순위 목록과 하위 Todo 초안을 만들었고, 이어서 상위 10개 READ_ONLY 사전조사·우선순위 재평가를 수행했다. 완료 기준의 "우선순위 목록 승인"은 아직 대기 중이다. 승인 전에는 계산기 코드·Registry·GT를 바꾸지 않는다.
- **비고 (2026-12-18, 보완 단계):** 사용자 지시에 따라 기존 우선순위 목록을 최종 승인하지 않고 산정 기준 보완·상위 10개 사전조사·재평가만 진행했다. 실제 엔진 비교·구현은 별도 승인 후 진행하며, CQ-17은 PASS로 변경하지 않는다.
- **비고 (2026-12-19, CQ-17-09):** `severance-pay`를 근로자퇴직급여 보장법 제4·8·9조, 근로기준법 제2·37조, 시행령 제17조와 대조했다. GT DRAFT 9건의 수치(달력 1년·2/29 경계), `평균 월임금 × (재직일수 ÷ 365)`, 1년 미만 0원 처리는 일치. **차이**: ① 퇴직일이 입사일과 같거나 앞서도 0원+‘1년 미만’ 안내를 냈다 → `total_days <= 0`이면 `null`(입력 오류)로 수정. ② 1년 미만 notice에 취업규칙·근로계약 특약 가능성과 제4조·제8조 인용 추가. ③ 정상 계산에 공통 notice 3건 추가(공식 산식 1일 평균임금×30일×재직일수÷365와 30일분 기준·통상임금 하한, 14일 지급기한, 4주 평균 1주 15시간 미만 제외). ④ 본문·FAQ·JSON-LD의 퇴직금 지급기한 오인용 `근로기준법 제36조`를 `근로자퇴직급여 보장법 제9조제1항`으로 정정하고 지연이자 근로기준법 제37조제1항·시행령 제17조를 명시. ⑤ ‘주당 평균 15시간(제8조)’을 ‘4주간을 평균하여 1주간의 소정근로시간이 15시간 이상(제4조)’으로 정정. ⑥ 미러 테스트의 365일 일수 기준을 달력 1년 기준으로 동기화하고 윤년·2/29·역전 날짜·notice 인용 테스트 추가. ⑦ 레지스트리·`legal_master/labor.yaml`에 관련 조문·산식·작성 지침 갱신. 비교 결과: `docs/reference_cases/severance_pay.md`. 검증: `tests/test_severance_cq17.py`, `tests/test_severance_compute.py`, `tests/test_cq17_operating_js_regression.py`, `tests/test_d52_severance_one_year.py`.
- **비고 (2026-12-19, CQ-17-10):** `연말정산_환급액_계산기`를 소득세법 제47·50·51조의3·52·55·59·137조와 2026년 4대보험 근로자 요율로 대조했다. GT DRAFT 8건(2026 귀속)의 수치, 근로소득공제·기본공제·세율표·근로소득세액공제 한도, 2026-12-02 개정의 2027년 소득분 적용(2026 귀속 미반영)은 일치. **차이**: ① 건강보험료 월 상·하한(근로자 10,080원·4,591,740원, 보건복지부고시 제2025-222호)이 없어 저임금·고임금에서 4대보험 공제가 틀렸다 → 건강보험료 클램프 후 장기요양 계산, 하한/상한 notice와 `_formula` 반영. 예: 총급여 300만 원 → 하한 10,080원 적용, 20억 원 → 상한 4,591,740원 적용. ② `paid_tax < 0`·비유한 입력을 막지 않았다 → `null`(입력 오류) 반환, 미러 동기화. ③ 공통 notice 보강: 소득세법 조문(제137조·제47조·제50조·제51조의3·제52조·제59조), 4대보험 국민연금 기준소득월액(2026년 7월~2027년 6월 적용·1~6월 종전 상·하한 차이), 인적공제 본인 포함 1인당 150만원과 추가공제 미반영, 지방소득세(결정세액 10%) 환급액 미포함, 기납부 세액은 소득세 기준. ④ 본문·FAQ·JSON-LD의 사실 오류 정정: 근로소득공제 ‘975만~1,500만 원’ → ‘총급여 구간별 70%~2%, 한도 2,000만 원’, ‘实际’·‘本인’ 오타 → ‘실제’·‘본인’, 4대보험 공제에 장기요양 포함, 연금저축·IRP 세액공제 ‘16.5%’ → ‘12%(총급여 5,500만 원 이하 15%, 지방소득세 포함 최대 16.5%)’·연금저축 600만/합산 900만 한도, 확인되지 않은 ‘총급여 7,500만 원 이상 홈택스 의무’ 서술을 소득세법 제137조·제73조제1항제1호에 맞게 수정. ⑤ 계산 예시 1·2를 운영 JS 출력(89,543원·1,575,249원, 과세표준·산출세액·결정세액)과 일치시킴. ⑥ 레지스트리·`legal_basis.master.yaml`·`legal_master/tax.yaml` 관련 조문·검증 메모·last_verified(2026-12-19) 갱신. GT `ground_truth/연말정산_환급액_계산기/v1.json`은 DRAFT 8건 그대로 두고 변경하지 않음(수치 일치, 클램프 미적용 구간). 비교 결과: `docs/reference_cases/yearend_tax.md`. 검증: `tests/test_yearend_cq17.py`, `tests/test_income_tax_compute.py`, `tests/test_income_tax_parity.py`, `tests/test_cq17_operating_js_regression.py`.
- **비고 (2026-12-19, CQ-17-11):** `loan-repayment-calculator`를 원리금균등상환 공식(한국주택금융공사·은행권 정의), CQ-12 반올림 계약(TP-B·I-1·표시 HALF_UP), 민법 제598조·제600조·제387조, 이자제한법 제2조제1항·대통령령 제31593호(최고이자율 연 20%)와 대조했다. GT v2.1.0 RELEASED 8건과 엔진 공식·월이율(연이율÷12÷100)·n(기간×12)·0% 분기·정수 원/정수 회차 검증·overflow 처리는 일치(변경 없음). **차이**: ① 연 20% 초과 경고가 "이자제한법 등"으로만 모호하게 인용 → 이자제한법 제2조제1항·대통령령 제31593호(2021.7.7 시행), 초과 부분 무효, 금융회사 대출 등 다른 법령 적용·10만 원 미만 개인 간 대차 제외 명시(경고 후 계산 유지). ② `_disclaimer`에 가정(명목 연이율·월복리·고정금리·원리금균등)과 미반영 항목(거치·원금상환유예·중도상환수수료·연체이자·세금), 총액 산정 기준을 보강(정상 계산 `notices: []` 계약 유지). ③ 본문·FAQ·JSON-LD의 법적 근거 오인용 "민법 제405조·제406조"(실제 채권자대위권 통지·채권자취소권)와 "민법 제3장 제3절"·"금융업 관련 법령"을 민법 제598조·제600조·제387조·이자제한법으로 정정. ④ "누가 대출 상환을 받을 수 있나요?" 등 차입자 관점과 맞지 않는 FAQ 문구, 빈약한 계산 원리·주의사항을 공식 공식(연이율 ÷ 1200, 대출기간 × 12)과 0% 분기·총액 기준 중심으로 정정(계산 예시 299,709원·10,789,523원·789,523원은 엔진과 일치하여 유지). ⑤ `docs/registry/labor_af.yaml` 검토 체크리스트의 "공식 산식 출처 미확인(CQ-17·18)·GT6–GT8 UNRESOLVED"를 CQ-17-11 대조 결과로 갱신. 비교 결과: `docs/reference_cases/loan_repayment.md`. 검증: `tests/test_loan_cq17.py`, `tests/test_loan_calculator.py`, `tests/test_loan_calculator_js_runtime.py`, `tests/test_loan_ground_truth_v2.py`, `tests/test_loan_repayment_e2e.py`, `tests/test_cq12_rounding_contract.py`, `tests/test_cq17_operating_js_regression.py`.

- **비고 (2026-12-19, CQ-17-13):** `jeonse-vs-monthly`를 주택임대차보호법 제7조의2, 시행령 제9조와 대조했다. 세 공식(전세 월 기회비용, 월세→전세 환산금액, 월 비용 우위)은 운영 JS·Python 미러와 일치. **차이**: 안내 문구·FAQ의 법정 상한 표기가 2026년 8월 기준(4.75%, 기준금리 2.75%)으로 고정되어 현재(2026년 11월 26일 기준금리 3.25% → 상한 5.25%)와 어긋났다 → 안내 문구·FAQ 예시를 5.25%로 갱신. 계산기는 사용자 입력 rate를 그대로 사용하며 법정 상한을 강제하지 않는다(계약갱신 시에만 적용, 신규계약 시장 자율). 비교 결과: `docs/reference_cases/jeonse_vs_monthly.md`. 검증: `tests/test_jeonse_vs_monthly.py`, `tests/test_example_builder.py`, `tests/test_step28_155_bmi_notice.py`.
- **비고 (2026-12-19, CQ-17-14):** `real-estate-brokerage-fee`를 공인중개사법 제32조제4항, 시행규칙 제20조·별표1(시행 2026. 8. 28.)과 대조했다. JS 구간·요율(매매 0.4~0.7%, 임대차 0.3~0.6%)·한도액(25만/80만, 20만/30만)·min(cap)·경계·입력 검증은 시행규칙과 일치. **차이 없음**: 공식 산술·구간 경계·한도액·입력 검증 모두 일치하여 코드 변경 없음. 범위 밖: 오피스텔·토지·상가, 월세 환산, 부가세, 시·도 조례 요율한도, 원 미만 반올림(프로젝트 정책). 비교 결과: `docs/reference_cases/real_estate_brokerage_fee.md`. 검증: `tests/test_js_engine_expected_parity.py`, `tests/test_t1a_actual_js_qa_five_code_based.py`, `tests/test_example_builder.py`, `tests/test_engine_parity_advisory.py`.
- **비고 (2026-12-19, CQ-17-15):** `bmi-calculator`를 CDC "Calculating BMI" 산식(kg/m²)과 대한비만학회(KSSO) 2018 성인 BMI 판정 기준과 대조했다. JS 산식 `weight_kg / ((height_cm / 100) ** 2)`은 CDC 공식과 정확히 일치(동치 표현 `[kg/cm/cm]×10,000`과 동일). Contract test_cases 5건(22.49, 19.53, 30.86, 13.33, 37.5) 모두 일치. KSSO 2018 6단계 분류(저체중/정상/비만전단계/1·2·3단계 비만)와 화면 판정·게이지·적정 체중 범위(18.5~22.9)가 일치. 입력 검증(유한수·양수 몸무게·최소 키 50cm)은 fail-closed로 동작. **차이 없음**: 공식 산술·입력 검증 모두 CDC/KSSO 기준과 일치하여 코드 변경 없음. 반올림 2자리는 제품 표시 규격(CDC는 반올림 규칙 미정, 분류 경계 근처에서는 반올림 전 값 사용). WHO 국제 기준(18.5/25/30)은 본문·FAQ 참고용이며 결과 카드 판정은 KSSO 2018 기준. 비교 결과: `docs/reference_cases/bmi_calculator.md`. 검증: `tests/test_bmi_input_validation.py`, `tests/test_js_engine_expected_parity.py`, `tests/test_step28_155_bmi_notice.py`, `tests/test_step28_164_bmi_detail.py`, `tests/test_step28_165_bmi_weight_range.py`, `tests/test_step28_166_bmi_gauge.py`.
- **비고 (2026-12-19, CQ-17-12):** `military-discharge-date`를 병역법 제18조·제19조·제30조, 병역법 시행령 제27조, 민법 제157조·제160조와 대조했다. **차이**: 기존 계산식은 "입영일+N개월(말일 클램프) - 1일"을 무조건 적용했으나, 민법 제160조 제2·3항에 따르면 최종 월에 해당일이 없는 경우(말일 클램프) 만료일은 해당 월의 말일이어야 하며 1일을 더 빼면 안 된다. 따라서 클램프가 발생한 경우(예: 1월 31일 입대 + 20개월 → 9월 30일, 5월 31일 입대 + 21개월 → 2월 28일) 결과가 하루 어긋났음. 수정: 해당일이 존재할 때만 1일을 빼고, 클램프된 경우 말일을 그대로 사용. JS(`templates/calculators/military_discharge.js` window.computeResult), Python 참조(`modules/app_factory._ref_military_discharge`), 테스트 기대값을 일치시켰다. 비교 결과: `docs/reference_cases/military_discharge.md`. 검증: `tests/test_military_discharge.py`, `tests/test_d42_date_tier2b_qa.py`, `tests/test_example_builder.py`, `tests/test_cq17_operating_js_regression.py`.
- **비고 (2026-12-19, CQ-17-08):** `four-insurances`를 2026년 공식 기준과 대조했다. 국민연금 4.75%·기준소득월액 410,000~6,590,000원(2026-07~2027-06), 건강보험 3.595%, 장기요양 13.14%, 고용보험 0.9%, 10원 미만 절사, 국민연금·장기요양 계산 순서, GT DRAFT 2026 16건은 일치. **차이**: ① 건강보험 직장가입자 월 보험료 상·하한(노사 합계 9,183,480원·20,160원, 근로자 절반 4,591,740원·10,080원, 고시 제2025-222호)이 없어 저임금·고임금에서 금액이 틀렸다 → 건강보험 계산 후 클램프, 장기요양은 클램프된 건강보험료 기준, 하한/상한 notice와 `_formula` 반영. 예: 월 200,000원 → 건강보험 10,080원·장기요양 1,320원·총 32,670원. ② 국민연금 상·하한 notice를 월급여가 아니라 천원 미만 버림 기준소득월액으로 판정하도록 수정(6,590,001~6,590,999원 오안내 제거). ③ 산재 notice의 `산업재해보상보험법 제13조` 인용을 보험료징수법 제13조제5항으로 정정(본문·FAQ·JSON-LD 포함). ④ 공통 기준 notice 추가: 2026 요율, 국민연금 기준기간(2026-07~2027-06)과 2026년 1~6월 종전 상·하한(400,000/6,370,000원), 건강보험 상·하한 고시, 장기요양 2026년 11월분 비율 소수점 다섯째 자리 반올림(노인장기요양보험법 제9조제1항·부칙 제3조). ⑤ 2027년 빌드에서 장기요양 인상안(13.90%)은 시행령 공포 전이므로 현행 13.14%로 계산한다는 보류 안내 추가(계산값은 변경 없음). ⑥ 옛 2024 수치 `legal_master/insurance.yaml`, 비교 문서, 미러 테스트를 2026 기준으로 갱신. 비교 결과: `docs/reference_cases/four_insurances_2026.md`. 검증: `tests/test_four_insurances_cq17.py`, `tests/test_four_insurances_compute.py`, `tests/test_cq17_operating_js_regression.py`, `tests/test_d57_rate_schedule.py`.
- **비고 (2026-12-19, CQ-17-07):** `unemployment-benefit`을 고용보험법 제40·41·42·45·46·50조·별표1, 시행령 제68조제1항, 2026 최저임금 기준과 대조했다. 2026 상·하한(68,100원/66,048원)·60% 계산·하한 우선·2027 이직일 하한(68,480원)·별표1 일수·GT DRAFT 8건은 일치. **차이**: ① 별표1 오른쪽 열은 '50세 이상 및 장애인'인데 기존 JS는 `age >= 50`만 확인해 50세 미만 장애인이 낮은 일수를 받았다 → 선택 입력 `is_disabled` 추가, 장애인은 나이와 관계없이 50세 이상 열 적용. ② 상한 notice가 '고용노동부 고시'를 인용 → 시행령 제68조제1항으로 정정. ③ 60% 산정액을 '기초일액'으로 표기 → '평균임금의 60% 산정액'으로 정정. ④ 미충족·공통 notice에 18개월·피보험단위기간(제41조)·6개월=180일 근사치·비자발적 이직·고용센터 심사·이직일 현재 만 나이·장애인 열 안내 추가. ⑤ 2027 PENDING 계산값을 생성 JS에 하드코딩 → 레지스트리 `PENDING_PERIOD`로 단일화. ⑥ 본문·FAQ의 '3개월 일평균임금의 60%를 기초일액으로'·12개월 기한 제48조 인용·'실제 근로일수'·신청 사이트(ei.go.kr)를 공식 기준(기초일액의 60%, 제42조, 제41조, 고용24)으로 수정. ⑦ 2025 상수 미러 테스트를 2026 값과 새 로직으로 동기화. 비교 결과: `docs/reference_cases/unemployment_benefit.md`. 검증: `tests/test_unemployment_benefit_cq17.py`, `tests/test_unemployment_benefit_compute.py`, `tests/test_cq17_operating_js_regression.py`, `tests/test_d57_rate_schedule.py`.
- **비고 (2026-12-18, CQ-17-05):** `freelancer-tax-3p3`을 공식 기준과 대조해 수정했다. 기존 `Math.round(gross_income * 0.033)`을 소득세(지급액×3%)·지방소득세(소득세×10%) 각각 계산 후 10원 미만 절사(국고금 관리법 제47조)로 변경하고, 적용 범위(인적용역 사업소득 한정, 1,000원 미만도 원천징수)·2027-01-01 지급분 2.2% 인하 예정(국회 통과, 공포 전, 계산 미반영) notice를 추가했다. 비교 결과: `docs/reference_cases/freelancer_tax_3p3.md`. 검증: `tests/test_freelancer_tax_compute.py` 등 변경 범위 119 passed.
- **비고 (2026-12-19, CQ-17-03):** `annual-leave-remaining`을 근로기준법 제60조 제1·2·4항 기준과 대조했다. 경계값(0/1/6/11/12/24/35/36/60/252/300개월)과 25일 상한은 일치. **차이**: 1년 미만 구간이 `min(months_of_service, 11)`로 소수 개월을 그대로 일수로 계산해 0.5개월→0.5일, 6.5개월→6.5일이 나왔다. 1개월 미만은 발생하지 않으므로(제60조제2항) `full_months=floor(months_of_service)`로 수정하고 소수 개월 입력 시 내림 안내를 추가했다. 매월 개근·80% 출근 전제 안내와 초과 사용 시 취업규칙 확인 안내를 추가하고, 1년 이상 3년 미만 구간의 `_formula`가 제4항을 인용하던 것을 제1항만 인용하도록 정리했다. 테스트 머리말의 제1항·제2항 오인용도 정정했다. 비교 결과: `docs/reference_cases/annual_leave_remaining.md`. 검증: `tests/test_annual_leave_remaining_cq17.py`, `tests/test_annual_leave_remaining_compute.py`, `tests/test_cq17_operating_js_regression.py` 등 실행 결과 참조.
- **비고 (2026-12-19, CQ-17-02):** `annual-leave-allowance`을 근로기준법 제60조·제61조 기준과 대조했다. 계산식(일급 × 미사용 일수), 0·음수 `null`, 25일 초과 미절단+안내는 공식 기준과 일치. notice에 지급 기준(취업규칙 등에서 정한 통상임금 또는 평균임금, 제60조제5항)과 1년 미만 제2항 휴가의 사용 촉진 제외(제61조제1항)를 보강했다. 본문의 잘못된 인용("평균임금이 더 높으면 평균임금 지급", 제2조 제2항)을 제60조제5항 기준으로 수정하고, 2027-06-10 시행 개정(법률 제21784호)의 조항 번호 이동(제5항→제6항)을 안내에 추가했다. 테스트 머리말의 제36조 오인용도 제60조제7항·제61조로 정정했다. 비교 결과: `docs/reference_cases/annual_leave_allowance.md`. 검증: `tests/test_annual_leave_allowance_cq17.py`, `tests/test_annual_leave_compute.py`, `tests/test_cq17_operating_js_regression.py` 등 실행 결과 참조.
- **비고 (2026-12-18, P0 구현):** 재평가 상위 3개 계산기를 공식 기준에 맞춰 수정했다. ① `weekly-holiday-allowance`: 4주 총 근로시간 선택 입력(4주 평균)과 주 40시간 상한, 2026년 최저임금 10,320원 반영, 출력 키 `weekly_holiday_pay` 정합. ② `육아휴직_급여_계산기`: 2025-01-01 개편(일반 1~3개월 100%·250만, 4~6개월 100%·200만, 7개월~ 80%·160만, 하한 70만; 6+6 제95조의3) 반영, 자녀 개월 수·부모 모두 사용 입력은 차단 없이 notice만 추가. 본문·FAQ·`content_ssot`도 2025 개편 기준으로 갱신. ③ `자동차_취등록세_계산기`: 취득가액 50만원 이하 미부과(지방세법 제17조), 경차·친환경 감면 중복 시 큰 감면 하나만 적용(제180조), 감면 일몰일 반영. CQ-17 회귀·계약·운영 JS 테스트와 전체 테스트 결과는 변경 보고 참조.
- **비고 (2026-12-14, 상태 변경 없음):** 법정 계산기 4종에 독립 기준 구현(`modules/statutory_reference.py`)과 Ground Truth를 추가하고 생성기·배포본 JS를 대조하는 테스트를 CI에 넣었다(P1-6 `1a736b6` PR #13, D52 `b75912b` PR #14, D57 `f088382` PR #15, D66 `b5dce2b` PR #16). 결과: 퇴직금 1년 판정(365일 → 달력 1년) 결함을 생성기에서 수정(D52), 배포본은 배포 동결로 옛 판정 유지 — SP-06·SP-08 strict xfail. 우선순위 목록 승인은 아직 없다.

### CQ-20 Engine-Driven Content
- **목적:** 계산기 본문·FAQ·예제의 수치를 엔진 실행 결과로 채우고, 저장 전 불일치를 검출한다(CQ-11 확장, 로드맵 9.1 원칙 11).
- **상태:** BLOCKED · **선행:** CQ-07, CQ-11 · **승인 필요:** 예
- **재사용 후보:** `modules/factory/content/` (ContentPackage·WorkedExample·ContentTemplate) — CQ-23 판정 후
- **완료 기준:** 예제 수치가 엔진 결과와 다르면 저장 전 검출됨을 테스트로 증명
- **진행 (2027-01-01):** 1단계는 AP-8.8(PR #132)로 완료. AP-8.3에서 새 구조 페이지의 차단, 저장 전 비교, 숫자 자동 채움을 구현(병합 전). 옛 화면 8개의 예시 파일은 AP-9.1에서 본문을 다시 쓸 때 함께 만든다.
- **설계 확정 (2026-12-23. 1단계 AP-8.8, 2·3단계 AP-8.3):** [CQ-20_본문_예시_검증_설계.md](CQ-20_본문_예시_검증_설계.md)
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **다음 작업 ID:** CQ-15

### CQ-21 Release Manifest와 배포 경로 단일화
- **목적:** 배포마다 구성요소 버전(spec·evidence·parameter·engine·content·validation)을 기록하고, 승인 확인 없이 배포되는 경로를 정리한다(H-NEW-03, 로드맵 9.1 원칙 12).
- **상태:** BLOCKED · **선행:** CQ-09 · **승인 필요:** 예
- **현재 사실 (2026-10-11):** FastAPI `deploy_calculator`는 승인 해시 확인. GitHub Actions `deploy.yml`은 master push의 `_site/**`·`modules/**` 변경으로 배포하며 CI·승인과 연결되지 않음.
- **갱신 (2026-10-12, 커밋 `f5ae296`):** 임시 조치로 배포 동결 적용 — `deploy.yml`에서 `modules/**` 트리거 제거, 업로드 전 계산기 파일 기준선 가드 추가, 서버 동결 플래그(P1·P2·P7 차단). 이는 동결 장치이며 이 Todo의 manifest·승인 결속(P0 설계 M1~M3) 구현을 대신하지 않는다. 승인은 여전히 in-memory(재시작 시 소실, 감사 기록 없음).
- **재사용 후보:** `modules/factory/release/` (VersionBundle·ReleaseManifest·Validator) — CQ-23 판정 후
- **완료 기준:** manifest 기록 + 승인 없는 배포 경로 차단(또는 명시적 예외) 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **다음 작업 ID:** CQ-14, CQ-15

---

## Factory 설계 정합화 (FD-01 ~ FD-10, 2026-10-25 신설)

- 근거: CALCMATE-FACTORY-DESIGN-REVIEW-01(PARTIAL_REDESIGN_RECOMMENDED), CALCMATE-FACTORY-DESIGN-REVIEW-02-SSOT-RECONCILIATION-01, 승인 기록 CALCMATE-ROADMAP-TODO-RECONCILIATION-01(2026-10-25 사용자 승인). 로드맵 [10절](계산기_품질강화_로드맵.md)의 R1~R6 단계와 대응한다. 내용은 사용자 제공 보고와 Notion 기록 기준이며 독립 재검증이 아니다.
- 기존 CQ 번호와 상태는 유지한다. FD 항목은 기존 CQ를 대체하지 않고, 상태는 위 [상태 정의](#상태-정의)의 6종을 정식 상태로 쓴다. "작업 분류"는 보조 표기(READY_TO_DESIGN / READY_TO_IMPLEMENT / IN_PROGRESS / VERIFY / BLOCKED / HOLD / DEFERRED / DONE_WITH_EVIDENCE)이며 READY_TO_IMPLEMENT는 선행 승인과 증거가 확인된 경우에만 쓴다. 현재 READY_TO_IMPLEMENT인 항목은 없다.
- 모든 FD 항목 공통 금지: 코드·테스트·Registry·GT·Evidence 파일 수정, 테스트·빌드·설치, Git stage/commit/push, 배포, `DEPLOY_FREEZE` 해제, 서비스 재시작·운영 접근. 방향 기록을 구현 승인으로, 미결정 정책을 확정으로 취급하지 않는다. 모든 FD 항목의 허용 범위는 읽기 전용 조사와 문서·결정안 작성이며, 문서 파일 반영과 Notion 기록은 항목별 승인 후에만 한다.

| ID | 작업명 | 상태 / 작업 분류 | 우선순위 | 근거 | 선행 | 완료 판정 기준 | 사용자 결정 | 다음 실행 작업 |
|---|---|---|---|---|---|---|---|---|
| FD-01 | 결정 식별자 계보 정리표(CQ-18 DEC·PC·Q / Evidence D-01~D-08 / 개정 C D1~D7 / CQ-22 Q1~Q6·D1~D6) | READY / READY_TO_DESIGN | 1 | REVIEW-02 6.4: 같은 번호가 서로 다른 목록 | — | 계보별 ID·내용·상태·출처가 한 표에 정리됨 | 불필요 | 정리표 초안 작성(문서 반영은 승인 후) |
| FD-02 | Factory 게이트 수 12/13/14 불일치 정합 | READY / READY_TO_DESIGN | 2 | 코드: `GATE_REGISTRY` 정적 13개(HEAD 동일) + 지연 등록 `ApprovalGate`; Notion MVP 12개; CQ-23 12+1 | — | 문서별 표기를 코드 사실과 대조한 정합안 | 불필요 | 문서별 표기 위치 목록화 |
| FD-03 | DEC-06 게이트 필수성·ERROR/SKIPPED/NOT_APPLICABLE 매핑 결정안 | READY / READY_TO_DESIGN | 1 | PC-06·PC-07 방향 승인(설계 한정), Q1 방향 승인, Q2 PENDING, Q3 조건부, Q4 PENDING(DEC-06 의존); 코드 `is_critical_fail()`은 CRITICAL FAIL만 인정 | FD-01 | Spec별 필수/선택/조건부 게이트 분류와 상태 매핑이 사용자 결정 가능한 형태로 정리 | 필요 | 결정 패키지(FD-10)에 포함 |
| FD-04 | READY 승격 완전 조건·승인 버전 결속 결정안 | READY / READY_TO_DESIGN | 1 | `promote_to_ready`는 체크리스트·Mode A 확정·법률 분류만 확인, Evidence·GT·엔진 비교·게이트 결과·승인 대상 버전 결속은 미확인; CQ-22 통합 설계서는 DESIGN DRAFT 미승인 | FD-03 | READY 필요·충분조건 문서와 승인 버전 결속 방식 | 필요 | 결정 패키지(FD-10)에 포함 |
| FD-05 | 기존 READY 7개 계산기 재검증·차단 정책 | HOLD / HOLD | 3 | 개정 C §8·D5 BLOCKED_PENDING_DECISION: 상태 자동 변경 금지, 조기 반환으로 승격 게이트를 거치지 않음 | FD-04 | 재검증 방식(읽기 전용 감사 / build 차단 / HOLD 전환) 결정 | 필요 | 결정 대기. 운영 영향이 있어 `DEPLOY_FREEZE` 해제와 무관하게 별도 승인 |
| FD-06 | Tier 3체계 대응표·Risk/Complexity 원천 결정안 | READY / READY_TO_DESIGN | 2 | 개정 C D2·D3: Registry 숫자 tier / Contract `TierN-X` / Factory `S/C/R` 대응 없음, risk·complexity 원천 없음 | FD-01 | 대응표와 원천 후보가 비교표로 정리 | 필요 | 결정 패키지(FD-10)에 포함 |
| FD-07 | Evidence 연결 설계(출처·시행일·스냅샷·검증 이력·승인 기록, 근거 없는 계산기 처리) | BLOCKED / BLOCKED | 2 | 레지스트리 `evidence_ref` 0건, `legal_master` 시행일 필드 0건; Factory `evidence/` 모델은 운영 미연결; D-01~D-08 방향은 SSOT-01 기록, 구현 미승인; B+ 모델과 v1.x 설계의 권위 관계 미확인 | FD-06, FD-08, OD-01(Loan 공식 출처) | 설계안 승인(구현 승인과 별개) | 필요 | FD-08 완료 후 재평가 |
| FD-08 | Evidence D-01~D-08 원본 승인 기록·R1–R13 원문 확보 | VERIFY / VERIFY(EVIDENCE_REQUIRED) | 2 | REVIEW-02: 방향은 확인, 원본 승인 기록·번호 목록 원문 미확인(`NOT_FOUND_IN_SEARCHED_SCOPE`) | — | 원문 위치·날짜·승인 문구가 확인되거나 부재가 명시적으로 기록됨 | 불필요 | Notion 해당 페이지 열람(읽기 전용) |
| FD-09 | CQ-22 개정 C·통합 설계서, CQ-23 REUSE/ADAPT, CQ-05 미커밋 구현의 승인 상태 확인 | VERIFY / VERIFY | 3 | 설계서 두 건 `DESIGN DRAFT — 미승인`; CQ-23 승인 대기; CQ-05는 일반 위임 아래 작성되어 TODO 범위와 충돌 | — | 항목별 승인됨/미승인/철회가 기록으로 확인됨 | 필요 | 승인 의사 확인 질문 정리 |
| FD-10 | 통합 정책 결정 패키지(FD-03·04·06·07 묶음) | HOLD / HOLD | 1 | 지시서 §8 | FD-01~FD-04, FD-06 | 사용자 결정이 한 번에 가능한 질문 묶음 | 필요 | 선행 완료 후 제출 |

**유지되는 미결정(자동 확정 금지):** DEC-06 게이트 필수성·ERROR/SKIPPED/NOT_APPLICABLE 매핑 · READY 승격 완전 조건과 승인 버전 연결 · 기존 READY 7개 재검증 · 3체계 Tier 대응표와 Risk/Complexity 원천 · Evidence D-01~D-08 원본 승인 근거와 R1–R13 원문 · CQ-22 설계서·CQ-23 REUSE/ADAPT 승인 상태 · 게이트 수 12/13/14 불일치 · 독립 GT와 Loan 공식 출처 미확보(OD-01 NOT SECURED, GT6~GT8 기존 상태 보존, 반올림 확정 전 mortgagemath 적용 보류) · CQ-18 진입 조건 C18-1~C18-6 UNRESOLVED.

## 통합 아키텍처 v1 (ARCH, 2026-12-16 신설)

- 근거: [통합 아키텍처 v1](계산기_통합아키텍처_v1.md) (D173 아키텍처 조사, D174 간소화 인벤토리, law-rate-engine 조사). 사용자 승인 D175(문서 등록), D177(요율 엔진 1단계).
- 상태는 위 [상태 정의](#상태-정의)의 6종을 쓴다. 각 항목의 착수는 별도 승인이 필요하다. 이 등록은 구현 승인이 아니다.
- **기존 CQ와의 관계:** ARCH-S1은 CQ-11·CQ-20(엔진 기반 예시·콘텐츠)의 실행 경로, ARCH-S4는 CQ-21·CQ-13(Release Manifest·적용일 버전)과 CQ-18(Spec 확장)의 실행 경로다. CQ-11·20·21·13·18의 상태는 바꾸지 않는다(BLOCKED 유지). 기존 선행 조건(CQ-04/07/09)을 ARCH 기준으로 조정할지는 사용자 결정 사항이다.
- 공통 원칙: 2027-01-01 전환(P3) 배포 전에는 계산 코드 리팩터링을 시작하지 않는다. 구조 이동(S3·S5)의 완료 조건은 생성 산출물 바이트 동일 + 기존 테스트 통과다.

| ID | 작업명 | 상태 | 선행 | 관련 | 완료 기준 |
|---|---|---|---|---|---|
| ARCH-S0 | 아키텍처·계약·간소화 인벤토리 문서화, TODO 등록, 주석 정정 | IN_PROGRESS (D175 PR) | — | — | 문서 PR 병합 |
| ARCH-S0.5 | 미사용 경로 제거: `calculator_wp_publish`+테스트, DB 직접 수정 스크립트 11개, `scripts/` 참조 0 파일 묶음별 검토 | READY (승인 필요) | — | — | 테스트 통과, `_site` 불변, 묶음별 사용 여부 근거 기록 |
| ARCH-R1 | 요율 엔진 1단계: law-rate-engine E2-NP → `engines/rates/np/` 이관 | IN_PROGRESS (D177 PR) | — | 로드맵 E2 | 원본·이관본 테스트 결과 동일, PR 병합 |
| ARCH-R1b | law-rate-engine 원본 저장소 삭제 | BLOCKED | ARCH-R1 병합 | — | 압축 보관본 복원 확인 후 사용자 승인 |
| ARCH-S1 | `example_builder` 계산부를 운영 JS node 실행으로 교체 (대표 입력값 유지) | BLOCKED | P3 전환 완료 | CQ-11, CQ-20 | 실업급여 예시 불일치 해소, 기존 테스트 통과, `_site` 불변 |
| ARCH-S2 | status 계약 + FAQ/CTA 단일 데이터 파일 | BLOCKED | ARCH-S1 | — | 계산기별 재빌드·화면 검증, CTA/FAQ 일관성 테스트 |
| ARCH-S3 | 하드코딩 표 데이터화, 레지스트리 중복 키 정리(충돌 11건), `calculator_pipeline` 위젯 조립 제거 | BLOCKED | ARCH-S2 | — | 산출물 바이트 동일 |
| ARCH-S4 | CalculationSpec·ExplanationPackage·ReleaseManifest 생성, 조립 단계 호환성 검사(불일치 시 게시 보류) | BLOCKED | ARCH-S1, ARCH-S3 | CQ-21, CQ-13, CQ-18 | 게이트 테스트, 보류 동작 확인 |
| ARCH-S5 | `_compute_js` 계산기별 엔진 모듈 분리 (한 번에 하나) | BLOCKED | ARCH-S3 | — | 계산기마다 산출물 바이트 동일 |
| ARCH-S6 | 설명 엔진 독립 실행 (AI 작성이 Spec을 입력으로) | BLOCKED | ARCH-S4 | — | 콘텐츠 게이트 통과 |
| ARCH-R2 | 요율 엔진 확장: 공통 기록 형식 + 구직급여·장기요양·최저임금 → 건강·고용·세금 | BLOCKED | ARCH-R1 | — | 항목별 관보·법령 대조 기록과 테스트 |
| ARCH-R3 | 요율 수집 자동화 L1·L2 (감지·추출, 알림만) | BLOCKED | ARCH-R1, D178 사전 조사 | 로드맵 E3 | 감지 결과가 기존 기록과 일치, 운영 값 변경 0 |
| ARCH-R4 | 요율 수집 자동화 L3·L4 (교차 대조, 후보 PR 생성, 사람 채택) | BLOCKED | ARCH-R3 | 로드맵 E4 | 불일치 시 정지 확인, PR만 생성 |
| ARCH-X1 | `deploy.yml`(GitHub Pages 보조 배포) 제거 또는 수동 실행 전환 | HOLD (사용자 결정) | — | — | 결정 기록, GitHub Pages 설정 확인 |
| ARCH-X2 | 4대보험 끝수 처리 정합 (국민연금 기준소득월액 천원 미만·보험료 10원 미만 버림 누락 확인) | BLOCKED | D176 조사 | — | 법정 근거 확인, GT 추가, P3 전 별도 PR |

## 변경 이력

| 일시 (UTC) | Todo | 이전 → 이후 | 근거 |
|---|---|---|---|
| 2026-10-10 | 전체 | (신규) | CALCMATE-CALCULATOR-QUALITY-DOCS-SETUP-01 초기 작성. CQ-01·05·06은 기존 READ-ONLY 감사의 증거로 VERIFY, CQ-02·03 READY, 나머지 BLOCKED |
| 2026-10-10T06:40Z | CQ-01 | VERIFY → PASS | CQ01-CQ03-01: 재측정 결과가 기록과 전부 일치, 추적 상태 확인 |
| 2026-10-10 | CQ-03 | READY → VERIFY | CQ01-CQ03-01: 정적 조사·산술 검산 완료(런타임 미검증). GT6 기대값 불일치 신규 발견 |
| 2026-10-10 | CQ-02 | READY 유지 | 승인 전 필요한 결정 3건 추가(JS 출처, Loan tolerance 해석, 판정 제외 목록) |
| 2026-10-10T07:06Z | CQ-02 | READY → VERIFY | CQ02-TODO-UPDATE-01: CQ02-JS-PARITY-TEST-01 완료 보고(4 passed) 기록. 독립 재실행 아님 |
| 2026-10-10T07:06Z | CQ-04 | BLOCKED 유지 | CQ-02 부분 결과 기록, Loan 허용오차 정책 미확정을 후속 과제로 명시 |
| 2026-10-10T07:06Z | CQ-10 | BLOCKED 유지 (조사 대기) | 대상 GT6~GT8로 명시, 조사 항목 5개 추가 |
| 2026-10-10T07:06Z | CQ-12 | BLOCKED 유지 (설계 대기) | 반올림·허용오차 계약 최소 검토 항목 6개 추가 |
| 2026-10-11T11:17Z | CQ-01 | PASS 유지 | CQ04-STATIC-EVIDENCE-AND-DOC-CORRECTION-01: 재측정 항목 추가(modified 15 / untracked 312 / digest `ca53c0a6…`, 기존 dirty 4개 해시 유지). 과거 측정·판정은 수정하지 않음 |
| 2026-10-11T11:20Z | CQ-03 | VERIFY 유지 | 같은 작업: 부동산 Contract formula ↔ test_cases 불일치 "5건 중 4건" → "5건 모두"로 정정(현재 Contract 파일 직접 산술). 법령 정확성·기대값 출처는 미검증, CQ-02 재실행 없음 |
| 2026-10-11T11:20Z | CQ-04 | BLOCKED 유지 | 같은 작업: 기대값 없는 계산기 목록(A)·판정 불가 사례 목록(B) 정적 작성. ③ 기존 테스트 회귀 미확인으로 완료 기준 미충족 |
| 2026-10-11T14:00Z | CQ-18~CQ-23 | (신규) | 사용자 지시로 로드맵 9절(Factory 최종 아키텍처 정렬 보강) 추가와 함께 등록. CQ-18·19·20·21 BLOCKED, CQ-22 READY(실행 승인 필요), CQ-23 READY(결정 필요). 기존 CQ-01~17 상태 변경 없음 |
| 2026-10-12T08:05Z | CQ-22 | READY → VERIFY | 격리 러너 v3/v4/v5 실행 기록(위반 0·운영 접근 0·기준선 불변). PASS는 사람 확인 후 |
| 2026-10-12T08:05Z | CQ-04 | BLOCKED → VERIFY | 사용자 결정 D1=A·D2=A·D3=B·IRP 폐기 반영, 완료 기준을 D3=B로 조정, HEAD `fae11676` 262 PASS(v5)를 제한된 회귀 증거로 기록. PASS는 사람 확인과 선행 CQ-02·03 PASS 후. 사용자 TODO 반영 승인(D5) |
| 2026-10-12T08:05Z | CQ-02·CQ-03 | VERIFY 유지 | 증거 검토(CQ02-CQ03-EVIDENCE-REVIEW-01): 둘 다 PARTIAL_EVIDENCE. CQ-02 테스트 파일·Loan GT JSON은 untracked이고 dirty `modules/factory/engine`을 import, 독립 재실행 없음. CQ-03 코드 인용은 현재 파일과 일치(운영 runtime import 0건, CI 스크립트는 사용) |
| 2026-10-12T08:05Z | CQ-21 | BLOCKED 유지 | 배포 동결(`f5ae296`) 사실 추가. manifest 구현을 대신하지 않음 |
| 2026-10-13T03:42Z | CQ-18 | HOLD 유지 | COUNT-INTEGRITY-EXCEPTION-AND-CLOSE-03: 종합 상태 HOLD, U-01~U-04 UNRESOLVED, D1~D6 결정 미완료. 감사 범위 종료와 품질 문제 해결 완료 구분. 미해결 항목 PASS로 변경하지 않음 |
| 2026-10-13T03:42Z | 전체 | PARTIAL 기록 | PROJECT-DOCUMENTATION-AND-HANDOFF-INVENTORY-01: 결과 PARTIAL. CALCMATE-CURRENT-STATE.md 최신성 문제, docs/archive/README_CURRENT.md 최신성 문제, AGENT_HANDOFF.md 미확인 기록. 독립 검증 불충분한 내용은 확정 사실로 기록하지 않음. 누락 문서 신규 생성 안 함 |
| 2026-10-13T03:27Z | CQ-04 | 모순 조사 | DOCUMENT-STATUS-DISCREPANCY-READONLY-01: TODO 내부 VERIFY 표기와 본문 BLOCKED 유지 충돌 사실 기록. 로드맵 CQ-04 상태 미명시는 내부 충돌과 구분. 읽기 전용 조사는 정정/회귀 완료로 취급하지 않음 |
| 2026-10-13T03:33Z | CQ-04 | BLOCKED 정정 | CQ04-STATUS-DOCUMENT-CORRECTION-01: 상태 VERIFY → BLOCKED 정정. 정정 사유: 회귀 검증 미완료. 요약 표와 본문 상태 일치 정정. 작업 결과 PASS는 문서 정정 작업의 PASS. 실제 회귀 검증 완료 아님. BLOCKED 유지 |
| 2026-10-13T03:42Z | CQ-18 | HOLD 유지 | COUNT-INTEGRITY-EXCEPTION-AND-CLOSE-03: 종합 상태 HOLD, U-01~U-04 UNRESOLVED, D1~D6 결정 미완료. 감사 범위 종료와 품질 문제 해결 완료 구분. 미해결 항목 PASS로 변경하지 않음 |
| 2026-10-13T03:42Z | 전체 | PARTIAL 기록 | PROJECT-DOCUMENTATION-AND-HANDOFF-INVENTORY-01: 결과 PARTIAL. CALCMATE-CURRENT-STATE.md 최신성 문제, docs/archive/README_CURRENT.md 최신성 문제, AGENT_HANDOFF.md 미확인 기록. 독립 검증 불충분한 내용은 확정 사실로 기록하지 않음. 누락 문서 신규 생성 안 함 |
| 2026-10-13T03:27Z | CQ-04 | 모순 조사 | DOCUMENT-STATUS-DISCREPANCY-READONLY-01: TODO 내부 VERIFY 표기와 본문 BLOCKED 유지 충돌 사실 기록. 로드맵 CQ-04 상태 미명시는 내부 충돌과 구분. 읽기 전용 조사는 정정/회귀 완료로 취급하지 않음 |
| 2026-10-13T03:33Z | CQ-04 | BLOCKED 정정 | CQ04-STATUS-DOCUMENT-CORRECTION-01: 상태 VERIFY → BLOCKED 정정. 정정 사유: 회귀 검증 미완료. 요약 표와 본문 상태 일치 정정. 작업 결과 PASS는 문서 정정 작업의 PASS. 실제 회귀 검증 완료 아님. BLOCKED 유지 |
| 2026-10-13T03:34Z | CQ-18 | HOLD 유지 | COUNT-INTEGRITY-EXCEPTION-AND-CLOSE-03: 종합 상태 HOLD, U-01~U-04 UNRESOLVED, D1~D6 결정 미완료. 감사 범위 종료와 품질 문제 해결 완료 구분. 미해결 항목 PASS로 변경하지 않음 |
| 2026-10-13T03:35Z | 전체 | PARTIAL 기록 | PROJECT-DOCUMENTATION-AND-HANDOFF-INVENTORY-01: 결과 PARTIAL. CALCMATE-CURRENT-STATE.md 최신성 문제, docs/archive/README_CURRENT.md 최신성 문제, AGENT_HANDOFF.md 미확인 기록. 독립 검증 불충분한 내용은 확정 사실로 기록하지 않음. 누락 문서 신규 생성 안 함 |
| 2026-10-13T03:27Z | CQ-04 | 모순 조사 | DOCUMENT-STATUS-DISCREPANCY-READONLY-01: TODO 내부 VERIFY 표기와 본문 BLOCKED 유지 충돌 사실 기록. 로드맵 CQ-04 상태 미명시는 내부 충돌과 구분. 읽기 전용 조사는 정정/회귀 완료로 취급하지 않음 |
| 2026-10-13T03:33Z | CQ-04 | BLOCKED 정정 | CQ04-STATUS-DOCUMENT-CORRECTION-01: 상태 VERIFY → BLOCKED 정정. 정정 사유: 회귀 검증 미완료. 요약 표와 본문 상태 일치 정정. 작업 결과 PASS는 문서 정정 작업의 PASS. 실제 회귀 검증 완료 아님. BLOCKED 유지 |
| 2026-10-21 | CQ-02 | VERIFY 유지 (증거 추가) | CQ23-NEXT-STEP-23·25·26: 독립 재실행 4 passed, test_cases Git 이력, BMI(CDC 산식)·부동산(별표 1) 5+5건 독립 재산출 전부 일치. 완료 기준 전 항목 증거 확보 — PASS 전환은 사람 확인 후 |
| 2026-10-21 | CQ-02 | VERIFY → PASS (제한 범위) | CALCMATE-CQ23-DECISION-01: 사용자 선택지 A 명시 승인(2026-10-21) — Loan GT1–GT5 관찰 전용, 공식 집계·정확성 입증 제외, 독립성·정확성은 CQ-10/CQ-19 추적. 근거 CQ23-NEXT-STEP-23·25·26. 2026-10-19 Notion HOLD 결정(CQ05-CQ02-HOLD-DECISION-01, 이 TODO에 미반영이었음)을 이 승인으로 해제. 범위: parity/evidence scope 한정, 전체 품질 PASS 아님. GT6–GT8 HOLD, IRP v2 제외, 부동산 formula 충돌(CQ-18) 유지 |
| 2026-10-21 | CQ-03 | VERIFY 유지 (증거 추가) | CQ23-NEXT-STEP-30: 정적 인용을 현재 working tree에서 재확인(줄 번호 이동만, 동작·운영 import 0건 동일). CQ-23 제안(Runner REUSE)과의 차이 기록. PASS는 사람 확인 후 |
| 2026-10-21 | CQ-04 | BLOCKED 유지 (요약표 정정) | CQ23-NEXT-STEP-30: 요약표 VERIFY 표기를 2026-10-13 정정 결정대로 본문 BLOCKED와 일치. 남은 차단: CQ-03 사람 확인, 회귀 증거 기준 커밋(`fae11676` vs 현재 `1915c51`) 결정, CQ-04 사람 확인 |
| 2026-10-21 | CQ-03 | VERIFY → PASS (제한 범위) | CQ23-NEXT-STEP-32 사용자 결정 1·3: REUSE/DEFER 판정 유지, `QualityGateRunner` = DEFER, CQ-23 REUSE 제안 미승인 유지. 조사·판정 완료이며 구현·운영 준비·전체 품질 PASS 아님 |
| 2026-10-21 | CQ-04 | BLOCKED 유지 (선행 조건 충족) | CQ23-NEXT-STEP-32 결정 2: HEAD `1915c51` 격리 회귀 1회 — 262 PASS / 0 FAIL / 0 ERROR / 0 SKIP, 위반 0, 저장소·보호 상태 불변. 선행 조건(CQ-02·CQ-03 PASS, 현재 HEAD 회귀 증거) 충족. CQ-04 PASS는 사람 확인 후 |
| 2026-10-21 | CQ-04 | BLOCKED → PASS (제한 범위) | CQ23-NEXT-STEP-34 사용자 승인: NEXT-STEP-33 원본 증거 대조로 D3=B 완료 기준 ①~⑥ 충족. 범위는 D3=B·제한 CQ-02/CQ-03·HEAD `1915c51` 회귀(262 PASS, 테스트 기대값 일치)에 한정 — 계산 정확성·GT 독립성 PASS 아님, `QualityGateRunner` = DEFER 유지. 같은 작업에서 본문 상태 문구 정정, B-4 갱신(공식 출처 확인/제품 규격/미해결 구분), 증거 보존 복사(`CalcMate_evidence\CQ23_CQ02-CQ04_evidence_2026-10-21\`, 189/189 일치) |
| 2026-10-24 | CQ-22 | VERIFY (TODO) / HOLD (Notion) → PASS — LIMITED SCOPE | CALCMATE-CQ22-LIMITED-PASS-PROMOTION-01 사용자 지시. 근거 NODE-PERMISSION-CLOSE-02 + EVIDENCE-VERIFY-01(`EVIDENCE VERIFIED — LIMITED SCOPE`). 범위는 Node 권한 검증에 한정 — 전체 원본·운영 경로 접근 차단·OS 격리·Node 외부 프로세스 경계 UNVERIFIED, Docker STEP 6–21 DEFER, `DEPLOY_FREEZE` ACTIVE 유지 |
| 2026-10-25 | 전체 (FD-01~FD-10 신설) | (신규) — 기존 CQ 상태 변경 없음 | CALCMATE-ROADMAP-TODO-RECONCILIATION-01(사용자 승인 2026-10-25), CALCMATE-FACTORY-DESIGN-REVIEW-01/02 반영. FD 절 신설, CQ-05·06·07·22·23 비고 추가, 후속 작업 상태 갱신. CQ-05 VERIFY·CQ-07 BLOCKED·CQ-22 PASS(제한)·CQ-23 READY(결정 필요) 유지. 로드맵 3.1 주석·8절 행·9.6b·9.7·10절 추가. 코드·테스트·Registry·GT·Evidence 변경 없음 |
| 2026-12-13 | CQ-05 | VERIFY 유지 (구현·커밋 증거 추가) | 단계 A·B(사용자 승인): 공통 Build QA 게이트, 재빌드 게이트 통일, AI_02 테스트 정책 3 정합, 커밋 e5577c3·5233ded·fdc285d(미push). 격리 추출본 테스트 PASS. PASS 승격은 사용자 결정 대기. 운영 절차 `운영재개_런북.md` 신설 |
| 2026-12-13 | CQ-05 | VERIFY → PASS (제한 범위) | 사용자 승인 D3. 범위: 단일 Build·전체 재빌드 트리거의 공통 QA 게이트. 계산기별 재빌드 QA·Tier2-B·Step 8 인라인 요율 제외. CI 미실행(미push) |
| 2026-12-14 | CQ-12 | BLOCKED (설계 대기) → READY | 상태 정의 정정: 선행 CQ-04가 2026-10-21 제한 범위 PASS로 충족돼 BLOCKED(선행 미충족)가 맞지 않음. 설계는 미착수, 실행은 승인 후. |
| 2026-12-14 | CQ-05 | PASS (제한 범위) 유지 (증거 추가) | 범위 밖이던 계산기별 재빌드 QA(P0-1 `ae51bbc` PR #11)·날짜형/Tier2-B 실제 검사(D42 `49c79fc` PR #12) 구현·병합, CI 통과. 범위 확장 여부는 사용자 확인 대기. |
| 2026-12-14 | CQ-13 | BLOCKED 유지 (관련 구현 기록) | 레지스트리 `rate_schedule`(2027 요율, PR #15 `f088382`)·연말정산 `tax_year`(PR #16 `b5dce2b`). 선행 CQ-09 미충족, `legal_master` 스키마·만료 차단 테스트 없음. |
| 2026-12-14 | CQ-17 | BLOCKED 유지 (증거 추가) | 법정 계산기 4종 독립 기준 구현 + GT + 생성기·배포본 JS 대조 CI(PR #13~#16), 퇴직금 1년 판정 결함 생성기 수정(D52). |
| 2026-12-14 | CQ-05 | PASS (제한 범위) 유지 — 범위 확장 | 사용자 "CQ-05 범위 확장: 승인": 계산기별 재빌드 QA(P0-1)·날짜형/Tier2-B 실제 검사(D42) 포함. Step 8 인라인 요율은 범위 밖 유지. |
| 2026-12-14 | CQ-12 | READY → VERIFY | D71~D75=A 승인. 계약 문서·경계값 테스트 12 PASS·출력 변화 목록 작성, 계산기 출력 변경 없음. PASS는 사용자 확인 후. |
| 2026-12-14 | CQ-12 | VERIFY → PASS (제한 범위) | 사용자 확정(Python 반올림·GT 허용오차는 후속). 같은 날 D78로 Python 반올림 교체·4대보험 허용오차 1원 축소(`bc51a06`·PR #19로 커밋), Loan 재산정 DEFER. |
| 2026-12-15 | CQ-11 | BLOCKED 유지 (실사례 등록) | 실사례 CQ24-D2 등록: 대출 계산기 본문 "계산 예시"·FAQ 1곳의 수치가 엔진 결과와 불일치, calcmate.kr 공개 페이지 노출 확인(D138). 정정·배포는 별도 승인. |
| 2026-12-15 | CQ-11 | BLOCKED 유지 (실사례 정정 완료) | CQ24-D2 정정·배포 완료(D142~D144): PR #36 병합 `d265d0f`, Cloudflare Pages 운영 배포, 공개 응답 해시 3개 커밋과 일치. 저장 전 검출 게이트(완료 기준)는 미구현으로 상태 변경 없음. |
| 2026-12-16 | ARCH-S0~S6, R1~R4, X1·X2 | (신규) | D175: 통합 아키텍처 v1 등록. S0·R1 IN_PROGRESS(각 PR), S0.5 READY, X1 HOLD, 나머지 BLOCKED. CQ-11·13·18·20·21 상태 변경 없음 |
| 2026-12-16 | ARCH-X2 | (신규, BLOCKED) | law-rate-engine 조사 중 발견: 4대보험 계산기 국민연금이 끝수 처리 없이 계산됨(월급 2,345,678원 → 111,419.705원, 법정 규칙 적용 시 111,380원). 근거 확인은 D176 |
| 2026-12-17 | CQ-06 | VERIFY → PASS (제한 범위) | 사용자 "진행해줘" 승인. 원본 저장소 실행 완료: `tests/test_registry_loader_type_safety.py` 32 passed / 0 failed / 1 warning (2.91s). 운영 레지스트리 10개 무변경. 코드·테스트 변경 없음(상태 기록만). 커밋·push·CI 완료(fc14da4, CI success) |
| 2026-12-18 | CQ-10, CQ-13 | BLOCKED → APPROVED (사용자 승인) | 사용자 지시: Approve CQ-10 and CQ-13 to unblock them. deploy freeze LIFTED (2026-12-18). 실제 작업은 미착수. |
| 2026-12-18 | CQ-10 | APPROVED → VERIFY (독립 산술 검증) | GT6/GT7/GT8 Decimal 검증 완료, 3건 TP-B CONSISTENT. 기록: CQ-10_GT6-8_INDEPENDENT_ARITHMETIC_VERIFICATION.md. independent_loan.py TP-B vs GT TP-B 불일치 발견. GT 파일 미수정. |
| 2026-12-18 | CQ-10 | VERIFY (독립 검증) → VERIFY (TP-B/TP-B 조정) | independent_loan.py TP-B→TP-B, semantics 주석 정정, tests/test_cq10_tp_reconciliation.py 2 passed. |
| 2026-12-18 | CQ-10 | VERIFY → PASS (사람 확인) | GT6/GT7/GT8 TP-B CONSISTENT, independent_loan.py TP-B, tests/test_cq10_tp_reconciliation.py 2 passed + test_loan_ground_truth_v2.py 24 passed. GT 파일 미수정. |

## 후속 작업 상태

(2026-12-14 추가 — 품질강화 PR #11~#16 병합 후 남은 항목. 아래 2026-10-25 목록은 그대로 둔다.)

- **공식 확정 대기(HOLD):** 2027 구직급여 상한·하한, 2027 고용보험 근로자 요율 — 확정 공포 확인 후 `rate_schedule` 추가
- **배포 동결 해제 후:** 재빌드·배포하면 P1-6 테스트의 배포본 불일치 목록(SP-06·SP-08)과 `DEPLOYED_RATE_DATE`를 갱신
- **연말정산 2027 귀속 전환:** 2027 정산기 종료 + 2026 세법 개정 확정 후 `tax_year`·세율표를 수동 갱신(D65-A)
- **콘텐츠:** 2026 표기(SEO 제목, content_ssot 값, 시급 입력 예시 10320), 금지 문구 초안 10건 법률 검토(D36)
- **CQ-12:** PASS(제한 범위). D74 안내 문구 구현 완료.

(2026-10-25 갱신. 아래 이전 목록은 이력으로 보존한다.)

1. **FD-01 결정 식별자 계보 정리표** — 다음 실행 가능(READY_TO_DESIGN, 사용자 결정 불필요)
2. **FD-02 게이트 수 불일치 정합** — 다음 실행 가능(READY_TO_DESIGN)
3. **FD-08 Evidence D-01~D-08 원본 승인 기록 확인** — 읽기 전용 조사 가능(VERIFY)
4. **FD-10 통합 정책 결정 패키지(DEC-06·READY 조건·Tier 대응·Evidence 연결)** — FD-01~FD-04, FD-06 완료 후 제출
5. **"AGENT_HANDOFF.md" 신규 작성 여부 결정** — 대기 중 (핸드오프 문서 부재로 다음 에이전트 연속성 위험)
6. **승인 확인이 필요한 기존 항목** — CQ-05 미커밋 구현의 차단 정책, CQ-23 REUSE/ADAPT, CQ-22 설계서 2건(FD-09), 원본 저장소 CQ-07 테스트 실행

이전 목록(해소됨): ~~CQ-02/CQ-03의 PASS 근거 확인~~ — 2026-10-21 CQ23-DECISION-01·CQ23-NEXT-STEP-34로 제한 범위 PASS 기록. ~~CQ-04 회귀 검증 완료 여부 확인~~ — 2026-10-21 HEAD `1915c51` 격리 회귀 262 PASS로 CQ-04 PASS(제한 범위), 계산 정확성·GT 독립성 PASS 아님.

(End of file - total 503 lines)