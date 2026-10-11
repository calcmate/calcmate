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
| CQ-02 | P0 | Production JS ↔ 독립 GT 비교 테스트 계획·범위 확정 | VERIFY | CQ-01 | 확인 대기 (보고 결과 검토) |
| CQ-03 | P0 | Factory 비교 유틸리티·GT 재사용성 확인 | VERIFY | CQ-01 | 아니오 (읽기 전용) |
| CQ-04 | P0 | 실제 불일치·테스트 부족·판정 불가 식별 | BLOCKED | CQ-02, CQ-03 | 예 |
| CQ-05 | P0 | SKIPPED·빈 테스트 세트의 PASS 처리 경로 | VERIFY | CQ-01 | 예 (차단 정책) |
| CQ-06 | P0 | YAML 파싱 실패의 법률·HOLD 게이트 우회 | VERIFY | CQ-01 | 예 (적용 범위) |
| CQ-07 | P1 | 실제 엔진 비교 결과를 Build QA에 연결 | BLOCKED | CQ-04 | 예 |
| CQ-08 | P1 | 신규 계산기 필수 명세·테스트 정책 | BLOCKED | CQ-04, CQ-05 | 예 |
| CQ-09 | P1 | 필수 검증 실패·누락 시 차단 정책 | BLOCKED | CQ-05, CQ-06, CQ-07, CQ-08 | 예 |
| CQ-10 | P1 | Loan GT 미해결 사례(GT6/GT7/GT8) 독립 검증 | BLOCKED (조사 대기) | CQ-04 | 예 |
| CQ-11 | P1 | 콘텐츠 예제 ↔ Production Engine 결과 비교 | BLOCKED | CQ-04 | 예 |
| CQ-12 | P1 | 반올림 및 허용오차 계약 (Python·JavaScript 반올림 정책·회귀 위험) | BLOCKED (설계 대기) | CQ-04 | 예 |
| CQ-13 | P2 | 법령·요율 적용일과 버전 관리 | BLOCKED | CQ-09 | 예 |
| CQ-14 | P2 | 변경 감지와 영향 계산기 식별 | BLOCKED | CQ-13 | 예 |
| CQ-15 | P2 | 변경 계산기 회귀 테스트·새 버전 후보 | BLOCKED | CQ-07, CQ-14 | 예 |
| CQ-16 | P2 | 사람 검토·승인 큐 | BLOCKED | CQ-09 | 예 |
| CQ-17 | P2 | 위험도 기반 기존 계산기 순차 개선 | BLOCKED | CQ-04, CQ-09 | 예 |
| CQ-18 | P1 | Contract의 Spec 확장 (classification·semantics·validation·evidence 참조) | BLOCKED | CQ-08 | 예 |
| CQ-19 | P1 | Reference 독립성 기준 + `computeResult` 결과 계약 어댑터 | BLOCKED | CQ-04, CQ-22 | 예 |
| CQ-20 | P2 | Engine-Driven Content (예제·FAQ 수치 = 엔진 결과) | BLOCKED | CQ-07, CQ-11 | 예 |
| CQ-21 | P2 | Release Manifest 기록 + 배포 경로 단일화 | BLOCKED | CQ-09 | 예 |
| CQ-22 | P0 | 테스트 실행 경로 확보 (CQ-04 격리 러너 colorama/ctypes 또는 Node 전용 하네스) | READY (실행 승인 필요) | CQ-01 | 예 |
| CQ-23 | P0 | Factory MVP 차용 기준 (dirty 파일 처리, 부품별 REUSE/ADAPT/DEFER) | READY (결정 필요) | — | 예 |

