# 로컬 WordPress 전체 정리 + Golden 10 게시 검증 — 중단 보고서

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)
**작업 상태:** STEP0~6 완료(정리 성공), **STEP7~8에서 게시 불가 버그 발견 → 중단**

---

## FINAL VERDICT: **FAIL**

게시 대상 10개(Golden 10) 중 **0개 게시 성공**. STEP9 이후(브라우저 육안 검수/Desktop/Mobile/HTML/Console 검수)는 검수할 게시물 자체가 없어 **진행 불가**. 원인은 명확히 특정됐으나 "콘텐츠 생성 로직 수정 금지" 원칙에 따라 **수정하지 않고 여기서 중단**한다.

---

## STEP 0 — 안전 잠금 (PASS)

```
git status --short: 220 (작업 전) → 221 (작업 후, docs/LOCAL_WP_PRE_CLEANUP_SNAPSHOT.json 1건 추가)
python -c "load_config()" → cfg.get('WORDPRESS_URL') = http://salarymate.test  ✅
```
`https://blog.genon.app`(운영/외부 서버)는 이번 작업 전체에서 **단 한 번도 접근하지 않음**(모든 HTTP 호출이 `http://salarymate.test`로만 향함, 코드 레벨에서 `cfg["WORDPRESS_URL"]`만 사용하는 구조이므로 구조적으로 접근 불가능).

## STEP 1 — 작업 전 WordPress 상태 (기록 완료)

```
published: 43
draft: 189
trash: 0
pages: 1
media: 62
categories: 9 (미분류 포함)
tags: 13
```
전체 스냅샷(제목/slug/상태/날짜, 민감정보 없음) → [docs/LOCAL_WP_PRE_CLEANUP_SNAPSHOT.json](LOCAL_WP_PRE_CLEANUP_SNAPSHOT.json)

## STEP 2 — Golden 10 및 이후 콘텐츠 확정

**A. Golden 10 (10개, 변경 없음)**

| # | slug | intent |
|---|---|---|
| 1 | severance-pay | eligibility |
| 2 | weekly-holiday-allowance | howto |
| 3 | unemployment-benefit | eligibility |
| 4 | four-insurances | calculator |
| 5 | annual-leave-allowance | howto |
| 6 | severance-pay-documents | documents |
| 7 | 육아휴직_급여_계산기 | eligibility |
| 8 | 연말정산_환급액_계산기 | calculator |
| 9 | unemployment-benefit-howto | howto |
| 10 | four-insurances-documents | documents |

Golden 10 hash: `ed6d7f4e7452897a` (작업 전/후 동일 확인)

**B. Golden 10 이후 생성된 Blog 콘텐츠 — 없음**

`data/reproduction/golden10/`, `data/reproduction/golden10_ai/`를 확인한 결과 두 디렉토리 모두 정확히 Golden 10의 10개 slug만 존재. Blog Scheduler가 이번 작업 이전까지 한 번도 실행된 적이 없어(`data/schedule/blog/` 미생성 이력, 이전 세션들에서 반복 확인됨) Golden 10을 넘어서는 콘텐츠는 **현재 repository 어디에도 존재하지 않음**. 확신할 수 없는 콘텐츠를 임의로 포함하지 않는다는 원칙에 따라 B그룹은 "없음"으로 확정하고 게시 대상에서 제외.

## STEP 3~4 — 삭제 대상 확정 및 안전 확인 (PASS)

```
WP URL = http://salarymate.test  ✅
운영 WP 접근 = 0  ✅
Golden 10 원본 = repository 보존(삭제 대상은 WP 쪽 데이터만, repo 파일 무접촉)  ✅
Blog source = 보존  ✅
Calculator DB = 보존  ✅
```
삭제 대상(사전 보고): Posts 232(published 43 + draft 189), Pages 1, Media 62, Categories 8(미분류 제외), Tags 13.

## STEP 5 — 로컬 WordPress 전체 정리 결과 (PASS)

```
posts   삭제 232건 / 실패 0건
pages   삭제   1건 / 실패 0건
media   삭제  62건 / 실패 0건
categories 삭제 8건(미분류 id=1은 보존) / 실패 0건
tags    삭제  13건 / 실패 0건
```
삭제 후 재조회: posts=0, pages=0, media=0, categories=1(미분류만), tags=0 — 전부 목표 상태 도달.

## STEP 6 — 초기화 결과 확인 (PASS)

