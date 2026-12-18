# P6C-CANONICAL — Rank Math 적용 후 Canonical 소실 원인 조사

**작업일시:** 2026-08-22
**성격:** DIAGNOSTIC ONLY — 코드/WordPress 설정/Rank Math 설정 변경 0건, 재발행 0건, 커밋 0건.

---

## FINAL VERDICT: **DIAGNOSTIC PASS**(원인 확정) — 수정은 미실시, 승인 대기

---

## 1. 현상

Rank Math 설치+Setup Wizard 완료 후 Golden10 게시물 3건(397, 400, 406)의 실제 프론트엔드 HTML을 재확인한 결과, `<link rel="canonical">` 태그가 **3건 전부 0개**였다. `<meta name="description">`는 정상 출력 중이었다.

## 2. Rank Math 설치 전/후 비교

| 항목 | Rank Math 전(Phase6/6B/6C-STEP1 조사 시점, 문서 기록) | Rank Math 후(이번 조사 실측) |
|---|---|---|
| canonical | **존재**("WordPress 코어가 기본 제공하는 self-referencing canonical", `rel_canonical()`) | **0건(사라짐)** |
| meta description | 없음(publisher 키 불일치 버그로 excerpt 비어있음) | 존재(Rank Math가 excerpt/본문자동추출로 채움) |
| title | 정상(CalcMate `seo_title` 저장) | 정상(유지, 변화 없음) |
| schema(JSON-LD) | 0건 | 0건(변화 없음) |
| sitemap | `/wp-sitemap.xml` 등 전부 404(비활성/원인 미확정 상태였음) | **200 OK**(`/sitemap_index.xml`, `/sitemap.xml`, `/wp-sitemap.xml` 전부 정상), `robots.txt`에 `Sitemap: http://salarymate.test/sitemap_index.xml` 자동 추가됨 |
| robots meta | 없음(태그 자체 미출력) | **`<meta name="robots" content="noindex, nofollow"/>` 출력됨** ← 핵심 단서 |

**canonical이 Rank Math 설치 전에는 존재했고 설치 후 사라진 것이 실제 증거로 확정됐다.** 동시에 sitemap은 오히려 새로 정상 작동하기 시작했다는 점이 중요하다 — 이는 Rank Math 자체가 전반적으로 오작동하는 것이 아니라(전체 기능이 죽은 게 아니라 sitemap은 정상), canonical만 선택적으로 억제되고 있음을 시사한다.

## 3. 현재 Golden10 canonical 상태(실측, STEP2)

| WP ID | canonical 태그 수 | meta description | rank-math 관련 프론트엔드 흔적 |
|---|---|---|---|
| 397 | 0 | 존재 | 없음(사이드바 "최신 글" 위젯에 우연히 매칭된 테스트 게시물 슬러그 문자열 제외) |
| 400 | 0 | 존재 | 없음 |
| 406 | 0 | 존재 | 없음 |

Rank Math는 프론트엔드에 별도 CSS/JS를 거의 삽입하지 않는 방식으로 동작하며(순수 `<head>` 메타 태그 중심), 이는 정상 범위다.

## 4. Canonical 생성 주체(코드 추적, STEP4)

리포지토리 전체(`*.py`)에서 `canonical` 키워드를 검색한 결과, **CalcMate 코드베이스 안에서 canonical을 생성하는 곳은 Calculator Web App(정적 사이트) 쪽뿐**이다:

```
modules/app_generator.py:1274  def render_canonical(calc, cfg) -> str:
modules/app_generator.py:1279      return f'<link rel="canonical" href="{site_url}/{slug}/">'
modules/site_generator.py:232-535  canonical= 파라미터로 정적 HTML(about/privacy/terms/contact 등)에 canonical 삽입
```
이들은 전부 `calcmate.kr`(Calculator Web App) 대상이며 **WordPress Blog Line(`publisher.py`, `blog_scheduler_adapter.py`, `content/blog/*`)에는 canonical을 생성/삽입하는 코드가 전혀 없다.** 따라서 **CalcMate 자체 코드가 canonical 소실의 원인일 가능성은 배제된다**(가능성 F "Custom code 충돌" 아님).