다음 작업: **CQ-02 결과 검토(VERIFY → PASS 여부)**, 이후 CQ-10(GT6~GT8 독립 검토)·CQ-12(반올림·허용오차 계약) 착수 승인. 이 표의 "BLOCKED (조사 대기/설계 대기)"는 선행 조건 미충족 상태를 뜻하며 별도 상태값이 아니다.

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
- **상태:** VERIFY (테스트 작성·실행 완료 보고, 사용자 검토 대기. 결과 존재만으로 전체 계산기 품질 검증 PASS로 보지 않음)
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
- **변경 파일:** `tests/test_js_engine_expected_parity.py` (신규, untracked)
- **미해결 위험:** Contract 기대값의 출처(LLM 생성 여부) 미기록. Loan GT의 "VERIFIED_CALCULATOR" 출처는 운영 공식의 Python 사본이라 독립성이 약함(CQ-03 B) — 테스트 일치가 독립 정답 확립을 뜻하지 않음. 테스트가 dirty 파일 `modules/factory/engine/__init__.py`를 import 경로로 읽음(`compare_values` 재사용).
- **다음 작업 ID:** CQ-04, CQ-10, CQ-12

### CQ-03 Factory 비교 유틸리티·GT 재사용성 확인
- **목적:** Factory MVP 중 기존 라인에 그대로 쓸 수 있는 부분과 제약을 확정한다.
- **상태:** VERIFY (정적 조사 완료, 런타임 동작은 미검증 — 사용자 검토 대기)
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
- **변경 파일:** 없음
- **미해결 위험:** 절대 오차만 있는 비교가 금액 규모가 다른 계산기에 적합한지 미정(D6 정책). GT6 신규 의심. Loan GT 독립성 약함. IRP 연결 미확인. Contract 기대값 출처 미기록
- **다음 작업 ID:** CQ-02 (결정 3건 후 승인), CQ-10 (GT6~8)

### CQ-04 실제 불일치·테스트 부족·판정 불가 식별
- **목적:** 실제 JS 결과와 기대값의 불일치, 기대값이 없는 계산기, 판정할 수 없는 케이스를 목록화한다.
- **상태:** BLOCKED
- **선행 Todo:** CQ-02 (승인), CQ-03
- **승인 필요:** 예 (CQ-02 승인 범위로 실행)
- **허용 범위:** CQ-02에서 승인된 테스트 실행
- **완료 기준:** 계산기별 비교표(입력 / 기대 / JS 출력 / 차이 / 판정), 기대값 없는 계산기 목록, 판정 불가 사유 목록. 기존 테스트 회귀 없음. 기준선 유지.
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
      | B-1 | `irp-tax-credit-v2` | `_site/irp-tax-credit-v2/` 스냅샷 없음, v3 Registry 미등록(`tax_af.yaml` 항목 0개). Contract 3건은 존재(`docs/contract_schema/registry.yaml` 인덱스에 포함). DB 레코드 존재 여부 미확인 | 스냅샷·Registry 부재 CONFIRMED / DB UNVERIFIED |
      | B-2 | Loan GT6·GT7·GT8 | 기대값 산술 불일치·출처 미확인으로 UNRESOLVED(CQ-03 B, `CQ-14_Loan_정책결정_기록.md` §3) | CONFIRMED(기록) / JS 관찰값은 HISTORICAL(CQ-02) |
      | B-3 | Loan 총 상환액·총이자 | tolerance(단일 vs 필드별)·반올림(RD-08)·총액 정의(TP-E) 미확정. CQ-14 문서의 후보는 `PROPOSED — AWAITING HUMAN APPROVAL`, 최종 승인 기록 공란 | CONFIRMED |
      | B-4 | BMI·부동산 Contract 기대값 | 출처 필드 없음. 부동산은 기대값·JS 분기·legal_master가 같은 커밋 `252c77c` → 독립 GT 아님. BMI는 공식 산술과 일치(수기 확인), 출처는 미기록 | 출처 부재 CONFIRMED / 독립성 UNVERIFIED |
      | B-5 | Loan GT 전체 | `VERIFIED_CALCULATOR` 출처가 운영 공식의 Python 재현(`tests/test_loan_calculator.py`) → 독립성 약함 | CONFIRMED(CQ-03 B) |
      | B-6 | 실행 결과 판정 불가 조건 | Node 없음·timeout·비정상 종료·결과 마커/JSON 오류·결과 개수 불일치(테스트 INCOMPLETE 실패), 예외·`null` 반환·NaN/Infinity·필드 누락·비숫자(사례별 문제 표시) — `tests/test_js_engine_expected_parity.py`(efc55fa47d774cd5)에 정의. CQ-02 실행에서 발생 0건 | 정의 CONFIRMED / 발생 0건 HISTORICAL |
      | B-7 | 부동산 기대값의 검증 범위 | 5건 중 한도액이 실제 적용되는 사례 0건, 9억 이상·임대 5천만~1억 구간 사례 없음, 5천만 경계는 `<`/`<=` 변경을 구분하지 못함 → 해당 구간·경계는 판정 불가 | CONFIRMED(정적 산술) |
      | B-8 | `military-discharge-date` | 기대값 0건, `_site/military-discharge-date/`에 `script.js` 없음(`index.html`만) → JS 비교 경로 미확인 | 기대값·파일 CONFIRMED / 비교 경로 UNVERIFIED |
      | B-9 | BMI의 Build 생성 JS | DB formula에서 생성되므로 Build 결과와 `_site` 스냅샷의 동일성 미확인(DB 미접근) | UNVERIFIED |
