# Calculator 수동 생성 최종 실증 + WP/Image 0호출 + Web App 연결 전수검증

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)
**작업 유형:** 진단 + 실제 1건 실증(real AI 호출 포함) + 전수검증

---

## STEP 0 — 작업 전 상태 보존

```
git status --short: 216개 항목(기존 누적, 무변경 유지)
git log -5: 27afbe2 / 63af28b / 317e03e / 622f217 / 950dcb6
calculators row count: 14
articles row count: 53
calculators 최신 updated_at: 2026-08-19T10:05:13.470497
Golden 10 hash: ed6d7f4e7452897a (10건)
WordPress: 접속 시도 없음(기준 상태 확인만)
Dashboard: PUBLISH_SCHEDULE.enabled=false, BLOG_SCHEDULE.enabled=false (둘 다 OFF 유지)
```

## 1. 실행한 Calculator

**대상**: `calc_20260808211722_52a5` (slug: `freelancer-tax-3p3`, "프리랜서 3.3% 원천징수 계산기")

**선정 근거**: DB 14건 중 Golden 10 슬러그(10개)와 교집합이 없는 4건(`freelancer-tax-3p3`, `jeonse-vs-monthly`, `annual-leave-remaining`, `military-discharge-date`) 중, `article_content` 기존값 0바이트(안전하게 신규 생성 가능) + registry상 `needs_human_legal=False`+법령(`소득세법 제127조`/국세청) 기입 완료(legal-HOLD 없이 끝까지 생성 가능) + 기존 quality_hold 이력 없음 조건을 모두 만족하는 유일한 후보로 선정. Golden 10은 대상에서 완전히 배제됨.

## 2. 실제 실행 경로

```
python 스크립트(scratchpad, 저장소 미커밋) → run_calculator_once(cfg, max_count=1, only_cid="calc_20260808211722_52a5")
```
`run_calculator_once`는 3개 Dashboard 진입점("🧮 계산기 생성"/"🧮 계산기 관리"/통합 실행 버튼)이 공통으로 호출하는 바로 그 함수이며, `only_cid`는 이 함수 자체가 지원하는 정식 파라미터("재평가 재도전 등 특정 계산기만 재생성용", 기존 docstring)로 특정 계산기를 지정하는 합법적 수동 경로다. Scheduler(Calculator/Blog 어느 쪽도) ON 하지 않음.

## 3. 생성 시간

```
elapsed: 159.4초
처리 2건(첫 후보 REWRITE 3회 재시도 후 품질보류, 두 번째 후보 PASS → 발행완료)
```

## 4. `article_content` 저장 결과 — **PASS**

```
실행 전: article_content length = 0
실행 후: article_content length = 45,139  (증가분 전부 확인)
updated_at: 2026-08-08 21:17:23 → 2026-08-22 08:03:38 (정상 갱신)
```

## 5. Web App 실제 표시 결과 — **PARTIAL(중요 발견 있음, 아래 참조)**

`app_generator.generate_calculator()`로 실제 정적 웹앱 파일(index.html/style.css/script.js)을 생성해 `data/workspace/_site/freelancer-tax-3p3/`(기존 파일 갱신)에 반영하고, Browser 도구로 실제 로드해 확인:

- 페이지 타이틀 정상: "2026 프리랜서 3.3% 원천징수 계산" (한글 인코딩 깨짐 없음)
- 계산기 UI(입력 폼/버튼/면책문구/푸터) 정상 렌더링 확인(`get_page_text`)
- `article_content`가 `.sm-article` 섹션에 실제로 삽입되어 있음을 JS 런타임으로 확인(`document.querySelector('.sm-article').innerText.length === 40231`, 생성된 원문과 일치)

**⚠️ 중요 발견**: `.sm-article` 섹션의 `getComputedStyle().display`가 **`"none"`**으로 실제 화면에는 숨겨져 있음을 확인. 원인을 끝까지 추적한 결과:

