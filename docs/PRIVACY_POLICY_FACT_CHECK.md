# Privacy Policy Fact Check — DIAGNOSTIC ONLY

**작업일시:** 2026-08-23
**성격:** DIAGNOSTIC ONLY — 코드/DB/설정/WordPress 변경 0건, 플러그인 설치/삭제/활성화 0건.

---

## 1. 회원가입 / 로그인

| 확인 항목 | 결과 | 근거 |
|---|---|---|
| Calculator Web App에 회원가입 기능이 있는가 | **NO** | `data/workspace/_site/*/index.html`, `*/script.js` 전체(18개 계산기 + about/contact/privacy/terms)에서 signup/register/login/password/account 관련 코드 검색 결과 0건 |
| Calculator Web App에 로그인 기능이 있는가 | **NO** | 위와 동일 근거. 계산기는 완전히 무기명(anonymous) 정적 페이지로 동작 |
| WordPress Blog에 회원가입/로그인 기능이 활성화되어 있는가 | **NO(회원가입만 실측 확정)** | `http://salarymate.test/wp-login.php?action=register`와 `https://blog.genon.app/wp-login.php?action=register`에 실제 GET 요청한 결과 **두 사이트 모두 `302 → wp-login.php?registration=disabled`로 리다이렉트** — "누구나 가입 가능(Anyone can register)" 설정이 꺼져 있음을 실측 확정. 단, 로그인 페이지(`/wp-login.php`) 자체는 WordPress 코어 기본 기능으로 항상 존재하며, 이는 **일반 이용자용이 아니라 사이트 관리자/편집자용 백엔드 로그인**이다 |
| 사용자 계정 정보를 CalcMate 자체 DB에 저장하는 구조가 있는가 | **NO** | `data/blog_auto.db`(SQLite, CalcMate 메인 DB)의 테이블 목록을 직접 조회한 결과 `calculators`, `articles`, `logs`, `app_templates` 4개뿐 — users/accounts류 테이블 자체가 존재하지 않음 |

## 2. 계산기 입력값 서버 저장 여부

**판정: A(브라우저 로컬 계산) + D(일부 파생값이 GA4로 전송, 서버 DB 저장은 아님)**

| 확인 항목 | 결과 |
|---|---|
| 브라우저에서만 계산되는가 | **YES** — 모든 계산기 `script.js`에서 `fetch`/`XMLHttpRequest`/`axios`/`.ajax`/`wp-json` 검색 결과 전체 13개 계산기 스크립트 파일 전부 **0건**. 계산은 `computeResult(inputs)` 함수가 브라우저 내에서 직접 수행(`data/workspace/_site/four-insurances/script.js:527` 등) |
| API 요청으로 서버에 전송되는가 | **NO** — 위와 동일 근거, 네트워크 전송 코드 자체가 없음 |
| 서버 DB에 저장되는가 | **NO** — `calculators` 테이블은 계산기 자체의 메타데이터(이름/공식/글 등) 저장용이며 사용자가 입력한 개별 계산값을 저장하는 구조가 없음. Calculator Web App은 WordPress/서버와 완전히 분리된 정적 파일이라 애초에 저장할 서버 자체가 없음 |
| 로그/세션/분석도구로 전송되는가 | **부분적으로 YES(GA4로 일부 파생값 전송)** | `script.js`에 `sessionStorage`(30~36번째 줄)가 있으나 이는 **A/B 테스트 CTA variant("A"/"B") 저장용**이며 계산 입력값과 무관(`sm_cta_v_<slug>` 키). 반면 GA4 이벤트 전송 코드(`smTrack()`)에서: (1) `result_view` 이벤트가 **계산 결과의 대표값 1개**(`primary_key`, `primary_value` — 예: "national_pension": 156780)를 GA4로 전송함(407번째 줄, 항상 실행됨), (2) `SM_CTA_RULES`가 설정된 경우 `inputs`/`outputs` 객체 전체를 GA4로 전송하는 코드가 존재하나(482번째 줄), **현재 배포된 모든 계산기의 `index.html`에 `SM_CTA_RULES` 자체가 정의되어 있지 않아(전체 파일 검색 0건) 이 경로는 현재 실행되지 않는 도달 불가능한 코드**임을 확인 |
| 저장된다면 어떤 목적으로 저장되는가 | 서버 저장 자체가 없으므로 해당 없음. GA4로 전송되는 값은 사용 행태 분석(계산 결과 조회, CTA 클릭 등) 목적으로 추정 |

**추측하지 않고 코드로 확정한 사실**: 입력값 원본(사용자가 타이핑한 월급 액수 등)은 어디에도 전송/저장되지 않는다. 계산 **결과값 중 1개(primary_value)** 만 이벤트명과 함께 GA4로 전송된다.

## 3. GA4 / Search Console