- **후속 과제 (CQ-02 결과에서 도출):**
  - Loan 총 상환액·총이자: 단일 `tolerance`와 필드별 tolerance(`tolerance_total_payment`·`tolerance_interest`) 중 어느 것을 판정 기준으로 쓸지 **미확정**. 필드별 허용오차 정책은 CQ-12에서 정하기 전까지 공식 판정에 쓰지 않음
  - 차이 원인 추정: 기대값은 "반올림한 월 상환액 × 회차", JS는 반올림 전 값 × 회차로 총액 계산(정적 확인, CQ-12에서 계약으로 확정 필요)
- **변경 파일:** (CQ-02에서) `tests/test_js_engine_expected_parity.py`
- **미해결 위험:** 공개 중인 Loan에서 불일치가 나오면 즉시 보고(HOLD). 현재 GT1~GT5 월 상환액은 일치, GT6~GT8은 기대값 쪽 의심
- **다음 작업 ID:** CQ-07, CQ-10, CQ-11, CQ-12

### CQ-05 SKIPPED·빈 테스트 세트의 PASS 처리 경로
- **목적:** 실행되지 않은 검사나 빈 증거 목록이 통과로 처리되는 경로를 확정한다.
- **상태:** VERIFY (정적 증거 확보, 재현 테스트와 차단 정책 미정)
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
- **다음 작업 ID:** CQ-08, CQ-09

### CQ-06 YAML 파싱 실패의 법률·HOLD 게이트 우회
- **목적:** 근거·Registry 파일 손상 시 게이트가 열리는지 확정하고 안전한 차단 방식을 정한다.
- **상태:** VERIFY (정적 증거 확보, 재현과 차단 방식 미정)
- **선행 Todo:** CQ-01
- **승인 필요:** 예 (적용 범위가 모든 계산기 배포 경로에 영향)
- **허용 범위:** 읽기 전용 분석
- **완료 기준:** 우회 여부 재현 증거 + 안전한 차단 방식 후보 + 기존 계산기 영향 평가
- **검증 방법:** 코드 인용, (승인 시) 임시 사본 기반 재현 테스트
- **검증 결과와 증거 (정적 증거):** `_read_yaml`이 모든 예외를 삼키고 `{}` 반환 (`modules/registry_loader.py:23-35`). 이 경우 `legal_gate`가 legacy 경로에서 `needs_human_legal` 없음 → 통과 (`:155-161`). `deploy_calculator`의 HOLD 판정도 `{}` 기준 (`calculator_service.py:619-626`).
- **변경 파일:** 없음
- **미해결 위험:** 재현 미실행. 차단으로 바꾸면 기존 계산기 배포가 함께 멈출 수 있음.
- **다음 작업 ID:** CQ-09

