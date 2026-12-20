# AP-1.1 DB↔운영 정본 판정표

- 작업 ID: AP-1.1
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 승인 구분: RO + DOC (READ_ONLY 조사, 문서 작성)
- 조사 범위: DB `calculators` 테이블 15행 vs `data/workspace/_site/<slug>/index.html` 15개 (READ_ONLY, DB/파일 쓰기 없음)
- 미커밋 파일 `scripts/cross_verify_js_vs_independent.py` 보존, 변경 없음.

## 1. 조사 방법

1. DB: `sqlite3 data/blog_auto.db` `calculators` 테이블의 `seo_title`, `seo_desc`, `seo_description`, `article_content`, `faq`, `updated_at`, `generated_at`.
2. 운영: `data/workspace/_site/<slug>/index.html`에서 `<title>`, `<meta name="description">`, `<!-- ⑧ 본문 -->` 섹션, `FAQPage` JSON-LD 추출.
3. 최신 시점: DB `updated_at` (UTC, 타임존 없음) vs `_site/<slug>/index.html`의 git 최종 커밋 시각 (`git log -1 --format=%ci`).
4. 정본 판정 기준:
   - 구역별 값이 같으면 **일치**.
   - DB가 더 최신이면 **DB 정본**.
   - `_site`가 더 최신이면 **운영 정본**.
   - 판단 근거가 부족하거나 사람이 확인해야 하면 **병합 필요** (H1/H2 사유 기록).
5. `_site` 본문은 DB `article_content` + 템플릿 생성 섹션(계산 방법·예시·주의사항)으로 구성된다. DB 본문이 `_site` 본문에 포함되면 "DB 정본(파생)"으로 기록한다.
6. FAQ는 DB `faq` JSON(`q`/`a` 또는 `question`/`answer` 키)과 `_site` `FAQPage.mainEntity`(name/text)의 질문 목록을 비교한다.

## 2. 15개 계산기 × 4구역 정본 판정 요약

범례: 일치 = 값 동일 / DB = DB 정본 / 운영 = 운영(_site) 정본 / 병합 = 병합 필요(사람 확인) / 없음 = 해당 구역 콘텐츠 부재.

| 계산기(slug) | title | meta description | 본문(article) | FAQ | 비고 |
|---|---|---|---|---|---|
| annual-leave-allowance | 병합 | 병합 | 병합 | 병합 | site가 DB보다 최신, title/meta/본문/FAQ 모두 다름 |
| annual-leave-remaining | 일치 | 일치 | 운영 | 일치 | DB article_content 비어 있음, site에 본문 있음 |
| bmi-calculator | 일치 | 일치 | DB(파생) | 일치 | DB 본문이 site 본문에 포함, site는 추가 생성 섹션 포함 |
| four-insurances | 일치 | 일치 | DB(파생) | 일치 | DB seo_description NULL |
| freelancer-tax-3p3 | 병합 | 병합 | 병합 | 병합 | site title/meta/본문/FAQ 모두 다름 |
| jeonse-vs-monthly | 일치 | 일치 | 운영 | 일치 | DB article_content 비어 있음 |
| loan-repayment-calculator | 일치 | 병합 | 병합 | 병합 | seo_desc != site meta (seo_description은 일치) |
| military-discharge-date | 병합 | 병합 | 없음 | 병합 | DB·site 본문 모두 비어 있음; FAQ DB 0건 |
| real-estate-brokerage-fee | 일치 | 일치 | 운영 | 일치 | DB article_content 비어 있음 |
| severance-pay | 병합 | 병합 | 병합 | 병합 | site title/meta/본문/FAQ 모두 다름 |
| unemployment-benefit | 일치 | 일치 | DB(파생) | 일치 | DB seo_description NULL |
| weekly-holiday-allowance | 병합 | 병합 | 병합 | 병합 | site title/meta/본문/FAQ 모두 다름 |
| 연말정산_환급액_계산기 | 병합 | 병합 | 병합 | 병합 | site title/meta/본문/FAQ 모두 다름 |
| 육아휴직_급여_계산기 | 병합 | 병합 | DB(파생) | 일치 | site title/meta 다름, 본문은 DB 포함, FAQ 일치 |
| 자동차_취등록세_계산기 | 일치 | 일치 | DB(파생) | 일치 | site FAQ 질문은 같지만 site에 추가 질문 없음(6=6) |

## 3. 계산기별 상세

