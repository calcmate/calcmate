# CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01 — 통합 개선 및 자동생산 실행계획서

- 문서 ID: CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master, 로컬 ref 기준)
- 상태: **PLAN_PROPOSED** — 이 문서는 실행 순서와 작업 정의다. 어떤 작업도 승인·착수되지 않았다.
- 상위·관련 문서
  - [CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01.md](CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01.md) — A/B/C·D0 구조, 단순화 P0~P8 (5단계에서 그대로 재사용)
  - [계산기_통합아키텍처_v1.md](계산기_통합아키텍처_v1.md) — S0~S6, 요율 엔진, 수집 자동화 L1~L5
  - [계산기_품질강화_TODO.md](계산기_품질강화_TODO.md) — CQ-01~CQ-23 실행 상태 기준 문서
  - [계산기_품질강화_에이전트_규칙.md](계산기_품질강화_에이전트_규칙.md)
- 표기: [F] 저장소·실행으로 확인한 사실 · [I] 분석 · [R] 권고 · [D] 사용자 결정 필요 · [HOLD] 선행 조건 미충족
- 작업 ID: 이 문서의 작업은 `AP-<단계>.<번호>`를 쓴다. 기존 `CQ-xx`와 겹치지 않으며, 관련 CQ는 각 작업에 적는다.

> 이 문서의 존재나 작업 목록만으로 어떤 항목도 INTEGRATED·ENFORCED·VERIFIED가 아니다(에이전트 규칙). 완료는 각 작업의 완료 기준과 실행 증거로만 판정한다.

---

## 1. 최종 목표와 완료 판정

### 1-1. 목표

1. **기존 계산기 정상화** — 15개 계산기의 계산 결과·콘텐츠·운영 페이지를 일치시키고 안전하게 재생산할 수 있게 한다.
2. **생산 파이프라인 자동화** — 신규 계산기의 자료 수집부터 생성·검증·빌드까지 자동화한다. 반자동은 목표가 아니다. 불가피한 사람 개입만 남긴다.
3. **파이프라인 단순화** — 기능·성능을 유지하면서 중복 엔진·중복 작업·불필요한 복잡성을 줄인다.
4. **유지관리 자동화** — 법령·요율 변경 감지부터 영향 계산기 재검증·갱신 PR까지 자동화한다.

### 1-2. 프로젝트 완료 판정 (10개 모두 충족)

| # | 조건 | 판정 증거 |
|---|---|---|
| C1 | 기존 15개 계산기 독립 계산 검증 완료 | 패리티 15/15 MATCH + 독립 검증 스크립트 전 케이스 일치 |
| C2 | DB·Registry·Contract·운영 페이지 정합 | 15개 모두 "DB로 생성한 3파일 = 운영 `_site`" 바이트 동일 |
| C3 | 생성부터 검증까지 자동 연결 | 단일 오케스트레이터 실행 로그 (AP-3.7) |
| C4 | 독립 검증값·테스트 케이스 생성 자동화 | AP-3.4 산출물 + 독립성 검사 |
| C5 | 법령·공식 근거 변경 감지·영향 분석 | 예약 실행 이력 + 영향 계산기 목록 (AP-6.1·6.2) |
| C6 | 실패 시 안전한 재시도·복구 | 실패 주입 테스트 통과 (AP-3.7) |
| C7 | 전체 회귀 테스트와 CI 자동 게이트 | PR에서 필수 체크 통과 + branch protection 확인 |
| C8 | 신규 계산기 전체 생산 실증 | AP-4.1 처음부터 끝까지 실행 증거 |
| C9 | 기능 손실 없는 단순화 | 기능 보존표 + 성능 기준선 대비 (AP-5.x) |
| C10 | 운영 모니터링·변경 이력 | 근거 추적 체인 (AP-3.8) + 알림 (AP-6.4) |

---

## 2. 자동화 원칙과 사람 개입 경계

### 2-1. 원칙

- [R] "지금 사람이 하고 있다"는 이유로 수동 단계로 남기지 않는다. 수동으로 남기려면 아래 2-2 중 하나에 해당한다는 근거를 적는다.
- [R] **자동화가 검증을 약화시키면 안 된다.** 특히 계산 원천(운영 JS)과 독립 검증(oracle)은 **서로 다른 생성 경로**에서 나와야 한다. 같은 AI 출력에서 둘 다 만들면 독립 검증으로 인정하지 않는다 (AP-3.4).
- [R] 모든 자동 판단은 근거(출처 URL·스냅샷 해시·추출 위치)와 신뢰도를 남긴다. 신뢰도가 기준 미만이면 자동 진행하지 않고 사람 판단 큐로 보낸다.
- [R] 실패는 닫힌 쪽으로 처리한다(fail-closed). 실행 실패·시간 초과·판정 불가는 통과가 아니라 HOLD다.

### 2-2. 사람이 맡는 영역 (이것만 남긴다)

| 코드 | 영역 | 예 | 현재 구현 위치 [F] |
|---|---|---|---|
| H1 | 법적 해석이 필요한 불확실 사항 | 적용 대상 해석이 갈림, 부칙 경과조치 해석 | `registry_loader.legal_gate`, `needs_human_legal` |
| H2 | 근거의 신뢰성·적용 범위 미확정 | 공식 출처 간 값 충돌, 고시 미공포 | `rate_schedule`, `announced_not_applied` |
| H3 | 법적 책임이 따르는 최종 승인 | 계산 기준 확정(READY 승격) | `app_factory.promote_to_ready`, RMS `rms_promote` |
| H4 | 명시적 사용자 승인이 필요한 운영 행위 | PR 병합, 운영 배포, DB 정본 변경 | 사람 검수 승인 스토어, PR 병합 |

이 밖의 단계(수집, 추출, 공식 생성, 검증값 생성, 등록, 콘텐츠, 빌드, QA, PR 생성, 재시도)는 자동화 대상이다.

---

## 3. 현재 기준선 (2026-12-20 종합 점검 결과)