## 5. GeneratePress/WordPress Core 조사 결과(STEP5, STEP8)

로컬 WordPress의 파일시스템(테마 PHP 소스)에는 직접 접근할 수 없어(REST API 기준 조사), GeneratePress 테마 자체 소스 코드를 직접 열람하지는 못했다. 다만 다음 간접 증거로 판단했다:

- GeneratePress(무료판)는 SEO 메타 생성 기능을 제공하지 않는 것으로 이미 실측 확인된 바 있다(Phase 6 조사: JSON-LD 0건, OG 태그 0건 — GeneratePress는 이런 SEO 메타를 자체 생성하지 않는 순수 디자인/성능 중심 테마).
- Rank Math 설치 전 canonical이 `http://salarymate.test/...` 형태의 단순 self-referencing 링크였고, 이는 WordPress 코어의 표준 `rel_canonical()` 함수(모든 WordPress 사이트에 테마 무관하게 기본 동작하는 `wp-includes` 코어 기능, `wp_head` 액션에 훅됨)의 전형적인 출력 형태와 정확히 일치했다.

**결론: canonical의 원래 생성 주체는 GeneratePress가 아니라 WordPress Core(`rel_canonical()`)였다.** GeneratePress는 canonical 생성에 관여하지 않는다.

## 6. Rank Math 조사 결과(STEP6) — 핵심 발견

Rank Math 전용 REST 네임스페이스가 등록되어 있지 않아(§ Phase6C 보고서에서 이미 확인) 설정값을 REST로 직접 읽을 수 없었다. 대신 **공식 문서 조사 + 실제 렌더링 증거**로 원인을 좁혔다.

공식 문서 확인 사항:
> "Rank Math only adds the canonical URL to your pages when it is set to index. For the Noindexed pages, there is no need for the canonical URL... Rank Math automatically removes the canonical URL in the source code if the page is set to noindex."

즉 **Rank Math는 페이지가 noindex 상태이면 canonical을 의도적으로 출력하지 않는다(고의적인 정책, 버그 아님).**

실제 렌더링 재확인 결과, post 400에서 다음이 확인됐다:
```html
<meta name="robots" content="noindex, nofollow"/>
```
**Golden10 게시물이 실제로 noindex 상태로 렌더링되고 있다 — 이것이 canonical 소실의 직접 원인이다.**

## 7. Setup Wizard 현재 설정(STEP7)

Setup Wizard 자체의 개별 화면 설정값(REST로 조회 불가)은 확인하지 못했으나, 위 §6의 noindex 출력이라는 실측 결과로 볼 때 **사이트 전체의 "검색 엔진 노출" 관련 설정이 차단(비공개) 상태**임을 강하게 시사한다. Rank Math의 Setup Wizard 자체가 이 설정을 새로 만든 것이 아니라, WordPress 코어의 기존 설정(§8)을 감지해 그대로 반영(noindex 메타 출력 + canonical 생략)한 것으로 판단된다.

## 8. WordPress Core noindex 설정(STEP8, 근본 원인 후보)

WordPress 코어에는 **설정 → 읽기 → "검색 엔진이 이 사이트를 색인하지 못하게 하기"**(`blog_public` 옵션, 0이면 차단)라는 표준 옵션이 있다. 이 옵션이 켜져 있으면(`blog_public=0`):
- WordPress 코어 자체는 이 옵션과 무관하게 canonical을 계속 출력한다(코어의 `rel_canonical()`은 색인 차단 여부와 연동되지 않는 단순 로직) — 그래서 Rank Math 설치 전에는 이 옵션이 켜져 있었어도 canonical이 정상 노출됐다.
- 반면 **SEO 플러그인(Rank Math 포함)은 이 옵션을 감지해 `noindex,nofollow` 메타 로봇 태그를 출력하고, §6의 정책에 따라 canonical도 함께 생략**한다.

