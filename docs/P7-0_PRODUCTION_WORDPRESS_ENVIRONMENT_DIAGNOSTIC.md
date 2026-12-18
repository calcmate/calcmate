# P7-0 — Production WordPress Environment Diagnostic

**조사 대상:** `https://blog.genon.app/`
**조사 시각:** 2026-08-23 (KST)
**성격:** DIAGNOSTIC ONLY / READ-ONLY — 비인증(관리자 권한 없음) 상태로 공개 접근 가능한 정보만 조사. 테마/플러그인 설치·활성화, 설정 변경, 콘텐츠 생성/수정/삭제 전부 0건.

---

## 1. 조사 대상

`https://blog.genon.app/` — CalcMate를 이전할 예정인 실제(production) 서버. 이번 조사는 관리자 권한이 없는 현재 계정 기준으로, 공개 REST API와 프론트엔드 HTML만으로 확인했다.

## 2. 조사 시각

2026-08-23, 비인증 HTTP GET 요청만 사용(Basic Auth/인증 헤더 전혀 사용하지 않음).

## 3. 사이트 접근 결과

| 항목 | 결과 |
|---|---|
| `http://blog.genon.app/` | 200, HTTPS로 자동 redirect됨 |
| `https://blog.genon.app/` | 200 |
| 최종 URL | `https://blog.genon.app/` |
| HTTPS 인증서 | 정상(요청이 인증서 오류 없이 성공 — 유효한 인증서로 판단) |
| www 사용 여부 | `www.blog.genon.app`은 DNS 자체가 존재하지 않음(`NameResolutionError`) — **non-www만 사용** |
| 응답 인코딩 | gzip 압축 적용 |
| 보안 헤더 | `X-Content-Type-Options: nosniff`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy`, `Strict-Transport-Security: max-age=63072000; includeSubDomains`(HSTS 2년) — 상당히 잘 구성된 보안 헤더 세트 |
| Server 헤더 | `genon`(커스텀 값 — 실제 웹서버 소프트웨어명이 의도적으로 은폐됨) |
| X-Powered-By | 없음(PHP 버전 노출 안 함 — 의도적 은폐로 추정) |

## 4. WordPress 환경

| 항목 | 값 |
|---|---|
| 사이트 이름(`/wp-json/` `name`) | **AssetNavi** — CalcMate/SalaryMate와 무관한 이름. 도메인이 이전에 다른 용도로 쓰였거나 초기 설치 시 기본값 그대로로 추정 |
| description | 비어있음 |
| url / home | `https://blog.genon.app` (동일) |
| gmt_offset | 9(한국 시간대) |
| WordPress 버전 | **확인 불가** — 홈페이지 소스에 `<meta name="generator">` 태그 없음(의도적 제거로 추정), 정적 리소스 `?ver=` 쿼리스트링도 표준 버전 형식이 아님 |
| REST API 네임스페이스 | `oembed/1.0`, **`two-factor/1.0`**, `wp/v2`, `wp-site-health/v1`, `wp-block-editor/v1`, `wp-abilities/v1` |
| Multisite 여부 | 판단 근거 부족(관련 엔드포인트/헤더 없음) — **PENDING** |
| permalink 구조 | Pretty permalink(`/hello-world/` 형태 확인) |
| 공개 여부 | 공개(REST API 다수 엔드포인트 200 응답, robots.txt에 noindex 지시 없음) |

**주목할 발견**: `two-factor/1.0` 네임스페이스가 존재한다 — 이는 WordPress 코어 기본이 아닌 **Two-Factor 인증 관련 플러그인(또는 코어 기능)이 이미 설치/활성화되어 있음**을 의미한다. 관리자 로그인에 2단계 인증이 걸려 있을 가능성이 있다는 뜻이므로, 향후 로그인 시 참고해야 한다.

## 5. 활성 테마

