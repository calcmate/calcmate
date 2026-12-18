# CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01 — 계산기 파이프라인 단순화 보완 설계

- 문서 ID: CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-REVISION-01
- 작성일: 2026-12-16
- 상태: **DESIGN_STATUS: REVISED_PROPOSED** — 구현 승인 없음 (`APPROVED_IMPLEMENTATION_SCOPE: NONE`)
- 기준 HEAD: `9b2cdc3375ae1931e735cdcc43c553dcf8697cee` (master = origin/master, 로컬 ref 기준)
- 함께 읽을 문서: [계산기_통합아키텍처_v1.md](계산기_통합아키텍처_v1.md) (S0~S6 단계 계획), [계산기_품질강화_TODO.md](계산기_품질강화_TODO.md), [계산기_품질강화_에이전트_규칙.md](계산기_품질강화_에이전트_규칙.md)
- 표기: [F] 확인된 사실 · [I] 분석·해석 · [R] 권고 설계 · [D] 사용자 결정 필요 · [HOLD] 선행 조건 또는 검증 부족으로 보류

> 이 문서는 설계 기록이다. 이 문서의 존재만으로 어떤 항목도 INTEGRATED·ENFORCED·VERIFIED가 아니다(에이전트 규칙 48행).

---

## 1. 문서 목적과 적용 범위

계산기 15개의 기능·계산 정확성·사용자 경험·운영 안정성·성능을 유지하면서, 계산 로직·기준 데이터·실행 경로의 **중복 책임**을 줄이는 최종 설계를 확정 가능한 형태로 기록한다.

- 적용 범위: 계산기 웹앱 파이프라인(기준 데이터 → 계산 → 설명 콘텐츠 → 조립·게시)과 그 CI.
- 범위 밖: 블로그 파이프라인(`main.py run_once`, `modules/publisher.py`) — 보존만 하고 변경하지 않는다.
- 전면 재작성이 아니다. 기존 모듈 재사용과 점진적 통합을 우선한다. 엔진 수 축소보다 중복 책임·중복 계산 제거가 목표다.

## 2. 기준 자료

| # | 자료 | 위치 | 성격 |
|---|---|---|---|
| 1 | CALCMATE-PIPELINE-ARCHITECTURE-REAUDIT-01_REPORT.md | 저장소 밖 세션 작업 폴더(scratchpad `audit01/`) — **저장소에 커밋되지 않음** [F] | AS-IS 전수조사 (READ_ONLY, 2026-12-16) |
| 2 | CALCMATE-PIPELINE-SIMPLIFICATION-DESIGN-01 | 대화 보고로만 제출 — **파일 없음** [F] | TO-BE 설계 1차안 |
| 3 | 후속 검토 의견 | 사용자 지시서 DESIGN-REVISION-01 | 보완 요구 |

- 1·2의 사실([F])은 2026-12-16 HEAD `9b2cdc3` 기준이다. 이후 변경은 이 문서에 반영되지 않는다.
- 3의 보완 요구는 **권고([R])** 또는 **보류([HOLD])**로 기록하며, 사용자 확정 결정으로 기록하지 않는다.

## 3. 기존 설계(DESIGN-01) 요약

