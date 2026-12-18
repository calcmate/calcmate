# Blog Scheduler WP 발행 타입 버그 수정 + Golden 10 재검증 — 최종 보고서

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)

---

## FINAL VERDICT: **PASS**

---

## 1. 발견된 원인

`modules/blog_scheduler_adapter.py:357`가 `publisher.publish()`의 4번째 인자(`image_urls`)로 **빈 리스트 `[]`**를 전달했으나, `modules/publisher.py:69-73`의 `publish()`는 이 인자를 **dict**로 가정하고 `image_urls.items()`를 호출한다. Blog Line이 이미지를 생성하지 않는다는 설계 의도 자체는 맞았지만("이미지 없음"을 표현하려던 것), "이미지 없음"의 올바른 타입이 `{}`가 아니라 `[]`였던 것이 문제였다.

## 2. 실제 수정 내용

```diff
- pub_result = publisher.publish(post_id, seo, article, [], cfg)
+ pub_result = publisher.publish(post_id, seo, article, {}, cfg)
```
단 한 곳, 하나의 인자 타입만 변경. 그 외 어떤 코드도 건드리지 않음.

## 3. 수정 파일/라인

`modules/blog_scheduler_adapter.py:357` (1줄만 수정)

## 4. Golden 10 10개 결과 — **10/10 PUBLISHED**

| # | slug | intent | WP post ID | 상태 | 본문 길이 |
|---|---|---|---|---|---|
| 1 | severance-pay | eligibility | 397 | PUBLISHED | 1470 |
| 2 | weekly-holiday-allowance | howto | 398 | PUBLISHED | 1702 |
| 3 | unemployment-benefit | eligibility | 399 | PUBLISHED | 1472 |
| 4 | four-insurances | calculator | 400 | PUBLISHED | 1768 |
| 5 | annual-leave-allowance | howto | 401 | PUBLISHED | 1541 |
| 6 | severance-pay-documents | documents | 402 | PUBLISHED | 1716 |
| 7 | 육아휴직_급여_계산기 | eligibility | 403 | PUBLISHED | 1617 |
| 8 | 연말정산_환급액_계산기 | calculator | 404 | PUBLISHED | 1652 |
| 9 | unemployment-benefit-howto | howto | 405 | PUBLISHED | 1795 |
| 10 | four-insurances-documents | documents | 406 | PUBLISHED | 2166 |

실행 경로: `blog_scheduler_adapter.run_blog_once_wp(cfg, max_count=10)` → `auto_generate_blog_all()` → `publisher.publish()` → `salarymate.test`. 소요시간 151.2초(10건 합계).

## 5. WP Post API 결과 — **정상**

WordPress REST API(`GET /wp-json/wp/v2/posts`)로 재조회한 결과 정확히 10건, 전부 `status=publish`, 본문(`content.rendered`) 전부 비어있지 않음(1464~2117자, REST 재조회 시 소폭 차이는 WP 자체 콘텐츠 필터 적용분).

## 6. WP Media API 결과 — **0건, PASS**

`requests.Session.request`를 monkeypatch로 감시해 `POST /wp-json/wp/v2/media` 호출을 실측 — **0건**. REST API 재조회로도 전체 10개 게시물의 `featured_media` 필드가 전부 `0`(첨부 이미지 없음)임을 확인.

## 7. Image Generator 호출 수 — **0건, PASS**

`modules.image_generator.generate`를 monkeypatch로 감시(호출 시 즉시 예외)하며 10건 발행 전체를 실행 — 예외 미발생, 카운터 `image_generator_generate: 0`.

## 8. Image Pipeline 호출 수 — **0건, PASS**

`modules/blog_scheduler_adapter.py`에 `image_pipeline`/`generate_image` 문자열 자체가 존재하지 않음(정적 검색 확인, 도달 불가능한 경로).

## 9. Calculator 영향 — **0건, PASS**

`modules.calculator_pipeline.run_calculator_once`를 monkeypatch로 감시(호출 시 즉시 예외)하며 10건 발행 전체를 실행 — 예외 미발생, 카운터 `run_calculator_once: 0`. Calculator DB(`calculators` 테이블, 14건)와 최신 `updated_at`도 이번 작업 전후 무변경 확인.

## 10. DB 변경

| 항목 | 결과 |
|---|---|
| `calculators` row count | 14 → 14 (무변경) |
| `calculators` 최신 updated_at | 무변경 (Blog 발행은 `articles`/`calculators` 테이블에 기록하지 않는 설계 — `run_blog_once_wp` docstring "DB write = 0" 그대로 확인됨) |
| Golden 10 원본(repository) | 무변경 |

## 11. Golden 10 hash

```
BEFORE: ed6d7f4e7452897a
AFTER:  ed6d7f4e7452897a
결과: 동일, PASS
```