- `run_calculator_once`가 `article_content`에 저장하는 값은 `final_html`(AI 작성 본문 + "계산기 사용하기" CTA + **WordPress 삽입용 인라인 위젯 전체**, 이 위젯은 `SHOW_ARTICLE/FAQ/RELATED/ADSENSE/CPA/PWA=False`로 만들어진 **자체 완결 조각**이며 자체 `<style>`/`<script>`/`SM_CONFIG` JSON을 포함)이다.
- `app_generator.render_article()`가 이 `article_content`(위젯 전체 포함)를 그대로 페이지의 `<section class="sm-article">` 안에 재삽입하면서, **위젯 내부의 `<script>SM_CONFIG={"show_article":false,...}</script>`가 페이지에 중복으로 존재**하게 되고, 그 스크립트의 `init()`이 실행되며 `hideEl(".sm-article")`을 호출 — 이후 페이지 본연의(올바른, `show_article:true`인) `SM_CONFIG`가 파일 뒤쪽에서 다시 설정되지만, 이미 인라인 스타일로 걸린 `display:none`을 되돌리는 코드는 없어 **계속 숨김 상태로 남는다**.
- 즉, `.sm-article` 안에 **계산기 위젯이 통째로 한 번 더 중첩**되어 들어있고(시각적 중복 위험), 그 부작용으로 기사 섹션 전체가 숨겨진다.
- **재현 확인**: `_show_flags(cfg)`/`_sm_config(calc,cfg)`를 직접 호출하면 `show_article=True`가 정확히 나옴 — `app_generator.py` 자체의 로직 결함이 아니라, **오늘 이전 작업(Calculator→WP 제거 시 `final_html`을 `article_content`에 저장하도록 배선한 결정)에서 비롯된 부작용**임을 확정.
- **이번 작업에서 수정하지 않음**(지시대로 발견 즉시 보고 후 중단). 근본 수정안: `article_content`에는 `final_html`(위젯 포함본)이 아니라 `body_html`(순수 AI 작성 본문, 위젯/CTA 조립 이전 값)을 저장하도록 변경 필요 — **별도 승인 후 후속 작업으로 남김**.

## 6. WP 호출 수 — **0 (PASS, 동적 검증)**

`modules.publisher.publish`를 실행 전 monkeypatch로 감시(호출 시 즉시 RuntimeError)하고 실제 1건을 실행 — **호출 0회**(카운터 `publisher_publish: 0`, 예외 미발생).

## 7. WP Media 호출 수 — **0 (PASS)**

`requests.Session.request`를 감시해 URL에 `wp-json` 또는 `salarymate.test`가 포함된 모든 HTTP 요청을 카운트 — **`wp_http: 0`**(WP post API/media API 어느 쪽도 호출되지 않음). `wp_post_id`/`wp_permalink`/`wp_status` 필드도 생성되지 않음(코드 자체에서 삭제됨, §12 이전 작업 확인).

## 8. Image Generator 호출 수 — **0 (PASS, 동적 검증)**

`modules.image_generator.generate`를 monkeypatch로 감시(호출 시 즉시 RuntimeError) — **호출 0회**(카운터 `image_generator_generate: 0`, 예외 미발생). 실행 중 `data/outputs/` 등에 신규 썸네일/본문 이미지 파일 생성 없음.

## 9. Image Pipeline 호출 수 — **0 (PASS)**

`image_pipeline/`은 애초에 `calculator_pipeline.py`에서 import조차 되지 않음(이전 작업에서 확인됨, 오늘 재확인 불필요 — 정적 그래프상 도달 불가능한 경로).

## 10. DB 변경 내역

| 항목 | 실행 전 | 실행 후 | 판정 |
|---|---|---|---|
| calculators row count | 14 | 14 | 무관 데이터 변경 0 — PASS |
| articles row count | 53 | 55 (+2) | 대상 계산기 생성 기록만 — PASS |
| `calc_20260808211722_52a5`.article_content | 0자 | 45,139자 | 허용된 변경 |
| `calc_20260808211722_52a5`.updated_at | 2026-08-08 | 2026-08-22 08:03:38 | 허용된 변경 |
| 다른 13개 calculators.updated_at | — | 무변경 확인 | PASS |
| WordPress 관련 DB 필드(wp_post_id 등) | — | 신규 생성 0건 | PASS |

새 articles 2건: cid=`calc_20260808211722_52a5`에 "품질보류"(첫 후보, REWRITE 한도 초과) 1건 + "발행완료"(두 번째 후보, 실제 콘텐츠 완성) 1건 — 전부 대상 계산기 소속, 무관 데이터 변경 없음.

## 11. Golden 10 hash 비교

```
실행 전: ed6d7f4e7452897a
실행 후: ed6d7f4e7452897a
결과: UNCHANGED (10/10 그대로)
```

## 12. Blog Scheduler 영향

```
data/schedule/blog/ : 실행 전후 모두 미생성(Blog Scheduler 미실행 상태 그대로)
modules/blog_scheduler_adapter.py, content/blog/ : 이번 세션 Edit/Write 호출 없음(무변경)
BLOG_SCHEDULE.enabled : false → false (무변경)
```
Calculator 실행 → Blog Scheduler 실행 0건, Blog 콘텐츠 변경 0건 확인.

## 13. Dashboard 상태