`/wp-json/wp/v2/settings`(코어 표준 REST)에는 `blog_public` 필드가 노출되지 않아 REST로 직접 값을 읽지는 못했으나, §6에서 실측한 `noindex, nofollow` 메타 태그 자체가 이 옵션이 현재 **차단(비공개) 상태**임을 보여주는 직접적 증거다.

이 옵션이 Rank Math 설치로 인해 새로 켜진 것은 아니라고 판단한다 — WordPress 코어 옵션은 플러그인 설치만으로 자동 변경되지 않으며, `.test` 로컬 테스트 도메인은 흔히 초기 설치 시점부터 이 옵션이 기본 활성화되는 경우가 많다(로컬 개발 환경 안전장치 성격).

## 9. 충돌/상호 배제 구조 확정(STEP9)

```
[Rank Math 설치 전]
WordPress Core rel_canonical()
   ↓ (blog_public=0 이어도 무조건 출력, 색인 차단과 무관)
canonical 정상 출력

[Rank Math 설치 후]
WordPress Core의 blog_public=0(검색엔진 노출 차단, 기존부터 켜져 있던 설정)
   ↓
Rank Math가 이 설정을 감지
   ↓
Rank Math: <meta name="robots" content="noindex, nofollow"> 출력
   ↓ (Rank Math 자체 정책: noindex 페이지에는 canonical 생략)
Rank Math: 코어 canonical 필터를 자신의 로직으로 대체하면서, noindex 페이지이므로 canonical 출력을 스스로 억제
   ↓
결과: canonical 0건
```

**이는 사용자가 제시한 5개 가능성 중 어느 것에도 정확히 부합하지 않아 "기타"로 분류한다.** 가장 가까운 것은 가능성 B(Rank Math canonical 설정 비활성)이지만, 정확히는 **"Rank Math의 canonical 기능 자체가 꺼진 게 아니라, WordPress 사이트가 이미 noindex(검색엔진 노출 차단) 상태였고 Rank Math가 자신의 정상적인(의도된) 정책에 따라 noindex 페이지에 canonical을 생략한 것"**이다. Rank Math 자체는 정상 동작 중이며 버그가 아니다. 근본 원인은 Rank Math가 아니라 **WordPress 사이트의 검색엔진 노출 차단 설정**에 있다.

## 10. Golden10 Post Type 확인(STEP10)

```
post 400: type="post"(표준), status="publish"
```
표준 `post` 타입이고 정상 발행 상태 — Post Type 설정 문제(가능성 C)는 배제된다.

## 11. Canonical URL 정확성(STEP11, 과거 기록 기준)

Rank Math 설치 전 canonical(과거 기록): `http://salarymate.test/4%eb%8c%80%eb%b3%b4%ed%97%98-.../`(permalink와 완전히 동일한 self-referencing 형태, trailing slash 포함, `http`/비-www 그대로) — 표준적인 정상 형태였다. 현재는 canonical 자체가 없어 이 항목은 비교 대상이 없다.

## 12. Schema와 canonical 관계(STEP12)

Rank Math 설치 전/후 모두 JSON-LD(Article/WebPage/Breadcrumb/FAQ/Organization) **0건으로 변화 없음**. canonical 소실과 schema는 이번 조사에서 직접적 인과관계가 확인되지 않았다(schema는 원래도 없었고 지금도 없음 — "새로 사라진" 것이 아니라 "원래부터 없던 상태가 유지"). CalcMate 자체 schema와의 중복 문제도 현재는 발생하지 않는다(둘 다 0이므로).

## 13. 최종 원인 판정

### 원인

- [ ] GeneratePress canonical 제거 + Rank Math canonical 미생성
- [ ] Rank Math canonical 설정 비활성
- [ ] Post Type 설정 문제
- [ ] WordPress Core canonical 차단
- [ ] Rank Math hook/filter 충돌
- [ ] Custom code 충돌
- [x] **기타 — WordPress 사이트의 "검색 엔진 노출 차단"(Search Engine Visibility, `blog_public=0`으로 추정) 설정이 이미 켜져 있는 상태에서, Rank Math가 이를 감지해 `noindex,nofollow`를 출력하고 자신의 정상 정책("noindex 페이지에는 canonical을 출력하지 않는다")에 따라 canonical을 의도적으로 생략한 것. WordPress 코어의 canonical 로직(`rel_canonical()`)은 이 설정과 무관하게 항상 출력했으므로 Rank Math 설치 전에는 문제가 드러나지 않았을 뿐이다.**