### CQ-22 테스트 실행 경로 확보
- **목적:** 운영 파일에 닿지 않는 격리 환경에서 실제 생성 JS 검증과 기존 계산기 테스트(CQ-04 ③)를 실행할 수 있게 한다.
- **상태:** READY (실행 승인 필요) · **선행:** CQ-01 · **승인 필요:** 예
- **배경 (2026-10-11 기록):** CQ-04 격리 러너(scratchpad `cq04_run/`, `--noconftest` + audit hook)에서 pytest 시작 단계의 `_pytest/capture.py:78 _colorama_workaround()`가 colorama → ctypes → `kernel32` 로드를 일으켜 `ctypes.dlopen` 차단에 걸림. 테스트 0건 실행(CQ04-ISOLATED-REGRESSION-RUN-01, CTYPES-DIAGNOSTIC-RUN-01, COLORAMA-IMPORTER-TRACE-01).
- **선택지:** ① colorama import만 `ImportError`로 거절하는 `sys.meta_path` finder를 둔 새 러너(설계 완료: COLORAMA-IMPORT-BLOCK-DESIGN-01, 차단 규칙 무변경) ② pytest 없이 Node만으로 GT와 스냅샷 JS를 비교하는 하네스 ③ 별도 OS 격리
- **완료 기준:** 선택한 경로로 audit 위반 0건, 원본·운영 경로 접근 0건, 보호 기준선 불변이 증명된 1회 실행 기록
- **검증 결과와 증거:** 없음(설계·진단만) · **변경 파일:** 없음
- **미해결 위험:** audit hook·finder는 보안 경계가 아님. pytest 버전 미고정
- **다음 작업 ID:** CQ-04, CQ-19

### CQ-23 Factory MVP 차용 기준
- **목적:** `modules/factory/` 부품을 기존 라인에 연결하기 전에 부품별 REUSE/ADAPT/DEFER와 dirty 파일 처리 방침을 정한다.
- **상태:** READY (결정 필요) · **선행:** — · **승인 필요:** 예 (dirty 파일 처리·커밋 여부)
- **현재 사실 (2026-10-11):** 운영 코드의 `modules.factory` import 0건. dirty 파일 3개(`engine/__init__.py`, `release/__init__.py`, `semantics/__init__.py`)는 CQ-01 기록 해시 그대로. `parity` import 시 dirty `engine` 모듈이 함께 로드됨.
- **완료 기준:** 부품별 차용 판정표 + dirty 파일 처리 결정 기록
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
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
- **상태:** BLOCKED (조사 대기) · **선행:** CQ-04 · **승인 필요:** 예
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
- **다음 작업 ID:** CQ-15

### CQ-12 Python·JavaScript 반올림 정책·회귀 위험
- **목적:** 검증용 Python 엔진과 운영 JS 엔진의 반올림·형변환 차이와 비교 허용오차를 계산기별 계약으로 정리한다.
- **상태:** BLOCKED (설계 대기) · **선행:** CQ-04 · **승인 필요:** 예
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
- **변경 파일:** 없음
- **미해결 위험:** 공개 계산기의 표시값 변경 가능성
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
- **상태:** BLOCKED · **선행:** CQ-09, Evidence Phase 1 HOLD 해제 여부 확인 · **승인 필요:** 예
- **완료 기준:** 스키마 승인 + 만료 근거 차단 테스트 · **검증 방법:** 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** Evidence 설계(M-7, Claim Overlay)와의 정합 · **다음:** CQ-14