| 항목 | 값 |
|---|---|
| 활성 테마 | **Twenty Twenty-Five**(WordPress 코어 기본 번들 테마, 슬러그 `twentytwentyfive`) — 홈페이지 HTML의 `wp-content/themes/twentytwentyfive/` 경로로 확인 |
| GeneratePress 사용 여부 | **아니오. GeneratePress가 활성화되어 있지 않다.** 로컬(salarymate.test)과 달리 이 프로덕션 사이트는 WordPress 신규 설치 시 기본 제공되는 테마를 그대로 쓰고 있다 |
| Child Theme | 감지되지 않음(경로상 `twentytwentyfive` 단일 테마) |
| Parent Theme | Twenty Twenty-Five 자체가 최상위(FSE/블록 테마), H1 클래스가 `wp-block-post-title`로 확인되어 **완전한 블록 테마(Full Site Editing)** 기반임을 확인 |
| GeneratePress 설치 여부(비활성 상태로 존재하는지) | **확인 불가**(테마 목록 REST `/wp/v2/themes`가 401 — 관리자 인증 필요) — **SERVER/ADMIN ACCESS REQUIRED** |

## 6. 설치/활성 플러그인

| Plugin | Version | Active | Purpose | 확인 방법 |
|---|---|---|---|---|
| (Two-Factor 관련) | 확인 불가 | 활성 추정 | 로그인 2단계 인증 | REST 네임스페이스 `two-factor/1.0` 존재로 간접 확인 |
| Rank Math | - | **설치 안 됨(추정)** | - | 홈/게시물 HTML에 Rank Math 특유의 schema/og 태그 0건, sitemap이 코어 기본 형식(`/wp-sitemap.xml`, `wp-sitemap-index.xsl` 스타일시트)이라 Rank Math sitemap(`sitemap_index.xml` 형식)과 다름 |
| Yoast / All in One SEO | - | **설치 안 됨(추정)** | - | 동일 근거(OG/schema/전용 sitemap 형식 0건) |
| LiteSpeed Cache | - | **확인 불가** | - | Server 헤더가 은폐되어 LiteSpeed 서버 여부조차 불명 |
| WP Super Cache | - | 확인 불가 | - | 캐시 관련 HTML 주석/헤더 없음(단, 없다고 단정할 근거도 부족) |
| Wordfence | - | **설치 안 됨(추정)** | - | Wordfence 특유의 응답 헤더/차단 페이지 없음, REST 네임스페이스에도 없음 |
| UpdraftPlus | - | 확인 불가 | - | 관련 흔적 없음(플러그인 목록 REST 401이라 확정 못함) |
| Elementor | - | **설치 안 됨(추정)** | - | Elementor 특유의 `elementor-` CSS 클래스/`wp-content/plugins/elementor` 경로 0건, 활성 테마가 FSE 블록 테마라 Page Builder와 병행 사용 가능성도 낮음 |
| 전체 플러그인 목록 | - | - | - | `/wp-json/wp/v2/plugins` → **401(인증 필요)** — **SERVER/ADMIN ACCESS REQUIRED** |

플러그인 활성화/비활성화는 시도하지 않았다(조회만 시도, 401로 차단됨 — 그대로 기록).

## 7. SEO 상태

### 홈페이지(`/`)
| 항목 | 값 |
|---|---|
| `<title>` | `AssetNavi`(사이트 제목 그대로, SEO 최적화 없음) |
| meta description | 없음 |
| meta robots | 없음(noindex 아님 — §8 참고) |
| canonical | 없음(홈/아카이브 페이지에는 WordPress 코어가 원래 canonical을 출력하지 않는 표준 동작 — 비정상 아님, §9 개별 글에서 재확인) |
| Open Graph | 0건 |
| Twitter Card | 0건 |
| JSON-LD(schema) | 0건 |
| favicon | 없음(기본 테마 그대로) |