- [F] 운영 계산 결과물은 `modules/app_generator.py`가 만든 `script.js` 하나다. `_compute_js` 안에 slug별 하드코딩 분기 15개가 있고, 이 중 2개(`연금저축_irp_세액공제_계산기`, `irp-tax-credit-v2`)는 DB 행이 없다.
- [F] 같은 계산이 Python 쪽에 최대 3곳 더 있다: `modules/statutory_reference.py`(GT용), `content/calculator/example_builder.py`(본문 예시, `formula_engine` 기반), 테스트 mirror(`tests/test_four_insurances_compute.py` 등).
- [F] 기준 데이터는 v2(`docs/legal_basis.master.yaml` 9개 + `docs/registry_auto.yaml` 7개, 상호 중복 0)와 v3(`docs/registry/*` 15개 + `docs/legal_master/*` 15개)로 나뉜다. v2∩v3 slug 8개. `engines/rates/np`는 어느 공급 경로에도 연결되지 않았다(운영 import 0).
- [F] 배포 경로가 둘이다: API(`POST /api/calculators/{slug}/deploy` → `github_deployer.deploy_app` → master 직접 push)와, D181~D185에서 실제 사용한 세션 스크립트 빌드 → PR → CI → 병합.
- [F] CI는 테스트 파일 293개 중 21개만 실행하고, Full Regression은 CI Summary `needs`에서 빠져 있으며 PR에서는 실행되지 않는다. D185에서 Full Regression 실패에도 Summary가 성공으로 표시됐다.
- [F] GT 보유 계산기 5/15. `modules/engine_parity.py`는 ADVISORY(판정 미반영).
- [F] 성능 계측 코드가 없다(`calculator_service`·`review_center`·`app_generator`·`github_deployer`·`calc_webapp_pipeline`에 `time`/`perf_counter` 0건). QA의 node 실행은 호출마다 subprocess(timeout 10초)를 띄운다(`review_center.py:659/747/854/1663`).
- [R] DESIGN-01 권고: 계산 원천 = 운영 JS를 node로 실행, `statutory_reference`는 GT oracle, 값 필드는 master로 일원화, PR 기반 표준 배포, `result_hash`↔`content_ssot_hash` 빌드 게이트, 순서 P0→(2027 전환)→P1→P2→P6→P3→P4→P5→P7→P8.

## 4. 보완사항과 보완 이유

| # | 항목 | DESIGN-01 | 이번 보완 | 이유 |
|---|---|---|---|---|
| R-1 | node 실행 방식 | "일괄 실행하면 줄일 수 있다" 수준 | 단일 프로세스 일괄 실행, 결정성 보장, 실패 시 HOLD, 브라우저 결과 일치 검증, 실행시간·메모리 측정을 **필수 요건**으로 명시 (9절) | 성능·정확성 보존 조건을 구현 전에 고정 |
| R-2 | 테스트 mirror 제거 | GT JSON + node로 대체 | **테스트 수·검증 범위 축소 금지**를 명시 | 사본 제거가 검증 축소로 이어지지 않도록 |
| R-3 | 기준 데이터 통합 | "값 필드는 master에만, v3 중복 시 CI 차단" | 15개 전체 매핑 → 중복·충돌·누락 확인 → 출처·적용일 검증 → 결과 비교 → 검증된 항목부터 단계 전환. **자동 삭제 금지**. v3 법적 기능 보존 (10절) | 통합 자체가 계산 결과를 바꿀 위험 |
| R-4 | `engines/rates/np` | 검증기 권고, 공급원 전환은 R2 이후 | 검증기 방향은 권고로 유지하되 **연결 방식은 사용자 결정**으로 남김 | 연결 방식 미확정 |
| R-5 | API deploy | PR 방식 전환 권고 | 전환 조건 6개 충족 전에는 전환하지 않고, 그동안 **직접 master push 경로 사용 중지** 권고. 보호 기능 우회 경로 생성 금지 (8절) | 전환 중 보호 절차 누락 방지 |
| R-6 | CI·GT | P0, GT 15/15, parity blocking | 7개 항목을 **필수 설계 항목**으로 격상 (12절) | 이후 모든 단계 검증의 신뢰 기반 |
| R-7 | 버전 호환성 | DB 기준선 1회 기록 제안 | `content_ssot_hash` 기준선 기록은 **[HOLD]** (DB 변경 미승인) | DB 변경 승인 분리 |
| R-8 | 성능 기준 | 중앙값 10% | 지표별 비교 기준(p95·최대 메모리·호출 횟수 등) 추가. 10%는 잠정치이며 다른 지표를 무시하는 근거가 아님 (11절) | 중앙값만으로는 꼬리 지연·메모리 악화를 놓침 |
| R-9 | 결정 사항 | D1~D6 승인 템플릿 | 모두 PROPOSED/HOLD/PENDING으로 기록. PR #46 과거 상태를 현재로 단정하지 않음 (16절) | 권고와 확정의 구분 |

DESIGN-01의 그 밖의 내용(모듈 분류, 계약 초안, 변경 예상 파일, 구현하지 않을 항목)은 유지한다.