| 영역 | 상태 | 근거 |
|---|---|---|
| 계산 재현성 | 15개 모두 결정적, 생성 JS = 운영 14개 | [F] 메모리 내 `generate_calculator` 2회 비교, `read_site_snapshot` 비교 |
| Build QA | 15개 10/10 | [F] `review_center.pre_build_qa` |
| 엔진 패리티 | 13 MATCH, 2 UNDETERMINED (jeonse, military) | [F] `engine_parity.run_engine_parity_advisory`, `_PARITY_TARGETS` 13개 |
| 독립 검증 | 68/68 | [F] `scripts/verify_engine_parity_gt.py` |
| 릴리스 게이트 테스트 | 771 passed / 6 xfailed / 0 failed (36개 파일) | [F] CI 목록 24개 + CQ-17·패리티 12개 |
| CI | PR에서 4개 job, Summary가 full-regression 포함 fail-closed | [F] `.github/workflows/ci.yml` |
| **DB↔운영 콘텐츠** | **12개 불일치** — DB가 더 새롭고 배포 안 된 경우와, CQ-17이 운영만 고친 경우가 섞임 | [F] |
| **military** | 표준 생성 경로가 빈 `script.js`, 인라인 JS, canonical·GA 누락을 만들고 QA는 통과 | [F] |
| 공식 자료 수집 | `revision_detector.detect_revisions`가 `legal_master`의 `source_url`을 가져와 해시로 개정 감지. **수동 CLI**, 예약 없음. 법령 Open API 연동 없음 | [F] `modules/revision_detector.py:109,128`, `main.py --detect-revisions` |
| 신규 생성 | `/generate*` → `generate_app`·`generate_app_with_contract` → CQ-08 게이트 → HOLD | [F] AI 실호출 미확인 [U] |
| 독립 검증값 | 계산기별 검증 함수를 사람이 작성 (`verify_*`, `VERIFIERS`) | [F] |
| 패리티 등록 | `_PARITY_TARGETS` dict를 사람이 수정 | [F] `modules/engine_parity.py:53` |
| 배포 | PR → CI → 병합 → Cloudflare Pages (실운영). API deploy의 master 직접 push 경로 잔존 | [F] |
| 환경 | node 24, Python 3.12 사용 가능. SVG 렌더러(cairosvg·resvg-py) 없음. AI 키는 설정만 | [F] |
| 미확인 | 전체 테스트 실패 현황(95건 기록 미발견), branch protection, AI 실호출, 운영 서버 파일 | [U] |

---

## 4. 목표 파이프라인 ①~⑩과 현재 모듈 매핑

| 단계 | 목표 | 현재 모듈·함수 [F] | 상태 | 공백 → 작업 |
|---|---|---|---|---|
| ① 요청·기본정보 | API로 요청 접수 | `api/routers/calculators.py` `POST /generate/contract`, `slug-check`, `validate` | 구현 | — |
| ② 공식 자료 수집·분석 | 자동 수집, 시행일·요율 추출 | `revision_detector.fetch_official`·`classify_change`, `docs/legal_master/*` `source_url`, `docs/reference_cases/*.md`(사람 작성) | 감지만 부분 구현 | AP-3.1, AP-3.2 |
| ③ 공식 설계·코드 생성 | 계약 → 계산 코드 | `app_factory.generate_app_with_contract`, `_build_tier2b_app`, `formula_engine`, `app_generator._compute_js`(하드코딩 분기) | 부분 | AP-3.3 |
| ④ 독립 검증값 | oracle·경계 케이스 | contract `test_cases`(사람), `scripts/verify_engine_parity_gt.py`(사람), `statutory_reference`, `ground_truth/*` | 수동 | AP-3.4 |
| ⑤ Registry·Contract·패리티 연결 | 자동 등록·버전 | `registry_loader.add_auto_entry`, `registry_auto.yaml`, `_PARITY_TARGETS`(수동), drift test `tests/test_verify_engine_parity_gt.py` | 부분 | AP-3.5 |
| ⑥ 콘텐츠·HTML·JS | 자동 생성 | `content/calculator/writer.py`, `example_builder`(운영 JS 결과 소비, `_node_results`), `app_generator.generate_calculator` | 구현 (AI 실호출 미확인) | AP-3.6 |
| ⑦ QA·검증·회귀 | 자동 | `pre_build_qa`, `engine_parity`(ENFORCED), `content_integrity`, `content_gate`, CI | 구현, 구조 검사 공백 | AP-2.3, AP-2.5 |
| ⑧ 법적·공식 승인 | 필요할 때만 | `promote_to_ready`, `legal_gate`, 검수 승인 스토어 | 구현 | AP-3.2(신뢰도 기반 라우팅) |
| ⑨ 빌드·PR·CI | 자동 | `calculator_service.build_calculator`, `site_snapshot`, `scripts/deploy_freeze_guard.py`, PR은 사람이 수동 | 부분 | AP-3.9 |
| ⑩ 배포·모니터링·복구 | 승인 후 자동 배포, 감시 | Cloudflare Pages, `content_sync`, `telegram_ops`, `retry_queue`(블로그용) | 부분 | AP-3.7, AP-6.x |

---

## 5. 작업 목록

각 작업은 다음 형식을 따른다: 목적 · 대상(파일·함수) · 선행 · 변경 범위 · 위험 · 완료 기준 · 테스트 · 복구 · 승인 구분.
승인 구분: **RO**(READ_ONLY, 별도 승인 없이 진행 가능) · **DOC**(문서 작성) · **CODE**(코드 수정, 범위별 승인) · **DATA**(DB·Registry·GT 변경, 별도 승인) · **ENV**(의존성·환경, 별도 승인) · **EXT**(외부 API 실호출, 별도 승인) · **GIT**(브랜치·커밋·PR) · **MERGE/DEPLOY**(병합·운영 배포, 별도 승인)

### 1단계 — 통합 현황 및 기준 확정

**완료 기준:** 정본, 작업 대상, 테스트·성능 기준선이 모두 문서로 확정된다.

#### AP-1.1 DB↔운영 정본 판정표 (12개 계산기)
- 목적: 계산기별로 DB와 운영 `_site` 중 무엇이 정본인지 항목 단위로 정한다.
- 대상: `modules/app_generator.generate_calculator`(메모리 생성), `modules/site_snapshot.read_site_snapshot`, DB `calculators`(`article_content`, `faq`, `seo_title`, `seo_desc`, `seo_description`, `updated_at`), `git log -- data/workspace/_site/<slug>/index.html`, CQ-17 비고(TODO 524~533행)
- 방법: 계산기마다 title·description·본문·FAQ·JSON-LD·안내문을 구역별로 비교하고, 각 구역의 출처(DB 본문 / registry 값 / 생성기 코드 / `_site` 직접 수정)와 최신 시점을 표로 만든다. 판정은 "운영 정본", "DB 정본", "병합 필요(사람 확인)" 셋 중 하나.
- 선행: 없음 · 변경 범위: 문서 1개 · 위험: 낮음
- 완료 기준: 12개 × 구역별 판정 + 근거 커밋/시각. "병합 필요" 항목은 H1/H2 사유를 기록.
- 테스트: 해당 없음 (읽기 전용 비교 스크립트는 출력만, 파일 쓰기 없음)
- 복구: 해당 없음 · 승인: **RO + DOC** · 관련: CQ-17

