# CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01 — 통합 개선 및 자동생산 실행계획서

- 문서 ID: CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master, 로컬 ref 기준)
- 상태: **PLAN_PROPOSED** — 이 문서는 실행 순서와 작업 정의다. 이 문서만으로 어떤 작업도 승인되지 않는다. 작업별 실제 상태는 12절이 기준이다. (최초 작성 시점에는 승인·착수된 작업이 없었다.)
- 개정: **02 (2026-12-22)** — 생산 전략 변경. 1~6단계의 정의·완료 기록·증거·승인 구분은 유지하고 7~9단계와 새 실행 순서(13절)를 더했다. 이전 순서와 다르면 13절이 우선한다.
- 개정: **03 (2026-12-22)** — 계산기 제작 방식을 자동 생산에서 **AI 직접 제작 + 기존 빌드·검증**으로 바꾸고 2027년 전환 시점을 1월 1일로 바꿨다. **제작 방식과 실행 순서는 14절이 가장 우선한다.**
- 상위·관련 문서
  - [CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01.md](CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01.md) — A/B/C·D0 구조, 단순화 P0~P8 (5단계에서 그대로 재사용)
  - [계산기_통합아키텍처_v1.md](계산기_통합아키텍처_v1.md) — S0~S6, 요율 엔진, 수집 자동화 L1~L5
  - [계산기_품질강화_TODO.md](계산기_품질강화_TODO.md) — CQ-01~CQ-23 실행 상태 기준 문서
  - [계산기_품질강화_에이전트_규칙.md](계산기_품질강화_에이전트_규칙.md)
- 표기: [F] 저장소·실행으로 확인한 사실 · [I] 분석 · [R] 권고 · [D] 사용자 결정 필요 · [HOLD] 선행 조건 미충족
- 작업 ID: 이 문서의 작업은 `AP-<단계>.<번호>`를 쓴다. 단계 번호는 식별자이며 실행 순서가 아니다(순서는 13절). 기존 `CQ-xx`와 겹치지 않으며, 관련 CQ는 각 작업에 적는다.

> 이 문서의 존재나 작업 목록만으로 어떤 항목도 INTEGRATED·ENFORCED·VERIFIED가 아니다(에이전트 규칙). 완료는 각 작업의 완료 기준과 실행 증거로만 판정한다.

---

## 1. 최종 목표와 완료 판정

### 1-1. 목표

1. **기존 계산기 정상화** — 15개 계산기의 계산 결과·콘텐츠·운영 페이지를 일치시키고 안전하게 재생산할 수 있게 한다.
2. **생산 파이프라인 자동화** — (개정 03) AI 에이전트가 원본을 작성하고 기존 빌드·검증이 페이지를 만든다. 전체 자동 실행은 보류한다. 사람은 2-2절의 판단과 승인만 맡는다.
3. **파이프라인 단순화** — 기능·성능을 유지하면서 중복 엔진·중복 작업·불필요한 복잡성을 줄인다.
4. **유지관리 자동화** — 법령·요율 변경 감지부터 영향 계산기 재검증·갱신 PR까지 자동화한다.

### 1-2. 프로젝트 완료 판정 (모두 충족)

| # | 조건 | 판정 증거 |
|---|---|---|
| C1 | 기존 15개 계산기 독립 계산 검증 완료 | 패리티 15/15 MATCH + 독립 검증 스크립트 전 케이스 일치 |
| C2 | DB·Registry·Contract·운영 페이지 정합 | 15개 모두 "DB로 생성한 3파일 = 운영 `_site`" 바이트 동일 |
| C3 | 원본 작성부터 빌드·검증·PR까지 공통 절차로 연결 (개정 03) | 서로 다른 에이전트가 만든 시범 2개가 같은 기준을 통과 (AP-8.2) |
| C4 | 제작자와 분리된 독립 검증값 확보 (개정 03) | 계산기별 정답 출처와 작성 주체 기록 (AP-8.6). 자동 생성(AP-3.4)은 필수가 아님 |
| C5 | 법령·공식 근거 변경 감지·영향 분석 | 예약 실행 이력 + 영향 계산기 목록 (AP-6.1·6.2) |
| C6 | 실패 시 안전한 차단·복구 (개정 03) | 불량 산출물 차단 테스트 (AP-8.3) + 되돌리기 절차. 자동 재시도는 AP-3.7과 함께 보류 |
| C7 | 전체 회귀 테스트와 CI 자동 게이트 | PR에서 필수 체크 통과 + branch protection 확인 |
| C8 | 신규 계산기 AI 직접 제작 실증 (개정 03) | AP-4.1 처음부터 끝까지 실행 증거 |
| C9 | 기능 손실 없는 단순화 | 기능 보존표 + 성능 기준선 대비 (AP-5.x) |
| C10 | 운영 모니터링·변경 이력 | PR의 근거 기록 (AP-8.6 4절) + 알림 (AP-6.4). 자동 추적 체인은 보류 |
| C11 | 품질 기준을 자동 검사로 강제 (개정 02) | 기준 미달 산출물이 차단되는 테스트 (AP-8.3) + 기존 15개 통과 (AP-8.2·9.1) |
| C12 | 묶음 확장과 성과 확인 (개정 02) | 첫 10개 묶음의 생산 로그 + 색인·유입 검토 기록 (AP-9.3) |

개정 02로 완료 조건은 12개다. 애드센스 승인과 수익은 외부 심사와 시장에 달려 있어 완료 조건에 넣지 않고 AP-9.6에서 따로 관리한다.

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
| H4 | 명시적 사용자 승인이 필요한 운영 행위 | PR 병합, 운영 배포, DB 정본 변경, 외부 계정 행위(애드센스 신청·약관 동의, 검색 콘솔 로그인) | 사람 검수 승인 스토어, PR 병합 |

이 밖의 단계(수집, 추출, 공식 생성, 검증값 생성, 등록, 콘텐츠, 빌드, QA, PR 생성, 재시도)는 자동화 대상이다. (개정 03) AI 에이전트가 [공통 제작 안내서](AP-8.6_AI_공통_제작_안내서.md)에 따라 하는 원본 작성, 검토, PR 생성은 사람의 수동 단계로 보지 않는다.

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

### 3-1. 갱신 기준선 (2026-12-22, master `0535349`)

위 표는 2026-12-20 시점 기록으로 보존한다. 그 뒤 확인된 변화는 다음과 같다.

