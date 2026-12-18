# CalcMate Phase 6 — WordPress 플러그인 1차 조사

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트, `blog.genon.app` 접근 0건)
**성격:** DIAGNOSTIC / RESEARCH ONLY — 플러그인 설치·활성화·설정 변경 0건, 테마/콘텐츠/Golden10/Scheduler 수정 0건.

---

## 이번 단계 결과 요약

플러그인 설치 **0건**, WordPress 설정 변경 **0건**, Golden10 변경 **0건**(작업 전후 rendered hash 10/10 동일 확인). 아래는 조사 결과이며, **최종 선정은 다음 단계에서 사용자가 확정**한다.

---

## A. 현재 환경

| 항목 | 값 |
|---|---|
| WordPress | 7.1 |
| PHP | 8.3.30 |
| 서버(로컬) | Apache/2.4.66 (Win64) — **실제 운영 서버 스펙 미확정**(LiteSpeed 여부 등은 서버 계약 후 별도 확인 필요) |
| GeneratePress | 3.6.1(무료), Child Theme 없음(`template` == `stylesheet` == `generatepress`, 부모 테마를 그대로 사용) |
| Custom code | Child theme/functions.php 커스텀 코드는 REST API 기준 조사 범위에서 발견되지 않음(로컬 WP 파일시스템에 직접 접근하지 못해 100% 확정은 아니며, Site Identity 등은 Customizer 설정값으로 이미 존재) |
| 현재 플러그인 | Akismet(기본 번들, **비활성**) 1개뿐. SEO/캐시/보안/TOC/백업 플러그인 **0개** |
| MU-plugin | REST API로는 확인 불가(전용 엔드포인트 없음, 파일시스템 접근 필요 — 미확인 항목으로 분리) |
| Permalink | Pretty permalink(`/포스트명/` 구조, 퍼센트 인코딩 한글 슬러그 확인됨) |
| Sitemap | **제공되지 않음** — `/wp-sitemap.xml`, `/?sitemap=index` 모두 404, `robots.txt`에도 `Sitemap:` 참조 없음. WordPress 5.5+ 코어 sitemap 기능이 비활성화됐거나 rewrite 캐시 문제로 추정되나, 로컬 파일시스템 미접근으로 정확한 원인은 미확정(미확인 항목) |
| robots.txt | `User-agent: *` / `Disallow: /wp-admin/` / `Allow: /wp-admin/admin-ajax.php` — 기본값, 커스터마이징 없음 |
| 계산기 Web App embed | **WordPress에 임베드되어 있지 않음.** Golden10 게시물 실측 결과 `<iframe>` 0건, 계산기 관련 `<script src>` 0건, `calcmate.kr` 참조 0건. Calculator Web App(`data/workspace/_site/`)은 완전히 독립된 정적 사이트로 `calcmate.kr` 별도 도메인에 배포 예정(현재 실배포 여부 미확인) |
| Calculator API 호출 | 0건 — 계산기 JS(`script.js`)는 순수 클라이언트 사이드 계산이며 `fetch`/`XMLHttpRequest`/`ajax`/`wp-json` 호출이 코드에 전혀 없음 |
| FAQ schema | **Blog(WordPress) 측: 0건.** `content/blog/template.py:build_blog_jsonld()` 함수가 FAQPage JSON-LD를 생성하지만 실제 발행 경로(`blog_scheduler_adapter.py`)에서 호출되지 않는 dead code — 실측(post 400)으로 JSON-LD 블록 0개 확인. **Calculator Web App 측: 이미 완비.** FAQPage + Organization + BreadcrumbList JSON-LD가 정적 파일 생성 시점에 이미 삽입됨 |
| canonical | **Blog(WordPress) 측**: WordPress 코어가 기본 제공하는 self-referencing canonical만 존재(`salarymate.test` 기준, CalcMate 자체 로직 아님). **Calculator Web App 측**: 자체 canonical 완비(`calcmate.kr` 기준) |
| meta description | **Blog(WordPress) 측**: 저장되지 않음(버그). `modules/publisher.py`가 `excerpt`를 `seo.get("meta_description", "")`로 조회하지만, 실제 Blog 발행 경로(`blog_scheduler_adapter.py`)는 `seo = {"seo_title":..., "seo_description":...}`로 **"seo_description" 키**를 사용 — 키 이름 불일치로 `excerpt.raw`가 항상 빈 문자열. 실측(post 400) 확인됨. **Calculator Web App 측**: `<meta name="description">` 정상 존재 |
| OG 태그 | Blog(WordPress) 측 0건. GeneratePress 무료판은 OG 태그를 자체 생성하지 않음(실측 확인) |