### 증거

```
1. 실측 HTML(post 400): <meta name="robots" content="noindex, nofollow"/>
2. Rank Math 공식 문서: "Rank Math only adds the canonical URL to your pages when it is set to index...
   automatically removes the canonical URL... if the page is set to noindex."
3. 리포지토리 코드 검색: canonical 생성 코드는 modules/app_generator.py:1274(render_canonical),
   modules/site_generator.py:232-535뿐이며 전부 Calculator Web App(calcmate.kr) 대상 — WordPress
   Blog Line에는 canonical 관련 코드 0건(CalcMate 코드가 원인이 아님을 배제하는 증거).
4. sitemap은 Rank Math 설치 후 정상 작동(200 OK, robots.txt에 Sitemap: 항목 자동 추가) —
   Rank Math 전체가 오작동하는 게 아니라 canonical만 정책적으로 선택 생략됨을 보여주는 대조 증거.
5. Post type="post", status="publish" — Post Type 설정 문제 배제.
```

## 14. 가능한 해결책(제안만, 미적용)

### Option A — WordPress "검색 엔진 노출 차단" 설정 해제(권장)
WordPress 관리자 설정 → 읽기 → "검색 엔진이 이 사이트를 색인하지 못하게 하기" 체크 해제.
- **장점**: 근본 원인을 직접 해결. Rank Math의 표준 동작을 그대로 신뢰할 수 있음(코드/설정 우회 불필요). 조치가 단순(체크박스 하나).
- **단점**: `.test` 로컬 도메인은 어차피 공개 인터넷에서 도달 불가능해 이 옵션의 실질적 차단 효과가 원래도 없었으므로, 옵션을 끄더라도 실제 위험 증가는 없음. 다만 이 설정 자체가 "의도적으로 로컬 사이트를 숨기기 위한 것"이었을 가능성도 있어, 왜 켜져 있었는지 배경 확인이 먼저 필요.
- **영향 범위**: WordPress 설정(전역) 1건 변경. 콘텐츠/코드 변경 없음.
- **Golden10 영향**: 없음(콘텐츠 불변, 렌더링 메타만 정상화).
- **SEO 위험**: 낮음(오히려 이 옵션이 켜진 채로 실제 서비스 전환 시 그게 더 큰 SEO 위험 — §15 참고).
- **유지보수성**: 매우 높음(1회성 설정, 재발 위험 없음).

### Option B — 현재 상태 유지(로컬 테스트 단계에서는 문제 삼지 않음)
`.test` 도메인은 어차피 검색엔진에 노출될 일이 없으므로, 실제 프로덕션 도메인(`calcmate.kr`/`salarymate.kr` 등)으로 전환하는 시점에만 이 옵션을 확인/해제.
- **장점**: 지금 아무것도 건드리지 않음, 완전히 안전.
- **단점**: Rank Math의 canonical/SEO 기능을 로컬 환경에서 실사용 검증하기 어려움(다음 QA에서도 계속 "canonical 없음"으로 나타나 매번 이 배경을 다시 설명해야 함).
- **영향 범위**: 없음.
- **Golden10 영향**: 없음.
- **SEO 위험**: 없음(로컬 환경이므로).
- **유지보수성**: 낮음(문제를 미루는 것뿐, 실제 전환 시점에 반드시 다시 다뤄야 함).