### CQ-14 변경 감지와 영향 계산기 식별
- **목적:** `find_impacted`(`registry_loader.py:106`)를 보완해 근거 변경 시 영향 계산기를 산출한다.
- **상태:** BLOCKED · **선행:** CQ-13 · **승인 필요:** 예
- **완료 기준:** 근거 변경 → 영향 목록이 테스트로 재현 · **검증 방법:** 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음 · **미해결 위험:** legacy 계산기 `legal_refs` 누락 · **다음:** CQ-15

### CQ-15 변경 계산기 회귀 테스트·새 버전 후보 생성
- **목적:** 영향 계산기에 CQ-07 비교를 자동 재실행하고, 승인 버전을 덮어쓰지 않는 새 버전 후보를 만든다.
- **상태:** BLOCKED · **선행:** CQ-07, CQ-14 · **승인 필요:** 예
- **완료 기준:** 후보 생성·회귀 결과 기록이 테스트로 재현 · **검증 방법:** 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음 · **미해결 위험:** 기존 승인 해시 체계와의 중복 금지 · **다음:** CQ-16

### CQ-16 사람 검토·승인 큐
- **목적:** HOLD·후보·불일치 항목을 사람이 검토하는 큐를 React/FastAPI에 제공한다(Streamlit 금지, `CLAUDE.md`).
- **상태:** BLOCKED · **선행:** CQ-09 · **승인 필요:** 예
- **완료 기준:** API·UI 구현과 승인 흐름 테스트 · **검증 방법:** 테스트, 프리뷰 확인
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음 · **미해결 위험:** IA3 미구현(신원 보증) · **다음:** CQ-17

### CQ-17 위험도 기반 기존 계산기 순차 개선
- **목적:** 위험도·사용량·의존성·변경 빈도로 기존 계산기 개선 순서를 정하고 순차 보완한다.
- **상태:** BLOCKED · **선행:** CQ-04, CQ-09 · **승인 필요:** 예
- **완료 기준:** 우선순위 목록 승인 + 계산기별 하위 Todo 생성
- **검증 방법:** 계산기별 비교 결과
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **미해결 위험:** Contract 없는 READY 계산기 3개는 기대값 출처 없음 · **다음:** (계산기별 하위 Todo)

### CQ-20 Engine-Driven Content
- **목적:** 계산기 본문·FAQ·예제의 수치를 엔진 실행 결과로 채우고, 저장 전 불일치를 검출한다(CQ-11 확장, 로드맵 9.1 원칙 11).
- **상태:** BLOCKED · **선행:** CQ-07, CQ-11 · **승인 필요:** 예
- **재사용 후보:** `modules/factory/content/` (ContentPackage·WorkedExample·ContentTemplate) — CQ-23 판정 후
- **완료 기준:** 예제 수치가 엔진 결과와 다르면 저장 전 검출됨을 테스트로 증명
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **다음 작업 ID:** CQ-15

### CQ-21 Release Manifest와 배포 경로 단일화
- **목적:** 배포마다 구성요소 버전(spec·evidence·parameter·engine·content·validation)을 기록하고, 승인 확인 없이 배포되는 경로를 정리한다(H-NEW-03, 로드맵 9.1 원칙 12).
- **상태:** BLOCKED · **선행:** CQ-09 · **승인 필요:** 예
- **현재 사실 (2026-10-11):** FastAPI `deploy_calculator`는 승인 해시 확인. GitHub Actions `deploy.yml`은 master push의 `_site/**`·`modules/**` 변경으로 배포하며 CI·승인과 연결되지 않음.
- **재사용 후보:** `modules/factory/release/` (VersionBundle·ReleaseManifest·Validator) — CQ-23 판정 후
- **완료 기준:** manifest 기록 + 승인 없는 배포 경로 차단(또는 명시적 예외) 테스트
- **검증 결과와 증거:** 없음 · **변경 파일:** 없음
- **다음 작업 ID:** CQ-14, CQ-15

---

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