> **핵심 구조적 통찰**: CalcMate는 이미 **완전히 분리된 두 개의 사이트**로 구성되어 있다 — ① Calculator Web App(정적, `calcmate.kr` 예정, SEO 메타/canonical/FAQ+Organization+Breadcrumb schema 자체 완비) ② Blog(WordPress, `salarymate.test`, canonical만 WP 코어 기본 제공, meta description 버그로 미저장, FAQ schema 코드는 존재하나 미연결). **SEO 플러그인은 오직 ②(Blog/WordPress)에만 적용 가능하고 의미가 있으며, ①(Calculator Web App)은 WordPress 밖에 있어 플러그인의 영향권 자체가 아니다.** 이는 원 지시서의 "SEO/캐시/보안 플러그인이 계산기에 영향을 줄 수 있다"는 전제를 현재 아키텍처 기준으로 재검토해야 함을 의미한다(§9 참고).

---

## B. CalcMate 구조 세부 확인

| 구조 항목 | 확인 결과 |
|---|---|
| 계산기 Web App embed 방식 | 없음(비연결 상태). iframe/script 삽입 방식 자체가 아직 결정되지 않음 |
| Blog 콘텐츠 HTML 구조 | H1 1개 + H2 4~5개 + FAQ(`<dl><dt><dd>` 순수 HTML, Gutenberg FAQ 블록 아님) + 문단. 이미지 0개(Blog Line 설계상 이미지 미생성) |
| 발행 방식 | WordPress REST API(`POST /wp-json/wp/v2/posts`)로 완성된 HTML 문자열을 `content`에 직접 전송 — **Gutenberg 블록 형식이 아닌 classic HTML**(`<!-- wp:paragraph -->` 등 블록 주석 없음, 이미지 삽입 시에만 `<!-- wp:image -->` 블록 주석을 수동으로 끼워 넣음) |
| FAQ schema 생성 위치 | `content/blog/template.py:build_blog_jsonld()`(dead code, 미호출) |
| canonical 생성 위치 | WordPress 코어 기본 기능(`rel_canonical()`) — CalcMate 코드 아님 |
| meta title 생성 위치 | `modules/publisher.py:_wordpress_api()` — `seo.get("seo_title","")`를 WP post `title`로 저장(정상 동작) |
| meta description 생성 위치 | 동일 함수에서 `seo.get("meta_description","")`를 `excerpt`로 저장 시도하나 **호출부 키 불일치로 실질 미동작**(§A 참고) |
| sitemap 생성 위치 | CalcMate 코드에는 없음(WordPress 코어에 의존하나 현재 비활성/미제공 상태) |

---

## C. SEO 플러그인 후보 조사

### Rank Math vs Yoast SEO — 공통 사실