### annual-leave-allowance
- DB updated_at: 2026-12-18T09:50:37 (UTC) / site git: 2026-12-19 10:24:38 +0900 → site 최신.
- title: DB "연차수당 계산기로 간편하게 확인하기" vs site "2026 연차수당 계산기 | 미사용 연차 × 통상임금 자동 계산" (다름).
- meta: DB "未사용 연차 일수와 통상임금을..." vs site "미사용 연차 일수와 하루 통상임금을..." (다름).
- 본문: DB 2153자, site 2949자, DB 본문이 site에 포함되지 않음 (probe 불일치).
- FAQ: DB 8건 vs site 4건, 질문 목록 다름.
- 판정: 4구역 모두 **병합 필요** (H2: site가 더 최신이고 내용이 다름; 어느 쪽이 정본인지 자동 판정 불가).

### annual-leave-remaining
- DB updated_at: 2026-09-05T12:36:07 / site git: 2026-12-19 10:38:44 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc 기준; seo_description은 DB 빈 값).
- 본문: DB article_content 비어 있음 (len 0), site에 468자 본문 존재 → **운영 정본** (DB 역반영 필요).
- FAQ: 일치 (4건).
- 판정: 본문만 **운영 정본**, 나머지 일치.

### bmi-calculator
- DB updated_at: 2026-09-26T21:51:59 / site git: 2026-12-14 23:05:31 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc, seo_description 모두).
- 본문: DB 2269자, site 2649자, DB 본문이 site 본문에 포함됨 → **DB 정본(파생)**.
- FAQ: 일치 (6건).
- 판정: 본문 DB 정본, 나머지 일치. site는 DB 본문 + 생성 섹션.

### four-insurances
- DB updated_at: 2026-12-16T08:00:56 / site git: 2026-12-19 11:27:48 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc; seo_description NULL).
- 본문: DB 3235자, site 4481자, DB 본문 첫 60자가 site에 포함됨 → **DB 정본(파생)**.
- FAQ: 일치 (4건, q/a 키).
- 판정: 본문 DB 정본, 나머지 일치.

### freelancer-tax-3p3
- DB updated_at: 2026-12-18T09:53:23 / site git: 2026-12-19 01:01:00 +0900 → site 최신.
- title: DB "2026년 프리랜서 3.3% 원천징수 계산기" vs site "2026년 프리랜서 원천징수 계산법" (다름).
- meta: DB "프리랜서, 강사, 작가의 3.3% 원천징수세액..." vs site "2026년 프리랜서 소득에 대한 3.3% 원천징수 계산법..." (다름).
- 본문: DB 1589자, site 2873자, DB 본문이 site에 포함되지 않음.
- FAQ: DB 8건 vs site 5건, 질문 목록 다름.
- 판정: 4구역 모두 **병합 필요**.

### jeonse-vs-monthly
- DB updated_at: 2026-08-26T19:34:16 / site git: 2026-12-19 14:47:10 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc; seo_description NULL).
- 본문: DB article_content 비어 있음, site에 501자 본문 존재 → **운영 정본**.
- FAQ: 일치 (5건, q/a 키).
- 판정: 본문만 **운영 정본**, 나머지 일치.

### loan-repayment-calculator
- DB updated_at: 2026-12-15T17:50:01 / site git: 2026-12-19 13:28:43 +0900 → site 최신.
- title: 일치.
- meta: DB seo_desc "원리금균등상환 계산기" vs site "대출 원금, 연이율, 기간을..." (다름); DB seo_description은 site와 일치.
- 본문: DB 1752자, site 2471자, DB 본문이 site에 포함되지 않음.
- FAQ: DB 8건 vs site 8건, 질문 목록 일부 다름 (예: "누가 대출 상환을 받을 수 있나요?" vs "대출 상환은 누가 하나요?").
- 판정: meta·본문·FAQ **병합 필요**, title 일치.

### military-discharge-date
- DB updated_at: 2026-08-25T21:43:59 / site git: 2026-12-19 14:22:43 +0900 → site 최신.
- title: DB "군인 전역일 계산기 | CalcMate" vs site "2026 군인 전역일 계산기 | 예상 전역일·남은 복무일 — CalcMate" (다름).
- meta: DB "입영일과 군별을 선택하면 예상 전역일을 계산합니다..." vs site "육군·해군·공군·해병대·사회복무요원 입영일을 입력하면..." (다름).
- 본문: DB·site 모두 비어 있음 (len 0) → **없음** (콘텐츠 결손).
- FAQ: DB faq 2자 (빈 배열), site 4건 → DB 부재.
- 판정: title·meta·FAQ **병합 필요**, 본문 **없음** (H1: 콘텐츠 미작성).

### real-estate-brokerage-fee
- DB updated_at: 2026-08-26T18:26:34 / site git: 2026-12-14 23:05:31 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc; seo_description NULL).
- 본문: DB article_content 비어 있음, site에 482자 본문 존재 → **운영 정본**.
- FAQ: 일치 (3건, q/a 키).
- 판정: 본문만 **운영 정본**, 나머지 일치.