## 5. A/B/C 최종 책임 구조

| 층 | 책임 | 하지 않는 것 | 현재 주요 모듈 [F] |
|---|---|---|---|
| **D0 기준 데이터** | 법령·법적 기준, 요율과 시행일, 계산 기준값, 출처·검증 이력, 기준 데이터 버전 | 계산 | `docs/legal_basis.master.yaml`(+`rate_schedule`, `CALCMATE_RATE_AS_OF`), `docs/registry_auto.yaml`, `docs/registry/*`, `docs/legal_master/*`, `modules/registry_loader.py` |
| **A 계산** | 계산기별 계산 로직, 입력 검증, 법정 기준 적용, 반올림·허용오차, 계산 결과 생성, GT 비교, 검증된 결과 제공. **운영 계산과 독립 검증 oracle을 구분** | 설명 문장, 페이지 조립 | 운영: `app_generator._compute_js` → `script.js`. oracle: `statutory_reference`. GT: `ground_truth/*`. 검증: `engine_parity`, `modules/factory/*` |
| **B 설명 콘텐츠** | 설명, 사용 방법, 계산 사례·예시(입력 선택과 문장), FAQ, SEO, 법적 근거 설명, 이미지·콘텐츠 생성 | 숫자 계산 — A의 검증된 결과만 소비 | `content/calculator/writer.py`, `prompt.py`, `example_builder.py`, SEO/FAQ/이미지 생성기, `content_integrity`, `content_gate/*` |
| **C 조립·게시** | UI·콘텐츠 조립, HTML/CSS/JS 생성, 빌드·QA, 사람 검수·승인, 배포 동결·법적 검증, 사이트 스냅샷, PR·배포 | 계산·콘텐츠 원천 수정 | `api/services/calculator_service.build_calculator`, `review_center.pre_build_qa`, `site_snapshot`, `review_approval_store`, `deploy_freeze`, `registry_loader.legal_gate`, `github_deployer` |

- [I] `app_generator.py`는 현재 A(계산 JS)와 C(HTML 조립)를 함께 가진다. 물리적 분리는 P8이며, 그 전까지는 "계산 부분 = A, 나머지 = C"로 책임만 구분한다.
- [R] D0은 A/B/C가 공통으로 소비한다. 공급원 실제 통합은 10절의 검증 절차를 거친다.

## 6. 엔진 배치도

```mermaid
flowchart LR
  subgraph D0[D0 기준 데이터]
    V2[(v2: legal_basis.master.yaml<br/>registry_auto.yaml)]
    V3[(v3: docs/registry/*<br/>docs/legal_master/*)]
  end
  NP[engines/rates/np<br/>독립 검증기 후보 · 연결 방식 D]
  subgraph A[A 계산]
    GEN[app_generator._compute_js → script.js<br/>운영 원천]
    RUN[node 일괄 실행기<br/>review_center._node_compute 재사용]
    GT[(ground_truth/*)]
    ORA[statutory_reference<br/>GT oracle · 운영 원천 아님]
  end
  subgraph B[B 설명]
    EB[example_builder<br/>예시 입력 선택만]
    WR[writer · SEO · FAQ · 이미지]
    GATE[content_integrity · content_gate]
  end
  subgraph C[C 조립·게시]
    BLD[build_calculator · pre_build_qa]
    SN[site_snapshot]
    PUB[PR → CI → 사람 승인 → 병합 → Pages]
  end
  NP -. 값 대조 .-> V2
  V2 --> GEN
  V2 --> WR
  V3 --> BLD
  GEN --> RUN
  EB -- 입력 --> RUN
  RUN -- verified_examples + result_hash --> WR
  ORA --> GT
  GT -- parity --> RUN
  WR --> GATE --> DB[(DB article · faq · seo)]
  GEN --> BLD
  DB --> BLD
  BLD --> SN --> PUB
```

## 7. 데이터 흐름도