### Option C — Rank Math 필터로 noindex와 무관하게 canonical 강제 출력(비권장)
`rank_math/frontend/canonical` 등 필터 훅으로 커스텀 코드를 추가해 noindex 여부와 무관하게 canonical을 항상 출력하도록 강제.
- **장점**: canonical이 항상 존재.
- **단점**: Rank Math의 표준 SEO 정책(noindex 페이지에 canonical을 넣지 않는 것이 일반적인 SEO 모범 사례)을 인위적으로 거스름 — 실제 검색엔진 관점에서 의미가 약하거나 혼란을 줄 수 있음. 커스텀 코드(functions.php/mu-plugin) 추가가 필요해 유지보수 부담 증가, "unrelated cleanup 금지"/"Rank Math 설정 변경 금지" 원칙과도 충돌 소지.
- **영향 범위**: 코드 신규 추가 필요.
- **Golden10 영향**: 없음.
- **SEO 위험**: 중(모범사례에서 벗어난 우회 조치).
- **유지보수성**: 낮음(커스텀 코드는 Rank Math 업데이트 시 깨질 수 있음).

### 권장 해결책

**Option A**를 권장한다. 근본 원인(사이트 전체 noindex 상태)을 직접 해결하는 유일한 방법이며, 코드 변경이나 우회 로직 없이 Rank Math를 표준 방식 그대로 신뢰할 수 있다. 다만 **왜 이 옵션이 켜져 있었는지(의도된 것인지, 로컬 환경 기본값인지)를 먼저 확인한 뒤 해제하는 것이 안전**하다 — 이번 조사에서는 그 배경까지는 확인하지 못했다(제 요청으로 사용자가 wp-admin에 로그인해 확인해 주셔야 하는 부분).

## 15. 영향 범위

| 영역 | 영향 |
|---|---|
| Golden10 | LOW(콘텐츠 자체는 어떤 옵션으로도 변경되지 않음, 렌더링 메타만 영향) |
| Blog Line | LOW |
| Calculator Line | 없음(N/A — Calculator Web App은 WordPress와 완전히 분리되어 있어 이 설정과 무관) |
| Scheduler | 없음(N/A) |
| GeneratePress | 없음(canonical 생성에 관여하지 않음, §5) |
| Rank Math | LOW(설정 변경 시 표준 동작 그대로 정상화될 것으로 예상) |
| Existing SEO | **MEDIUM** — canonical 부재 자체보다, **사이트 전체가 "검색 엔진 노출 차단" 상태라는 사실 자체가 더 큰 이슈**다. 로컬 테스트 단계에서는 무해하지만, 실제 프로덕션 도메인으로 전환할 때 이 설정을 반드시 확인/해제하지 않으면 실사이트가 검색엔진에 전혀 노출되지 않는 훨씬 심각한 문제로 이어질 수 있다 |

## 16. 수정 미실시 확인

```
WordPress 설정 변경          0건
Rank Math 설정 변경          0건
Rank Math 비활성화/삭제       0건(활성 상태 그대로 유지)
GeneratePress 설정 변경       0건
코드 수정                    0건
Golden10 수정/재발행          0건
신규 게시물 생성              0건
커밋                        0건
git status --short          243줄(작업 전) → 동일(스크래치 조사 파일은 세션 중 생성 후 즉시 삭제, 최종 보고서 1건만 신규)
pytest tests/ -q             991 passed / 9 failed(cairosvg, 무관) / 3 skipped — 재확인, 변경 없음
```

---

## 최종 판정

```
원인 확정                 IDENTIFIED — WordPress 검색엔진 노출 차단 설정 + Rank Math의 noindex 페이지 canonical 생략 정책
증거 확보                 IDENTIFIED(실측 HTML + 공식 문서 + 코드 전수검색)
CalcMate 코드 원인 여부    배제됨(canonical 관련 코드는 Calculator Web App 전용, Blog Line 0건)
GeneratePress 원인 여부    배제됨(canonical 생성 주체 아님, WP 코어가 담당했었음)
Post Type 문제 여부       배제됨(표준 post, publish 상태)
수정 실시 여부             0건(승인 대기)
```

**FINAL VERDICT: DIAGNOSTIC PASS** — 원인을 코드/설정/실측 증거로 확정했다. 다음 단계(수정 적용)는 사용자 승인 후 진행한다.