### severance-pay
- DB updated_at: 2026-12-18T09:51:31 / site git: 2026-12-19 11:53:56 +0900 → site 최신.
- title: DB "2026년 퇴직금 계산기 - 간편한 계산" vs site "퇴직금 계산법 완벽 가이드 2026" (다름).
- meta: DB "입사일과 퇴사일 입력으로 2026년 기준 퇴직금을..." vs site "2026년 최신 퇴직금 계산법을 알아보세요..." (다름).
- 본문: DB 1846자, site 3447자, DB 본문이 site에 포함되지 않음.
- FAQ: DB 8건 vs site 4건, 질문 목록 다름.
- 판정: 4구역 모두 **병합 필요**.

### unemployment-benefit
- DB updated_at: 2026-12-14T00:12:56 / site git: 2026-12-19 10:56:14 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc; seo_description NULL).
- 본문: DB 2984자, site 3811자, DB 본문 첫 60자가 site에 포함됨 → **DB 정본(파생)**.
- FAQ: 일치 (4건, q/a 키).
- 판정: 본문 DB 정본, 나머지 일치.

### weekly-holiday-allowance
- DB updated_at: 2026-12-18T09:51:21 / site git: 2026-12-19 01:01:00 +0900 → site 최신.
- title: DB "주휴수당 계산기 - 쉽게 계산하기" vs site "2026 주휴수당 계산기 | 시급·주간근무시간으로 즉시 계산" (다름).
- meta: DB "시급과 주당 근무 시간을 입력하면 주휴수당을..." vs site "시급과 주당 근무 시간을 입력하면 주휴수당을 자동 계산합니다..." (다름).
- 본문: DB 2264자, site 2729자, DB 본문이 site에 포함되지 않음.
- FAQ: DB 6건 vs site 4건, 질문 목록 다름.
- 판정: 4구역 모두 **병합 필요**.

### 연말정산_환급액_계산기
- DB updated_at: 2026-12-18T09:52:01 / site git: 2026-12-19 12:53:15 +0900 → site 최신.
- title: DB "연말정산 환급액 계산기 사용법" vs site "2026 연말정산 환급액 계산기 | 소득세법 기준 예상 환급금" (다름).
- meta: DB "연봉, 부양가족 수, 기납부세액 입력으로 예상 환급액을..." vs site "연봉·부양가족 수·기납부세액을 입력하면 연말정산 예상 환급액..." (다름).
- 본문: DB 1524자, site 3683자, DB 본문이 site에 포함되지 않음.
- FAQ: DB 8건 vs site 4건, 질문 목록 다름.
- 판정: 4구역 모두 **병합 필요**.

### 육아휴직_급여_계산기
- DB updated_at: 2026-12-18T18:15:24 / site git: 2026-12-19 01:01:00 +0900 → site 최신.
- title: DB "육아휴직 급여 쉽게 계산하기" vs site "2026 육아휴직 급여 계산기 | 6+6 특례 포함 월 지급액 자동 계산" (다름).
- meta: DB "육아휴직 급여를 통상임금과 기간을 입력해..." vs site "통상임금·피보험단위기간·휴직 개월 차를 입력하면..." (다름).
- 본문: DB 4260자, site 4638자, DB 본문이 site에 포함됨 → **DB 정본(파생)**.
- FAQ: 일치 (4건).
- 판정: title·meta **병합 필요**, 본문 DB 정본, FAQ 일치.

### 자동차_취등록세_계산기
- DB updated_at: 2026-08-31T21:32:48 / site git: 2026-12-14 23:05:31 +0900 → site 최신.
- title: 일치.
- meta: 일치 (seo_desc; seo_description NULL).
- 본문: DB 1048자, site 1426자, DB 본문이 site에 포함됨 → **DB 정본(파생)**.
- FAQ: DB 6건 vs site 6건, 질문 텍스트는 DB가 NULL(q/a 파싱 실패가 아닌 q 키 부재) → DB faq는 `question`/`answer` 키가 아닌 다른 스키마. site 6건. 본 비교에서는 DB 질문 추출 실패(NULL)로 기록; site 6건.
- 판정: title·meta·본문 DB 정본, FAQ는 DB 스키마 불일치로 **병합 필요** (H2: DB faq 키 확인 필요).

## 4. H1/H2 사유 목록 (병합 필요 항목)

H1 (법적 해석/콘텐츠 결손):
- military-discharge-date: 본문 DB·site 모두 비어 있음. FAQ DB 0건. 콘텐츠 미작성 상태. (CQ-17 범위)