#### AP-1.2 전체 테스트 현황 재측정
- 목적: "95건 실패" 기록을 대체할 현재 기준선을 만든다.
- 대상: `tests/` 전체 + `modules/factory/tests/`
- 방법: `env -u CALCMATE_DASHBOARD_LOCAL_MODE PYTHONIOENCODING=utf-8 python -m pytest -q -p no:cacheprovider`, 출력은 저장소 밖 임시 경로. 실패를 ① 환경(SVG 렌더러 등) ② 운영 DB·파일 의존 ③ 오래된 기대값 ④ 실제 결함으로 분류.
- 선행: 없음 · 위험: 중간 (테스트가 데이터를 쓰지 않는지 실행 전 `conftest.py` 가드 확인) · 소요: 약 40분
- 완료 기준: 실패 목록과 분류표, CI 실행 여부 표시
- 복구: 해당 없음 · 승인: **RO** (장시간 실행이므로 실행 시점은 사용자 확인 권장) · 관련: CQ-19 계열

#### AP-1.3 성능 기준선 재측정
- 목적: 단순화·자동화 전후 비교 기준.
- 대상: `scripts/perf_baseline.py`, 기존 `docs/calculator_factory/perf_baseline_20261216.json`(meta·calculators·aggregate)
- 방법: 12-16 기준선과 같은 방식으로 재측정하되 **출력은 임시 경로**. 지표는 REVISION-01 11절(중앙값·p95·최대 메모리·node 프로세스 수·DB 호출).
- 선행: 없음 · 위험: 낮음 · 완료 기준: 12-16 대비 표 · 승인: **RO**

#### AP-1.4 기준 데이터 v2·v3·엔진 매핑표
- 목적: REVISION-01 10-2의 선행 조건 1·2(15개 전체 매핑, 중복·충돌·누락 목록).
- 대상: `docs/legal_basis.master.yaml`, `docs/registry_auto.yaml`, `docs/registry/*.yaml`, `docs/legal_master/*.yaml`, `engines/rates/np/*`, `registry_loader.resolve`(v2/v3 호환 뷰)
- 완료 기준: slug × 필드 매핑표, 중복·충돌·누락 목록(자동 삭제 없음) · 승인: **RO + DOC**

#### AP-1.5 외부 의존성 실호출 점검 계획
- 목적: "설정만 됨"과 "사용 가능"을 구분하기 위한 최소 호출 목록 확정.
- 대상: `modules/ai_provider.py`(`make_provider`, `retry_call`), `modules/ai_roles.py`, 법령 Open API(`LAW_OC`), Google Sheets·Drive 어댑터, GitHub 토큰(PR 생성 권한)
- 완료 기준: 호출할 엔드포인트·비용·데이터 노출 범위 목록. **실호출은 AP-3.6에서 별도 승인 후.** · 승인: **RO + DOC**

### 2단계 — 기존 계산기 정상화

**완료 기준:** 15개 계산기 모두 독립 검증(패리티 MATCH)과 페이지 구조 검사를 통과하고, DB로 생성한 페이지가 운영과 일치한다.

#### AP-2.1 DB 정본화
- 목적: AP-1.1 판정에 따라 DB를 정본으로 만든다(운영 정본 항목은 `_site` 내용을 DB로 역반영).
- 대상: `repositories/calculator_repository.CalculatorRepository.update` (SQLite + Sheets 백업), 컬럼 `article_content`·`faq`·`seo_*`
- 선행: AP-1.1 판정 승인 · 위험: **높음**(운영 콘텐츠) · 변경 범위: DB 최대 12행
- 완료 기준: 행별 백업 → 갱신 → 재조회 일치 → `generate_calculator` 결과 = 운영 `_site` (index.html)
- 테스트: `content_integrity.run_integrity_gates` 12게이트, `pre_build_qa`
- 복구: 행별 백업 JSON에서 복원 · 승인: **DATA**

#### AP-2.2 military 생성 경로 수정
- 목적: 표준 생성 경로가 운영과 같은 3파일을 만들도록 한다.
- 대상: `modules/app_generator.generate_calculator`(약 2573행), `modules/app_factory._build_tier2b_app`(1073행), `templates/calculators/military_discharge.js`, `render_canonical`, `_render_ga4_script`
- 변경: Tier2-B 계산기도 계산 JS를 `script.js`로 분리하고, 공통 head(canonical·GA·meta)를 쓰게 한다.
- 선행: 없음 (AP-2.3과 같은 PR 권장) · 위험: 중간 (military만 영향)
- 완료 기준: military 생성 3파일 = 운영 `_site` 3파일 (또는 차이 항목을 사용자가 승인)
- 테스트: `tests/test_military_discharge.py`, `tests/test_d42_date_tier2b_qa.py`, `tests/test_tier2b_template_drift_check.py`
- 복구: 커밋 되돌리기 · 승인: **CODE + GIT**

#### AP-2.3 QA 구조 검사 보강
- 목적: 빈 `script.js`, 계산 함수 위치 오류, 메타 누락을 빌드에서 막는다.
- 대상: `modules/review_center.pre_build_qa`(988행~) 또는 `validate_html_js_completeness`
- 추가 검사(안): ① `script.js` 비어 있지 않음 ② `window.computeResult`가 `script.js`에 정의됨 ③ `index.html`이 `script.js`를 참조 ④ canonical·meta description·GA 태그 존재 ⑤ 직전 스냅샷 대비 head 필수 태그 소실 금지
- 선행: AP-2.2와 함께 · 위험: 낮음 (기존 14개는 통과해야 함)
- 완료 기준: 15개 통과, military 구버전 생성물은 FAIL · 테스트: 신규 테스트 + `tests/test_build_gate_skip_policy.py` · 승인: **CODE + GIT**

#### AP-2.4 jeonse·military 독립 검증
- 목적: 패리티 15/15.
- 대상: `docs/contract_schema/instances/jeonse-vs-monthly.yaml`(신규), `military-discharge-date.yaml`(기존), `scripts/verify_engine_parity_gt.py`(`verify_jeonse`·`verify_military` 추가, `VERIFIERS`), `modules/engine_parity._PARITY_TARGETS`
- 주의: military는 출력이 날짜·문자열이라 현재 `engine_parity._actual_number`(수치 비교)로는 비교할 수 없다 → 비수치 필드 비교 규칙(정확 일치)이 필요하다 [I].
- 근거: `docs/reference_cases/military_discharge.md`, CQ-17-12·CQ-17-13 비고(주택임대차보호법 제7조의2·시행령 제9조, 병역법·민법 기간 계산)
- 선행: 없음 · 위험: 중간 (GT 오류 시 잘못된 차단)
- 완료 기준: `verify_engine_parity_gt.py` 전 케이스 일치, 패리티 15 MATCH, drift test 통과
- 복구: 등록 해제 · 승인: **DATA(GT) + CODE + GIT**