| 영역 | 상태 | 근거 |
|---|---|---|
| 운영 페이지 | 비교한 36개 파일이 master `_site`와 일치 (Cloudflare 자동 삽입분만 차이) | [F] 실사이트 비교 |
| 독립 검증 | 78/78 일치 | [F] `scripts/verify_engine_parity_gt.py` |
| CI | `0535349` 필수 job과 CI Summary 통과 | [F] GitHub Actions |
| branch protection | **없음** (`protected=false`, ruleset 0개) | [F] GitHub API |
| 패리티의 Registry 쓰기 | 제거됨. v3 Registry가 비어 보이면 `registry_auto.yaml` 항목을 덮어쓰던 결함 수정 | [F] PR #74 (`0535349`) |
| 2027 예행연습 | job은 성공이지만 `four-insurances`, `자동차_취등록세_계산기`는 2027 기준 **MISMATCH** | [F] 실행 산출물 `dryrun-2027-report` (`36be1ea`) |
| 콘텐츠 깊이 | 페이지 텍스트 약 1,000~4,700자. 중개수수료·연차 잔여일·전세월세가 가장 얇음 | [F] `_site` 측정. 글자 수는 현황일 뿐 품질 기준이 아니다 |
| 수익화 준비 | 광고 코드와 `ads.txt` 없음, `pre_adsense` 모드. `https://www.calcmate.kr`은 인증서 호스트 불일치 | [F] 실사이트 확인 |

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
- **정정 (개정 02):** 위 Registry 등록 방식은 폐기했다. 패리티 대상 발견은 읽기 전용이며 어떤 파일도 쓰지 않는다(PR #74). Registry 등록은 계산기 저장 경로(`app_factory.save_app`)에서만 한다.
- 선행: AP-2.4 · 위험: 낮음 · 완료 기준: dict 제거 후 15개 패리티 결과 동일 · 승인: **CODE**

#### AP-3.6 AI 호출·대체 경로 검증
- 목적: 콘텐츠·공식 제안 단계의 AI가 실제로 동작하고 실패 시 대체되는지 확인한다.
- 대상: `ai_provider.make_provider`·`retry_call`, `ai_roles`, 설정 fallback, `content/calculator/writer.generate_article`, SEO/FAQ 생성기
- 방법: 최소 호출 스모크(provider별 1회) + 강제 실패 시 대체 provider 전환 확인. 비용·로그 기록. `google.generativeai` 패키지 부재 확인 → Gemini 경로 사용 여부 [D].
- 완료 기준: provider별 성공/실패 표, 대체 경로 동작 증거 · 승인: **EXT** (+ 필요 시 **ENV**)

#### AP-3.7 생산 오케스트레이터와 실패 복구
- **보류 (개정 03, 14-3절).** 아래 정의는 재검토를 위해 보존한다.
- 목적: ①~⑨를 하나의 상태 기계로 실행하고, 실패 원인을 분류해 안전하게 재시도·재개한다.
- 재사용: `api/services/generation_job_store.py`(작업 상태), `build_calculator`, `calc_webapp_pipeline.run_calc_webapp_once`(자동 스케줄 골격), `deploy_freeze.is_frozen`
- 설계 [R]:
  - 단계 상태: `REQUESTED → SOURCED → EXTRACTED → SPEC_DRAFT → CODE_GENERATED → GT_GENERATED → PARITY_MATCH → CONTENT_READY → QA_PASS → AWAITING_HUMAN(H1~H4) → PR_OPEN`
  - 실패 분류: ENV(node·렌더러), EXT(AI·수집 네트워크), DATA(근거 충돌), PARITY(불일치), QA, LEGAL. ENV·EXT만 자동 재시도(지수 백오프, 최대 횟수), 나머지는 HOLD + 원인 보고.
  - 재개: 마지막 통과 단계부터. 산출물은 해시로 재사용.
  - 같은 입력이면 같은 결과(결정성)를 단계마다 기록.
- 완료 기준: 실패 주입 테스트(node 없음, AI 오류, 패리티 불일치, 근거 충돌)에서 올바른 HOLD·재시도 · 승인: **CODE**

#### AP-3.8 변경 이력·근거 추적 체인
- **자동화만 보류 (개정 03).** 근거 기록은 공통 제작 안내서 3·4절로 계속한다.
- 목적: 운영 페이지의 숫자 하나에서 출처 원문까지 거슬러 올라갈 수 있게 한다.
- 재사용 [F]: `js_node_runner` 운영 스크립트 해시 캡처(S6-5a), 예시 컨텍스트 engine provenance(S6-5b), content observation의 engine·input_fingerprint(S6-5c), DB `content_ssot_hash`, 스냅샷 해시, freeze baseline
- 추가 [R]: 원문 스냅샷 해시(AP-3.1) → registry 항목 `data_hash` → `engine_hash` → `result_hash` → 콘텐츠 `content_ssot_hash` → 스냅샷 → PR 커밋을 잇는 기록. REVISION-01 13절 계약 사용.
- [HOLD] 기존 15행 `content_ssot_hash` 기준선 기록은 DB 변경(D5).
- 완료 기준: 임의 계산기 1개에 대해 체인 조회 가능 · 승인: **CODE** (+ 기준선은 **DATA**)

#### AP-3.9 Git·PR 자동화와 직접 push 경로 정리
- **개정 03에서 둘로 나눔.** **AP-3.9-A** PR 자동화는 보류한다. **AP-3.9-B** 직접 push 정리는 유지한다: `deploy_app`의 master 직접 push 경로를 막는다. AP-3.7·6.3을 기다리지 않으며 승인은 CODE + GIT이다.
- 목적: 빌드 결과를 자동으로 브랜치·PR로 만든다. 병합은 H4.
- 대상: `modules/github_deployer.deploy_app`(현재 master 직접 push), `scripts/deploy_freeze_guard.py export`
- 변경 [R]: 직접 push 대신 브랜치 생성 → `_site/<slug>/**` + freeze baseline 커밋 → PR 생성 → CI. REVISION-01 8-3의 6개 조건 확인 전에는 기존 직접 push 경로 사용 중지.
- 선행: AP-1.5(토큰 PR 권한), AP-6.3(branch protection) · 위험: 중간
- 완료 기준: dry-run 계획 비교 → 실제 PR 1건 생성 · 승인: **CODE + GIT + EXT**

### 4단계 — 신규 계산기 자동생산 실증

#### AP-4.1 신규 계산기 1개 전체 실행
- **개정 03: "AI 직접 제작 실증"으로 바꾼다.** AP-3.7 대신 공통 제작 안내서의 절차로 실행한다. 제작자와 다른 에이전트가 정답과 검토를 맡고, 완료 기준은 AP-8.2의 합격 조건(14-5절)과 같다. 선행은 AP-9.1과 E5 결정이다. 아래의 오케스트레이터·실패 주입 조건은 적용하지 않는다.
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
- **개정 03: 먼저 시작한다.** 지금 있는 `detect_revisions`를 예약 실행한다. 감지와 알림만 하고 값은 바꾸지 않는다. AP-7.1의 5항목을 감지 대상에 넣는다. 법령 Open API 등 수집 확장(AP-3.1)은 선행 조건이 아니라 후속이다.
- 구현 (2026-12-23): `detect_revisions`는 매번 "변경"으로 나오고 시행 전 개정을 놓쳐, 연혁 목록을 읽는 `modules/law_watch.py`로 대신했다. 기록은 [AP-6.1 운영](AP-6.1_법령_감지_예약_운영.md).
- AP-3.1의 수집을 예약 실행으로 상시화. 대상: `worker_manager`, `revision_detector`. 결과는 텔레그램 요약(`_notify_summary`). 승인: **CODE**

#### AP-6.2 영향 계산기 자동 식별과 재검증
- **개정 03: 영향 계산기 식별과 기존 검증 재실행까지 자동으로 한다.** 코드·검증값 수정은 담당 에이전트가 하고 PR은 수동 절차로 만든다. 선행은 AP-6.1이다.
- 재사용: `registry_loader.find_impacted`, `revision_detector.analyze_impact`, `scripts/rms_impact.py`, `rewrite_pipeline.collect_rewrite_candidates`
- 흐름: 개정 이벤트 → 영향 계산기 → 새 기준으로 GT 재생성(AP-3.4) → 패리티 → 콘텐츠 재생성 draft → 빌드 → PR(AP-3.9). `rate_schedule`의 `effective_from` 기반 사전 빌드 포함.
- 사람: 승격(H3)과 병합(H4)만. 승인: **CODE**

#### AP-6.3 CI·릴리스 게이트 완결
- branch protection에서 CI Summary를 required check로 지정(사용자가 GitHub 설정에서 수행). PR 템플릿에 계산기별 검증 결과 첨부 자동화. 승인: **사용자 수행 + CODE**

#### AP-6.4 모니터링과 복구
- 운영 페이지 해시 감시(병합 커밋과 라이브 파일 비교), 계산 스모크(라이브 JS를 node로 실행해 GT와 비교), 실패 알림(`telegram_ops`). 이상 시 자동 롤백은 하지 않고 직전 커밋 되돌리기 PR을 자동 생성(H4로 병합). 승인: **CODE + EXT**

#### AP-6.5 운영 DB 외부 백업 (개정 03b)
- 목적: PC가 고장 나도 계산기 본문과 FAQ의 원본을 되살린다.
- 배경: `data/blog_auto.db`와 `data/backups`는 저장소에 올라가지 않고 같은 PC에 있다.
- 방법: 운영 DB의 사본을 다른 장치나 비공개 저장 공간에 정기적으로 보관한다. **공개 저장소에는 올리지 않는다.** 위치와 주기는 사용자가 정한다. 이미 따로 백업하고 있으면 그 방법을 기록하고 끝낸다.
- 선행: 없음 · 위험: 낮음 · 완료 기준: 사본으로 되살린 DB의 무결성 검사 통과, 계산기 본문이 원본과 같음 · 승인: **사용자 결정 + CODE + ENV**

#### AP-6.6 테스트와 CI 범위 정비 (개정 03e)
- 목적: 낡은 테스트를 고치고, 병합 전에 꼭 돌릴 테스트를 CI에 넣는다. 전체 321개 테스트 파일 중 CI가 돌린 것은 24개여서 낡은 테스트가 드러나지 않았다.
- 방법: `tests/ci_scope.yaml` 한 곳에서 범위를 정하고 `scripts/run_ci_tests.py`가 돌린다. 필수 테스트는 CI Summary의 조건이다. 전체 테스트는 매주 돌고, 실패하면 정기 실행이 실패로 남는다.
- 비밀 설정이나 운영 DB의 본문이 필요한 테스트는 이유와 함께 목록에 적고 뺀다. **고칠 수 있는 테스트를 통과시키려고 빼지 않는다.**
- 범위 밖: 제품 코드 수정, master 보호 설정(AP-6.3, 사용자)
- 선행: 없음 · 위험: 낮음 · 완료 기준: 필수 작업과 전체 작업이 CI에서 통과, 제외 항목마다 이유가 있음 · 승인: **CODE + GIT**

### 7단계 — 2027년 전환 (최우선, 최소 범위) — 개정 02

상세 절차는 [2027-01-01_RATE_SWITCH_PLAN.md](2027-01-01_RATE_SWITCH_PLAN.md)의 T-0~T-3과 [운영재개_런북.md](운영재개_런북.md) 3.1절을 따른다. **값과 그 값에 직접 딸린 안내문만 바꾼다.** 화면·본문 개선은 8단계에서 한다.

**7단계 수치의 확인 상태 (2026-12-22)**

| 항목 | 2026년 | 2027년 | 상태 | 근거 |
|---|---|---|---|---|
| 국민연금 근로자 부담 | 4.75% | **5.0%** (근로자·사용자 합계 10.0%) | VERIFIED | [국민연금법 부칙 제4조제1항](https://www.law.go.kr/lsInfoP.do?lsiSeq=270511)(법률 제20903호, 2025-04-02 공포): 2026년 1만분의 475, 2027년 1만분의 500. 저장 값 0.0475 / 0.05와 일치 |
| 최저임금 | 10,320원 | 10,700원 | 기존 VERIFIED 기록 유지 | P5 검증 보고서 (고시 제2026-60호) |
| 장기요양·고용보험 요율, 구직급여 상한, 건강보험료 상·하한 | 현행 값 | **미확정** | HOLD | 2026-12-22 중간 확인에서도 미공포·미고시. 장기요양 13.90%는 같은 날 국무회의 의결 보도가 있어 곧 공포될 수 있음. 재빌드 직전 재확인 |
| 사업소득 원천징수 (프리랜서) | 3% (지방소득세 포함 3.3%) | **2%** (포함 2.2%). 의료보건 용역, 보험모집인, 방문판매원, 음료품 배달판매원은 3% 유지 | VERIFIED | [소득세법 법률 제22151호](https://www.law.go.kr/법령/소득세법/(22151,20261222)) 제129조제1항제3호·부칙 제16조, 2026-12-22 공포. 지급일 기준. 계산기 코드 반영 PR #78(2487ec8), 운영 페이지는 AP-7.3 재빌드 때 반영 — [AP-7.2 보고](AP-7.2_2027_검증불일치_원인보고.md) |
| 전기차 취득세 감면 | 한도 140만원 | **미확정** | HOLD | 현행법은 2026-12-31까지. 2027년 90만원, 2028~2029년 70만원으로 줄여 연장하는 개정안이 [2026-12-21 국회 행정안전위원회를 통과](https://www.fnnews.com/news/202612211331426391)했다는 보도가 있다. 본회의 의결·공포는 확인되지 않음 |

4.75%와 5.0%는 충돌하는 값이 아니라 서로 다른 해의 값이다. 다시 빌드하지 않은 페이지는 2027년에도 2026년 값인 4.75%로 계산하므로 전환이 필요하다.

#### AP-7.1 재빌드 직전 공식 근거 재확인 (T-0)
- 목적: 확정되지 않은 값이 운영에 들어가지 않게 한다.
- 대상: 기존 T-0 4항목 + **전기차 취득세 감면(지방세특례제한법 제66조제4항)**. 전환 계획서와 런북의 T-0 목록에는 전기차 항목이 없으므로 이 계획에서 추가한다.
- 방법: law.go.kr 현행 조문·연혁과 전자관보에서 공포 여부, 시행일, 부칙 적용례를 확인한다. 언론 보도는 탐지 신호로만 쓰고 확정 근거로 쓰지 않는다.
- 선행: 없음 · 위험: 낮음 · 완료 기준: 5항목의 확인 날짜·공포번호·값 기록 · 테스트: 해당 없음 · 복구: 해당 없음 · 승인: **RO + DOC**

#### AP-7.2 2027년 검증값 준비와 불일치 처리
- 목적: 예행연습의 MISMATCH 2건을 원인별로 해소해 재빌드 차단을 막는다.
- 대상: `docs/contract_schema/instances/four-insurances.yaml`, `자동차_취등록세_계산기.yaml`, `scripts/verify_engine_parity_gt.py`, `scripts/dryrun_2027_rate_isolation.py`
- 방법: 케이스별 기대값과 실제값을 먼저 보고한다. [I] 검증값이 2026년 기준이라 생긴 것으로 보이나 케이스별 확인 전에는 확정하지 않는다. 기준일별 검증값을 두는 안과 예상하지 못한 MISMATCH면 예행연습 job을 실패시키는 안을 함께 낸다.
- 전기차 분기: 개정안이 공포되면 `modules/app_generator.py`의 감면 한도·종료일 변경이 필요하다(CODE). 공포되지 않으면 현행법대로 종료 처리한다. 공포 전에는 어느 쪽도 확정값으로 넣지 않는다.
- 선행: AP-7.1 (원인 보고는 먼저 가능) · 위험: 높음 (검증을 통과시키려고 기대값을 맞추는 것 금지)
- 완료 기준: 2027년 기준 15개 MATCH, 2026년 기준 결과 불변 · 테스트: 두 기준일의 독립 검증·패리티 · 복구: 커밋 되돌리기 · 승인: **DATA(GT) + CODE + GIT**

#### AP-7.3 전환 재빌드와 배포
- 목적: 운영 페이지를 2027년 기준으로 바꾼다.
- 일정 (개정 03): PR은 2026-12-31까지 만들고 병합은 2027-01-01 0시(KST) 이후에 한다. 상세는 [전환 계획서](2027-01-01_RATE_SWITCH_PLAN.md) 8절.
- 대상: `four-insurances`, `weekly-holiday-allowance`, `unemployment-benefit`, `자동차_취등록세_계산기`, `freelancer-tax-3p3`(세율과 안내문). 그 밖의 계산기가 바뀌면 중단한다.
- 옛 스크립트 방지 (개정 03b): 브라우저는 `script.js`를 최대 4시간 저장해 둔다(2026-12-23 공개 사이트에서 확인). 그대로 배포하면 재방문자에게 새 안내 문구와 옛 요율의 계산 결과가 함께 나올 수 있다. 전환 대상 페이지가 `script.js`를 부르는 주소에 내용에 따라 바뀌는 버전을 붙인다(예: `script.js?v=…`). 배포 후 옛 스크립트를 저장한 브라우저에서도 새 요율로 계산되는지 확인한다.
- 선행: AP-7.1, AP-7.2 · 위험: 높음 (운영 계산값)
- 완료 기준: 바뀐 상수가 확정 값과 일치, 나머지 10개 바이트 동일, 배포 후 실사이트 일치
- 테스트: `pre_build_qa`, 패리티, `deploy_freeze_guard`, 전체 CI · 복구: 되돌리기 PR · 승인: **DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.4 공통 화면 결함 수정 (개정 02a)
- 목적: 운영 중인 여러 계산기의 잘못된 동작을 품질 고도화보다 먼저 고친다.
- 대상: [AP-8.2 개선안](AP-8.2_시범_개선안_실업급여_4대보험.md) 2절의 C-1~C-4 — 결과 아래 끊긴 링크, 오류 뒤에 남는 이전 결과, 음수가 양수로 바뀌는 입력, 칸을 알려 주지 않는 오류 문구 — 와 [AP-8.4 설계](AP-8.4_공통_페이지_구조_설계.md) 7-1절의 C-5~C-9. `docs/cta_rules.yaml`, `templates/calculators/assets/components.js`, `number_input.js`
- 선행: 없음. 단, AP-7.3과 같은 PR에 섞지 않는다. AP-7.3 전에 배포까지 마치지 못하면 AP-7.3이 끝난 뒤에 시작한다. · 위험: 중간 (여러 페이지의 공통 코드)
- 완료 기준: 올바른 입력의 계산 결과 불변, 결과 링크 전부 정상, 오류 때 이전 결과가 보이지 않음, 음수에 안내 표시
- 테스트: 패리티, 오류 입력 테스트, 링크 확인, 데스크톱·휴대폰 화면 · 복구: 되돌리기 PR · 승인: **CODE + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.5 중복 FAQ 정리 (개정 02b)
- 목적: 본문 "FAQ"와 하단 "자주 묻는 질문"에 같은 질문이 두 번 나오지 않게 한다.
- 대상: 질문이 같은 4개 — BMI, 프리랜서, 육아휴직, 퇴직금. 본문 FAQ를 지우고 하단만 남긴다. 본문에만 있던 질문은 하단으로 옮긴다. 나머지 6개는 내용을 다시 쓸 때(AP-8.2·AP-9.1) 합친다.
- 방법: `scripts/merge_duplicate_faq.py`로 운영 DB를 바꾸고(미리보기·백업·원본 대조) 네 페이지를 다시 만든다.
- 선행: AP-7.4 · 위험: 낮음 (계산 코드 불변)
- 완료 기준: 네 페이지에 FAQ가 한 곳, 화면과 구조화 데이터의 질문이 같음, 사라진 질문 없음
- 테스트: `tests/test_ap75_single_faq.py` · 복구: `data/backups`의 백업 DB와 되돌리기 PR · 승인: **DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.6 BMI·퇴직금 본문 수정 (개정 02c)
- 목적: 설명이 계산 결과와 다르거나(BMI 판정 기준) 표기가 깨진(퇴직금 주의사항) 부분을 고친다.
- 대상: `bmi-calculator`, `severance-pay`의 본문과 FAQ. 계산 코드는 바꾸지 않는다.
- 방법: `scripts/fix_bmi_severance_content.py`로 운영 DB를 바꾸고(미리보기·백업·원본 대조) 두 페이지를 다시 만든다.
- 선행: AP-7.5 · 위험: 낮음 · 완료 기준: BMI 설명과 FAQ의 기준이 계산 코드와 같음, 모든 페이지에 별표 표기 없음
- 테스트: `tests/test_ap76_bmi_severance_content.py` · 복구: 백업에서 두 행 복원과 되돌리기 PR · 승인: **DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.7 사실 오류 11건 수정 (개정 02d)
- 목적: AP-8.5에서 찾은 A 등급 오류(이용자가 금액·자격·기한을 잘못 알 수 있는 것)를 고친다.
- 대상: 실업급여, 프리랜서, 육아휴직, 연차수당, 주휴수당, 군인 전역일, 자동차 취득세의 본문과 FAQ, 연차수당 결과 안내문 한 문장. 계산식은 바꾸지 않는다.
- 방법: `scripts/fix_fact_errors_content.py`로 운영 DB를 바꾸고(미리보기·백업·원본 대조) 해당 페이지를 다시 만든다.
- 선행: AP-8.5 · 위험: 낮음 · 완료 기준: 11건의 옛 문구가 없고, 예시 금액이 운영 JS 결과와 같음
- 테스트: `tests/test_ap77_fact_errors.py` · 복구: 백업에서 해당 행 복원과 되돌리기 PR · 승인: **DATA + CODE(문구) + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.8 기준 자료의 옛 설명 수정 (개정 02e)
- 목적: 본문을 다시 만들 때 AP-7.7에서 고친 오류가 돌아오지 않게 한다.
- 대상: 자동 작성이 참고하는 `docs/registry/`, `docs/legal_master/`, `docs/legal_basis.master.yaml`과 연차수당 기준 사례 문서의 연차 촉진(제61조제2항), 6+6 특례, 이륜차 세율 조건
- 방법: 설명 문구와 자료 버전·확인일만 바꾼다. 요율, 금액, 계산식, 운영 페이지, 운영 DB는 바꾸지 않는다.
- 선행: AP-7.7 · 위험: 낮음 · 완료 기준: 옛 설명이 기준 자료에 없고, 다시 만든 페이지가 배포본과 같음
- 테스트: `tests/test_ap78_reference_sources.py` · 복구: 되돌리기 PR · 승인: **CODE(기준 자료) + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.9 월세 환산 방법과 전기차 감면 기한 추가 (개정 02f)
- 목적: 월세를 잘못 넣거나 끝난 감면을 기대하지 않게 한다 (AP-8.5의 C1, C3).
- 대상: `real-estate-brokerage-fee`, `자동차_취등록세_계산기`의 본문과 FAQ. 계산식과 입력 화면은 바꾸지 않는다.
- 방법: `scripts/add_brokerage_ev_notes.py`로 운영 DB를 바꾸고(미리보기·백업·원본 대조) 두 페이지를 다시 만든다. 전기차 연장안은 공포 전이므로 쓰지 않는다.
- 선행: AP-8.5 · 위험: 낮음 · 완료 기준: 월세 예시가 운영 JS 결과와 같고, 감면 기한이 본문과 FAQ에 있음
- 테스트: `tests/test_ap79_brokerage_ev_notes.py` · 복구: 백업에서 두 행 복원과 되돌리기 PR · 승인: **DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.10 경차 겸 전기·수소차 안내 수정 (개정 02g)
- 목적: 본문의 "결과를 제공하지 않습니다"를 실제 계산 방식에 맞춘다 (AP-8.5의 B11).
- 대상: `자동차_취등록세_계산기`의 본문 한 문단. 계산식은 바꾸지 않는다.
- 방법: `scripts/fix_light_ev_note.py`로 운영 DB를 바꾸고(미리보기·백업·원본 대조) 페이지를 다시 만든다.
- 선행: AP-7.9 · 위험: 낮음 · 완료 기준: 본문 설명이 운영 JS의 동작과 같음
- 테스트: `tests/test_ap710_light_ev_note.py` · 복구: 백업에서 해당 행 복원과 되돌리기 PR · 승인: **DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-7.11 이용 측정에서 계산 결과 전송 중단 (개정 03b)
- 목적: 이용자의 계산 결과가 외부 측정 서비스로 나가지 않게 한다. 품질 기준 C4-1.
- 확인한 사실 (2026-12-22, 공개 사이트의 4대보험에서 전송 내용 확인): `result_view`가 대표 결과 값을 보낸다. 값에서 월급 등을 거꾸로 알 수 있다. 같은 코드가 전역일을 뺀 14개 계산기에 있다. 그중 7개는 입력과 결과 전체도 넘기지만 형식이 맞지 않아 `[object Object]`로 전송된다. 개인정보처리방침은 입력하는 정보를 수집하지 않고 브라우저에서만 처리한다고 안내한다.
- 추가로 확인한 경로: 수급·환급 여부가 드러나는 이벤트 이름, 결과에 따라 달라지는 링크와 조건부 FAQ의 질문. 함께 막았다.
- 방법: 측정 함수가 허용한 이벤트와 항목만 보내게 한다. 횟수를 세는 기능은 유지한다. 배포본 14개는 전체를 다시 만들지 않고 **공통 스크립트 부분만** 바꾼다. 프리랜서와 자동차는 다시 만들면 2027년용 계산 코드가 먼저 공개되기 때문이다.
- 결과 (2026-12-23): PR #103 병합·배포 완료. 공개 사이트의 4대보험에서 금액이 전송되지 않음을 확인했다. 기록은 [AP-7.11 점검](AP-7.11_이용측정_전송_점검.md).
- 선행: 없음. 사용자 결정에 따라 AP-7.3보다 먼저 배포했다 · 위험: 낮음 · 완료 기준: 계산한 뒤 전송 내용에 입력과 결과가 없음, 기존 입력의 계산 결과 불변 · 테스트: 전송 항목 검사, 패리티 · 복구: 되돌리기 PR · 승인: **CODE + GIT**, 병합은 **MERGE/DEPLOY**
- 이미 쌓인 측정 데이터의 처리와 개인정보처리방침 문구는 사용자가 결정한다.

#### AP-7.12 첫 화면 아이콘 교체 (개정 03d)
- 목적: 첫 화면의 카드를 그림으로 구분할 수 있게 한다.
- 방법: [적용 계획](AP-7.12_첫화면_아이콘_적용_계획.md)을 따른다. 계산기 페이지와 Registry는 바꾸지 않는다.
- 선행: AP-7.3 · 위험: 낮음 · 완료 기준: 적용 계획 5절 · 테스트: 카드별 아이콘과 대체 규칙, 검색·필터, 화면 확인 · 복구: 되돌리기 PR · 승인: **CODE + GIT**, 병합은 **MERGE/DEPLOY**

### 8단계 — 품질 기준과 시범 적용 — 개정 02

**원칙:** 품질 고도화는 설명을 길게 만드는 일이 아니다. 사용자가 **입력하고, 계산 과정을 이해하고, 결과를 해석하고, 실제 의사결정에 활용할 수 있게** 만드는 일이다. 글자 수는 합격 기준으로 쓰지 않는다.

**품질 축 (AP-8.1에서 항목별 합격 기준으로 확정)**

| 축 | 사용자가 할 수 있어야 하는 것 | 자동 검사 후보 |
|---|---|---|
| Q1 입력 | 자기 상황에 맞는 값을 헷갈리지 않고 넣는다 | 입력별 단위·범위·도움말, 경계·오류 입력 처리 |
| Q2 계산 과정 | 어떤 값이 어떤 순서로 적용됐는지 따라간다 | 단계별 중간값이 운영 JS 결과와 일치 |
| Q3 결과 해석 | 결과의 뜻과 포함·제외된 것을 안다 | 결과 항목별 해석, 상·하한 등 적용 조건 표시 |
| Q4 의사결정 | 조건을 바꿔 비교하고 다음 행동을 정한다 | 비교 사례가 운영 JS 결과와 일치, 다음 단계 안내 |
| Q5 신뢰 | 근거, 기준일, 예외, 한계를 확인한다 | 공식 출처·시행일 존재, 금지 조문·지난 값 차단 |
| Q6 고유성 | 다른 페이지와 구별되는 도움을 얻는다 | 페이지 간 문장 중복 측정, 관련 계산기 연결 |

계산 정확성은 Q1~Q6과 별개인 엔진 게이트(EQ-1~EQ-6)로 판정하고, 둘 다 합격해야 배포한다. 기준은 [AP-8.1 문서](AP-8.1_콘텐츠_품질기준_초안.md) 2절이다.

#### AP-8.1 콘텐츠 품질 기준 확정
- 목적: 자동생산 설계 전에 합격 기준을 하나로 정한다.
- 대상: 신규 기준 문서 1개. [CALCULATOR_QUALITY_STANDARD_V1.0.md](../CALCULATOR_QUALITY_STANDARD_V1.0.md), [QUALITY_STANDARD_V1.2.md](../QUALITY_STANDARD_V1.2.md), `CQ-08` 정책, 현재 자동 검사와 항목별로 대조한다.
- 방법: Q1~Q6마다 합격·불합격 예시와 판정 방법(자동 / 사람)을 적는다. 사람 판정은 H1~H3에 해당할 때만 남긴다. 기존 문서의 항목은 유지·대체·폐기 중 하나로 표시한다.
- 선행: 없음 (7단계와 병행 가능한 문서 작업) · 위험: 낮음 · 완료 기준: 모든 항목에 판정 방법이 있고 사용자가 승인 · 테스트: 해당 없음 · 복구: 문서 되돌리기 · 승인: **DOC**, 기준 확정은 사용자

#### AP-8.2 시범 적용 (실업급여·4대보험)
- 목적: 기준이 실제 페이지에서 통하는지 확인하고 본보기를 만든다.
- 대상: `unemployment-benefit`, `four-insurances` (사용자 확정 2026-12-22)
- 방법: 변경 전 화면·계산 결과를 기록하고 Q1~Q6으로 개선한다. 입력이나 공식이 늘면 검증값을 먼저 만든다. 검색 데이터가 있으면 개선 내용의 우선순위에 반영한다.
- 개정 03: 공통 틀 작업은 AP-8.7로 옮겼다. 하나는 Claude, 하나는 GPT가 만들고 서로 검토한다. 합격 조건은 14-5절이 우선한다.
- 선행: AP-7.3, AP-8.1, AP-8.3-U, AP-8.4, AP-8.6, AP-8.7, AP-8.8 · 위험: 중간 · 완료 기준: 2개 모두 기준 통과, 기존 입력의 계산 결과 불변, 법령 문구·제목 소실 없음
- 테스트: 패리티, `content_integrity`, 모바일·데스크톱 화면 확인 · 복구: 되돌리기 PR · 승인: **CODE + DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-8.3 템플릿과 자동 검사 반영
- 목적: 계산기 수가 늘어도 품질이 떨어지지 않게 한다.
- 대상: `modules/app_generator.py`, `content/calculator/writer.py`, `content/calculator/example_builder.py`, `modules/content_integrity.py`, `modules/content_quality/`, `modules/review_center.pre_build_qa`
- 방법: 시범에서 검증된 구성을 템플릿으로 옮긴다. 기준 미달·검사 불가는 통과가 아니라 차단한다. 검사용 문구만 채운 페이지가 통과하지 않는지 확인한다.
- 선행: AP-8.2 · 위험: 중간 · 완료 기준: 항목별 불량 예시가 차단되고 시범 2개가 통과 · 테스트: 항목별 통과·실패 테스트 · 복구: 커밋 되돌리기 · 승인: **CODE + GIT** · 관련: CQ-20 (설계의 2·3단계. 1단계는 AP-8.8)
- **별도 개선 항목 (개정 02c, 미착수):** 지금은 페이지를 만들 때 요율과 화면이 함께 바뀐다. 아래 두 기능은 AP-8.3의 기본 완료 기준과 따로 승인하고 완료를 판정한다.
  - **AP-8.3-R 요율만 재빌드:** 요율과 그에 따른 계산 결과·기준일만 바꾼다. 화면 틀과 본문이 달라지면 차단한다.
  - **AP-8.3-U 화면만 재빌드:** 화면 틀만 바꾼다. 계산 코드, 요율, 계산 결과가 달라지면 차단한다.

#### AP-8.4 공통 페이지 구조 분석·설계 (개정 02a)
- 목적: 시범 제작 전에 모든 계산기가 함께 쓸 페이지 구조를 정한다. 번호는 식별자이며 **AP-8.2보다 먼저** 한다.
- 대상: 운영 중인 15개 페이지와 `templates/calculators/`. 설계 문서 1개
- 방법: 현재 구조와 차이점, 휴대폰 화면, 검색용 구조를 읽기 전용으로 분석하고 입력·결과·해설·근거·관련 계산기의 배치를 설계한다. 공통 템플릿과 계산기별 콘텐츠를 나눈다. 다른 사이트의 문구·화면·배치는 복제하지 않는다.
- 선행: AP-8.1 · 위험: 낮음 · 완료 기준: 15개의 현재 구조가 정리되고, 영역마다 담당 품질 항목과 데이터 출처가 정해지며, 사용자가 승인 · 테스트: 해당 없음 · 복구: 문서 되돌리기 · 승인: **RO·DOC**, 구조 확정은 사용자. 구현은 AP-8.2, 확대는 AP-8.3·9.1

#### AP-8.5 15개 본문 사실 점검 (개정 02c)
- 목적: 본문과 FAQ의 법령, 숫자, 예시가 공식 원문과 계산 결과에 맞는지 확인한다.
- 대상: 운영 중인 15개 페이지. 점검 문서 1개
- 방법: 공식 원문과 배포된 계산 코드로 대조한다. 확인하지 못한 내용은 추정하지 않고 내부 목록에만 적는다.
- 선행: 없음 · 위험: 낮음 · 완료 기준: 15개 모두 점검 결과가 있고 오류마다 근거와 위치가 있음 · 테스트: 해당 없음 · 복구: 문서 되돌리기 · 승인: **RO·DOC**. 발견한 오류의 수정은 별도 작업과 승인

#### AP-8.6 AI 공통 제작 안내서 (개정 03)
- 목적: 어느 에이전트가 만들어도 같은 구조와 품질이 나오게 한다.
- 대상: [AP-8.6_AI_공통_제작_안내서.md](AP-8.6_AI_공통_제작_안내서.md) 1개. 기존 기준은 복사하지 않고 연결한다.
- 선행: 없음 · 위험: 낮음 · 완료 기준: 순서, 수정 가능한 원본, 금지, 증거, 검토 항목이 있고 사용자가 병합 승인 · 테스트: 해당 없음 · 복구: 문서 되돌리기 · 승인: **DOC + GIT**

#### AP-8.7 공통 템플릿에 새 페이지 구조 반영 (개정 03)
- 목적: 시범에서 템플릿을 고치지 않고 계산기의 특성을 표현할 수 있게 한다.
- 대상: `templates/calculators/`, `modules/app_generator.py`의 화면 조립 부분. AP-8.4의 구조, 결과 카드, 표시 정의. 10절의 공통 기능과 화면 상태를 포함한다
- 방법: AP-8.2에 있던 공통 틀 작업을 떼어 **별도 PR**로 먼저 한다. 표시 정의가 없는 계산기는 지금 화면을 그대로 쓴다.
- 선행: AP-7.3, AP-8.3-U · 위험: 중간 · 완료 기준: 기존 15개 페이지가 바이트까지 그대로이고, 표시 정의가 있는 시험용 계산기가 새 구조로 나옴 · 테스트: 15개 비교, 화면 확인 · 복구: 되돌리기 PR · 승인: **CODE + GIT**, 병합은 **MERGE/DEPLOY**

### 9단계 — 재생산·확장·수익화 — 개정 02

#### AP-8.8 본문 예시 검증 1단계 (개정 03c)
- 목적: 시범 원고의 계산 예시를 계산기 결과와 문장 단위로 비교한다.
- 대상: 새 검사기와 `docs/content_examples/`의 4대보험·실업급여 예시 파일
- 방법: [CQ-20 설계](CQ-20_본문_예시_검증_설계.md)의 1단계. 결과만 보고하고 저장이나 빌드를 막지 않는다. 나머지 계산기와 차단은 AP-8.3에서 한다.
- 선행: AP-7.3 · 위험: 낮음 · 완료 기준: 설계 6절의 합격 시험 통과, 기존 저장 동작 불변 · 테스트: 합격 시험 · 복구: 커밋 되돌리기 · 승인: **CODE + GIT** · 관련: CQ-20

#### AP-9.1 기존 13개 재생산
- 목적: 새 생산 방식을 이미 검증된 계산기로 증명한다.
- 대상: 시범 2개를 뺀 13개 — `annual-leave-allowance`, `annual-leave-remaining`, `bmi-calculator`, `freelancer-tax-3p3`, `jeonse-vs-monthly`, `loan-repayment-calculator`, `military-discharge-date`, `real-estate-brokerage-fee`, `severance-pay`, `weekly-holiday-allowance`, `연말정산_환급액_계산기`, `육아휴직_급여_계산기`, `자동차_취등록세_계산기`
- **개정 03:** 담당 에이전트가 계산기별로 원본을 고치고 기존 빌드로 만든다. AP-3.7은 선행이 아니다. 완성 페이지를 직접 고친 것은 완료로 인정하지 않는다.
- 선행: AP-8.2, AP-8.3 · 위험: 높음 (운영 콘텐츠 회귀) · 완료 기준: 13개 모두 품질 기준과 패리티 통과, 의도하지 않은 계산값·법령 문구 변경 0
- 테스트: 패리티, 소실 비교, 전체 CI · 복구: 계산기별 되돌리기 PR · 승인: **EXT + DATA + GIT**, 병합은 **MERGE/DEPLOY**
- 신규 1개 전체 생산은 기존 **AP-4.1**이 담당한다. 새 작업을 만들지 않는다.

#### AP-9.2 주제 선정
- 목적: 수요가 있고 정확히 만들 수 있는 주제부터 만든다.
- 방법: 검색 데이터, 공식 근거 유무, 기존 계산 유형으로 표현 가능한지, 기존 계산기와의 연결로 점수를 매긴다. 다른 사이트는 분야와 깊이만 참고하고 문구·화면·구성을 복제하지 않는다. 검색어 변형마다 페이지를 나눠 만들지 않는다.
- 선행: AP-9.4 · 위험: 낮음 · 완료 기준: 근거가 적힌 후보 목록과 첫 10개 · 테스트: 해당 없음 · 복구: 해당 없음 · 승인: **RO + DOC**, 선정은 사용자

#### AP-9.3 10개 단위 확장
- 목적: 품질과 성과를 확인하며 늘린다.
- 방법: 한 묶음은 10개 안팎. 배포 후 색인·노출·클릭을 검토한 뒤에만 다음 묶음을 시작한다. 성과가 없는 유형은 중단하고 원인을 기록한다.
- 선행: AP-4.1, AP-9.1, AP-9.2 · 위험: 중간 (가치 없는 대량 페이지는 [Google 스팸 정책](https://developers.google.com/search/docs/essentials/spam-policies) 위반) · 완료 기준: 묶음별 생산 로그와 검토 기록 · 테스트: 품질 기준·패리티·CI · 복구: 계산기별 비공개 또는 되돌리기 PR · 승인: 묶음마다 **EXT + DATA + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-9.4 검색 색인·유입 데이터 수집 (병행)
- 목적: 품질 개선과 주제 선정의 근거를 모은다.
- 현재: Search Console과 네이버 서치어드바이저는 사용자가 이미 신청했다(2026-12-22 사용자 확인). 색인 상태와 수치는 아직 미확인 [U].
- 방법: 색인 수와 제외 이유, 검색어·페이지별 노출·클릭·순위를 주기적으로 기록한다. 처음에는 사용자가 화면이나 내보내기 파일을 제공하고, API 자동 수집은 별도 승인으로 검토한다. 검색 데이터 원본은 공개 저장소에 올리지 않는다.
- 선행: 없음 · 위험: 낮음 · 완료 기준: 첫 기준선과 갱신 주기 확정 · 테스트: 해당 없음 · 복구: 해당 없음 · 승인: **RO + DOC**, API 연동은 **EXT**

#### AP-9.5 광고 신청 준비
- 목적: 신청 전에 고칠 수 있는 결함을 없앤다.
- 대상: `www.calcmate.kr` 인증서·리디렉션, 소개 페이지의 운영자·검증 방법·법령 갱신 기록, 개인정보처리방침, 얇은 페이지
- 선행: AP-8.3 (www 인증서는 먼저 가능) · 위험: 중간 (DNS 변경은 사용자) · 완료 기준: 점검표 전 항목 확인 · 테스트: 실사이트 접속 확인 · 복구: 이전 DNS·페이지로 되돌리기 · 승인: **CODE + GIT**, DNS·병합은 별도

#### AP-9.6 애드센스 신청과 적용
- 목적: 초기 성과를 확인한 뒤 수익화한다.
- 방법: 첫 묶음의 색인과 검색 유입을 확인한 뒤 사용자가 직접 신청하고 약관에 동의한다. 승인되면 `ads.txt`와 광고 코드를 넣고, 입력·결과 사용을 방해하지 않는지 확인한다. 승인은 보장되지 않으며 거절되면 사유를 기록하고 품질 항목으로 돌려보낸다.
- 선행: AP-9.3 첫 묶음 검토, AP-9.5 · 위험: 중간 · 완료 기준: 신청 결과와 적용 후 성능·사용성 확인 기록 · 테스트: 모바일·데스크톱 화면 · 복구: 광고 설정 끄기 · 승인: 신청은 **H4(사용자)**, 적용은 **CODE + GIT**, 병합은 **MERGE/DEPLOY**

#### AP-9.7 발행된 블로그 글의 지난 수치 점검 (개정 03)
- 목적: 해가 바뀐 뒤 지난 요율이 남은 글을 찾는다.
- 대상: 발행된 글 11개(운영 DB 기준, 2026-12-22). 글 내용은 아직 확인하지 않았다.
- 선행: AP-7.3 · 위험: 낮음 · 완료 기준: 글마다 법령 수치, 기준일, 현재 기준과의 차이가 정리됨 · 테스트: 해당 없음 · 복구: 해당 없음 · 승인: **RO·DOC**. 발행된 글의 수정은 별도 승인

#### AP-9.8 블로그 자동화 재가동 (개정 03)
- 목적: 멈춘 발행을 원인부터 확인하고 안전하게 다시 돌린다. 마지막 발행 기록은 2026-09-14다.
- 방법: ① 중단 원인 조사(RO, 먼저 가능) ② 공통 기준 데이터 연결 ③ 재가동. 글에 요율을 복사해 두지 않고 기준 데이터의 항목을 참조하며, 기준일과 검증 상태를 확인한다. 미확인 값이 있으면 발행을 막는다.
- 선행: 재가동은 AP-8.2, AP-9.7 · 위험: 중간 (잘못된 수치의 공개) · 완료 기준: 원인 기록, 미확인 수치 차단 테스트, 시험 발행 확인 · 복구: 예약 발행 끄기 · 승인: 조사는 **RO**, 구현·재가동은 **CODE + EXT**

---

## 6. 실행 순서와 의존 관계

> 아래 도표와 권장 순서는 개정 01 기록이다. 1~6단계 안의 의존 관계는 유효하지만, **전체 순서는 14절이 우선한다.**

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
| AP-7.1 | ● | ● | | | | | | |
| AP-7.2 | | | ● | ● | | | ● | 별도 |
| AP-7.3 | | | | ● | | | ● | 별도 |
| AP-7.4 | | | ● | | | | ● | 별도 |
| AP-7.5 | | | | ● | | | ● | 별도 |
| AP-7.6 | | | | ● | | | ● | 별도 |
| AP-7.7 | | | ● | ● | | | ● | 별도 |
| AP-7.8 | | | ● | | | | ● | 별도 |
| AP-7.9 | | | | ● | | | ● | 별도 |
| AP-7.10 | | | | ● | | | ● | 별도 |
| AP-7.11 | | | ● | | | | ● | 별도 |
| AP-7.12 | | | ● | | | | ● | 별도 |
| AP-8.1 | | ● | | | | | | |
| AP-8.2 | | | ● | ● | | | ● | 별도 |
| AP-8.3 | | | ● | | | | ● | 별도 |
| AP-8.4 | ● | ● | | | | | | |
| AP-8.5 | ● | ● | | | | | | |
| AP-8.6 | | ● | | | | | ● | 별도 |
| AP-8.7 | | | ● | | | | ● | 별도 |
| AP-8.8 | | | ● | | | | ● | 별도 |
| AP-9.1·9.3 | | | | ● | | ● | ● | 별도 |
| AP-9.2·9.4 | ● | ● | | | | (9.4 API ●) | | |
| AP-9.7 | ● | ● | | | | | | |
| AP-9.8 | ● | | ● | | | ● | ● | 별도 |
| AP-9.5·9.6 | | | ● | | | | ● | 별도 (DNS·신청은 사용자) |

문서 작성·PR 생성 승인은 병합 승인이나 구현 승인을 포함하지 않는다.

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
| 보도·예고만 있는 법령 값을 확정값으로 사용 (개정 02) | 법적·금전적 오안내 | 공포본 확인 전 HOLD, AP-7.1 |
| 기준만 통과하는 형식적 콘텐츠 (개정 02) | 품질 저하, 스팸 판정 | Q1~Q6 판정, 불량 예시 테스트, 10개 단위 검토 |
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
| E8 | 전기차 감면 2027년 처리 | 공포본 확인 후 결정. 공포 전에는 HOLD | HOLD |
| E9 | 다음 묶음으로 넘어가는 색인·유입 기준 | 첫 기준선(AP-9.4) 확보 후 수치 결정 | PENDING |
| E10 | 애드센스 신청 시점의 구체 기준 | 첫 묶음 검토 후 결정 | PENDING |
| E11 | 기존 품질 기준 문서 2개의 승계 방식 | 항목별 유지·대체·폐기 표시 후 새 문서로 일원화 | 확정 (사용자 2026-12-22, AP-8.1 문서 7절) |
| E12 | 2027년 전환의 병합 시점 | 2027-01-01 0시(KST) 이후. 준비와 PR은 2026-12-31까지 | 확정 (사용자 2026-12-22) |
| E13 | 계산기 제작 방식 | AI가 원본을 작성하고 기존 빌드가 페이지를 생성. 전체 자동 실행은 보류 | 확정 (사용자 2026-12-22) |
| (REVISION-01) | D1~D6 | REVISION-01 16절 참조 | PROPOSED/HOLD/PENDING |

---

## 10. 미확인 항목

1. 전체 테스트 실패 현황 — "95건 실패" 기록이 저장소에 없다 → AP-1.2
2. GitHub branch protection의 required check 설정 → AP-6.3
3. AI provider별 실호출 성공 여부 → AP-3.6
4. 법령 Open API 신청·승인 상태 → AP-3.1 선행
5. 운영 서버(calcmate.kr) 파일과 master `_site`의 현재 일치 여부(D185에서는 일치) → AP-6.4
6. `example_builder`의 운영 JS 소비 범위 — 일부 provider에 Python 계산이 남아 있는지 함수 단위 확인 필요 → AP-5.1

개정 02 갱신 (2026-12-22): 1번은 AP-1.2에서 해소(실패 0건 기록), 2번은 **설정 없음**으로 확인, 5번은 비교한 36개 파일 일치 확인. 3·4·6번은 그대로 미확인이다. 추가 미확인:

7. PR #68~#73의 사용자 승인 기록 → 13-4절
8. Search Console·네이버 서치어드바이저의 색인·유입 현황 → AP-9.4
9. 전기차 감면 개정안의 본회의 의결·공포 여부 → AP-7.1

---

## 11. 변경 이력

| 버전 | 날짜 | 내용 | 상태 |
|---|---|---|---|
| 01 | 2026-12-20 | 최초 작성: 목표·사람 개입 경계·기준선·①~⑩ 매핑·AP-1.1~AP-6.4·순서·승인 매트릭스 | PLAN_PROPOSED |
| 01a | 2026-12-20 | 12절 작업 상태표 추가, 에이전트 공통 규칙을 `CLAUDE.md`·`AGENTS.md`에 연결 | PLAN_PROPOSED |
| 01b | 2026-12-21 | 12절 상태표 갱신: 미병합 AP 작업을 IN_PROGRESS(PR 리뷰 중)으로 기록, DONE은 병합 커밋 SHA가 확인된 AP-1.1·AP-2.1만 유지 | PLAN_PROPOSED |
| 01c | 2026-12-21 | 12절 상태표 갱신: PR #58·#59·#60·#61·#62·#63·#65 병합 완료에 따라 AP-1.2·1.3·1.4·1.5·2.2·2.3·2.4·2.5·2.6·3.3·3.5를 DONE(병합 커밋 SHA)으로 기록 | PLAN_PROPOSED |
| 02 | 2026-12-22 | 생산 전략 변경: 2027년 전환 최우선(최소 범위), 품질 기준을 자동생산 설계보다 먼저 확정, 시범 2개 → 템플릿·자동 검사 → 13개 재생산·신규 1개 → 10개 단위 확장 → 애드센스. 7~9단계와 13절 추가. 기존 완료 기록·증거·승인 구분 보존. 국민연금 2027년 5.0% 공식 근거 재확인, 전기차 감면 HOLD. AP-3.5 Registry 등록 방식 정정(PR #74) | PLAN_PROPOSED |
| 02a | 2026-12-22 | AP-7.4(공통 화면 결함 수정)와 AP-8.4(공통 페이지 구조 설계) 추가. AP-8.4를 AP-8.2의 선행 작업으로 지정 | 사용자 승인 (작업 추가). 구현은 별도 승인 |
| 02b | 2026-12-22 | AP-7.5(중복 FAQ 정리) 추가 | 사용자 승인 (운영 DB 본문 수정과 PR 생성). 병합은 별도 승인 |
| 02c | 2026-12-22 | AP-7.6(BMI·퇴직금 본문 수정)과 AP-8.5(15개 본문 사실 점검) 추가. AP-8.1 기준에 4가지 보완. AP-8.3에 요율만·화면만 재빌드를 별도 개선 항목으로 기록. AP-7.5 완료 반영 | 사용자 승인 (PR 생성). 병합과 구현은 별도 승인 |
| 02d | 2026-12-22 | AP-7.7(사실 오류 11건 수정) 추가. AP-7.6·AP-8.5 완료 반영 | 사용자 승인 (운영 DB 본문 수정과 PR 생성). 병합은 별도 승인 |
| 02e | 2026-12-22 | AP-7.8(기준 자료의 옛 설명 수정) 추가. AP-7.7 완료 반영 | 사용자 승인 (PR 생성). 병합은 별도 승인 |
| 02f | 2026-12-22 | AP-7.9(월세 환산 방법과 전기차 감면 기한 추가) 추가. AP-7.8 완료 반영 | 사용자 승인 (운영 DB 본문 수정과 PR 생성). 병합은 별도 승인 |
| 02g | 2026-12-22 | AP-7.10(경차 겸 전기·수소차 안내 수정) 추가. AP-7.9 완료 반영 | 사용자 승인 (운영 DB 본문 수정과 PR 생성). 병합은 별도 승인 |
| 02h | 2026-12-22 | AP-7.1 중간 확인과 AP-7.2 예행연습 불일치 원인 기록. AP-7.10 완료 반영 | 사용자 승인 (문서 PR 생성). 병합은 별도 승인 |
| 03 | 2026-12-22 | 제작 방식 전환(AI 직접 제작 + 기존 빌드), AP-3.7·3.8·3.9의 자동화 보류, 선행 조건 조정, AP-8.6·8.7·9.7·9.8 추가, 2027년 전환 시점을 1월 1일로 변경, 14절 추가 | 사용자 승인 (문서 PR 생성). 병합과 구현은 별도 승인 |
| 03a | 2026-12-22 | AP-7.2 예행연습 도구 수정과 전환 준비 변경안 반영. AP-8.6 완료 반영 | 사용자 승인 (도구 수정과 PR 생성). 병합은 별도 승인 |
| 03b | 2026-12-22 | AP-8.1에 접근성·용어·공통 틀 버전·이용 측정 기준(C1~C4), AP-8.4에 공통 기능·화면 상태·미루는 항목(10절) 보완. AP-6.5(운영 DB 외부 백업)와 AP-7.11(이용 측정의 결과 전송 중단) 추가. AP-7.11 완료 반영, AP-7.3에 옛 스크립트 방지 추가 | 사용자 승인. AP-7.11은 작성 중 발견해 사용자 승인으로 먼저 처리. 다른 항목의 구현은 별도 승인 |
| 03c | 2026-12-23 | AP-8.8(본문 예시 검증 1단계) 추가, AP-8.2의 선행으로 지정. CQ-20 설계의 2·3단계는 AP-8.3에 연결 | 사용자 승인 (설계의 권고안 4가지와 순서). 구현은 별도 승인 |
| 03d | 2026-12-23 | AP-7.12(첫 화면 아이콘 교체) 추가 | 사용자 승인 (아이콘 원본과 적용 계획의 문서 PR 생성). 구현과 병합은 별도 승인 |
| 03e | 2026-12-23 | AP-6.6(테스트와 CI 범위 정비) 추가. AP-8.3-U와 AP-6.2를 2027년 전환 전에 진행. AP-8.8은 전환 뒤 첫 작업으로 유지하고 AP-8.7·8.2가 뒤따름. 선행이 끝난 AP-5.4·5.5·5.7·6.2의 상태 정정 | 사용자 승인 (실행 순서와 PR 생성). 병합은 별도 승인 |

---

## 12. 작업 상태표

여러 세션·에이전트가 같은 작업을 동시에 잡거나 끝난 작업을 반복하지 않도록, **AP 작업의 상태는 이 표 한 곳에서만 관리한다** (`CQ-xx`는 [계산기_품질강화_TODO.md](계산기_품질강화_TODO.md)).

갱신 규칙:

- 작업을 시작할 때 `IN_PROGRESS`로 바꾸고 담당(세션·브랜치)을 적는다. 이미 `IN_PROGRESS`인 작업은 시작하지 않는다.
- `DONE`은 병합 후 커밋 SHA를 확인한 뒤에만 쓰고, 증거(테스트 결과 요약, 병합 커밋 SHA, PR 번호)를 함께 적는다. 병합 전 리뷰 중인 작업은 `IN_PROGRESS(PR 리뷰 중)`으로 적는다.
- `BLOCKED`는 사유와 필요한 승인·선행 작업을 적는다.
- 승인 구분이 RO·DOC가 아닌 작업은 사용자 승인 기록(날짜·범위)을 비고에 적는다.

상태 값: `TODO` · `IN_PROGRESS` · `IN_PROGRESS(PR 리뷰 중)` · `BLOCKED` · `HOLD`(계획 개정으로 보류, 재평가 전에는 시작하지 않음) · `DONE` · `DROPPED`(계획 개정으로 제외)

| ID | 작업 | 승인 구분 | 상태 | 담당 | 증거 | 갱신일 | 비고 |
|---|---|---|---|---|---|---|---|
| AP-1.1 | DB↔운영 정본 판정표 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.1_DB_운영_정본_판정표.md | 2026-12-21 | 15개×4구역 정본 판정 완료; 병합 필요 8건 H1/H2 사유 기록; PR #56 병합(97f09c8) |
| AP-1.2 | 전체 테스트 현황 재측정 | RO | DONE | freebuff | docs/calculator_factory/AP-1.2_전체테스트_현황재측정.md, PR #65 | 2026-12-21 | 4,803개 수집, 종료 코드 0, 실패 0건; PR #65 병합(5eb726c) |
| AP-1.3 | 성능 기준선 재측정 | RO | DONE | freebuff | docs/calculator_factory/AP-1.3_성능기준선.md, perf_baseline_20261220.json, PR #65 | 2026-12-21 | 15개 계산기 build median 2.23s, p95 5.21s; PR #65 병합(5eb726c) |
| AP-1.4 | 기준 데이터 v2·v3·엔진 매핑표 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.4_기준데이터_v2_v3_엔진_매핑표.md, PR #65 | 2026-12-21 | 15 slugs × 3 소스 매핑; 충돌 17건, 누락 3건(bmi/jeonse/loan) 기록; PR #65 병합(5eb726c) |
| AP-1.5 | 외부 의존성 실호출 점검 계획 | RO·DOC | DONE | freebuff | docs/calculator_factory/AP-1.5_외부의존성_실호출_점검계획.md, PR #65 | 2026-12-21 | 11개 서비스 최소 호출 목록·비용·노출 범위 기록; 실호출 없음; PR #65 병합(5eb726c) |
| AP-2.1 | DB 정본화 | DATA | DONE | freebuff | docs/calculator_factory/AP-2.1_DB_정본화_결과.md | 2026-12-21 | 메타데이터 3건 + 빈 본문 3건 역반영 완료; PR #56 병합(97f09c8). 후속 운영 콘텐츠 전체 복원은 2026-12-21 승인으로 별도 수행(PR #60) |
| AP-2.2 | military 생성 경로 수정 | CODE·GIT | DONE | freebuff | PR #58 (ap-2.2-2.3-military-qa) | 2026-12-21 | AP-2.3과 같은 PR; PR #58 master 병합(9bfbb1b) |
| AP-2.3 | QA 구조 검사 보강 | CODE·GIT | DONE | freebuff | PR #58 (ap-2.2-2.3-military-qa) | 2026-12-21 | PR #58 master 병합(9bfbb1b) |
| AP-2.4 | jeonse·military 독립 검증 | DATA·CODE·GIT | DONE | freebuff | PR #59 (ap-2.4-2.5-verification-policy) | 2026-12-21 | 비수치 비교 규칙 포함; PR #59 병합(68ad55f) |
| AP-2.5 | UNDETERMINED 통과 정책 보완 | CODE·GIT | DONE | freebuff | PR #59 (ap-2.4-2.5-verification-policy) | 2026-12-21 | AP-2.4와 같은 PR; PR #59 병합(68ad55f) |
| AP-2.6 | 15개 재빌드 검증과 반영 | GIT | DONE | freebuff | PR #60 (ap-2.6-site-sync) | 2026-12-21 | 운영 콘텐츠 복원 후 재생성, 구조 검사 PASS·FREEZE_GUARD_OK; PR #60 병합(1616ebb), master 반영 PR #58(9bfbb1b) |
| AP-3.1 | 공식 자료 수집 자동화 | CODE·ENV·EXT·GIT | BLOCKED | | | 2026-12-20 | AP-1.5, Open API 신청 상태 확인 |
| AP-3.2 | 자료 분석 자동화 | CODE·EXT | BLOCKED | | | 2026-12-20 | AP-3.1 선행 |
| AP-3.3 | 계산 유형 라이브러리 | CODE | DONE | freebuff | PR #61 (ap-3.3-calculator-archetypes) | 2026-12-21 | 테스트 18 passed; PR #61 병합(a47b181) |
| AP-3.4 | 독립 검증값 자동 생성 | CODE·DATA | BLOCKED | | | 2026-12-20 | AP-3.2·3.3 선행 |
| AP-3.5 | 계약 기반 패리티 자동 등록 | CODE | DONE | freebuff | PR #62 (ap-3.5-contract-parity) | 2026-12-21 | 로컬 테스트 91 passed; PR #62 병합(6ea689a); CI 게이트 PR #63 병합(fe3aa7c); 후속 결함 수정 PR #74 병합(0535349) |
| AP-3.6 | AI 호출·대체 경로 검증 | EXT | BLOCKED | | | 2026-12-20 | AP-1.5 선행 |
| AP-3.7 | 생산 오케스트레이터·실패 복구 | CODE | HOLD | | | 2026-12-22 | 개정 03: 보류. AP-9.1 완료 뒤 필요성 재평가 |
| AP-3.8 | 근거 추적 체인 (자동화) | CODE (+DATA) | HOLD | | | 2026-12-22 | 개정 03: 자동화 보류. 근거 기록은 AP-8.6 절차로 유지 |
| AP-3.9-A | PR 자동화 | CODE·GIT·EXT | HOLD | | | 2026-12-22 | 개정 03: 보류. PR은 수동 절차 |
| AP-3.9-B | 직접 push 정리 | CODE·GIT | DONE | Claude | PR #110(dd44d07), tests/test_ap39b_no_direct_push.py | 2026-12-23 | 계산기 배포와 사이트 페이지 배포의 master 직접 push를 모두 차단. 2026-12-23 12:01 서비스 다시 시작 후 적용. 터미널 push는 AP-6.3에서 다룸 |
| AP-4.1 | 신규 계산기 AI 직접 제작 실증 | CODE·DATA·GIT | BLOCKED | | | 2026-12-22 | 개정 03: AP-9.1 선행, E5 결정. 3단계 완료 조건은 제외 |
| AP-5.1 | example_builder 일원화 확인 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-4.1 이후 |
| AP-5.2 | 테스트 mirror → GT JSON | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-4.1 이후 |
| AP-5.3 | `_compute_js` 분기 → 계산 유형 | CODE·GIT | BLOCKED | | | 2026-12-20 | AP-3.3·AP-4.1 이후 |
| AP-5.4 | 기준 데이터 값 필드 일원화 | DATA·CODE·GIT | TODO | | | 2026-12-23 | 선행 AP-1.4 완료. 전환 뒤 진행. 구현은 별도 승인 |
| AP-5.5 | node 일괄 실행·병렬화·캐시 | CODE·GIT | TODO | | | 2026-12-23 | 선행 AP-1.3 완료. 전환 뒤 진행. 구현은 별도 승인 |
| AP-5.6 | 미사용 경로 정리 | CODE·GIT | BLOCKED | | | 2026-12-20 | 호출 관계 재확인 선행 |
| AP-5.7 | 중복 테스트 정리 | CODE·GIT | TODO | | | 2026-12-23 | 선행 AP-1.2 완료. 전환 뒤 진행. 구현은 별도 승인 |
| AP-6.1 | 법령 변경 감지 예약 운영 | CODE | DONE | Claude | PR #108(ee0163a), PR #109(1dbb8d7), AP-6.1_법령_감지_예약_운영.md, tests/test_ap61_law_watch.py | 2026-12-23 | 12시간마다 자동 확인 중. 첫 확인 23/23, 실패 0. 실제 텔레그램 수신은 첫 공포 때 확인. AP-3.1은 후속 |
| AP-6.2 | 영향 계산기 자동 재검증 | CODE | IN_PROGRESS | Claude (feat/ap-6.2-impact-recheck) | AP-6.2_영향_계산기_재검증.md, tests/test_ap62_impact_recheck.py | 2026-12-23 | 감지·재검증·보고까지만 자동이고 법령·계산 수정은 사람이 승인. 병합 뒤 서비스를 다시 시작해야 켜짐. AP-3.7은 제외 |
| AP-6.3 | CI·릴리스 게이트 완결 (branch protection) | 사용자 수행·CODE | IN_PROGRESS | | branch protection API 확인 | 2026-12-23 | 2026-12-23 사용자가 master 보호 설정: PR 필수, 필수 검사 CI Summary, 관리자 포함, 승인자 0명. 남은 것: PR 템플릿의 검증 결과 첨부 |
| AP-6.4 | 모니터링과 복구 | CODE·EXT | BLOCKED | | | 2026-12-20 | AP-6.2 선행 |
| AP-6.5 | 운영 DB 외부 백업 | 사용자 결정·CODE·ENV | TODO | | | 2026-12-23 | 사본으로 복원 시험 통과(2026-12-23). 기존 백업 기능(backup_manager)은 지금 설정(dual)에서 운영 DB를 담지 않음을 확인. 저장 위치는 사용자가 정함. 구현은 별도 승인 |
| AP-6.6 | 테스트와 CI 범위 정비 | CODE·GIT | DONE | Claude (ci/ap-6.6-test-scope) | PR #114(e981bc5), tests/ci_scope.yaml, tests/test_ci_scope.py | 2026-12-23 | 낡은 테스트 13건과 CI에서만 깨지던 3건 수정. 필수 111개 파일은 모든 PR, 전체는 매주. 첫 정기 실행(2026-12-28) 결과 확인 예정 |
| AP-7.1 | 재빌드 직전 공식 근거 재확인 | RO·DOC | TODO | | 2027-01-01_RATE_SWITCH_PLAN.md 7절 (2026-12-22 중간 확인) | 2026-12-22 | 5항목 모두 미공포·미고시. 재빌드 직전과 2027-01-01 병합 직전에 다시 확인해야 완료 |
| AP-7.2 | 2027년 검증값 준비·불일치 처리 | DATA·CODE·GIT | BLOCKED | Claude | AP-7.2_2027_검증불일치_원인보고.md PR #76 병합(84e0b37); 검증값 적용 기간·프리랜서 2027년 세율 PR #78 병합(2487ec8), 독립 검증 101/101 일치, CI 통과 | 2026-12-22 | 사용자 승인 2026-12-22 (프리랜서·4대보험·실업급여의 DATA·CODE). 남은 사유: 전기차 감면 E8 HOLD. 예행연습 도구의 기준일 문제는 수정함(PR #93, 병합 `3e17243`, tests/test_ap72_dryrun_asof.py). **5개 계산기 본문의 2026년 숫자와 CI 기준일도 전환 PR 전에 고쳐야 함** — AP-7.2_2027_전환_준비_변경안.md. 본문 문구 초안은 AP-7.2_2027_본문_문구_초안.md(PR #94, 병합 `5c7d6fe`, 권고 3가지 확정, 운영 DB 미적용). **누락 1건**: 4대보험 하단 FAQ의 "최대 313,020원"을 329,500원으로 고쳐야 함. 주휴수당·4대보험·실업급여의 FAQ 문구는 AP-7.5_FAQ_통합_초안_6개.json이 대신함. 자동차 안내문·사례 적용 기간·테스트 기준일은 수정함(PR #95, 병합 `3c05c0b`). 2027년 자동차 사례 5건은 별도 에이전트 정답으로 추가함 — AP-7.2_전기차_2027_정답_요청문.md. 계산기에 빠졌던 경형 승합·화물차 면제와 수소 화물차 50% 경감을 추가함(PR #96, 병합 `0fbe3bc`). 이 두 감면의 사례 5건도 별도 에이전트 정답과 일치해 추가함 — AP-7.2_화물차_감면_정답_요청문.md. 차종 선택지(DB)는 전환 PR에서 함께 적용. 4대보험 검증값은 2027-06-30까지만 유효. 프리랜서 DB의 "3.3%" 문구 수정은 재빌드 전 별도 승인. 2027-01-01 기준 전환 예행연습 완료(2026-12-23): 계산·문구 정상, 전환 PR에서 고칠 항목과 남은 검사는 AP-7.2_2027_전환_예행연습_결과.md. 안내 문구·스크립트 주소·날짜에 묶인 검사 수정 PR은 병합 별도 승인 |
| AP-7.3 | 전환 재빌드와 배포 | DATA·GIT | BLOCKED | | | 2026-12-22 | AP-7.1·7.2 선행. 개정 03: PR은 2026-12-31까지, 병합은 2027-01-01 0시(KST) 이후 별도 승인 |
| AP-7.4 | 공통 화면 결함 수정 | CODE·GIT | DONE | Claude (fix/ap-7.4-common-ui-defects) | PR #82, 병합 `df44557`, tests/test_ap74_common_ui.py | 2026-12-22 | CI 통과, 운영 사이트 15개 스크립트가 master와 같음을 확인 |
| AP-7.5 | 중복 FAQ 정리 | DATA·GIT | DONE | Claude (fix/ap-7.5-single-faq) | PR #83, 병합 `f95ae88`, tests/test_ap75_single_faq.py | 2026-12-22 | CI 통과, 운영 사이트 4개 페이지에서 FAQ가 한 곳임을 확인. 나머지 6개는 통합 초안 확정(사용자 승인 2026-12-22, AP-7.5_FAQ_통합_초안_6개.md, 미적용): 주휴수당·4대보험·실업급여는 AP-7.3 전환 PR과 함께, 연차수당·연말정산·대출 상환은 전환 배포 뒤 별도 PR. 연차수당은 본문 예시 1의 같은 문장도 함께 고친다. 연차수당과 평균임금 답변은 LEGAL_REVIEW_REQUIRED. 적용은 각각 별도 승인 |
| AP-7.6 | BMI·퇴직금 본문 수정 | DATA·GIT | DONE | Claude (fix/ap-7.6-bmi-severance-content) | PR #84, 병합 `8d0245e`, tests/test_ap76_bmi_severance_content.py | 2026-12-22 | CI 통과, 운영 사이트 2개 페이지에서 새 문구 확인 |
| AP-7.7 | 사실 오류 11건 수정 | DATA·CODE·GIT | DONE | Claude (fix/ap-7.7-fact-errors) | PR #87, 병합 `843968a`, AP-7.7_사실오류_11건_수정_기록.md, tests/test_ap77_fact_errors.py | 2026-12-22 | 운영 DB 적용 완료(백업 있음), CI 통과. 기준 자료의 같은 오류는 AP-7.8 |
| AP-7.8 | 기준 자료의 옛 설명 수정 | CODE·GIT | DONE | Claude (fix/ap-7.8-reference-sources) | PR #88, 병합 `67c0060`, tests/test_ap78_reference_sources.py | 2026-12-22 | CI 통과. 화면 변화 없음 |
| AP-7.9 | 월세 환산 방법과 전기차 감면 기한 추가 | DATA·GIT | DONE | Claude (fix/ap-7.9-brokerage-ev-notes) | PR #89, 병합 `035122a`, AP-7.9_월세환산_전기차기한_추가_기록.md, tests/test_ap79_brokerage_ev_notes.py | 2026-12-22 | 운영 DB 적용 완료(백업 있음), CI 통과 |
| AP-7.10 | 경차 겸 전기·수소차 안내 수정 | DATA·GIT | DONE | Claude (fix/ap-7.10-light-ev-note) | PR #90, 병합 `9bb2c32`, AP-7.10_경차_전기차_안내_수정_기록.md, tests/test_ap710_light_ev_note.py | 2026-12-22 | 운영 DB 적용 완료(백업 있음), CI 통과, 운영 반영 확인 |
| AP-7.11 | 이용 측정에서 계산 결과 전송 중단 | CODE·GIT | DONE | Claude (fix/ap-7.11-analytics-no-results) | PR #103, 병합 `1d9fb7a`, AP-7.11_이용측정_전송_점검.md, tests/test_ap711_analytics_privacy.py | 2026-12-23 | 배포와 공개 사이트 확인 완료. 기존 측정 데이터와 개인정보처리방침은 사용자 결정 대기 |
| AP-7.12 | 첫 화면 아이콘 교체 | CODE·GIT | BLOCKED | | 계획: AP-7.12_첫화면_아이콘_적용_계획.md, 원본: home_icons/ | 2026-12-23 | 개정 03d에서 추가. AP-7.3 배포 확인 뒤 별도 PR. 구현은 별도 승인 |
| AP-8.1 | 콘텐츠 품질 기준 확정 | DOC | DONE | Claude | AP-8.1_콘텐츠_품질기준_초안.md, PR #77 병합(369de8a), 보완 2 PR #86 병합(`cedd1bd`), CI 통과 | 2026-12-22 | 사용자가 2026-12-22 확정. 같은 날 보완 승인: 엔진·페이지 게이트 분리, Q4 적용성 기준, 공통 문구 재사용. 자동 검사 반영은 AP-8.3 |
| AP-8.2 | 시범 적용 (실업급여·4대보험) | CODE·DATA·GIT | BLOCKED | | 준비 문서: AP-8.2_시범_개선안_실업급여_4대보험.md | 2026-12-22 | AP-8.1·8.4 완료. 개정 03: AP-7.3·8.3-U·8.6·8.7 선행. 개정 03c: AP-8.8 선행 추가. 개선안의 방향은 사용자 확정(2026-12-22), 구현은 별도 승인 |
| AP-8.3 | 템플릿·자동 검사 반영 | CODE·GIT | BLOCKED | | | 2026-12-22 | AP-8.2 선행 |
| AP-8.3-U | 화면만 재빌드 검사 | CODE·GIT | DONE | Claude | PR #113(9803a33), AP-8.3-U_화면만_재빌드_검사.md, tests/test_ap83u_ui_rebuild_check.py | 2026-12-23 | 기존 검사가 놓치던 식 안의 요율, 올림·내림, 본문 숫자의 변경을 막음 |
| AP-8.3-R | 요율만 재빌드 | CODE·GIT | TODO | | | 2026-12-22 | AP-8.3-U와 따로 승인. AP-7.3의 선행 조건이 아님 |
| AP-8.4 | 공통 페이지 구조 분석·설계 | RO·DOC | DONE | Claude (docs/ap-8.4-page-structure) | AP-8.4_공통_페이지_구조_설계.md, PR #81, 병합 `5a9ea5a` | 2026-12-22 | 사용자가 2026-12-22 구조와 결과 카드 구성을 확정 |
| AP-8.5 | 15개 본문 사실 점검 | RO·DOC | DONE | Claude (docs/ap-8.5-fact-check) | AP-8.5_본문_사실점검_15개.md, PR #85, 병합 `e63aa69` | 2026-12-22 | A 등급 11건은 AP-7.7. B·C 등급은 AP-8.2·9.1 |
| AP-8.6 | AI 공통 제작 안내서 | DOC·GIT | DONE | Claude (docs/ap-8.6-direct-authoring) | AP-8.6_AI_공통_제작_안내서.md, PR #92, 병합 `0f7c635` | 2026-12-22 | CI 통과. 문서만 변경 |
| AP-8.7 | 공통 템플릿에 새 페이지 구조 반영 | CODE·GIT | BLOCKED | | | 2026-12-22 | AP-7.3·8.3-U 선행. 별도 PR |
| AP-8.8 | 본문 예시 검증 1단계 | CODE·GIT | BLOCKED | | 설계: CQ-20_본문_예시_검증_설계.md | 2026-12-23 | 개정 03c에서 추가. AP-7.3 선행, AP-8.2보다 먼저. 관련 CQ-20. 구현은 별도 승인 |
| AP-9.1 | 기존 13개 개선 | CODE·DATA·GIT | BLOCKED | | | 2026-12-22 | 개정 03: AP-8.2·8.3 선행. AP-3.7은 제외 |
| AP-9.2 | 주제 선정 | RO·DOC | BLOCKED | | | 2026-12-22 | AP-9.4 선행 |
| AP-9.3 | 10개 단위 확장 | EXT·DATA·GIT | BLOCKED | | | 2026-12-22 | AP-4.1·9.1·9.2 선행, E9 결정 |
| AP-9.4 | 검색 색인·유입 데이터 수집 | RO·DOC | TODO | | | 2026-12-22 | 병행. 사용자가 데이터 제공 |
| AP-9.5 | 광고 신청 준비 | CODE·GIT | BLOCKED | | | 2026-12-22 | AP-8.3 선행. www 인증서는 사용자 DNS 작업으로 먼저 가능 |
| AP-9.6 | 애드센스 신청과 적용 | 사용자 수행·CODE·GIT | BLOCKED | | | 2026-12-22 | AP-9.3 첫 묶음 검토·9.5 선행, E10 결정 |
| AP-9.7 | 발행된 블로그 글의 지난 수치 점검 | RO·DOC | IN_PROGRESS | Claude | AP-9.7_블로그_2027_수치_점검.md | 2026-12-22 | 사전 점검 완료(사용자 승인 2026-12-22). 2027년에 틀리게 되는 글 4개, 이미 틀린 내용이 있는 글 10개. 글 11개 102곳 수정 완료(사용자 승인 2026-12-22, AP-9.7_블로그_적용기록.md). 계산기 설명 5개 18곳의 교체안 확정(READY_FOR_SEPARATE_APPROVAL, AP-9.7_계산기_설명_최종교체안.json). BMI·육아휴직 급여 5곳은 운영 DB에 적용(사용자 승인 2026-12-22, AP-9.7_계산기_설명_적용기록.md)하고 배포함(PR #100, 병합 `24e65e7`, 공개 페이지 확인). 남은 것: 4대보험·실업급여·주휴수당 13곳(전환 PR과 함께), 블로그 504·509번 보완(AP-9.7_블로그_개선목록.md), 로컬 DB 사본 맞추기, AP-7.3 이후 504·505·506·511번의 2027년 금액과 최종 확인. 각각 별도 승인 |
| AP-9.8 | 블로그 자동화 재가동 | RO·CODE·EXT | HOLD | Claude (조사) | AP-9.8_블로그_자동발행_중단원인_조사.md | 2026-12-23 | 원인 조사 완료(켠 적 없음). 사용자 결정: 계산기 정리가 끝날 때까지 보류. 재개는 사용자 승인 |

---

## 13. 개정 02 — 생산 전략과 실행 순서

### 13-1. 사용자 결정 (2026-12-22)

- 기존 계획은 폐기하지 않는다. 진행 상황, 증거, 승인 상태를 보존하고 생산 전략만 바꾼다.
- 2027년 전환을 최우선으로 하되 최소 수정 범위로 제한한다.
- 품질 기준을 자동생산 설계보다 먼저 확정한다. 시범 대상은 실업급여와 4대보험이다.
- 애드센스는 초기 성과를 확인한 뒤 신청한다. 검색 데이터 수집은 병행한다.
- 이 개정의 승인 범위는 **문서 작성과 PR 생성**이다. 병합과 구현은 별도 승인이다.

### 13-2. 실행 순서

> 개정 02 기록이다. 14-4절이 우선한다.

| 순서 | 작업 | 다음으로 넘어가는 조건 |
|---|---|---|
| 1 | AP-7.1 → AP-7.2 → AP-7.3 | 운영 페이지가 확정된 2027년 값과 일치 |
| 2 | AP-8.1 → AP-8.4 → AP-8.2 | 사용자가 기준을 승인하고 시범 2개가 통과 |
| 3 | AP-8.3 | 기준 미달이 자동으로 차단됨 |
| 4 | AP-6.3, AP-3.6, AP-3.1 → 3.2 → 3.4, AP-3.7 → 3.8 → 3.9 | 요청부터 PR까지 자동 연결 |
| 5 | AP-9.1 → AP-4.1 | 13개 재생산과 신규 1개 전체 생산 통과 |
| 6 | AP-9.2 → AP-9.3 | 묶음마다 색인·유입 검토 |
| 7 | AP-9.5 → AP-9.6 | 첫 묶음의 성과 확인 후 신청 |
| 병행 | AP-9.4, AP-8.1·AP-8.4 문서, AP-7.4(AP-7.3과 PR 분리) | — |
| 이후 | AP-5.x, AP-6.1 → 6.2 → 6.4 | 기존 정의대로 |

- AP-3.1·3.2의 자료 수집은 화면 품질과 독립이라 1번이 끝나면 병행할 수 있다. **AP-3.7의 설계는 AP-8.1 확정 뒤에 시작한다.**
- AP-3.1·3.2의 수집·분석 대상에 AP-7.1의 5항목을 포함한다(전환 계획서 6절 제안 반영).
- AP-6.3(branch protection)은 지금도 사용자가 설정할 수 있다. 설정 전에는 CI가 실패해도 병합이 막히지 않는다.
- AP-9.1은 AP-3.7이 만든 경로로 실행한다. 사람이 13개를 하나씩 고치는 것은 완료로 인정하지 않는다.

### 13-3. 기존 문서와의 대조

| 문서 | 결과 | 처리 |
|---|---|---|
| REVISION-01 14절 | 일치. 2027년 전환을 구조 변경보다 먼저 처리 | 유지 |
| 2027-01-01_RATE_SWITCH_PLAN.md | 국민연금 값 일치. **전기차 감면 종료를 확정된 변화로 적었고 T-0 목록에 없음. 예행연습 MISMATCH 대응도 없음** | AP-7.1·7.2에서 보완. 해당 문서 수정은 별도 PR |
| 운영재개_런북.md 3.1절 | 국민연금 값 일치. T-0 목록에 전기차 없음 | 같음 |
| `docs/legal_master/tax.yaml` | 개정안을 70만원 한도로 기록. 최근 보도는 2027년 90만원 | 공포본 확인 후 DATA 승인으로 갱신. 지금은 변경하지 않음 |
| CALCULATOR_QUALITY_STANDARD_V1.0.md | 계산·경계값 항목은 재사용 가능. 7개 계산기 시절 기준이고 Python 계산과의 비교를 전제 | AP-8.1에서 항목별 승계 |
| QUALITY_STANDARD_V1.2.md | 스스로 단일 기준이라 선언하고 글자 수·개수 중심이며 앱 화면을 제외. 8단계 원칙과 충돌 | E11 확정(2026-12-22): 계산기 페이지에는 AP-8.1 기준 적용, 블로그 글은 기존 기준 유지. 코드 검사는 AP-8.3에서 변경 |
| CQ-20 (엔진 결과 기반 콘텐츠) | AP-8.3과 목적이 겹침 | CQ-20 상태는 TODO 문서가 계속 관리하고 AP-8.8(1단계)과 AP-8.3(2·3단계)에 연결 |

### 13-4. 작업 ID 없이 병합된 PR

기록을 잇기 위한 분류이며 승인 사실을 뜻하지 않는다. **사용자 승인 기록은 확인되지 않았다.**

| PR | 내용 | 연결 |
|---|---|---|
| #68 | 예약 실행에서도 전체 회귀 수행 | AP-6.3 |
| #69·#70·#72·#73 | 2027 예행연습 job, 개정 감지 연결, CI용 DB·데이터 | AP-7.2 |
| #71 | `legal_master` 출처 URL 추가와 개정 감지 확장 | AP-3.1 일부. AP-3.1 완료를 뜻하지 않음 |

```
PLAN_STATUS: PROPOSED
REVISION: 02 (2026-12-22)
DOCUMENT_WRITE: THIS_FILE_ONLY
MERGE_NOT_GRANTED
IMPLEMENTATION_NOT_GRANTED
DB/REGISTRY/GT/CODE/CI/DEPLOY CHANGE: NONE
```

---

## 14. 개정 03 — AI 직접 제작 방식과 실행 순서

### 14-1. 사용자 결정 (2026-12-22)

- 기존 빌드·검증 체계 위에서 여러 AI 에이전트가 같은 품질의 계산기를 만든다. 자동 생산 파이프라인은 더 확장하지 않는다.
- 기존 기록, 증거, 승인 상태는 보존한다.
- 이 개정의 승인 범위는 **PR #91 병합과 문서 PR 생성**이다. 새 PR의 병합, 코드, 데이터, 배포는 따로 승인받는다.

### 14-2. 제작 원칙

1. AI는 명세, 계산 로직, 본문, 검증 사례를 쓰고 기존 빌드가 페이지를 만든다. **완성된 HTML·JS를 직접 고치지 않는다.**
2. 계산 코드를 만든 에이전트가 정답을 만들지 않는다. 공식 예시를 우선하고, 없으면 다른 에이전트가 코드를 보지 않고 계산한다.
3. 계산기 하나에 담당 에이전트 하나, 브랜치 하나만 둔다.
4. 공통 템플릿을 개별 계산기를 위해 복제하거나 고치지 않는다. 템플릿 변경은 별도 PR로 검토한다.
5. 법령마다 상태(예고·의결·공포·시행), 적용 대상, 적용 시작일과 기준(지급일·이직일 등), 공식 원문 확인일을 기록한다.
6. 블로그는 공통 기준 데이터를 참조한다. 값을 복사해 두지 않으며, 미확인 값이 있으면 발행을 막는다.

실제 절차는 [공통 제작 안내서](AP-8.6_AI_공통_제작_안내서.md)를 따른다.

### 14-3. 의존 관계 변경표

선행 조건을 지우지 않고, 보류한 작업이 맡던 역할을 무엇이 대신하는지 적는다.

| 작업 | 이전 선행 | 새 선행 | 대신하는 것 |
|---|---|---|---|
| AP-3.7 | AP-3.4·3.5·3.6·8.3 | **보류** | 공통 제작 안내서의 절차. AP-9.1 뒤 재평가 |
| AP-3.8 | AP-3.7 | **자동화 보류** | PR의 근거 기록 |
| AP-3.9-A PR 자동화 | AP-3.7·6.3 | **보류** | 수동 PR 절차 |
| AP-3.9-B 직접 push 정리 | (AP-3.9에 포함) | 없음 | 유지 |
| AP-4.1 | 3단계 전체, AP-8.3·9.1, E5 | AP-9.1, E5 | 자동 생산 → AI 직접 제작. AP-8.3은 AP-9.1의 선행이라 그대로 지켜진다 |
| AP-6.1 | AP-3.1 | 없음 | 기존 감지 기능. AP-3.1은 후속 확장 |
| AP-6.2 | AP-6.1·3.7 | AP-6.1 | 수정은 담당 에이전트, PR은 수동 |
| AP-8.2 | AP-7.3·8.1·8.4 | AP-7.3·8.1·8.3-U·8.4·8.6·8.7·8.8 | 안전 검사와 공통 틀을 시범보다 먼저 |
| AP-9.1 | AP-3.7·8.3 | AP-8.2·8.3 | 담당 에이전트의 직접 제작 |

- **바뀌지 않는 것:** AP-5.1·5.2·5.3(AP-4.1 이후), AP-6.4(AP-6.2 이후), AP-9.3(AP-4.1·9.1·9.2 이후), AP-9.5·9.6. 앞 작업의 막힘이 풀려 함께 진행할 수 있게 된다.
- **필수가 아니게 된 것:** AP-3.2·3.4·3.6은 폐기하지 않고 BLOCKED로 둔다. 직접 제작의 선행 조건은 아니다.
- **그대로 유지:** CI, 패리티, 동결 가드, 검증값 독립성, 법령 수집·감지, H1~H4 승인.

### 14-4. 실행 순서

| 순서 | 작업 | 비고 |
|---|---|---|
| 1 | PR #91 확인·병합 | 완료 (`fb1c348`) |
| 2 | AP-7.1·7.2, AP-7.3의 PR 준비 | 2026-12-31까지. **아래 작업이 늦어져도 미루지 않는다** |
| 3 | 계획서 개정과 AP-8.6 | 문서 전용 |
| 4 | AP-6.1 법령 감지 예약 실행 | 감지와 알림만 |
| 5 | AP-7.3 병합·배포, AP-9.7 | 2027-01-01 0시(KST) 이후 |
| 6 | AP-8.3-U 화면만 재빌드 검사, AP-6.6 CI 정비, AP-6.2 영향 재검증 | 개정 03e: 2026-12-29까지. 서로 기다리지 않는다. 12월 30~31일은 전환 준비만 한다 |
| 7 | AP-8.8 본문 예시 검증 1단계 → AP-8.7 공통 템플릿 | 개정 03e: 전환 뒤 이 순서로. 각각 별도 PR |
| 8 | AP-8.2 시범 2개 | 하나는 Claude, 하나는 GPT가 만들고 서로 검토 |
| 9 | AP-8.3 → AP-9.1 → AP-4.1 → AP-9.2·9.3 | 시범에서 합격한 방식만 확대 |
| 10 | AP-9.8 블로그 재가동 | 중단 원인 조사는 먼저 가능 |

AP-3.9-B, AP-6.3(사용자), AP-9.4는 병행할 수 있다. AP-9.5·9.6은 13절의 조건을 유지한다.

### 14-5. 시범 합격 조건 (AP-8.2, 모두 충족)

- 공통 템플릿을 고치지 않고 계산기별 특성을 표현한다.
- 계산 정확성, 공식 근거, 예외 처리, Q1~Q6를 통과한다.
- 다른 에이전트가 독립 검토를 한다.
- 같은 법적 기준일과 같은 입력이면 기존 검증 결과가 유지된다. 법령 변경으로 달라지면 근거와 적용일을 기록한다.
- 빌드와 테스트에서 과거 기준일의 결과를 재현한다. 이용자 화면의 과거 날짜 선택은 포함하지 않는다.
- 하나라도 미달이면 확대하지 않는다. 같은 항목에서 두 번 실패하면 안내서부터 보완한다.