```mermaid
flowchart TD
  D0[(D0 값 · 시행일 · 출처)] -->|data_hash| A1[A: script.js 생성<br/>engine_hash]
  A1 --> A2[A: node 일괄 실행<br/>예시 입력 N개 · 1 프로세스]
  A2 -->|실패·시간초과| H1[HOLD]:::hold
  A2 --> A3[CalculationResult<br/>verified_examples · result_hash · gt_parity]
  A3 --> B1[B: 예시 문장 · 본문 · FAQ 생성<br/>숫자는 인용만]
  B1 --> B2{content_integrity}
  B2 -->|실패| H2[저장 안 함]:::hold
  B2 --> DB[(DB: content_ssot_hash = based_on_result_hash)]
  DB --> C1{C: result_hash == content_ssot_hash?}
  A3 --> C1
  C1 -->|불일치| H3[빌드 차단 · B 재생성 필요]:::hold
  C1 --> C2[pre_build_qa 10단계 + GT parity]
  C2 --> C3[_site 스냅샷 · snapshot_hash]
  classDef hold fill:#f8d7da,stroke:#c00
```

- [R] 새 저장소·새 DB 테이블은 만들지 않는다. `verified_examples`는 빌드마다 결정적으로 재계산한다. 콘텐츠 쪽은 기존 컬럼 `content_ssot_hash`를 재사용한다([F] 컬럼 존재).
- [HOLD] 기존 15개 행의 `content_ssot_hash` 기준선 기록(DB 변경)은 별도 승인 전까지 보류.

## 8. 표준 실행 파이프라인

### 8-1. 목표 경로 [R]

변경 요청 → (D0 수정 + GT 재생성 | 계산 수정 | 콘텐츠 생성·수정 + content_integrity) → **표준 빌드 명령**(= `calculator_service.build_calculator`와 같은 함수 체인) → `result_hash` 일치 확인 → `pre_build_qa` 10단계 + GT parity → `_site` 스냅샷 + freeze baseline 재생성 → 브랜치·PR → CI(fast·GT·Full Regression 필수) → 사람 검수(승인 = 병합) → deploy freeze·legal_gate → Cloudflare Pages.

### 8-2. 실제 운영 경로와 구분 [F]

| 경로 | 상태 |
|---|---|
| D181~D185 세션 스크립트 + PR 병합 | 최근 실제 운영 경로 [F] |
| API deploy(직접 master push) | 코드 존재·동작 가능, 최근 운영 사용 증거 없음 [F/I] |
| `calc_webapp_pipeline` 자동 | 비활성(`CALC_WEBAPP_SCHEDULE.enabled=False`) [F] |

### 8-3. API deploy 전환 조건 [R]

다음 6개를 모두 확인하기 전에는 PR 방식으로 전환하지 않는다.

1. PR 생성 및 토큰 권한 확인
2. CI 필수 검사(Full Regression 포함) 확인
3. 사람 승인 절차 확인
4. deploy freeze 확인
5. legal_gate 확인
6. 병합 이후 Cloudflare Pages 배포 검증

- [R] 전환 검증 전에는 직접 master push 경로를 **비활성화하거나 사용하지 않는다**. 비활성화 방법은 [D].
- [R] 어떤 경우에도 보호 기능(승인 해시, 동결, legal_gate, Build 재실행)을 우회하는 경로를 만들지 않는다.

## 9. 계산 원천 및 Ground Truth 정책

### 9-1. 계산 원천 [R] (D1, PROPOSED)

운영 계산 원천 = **생성된 `script.js`**. A의 모든 결과(예시, parity)는 이 JS를 node로 실행해 얻는다.

| 비교 | 운영 JS + node (권고) | Python 런타임 → JS 생성 |
|---|---|---|
| 정확성 | 사용자가 실행하는 코드 그대로 [I] | 변환 차이 위험 [I] |
| 15개 전환 위험 | 낮음 — JS 불변, 소비 측만 변경 [I] | 높음 — 15개 재작성 [I] |
| 성능 | node 기동 비용 — 일괄 실행으로 완화, **측정 필요** | 측정 필요 |
| 운영 복잡도 | node는 이미 필수(QA 스모크, CI node 24) [F] | 변환기 신규 [I] |

### 9-2. node 실행 필수 요건 [R]