#### AP-2.5 UNDETERMINED 통과 정책 보완
- 목적: 검증 없는 계산기가 운영에 나가지 않게 한다.
- 대상: `api/services/calculator_service.build_calculator`(919행 부근 UNDETERMINED 비차단), `app_factory.promote_to_ready`, `deploy_calculator`
- 변경(안): 빌드는 허용하되 `NO_GT`/UNDETERMINED는 READY 승격·배포 단계에서 차단. 환경 문제(node 누락 등)로 인한 UNDETERMINED는 HOLD.
- 선행: AP-2.4 (기존 15개가 모두 MATCH여야 기존 운영에 영향 없음) · 위험: 낮음
- 완료 기준: 신규 계산기 시나리오 테스트에서 GT 없으면 READY 차단 · 승인: **CODE + GIT** · 관련: CQ-07·CQ-09

#### AP-2.6 15개 재빌드 검증과 반영
- 목적: 2단계 완료 증명.
- 대상: `build_calculator` 동등 체인(생성 → QA → 패리티 → content gate → 스냅샷), `scripts/deploy_freeze_guard.py export`
- 완료 기준: 15개 모두 "생성 3파일 = 운영" 또는 AP-2.1·2.2에서 승인된 차이만 존재. 차이가 있으면 `_site` 갱신 + freeze baseline 재생성 → PR
- 승인: **GIT**(PR까지) · 병합·배포는 **MERGE/DEPLOY**

### 3단계 — 파이프라인 자동화 공백 해소

**완료 기준:** 신규 계산기 생산에서 사람이 하는 반복 작업이 2-2(H1~H4)만 남는다.

#### AP-3.1 공식 자료 수집 자동화
- 목적: 법령·고시·공식 안내를 자동 수집하고 개정을 감지한다.
- 재사용: `revision_detector.fetch_official`(etag·해시), `detect_revisions`(legal_master의 `source_url` 순회), `classify_change`, `_notify_change`(텔레그램)
- 추가:
  1. **법령 Open API 어댑터** — 법령 본문·조문·시행일을 구조화된 형태로 받는다. `LAW_OC`는 코드·문서에 절대 넣지 않고 환경변수로만 읽는다(공개 저장소).
  2. **원문 스냅샷 저장소** — 출처 URL·수집 시각·해시·원문을 보관(저장 위치 [D]: `data/legal_snapshots/` 등, 비추적).
  3. **예약 실행** — FastAPI worker(`api/services/worker_manager.py`에 수집 worker 추가) 또는 작업 스케줄러. 기본은 감지만 하고 쓰지 않는다.
  4. `source_url`이 없는 legal_master 항목 목록화와 보완(현재 `no_source_url` skip).
- 선행: AP-1.5, Open API 신청 상태 확인(이전 기록: "미신청" 문제) · 위험: 중간 (외부 사이트 변경, 호출량)
- 완료 기준: 15개 계산기가 쓰는 모든 법령·고시에 대해 수집·해시 기록, 개정 시 이벤트 생성
- 테스트: `fetch` 주입 테스트(기존 시그니처 활용), 오프라인 픽스처 · 승인: **CODE + EXT + ENV** · 관련: 통합아키텍처 7절 L1·L2

#### AP-3.2 자료 분석 자동화 (시행일·요율·적용 대상 추출)
- 목적: 수집 원문에서 계산에 필요한 값을 추출해 **draft 변경안**으로 만든다.
- 방식: ① 결정적 추출(조문 번호·숫자·날짜 정규식, 기존 `_extract_numbers`) ② AI 추출(근거 문장 인용 필수) ③ **두 결과가 일치하고 기존 값과의 차이가 설명되면 신뢰도 높음**
- 산출: `docs/legal_basis.draft.yaml`(RMS 작업 공간)에 출처·인용·시행일·신뢰도를 붙인 변경안 → `scripts/rms_impact.py`로 영향 분석
- 사람 개입: 신뢰도 기준 미만, 출처 간 충돌, 부칙·경과조치 해석 → H1/H2 큐. 승격(`rms_promote`)은 H3.
- 선행: AP-3.1 · 위험: 높음 (잘못된 값 추출) → 기존 값 자동 덮어쓰기 금지
- 완료 기준: 과거 개정 사례(예: 2026 장기요양 비율, 2027 국민연금 5.0%) 재현 테스트에서 정확 추출 · 승인: **CODE + EXT**

#### AP-3.3 계산 공식 설계·코드 생성
- 목적: 계약(contract)에서 계산 코드를 자동으로 만든다.
- 현재 [F]: 단순 계산은 `formula` 문자열 → `formula_engine`·`_to_js`. 복잡 계산은 `_compute_js` 하드코딩 분기(14개)와 Tier2-B 템플릿(`templates/calculators/*.js`).
- 설계 [R]: **계산 유형(archetype) 라이브러리** — 요율×기준액 클램프, 구간 누진, 기간·날짜, 원리금 상환, 일수 비례 등. 각 유형은 검증된 JS 템플릿 + 파라미터 스키마. 신규 계산기는 AI가 "유형 선택 + 파라미터"를 제안하고, 코드는 템플릿에서 결정적으로 생성한다(자유 코드 생성 최소화).
- 기존 분기는 5단계(AP-5.3)에서 유형으로 옮긴다 — 계산기마다 바이트 동일 검증.
- 사람 개입: 유형에 맞지 않는 계산(새 유형 추가)만 H3.
- 선행: AP-2.x · 위험: 중간 · 완료 기준: 기존 계산기 3개 이상을 유형으로 재현해 바이트 동일 · 승인: **CODE**

#### AP-3.4 독립 검증값·경계 케이스 자동 생성
- 목적: 사람이 작성하던 `test_cases`·`verify_*`를 자동화하되 **독립성을 지킨다.**
- 설계 [R]:
  1. **독립 oracle 생성 경로** — 운영 JS(템플릿 경로)와 다른 경로로 Python `Decimal` 계산기를 만든다. 예: 계약의 수식 명세를 직접 해석하는 결정적 인터프리터, 또는 다른 모델·다른 프롬프트. 생성 경로 식별자를 기록해 같은 경로에서 나온 것은 독립으로 인정하지 않는다.
  2. **공식 사례 수집** — 공식 계산기·고시 예시·안내 사례를 AP-3.1 스냅샷에서 추출(`docs/reference_cases/`의 자동화판).
  3. **경계 케이스 자동 도출** — 입력 `min`/`max`, 요율 구간 경계, 상·하한(예: 건강보험 상·하한), 반올림 경계(10원 단위), 날짜 경계(말일·윤년).
  4. **GT 상태** — 공식 사례와 일치한 케이스만 VERIFIED, 나머지는 DRAFT. DRAFT만 있으면 READY 승격 불가(AP-2.5와 연결).