- 2026-05-07부로 Google이 FAQ Rich Results(검색결과 아코디언 스니펫)를 완전히 폐지했다(How-To는 2023년에 이미 폐지). 즉 FAQ schema를 붙여도 **검색결과 화면에 시각적 이득은 더 이상 없다** — 순수 구조화 데이터/AI 크롤러 참고용 가치만 남음. 이는 "FAQ Schema 최우선 확보"라는 전제의 긴급성을 낮춘다.
- **Rank Math Free**: 20종 이상 schema(Article/FAQ/HowTo/Product/Organization 등), 리다이렉션 관리, 키워드 트래킹, 이미지 SEO가 모두 무료 포함. FAQ schema는 **Rank Math 전용 FAQ 블록을 사용해야만** 자동 생성됨 — 일반 `<dl>` HTML은 자동 인식하지 않음.
- **Yoast Free**: Organization/Person, WebPage, Article, Breadcrumb schema만 자동 생성. FAQ/HowTo/Product schema는 Premium 또는 별도 애드온 필요.
- GeneratePress는 두 플러그인과 기본적으로 "깨끗하게" 호환된다고 보고되나, **GeneratePress 커스텀 블록(GP Premium/GenerateBlocks)** 사용 시 Rank Math의 Content API 연동 이슈가 보고됨 — CalcMate는 GP Premium/GenerateBlocks **미설치**이므로 이 이슈는 **해당 없음(N/A)**.
- 테마가 자체적으로 JSON-LD(Article/WebPage)를 출력하는 경우 Rank Math schema 모듈과 중복 가능성이 있다고 보고되나, 실측 결과 **GeneratePress 무료판은 JSON-LD를 전혀 출력하지 않음**(post 400에서 JSON-LD 0건 확인) — 중복 위험 낮음.

### CalcMate 기존 생성물과의 중복 여부 (핵심 확인 사항)

| 기능 | CalcMate 현재 상태 | SEO 플러그인 설치 시 |
|---|---|---|
| FAQ schema | Blog: 0건(dead code) | Rank Math FAQ 블록을 쓰지 않는 한 자동 중복 없음(현재 `<dl>` 구조는 플러그인이 자동 인식 못함) — **중복 위험 낮음**, 다만 스키마 자체가 계속 없는 상태이므로 스키마를 원하면 콘텐츠 구조를 FAQ 블록으로 바꾸거나 플러그인의 수동 스키마 빌더를 써야 함 |
| canonical | WP 코어 기본 제공 | 플러그인이 코어 canonical을 자동 override(표준 동작, 충돌 아님) |
| title | CalcMate가 `seo_title`로 저장(정상) | 플러그인이 이를 그대로 쓰거나 자체 템플릿(`%title% %sep% %sitename%`)으로 재구성 — 설정 확인 필요 |
| meta description | **CalcMate가 저장 실패 중(버그)** | 플러그인이 자체 알고리즘으로 본문에서 자동 생성하거나 수동 입력 UI 제공 — **사실상 CalcMate의 기존 버그를 보완하는 효과** |
| Article/WebPage schema | 0건 | Rank Math/Yoast 둘 다 자동 생성(Article schema) — 신규 추가이며 기존과 충돌 없음(현재 0이므로) |

**제안**: 중복 위험이 낮으므로 "어떤 기능을 플러그인에 맡기고 어떤 기능을 CalcMate가 계속 담당해야 하는가"에 대한 답은 — **title은 CalcMate가 계속 담당(이미 정상 동작), meta description/canonical/schema는 플러그인에 위임**하는 것이 합리적이다. 단, 그 전에 CalcMate의 `meta_description` 키 불일치 버그를 먼저 인지하고 있어야 한다(이번 조사에서 발견, 수정은 이번 범위 밖).

---

## D. 캐시/성능 플러그인 후보 조사

### WP Super Cache vs LiteSpeed Cache