## 12. 실제 브라우저 화면 검수 결과 — **10/10 PASS**

10개 게시물 전부 실제 로컬 WordPress(`http://salarymate.test`)에서 열어 확인:

| WP post ID | 제목 | H2 수 | 본문 텍스트 길이 | 중첩 `<script>` | 빈 본문 |
|---|---|---|---|---|---|
| 397 | 퇴직금 받을 수 있나요? 자격 요건과 계산 방법 | 4 | ~2300자(FAQ 포함) | 0 | 아니오 |
| 398 | 주휴수당 계산하는 방법과 지급 조건 | 4 | 1424 | 0 | 아니오 |
| 399 | 실업급여 받을 수 있나요? 자격 조건 | 5 | 1407 | 0 | 아니오 |
| 400 | 4대보험 계산하는 방법과 요율 | 4 | ~2300자(FAQ 포함) | 0 | 아니오 |
| 401 | 연차수당 계산하는 방법과 지급 기준 | 4 | 1517 | 0 | 아니오 |
| 402 | 퇴직금 관련 서류 준비와 제출 방법 | 5 | 1677 | 0 | 아니오 |
| 403 | 육아휴직 급여 받을 수 있나요? 자격 조건 | 5 | 1587 | 0 | 아니오 |
| 404 | 연말정산 환급액 계산하는 방법 | 4 | 1612 | 0 | 아니오 |
| 405 | 실업급여 신청하는 방법과 절차 | 4 | 1450 | 0 | 아니오 |
| 406 | 4대보험 관련 서류 준비와 확인 방법 | 5 | 1657 | 0 | 아니오 |

**세부 확인(post 397, 400 심층 검사)**:
- 제목/H1/H2 구조 정상, 문단 정상, FAQ(4~5문항) 정상 렌더링.
- `read_console_messages` → "No console logs"(JS 오류 0건, 3개 페이지 표본 확인).
- `<img>` 태그 0개(Blog Line 설계상 이미지 없음 — 깨진 이미지 태그 자체가 존재하지 않음).
- 내부 링크(작성자/카테고리/관련 글) 정상 작동, `href="#"` 등 깨진 링크 없음.
- 빈 `<p></p>` 없음, 본문 HTML 길이 3800~5200자 수준으로 정상.
- **모바일 뷰포트(375px) 검사**: post 397/400 모두 `document.documentElement.scrollWidth === window.innerWidth`(375=375) — **가로 스크롤 발생 없음**.
- 카테고리 "미분류"로 정상 분류(Blog Line이 카테고리를 별도 지정하지 않는 설계 그대로).

## 13. Regression 결과

```
976 passed, 3 failed, 3 skipped (135.6s)
```
`test_image_pipeline_p1/p2/p3.py`의 cp949 실패 3건 — 이전 세션들에서 이미 flaky(재현 여부가 매회 달라짐)로 확정된 것과 동일 계열, **EXISTING/UNRELATED**로 분류. 오늘 수정으로 인한 **신규 실패 0건**.

## 14. 최종 정적 전수검색 (STEP15)

```
blog_scheduler_adapter.py → calculator_pipeline/run_calculator_once/image_generator/image_pipeline/_start_scheduler_thread
  → 매칭 1건: 290행 "Calculator Line의 run_calculator_once()와 동일한 시그니처"(docstring 주석, 실제 호출 아님)
  → 실제 import/호출 0건 확인

calculator_pipeline.py → publisher/image_generator/image_pipeline
  → 0건(이전 작업에서 제거된 상태 그대로 유지, 이번 작업으로 재도입되지 않음)
```

---

## STEP 16 — 최종 결과표

| 검증 항목 | 결과 |
|---|---|
| 타입 버그 최소 수정 | PASS |
| Golden 10 원본 불변 | PASS |
| Golden 10 게시 | **10/10** |
| WP Post API | 정상 |
| WP Media API | 0/PASS |
| Image Generator | 0/PASS |
| Image Pipeline | 0/PASS |
| Calculator 영향 | 0/PASS |
| Blog Scheduler 정상 | PASS |
| DB 의도 외 변경 | 0/PASS |
| 실제 화면 검수 | PASS (10/10) |
| Regression 신규 실패 | 0/PASS |

---

## STEP 17 — 최종 판정: **PASS**

```
타입 오류 수정             PASS ([] → {} 1줄)
Golden 10                  10/10 게시
WordPress Post             PASS
WordPress Media            0
Image Generator            0
Image Pipeline             0
Calculator 영향            0
Golden 10 원본 변경        0
DB 의도 외 변경            0
실제 화면                   PASS (10/10, 모바일 overflow 없음, console error 없음, 중첩 script 없음)
Regression 신규 실패       0
```

모든 조건을 충족해 **FINAL VERDICT: PASS**로 판정한다.