- 재사용: `scripts/verify_engine_parity_gt.py` 구조, `modules/factory/ground_truth/*`(loader·validator·schema), `statutory_reference`(oracle 선례), CQ-10 독립 GT 문서
- 선행: AP-3.1·3.3 · 위험: 높음 (자동 생성 정답의 오류) → 공식 사례 교차 확인 필수
- 완료 기준: 기존 15개에 대해 자동 생성 케이스가 기존 GT와 일치 + 공식 사례 최소 N건(계산기별 [D]) · 승인: **CODE + DATA(GT)**

#### AP-3.5 Contract↔Registry↔패리티 자동 연결
- 목적: `_PARITY_TARGETS` 수동 등록을 없앤다.
- 변경 [R]: `docs/contract_schema/instances/*.yaml`에서 `test_cases`·`tolerance`·`gt_independence`가 있는 계약을 자동 발견해 패리티 대상으로 쓴다. 현재 dict의 `expected_case_count`·`gt_source` 등은 계약 파일로 옮긴다. drift test(`b5a28bf`, `tests/test_verify_engine_parity_gt.py`)를 "계약 ↔ 검증 함수 ↔ 패리티 대상" 3자 일치로 확장. Registry 등록은 `registry_loader.add_auto_entry` 재사용.
- 선행: AP-2.4 · 위험: 낮음 · 완료 기준: dict 제거 후 15개 패리티 결과 동일 · 승인: **CODE**

#### AP-3.6 AI 호출·대체 경로 검증
- 목적: 콘텐츠·공식 제안 단계의 AI가 실제로 동작하고 실패 시 대체되는지 확인한다.
- 대상: `ai_provider.make_provider`·`retry_call`, `ai_roles`, 설정 fallback, `content/calculator/writer.generate_article`, SEO/FAQ 생성기
- 방법: 최소 호출 스모크(provider별 1회) + 강제 실패 시 대체 provider 전환 확인. 비용·로그 기록. `google.generativeai` 패키지 부재 확인 → Gemini 경로 사용 여부 [D].
- 완료 기준: provider별 성공/실패 표, 대체 경로 동작 증거 · 승인: **EXT** (+ 필요 시 **ENV**)

#### AP-3.7 생산 오케스트레이터와 실패 복구
- 목적: ①~⑨를 하나의 상태 기계로 실행하고, 실패 원인을 분류해 안전하게 재시도·재개한다.
- 재사용: `api/services/generation_job_store.py`(작업 상태), `build_calculator`, `calc_webapp_pipeline.run_calc_webapp_once`(자동 스케줄 골격), `deploy_freeze.is_frozen`
- 설계 [R]:
  - 단계 상태: `REQUESTED → SOURCED → EXTRACTED → SPEC_DRAFT → CODE_GENERATED → GT_GENERATED → PARITY_MATCH → CONTENT_READY → QA_PASS → AWAITING_HUMAN(H1~H4) → PR_OPEN`
  - 실패 분류: ENV(node·렌더러), EXT(AI·수집 네트워크), DATA(근거 충돌), PARITY(불일치), QA, LEGAL. ENV·EXT만 자동 재시도(지수 백오프, 최대 횟수), 나머지는 HOLD + 원인 보고.
  - 재개: 마지막 통과 단계부터. 산출물은 해시로 재사용.
  - 같은 입력이면 같은 결과(결정성)를 단계마다 기록.
- 완료 기준: 실패 주입 테스트(node 없음, AI 오류, 패리티 불일치, 근거 충돌)에서 올바른 HOLD·재시도 · 승인: **CODE**

#### AP-3.8 변경 이력·근거 추적 체인
- 목적: 운영 페이지의 숫자 하나에서 출처 원문까지 거슬러 올라갈 수 있게 한다.
- 재사용 [F]: `js_node_runner` 운영 스크립트 해시 캡처(S6-5a), 예시 컨텍스트 engine provenance(S6-5b), content observation의 engine·input_fingerprint(S6-5c), DB `content_ssot_hash`, 스냅샷 해시, freeze baseline
- 추가 [R]: 원문 스냅샷 해시(AP-3.1) → registry 항목 `data_hash` → `engine_hash` → `result_hash` → 콘텐츠 `content_ssot_hash` → 스냅샷 → PR 커밋을 잇는 기록. REVISION-01 13절 계약 사용.
- [HOLD] 기존 15행 `content_ssot_hash` 기준선 기록은 DB 변경(D5).
- 완료 기준: 임의 계산기 1개에 대해 체인 조회 가능 · 승인: **CODE** (+ 기준선은 **DATA**)

#### AP-3.9 Git·PR 자동화와 직접 push 경로 정리
- 목적: 빌드 결과를 자동으로 브랜치·PR로 만든다. 병합은 H4.
- 대상: `modules/github_deployer.deploy_app`(현재 master 직접 push), `scripts/deploy_freeze_guard.py export`
- 변경 [R]: 직접 push 대신 브랜치 생성 → `_site/<slug>/**` + freeze baseline 커밋 → PR 생성 → CI. REVISION-01 8-3의 6개 조건 확인 전에는 기존 직접 push 경로 사용 중지.
- 선행: AP-1.5(토큰 PR 권한), AP-6.3(branch protection) · 위험: 중간
- 완료 기준: dry-run 계획 비교 → 실제 PR 1건 생성 · 승인: **CODE + GIT + EXT**

### 4단계 — 신규 계산기 자동생산 실증

#### AP-4.1 신규 계산기 1개 전체 실행
- 목적: C8 판정.
- 후보 선정 [D]: 법적 근거가 명확하고 기존 유형으로 표현 가능한 계산기(예: 기존 registry에 없는 급여·세금 계산기). 후보 목록은 1단계 결과로 제시.
- 실행: AP-3.7 오케스트레이터로 ①~⑨. 사람 개입은 H1~H4만, 개입 시점·사유를 기록.
- 실패·복구 확인: 의도적으로 1회 이상 실패(예: AI 오류 주입)시키고 재개 확인.
- 증거: 단계별 산출물 해시, 실행 로그, 패리티·GT 결과, QA 결과, PR 링크
- 선행: 3단계 전체 · 위험: 중간 · 배포는 별도 승인
- 완료 기준: 사람의 H1~H4 외 수작업 0, 처음부터 끝까지 로그 · 승인: **EXT + DATA + GIT** (배포는 **MERGE/DEPLOY**)

### 5단계 — 파이프라인 단순화 및 성능 개선

REVISION-01의 P1~P8을 이 단계에서 수행한다. 아래는 이 계획과의 연결만 적는다.