| 확인 항목 | 결과 | 근거 |
|---|---|---|
| GA4 설치/연결(Calculator Web App) | **YES** | `data/workspace/_site/` 전체 18개 페이지(계산기 + about/contact/privacy/terms) 전부 `<script async src="https://www.googletagmanager.com/gtag/js?id=G-EP2Q8035VF">` + `gtag("config","G-EP2Q8035VF")` 코드 확인. `window.SM_CONFIG.ga4_id`에도 동일 ID(`G-EP2Q8035VF`) 명시 |
| GA4 설치/연결(WordPress Blog) | **NO** | `salarymate.test` 실제 페이지 소스에 `gtag`/`googletagmanager` 문자열 0건(실측 확인) |
| Measurement ID | `G-EP2Q8035VF`(Calculator Web App에만 적용) |
| 실제 GA4 계정이 활성 상태인지(데이터 수집 여부) | **코드에서 확인 불가** — 스크립트 태그가 삽입되어 있다는 것만 코드로 확정 가능하며, 이 Measurement ID가 실제 Google Analytics 콘솔에서 유효/활성 속성인지, 실제로 데이터가 수집되고 있는지는 외부 계정(analytics.google.com) 로그인 없이는 확인할 수 없다 |
| Search Console(Google) 소유권 확인 | **NO(코드상 미설치)** | `google-site-verification` 메타 태그 검색 결과 18개 페이지 전부 0건 |
| 네이버 서치어드바이저 | **YES(설치됨)** | `<meta name="naver-site-verification" content="de4ad3f1575284b5a8ea58baab7bc7a77b7cf07e">` 전체 페이지에 존재 |
| Search Console 자체 연결 여부(실제 등록 상태) | **코드에서 확인 불가** — 소유권 확인용 메타 태그가 없다는 것은 "이 방식으로는 등록하지 않았다"는 뜻이지, DNS 레코드나 다른 방식으로 등록됐는지는 코드로 알 수 없음 |

**계획 단계 vs 실제 활성 상태 구분**: `window.SM_CONFIG`에 `"show_adsense": false, "show_cpa": false, "site_mode": "pre_adsense"` 같은 필드가 있어, 애드센스 등은 아직 "계획만 되어 있고 비활성 상태"임이 코드로 명확히 확인된다. GA4는 이런 조건부 플래그 없이 **모든 페이지에 무조건 삽입**되어 있어 "실제 활성 상태"로 판단한다(단, 위에서 밝힌 대로 GA4 계정 자체의 활성 여부는 외부 확인 필요).

## 4. 쿠키

| 대상 | 확인 결과 |
|---|---|
| WordPress(salarymate.test) | 비로그인 방문자 GET 요청 시 **`Set-Cookie` 헤더 0건**(실측). WordPress 코어 표준 동작상, 로그인 시에만 `wordpress_logged_in_*`/`wp-settings-*` 등 세션 쿠키가 발급되며 이는 관리자/편집자 전용이지 일반 방문자 대상이 아님. 댓글 작성 시 `comment_author_*` 쿠키가 발급될 수 있으나 이번 조사에서 실제로 댓글을 작성해보지는 않음(추정) |
| WordPress(blog.genon.app) | 동일하게 비로그인 방문자에게 **`Set-Cookie` 헤더 0건**(실측) |
| GeneratePress | 자체 쿠키 발급 코드 확인되지 않음(플러그인/테마 자체가 REST/HTML 응답에 별도 쿠키를 추가하는 흔적 없음) |
| Rank Math | 자체 쿠키 발급 흔적 없음(실측 응답에 Rank Math 관련 Set-Cookie 없음) |
| Calculator Web App | **CalcMate 자체 코드에는 `document.cookie` 사용이 전혀 없음**(전체 파일 검색 0건). `sessionStorage`만 사용(A/B variant 저장, 브라우저 세션 종료 시 소멸, 쿠키 아님) |
| Analytics(GA4) 관련 쿠키 | Calculator Web App에 삽입된 `gtag.js`(Google 공식 스크립트)가 **브라우저에서 자체적으로 `_ga`, `_ga_<컨테이너ID>` 등 표준 GA4 쿠키를 생성할 것으로 예상**됨 — 이는 CalcMate 코드가 직접 설정하는 것이 아니라 Google의 gtag.js가 자동으로 수행하는 표준 동작이며, 실제 쿠키 이름/만료 기간은 Google GA4의 공식 사양을 따른다(예: `_ga`는 2년, `_ga_*`는 2년 — CalcMate 코드로 제어 불가) |
| 계산기 사용 시 별도 쿠키 생성 여부 | **NO** — 계산 버튼 클릭/입력 시 쿠키가 새로 생성되는 코드 없음(sessionStorage만 사용, 그마저도 계산과 무관한 A/B 테스트 용도) |

---

## 최종 결과