1. **프로세스 반복 생성 최소화**: 빌드 1회당 계산기별 node 프로세스 1개를 목표로 한다.
2. **일괄 처리**: 단일 프로세스에 다수 입력을 넣고 다수 결과를 받는다.
3. **결정성**: 같은 `engine_hash`·`data_hash`·입력이면 같은 결과. 시간·난수·로캘 의존을 금지하고, 2회 실행 결과 비교로 검증한다.
4. **실패 시 HOLD**: 실행 실패·시간 초과·비정상 출력이면 해당 계산기를 HOLD로 처리한다. 이전 결과를 재사용하거나 Python 계산으로 대체하지 않는다.
5. **브라우저 결과 일치**: node 결과와 실제 페이지 계산 결과(타이핑 입력 기준)를 표본 비교한다. D184·D185에서 쓴 방식이다.
6. **측정**: 실행시간(중앙값·p95)과 최대 메모리를 기록한다(11절).

### 9-3. oracle과 GT [R]

- `statutory_reference`는 **운영 계산 원천으로 사용하지 않는다**. 독립 검증 oracle로서 GT 기대값을 생성하는 역할만 한다.
- 운영 JS와 oracle이 같은 계산을 각자 갖는 것은 의도된 이중 검증이며, 제거 대상 중복이 아니다 [I].
- 테스트 mirror를 GT JSON + node 실행으로 바꿀 때 **테스트 수와 검증 범위를 줄이지 않는다**. 전후의 테스트 케이스 목록과 검사 대상을 표로 대조해 기록한다.
- GT 5/15 → 15/15 확대(P6). oracle이 없는 계산기는 공식 계산기나 고시 사례를 GT 근거로 삼는다.

### 9-4. 예시 콘텐츠 (P2) [R]

- `example_builder.py`의 계산부는 A의 결과(`verified_examples`)를 소비하는 방식으로 바꾼다.
- 예시 입력값 선택과 예시 문장 생성은 B의 책임으로 남긴다.
- 전환 전후로 15개 계산기 예시 수치를 비교한다. 차이가 나면 해당 계산기는 HOLD하고 원인을 기록한다.

## 10. 기준 데이터 통합 정책

### 10-1. 현재 구조 [F]

| 계통 | 파일 | 현재 소비자 | 보유 정보 |
|---|---|---|---|
| v2 | `docs/legal_basis.master.yaml` (9개) | `app_generator`, `example_builder`, 동적 FAQ, 콘텐츠 프롬프트 | 요율(`insurance_rates` 등), `rate_schedule`(`effective_from`, `sources`), `last_verified`, `verification_source`, 법령 필드 |
| v2 | `docs/registry_auto.yaml` (7개) | App Factory 신규 계산기(HOLD) | 자동생성 항목 — RMS promote로 master 승격 |
| v3 | `docs/registry/*.yaml` (15개) | `legal_gate`, `resolve`, 영향 분석(`find_impacted`) | 법적 요구사항, 연결 정보 |
| v3 | `docs/legal_master/*.yaml` (15개) | 법령 엔티티, 영향 분석 | 법령 단위 정보 |
| 별도 | `engines/rates/np/*` | 없음(엔진 내부·export CLI만) | 국민연금 날짜 기준 요율, 관보 수동 검증 기록 |

### 10-2. 통합 방향 [R]

단일 **값** 공급원은 `docs/legal_basis.master.yaml` 중심으로 통합한다. 다음 선행 조건을 순서대로 충족한 항목만 전환한다.

1. 계산기 15개 전체에 대해 v2·v3·엔진의 필드 매핑표 작성
2. 중복·충돌·누락 항목 목록화 (DESIGN-01 이전 조사의 "중복 키 14개·충돌 11개"는 **재확인 필요** [HOLD])
3. 각 값의 법령 출처와 적용일 검증
4. 기존 계산 결과와 신규 공급 결과 비교(`_site` 바이트 동일 + GT)
5. 검증 완료 항목부터 단계 전환