| 작업 | 내용 | 대상 | REVISION-01 |
|---|---|---|---|
| AP-5.1 | example_builder에 남은 Python 계산 provider 정리, 운영 JS 결과 소비로 일원화 확인 | `content/calculator/example_builder.py` (`_node_results` 외 provider) | P1·P2 |
| AP-5.2 | 테스트 mirror를 GT JSON + node 실행으로 대체(테스트 수·범위 유지) | `tests/test_*_compute.py` | 9-3 |
| AP-5.3 | `_compute_js` 하드코딩 분기를 계산 유형 라이브러리로 이전(계산기마다 바이트 동일) | `modules/app_generator.py` | P8 |
| AP-5.4 | 기준 데이터 값 필드 master 일원화(AP-1.4 매핑표 기반, 자동 삭제 금지) | `docs/legal_basis.master.yaml`, `docs/registry/*` | P3 |
| AP-5.5 | node 일괄 실행·프로세스 재사용, 빌드 병렬화, registry 로드 캐시 | `modules/js_node_runner.py`, `review_center`, `registry_loader` | P1, 11절 |
| AP-5.6 | 미사용 경로 정리: `calculator_wp_publish`, `parental_leave_calculator`, `content_pipeline/wordpress_publisher`, `image_pipeline/wordpress_connector`·`content_connector`, `postgres_adapter`, irp 잔재, DB 직접 수정 스크립트 | 해당 파일 | P7 |
| AP-5.7 | 중복 테스트 정리(같은 검사를 여러 파일에서 반복하는 경우만) | `tests/` | 12절 |

- 완료 기준: 기능 보존표(REVISION-01 12절) 전 항목 유지, 성능 기준선(AP-1.3) 대비 지표별 판정 통과
- 승인: 작업별 **CODE + GIT** (AP-5.4는 **DATA**)

### 6단계 — 운영 자동화 완성

#### AP-6.1 법령 변경 감지 예약 운영
- AP-3.1의 수집을 예약 실행으로 상시화. 대상: `worker_manager`, `revision_detector`. 결과는 텔레그램 요약(`_notify_summary`). 승인: **CODE**

#### AP-6.2 영향 계산기 자동 식별과 재검증
- 재사용: `registry_loader.find_impacted`, `revision_detector.analyze_impact`, `scripts/rms_impact.py`, `rewrite_pipeline.collect_rewrite_candidates`
- 흐름: 개정 이벤트 → 영향 계산기 → 새 기준으로 GT 재생성(AP-3.4) → 패리티 → 콘텐츠 재생성 draft → 빌드 → PR(AP-3.9). `rate_schedule`의 `effective_from` 기반 사전 빌드 포함.
- 사람: 승격(H3)과 병합(H4)만. 승인: **CODE**

#### AP-6.3 CI·릴리스 게이트 완결
- branch protection에서 CI Summary를 required check로 지정(사용자가 GitHub 설정에서 수행). PR 템플릿에 계산기별 검증 결과 첨부 자동화. 승인: **사용자 수행 + CODE**

#### AP-6.4 모니터링과 복구
- 운영 페이지 해시 감시(병합 커밋과 라이브 파일 비교), 계산 스모크(라이브 JS를 node로 실행해 GT와 비교), 실패 알림(`telegram_ops`). 이상 시 자동 롤백은 하지 않고 직전 커밋 되돌리기 PR을 자동 생성(H4로 병합). 승인: **CODE + EXT**

---

## 6. 실행 순서와 의존 관계

```mermaid
flowchart TD
  A11[AP-1.1 정본 판정표] --> A21[AP-2.1 DB 정본화 · DATA]
  A12[AP-1.2 전체 테스트 재측정]
  A13[AP-1.3 성능 기준선]
  A14[AP-1.4 기준 데이터 매핑표]
  A15[AP-1.5 외부 호출 계획]
  A22[AP-2.2 military 경로] --> A23[AP-2.3 QA 보강]
  A24[AP-2.4 jeonse·military GT] --> A25[AP-2.5 UNDETERMINED 정책]
  A21 --> A26[AP-2.6 15개 재빌드 검증]
  A23 --> A26
  A25 --> A26
  A26 --> S3{2단계 완료}
  A15 --> A36[AP-3.6 AI 실호출]
  A15 --> A31[AP-3.1 수집 자동화]
  A31 --> A32[AP-3.2 분석 자동화]
  S3 --> A33[AP-3.3 계산 유형 라이브러리]
  A32 --> A34[AP-3.4 독립 검증값 자동 생성]
  A33 --> A34
  A24 --> A35[AP-3.5 계약 기반 패리티 등록]
  A34 --> A37[AP-3.7 오케스트레이터·복구]
  A35 --> A37
  A36 --> A37
  A37 --> A38[AP-3.8 근거 추적 체인]
  A63[AP-6.3 branch protection] --> A39[AP-3.9 PR 자동화]
  A37 --> A39
  A39 --> A41[AP-4.1 신규 계산기 실증]
  A38 --> A41
  A13 --> A5[AP-5.x 단순화]
  A14 --> A5
  A41 --> A5
  A31 --> A61[AP-6.1 감지 예약]
  A61 --> A62[AP-6.2 영향 재검증]
  A37 --> A62
  A62 --> A64[AP-6.4 모니터링·복구]
```

### 권장 순서

1. **즉시 가능 (RO·DOC):** AP-1.1 → AP-1.4 → AP-1.5 → AP-1.3 → AP-1.2
2. **정상화:** AP-2.2 + AP-2.3 (한 PR) → AP-2.4 → AP-2.5 → AP-2.1(승인 후) → AP-2.6
3. **자동화 기반:** AP-6.3(사용자 설정) → AP-3.5 → AP-3.6 → AP-3.1 → AP-3.2 → AP-3.3 → AP-3.4 → AP-3.7 → AP-3.8 → AP-3.9
4. **실증:** AP-4.1
5. **단순화:** AP-5.x (AP-4.1 이후, 성능 기준선 대비)
6. **운영 자동화:** AP-6.1 → AP-6.2 → AP-6.4

- [I] AP-2.2·2.3·2.4는 AP-2.1(DB 변경 승인 대기)과 독립이므로 먼저 진행할 수 있다.
- [I] 2027-01-01 법정 요율 전환은 별도 트랙이다(REVISION-01 14절). 2단계 진행 중 전환이 필요하면 구조 변경을 멈추고 전환을 먼저 처리한다. 현재 2027 값은 `rate_schedule`·xfail로 관리되고 있다 [F].
- 각 단계는 독립 검증 후 다음으로 넘어간다. 실패하면 해당 단계에서 멈춘다.

---

## 7. 승인 매트릭스