```
front page: HTTP 200
wp-admin:   HTTP 200
REST API root: HTTP 200
```
WordPress 코어는 정상 동작. 테마/플러그인 미설치 상태 그대로 유지.

## STEP 7 — Blog Publisher 경로 확인

사용 경로: `modules.blog_scheduler_adapter.run_blog_once_wp(cfg, max_count=10)` — "Blog Line → WordPress 발행" 전용 함수(docstring 확인). Calculator 경로(`run_calculator_once`)는 실행 전 monkeypatch guard로 감시했으며, **10회 시도 전체에서 호출 0건** 확인 — Calculator/Blog 경계는 정상 유지됨.

## STEP 8 — Golden 10 게시 결과 — **FAIL (0/10)**

```
elapsed: 133.5초
produced: 0
reason: no_items
10/10 전부 status=ERROR, reason="'list' object has no attribute 'items'"
```

### 문제

**위치**: `modules/blog_scheduler_adapter.py:357`
```python
pub_result = publisher.publish(post_id, seo, article, [], cfg)
```
네 번째 인자(`image_urls`)로 **빈 리스트 `[]`**를 전달한다.

**원인**: `modules/publisher.py:69-73`
```python
def publish(post_id: str, seo_data: dict, html_body: str,
            image_urls: dict, cfg: dict) -> dict:
    wp_image_urls = {}
    for kind, fpath in image_urls.items():   # ← list에는 .items()가 없음
```
`publisher.publish()`는 `image_urls`가 **dict**(예: `{"thumbnail_url": "...", "body_image_url": "..."}`, `image_generator.generate()`의 반환 형식)임을 전제로 `.items()`를 호출한다. `blog_scheduler_adapter.py`는 "Blog Line은 이미지를 생성하지 않는다"는 설계를 반영해 `[]`(빈 리스트)를 넘겼지만, `publisher.publish()`가 실제로 기대하는 "이미지 없음"의 형태는 **빈 dict `{}`**다 — 타입이 어긋나 즉시 `AttributeError`가 발생하고, 이를 `run_blog_once_wp`의 바깥 `except Exception as e:`가 그대로 문자열로 잡아 `results`에 담는다(10개 전부 동일 코드 경로를 타므로 100% 동일 오류로 실패).

**검증 방법**: `auto_generate_blog_all(cfg, calc, save=False, intent=...)`를 단독으로 직접 호출해 정상적으로 본문이 생성됨을 확인(콘텐츠 생성 자체는 문제 없음) → 오류는 그 다음 단계인 `publisher.publish()` 호출부에서만 발생함을 격리 확인.

**영향 범위**:
- `run_blog_once_wp()`를 통한 **모든** WordPress 게시 시도가 100% 실패한다(Golden 10, 향후 Golden 10 이후 콘텐츠 모두 동일).
- `run_blog_once()`(draft/isolated 모드)는 `publisher.publish()`를 호출하지 않으므로 **영향 없음**(정상 동작 예상, 이번엔 미검증).
- Calculator Line에는 영향 없음(별도 코드 경로, 이번 실행에서 호출 0건 재확인됨).
- 이 버그는 오늘 작업으로 생긴 것이 아니라 **`blog_scheduler_adapter.py` 작성 시점부터 존재했던 잠재 결함**으로 판단됨 — Blog Scheduler가 이번이 처음으로 `run_blog_once_wp`를 통해 실제 WordPress 발행을 시도한 순간이었기 때문에(BLOG_SCHEDULE.enabled가 이번 대화 전체에서 계속 false였고, Scheduler thread도 한 번도 가동된 적 없음) 지금까지 드러나지 않았던 것으로 보인다.

**수정 필요 여부**: 필요(명백한 타입 불일치 버그). **수정 방법(제안, 미실행)**: `blog_scheduler_adapter.py:357`의 네 번째 인자를 `[]` → `{}`로 교체하면 `publisher.publish()`의 `for kind, fpath in image_urls.items()`가 즉시 빈 루프로 끝나 `wp_image_urls = {}`가 되고, 이후 정상 흐름(`_wordpress_api(seo_data, html_body, {}, cfg)`)으로 진행될 것으로 예상됨. **이번 작업에서는 코드를 변경하지 않았음** — "콘텐츠 생성 로직 수정 금지"/"Blog Scheduler 구조 수정 금지" 원칙에 따라 수정 여부는 별도 승인 필요.