`dashboard.py`는 이번 세션에서 무변경(직전 세션에서 확정된 상태 유지: Calculator 자동 Scheduler 없음/수동 생성 가능, 📝 Blog Schedule 탭 정상). 이번 작업(스크립트 직접 실행)은 Dashboard 프로세스를 켜지 않고 진행했으므로 Dashboard 상태 자체에 영향 없음.

## 14. Regression 결과

```
1차: 976 passed, 3 failed, 3 skipped (101.3s)
2차(-rs 재실행): 979 passed, 0 failed, 3 skipped (98.6s)
```
`test_image_pipeline_p1/p2/p3.py`의 cp949 subprocess 인코딩 실패가 **실행마다 재현 여부가 갈리는 간헐적(flaky) 현상**임을 이번에 재확인(1차 실행에서만 재현, 2차 실행에서는 통과). 두 실행 모두에서 **오늘 작업(Calculator 1건 실증)으로 인한 신규 실패는 0건** — cp949 3건은 기존에 알려진 EXISTING/UNRELATED 이슈로 재확인(수정하지 않음, 지시 준수). `979 passed, 3 skipped`(스킵 3건은 `test_openrouter_provider.py`의 실 API 필요 테스트 2건 + `test_image_pipeline_p3.py`의 조건부 스킵 1건 — 전부 사전에 의도된 skip).

## 15. 최종 정적 전수검색 (재확인)

```
calculator_pipeline publisher / image_generator / image_pipeline / wp_post / wp_status / wp_permalink
→ modules/calculator_pipeline.py 내 0건(이전 작업에서 이미 제거·재확인됨)

run_calculator_once → publisher / image_generator / WordPress
→ 간접 호출 경로 없음(import 자체가 없어 도달 불가능)
```

---

## STEP 16 — 최종 결과표

| 검증 항목 | 결과 |
|---|---|
| Calculator 수동 실행 | PASS |
| Calculator 콘텐츠 생성 | PASS |
| `article_content` 저장 | PASS |
| Web App 표시 | **PARTIAL** — 데이터 저장/페이지 로드/타이틀/UI 정상이나, 위젯 중첩 부작용으로 기사 섹션이 `display:none`으로 숨겨짐(§5 상세) |
| WP post API 호출 | 0 / PASS |
| WP media API 호출 | 0 / PASS |
| Image Generator 호출 | 0 / PASS |
| Image Pipeline 호출 | 0 / PASS |
| Blog Scheduler 영향 | 0 / PASS |
| Golden 10 변경 | 0 / PASS |
| DB 무관 데이터 변경 | 0 / PASS |
| Dashboard 상태 | PASS(무변경) |
| Regression | PASS(신규 실패 0건, 기존 cp949 flaky 재확인) |

---

## STEP 17 — 최종 판정

```
Calculator
 ├─ 수동 생성             PASS
 ├─ article_content 저장   PASS
 ├─ Web App 표시           PARTIAL (아래 참조)
 ├─ WP 호출                0
 ├─ WP Media 호출          0
 ├─ Image 호출             0
 └─ Image Pipeline         0

Blog
 ├─ Blog Scheduler         영향 없음
 ├─ Golden 10              변경 없음
 └─ Blog 데이터            변경 없음

전체
 ├─ Regression             신규 실패 0
 ├─ DB                     의도 외 변경 0
 └─ Dashboard              정상
```

### FINAL VERDICT: **PASS WITH ISSUES**

WP/Image 0호출은 정적+동적 검증 모두로 완전히 증명됐고(§6~9), Calculator 수동 생성과 DB 저장도 실증으로 확인됐다(§4). 다만 §5에서 발견한 대로, **기사 섹션이 실제 화면에 보이지 않는 부작용**이 확인되어 "Web App 표시" 항목만 PASS가 아니라 PARTIAL로 판정한다. 이 문제는 오늘의 WP/Image 제거 작업과는 무관하게 **이전 작업에서 `article_content`에 무엇을 저장할지 결정한 방식(final_html vs body_html)**에서 비롯된 것으로, 지시대로 임의 수정하지 않고 원인·영향 범위만 보고한다.

**후속 조치 제안(승인 필요, 이번 작업 범위 아님)**: `modules/calculator_pipeline.py`의 `repo.update_generated(cid, {"article_content": final_html, ...})`를 `{"article_content": body_html, ...}`로 변경 — 위젯/CTA/내부링크는 `app_generator.render_article()`이 웹앱 페이지 자체에서 이미 별도로 조립하므로, 순수 AI 작성 본문만 저장하면 중첩 문제가 해소될 것으로 판단됨(코드 변경 없이 분석만, 실제 수정은 미실행).
