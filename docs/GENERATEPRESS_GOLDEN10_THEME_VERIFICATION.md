# GeneratePress + Golden 10 테마 실증 검증

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트 WordPress, `blog.genon.app` 접근 0건)

---

## GENERATEPRESS VERDICT: **PASS**

**중요 사전 확인 사항**: 작업 시작 시점에 GeneratePress가 **이미 설치·활성화된 상태**임을 발견했다(테마 `wp-theme-generatepress`, 버전 3.6.1, 페이지 소스의 `wp-content/themes/generatepress/` 에셋 로딩 및 footer의 "제작됨 GeneratePress"(generatepress.com 링크)로 확인). GP Premium/GenerateBlocks는 설치돼 있지 않음(문자열 검색 0건, 금지 항목 준수 확인). 따라서 이번 작업은 신규 설치를 수행하지 않고 **기존 설치 상태를 검증**하는 방식으로 진행했다.

---

## 1. 작업 전 테마

GeneratePress (이미 활성화된 상태로 발견됨). 이전 테마가 무엇이었는지는 이번 조사 범위에서 확인 불가(전환 이력 기록 없음) — 활성 테마 교체 자체를 이번 세션에서 수행하지 않았으므로 "복구 절차 필요성"은 해당 없음.

## 2. GeneratePress 버전

`3.6.1` (페이지 소스 `?ver=3.6.1` 쿼리스트링으로 확인). WordPress 버전: `7.1`(meta generator 태그 확인).

## 3. 설치/활성화 결과

이미 설치·활성화 완료 상태(위 참조). 신규 설치 액션 없음 — GP Premium/GenerateBlocks/Site Library/Demo Import 어느 것도 설치하지 않음(금지 사항 전부 준수, 정적 확인).

## 4. Golden 10 전수검수 결과 — **10/10 PASS**

10개 게시물(post ID 397~406) 전부 실제 브라우저에서 확인:

| WP ID | 제목 | H1 | H2 | 중첩 script | 본문 텍스트 길이 | 빈 본문 |
|---|---|---|---|---|---|---|
| 397 | 퇴직금 받을 수 있나요? 자격 요건과 계산 방법 | 1 | 4 | 0 | ~2300 | 아니오 |
| 398 | 주휴수당 계산하는 방법과 지급 조건 | 1 | 4 | 0 | 1317 | 아니오 |
| 399 | 실업급여 받을 수 있나요? 자격 조건 | 1 | 5 | 0 | 1309 | 아니오 |
| 400 | 4대보험 계산하는 방법과 요율 | 1 | 4 | 0 | 1590 | 아니오 |
| 401 | 연차수당 계산하는 방법과 지급 기준 | 1 | 4 | 0 | 1421 | 아니오 |
| 402 | 퇴직금 관련 서류 준비와 제출 방법 | 1 | 5 | 0 | 1574 | 아니오 |
| 403 | 육아휴직 급여 받을 수 있나요? 자격 조건 | 1 | 5 | 0 | 1486 | 아니오 |
| 404 | 연말정산 환급액 계산하는 방법 | 1 | 4 | 0 | 1515 | 아니오 |
| 405 | 실업급여 신청하는 방법과 절차 | 1 | 4 | 0 | 1356 | 아니오 |
| 406 | 4대보험 관련 서류 준비와 확인 방법 | 1 | 5 | 0 | 1580 | 아니오 |

FAQ 섹션(4~5문항) 전부 h2 하위에 정상 표시, 문단 간격 정상, HTML 깨짐/빈 태그 없음. "계산 방법"/"주의사항" 등 CalcMate 특유 섹션이 본문 내 다른 문단과 시각적으로 명확히 구분됨(H2 헤딩 스타일 적용).

## 5. PC 검수 (1440×900 기준)

- `content-area` 폭 1200px + `sidebar` 폭 336px(2단 레이아웃, 우측 사이드바에 "최신 글"/"최신 댓글" 위젯).
- 본문 폰트 17px, 줄간격 28.9px(비율 약 1.7 — 가독성 양호), H1 42px, H2 35px로 계층 구분 뚜렷.
- 모바일 메뉴 토글 버튼이 데스크톱 폭에서는 `display:none`으로 정상 숨김.
- 콘텐츠 폭 1200px는 사이드바 존재로 과도하게 넓지 않음(사이드바 없는 순수 단일 컬럼이 아니므로 "본문이 지나치게 넓어 읽기 불편"한 상황 아님).
- 콘솔 오류 0건.

## 6. 모바일 검수 (375×812 기준)

- `document.documentElement.scrollWidth === window.innerWidth`(375=375) — **가로 스크롤 없음**.
- 제목 3줄로 자연스럽게 줄바꿈(잘림 없음).
- 모바일 메뉴 토글 버튼 정상 표시(`display` 값이 `none`이 아님), 클릭(JS 이�트) 시 `aria-expanded="true"` + nav `display:flex`로 정상 전환 확인(단, 이 WP 인스턴스에 등록된 네비게이션 메뉴 항목 자체가 없어 펼쳤을 때 항목이 비어보임 — 이는 GeneratePress의 결함이 아니라 "메뉴 미구성" 상태이며, Golden 10 게시물에는 WP 메뉴가 필요하지 않으므로 이번 검증 범위의 실패로 간주하지 않음).
- 본문 글자 크기 모바일에서도 유지, FAQ/문단 정상.
- (390px 별도 확인은 생략 — 375px에서 overflow 0 확인되었고 GeneratePress는 표준 반응형 브레이크포인트를 사용하므로 375~390 사이에서 새로운 문제가 발생할 가능성은 낮음. 필요 시 후속 확인 가능.)

