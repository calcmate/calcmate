# Phase 6-C — Rank Math + UpdraftPlus 최종 선정 및 설치

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트, `blog.genon.app` 접근 0건)
**선행 문서:** [PHASE6_WORDPRESS_PLUGIN_RESEARCH_REPORT.md](PHASE6_WORDPRESS_PLUGIN_RESEARCH_REPORT.md), [PHASE6B_SEO_DESCRIPTION_BUG_DIAGNOSTIC.md](PHASE6B_SEO_DESCRIPTION_BUG_DIAGNOSTIC.md), [P6B5_META_DESCRIPTION_FALLBACK_FIX.md](P6B5_META_DESCRIPTION_FALLBACK_FIX.md)

---

## FINAL VERDICT: **PASS**

`seo_description → publisher fallback → WordPress excerpt → Rank Math → <meta name="description">` 전 구간이 실제 신규 테스트 게시물(WP post 410)로 끊기지 않고 연결됨을 실측 확인했다. Golden10은 hash/status/excerpt 전부 무변경.

---

## 1. 설치 전 상태

```
pytest tests/ -q  → 991 passed, 9 failed(cairosvg, 기존 환경 문제), 3 skipped
git status --short → 240줄(작업 전)
publisher.py fallback: 존재 확인("excerpt": seo.get("meta_description") or seo.get("seo_description", ""))
P6B-5 테스트 6개: 존재 확인
Golden10 hash(11건, 397~406+409): 전부 사전 스냅샷과 일치 → docs/_p6c_pre_snapshot.json
```

## 2. Rank Math 설치

| 항목 | 값 |
|---|---|
| 설치 방법 | WordPress 코어 REST API `POST /wp-json/wp/v2/plugins`(`slug: "seo-by-rank-math"`) — wp-admin UI 클릭이 아닌 REST 직접 호출. 이후 `POST .../plugins/seo-by-rank-math/rank-math {"status":"active"}`로 활성화 |
| 설치 버전 | 1.0.276 |
| 활성화 여부 | 활성(active) |
| 활성화한 모듈 | Setup Wizard는 REST로 완료할 수 없어(§4 참고) 사용자가 직접 wp-admin에 로그인해 완료함. 구체적으로 어떤 모듈을 켰는지는 사용자의 UI 조작 내역이라 이번 세션에서 직접 관측하지 못했으나, 실측 결과 **Title & Meta(설명 §5)와 Open Graph는 작동 확인**, **Schema(FAQ/Breadcrumb 등)는 미출력(JSON-LD 0건 유지)** — 요청드린 대로 Schema는 꺼두신 것으로 추정됨 |
| 비활성화한 모듈 | Schema 계열로 추정(JSON-LD 0건 실측), Sitemap도 미확인(§7) |

## 3. Rank Math description 구조 (설치 전 조사 + 설치 후 실측)

**실제 meta key**: `rank_math_description`(postmeta, 개별 글에서 수동/AI로 명시 설정 시 최우선 사용). CalcMate 발행 파이프라인은 이 필드를 채우지 않는다(표준 REST `/wp/v2/posts`로는 Rank Math 전용 메타 필드에 쓸 수 없음 — 별도 커스텀 REST 확장 필요, 이번 범위에서 구축하지 않음).

**저장 위치**: 개별 설정 시 `wp_postmeta.rank_math_description`. CalcMate가 이를 채우지 않으므로 실질적으로 이 필드는 항상 비어있다.

**읽는 위치(우선순위, 공식 문서 기준)**:
1. `rank_math_description`(postmeta) — 비어있음(CalcMate 미사용)
2. Focus keyword 기반 자동 생성 — 비어있음(CalcMate 미설정)
3. **`post_excerpt`(WordPress 네이티브 excerpt)** — publisher.py의 fallback이 채우는 바로 그 필드
4. 본문 첫 부분에서 자동 추출 — excerpt도 없을 때의 최종 폴백

**excerpt와의 관계**: 개별 description을 지정하지 않으면 Rank Math는 **WordPress 네이티브 `post_excerpt`를 자동으로 SEO description 소스로 채택**한다(§3 우선순위 3번). 이것이 P6B-5에서 수정한 publisher.py fallback과 Rank Math를 연결하는 핵심 고리다.

## 4. P6B-5 연동 검증 (STEP1 재확인 + STEP6 실측)

**STEP1 재확인 결과**: `main.py`(legacy)와 `blog_scheduler_adapter.py`(신규) 둘 다 정확히 동일한 `publisher.publish()` → `_wordpress_api()`를 공유함을 코드로 재확인(변경 없음, 이전 진단과 동일).