- [R] v3의 법적 요구사항, 영향 분석, 법령 엔티티, `legal_gate` 기능은 **보존**한다.
- [R] 중복 키·충돌 항목이 발견되어도 **자동으로 어느 한쪽을 삭제하지 않는다**. 항목별로 사람이 판정하고 기록한다.
- [R] 출처·버전·적용일·검증 상태 필드는 전환 시 그대로 옮기며 손실을 금지한다.
- [R] `engines/rates/np`는 당장은 공급원이 아니라 master 값을 관보 기록과 날짜별로 대조하는 **독립 검증기** 방향을 권고한다. 실제 연결 방식(CI 테스트, 빌드 게이트, 장래 공급원 전환)은 **[D]**.

## 11. 성능 보존 기준

[F] 현재 측정값은 없다. 아래 기준선은 P0에서 측정한다. 추정값을 사실로 기록하지 않는다.

| 지표 | 비교 기준 | 현재 |
|---|---|---|
| 계산 응답시간 | 중앙값 및 p95 | 측정 필요 |
| 전체 빌드시간 | 중앙값 | 측정 필요 |
| QA 시간 | 중앙값 및 실행 횟수 | 측정 필요 |
| 메모리 사용량 | 최대 사용량 | 측정 필요 |
| DB 조회 | 호출 횟수 및 소요시간 | 측정 필요 |
| Node 실행 | 프로세스 생성 횟수 및 전체 실행시간 | 측정 필요 (현재 호출마다 subprocess [F]) |
| 재계산 | 불필요한 중복 계산 횟수 | 측정 필요 (deploy가 Build를 1회 재실행 [F]) |
| 배포 | 병합부터 라이브 반영까지 | D185에서 약 60초 1회 관측 [F] — 기준선으로는 반복 측정 필요 |

- [R] 측정 환경(같은 PC, 같은 node/Python 버전), 입력 데이터(같은 계산기 15개·같은 예시 입력), 반복 횟수(예: 각 5회 이상)를 단계 전후로 동일하게 유지한다.
- [R] **중앙값 10% 이내 악화**를 잠정 허용치로 둔다(D4, PROPOSED). 이 기준은 p95·최대 메모리·호출 횟수 악화를 무시하는 근거로 쓰지 않는다. 지표별로 따로 판정한다.
- [R] 악화가 확인되면 원인을 분석하고, 개선하거나 해당 변경을 보류한다.

## 12. 테스트 및 CI 정책

필수 설계 항목 [R]:

1. Full Regression을 CI Summary 판정(`needs`)에 포함한다. 현재 `ci.yml`의 summary `needs`는 fast-unit, ground-truth-parity, quality-gates뿐이다 [F].
2. PR 단계에서 Full Regression을 필수로 실행한다. 현재는 push(master)·workflow_dispatch에서만 실행된다 [F].
3. 실패를 성공으로 판정하는 경로를 차단한다. 일부러 실패시킨 브랜치에서 Summary가 FAIL로 나오는지 검증한다.
4. GT를 5/15에서 15/15로 확대한다.
5. GT가 있는 계산기의 parity 실패는 **빌드 차단**으로 처리한다. 현재 `engine_parity`는 ADVISORY다 [F].
6. GT가 없는 계산기는 `NO_GT`로 구분 표시하며, PASS로 기록하지 않는다.
7. 테스트 범위는 유지하고 중복 실행 비용만 줄인다. 예: 같은 빌드 안에서 node 실행을 묶는다. `pre_build_qa`(산출물 검사)와 CI 회귀 테스트(코드 검사)는 대상이 달라 둘 다 유지한다 [I].

- [I] CI가 실행하는 테스트 파일은 현재 21개다. 확대 범위와 순서는 P0 구현 시 정한다 [D].

## 13. 버전 호환성

| 구성요소 | 추적 값 [R] | 기존 요소 재사용 |
|---|---|---|
| 계산 엔진 | `engine_hash` = 생성된 계산 JS 부분의 sha256 | — |
| 기준 데이터 | `data_hash` = 기준일에 `rate_schedule`을 적용한 registry 항목의 sha256, `as_of` | `registry_loader.apply_rate_schedule`, `rate_as_of` [F] |
| 계산 결과 | `result_hash` = sha256(engine_hash + data_hash + verified_examples) | — |
| 설명 콘텐츠 | `content_ssot_hash` = 생성 당시의 `result_hash` | 기존 DB 컬럼 [F] |
| 빌드 결과 | `snapshot_hash`, `qa_steps` | `calculator_service._snapshot_hash`, 승인 스토어 [F] |
| 배포 결과 | 병합 커밋 SHA + `snapshot_hash` + freeze baseline | `.github/deploy_freeze_baseline.json` [F] |