- **LiteSpeed Cache의 핵심 캐싱 기능은 LiteSpeed 웹서버에서만 작동한다**(LiteSpeed Web Server 내장 모듈이 실제 캐싱을 수행 — 플러그인 자체는 설정 인터페이스에 가까움). **로컬 환경은 Apache/2.4.66**임을 확인했다 — Apache에서는 LiteSpeed Cache의 핵심 가치(서버 레벨 캐싱)가 발휘되지 않는다. **실제 운영 서버가 LiteSpeed인지가 이 판단의 전제**이며, 현재 미확정.
- WP Super Cache는 다양한 호스팅 환경에서 동작하지만 이미지 최적화 기능이 없음. LiteSpeed Cache(LiteSpeed 서버 기준)는 이미지 최적화/지연로딩/DB 정리/오브젝트 캐시/CDN 통합까지 포함해 기능이 더 포괄적.
- 두 플러그인 모두 GeneratePress와 알려진 호환성 문제 없음.

### 계산기 JS 영향 (원 지시서의 핵심 우려사항)

**현재 아키텍처 기준으로는 해당 없음(N/A).** §A/B에서 확인했듯 계산기 JS는 WordPress 페이지에 로드되지 않는다(완전히 별도 정적 사이트). 따라서 WordPress에 설치되는 캐시/최적화 플러그인의 JS delay/defer/combine/minify 설정은 **계산기에 물리적으로 영향을 줄 수 없다**(같은 프로세스/페이지에 존재하지 않으므로). 이 우려는 **향후 계산기를 WordPress 페이지에 iframe/script로 임베드하는 아키텍처로 전환할 경우에 한해 유효**해진다.

향후 임베드 전환 시를 대비한 확인: LiteSpeed Cache는 Page Optimization → Tuning 탭에서 **JS Excludes / JS Deferred·Delayed Excludes** 필드를 제공해 특정 스크립트를 URL/부분 문자열로 지정해 최적화 대상에서 제외할 수 있음을 확인했다 — 향후 임베드 시 계산기 JS를 이 필드로 안전하게 제외 가능.

---

## E. 보안 플러그인 후보 조사

### Wordfence

- 애플리케이션 레벨(PHP 내부에서 동작) 방화벽이라 서버 CPU/메모리를 소비한다 — TTFB(첫 바이트 응답시간)에 약 20~50ms를 추가하며, 전체 악성코드 스캔 시 공유 호스팅에서 CPU 스파이크 발생 가능.
- 무료 버전은 위협 인텔리전스 업데이트가 30일 지연되나, CVE 익스플로잇 페이로드의 97%는 차단(3% 누락분이 최근 30일 내 공개된 취약점).
- 2026년 권장 조합: **Cloudflare 무료 WAF(DNS 레벨)** + **Wordfence Free(애플리케이션 레벨)**의 2단 방어. 저사양 서버에서는 NinjaFirewall이 WordPress 초기화 전에 요청을 처리해 CPU/메모리를 절약하는 대안으로 언급됨.
- 계산기는 REST API/AJAX 호출을 하지 않으므로(§A 확인) Wordfence의 REST API/AJAX 정책이 계산기에 직접 영향을 줄 가능성은 낮음. 다만 CalcMate 발행 파이프라인 자체가 WordPress REST API를 Basic Auth로 호출하므로, Wordfence의 REST API 제한/로그인 보안 정책이 **발행 자동화(Blog Scheduler)에 영향을 줄 가능성은 있음**(예: rate limiting, IP 차단) — 설치 시 반드시 발행 파이프라인의 IP/User-Agent를 허용목록에 등록해야 함.
- 서버 방화벽(호스팅사 제공)과 기능이 일부 중복될 수 있음 — **서버 스펙(호스팅사, 자체 방화벽 제공 여부) 확정 후 재검토** 필요.

---

## F. 목차(TOC) 플러그인 후보 조사