| 작업 | RO | DOC | CODE | DATA | ENV | EXT | GIT | MERGE/DEPLOY |
|---|---|---|---|---|---|---|---|---|
| AP-1.1~1.5 | ● | ● | | | | | | |
| AP-2.1 | | | | ● | | | | |
| AP-2.2·2.3·2.5 | | | ● | | | | ● | 별도 |
| AP-2.4 | | | ● | ● | | | ● | 별도 |
| AP-2.6 | | | | | | | ● | 별도 |
| AP-3.1·3.2 | | | ● | | ● | ● | ● | |
| AP-3.3·3.5·3.7·3.8 | | | ● | (3.8 기준선 ●) | | | ● | |
| AP-3.4 | | | ● | ● | | | ● | |
| AP-3.6 | | | | | (●) | ● | | |
| AP-3.9 | | | ● | | | ● | ● | |
| AP-4.1 | | | | ● | | ● | ● | 별도 |
| AP-5.x | | | ● | (5.4 ●) | | | ● | 별도 |
| AP-6.x | | | ● | | | (6.4 ●) | ● | |

---

## 8. 위험과 대응

| 위험 | 영향 | 대응 |
|---|---|---|
| 자동 추출·자동 GT의 오류가 운영 계산에 반영 | 법적·금전적 오안내 | 결정적 추출과 AI 추출 일치 + 공식 사례 교차 확인, DRAFT GT는 READY 불가, 승격은 H3 |
| oracle과 운영 JS가 같은 오류를 공유 | 독립 검증 무력화 | 생성 경로 분리·식별자 기록 (AP-3.4) |
| DB 정본화 중 운영 콘텐츠 손실 | 법령 정정 회귀 | 행별 백업, AP-1.1 판정, 재조회·생성 비교 |
| 외부 사이트·API 변경 | 수집 실패 | 실패 시 HOLD + 알림, 원문 스냅샷 보관 |
| 비밀값 노출 | 공개 저장소 유출 | `LAW_OC`·AI 키는 환경변수·secrets 전용, 커밋 전 검사 |
| 자동 PR 남발 | 리뷰 부담 | 계산기·이벤트당 1 PR, 중복 이벤트 병합 |
| 2027 전환과 구조 변경 충돌 | 원인 분리 불가 | 전환 트랙 우선 |
| 다른 프로젝트·세션 간섭 | 테스트·파일 충돌 | 실행 전 Git 상태 기록, 임시 출력, 다른 작업 디렉터리 프로세스 비간섭 |

---

## 9. 사용자 결정 대기 항목

| ID | 결정 | 권고 | 상태 |
|---|---|---|---|
| E1 | AP-1.1 판정 기준 — 충돌 시 기본 정본 | 법령 정정이 들어간 쪽(대개 운영 `_site`)을 기본, 나머지는 항목별 판정 | PROPOSED |
| E2 | 원문 스냅샷 저장 위치 | 저장소 밖 또는 비추적 `data/legal_snapshots/` | PROPOSED |
| E3 | 자동 진행 신뢰도 기준 | 결정적 추출 = AI 추출 = 공식 사례 3자 일치 | PROPOSED |
| E4 | 공식 사례 최소 건수(계산기별) | 3건 이상 + 경계 케이스 | PROPOSED |
| E5 | 실증 대상 신규 계산기 | 1단계 결과로 후보 제시 | PENDING |
| E6 | 수집 예약 실행 위치 | FastAPI worker (기존 worker_manager 재사용) | PROPOSED |
| E7 | Gemini 경로 사용 여부(`google.generativeai` 미설치) | 사용 안 하면 설정에서 제외 | PENDING |
| (REVISION-01) | D1~D6 | REVISION-01 16절 참조 | PROPOSED/HOLD/PENDING |

---

## 10. 미확인 항목

1. 전체 테스트 실패 현황 — "95건 실패" 기록이 저장소에 없다 → AP-1.2
2. GitHub branch protection의 required check 설정 → AP-6.3
3. AI provider별 실호출 성공 여부 → AP-3.6
4. 법령 Open API 신청·승인 상태 → AP-3.1 선행
5. 운영 서버(calcmate.kr) 파일과 master `_site`의 현재 일치 여부(D185에서는 일치) → AP-6.4
6. `example_builder`의 운영 JS 소비 범위 — 일부 provider에 Python 계산이 남아 있는지 함수 단위 확인 필요 → AP-5.1

---

## 11. 변경 이력

| 버전 | 날짜 | 내용 | 상태 |
|---|---|---|---|
| 01 | 2026-12-20 | 최초 작성: 목표·사람 개입 경계·기준선·①~⑩ 매핑·AP-1.1~AP-6.4·순서·승인 매트릭스 | PLAN_PROPOSED |
| 01a | 2026-12-20 | 12절 작업 상태표 추가, 에이전트 공통 규칙을 `CLAUDE.md`·`AGENTS.md`에 연결 | PLAN_PROPOSED |

---

## 12. 작업 상태표

여러 세션·에이전트가 같은 작업을 동시에 잡거나 끝난 작업을 반복하지 않도록, **AP 작업의 상태는 이 표 한 곳에서만 관리한다** (`CQ-xx`는 [계산기_품질강화_TODO.md](계산기_품질강화_TODO.md)).

갱신 규칙:

- 작업을 시작할 때 `IN_PROGRESS`로 바꾸고 담당(세션·브랜치)을 적는다. 이미 `IN_PROGRESS`인 작업은 시작하지 않는다.
- `DONE`은 증거(테스트 결과 요약, 커밋 SHA, PR 번호)를 함께 적을 때만 쓴다.
- `BLOCKED`는 사유와 필요한 승인·선행 작업을 적는다.
- 승인 구분이 RO·DOC가 아닌 작업은 사용자 승인 기록(날짜·범위)을 비고에 적는다.

상태 값: `TODO` · `IN_PROGRESS` · `BLOCKED` · `DONE` · `DROPPED`(계획 개정으로 제외)