---

## STEP 9~15 — 브라우저 육안/HTML/Console/Desktop/Mobile 검수

**진행 불가.** 게시된 게시물이 0건이므로 검수할 대상 자체가 없다.

## STEP 16 — Blog / Calculator 경계 확인 (PASS)

```
run_calculator_once 호출 = 0   ✅ (monkeypatch guard로 실측 확인)
Calculator Scheduler 사용 = 0  ✅ (호출 경로 자체 없음)
Calculator DB 변경 = 0         ✅ (calculators 14건 그대로)
Calculator Image 호출 = 0      ✅ (경로 자체 없음, calculator_pipeline 미실행이므로 도달 불가)
```

## STEP 17 — Golden 10 보호 검증 (PASS)

```
BEFORE HASH: ed6d7f4e7452897a
AFTER  HASH: ed6d7f4e7452897a
Golden 10 변경 = 0  ✅
```

## STEP 18 — Repository 보호 검증 (PASS)

```
git status --short: 220 → 221 (docs/LOCAL_WP_PRE_CLEANUP_SNAPSHOT.json 신규 추가 1건만)
```
Golden 10 / Blog source / Calculator pipeline / Scheduler / Registry — 전부 이번 작업으로 인한 변경 없음(위 파일 추가 1건 제외).

## STEP 19 — DB 영향 확인 (PASS)

```
calculators: 14 → 14 (무변경)
```
이번 작업은 WordPress 게시만 시도했으므로(그마저 실패) Calculator DB는 애초에 손댈 경로가 없음.

## STEP 20~21 — 테마/플러그인

미설치 확인(설치 시도 자체를 하지 않음). 필요 기능 분류는 **STEP9~15 검수 결과가 있어야** 의미 있게 수행 가능하므로, 이번 단계에서는 수집하지 않음(근거 없이 목록만 만들면 실제 콘텐츠 특성을 반영하지 못함).

---

## STEP 22 — 최종 결과표

| 검증 항목 | 결과 |
|---|---|
| 대상 WP = salarymate.test | PASS |
| 외부 운영 WP 접근 | 0 |
| 기존 Posts 정리 | PASS |
| 기존 Draft 정리 | PASS |
| 기존 테스트 Media 정리 | PASS |
| Golden 10 게시 | **FAIL (0/10)** |
| Golden 10 이후 콘텐츠 게시 | N/A(대상 없음, §STEP2-B) |
| 중복 게시 | 0(게시된 것이 없어 중복도 없음) |
| 제목 표시 | 미검증(게시물 없음) |
| 본문 표시 | 미검증 |
| Calculator 표시 | 미검증 |
| Calculator 실제 계산 | 미검증 |
| HTML 정상 | 미검증 |
| Console Error | 미검증 |
| Desktop | 미검증 |
| Mobile | 미검증 |
| Golden 10 hash | 동일/PASS |
| Calculator DB 변경 | 0/PASS |
| Repository 변경 | 0(스냅샷 파일 1건 제외)/PASS |
| 테마 설치 | 0 |
| 플러그인 설치 | 0 |

## STEP 23 — 최종 판정: **FAIL**

로컬 WordPress 초기화(STEP0~6)는 완전히 성공했으나, **Golden 10 게시(STEP8)가 0/10으로 실패**해 이후 모든 육안 검수 단계를 진행할 수 없다. 핵심 조건("Golden 10 게시 PASS")이 충족되지 않으므로 PASS WITH ISSUES가 아니라 **FAIL**로 판정한다.

## STEP 24 — 다음 조치 제안 (승인 필요, 미실행)

1. `modules/blog_scheduler_adapter.py:357`의 `publisher.publish(post_id, seo, article, [], cfg)` → `publisher.publish(post_id, seo, article, {}, cfg)` 로 인자 타입만 수정(list→dict, 로직 변경 없음) — 승인 시 별도 세션에서 진행 권장.
2. 수정 후 **다시 STEP7~24를 처음부터 재실행**해야 함(WordPress는 이미 깨끗한 상태이므로 STEP0~6은 재사용 가능, 재정리 불필요).
3. `run_blog_once`(draft/isolated 모드)는 이번에 검증하지 않았음 — 별도로 안전 확인 가능(이 경로는 `publisher.publish()`를 호출하지 않아 이번 버그와 무관할 것으로 예상되나 미검증 상태).