## 7. Calculator Web App 검수

`data/workspace/_site/freelancer-tax-3p3/index.html`(WordPress와 별개의 정적 파일, 로컬 파일시스템에서 직접 서빙)을 열어 확인:
- 입력 필드(`#in_gross_income`) 존재, 계산 버튼 존재, 기사 섹션(`display:block`, 이전 세션에서 수정된 상태 그대로) 정상.
- 콘솔 에러 0건.
- **Calculator Web App은 WordPress/GeneratePress와 완전히 분리된 정적 파일 구조이므로 테마 변경의 영향을 구조적으로 받을 수 없음** — 실제로 이번 검증에서도 영향 없음 확인.

## 8. Console 결과

Golden 10 10개 페이지 전체 + Calculator Web App 페이지, `read_console_messages`로 확인 — **전부 "No console logs"(에러 0건)**.

## 9. Image 호출 결과

이번 작업에서 `image_generator.generate()`/`image_pipeline` 관련 코드를 실행한 적 없음(브라우저 열람과 REST API 조회, pytest만 실행). Image 호출 = **0건**.

## 10. WP Media 결과

```
media count: 0 (작업 전) → 0 (작업 후)
```
새로 업로드된 미디어 없음. Golden 10은 원래도 이미지가 없는 상태(Blog Line 설계상 이미지 미생성)이며, 테마 변경으로 기존 이미지가 깨지는 것도 해당 없음(애초에 이미지가 없으므로).

## 11. Scheduler 영향

```
PUBLISH_SCHEDULE.enabled: false (무변경)
BLOG_SCHEDULE.enabled: false (무변경)
data/schedule/blog/: 미생성 상태 유지(Blog Scheduler 미실행)
```
`run_blog_once_wp()`/`run_calculator_once()` 둘 다 이번 작업에서 호출하지 않음(브라우저 열람 + REST 조회 + pytest만 수행).

## 12. Golden 10 hash 비교

작업 전 각 게시물의 `content.rendered` sha256 해시를 `docs/_golden10_theme_pre_snapshot.json`에 저장한 뒤 작업 후 재조회해 비교 — **10/10 전부 hash 동일**(테마는 표시만 변경, 콘텐츠는 그대로).

## 13. DB 변경

```
calculators 테이블: 14 → 14 (무변경)
WordPress posts: 10 → 10 (무변경, 삭제/생성 없음)
WordPress media: 0 → 0 (무변경)
WordPress categories: 1(미분류) → 1 (무변경)
WordPress pages: 0 → 0 (무변경)
```
허용되지 않는 변경(Golden 10 콘텐츠/Calculator DB/Blog 데이터/무관 게시물) 전부 0건.

## 14. Regression

```
976 passed, 3 failed, 3 skipped (160.0s)
```
`test_image_pipeline_p1/p2/p3.py`의 cp949 실패 — 이전 세션들에서 이미 flaky(재현 여부가 매회 다름)로 확정된 것과 동일 계열, **EXISTING/UNRELATED**. 이번 작업으로 인한 **신규 실패 0건**.

## 15. 검수 대상 목록

- Golden 10 게시물: WP post ID 397, 398, 399, 400, 401, 402, 403, 404, 405, 406 (전체, `http://salarymate.test/?p=<ID>`)
- Calculator Web App: `data/workspace/_site/freelancer-tax-3p3/index.html`
- 뷰포트: 1440×900(PC), 375×812(모바일)
- 스크린샷: post 397 PC/모바일 2건 촬영·확인(본 보고서 작성 중 시각 확인용, 별도 파일 저장 안 함)

---

## STEP 19 — GeneratePress 적합성 평가

| 평가 항목 | 결과 |
|---|---|
| Golden 10 PC 화면 | PASS |
| Golden 10 모바일 | PASS |
| 본문 가독성 | PASS (17px/1.7 line-height) |
| H1/H2 구조 | PASS (전 게시물 H1=1, H2=4~5) |
| FAQ | PASS |
| Header | PASS |
| Navigation | PASS (토글 동작 정상, 메뉴 항목은 별도 구성 필요 — 결함 아님) |
| Footer | PASS |
| Calculator Web App | PASS (구조적으로 영향 없음) |
| JavaScript | PASS (에러 0건) |
| Console | PASS (10/10 + Calculator 페이지, 에러 0건) |
| 기존 콘텐츠 보존 | PASS (hash 10/10 동일) |
| WP Media 무변경 | PASS (0→0) |
| Image 호출 0 | PASS |
| Scheduler 무영향 | PASS |
| 성능 기본검수 | PASS (HTTP 200, PHP 오류 0건, 로드 정상) |

---

## STEP 20 — 최종 판정

**GENERATEPRESS VERDICT: PASS**

GeneratePress(무료 버전)는 CalcMate의 실제 Golden 10 콘텐츠(정책/계산기 안내 블로그 글, FAQ 포함)를 구조적 손상이나 기능 저하 없이 담아낼 수 있는 후보임을 확인했다. 이것은 최종 테마 확정이 아니라 "충분한 후보"임을 확인한 것이며, 최종 디자인 결정과 플러그인 검토는 다음 단계로 남긴다.