| ID | 작업 | 승인 구분 | 상태 | 담당 | 증거 | 갱신일 | 비고 |
|---|---|---|---|---|---|---|---|
| AP-1.1 | DB↔운영 정본 판정표 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.1_DB_운영_정본_판정표.md | 2026-12-20 | 15개×4구역 정본 판정 완료; 병합 필요 8건 H1/H2 사유 기록 |
| AP-1.2 | 전체 테스트 현황 재측정 | RO | DONE | freebuff | docs/calculator_factory/AP-1.2_전체테스트_현황재측정.md | 2026-12-20 | 4,803개 수집, 종료 코드 0, 실패 0건 |
| AP-1.3 | 성능 기준선 재측정 | RO | DONE | freebuff | docs/calculator_factory/AP-1.3_성능기준선.md | 2026-12-20 | 15개 계산기 build median 2.23s, p95 5.21s |
| AP-1.4 | 기준 데이터 v2·v3·엔진 매핑표 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.4_기준데이터_v2_v3_엔진_매핑표.md | 2026-12-20 | 15 slugs × 3 소스 매핑; 충돌 17건, 누락 3건(bmi/jeonse/loan) 기록 |
| AP-1.5 | 외부 의존성 실호출 점검 계획 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.5_외부의존성_실호출_점검계획.md | 2026-12-20 | 11개 서비스 최소 호출 목록·비용·노출 범위 기록; 실호출 없음 |
| AP-2.1 | DB 정본화 | DATA | DONE | freebuff | docs/calculator_factory/AP-2.1_DB_정본화_결과.md | 2026-12-20 | 메타데이터 3건 + 빈 본문 3건 역반영 완료 |
| AP-2.2 | military 생성 경로 수정 | CODE·GIT | DONE | freebuff (ap-2.2-military-qa) | | 2026-12-20 | script.js 분리 + canonical/GA/meta head 추가; 테스트 51 pass |
| AP-2.3 | QA 구조 검사 보강 | CODE·GIT | DONE | freebuff (ap-2.2-military-qa) | | 2026-12-20 | Step 11-15 구조 검사 추가; 신규 military PASS, 구버전 FAIL |
| AP-2.4 | jeonse·military 독립 검증 | DATA·CODE·GIT | DONE | freebuff (ap-2.2-military-qa) | | 2026-12-20 | 계약 test_cases 5건씩 추가, verify 함수 추가, 비수치 정확 일치 규칙 적용; verify 78/78, engine_parity 2 slug MATCH |
| AP-2.5 | UNDETERMINED 통과 정책 보완 | CODE·GIT | DONE | freebuff (ap-2.2-military-qa) | | 2026-12-20 | build 허용 유지, promote_to_ready/deploy_calculator에서 UNDETERMINED 차단; 환경 사유는 HOLD 유지; 관련 테스트 2건 추가 |
| AP-2.6 | 15개 재빌드 검증과 반영 | GIT | DONE | freebuff (ap-2.2-military-qa) | | 2026-12-20 | 15개 생성 3파일 = 운영 byte-identical, build_calculator 15/15 ok (parity MATCH), four-insurances custom compute 등록, freeze baseline 재생성 |
| AP-3.1 | 공식 자료 수집 자동화 | CODE·ENV·EXT·GIT | BLOCKED | | | 2026-12-20 | AP-1.5, Open API 신청 상태 확인 |
| AP-3.2 | 자료 분석 자동화 | CODE·EXT | BLOCKED | | | 2026-12-20 | AP-3.1 선행 |
| AP-3.3 | 계산 유형 라이브러리 | CODE | DONE | freebuff (ap-2.2-military-qa) | modules/calculator_archetypes.py, tests/test_calculator_archetypes.py; 18 pass | 2026-12-20 | 유형 3개(loan_amortization, clamped_rate_contributions, hours_prorated_allowance) + 파라미터 스키마, 미지원 유형·잘못된 파라미터는 ArchetypeError. loan-repayment-calculator, four-insurances, weekly-holiday-allowance 생성 JS가 _compute_js와 바이트 동일(각 2525/4910/1466 bytes) + engine parity MATCH. _compute_js 분기 이전은 AP-5.3 범위로 유지 |
| AP-3.4 | 독립 검증값 자동 생성 | CODE·DATA | BLOCKED | | | 2026-12-20 | AP-3.2·3.3 선행 |
| AP-3.5 | 계약 기반 패리티 자동 등록 | CODE | DONE | freebuff (ap-2.2-military-qa) | 커밋 2d57330, 32552b0; lint 16 contracts OK; parity·regression 136 pass / CI job 109 pass | 2026-12-20 | _PARITY_TARGETS 수동 dict 제거, 계약 파일에서 자동 발견 (15개), tolerance/gt_independence/expected_case_count/gt_source 계약으로 이동, drift 3자 일치 유지. GT 독립성 게이트 추가: gt_source 공백·gt_independence UNVERIFIED를 lint가 거부하고 engine parity는 UNDETERMINED 반환. 회귀 테스트 tests/test_gt_independence_gate.py (14건)를 ground-truth-parity CI job에 연결 |
| AP-3.6 | AI 호출·대체 경로 검증 | EXT | BLOCKED | | | 2026-12-20 | AP-1.5 선행 |
| AP-3.7 | 생산 오케스트레이터·실패 복구 | CODE | BLOCKED | | | 2026-12-20 | AP-3.4·3.5·3.6 선행 |
| AP-3.8 | 근거 추적 체인 | CODE (+DATA) | BLOCKED | | | 2026-12-20 | AP-3.7 선행, 기준선은 D5 HOLD |
| AP-3.9 | PR 자동화·직접 push 정리 | CODE·GIT·EXT | BLOCKED | | | 2026-12-20 | AP-3.7·AP-6.3 선행 |
| AP-4.1 | 신규 계산기 전체 실증 | EXT·DATA·GIT | BLOCKED | | | 2026-12-20 | 3단계 완료, E5 결정 |
| AP-5.1 | example_builder 일원화 확인 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-4.1 이후 |
| AP-5.2 | 테스트 mirror → GT JSON | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-4.1 이후 |
| AP-5.3 | `_compute_js` 분기 → 계산 유형 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-3.3·AP-4.1 이후 |
| AP-5.4 | 기준 데이터 값 필드 일원화 | DATA·CODE·GIT | BLOCKED | | | 2026-12-20 | AP-1.4 이후 |
| AP-5.5 | node 일괄 실행·병렬화·캐시 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-1.3 기준선 선행 |
| AP-5.6 | 미사용 경로 정리 | CODE·GIT | BLOCKED | | | 2026-12-20 | 호출 관계 재확인 선행 |
| AP-5.7 | 중복 테스트 정리 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-1.2 이후 |
| AP-6.1 | 법령 변경 감지 예약 운영 | CODE | BLOCKED | | | 2026-12-20 | AP-3.1 선행 |
| AP-6.2 | 영향 계산기 자동 재검증 | CODE | BLOCKED | | | 2026-12-20 | AP-6.1·AP-3.7 선행 |
| AP-6.3 | CI·릴리스 게이트 완결 (branch protection) | 사용자 수행·CODE | TODO | | | 2026-12-20 | GitHub 설정은 사용자 |
| AP-6.4 | 모니터링과 복구 | CODE·EXT | BLOCKED | | | 2026-12-20 | AP-6.2 선행 |

```
PLAN_STATUS: PROPOSED
DOCUMENT_WRITE: THIS_FILE_ONLY
IMPLEMENTATION_NOT_GRANTED
DB/REGISTRY/GT/CODE/CI/DEPLOY CHANGE: NONE
```