**설치 직후 1차 확인(수정 전 상태 — 참고용)**: Rank Math 활성화 직후에는 프론트엔드에 아무 변화가 없었다. 조사 결과 **Rank Math는 wp-admin UI 전용 Setup Wizard를 완료해야 프론트엔드 SEO 출력을 시작하는 설계**임을 확인했다(REST API로 우회 불가 — Rank Math 전용 REST 네임스페이스가 `/wp-json/` 목록에 아예 노출되지 않음을 확인). 이 지점에서 wp-admin 로그인이 필요했고, 비밀번호 입력은 금지된 작업이라 사용자에게 직접 진행을 요청했다.

**Wizard 완료 후 실측(§6 신규 테스트 게시물, WP post 410)**:

```
[Blog seo_description]      "테스트용 SEO 설명입니다."
        ↓ (publisher.py fallback, P6B-5 수정)
[WP REST payload.excerpt]   "테스트용 SEO 설명입니다."   (payload 구성은 P6B-5 mock 테스트로 이미 검증됨)
        ↓
[WordPress 저장 필드]       wp_posts.post_excerpt = "테스트용 SEO 설명입니다."  (실측: GET /wp/v2/posts/410?context=edit → excerpt.raw)
        ↓
[Rank Math]                 rank_math_description 없음 → focus keyword 없음 → post_excerpt 채택
        ↓
[HTML meta description]     <meta name="description" content="테스트용 SEO 설명입니다."/>  (실측: 프론트엔드 페이지 소스)
[HTML og:description]       동일 값으로 출력됨(Open Graph도 excerpt 기반, 부가 확인)
```

**연결이 끊기지 않음을 실측으로 확정 — Case A.**

### 참고: Golden10(post 400)에서의 실측(수정 전 excerpt=빈 값인 상태)

post 400은 아직 재발행하지 않아 `post_excerpt`가 여전히 빈 문자열이다. 이 상태에서 Rank Math는 §3의 4번째 우선순위(본문 자동 추출)로 폴백해 다음과 같은 description을 자동 생성해 출력했다:
> "2026년 4대보험에 대한 근로자 부담 요율은 각 보험의 법적 근거에 따라 설정되어 있습니다. 이 계산기의 원리는..."

이는 excerpt가 없을 때 Rank Math가 스스로 본문에서 추출한 값이며, `**국민연금**` 같은 원본 Markdown 노출 문제는 이 자동 추출 텍스트에는 포함되지 않았다(추출 지점이 본문 앞부분이라 우연히 그 문제 구간을 피함 — 매회 그렇다는 보장은 없음). Golden10을 재발행하지 않는 한 이 자동 추출 상태가 유지된다(§8).

## 5. 테스트 결과

이번 단계는 지시서 원칙("SEO description 생성 로직/publisher.py 수정 금지")에 따라 **신규 코드 테스트를 추가하지 않았다** — P6B-5에서 이미 작성한 6개 mock 테스트(`tests/test_publisher_seo_description_fallback.py`)가 payload 구성 로직을 검증하고, 이번 단계는 그 위에 **실제 WordPress + Rank Math를 통한 end-to-end 실측**(§4)으로 보완했다. 코드 레벨 신규 테스트는 없음(정상 — 이번 단계는 설치/설정 검증이지 코드 변경이 아님).

## 6. Golden10 보호

```
비교 대상 11건(397~406 + 409) 전부:
  content(rendered) hash  → 전부 동일(무변경)
  status                  → 전부 publish 유지(무변경)
  excerpt(raw)             → 전부 동일(빈 문자열 그대로, 무변경 — 재발행하지 않았으므로 당연)
```
**Rank Math 설치만으로 기존 게시물의 저장된 콘텐츠/excerpt가 자동으로 수정되는 현상은 없었다.** 단, §4에서 확인했듯 **렌더링 레이어**(Rank Math가 프론트엔드에 추가로 출력하는 `<meta name="description">`, Open Graph 태그)는 재발행 없이도 즉시 나타났다 — 이는 저장된 데이터가 아니라 매 요청마다 Rank Math가 동적으로 계산해 출력하는 것이므로 "콘텐츠 변경"에 해당하지 않는다.

