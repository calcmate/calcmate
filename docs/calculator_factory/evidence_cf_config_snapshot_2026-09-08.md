> 사본: 사용자가 2026-12-14에 제공한 원본(`logs/cloudflare_baseline/` 원본은 저장소에 없음). 계정 이메일 표기만 가렸고 나머지는 원문 그대로다.

# CalcMate Cloudflare Configuration Snapshot Report

## 1. Snapshot Information

- Date: 2026-09-08
- Zone: calcmate.kr
- Purpose: Production Cloudflare 설정(Zone/DNS/Workers/Routes/Rules/SSL/Security/Pages) 현재 상태를 READ-ONLY로 문서화하고 실제 Dashboard 화면과 대조하여 스냅샷으로 보존.
- 수행 방식: Cloudflare Dashboard 라이브 네비게이션(브라우저 자동화) + `wrangler`(read-only 조회 명령) + `curl`(Production URL 기능 검증). Cloudflare 설정/코드/Route/DNS/Git 변경 없음.

## 2. Git Protection Baseline

작업 전:
```
HEAD:      301c80120918fd7028bd523b71a1251abcf04524
origin/master: 301c80120918fd7028bd523b71a1251abcf04524
staged:    0
modified:  52
untracked: 180
deleted:   91
```
작업 후: 위와 완전히 동일 (신규 로그/README 파일 생성으로 인한 untracked 증가는 STEP 16 원칙에 따라 정상 — `logs/cloudflare_baseline/`는 이미 통째로 미추적 디렉터리였으므로 `git status --short`의 `??` 카운트 자체에는 영향 없음). 기존 소스 파일의 modified/deleted/staged 상태 변경 없음.

## 3. Zone Overview

- Domain: **calcmate.kr**
- Plan: **Free**
- DNS Setup: **Full**
- Workers routes 위젯에 표시된 라우트(요약): calcmate-blog-test-proxy, calcmate-blog-redirect-test, calcmate-blog-htmlrewriter-test (전체 목록은 §7 참조)

Zone Status/Nameservers/DNSSEC는 이 계정의 Overview 화면에 별도 카드로 노출되지 않았다(현재 Cloudflare UI는 Full DNS setup인 경우 Nameservers/DNSSEC 상세를 DNS > Settings 하위 화면에 배치하며, 이번 STEP에서는 Overview에 표시된 "DNS Setup: Full" 값만 확인했다). Account 이메일 표기는 사본에서 가림.

## 4. DNS

`calcmate.kr` DNS Records — **2개 레코드만 존재** (Showing 1-2 of 2, 200개 중 2개 사용):

| Name | Type | Content | Proxy status | TTL |
|---|---|---|---|---|
| calcmate.kr | CNAME | calcmate.pages.dev | Proxied | Auto |
| www.calcmate.kr | CNAME | calcmate.github.io | DNS only | Auto |

주어진 기준과 정확히 일치. **blog 관련 DNS 레코드 없음** (확인됨 — blog는 전적으로 Worker Route로만 처리됨). A/AAAA/MX/TXT/NS 레코드 없음(Recommendations 패널에 "MX 레코드 없음" 안내가 있으나 이는 기존부터 알려진 상태로 이번 STEP에서 변경하지 않음).

## 5. Workers

Workers & Pages 목록 — **Showing 1-5 of 5**:

| Name | 유형 | Route/Domain | 최근 배포 | 비고 |
|---|---|---|---|---|
| calcmate-blog-redirect-test | Worker | calcmate.kr/blog-redirect-test/* + 1 other route | 35m ago | **Production**, 188 requests |
| calcmate-blog-htmlrewriter-test | Worker | calcmate.kr/blog-htmlrewriter-test/* + 1 other route | 1h ago | 격리 테스트 Worker, 44 requests |
| calcmate | Pages | calcmate.pages.dev + 1 other domain | 4d ago | GitHub calcmate/calcmate |
| calcmate-blog-test-proxy | Worker | calcmate.kr/blog-test/* + 1 other route | 4d ago | 26 requests |
| miniapp-proxy | Worker | miniapp-proxy.geminia76.workers.dev (커스텀 Route 없음) | 2mo ago | 별도 프로젝트용, 이번 STEP 대상 아님 |

Account ID: `c32bf0b37fa1ecc64662f92f468f3933`, Subdomain: `geminia76.workers.dev` — 지시서 기준과 일치.

## 6. Production Worker

- Worker: **calcmate-blog-redirect-test**
- Active Version (Dashboard "35m ago" 최근 배포 + `wrangler deployments status`로 교차 확인): **`b2e9c012-b176-4ef0-b64b-2878ccd47422` (100%)**
- 지시서에 명시된 기준 버전과 정확히 일치.

## 7. Routes

Cloudflare Workers Routes(zone: calcmate.kr) — **Showing 1-4 of 4**:

| Route | Worker |
|---|---|
| calcmate.kr/blog-test/* | calcmate-blog-test-proxy |
| calcmate.kr/blog-redirect-test/* | calcmate-blog-redirect-test |
| **calcmate.kr/blog/*** | **calcmate-blog-redirect-test** |
| calcmate.kr/blog-htmlrewriter-test/* | calcmate-blog-htmlrewriter-test |

`calcmate-blog-redirect-test`는 2개 Route(`/blog/*`, `/blog-redirect-test/*`)에 연결되어 있음 — 이전 STEP들에서 이미 기록된 대로(cutover 시 prefix 변경으로 `/blog-redirect-test/*`는 비활성 상태이나 Route 자체는 삭제되지 않고 남아있음), 예상과 정확히 일치. 지시서가 요구한 "Production Route(`/blog/*`)가 정확히 `calcmate-blog-redirect-test`로 연결되어 있는지" — **확인됨, PASS**.

## 8. Deployments

```
$ wrangler deployments status --name calcmate-blog-redirect-test
Version(s): (100%) b2e9c012-b176-4ef0-b64b-2878ccd47422
```
지시서 기준과 일치. Deploy를 실행하지 않았음(READ-ONLY 조회만 수행).

## 9. Redirect Rules

Cloudflare Dashboard(Rules > Overview)는 최신 UI 개편으로 Redirect/Transform/Origin/Cache/Response-Header/Compression Rule이 개별 좌측 메뉴 없이 "Rules > Overview" 하나의 템플릿 카탈로그로 통합되어 있으며, "Create rule" 드롭다운을 통해서만 카테고리별(Redirect Rule / URL Rewrite Rule / Request Header Transform Rule / Configuration Rule / Origin Rule / Cache Rule / Cache Response Rule / Response Header Transform Rule / Compression Rule) 생성 화면으로 진입하는 구조임을 실제 화면에서 확인했다. `/rules/redirect-rules`(목록 전용 URL)로 직접 접근을 시도했으나 빈 화면만 렌더링되어(이 zone에 해당 UI 버전의 별도 "목록" 라우트가 없는 것으로 보임) 개수를 직접 확인하지 못했다.

**결론: 개수를 화면상 숫자로 직접 확인하지 못함(UI 구조상 제약).** 다만 (a) 같은 Rules 제품군인 Page Rules는 화면에서 "0 out of 3 available Page Rules" + "No data"로 명확히 확인됨(§13), (b) Security > Custom rules도 "0/5 rules, No Custom rules created"로 확인됨(§16), (c) 이 프로젝트의 blog 프록시/리다이렉트 로직은 처음부터 전적으로 Worker 코드(HTMLRewriter + Location rewrite)로만 구현되어 왔고 Cloudflare Rules 제품을 사용한 이력이 이전 어떤 STEP 로그에도 없다 — 이상의 정황 증거로 미루어 Redirect Rules도 0건일 개연성이 매우 높으나, **화면상 숫자를 직접 확인하지 못했으므로 단정하지 않는다.**

## 10. Transform Rules

§9와 동일한 UI 제약으로 목록 화면에 직접 도달하지 못함. blog.genon.app 관련 rule 존재 여부는 Worker 자체의 HTMLRewriter 로직으로 처리되고 있으며 Transform Rule을 사용한 기록이 없어, 존재하지 않을 개연성이 높으나 화면상 직접 확인은 못함.

## 11. Origin Rules

§9와 동일. 화면상 직접 확인 못함.

## 12. Cache Rules

§9와 동일. 화면상 직접 확인 못함. (참고: Rules 템플릿 카탈로그에는 "Cache everything", "Bypass cache for everything" 등 템플릿만 존재를 확인, 실제 생성된 규칙 목록에는 도달 못함.)

## 13. Page Rules

**화면에서 명확히 확인됨: "You have used 0 out of 3 available Page Rules." + 테이블 "No data".** blog 관련 rule 없음, blog.genon.app 관련 rule 없음. **PASS.**

## 14. Bulk Redirects

이번 STEP에서 별도 화면(Bulk Redirects는 계정 레벨 기능이며 Zone별 Rules 메뉴에는 노출되지 않음)에 도달하지 못했다. Account 레벨의 Bulk Redirects 화면은 확인하지 않았으며, 이 프로젝트가 사용하는 리다이렉트는 전부 Worker 코드 내 Location 헤더 rewrite로 처리되어 왔다는 점을 참고 정보로 기록한다.

## 15. SSL/TLS

Dashboard 실제 화면에서 확인:

| 항목 | 확인된 값 | 지시서 기준 | 일치 여부 |
|---|---|---|---|
| Encryption Mode | **Full** | Full | PASS |
| Universal SSL | **Active** (만료 2026-11-05, Backup Issued) | Active | PASS |
| Always Use HTTPS | **OFF** | OFF | PASS |
| Minimum TLS Version | **TLS 1.0 (default)** | 1.0 | PASS |
| TLS 1.3 | **ON** | ON | PASS |
| HSTS | **OFF** ("Enable HSTS" 버튼 표시 = 미설정) | OFF | PASS |
| Automatic HTTPS Rewrites | **ON** | ON | PASS |
| Opportunistic Encryption | **ON** | ON | PASS |

전 항목 지시서 기준과 완전히 일치. **PASS.**

## 16. Security / WAF

Dashboard 실제 화면(Security > Security rules)에서 확인:

- **Custom rules: 0/5 rules** ("No Custom rules created") — 지시서 기준("Custom Security Rules: 0")과 **일치**.
- **Rate limiting rules: 0/1 rules** ("No Rate limiting rules created").
- **Managed rules: "No Managed rules created" + "Upgrade plan" 버튼 표시** — 이 zone은 Free 플랜이며, Cloudflare WAF Managed Ruleset은 Free 플랜에서 제공되지 않아 활성화된 Managed Rule이 없음.

**⚠️ 불일치 발견**: 지시서의 "현재 기준"은 "Cloudflare Managed Ruleset: Active"였으나, 실제 Dashboard 화면은 **Managed rules가 생성/활성화되어 있지 않음**을 명확히 보여준다("No Managed rules created", 업그레이드 필요 안내). 다만 별도의 **DDoS Mitigation(Network-layer/SSL-TLS DDoS 자동 방어)은 2건 모두 Active**로 확인되었으며 HTTP DDoS attack protection도 "always enabled"로 표시된다 — 이는 WAF Managed Ruleset과는 별개의, Free 플랜에도 기본 제공되는 자동 보호 기능이다.

**→ Custom Security Rules 항목은 PASS, Managed Ruleset 항목은 지시서 기준과 실제 화면이 달라 HOLD(불일치 보고, 수정하지 않음).** 이 불일치는 임의로 수정하지 않았다.

## 17. Cloudflare Pages

Project: **calcmate**

| 항목 | 확인된 값 |
|---|---|
| Production domains | calcmate.kr (Active, SSL enabled), calcmate.pages.dev |
| GitHub repository | calcmate/calcmate |
| Branch | master |
| Auto deployment | Automatic deployments enabled |
| Latest Production deployment | `master 301c801` — "refactor: isolate content pipeline publisher with null publisher..." (4 days ago), `https://33cc4331.calcmate.pages.dev` |
| Production deployment commit | **301c801** |
| Pages domain | calcmate.pages.dev |

지시서 기준(Domain calcmate.kr / Pages calcmate.pages.dev / GitHub calcmate/calcmate / Branch master / Latest Production 301c801) **전부 정확히 일치**. 로컬 git `HEAD`(`301c80120918fd7028bd523b71a1251abcf04524`)와도 완전히 일치(같은 커밋). **PASS.**

## 18. Production URL Verification

```
https://calcmate.kr/                              → 200
https://calcmate.kr/blog/                          → 200
https://calcmate.kr/blog/severance-pay/            → 200
https://calcmate.kr/blog/weekly-holiday-allowance/ → 200
Server: cloudflare (CF-RAY 헤더 존재, Cloudflare 정상 경유 확인)
```
Golden10 10건 전체(정상 URL 200, redirect 301) 재검증 결과 하단 §19 참조. Calculator/Blog 모두 정상, HTTPS 정상, Cloudflare 정상 동작. GET 요청만 사용, POST/로그인/관리자 작업 없음. **PASS.**

## 19. Worker Functional Verification

Golden10 10건 전체 재검증(READ-ONLY GET):

| 항목 | 결과 |
|---|---|
| 정상 URL 200 | 10/10 PASS |
| trailing-slash redirect 301(자기 자신 유지, blog.genon.app 이탈 없음) | 10/10 PASS |
| canonical (`https://calcmate.kr/blog/{slug}/`) | 10/10 PASS |
| og:url (동일) | 10/10 PASS |
| Query string 보존 | PASS |
| 404 | PASS (`Page Not Found - CalcMate`, 리다이렉트 없음) |
| Calculator (`/`, `/severance-pay/`, `/weekly-holiday-allowance/`) | 전부 200 |

## 20. Navigation Leakage

- Golden10 10건 전체: 클릭 가능한 `<a href="https://blog.genon.app/...">` **0건**.
- 인덱스 페이지(`calcmate.kr/blog/`): **0건**.
- CSS/JS(blog.genon.app, 의도적으로 유지되는 리소스 URL): 글당 2건 × 10 = 20건, 정상 유지(별도 분류, 문제 아님).
- 외부 사이트 링크(wordpress.org/generatepress.com): 글당 2건 × 10 = 20건, 정상 유지.

`calcmate.kr/blog/*`의 navigation domain leakage 문제는 완전히 해결된 상태가 유지되고 있음을 재확인했다. **PASS.**

## 21. Screenshot Index

| File | 화면 | 설명 | 상태 |
|---|---|---|---|
| 01_zone_overview.png | Zone Overview | Plan free, DNS Setup Full, Workers routes 위젯 | **저장 실패** (아래 참조) |
| 02_dns_records.png | DNS Records | calcmate.kr 2개 CNAME 레코드 | 저장 실패 |
| 03_workers_list.png | Workers & Pages 목록 | 5개 항목(Worker 4 + Pages 1) | 저장 실패 |
| 04_production_worker_overview.png | Production Worker | calcmate-blog-redirect-test | 저장 실패 |
| 05_worker_routes.png | Workers Routes | 4개 Route | 저장 실패 |
| 06_worker_deployments.png | Deployment 상태 | wrangler CLI 출력(텍스트 로그로 §8에 원문 포함) | 저장 실패 |
| 07_redirect_rules.png ~ 12_bulk_redirects.png | Rules 각 화면 | §9~14 참조 | 저장 실패 |
| 13_ssl_overview.png, 14_ssl_edge_certificates.png | SSL/TLS | §15 값 전부 확인 | 저장 실패 |
| 15_security_waf.png, 16_security_rules.png | Security | §16 값 전부 확인, 불일치 1건 발견 | 저장 실패 |
| 17_pages_project.png, 18_pages_deployment.png | Pages | §17 값 전부 확인 | 저장 실패 |

**모든 화면은 이번 STEP 중 실시간으로 Cloudflare Dashboard에 직접 접속하여 육안으로 확인했고, 그 결과값(설정값)은 위 §3~17에 정확히 기록했다.** 그러나 브라우저 자동화 도구의 스크린샷 `save_to_disk` 옵션이 반환한 이미지 파일을 이 세션의 로컬 파일시스템(Downloads/AppData/Pictures/스크래치패드 전체)에서 찾지 못해, `logs/cloudflare_baseline/screenshots_20260908/`에 실제 PNG 파일로 저장하지 못했다. 상세 사유는 [screenshots_20260908/README.md](screenshots_20260908/README.md) 참조. **이는 Cloudflare 설정 문제가 아니라 이번 세션에서 사용 가능한 브라우저 자동화 도구의 로컬 파일 저장 기능 한계다.**

## 22. Final Status

**HOLD**

이유: (1) §16에서 지시서 기준("Cloudflare Managed Ruleset: Active")과 실제 Dashboard 화면("No Managed rules created")이 불일치함을 발견 — Free 플랜에서는 WAF Managed Ruleset이 애초에 제공되지 않는 것으로 확인됨(DDoS 관련 자동 방어는 별도로 정상 Active). (2) §21에서 요구된 실제 PNG 스크린샷 파일 저장을 이번 세션의 도구로는 완료하지 못함(육안 확인 자체는 전부 완료했으나 파일 산출물이 없음).

그 외 모든 항목(DNS/Workers/Production Worker/Route/Deployment/Page Rules/Custom Security Rules/SSL-TLS/Pages/Production URL/Worker 기능/Navigation leakage/Git 보호)은 지시서 기준과 완전히 일치하여 **PASS**이며, Cloudflare 설정에 대한 어떤 변경도 발생하지 않았다.

## 23. Notes

- Cloudflare 설정 변경, Worker 코드 수정, Deploy, Route/DNS 변경, Rule 생성/삭제, SSL/WAF 변경, Pages 설정 변경, Git commit/push, `wrangler deploy`/`login`, API Token 생성, Secret 변경 — **전부 수행하지 않음.** `wrangler`는 이번 STEP에서 오직 `deployments status`(read-only) 1회만 사용했다.
- §9~12, §14의 Redirect/Transform/Origin/Cache Rules 및 Bulk Redirects는 현재 Cloudflare Dashboard UI가 개별 "목록" 화면을 제공하지 않는 구조(템플릿 카탈로그 + Create 플로우만 존재)로 재편되어 있어, 정확한 "현재 rule 개수"를 화면상 숫자로 직접 확인하지 못했다. Page Rules(0/3)와 Security Custom Rules(0/5)는 명확히 0으로 확인되었고, 프로젝트 아키텍처(Worker 전담 처리) 정황상 나머지도 0일 개연성이 높으나 **단정하지 않고 미확인으로 보고한다.**
- §16 Managed Ruleset 불일치와 §21 스크린샷 파일 미저장 — 두 가지 모두 **임의로 수정/우회하지 않고 원인만 보고했다.**