### 개별 게시물(`/hello-world/`, 재확인)
| 항목 | 값 |
|---|---|
| `<title>` | `Hello world! – AssetNavi` |
| canonical | **존재** — `<link rel="canonical" href="https://blog.genon.app/hello-world/" />`(WordPress 코어 표준 self-referencing canonical, permalink와 완전히 동일) |
| meta robots | 없음 |

## 8. Canonical

개별 글/페이지에서는 WordPress 코어 표준 canonical이 정상 출력되고 있다(§7). 홈페이지에 canonical이 없는 것은 WordPress 코어의 표준 동작(`rel_canonical()`은 단일 글/페이지 뷰에서만 출력)이며 이상 현상이 아니다. **SEO 플러그인이 canonical에 관여하는 흔적은 없다** — salarymate.test에서 겪었던 "Rank Math+noindex로 인한 canonical 소실" 문제는 이 사이트에는 해당하지 않는다(SEO 플러그인 자체가 없으므로).

## 9. Robots

```
User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

Sitemap: https://blog.genon.app/wp-sitemap.xml
```
표준 WordPress 코어 기본 `robots.txt`(SEO 플러그인이 커스터마이징한 흔적 없음). **noindex 관련 전역 지시 없음** — 사이트가 검색엔진에 노출을 차단하는 상태가 아님(salarymate.test와 다른 상태).

## 10. Sitemap

| URL | 상태 |
|---|---|
| `/wp-sitemap.xml` | 200, `application/xml` — WordPress 코어 5.5+ 기본 내장 sitemap 기능(스타일시트 `wp-sitemap-index.xsl`로 코어 산출물임을 확인) |
| `/sitemap.xml` | 200 → 내부적으로 `/wp-sitemap.xml`로 리다이렉트 |
| `/sitemap_index.xml`(Rank Math 특유 경로) | 404 — Rank Math 미설치와 일치 |

sitemap 인덱스 내부에 `wp-sitemap-posts-post-1.xml`, `wp-sitemap-posts-page-1.xml`, `wp-sitemap-taxonomies-category-1.xml`, **`wp-sitemap-users-1.xml`** 포함. 마지막 사용자 sitemap을 열람한 결과 `https://blog.genon.app/author/geminia/` 저자 아카이브 URL 1건이 노출된다 — 이는 WordPress 코어의 표준 기본 동작(글쓴이 아카이브를 sitemap에 포함)이며, 로그인 계정명(추정)이 URL을 통해 외부에 공개돼 있다는 사실만 기록한다(문제 여부 판단은 이번 범위 밖).

## 11. REST API

| Endpoint | 상태 | 비고 |
|---|---|---|
| `/wp-json/` | 200 | 공개 |
| `/wp-json/wp/v2/types` | 200 | 공개, 표준 post/page 타입만 |
| `/wp-json/wp/v2/posts` | 200 | 공개, 1건("Hello world!") |
| `/wp-json/wp/v2/pages` | 200 | 공개, 1건("Sample Page") |
| `/wp-json/wp/v2/categories` | 200 | 공개, 1건("Uncategorized") |
| `/wp-json/wp/v2/tags` | 200 | 공개, 0건 |
| `/wp-json/wp/v2/media` | 200 | 공개(응답은 빈 배열로 추정, 미디어 없음) |
| `/wp-json/wp/v2/comments` | 200 | 공개 |
| `/wp-json/wp/v2/search` | 200 | 공개 |
| `/wp-json/wp/v2/users` | **404** | 비공개(사용자 목록이 REST로 노출되지 않도록 차단되어 있음 — 양호한 설정) |
| `/wp-json/wp/v2/themes` | **401** | 인증 필요 — SERVER/ADMIN ACCESS REQUIRED |
| `/wp-json/wp/v2/plugins` | **401** | 인증 필요 — SERVER/ADMIN ACCESS REQUIRED |