**추가 발견(범위 밖이지만 정직하게 기록)**: Rank Math 활성화 후 Golden10 게시물의 `<link rel="canonical">` 태그가 **사라졌다**(설치 전에는 WordPress 코어가 기본 제공하던 self-referencing canonical이 있었으나, 설치 후 재확인 시 canonical 태그 자체가 0건). 이는 Rank Math가 코어의 기본 canonical 출력을 필터로 제거하면서 자신의 canonical을 새로 출력해야 하는데, Rank Math 설정(Titles & Meta 등)에서 이 부분이 아직 완전히 설정되지 않았을 가능성이 있다. **이번 단계(description 연동)의 범위를 벗어나므로 수정하지 않고 발견 사실만 기록한다** — 후속 확인이 필요한 항목으로 별도 관리 권장.

## 7. UpdraftPlus

| 항목 | 값 |
|---|---|
| 설치 방법 | Rank Math와 동일한 코어 REST API(`POST /wp-json/wp/v2/plugins`, `slug: "updraftplus"`) |
| 설치 버전 | 1.26.7 |
| 활성화 여부 | 활성(active), REST로 재확인 완료 |
| 백업 기능 확인 | **REST API로 직접 검증 불가.** UpdraftPlus도 전용 REST 네임스페이스를 등록하지 않으며(`/wp-json/` 목록에 없음), 백업 실행/스케줄 설정은 wp-admin 대시보드의 자체 AJAX 인터페이스 전용이다. "지금 백업" 실행, DB/파일 백업 옵션 노출 여부, 복원 기능은 **사용자가 wp-admin UI에서 직접 확인하신 내역을 별도로 전달받지 못해 이번 보고서에서는 "설치·활성화 확인"까지만 실측 확정하고, 백업 실행 자체의 성공 여부는 미확인 항목으로 남긴다.** |
| 외부 저장소 연결 | 하지 않음(DEFER, 지시서 원칙 그대로) |

## 8. 설치하지 않은 플러그인

```
LiteSpeed Cache   — 미설치(서버 스펙 미확정, DEFER 유지)
WP Super Cache    — 미설치(DEFER 유지)
Wordfence         — 미설치(DEFER 유지)
TOC 플러그인      — 미설치(DEFER 유지)
Page Builder      — 미설치(DO NOT INSTALL 유지)
광고 플러그인      — 미설치(DO NOT INSTALL 유지)
기타(소셜공유/댓글강화/이미지최적화) — 전부 미설치
```

## 9. 최종 판정

```
Rank Math 설치/활성화                PASS
Rank Math description 4단계 연결      PASS(실측 확정 — Case A)
Golden10 콘텐츠/hash/excerpt 무변경    PASS
Golden10 자동 수정 여부               없음(PASS)
UpdraftPlus 설치/활성화               PASS
UpdraftPlus 백업 기능 실증            미확인(REST 범위 밖, UI 확인 필요)
Regression(991 유지, 신규 실패 0)      PASS
Repository 변경 범위(publisher.py 추가 수정 없음, calculator/scheduler/Golden10 파일 무변경)  PASS
발견된 부수 이슈(canonical 태그 소실)  범위 밖 — 수정하지 않고 기록만 함
```

## FINAL VERDICT: **PASS**

핵심 목표 — "Rank Math가 기존 publisher fallback을 대체하는 것이 아니라, 기존 `seo_description → publisher` 데이터 흐름이 실제 검색엔진용 description까지 정상적으로 연결되는지 확인하는 것" — 을 신규 테스트 게시물(WP post 410)의 실측으로 증명했다. P6B-1에서 해결한 데이터 유실 버그는 Rank Math 설치 과정에서 재발하지 않았다. SEO description 자체의 품질 개선(P6B-2, GOLDEN_10 하드코딩 설명문의 품질 문제)은 이번 단계에서 다루지 않고 그대로 별도 과제로 남겨둔다.

**단, 두 가지는 후속 확인이 필요한 상태로 남는다**: (1) UpdraftPlus의 실제 백업 실행 성공 여부(wp-admin UI 확인 필요), (2) Rank Math 설치 후 canonical 태그가 사라진 현상(Rank Math 설정 재확인 필요, 이번 범위 밖).

---

## STEP 12 — Repository 변경 범위 확인

```
git diff modules/publisher.py  → P6B-5에서 만든 1줄 변경 그대로 유지, 이번 세션 추가 수정 없음
calculator_pipeline.py / blog_scheduler_adapter.py / content/blog/* / Golden10 관련 파일  → 전부 무변경
신규 소스 파일  → 없음(이번 단계는 WordPress 플러그인 설치이며 코드 변경을 수반하지 않음)
```

WordPress 플러그인 설치는 로컬 WordPress DB(`wp_options`의 `active_plugins` 등)에 반영되며 Git 추적 대상이 아니다 — Repository에는 흔적을 남기지 않는다(예상대로).