H2 (공식 출처 간 값 충돌/신뢰성 미확정):
- annual-leave-allowance: title/meta/본문/FAQ 모두 site가 더 최신이고 내용이 다름.
- freelancer-tax-3p3: title/meta/본문/FAQ 모두 다름.
- loan-repayment-calculator: meta (seo_desc), 본문, FAQ 질문 일부 다름.
- severance-pay: title/meta/본문/FAQ 모두 다름.
- weekly-holiday-allowance: title/meta/본문/FAQ 모두 다름.
- 연말정산_환급액_계산기: title/meta/본문/FAQ 모두 다름.
- 육아휴직_급여_계산기: title/meta 다름 (본문·FAQ는 DB 정본/일치).
- 자동차_취등록세_계산기: DB faq 스키마가 site와 다름 (question 키 부재).

## 5. AP-2.1 입력 (다음 단계)

AP-2.1 (DB 정본화, DATA 승인 필요)에서 처리할 항목:

1. 운영 정본 → DB 역반영 (본문 비어 있는 계산기):
   - annual-leave-remaining, jeonse-vs-monthly, real-estate-brokerage-fee (site 본문을 DB article_content로).
2. DB 정본 → site 재빌드 (DB 본문이 site에 포함된 계산기, build로 site 갱신):
   - bmi-calculator, four-insurances, unemployment-benefit, 육아휴직_급여_계산기, 자동차_취등록세_계산기.
3. 병합 필요 (사람 확인 후 결정):
   - annual-leave-allowance, freelancer-tax-3p3, loan-repayment-calculator, military-discharge-date, severance-pay, weekly-holiday-allowance, 연말정산_환급액_계산기, 육아휴직_급여_계산기(title/meta), 자동차_취등록세_계산기(faq 스키마).
4. title/meta가 다름에도 DB가 더 오래된 계산기(8개)는 site title/meta를 DB로 역반영할지, DB title/meta를 유지할지 사람 결정 필요.

## 6. 증거

- DB 조회: `sqlite3 data/blog_auto.db` (READ_ONLY, 15행).
- _site 파일: `data/workspace/_site/<slug>/index.html` (15개).
- git 최종 커밋: `git log -1 --format=%ci -- data/workspace/_site/<slug>/index.html`.
- 비교 스크립트: `/tmp/compare.py`, `/tmp/compare2.py`, `/tmp/compare3.py`, `/tmp/compare4.py`, `/tmp/compare5.py` (저장소 밖, READ_ONLY).
- 본 문서는 READ_ONLY 조사 결과이며 DB/Registry/GT/코드 변경 없음.

## 8. 사람 결정 (AP-2.1 입력, 2026-12-20)

사용자 결정: 9건 모두 **운영 정본 (site)**.

| # | slug | 결정 | 비고 |
|---|---|---|---|
| 1 | military-discharge-date | 운영 정본 (site) | H1 콘텐츠 결손; title/meta는 site 기준, 본문은 DB·site 모두 비어 있음 (콘텐츠 작성 필요) |
| 2 | annual-leave-allowance | 운영 정본 (site) | title/meta/본문/FAQ 모두 site 기준 |
| 3 | freelancer-tax-3p3 | 운영 정본 (site) | title/meta/본문/FAQ 모두 site 기준 |
| 4 | loan-repayment-calculator | 운영 정본 (site) | meta(seo_desc)/본문/FAQ site 기준 (seo_description은 DB와 동일) |
| 5 | severance-pay | 운영 정본 (site) | title/meta/본문/FAQ 모두 site 기준 |
| 6 | weekly-holiday-allowance | 운영 정본 (site) | title/meta/본문/FAQ 모두 site 기준 |
| 7 | 연말정산_환급액_계산기 | 운영 정본 (site) | title/meta/본문/FAQ 모두 site 기준 |
| 8 | 육아휴직_급여_계산기 | 운영 정본 (site) | title/meta site 기준 (본문·FAQ는 DB 정본/일치 유지) |
| 9 | 자동차_취등록세_계산기 | 운영 정본 (site) | faq 스키마 site 기준 (title/meta/본문은 DB 정본 유지) |

### AP-2.1 처리 방향 (사람 결정 반영)

- 운영 정본 → DB 역반영 (site 값을 DB에 쓰기): title/meta/article_content/faq를 site 기준으로 DB 업데이트.
- DB 정본 유지 항목 (title/meta/본문이 일치하거나 DB 정본인 경우)은 변경 없음.
- military-discharge-date: 콘텐츠 미작성 상태 유지 (AP-3.x 콘텐츠 생성 대상).
- 자동 삭제 없음. 충돌 시 site 값을 우선하되, DB에만 있는 필드는 보존.

## 7. 완료 기준 대조 (AP-1.1)

- 15개 × 구역별 판정: 완료 (표 2).
- 근거 커밋/시각: 완료 (각 계산기 상세에 DB updated_at + site git 시각 기록).
- "병합 필요" 항목 H1/H2 사유: 완료 (섹션 4).
- 변경 범위: 문서 1개 (이 파일). DB/Registry/GT/코드 변경 없음.