사용자 개인정보는 수집하지 않았고(users 엔드포인트가 404라 접근 자체가 불가), 어떤 데이터도 수정하지 않았다(GET 요청만 사용).

## 12. 콘텐츠 구조

현재 이 사이트에는 **CalcMate/Golden10 콘텐츠가 전혀 이전되어 있지 않다.** 확인된 콘텐츠는 WordPress 신규 설치 시 기본 제공되는 샘플 데이터뿐이다:

| 항목 | 값 |
|---|---|
| 게시물 | "Hello world!"(id=1, slug=`hello-world`, post type=`post`, status=publish) — 기본 샘플 게시물 |
| 페이지 | "Sample Page"(id=2, slug=`sample-page`, post type=`page`, status=publish) — 기본 샘플 페이지, content 길이 1305자 |
| 카테고리 | "Uncategorized" 1개뿐 |
| 태그 | 0개 |
| excerpt | 기본 문구("Welcome to WordPress. This is your first post...") |
| featured image | 없음(미디어 0건) |
| schema/canonical | §7-8 참고 |
| H1/H2 구조 | "Hello world!" 게시물의 H1만 확인(`wp-block-post-title` 클래스 — Gutenberg 블록 테마 표준 마크업), 본문 자체가 짧아 H2 등 세부 구조 분석은 의미 없음 |
| 모바일 overflow 가능성 | 판단 불가(실제 CalcMate 콘텐츠가 없어 계산식/코드박스 등 overflow 유발 요소 자체가 없음) |

## 13. 서버 확인 불가 항목(SERVER ACCESS REQUIRED)

관리자/서버 권한 없이는 다음을 확인할 수 없다. 추측하지 않고 전부 미확인으로 남긴다.

```
웹서버 종류(Apache/Nginx/LiteSpeed)   SERVER ACCESS REQUIRED (Server 헤더가 "genon"으로 커스텀 은폐됨)
PHP 버전                             SERVER ACCESS REQUIRED (X-Powered-By 헤더 제거됨)
PHP Zip/ZipArchive 활성화 여부         SERVER ACCESS REQUIRED
PHP memory_limit                     SERVER ACCESS REQUIRED
max_execution_time                   SERVER ACCESS REQUIRED
upload_max_filesize                  SERVER ACCESS REQUIRED
post_max_size                        SERVER ACCESS REQUIRED
DB 종류/버전(MySQL/MariaDB)           SERVER ACCESS REQUIRED
서버 캐시(오브젝트 캐시 등)            SERVER ACCESS REQUIRED
CDN 사용 여부                         SERVER ACCESS REQUIRED(Cloudflare 등 특유 헤더(cf-ray 등) 없음 — CDN 미사용 가능성이 있으나 확정 불가)
방화벽(WAF)                          SERVER ACCESS REQUIRED
PHP-FPM 설정                         SERVER ACCESS REQUIRED
WordPress 버전                        SERVER ACCESS REQUIRED(generator 메타 제거됨, REST에도 버전 필드 없음)
Multisite 여부                       SERVER ACCESS REQUIRED(간접 근거 부족)
GeneratePress/Rank Math/UpdraftPlus 설치 여부(비활성 포함 전체 목록)  SERVER ACCESS REQUIRED(`/wp/v2/themes`, `/wp/v2/plugins` 401)
```

## 14. CalcMate 요구사항 비교

### 필수 후보

| 항목 | 상태 |
|---|---|
| WordPress 정상 설치 | **PASS**(REST API 정상 응답, 신규 설치 상태로 정상 작동 확인) |
| HTTPS | **PASS**(인증서 정상, HTTP→HTTPS 자동 redirect) |
| PHP 호환 버전 | PENDING |
| MySQL/MariaDB | PENDING |
| GeneratePress 사용 가능 | PENDING(현재 미설치 확인, 설치 가능 여부 자체는 서버 권한 필요) |
| Rank Math 사용 가능 | PENDING(현재 미설치 확인, 설치 가능 여부는 서버 권한 필요) |
| REST API | **PASS**(핵심 엔드포인트 공개, 발행 파이프라인이 필요로 하는 `/wp/v2/posts` 등 정상 작동 확인) |
| PHP Zip/ZipArchive | PENDING |
| 충분한 memory_limit | PENDING |