계약 초안(DESIGN-01 유지):

```yaml
CalculationResult:   # A → B, C
  slug, engine_hash, data_hash, as_of
  verified_examples: [{inputs, outputs}]
  result_hash
  gt_parity: PASS | FAIL | NO_GT
ContentRecord:       # B → DB (기존 컬럼)
  article_content, faq, seo_*, content_ssot_hash
BuildRecord:         # C (기존 build_calculator 반환 + 승인 스토어)
  snapshot_hash, result_hash, content_ssot_hash, qa_steps, approval
```

- [R] 빌드 게이트: `content_ssot_hash`가 현재 `result_hash`와 다르면 빌드를 차단한다. 계산이 바뀌었는데 오래된 콘텐츠가 게시되는 상황(D183 유형)을 막기 위함이다.
- [HOLD] 기존 15개 행의 기준선 기록은 DB 변경이므로 별도 승인 전까지 보류한다(D5). 기준선이 없으면 이 게이트는 적용하지 않고 "기준선 없음"으로 표시하는 이행 규칙이 필요하다 [D].
- [I] `modules/factory/release`의 `ReleaseManifest`를 BuildRecord 그릇으로 재사용할 수 있는지는 P4에서 검토한다 [D].

## 14. 단계별 구현 순서

| 순서 | 작업 | 주요 목적 | 독립 검증 | 실패 시 |
|---|---|---|---|---|
| **P0** | CI 판정 정상화 + 성능 기준선 측정 | 이후 변경 검증의 신뢰성 확보 | 의도된 실패를 CI가 FAIL로 판정, 기준선 수치 기록 | 중단 |
| **선행 트랙** | 2027 법정 요율 전환 | 법정 기준 변경과 구조 변경 분리 | GT·CI·실배포 값 | 구조 변경 착수 보류 |
| **P1** | 계산 결과 단일 원천 확립 (node 일괄 실행기 + CalculationResult) | 운영 JS와 예시 계산 일치 | 15개 결과 = 현재 JS 결과, 결정성 2회 일치 | 중단 |
| **P2** | 콘텐츠 예시 연결 | 중복 계산 제거 | 15개 예시 수치 불변 또는 차이 설명 | 해당 계산기 HOLD |
| **P6** | Ground Truth 확대 | 15개 독립 검증 기반 | GT 15/15, parity 결과 | 중단 |
| **P3** | 기준 데이터 공급 구조 통합 | 중복·충돌·누락 정리 | `_site` 바이트 동일 + GT | 항목별 롤백 |
| **P4** | 엔진 간 버전 호환성 | 오래된 콘텐츠 게시 방지 | 의도된 불일치가 차단되는지 | 중단 (기준선 기록은 [HOLD]) |
| **P5** | 표준 빌드·PR 배포 경로 | 실행 경로 일원화 | 8-3의 전환 조건 6개 | 기존 경로 유지 |
| **P7** | 미사용 코드·잔재 정리 | 실제 불필요한 구조만 정리 | 테스트·`_site` 불변, 동적 import 확인 | 해당 묶음 보류 |
| **P8** | 계산기별 엔진 분리 | 장기 유지보수성 | 계산기마다 바이트 동일 | 해당 계산기 보류 |

- [I] P6을 P3보다 앞에 둔 이유: 기준 데이터를 정리하는 동안 회귀를 잡는 독립 검증이 먼저 있어야 한다.
- [R] 각 단계는 독립적으로 검증하고, 실패하면 다음 단계로 넘어가지 않는다. 실제 선행 조건이 발견되어 순서를 바꾸면 근거를 이 문서 17절에 기록한다.
- 정리 후보(P7, DESIGN-01 분류 유지): `modules/calculator_wp_publish.py`(운영 호출 0), `modules/parental_leave_calculator.py`(호출 0·테스트 0), `content_pipeline/wordpress_publisher.py`, `image_pipeline/wordpress_connector.py`·`content_connector.py`(호출 0), `adapters/db/postgres_adapter.py`(stub), 0바이트 DB 3개(`data/calcmate.db`, `data/calculators.db`, `data/workspace/calculators.db`), DB 없는 irp 분기 2개, DB 직접 수정 스크립트 23개. 모두 호출 관계·사용 이력을 확인한 뒤에만 제거를 제안한다 [HOLD].