- "Table of Contents Plus"는 오래된 플러그인으로, 2026년 기준으로는 **SimpleTOC**, **Table of Contents (TOC) Block**, **GutenTOC** 같은 경량 Gutenberg 네이티브 블록 방식이 더 권장됨(일부는 프론트엔드 JS/CSS 0바이트, GeneratePress/Rank Math 호환성 명시).
- **단, CalcMate Blog 발행은 Gutenberg 블록이 아닌 순수 HTML을 REST API로 직접 전송하는 방식**(§B 확인)이므로, Gutenberg 블록 기반 TOC 플러그인은 **에디터에서 블록으로 삽입하는 방식 자체가 자동 발행 파이프라인과 맞지 않는다** — 자동화된 발행 흐름에 통합하려면 별도 연동 작업이 필요하다.
- 실제 필요성도 낮다: Golden10 콘텐츠는 H2 4~5개 수준의 짧은 글로, 목차의 탐색 편익이 크지 않다.

## G. 백업 플러그인 후보 조사

- **UpdraftPlus 무료판**: DB + `wp-content` 백업/복원 제공. `wp-config.php`/`.htaccess`는 무료판에 미포함, 저장 위치도 1곳으로 제한.
- 서버 이전이 예정되어 있으므로(이 프로젝트의 명시된 다음 단계), **운영용 정기 백업**과 **이전용 1회성 백업**을 구분해서 평가해야 한다는 원 지시서의 지적은 타당하다 — 이전 시에는 무료판이 놓치는 `wp-config.php`/`.htaccess`를 호스팅사의 자체 마이그레이션 도구나 수동 백업으로 별도 보완해야 한다.
- 매니지드 호스팅사(Kinsta, WP Engine 등)가 제공하는 서버 레벨 백업은 WordPress와 완전히 독립적으로 동작 — **서버 계약 시 호스팅사 자체 백업 제공 여부를 먼저 확인**하는 것이 우선이다.

---

## H. 불필요 플러그인(원 지시서 §7 그대로 확인)

| 항목 | 확인 결과 |
|---|---|
| Page Builder(Elementor/Divi/WPBakery) | GeneratePress + 현재 순수 HTML 발행 구조로 충분함을 확인(§B). Golden10 렌더링에 문제 없음(기존 진단들에서 반복 확인됨). 추가 렌더링 계층 불필요 — **설치 근거 없음** |
| 광고 플러그인 | AdSense 운영 전략 미확정 — 보류 |
| 소셜 공유 | 우선순위 낮음 |
| 댓글 강화 | 우선순위 낮음(실측: 최신 댓글 위젯이 이미 존재하나 댓글 0건 상태) |
| 이미지 최적화 | Golden10에는 **이미지 자체가 0개**(Blog Line 설계상 이미지 미생성, 실측 재확인) — 최적화할 대상이 현재 없음. 향후 이미지가 도입되면 기존 `image_pipeline`(리사이즈/압축)과의 중복 여부를 그때 재조사해야 함 |

---

## 9. 충돌 위험 전수 조사

| 조합 | 위험 | 근거 |
|---|---|---|
| SEO Plugin ↔ CalcMate FAQ schema | **낮음** | 현재 0건 상태, `<dl>` 자동 인식 안 됨(§C) |
| SEO Plugin ↔ CalcMate canonical | **낮음(정상 override)** | WP 코어 canonical을 표준적으로 대체하는 동작, 충돌 아님 |
| SEO Plugin ↔ CalcMate sitemap | **낮음** | CalcMate는 sitemap을 생성하지 않음(§A) — 플러그인이 신규로 제공하는 형태이며 충돌 대상 자체가 없음. 단, 코어 sitemap이 왜 404인지는 별도 확인 필요(§A 미확인 항목) |
| SEO Plugin ↔ CalcMate meta 정보 | **낮음(오히려 버그 보완)** | title은 유지, description은 CalcMate가 현재 저장 실패 중이므로 플러그인이 대체 |
| SEO Plugin ↔ Article schema 중복 | **낮음** | GeneratePress가 JSON-LD를 생성하지 않음을 실측 확인 |
| Cache Plugin ↔ Calculator | **해당 없음(N/A, 현재 아키텍처 기준)** | 계산기가 WordPress에 로드되지 않음(§D) — 향후 임베드 전환 시 재평가 필요 |
| Cache Plugin ↔ GeneratePress | **낮음** | 알려진 호환성 문제 보고 없음 |
| Security Plugin ↔ Calculator API | **해당 없음(N/A)** | 계산기가 API 호출을 하지 않음(§A) |
| Security Plugin ↔ CalcMate 발행 파이프라인(REST API) | **중간** | Wordfence의 REST API 제한/로그인 정책이 Basic Auth 기반 자동 발행을 차단할 가능성 — 설치 시 허용목록 등록 필요 |
| Plugin ↔ GeneratePress 커스텀 블록 | **해당 없음(N/A)** | GP Premium/GenerateBlocks 미설치 |