| 항목 | 실제 상태 | 근거 | 개인정보처리방침 반영 |
|---|---|---|---|
| 회원가입 | 비활성(두 WordPress 사이트 모두 registration=disabled 실측), Calculator Web App은 애초에 기능 없음 | wp-login.php 실측 302, 코드 검색 0건 | "당사는 별도의 회원가입을 받지 않는다"고 명시 가능 |
| 로그인 | 일반 이용자 로그인 없음. WordPress 관리자 로그인만 존재(운영진 전용, 이용자 무관) | 동일 | "이용자 로그인 기능이 없다"고 명시 가능 |
| 계산기 입력값 서버 전송 | 원본 입력값은 전송 안 됨. 계산 결과값 1개(primary_value)만 GA4로 전송됨 | script.js 407행 smTrack("result_view",...) | "입력하신 계산값은 서버로 전송되지 않으며, 계산 결과 중 일부 통계값이 Google Analytics로 전송될 수 있다"고 명시 필요 |
| 계산기 입력값 DB 저장 | 저장 안 됨(자체 서버/DB 자체가 없음) | data/blog_auto.db 테이블 목록 확인, script.js 네트워크 코드 0건 | "입력값을 저장하지 않는다"고 명시 가능 |
| GA4 | Calculator Web App 전체 페이지에 설치됨(ID: G-EP2Q8035VF). WordPress Blog에는 미설치 | index.html 전수 확인 | "Google Analytics(GA4)를 이용해 이용 통계를 수집한다"고 명시, GA4 개인정보처리방침 링크 안내 필요 |
| Search Console | Google Search Console 코드 미확인(0건). 네이버 서치어드바이저는 설치됨 | 메타 태그 전수 검색 | 검색엔진 최적화 목적의 소유권 확인 도구 사용 사실 명시(선택) |
| 쿠키 | CalcMate 자체 쿠키 없음. GA4(Google) 표준 쿠키만 브라우저에 생성될 것으로 예상 | Set-Cookie 실측 0건, document.cookie 코드 0건 | "당사는 자체 쿠키를 사용하지 않으며, Google Analytics가 이용 분석을 위해 쿠키를 사용할 수 있다"고 명시 필요 |

---

### 개인정보처리방침 작성 시 확정 가능한 사실

1. **회원가입/로그인 기능이 없다.** 이용자가 계정을 만들거나 로그인할 필요가 없으며, CalcMate는 이용자 개인 식별 정보(이름/이메일/비밀번호 등)를 수집하는 회원 시스템을 운영하지 않는다(WordPress 관리자 로그인은 운영진 전용이며 실측으로 회원가입 자체가 비활성화되어 있음을 확인했다).
2. **계산기에 입력한 값(급여, 근무시간 등)은 서버로 전송되거나 저장되지 않는다.** 모든 계산은 이용자의 브라우저 안에서만 수행되며, 이를 뒷받침하는 서버 API 자체가 계산기 코드에 존재하지 않는다.
3. **Google Analytics(GA4, 측정 ID: G-EP2Q8035VF)가 Calculator Web App 전 페이지에 설치되어 있으며, 계산 결과값 중 일부(대표 결과 수치)와 이용 행태(계산 실행, 결과 확인, 버튼 클릭 등)가 이벤트로 전송된다.** GA4는 Google이 자체 쿠키(`_ga` 등)를 통해 운영하므로, 개인정보처리방침에 GA4 사용 사실과 Google의 개인정보처리방침 링크를 안내해야 한다.
4. **CalcMate가 자체적으로 발급하는 쿠키는 없다.** WordPress Blog는 비로그인 방문자에게 어떤 쿠키도 발급하지 않으며, Calculator Web App도 `sessionStorage`(쿠키 아님, A/B 테스트 표시 목적)만 사용한다.

### 확인 불가능하여 별도 확인이 필요한 사항

1. **GA4 계정의 실제 활성/데이터 수집 상태.** 코드에 Measurement ID(`G-EP2Q8035VF`)가 삽입되어 있다는 사실은 확정했으나, 이 속성이 Google Analytics 콘솔에서 실제로 유효하게 활성화되어 데이터를 수집 중인지는 analytics.google.com 로그인 확인이 필요하다(이번 조사 권한 밖).
2. **Google Search Console의 실제 등록 여부.** 코드(메타 태그)로는 미확인이지만, DNS 레코드 방식이나 다른 소유권 확인 방법으로 별도 등록되어 있을 가능성을 코드만으로는 배제할 수 없다 — Search Console 콘솔에서 직접 확인이 필요하다.
3. **WordPress 댓글 작성 시 쿠키 발급 여부.** 이번 조사는 비로그인 상태로 GET 요청만 수행했으며, 실제로 댓글을 작성하는 행위는 하지 않았다(콘텐츠 생성 행위이므로 이번 진단 범위 밖). 댓글 기능이 실제로 활성화되어 있고 이용자가 사용할 경우 `comment_author_*` 쿠키가 발급될 수 있다는 점은 WordPress 표준 동작으로 추정만 하며 실측하지 않았다.

---

## FINAL VERDICT: **FACTS CONFIRMED**

4개 조사 항목(회원가입/로그인, 계산기 입력값 저장, GA4/Search Console, 쿠키) 모두 실제 코드/DB/HTTP 응답을 근거로 사실관계를 확정했다. 코드/설정/DB/WordPress 어떤 것도 변경하지 않았으며, 위 "확인 불가능한 사항" 3건은 외부 계정 로그인이 필요한 영역으로 명확히 분리해 기록했다.
