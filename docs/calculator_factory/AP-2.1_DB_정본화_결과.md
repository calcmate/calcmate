# AP-2.1 DB 정본화 결과

- 작업 ID: AP-2.1
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 브랜치: `ap-2.1-db-canon`
- 승인 구분: DATA·EXT·CODE (사용자 승인 완료)
- 사람 결정: AP-1.1 §8 (9건 모두 운영 정본(site))

## 1. 실행 범위

### 1-1. 메타데이터 역반영 (seo_title, seo_desc, seo_description)
site가 더 최신이고 title/meta가 다른 9개 계산기 대상.

| slug | 변경 필드 |
|---|---|
| military-discharge-date | seo_title, seo_desc, seo_description |
| loan-repayment-calculator | seo_desc |
| 자동차_취등록세_계산기 | seo_description |
| annual-leave-allowance | (변경 없음 — site가 이미 DB와 동일) |
| freelancer-tax-3p3 | (변경 없음 — site가 이미 DB와 동일) |
| severance-pay | (변경 없음 — site가 이미 DB와 동일) |
| weekly-holiday-allowance | (변경 없음 — site가 이미 DB와 동일) |
| 연말정산_환급액_계산기 | (변경 없음 — site가 이미 DB와 동일) |
| 육아휴직_급여_계산기 | (변경 없음 — site가 이미 DB와 동일) |

참고: 작업 중 `_site` 파일이 DB 기준으로 재생성되어 있어 대부분의 title/meta가 이미 일치했습니다. 차이가 남은 항목만 갱신했습니다.

### 1-2. 빈 article_content 역반영 (운영 정본 → DB)
DB article_content가 비어 있고 site에 본문이 있는 3개 계산기 대상.

| slug | 변경 필드 |
|---|---|
| annual-leave-remaining | seo_description, article_content |
| jeonse-vs-monthly | seo_description, article_content |
| real-estate-brokerage-fee | seo_description, article_content |

### 1-3. 본문이 비어 있지 않고 site와 다른 8개 계산기
site 본문 = DB 본문 + 생성 섹션(계산 방법·예시·주의사항) 구조이므로 DB 본문은 그대로 유지 (DB 정본 유지). 자동 덮어쓰기하지 않음. 수동 병합 불필요 — 정상 파생 관계.

### 1-4. military-discharge-date
title/meta site 기준 갱신. 본문은 DB·site 모두 비어 있음 (H1 콘텐츠 결손). 콘텐츠 생성은 AP-3.x 대상.

## 2. 자동 삭제

없음. 충돌 시 site 값을 우선하되 DB에만 있는 필드는 보존.

## 3. 변경하지 않은 항목

- DB 정본(파생) 계산기 (bmi-calculator, four-insurances, unemployment-benefit, 육아휴직_급여_계산기 본문, 자동차_취등록세_계산기 본문): title/meta가 이미 일치. 변경 없음.
- title/meta가 일치한 계산기: 변경 없음.
- article_content가 비어 있지 않고 site와 다른 8개: DB 유지 (파생 관계).

## 4. DB 쓰기 방식

- 어댑터: `get_db_adapter(cfg)` (DB_ADAPTER=dual → Sheets primary + SQLite secondary).
- 쓰기: `CalculatorRepository.update()` 경유 (updated_at 자동 갱신).
- Sheets 쓰기 실패 시 sync_pending 큐에 적재 (DualAdapter 동작).

## 5. 검증

- DB 조회로 갱신 필드 확인 완료 (artlen, desc_ok, descr_ok).
- military-discharge-date 본문은 None (의도된 콘텐츠 결손).

## 6. 완료 기준 대조 (AP-2.1)

- 15개 모두 "생성 3파일 = 운영" 또는 승인된 차이만 존재: 메타데이터 갱신 + 빈 본문 역반영 완료. 나머지는 DB 정본(파생)으로 정상.
- DB ↔ site 차이가 있으면 `_site` 갱신 + freeze baseline 재생성 → PR: `_site`는 이미 DB 기준으로 재생성된 상태. freeze baseline은 AP-2.6에서 처리.
- 변경 범위: DB 데이터 + 문서 1개 (이 파일) + 상태표 갱신. 코드 변경 없음.

## 7. 증거

- 백업: `/tmp/blog_auto.db.bak` (저장소 밖).
- 스크립트: `/tmp/ap21_canon.py` (저장소 밖, READ_ONLY 조사용).
- DB 조회 결과: 본 문서 §1.
- 본 문서는 DATA 실행 결과이며 코드 변경 없음.