---

## 10. Golden10 보호 검증

이번 조사는 순수 읽기 전용으로 수행했다. Golden10 구조(계산기 페이지 비연결, Blog HTML 구조, FAQ, 이미지 0개, 내부 링크, 모바일 구조)를 §A/B에서 기준점으로 사용했으며, 수정은 전혀 하지 않았다.

```
Golden10 post 수: 10 → 10 (무변경)
Golden10 content(rendered) hash: 10/10 전부 작업 전 스냅샷과 동일
WordPress 플러그인: 0개 → 0개 활성(무변경, Akismet 비활성 상태 그대로)
WordPress 설정: 무변경
```

**후보별 "설치 시 Golden10에서 무엇이 깨질 수 있는가"**:
- **Rank Math/Yoast**: 낮음. 자동 schema가 새로 추가될 뿐 기존 HTML을 변형하지 않음(둘 다 `wp_head` 삽입 방식이며 `post_content` 자체를 수정하지 않는 표준 동작). Title 표시 형식이 플러그인 기본 템플릿(`%title% | %sitename%` 등)으로 바뀌어 브라우저 탭 제목이 달라질 수 있음 — 시각적 변화이지 콘텐츠 손상 아님.
- **WP Super Cache/LiteSpeed Cache**: 낮음. 페이지 캐시는 렌더링 결과를 저장할 뿐 원본을 변경하지 않음. 단, HTML 압축(minify) 옵션을 켜면 Golden10 본문 공백/줄바꿈이 압축되어 원본 hash 비교 기준이 달라질 수 있음(콘텐츠 손상은 아니나 겉보기 diff 발생 — 정규화 검증 시 주의).
- **Wordfence**: 낮음(콘텐츠 자체에는 영향 없음). 단, 브루트포스 방지 설정이 과도하면 관리자/API 접근이 차단되어 **향후 Golden10 재발행/수정 작업이 막힐 수 있음**.
- **TOC 플러그인**: 낮음. Gutenberg 블록 기반이라 현재 순수 HTML 콘텐츠에는 자동 삽입되지 않을 가능성이 높음(오히려 "설치해도 효과가 없을 위험"이 더 큼, §F).
- **UpdraftPlus**: 없음. 콘텐츠에 영향을 주지 않는 백업 전용 플러그인.

---

## B-1. 플러그인 후보 비교표