### 조건부

| 항목 | 상태 |
|---|---|
| LiteSpeed → LiteSpeed Cache 검토 | PENDING(웹서버 종류 자체 미확인) |
| Apache/Nginx → 다른 캐시 방식 검토 | PENDING |
| 서버 방화벽 → Wordfence 필요성 검토 | PENDING(단, Two-Factor 인증은 이미 있는 것으로 추정됨) |
| CDN 사용 여부 | PENDING |

## 15. 지인에게 요청할 서버 정보

```
1. PHP 버전
2. ZipArchive(PHP zip 확장) 활성화 여부
3. PHP memory_limit
4. max_execution_time
5. upload_max_filesize
6. post_max_size
7. 웹서버 종류(Apache / Nginx / LiteSpeed)
8. DB 종류 및 버전(MySQL / MariaDB)
9. 서버 자체 캐시 또는 CDN 사용 여부(예: Cloudflare)
10. SSL 인증서 관리 방식(Let's Encrypt 자동갱신 여부 등)
11. (참고) 관리자 로그인에 2단계 인증(Two-Factor)이 걸려 있는 것으로 보이는데, 로그인 시 필요한 인증 방법 안내 요청
```

## 16. 최종 판정

| 항목 | 확인 결과 | 상태 |
|---|---|---|
| HTTPS | 정상, HTTP→HTTPS redirect 확인 | PASS |
| WordPress | REST API 정상 작동, 신규 설치 상태 | PASS |
| Multisite | 근거 부족 | PENDING |
| Active Theme | Twenty Twenty-Five(코어 기본 테마) | 확인됨(GeneratePress 아님) |
| GeneratePress 가능 여부 | 현재 미설치, 설치 가능성은 서버 권한 필요 | PENDING |
| SEO Plugin | 미설치로 추정(Rank Math/Yoast/AIOSEO 흔적 0건) | 확인됨(추정) |
| Cache | 흔적 없음, 서버 헤더 은폐로 확정 불가 | PENDING |
| Security | Two-Factor 인증 흔적 있음, Wordfence 흔적 없음 | 부분 확인 |
| REST API | 핵심 엔드포인트 공개, users/themes/plugins만 인증 필요 | PASS |
| Canonical | 개별 글에서 WordPress 코어 표준 canonical 정상 출력 | PASS |
| Robots | 표준 코어 기본값, noindex 없음 | PASS |
| Sitemap | WordPress 코어 기본 sitemap 정상 작동(`/wp-sitemap.xml`) | PASS |
| PHP | 확인 불가 | PENDING |
| ZipArchive | 확인 불가 | PENDING |
| Memory | 확인 불가 | PENDING |
| Execution Time | 확인 불가 | PENDING |
| Upload Size | 확인 불가 | PENDING |
| Web Server | 확인 불가(헤더 은폐) | PENDING |
| DB | 확인 불가 | PENDING |

---

## FINAL VERDICT: **PENDING**

현재 계정 권한으로 확인 가능한 범위(사이트 접근성, WordPress 기본 동작, 테마, SEO 상태, robots/sitemap, 공개 REST API, 콘텐츠 구조)는 전부 조사를 완료했다(PASS 항목들). 그러나 **서버/관리자 권한이 필요한 핵심 항목(PHP 버전, 웹서버 종류, DB, memory_limit 등 §13)이 다수 남아있어** 최종 판정은 PASS가 아니라 **PENDING**으로 마무리한다. §15의 요청 목록을 서버 관리자(지인)에게 전달해 확인받는 것이 다음 단계다.