## 15. 위험과 선행 조건

| 위험 | 영향 | 대응 [R] |
|---|---|---|
| 2027 전환과 P1~P3 동시 진행 | 원인 분리 불가 | 전환 트랙을 먼저 완료 |
| 동적 import로 "호출자 0" 오판 | 필요한 모듈 제거 | P7 전 문자열 import 검색, 묶음 단위 제거 |
| node 실행 실패·지연 | 콘텐츠 생성 차단, 빌드 지연 | 실패 시 HOLD, 일괄 실행, 성능 측정 |
| 기준 데이터 통합 중 값 변경 | 계산 결과 변경 | 10-2 선행 조건 5단계, 자동 삭제 금지 |
| GT 자체 오류 | 잘못된 차단 또는 통과 | oracle과 공식 출처 이중 확인 |
| API deploy 전환 중 보호 누락 | 미검증 배포 | 8-3 조건 6개, 우회 경로 금지 |
| freeze baseline 재생성 누락 | Cloudflare 빌드 실패 | 표준 빌드 절차에 포함 |
| `content_ssot_hash` 기준선 부재 | P4 게이트 적용 불가 | D5 결정 전 "기준선 없음" 표시 규칙 [D] |
| PR 생성 토큰 권한 | P5 전환 불가 | 권한 사전 확인 [D] |

## 16. 사용자 결정 대기 항목

| 항목 | 권고 | 상태 |
|---|---|---|
| D1 계산 원천 | 운영 JS + node | **PROPOSED** |
| D2 API deploy | PR 방식으로 전환, 전환 전 직접 push 사용 차단 | **PROPOSED** |
| D3 2027 전환 | 구조 변경보다 먼저 처리 | **PROPOSED** |
| D4 성능 기준 | 중앙값 10% 잠정 기준 + p95·메모리 등 지표별 별도 판정 | **PROPOSED** |
| D5 DB 기준선 기록 | 별도 승인 전 보류 | **HOLD** |
| D6 PR #46 병합 | 최신 원격 상태 및 CI 확인 후 별도 결정 | **PENDING** |

- PR #46의 과거 상태(마지막 확인: OPEN·MERGEABLE·CI pass, 로컬 ref `fix/d187-full-regression-fi-ppm` = `2fff93f`, 부모 `9b2cdc3`)는 현재 상태로 단정하지 않는다. 병합 전 원격 상태와 CI를 다시 확인해야 한다.
- D6 병합은 P0 구현 승인과 별개다.
- 추가 결정 후보 [D]: `engines/rates/np` 연결 방식(10-2), 직접 push 비활성화 방법(8-3), CI 테스트 확대 범위(12), P4 기준선 부재 시 이행 규칙(13), `ReleaseManifest` 재사용 여부(13).
- 사용자가 별도로 승인하기 전까지 위 항목은 모두 권고 또는 보류 상태다.

## 17. 변경 이력 및 상태

| 버전 | 날짜 | 내용 | 상태 |
|---|---|---|---|
| DESIGN-01 | 2026-12-16 | 1차 TO-BE 설계 (대화 보고, 파일 없음) | PROPOSED |
| REVISION-01 | 2026-12-16 | 후속 검토 반영: R-1~R-9 (4절) | **REVISED_PROPOSED** |

```
DESIGN_STATUS: REVISED_PROPOSED
DOCUMENT_WRITE: AUTHORIZED_FOR_THIS_TASK_ONLY
IMPLEMENTATION_NOT_GRANTED
APPROVED_IMPLEMENTATION_SCOPE: NONE
DB_CHANGE: NOT_GRANTED
DEPLOY_FREEZE: HOLD
```