| 영역 | 후보 | 필요성 | GeneratePress | Calculator | Blog | 충돌 위험 | 최종 의견 |
|---|---|---|---|---|---|---|---|
| SEO | Rank Math | 중(운영 전 단계, 필수는 아님) | 호환(커스텀 블록 미사용) | 영향 없음(N/A, WP 밖) | meta desc 버그 보완 + schema 신규 추가 | 낮음 | 무료 기능이 Yoast보다 풍부 — 후보 1순위 |
| SEO | Yoast | 낮음(Rank Math 대비 무료 기능 열위) | 호환 | 영향 없음(N/A) | 동일 목적, FAQ/HowTo는 Premium 필요 | 낮음 | Rank Math 대비 우선순위 낮음 |
| Cache | WP Super Cache | 낮음(서버 미확정) | 호환 | 영향 없음(N/A) | 페이지 캐시만, 이미지 최적화 없음 | 낮음 | 서버가 LiteSpeed 아닐 경우의 대안 |
| Cache | LiteSpeed Cache | 서버 의존적(현재 로컬은 Apache) | 호환 | 영향 없음(N/A, 향후 임베드 시 재평가) | 핵심 기능이 LiteSpeed 서버 필요 | 낮음(서버 확정 전 판단 보류) | **서버 스펙 확인 후 결정** |
| Security | Wordfence | 낮음(현재 트래픽/공격 노출 낮은 단계) | 호환 | 영향 없음(N/A, API 미호출) | REST API 정책이 발행 자동화에 영향 가능 | 중(발행 파이프라인 허용목록 필요) | 서버 방화벽/Cloudflare WAF와 역할 분담 후 결정 |
| TOC | SimpleTOC 등 경량 후보 | 낮음(H2 4~5개 수준, 실효성 낮음) | 호환 | N/A | Gutenberg 블록 방식 — 현재 순수 HTML 발행과 미스매치 | 낮음(적용 안 될 위험) | 필요성 자체 재검토 권고 |
| Backup | UpdraftPlus | 중(서버 이전 예정과 연관) | 호환 | N/A | 콘텐츠 영향 없음 | 없음 | 무료판은 wp-config/.htaccess 미포함 — 이전 시 호스팅사 도구 병행 필요 |

---

## 11. 최종 분류 (조사 결과 기반 권고 — 설치는 다음 단계에서 사용자가 최종 확정)

### MUST HAVE
없음. 현재 CalcMate는 Golden10 10건 수준의 운영 전(pre-launch) 단계이며, 위 조사 결과 "지금 당장 없으면 안 되는" 플러그인은 확인되지 않았다.

### RECOMMENDED
- **Rank Math**(무료) — meta description 버그를 실질적으로 보완하고 무료 스키마 기능이 풍부함. 단, CalcMate 자체의 `meta_description`/`seo_description` 키 불일치 버그 인지가 선행되어야 함(수정은 별도 작업).
- **UpdraftPlus**(무료) — 서버 이전 예정과 직접 관련. 단, `wp-config.php`/`.htaccess`는 별도 백업 필요.

### DEFER (서버 스펙/운영 단계 확정 후 재판단)
- **LiteSpeed Cache** — 실서버가 LiteSpeed인지 확정 전까지 판단 보류.
- **WP Super Cache** — LiteSpeed Cache 판단과 연동해서 결정(LiteSpeed가 아니면 대안으로 고려).
- **Wordfence** — 서버 자체 방화벽/Cloudflare WAF 제공 여부 확인 후 역할 분담 결정.
- **TOC 플러그인** — Gutenberg 블록 방식과 현재 발행 파이프라인(순수 HTML) 간 통합 방법이 정해지기 전까지 보류. 콘텐츠가 더 길어지는 시점에 재평가.

### DO NOT INSTALL
- Page Builder(Elementor/Divi/WPBakery) — 현재 구조로 충분, 불필요한 렌더링 계층.
- 광고 플러그인 — 전략 미확정.
- 소셜 공유 플러그인 — 우선순위 낮음.
- 댓글 강화 플러그인 — 우선순위 낮음.
- 이미지 최적화 플러그인 — Golden10에 이미지 자체가 없어 대상 없음.

---

## 최종 원칙 이행 확인

```
플러그인 설치            0건
플러그인 활성화          0건
테마/콘텐츠/계산기 코드 수정  0건
Golden10 수정            0건
Scheduler 수정           0건
WordPress 설정 변경      0건
캐시 설정 변경           0건
SEO 설정 변경            0건
테스트용 임시 설치        0건
```

이번 단계: **조사만 완료 / 설치 0건 / 수정 0건**. 최종 플러그인 선정은 다음 단계에서 진행한다.
