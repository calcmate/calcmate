# 콘텐츠 렌더링 이슈 원인 진단 — Markdown "**" 노출 + 모바일 Overflow

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트, `blog.genon.app` 접근 0건)
**성격:** DIAGNOSTIC ONLY — 어떤 콘텐츠/코드/CSS/설정도 수정하지 않았다.

---

## FINAL VERDICT: **DIAGNOSTIC PASS**

목적("두 문제가 정확히 어디에서 발생하는지 증명했는가?")을 충족한다: ROOT CAUSE IDENTIFIED / IMPACT IDENTIFIED / REPRODUCTION CONFIRMED / FIX SCOPE IDENTIFIED / NO UNAUTHORIZED CHANGES.

---

## STEP 0 — 작업 전 상태

```
git status --short: 229개 항목(작업 전/후 무변경 — docs/_content_diag_pre_snapshot.json 1건만 추가)
Golden 10 post ID: 397~406, 전부 status=publish
WP post count: 10
Calculator DB(calculators) count: 14
활성 테마: GeneratePress 3.6.1
Plugin: GP Premium/GenerateBlocks 없음(이전 작업에서 확인된 상태와 동일)
```
사전 hash 스냅샷 → [docs/_content_diag_pre_snapshot.json](_content_diag_pre_snapshot.json)

---

## 1. Markdown 문제 원인

**CASE A — WordPress DB 저장값 자체에 `**text**`가 이미 존재한다.** WordPress는 저장/렌더링 과정에서 이 텍스트에 어떤 변환도 가하지 않는다.

`context=edit`로 `content.raw`(원본 저장값)와 `content.rendered`(WP 필터 적용값)를 비교한 결과:

| WP ID | 제목 | intent | raw에 `**` | rendered에 `**` | raw에 `<strong>` | 판정 |
|---|---|---|---|---|---|---|
| 400 | 4대보험 계산하는 방법과 요율 | calculator | ✅ | ✅(동일) | ❌ | 문제 재현 |
| 401 | 연차수당 계산하는 방법과 지급 기준 | howto | ✅ | ✅(동일) | ❌ | 문제 재현 |
| 398 | 주휴수당 계산하는 방법과 지급 조건 | howto | ❌ | ❌ | ❌ | 굵은 글씨 자체가 없음(진단 무관) |
| 406 | 4대보험 관련 서류 준비와 확인 방법 | documents | ❌ | ❌ | ✅ | 정상(비교 기준) |

raw==rendered(둘 다 `**`)이므로 WordPress/GeneratePress 단계에서의 변환·손상은 없다. 문제는 WordPress에 도달하기 **전**, 콘텐츠 생성 단계에서 이미 확정된 상태다.

## 2. Markdown 실제 저장값

post 400 raw 스니펫: `1. **국민연금**: 월 급여의 4.5%가 공제됩니다. 2. **건강보험**: 월 급여의 3.545%가 공제됩...`
post 401 raw 스니펫: `1. **통상임금 입력**: 하루 통상임금을 정확하게 입력합니다...`

둘 다 리스트 항목의 강조 표현을 HTML `<strong>` 대신 Markdown `**` 문법으로 작성했다.

## 3. Markdown 변환 경로

리포지토리 전체(`markdown`, `Markdown`, `markdown2`, `mistune`, `CommonMark`, `remark`, `marked` 키워드)를 검색한 결과 **Markdown→HTML 변환 함수/라이브러리가 어디에도 존재하지 않는다**(0건, `st.markdown`은 Streamlit UI 코드로 무관).

실제 생성 경로 추적 결과:
```
blog_scheduler_adapter.run_blog_once_wp()
  → content.blog.writer.auto_generate_blog_all()
    → content.blog.writer.generate_blog_article()
      → (OPENAI_API_KEY 있음) content.calculator.writer.generate_article()
        → PM.get_article_prompt() [content/calculator/prompt.py] — "HTML로 출력하라"고만 지시, ** 금지 규칙 없음
        → provider.chat(system, user, model)  ← AI가 직접 최종 텍스트 생성
        → cleaner.parse_html_body(text)   — [BODY_HTML_START]...[BODY_HTML_END] 추출만, 변환 없음
        → cleaner.strip_prompt_artifacts(html) — H2 프롬프트 잔재 제거만, 변환 없음
      → article (= body 그대로)
  → publisher.publish(post_id, seo, article, {}, cfg)  ← article을 그대로 WP content로 전송
```
**`article_content`는 AI가 생성한 텍스트를 어떤 형태로든 가공 없이(추출/정리만) 그대로 통과시킨다.** `body_html`/`final_html`이라는 이름과 달리 실제로는 "AI가 HTML이라고 주장하며 준 텍스트"이며, 그 안에 Markdown 문법이 섞여도 걸러내는 단계가 없다.

## 4. Overflow 실제 발생 요소

post 398(주휴수당, http://salarymate.test/?p=398) 모바일(375×812) DOM 조사 결과, 페이지 전체는 가로 스크롤이 없다(`document.documentElement.scrollWidth(375) === window.innerWidth(375)`). 그러나 본문 내 특정 요소 하나가 **자체 박스 내부에서** overflow를 일으킨다:

```html
<pre>주휴수당 = 시급 × (주간 근무 시간 ÷ 40) × 8
주휴수당 = 10,000원 × (40 ÷ 40) × 8 = 80,000원
</pre>
```
- `scrollWidth: 420px` vs `clientWidth: 315px` (105px 초과)
- computed `white-space: pre` (브라우저 기본값 — `<pre>` 표준 렌더링, wrap 안 됨)
- computed `overflow: auto` / `max-width: 100%` (GeneratePress 테마 CSS가 적용한 값)

`content.raw`(WP DB 원본)를 재확인한 결과 이 `<pre>...</pre>` 블록이 **저장값 자체에 그대로 존재**한다(발행 시점에 삽입된 것이 아님).

## 5. Overflow 원인

**CASE A — 콘텐츠 HTML 구조 문제.** 리포지토리 전체(`*.py`)에서 `<pre>` 문자열을 생성하는 코드를 검색한 결과 **0건** — 어떤 Python 코드도 `<pre>` 태그를 삽입하지 않는다. 즉 이 `<pre>` 태그는 AI가 계산 공식을 스스로 `<pre>` 블록으로 감싸 생성한 것이며, 파이프라인/템플릿/발행 코드의 개입이 아니다.

`<pre>`는 HTML 표준상 공백/줄바꿈을 보존하고 자동 줄바꿈을 하지 않는 요소다. 두 번째 줄(`주휴수당 = 10,000원 × (40 ÷ 40) × 8 = 80,000원`)이 모바일 폭(약 315px, 폰트 17px)에 비해 길어 박스 내부 가로 스크롤이 발생한다.

## 6. GeneratePress 영향 여부

**있지만 악화 요인이 아니라 완화 요인이다.** GeneratePress `main.min.css`에 `pre { overflow: auto; max-width: 100%; ... }` 규칙이 있어, 이 요소가 **페이지 전체를 옆으로 밀어내는 것을 막고 있다**(실측: 페이지 `scrollWidth === innerWidth`, 즉 전역 가로 스크롤 없음). `white-space` 자체는 GeneratePress도 WordPress 코어도 지정하지 않은, `<pre>` 태그의 브라우저 기본 렌더링이다. 따라서 이 문제는 GeneratePress 결함이 아니라, GeneratePress가 없었다면 오히려 더 심했을(전역 페이지 overflow까지 유발했을) 콘텐츠 구조 문제다.

## 7. 콘텐츠 생성 파이프라인 영향 여부

두 문제 모두 **콘텐츠 생성 파이프라인(정확히는 AI 모델의 출력 자체)에서 비롯됐다.** `content/calculator/prompt.py:get_article_prompt()`가 "HTML로 출력하라"고 지시하지만:
- Markdown 금지(`**` 사용 금지, `<strong>` 사용 강제) 규칙이 없다.
- 계산 공식을 `<pre>` 대신 어떤 형태로 작성할지에 대한 규칙이 없다.

파이프라인 코드(`cleaner.py`, `publisher.py`) 자체는 두 문제 모두에 대해 **완전히 수동적**이다 — AI가 준 텍스트를 그대로 통과시킬 뿐 검증·정규화하지 않는다.

## 8. 향후 재발 가능성

**둘 다 "예"—구조적/재발 가능한 문제다. 단일 데이터 포인트 문제가 아니다.**

- **Markdown**: intent와 무관하게 발생(400=calculator intent, 401=howto intent 모두 발생; 같은 howto intent인 398은 발생하지 않음 — 즉 "특정 intent만 문제"가 아니라 **AI 모델 출력의 비결정성**). 프롬프트에 금지 규칙이 없고 후처리 검증도 없으므로, 앞으로 새 Blog 글을 생성할 때마다 AI가 다시 `**`를 쓸 가능성이 남아있다.
- **Overflow**: 계산 공식이 포함된 콘텐츠(intent=calculator/howto 계열)에서 AI가 다시 `<pre>` 블록을 선택하고, 그 안의 한 줄이 모바일 폭보다 길면 동일하게 재현된다. 확인된 사례는 1건(398)뿐이지만, 코드 차원의 방지 장치가 없으므로 잠재적으로 전체 Blog 생성 경로에 영향을 줄 수 있다.

## 9. 수정 권장 범위 (참고용 — 이번 단계에서 실행하지 않음)

### 9-1. Markdown "**" 노출

| 항목 | 내용 |
|---|---|
| ROOT CAUSE | AI가 "HTML로 출력하라"는 지시에도 강조 표현을 Markdown 문법(`**text**`)으로 비결정적으로 생성. 프롬프트에 금지 규칙 없음, 파이프라인에 변환/검증 단계 없음 |
| IMPACT | 확인된 것: Golden 10 중 2건(post 400, 401). 발행되는 모든 Blog 콘텐츠에 잠재적 영향 |
| RECOMMENDED FIX | (a) `content/calculator/prompt.py:get_article_prompt()`의 `QUALITY`/구조 규칙에 "마크다운 문법(**, #, -, \`\`\`) 사용 금지, 강조는 반드시 `<strong>` 태그만 사용" 명시 추가 및/또는 (b) `modules/cleaner.py`에 저장 직전 안전장치로 `**text**` → `<strong>text</strong>` 정규식 후처리 함수 추가 |
| SCOPE | `content/calculator/prompt.py`, `modules/cleaner.py` (Blog Line과 Calculator Line이 이 두 파일을 공유하므로 양쪽 모두 영향) |
| NOT REQUIRED | WordPress/GeneratePress 변경 불필요(이 계층은 원인과 무관함이 이번 진단으로 확인됨). Scheduler/Calculator Pipeline 로직 변경 불필요 |

### 9-2. 모바일 Overflow

| 항목 | 내용 |
|---|---|
| ROOT CAUSE | AI가 계산 공식을 `<pre>`(자동 줄바꿈 없음) 태그로 생성. 파이프라인 코드는 `<pre>`를 생성하지 않음(0건) — AI 자체 선택 |
| IMPACT | 확인된 것: post 398 1건. 계산 공식을 포함하는 다른 콘텐츠(향후 생성분 포함)에서 재현 가능 |
| RECOMMENDED FIX | (a) 프롬프트에 "계산 공식은 `<pre>` 대신 `<p>` 또는 짧게 줄바꿈된 형태로 작성, 한 줄 40자 이내 권장" 규칙 추가 및/또는 (b) GeneratePress Customizer "추가 CSS"에 `pre { white-space: pre-wrap; word-break: break-word; }` 보강(현재 `overflow:auto`만으로는 박스 내부 스크롤이 남음) |
| SCOPE | `content/calculator/prompt.py` (콘텐츠 구조 규칙) 및/또는 GeneratePress Customizer 추가 CSS(테마 파일 직접 수정 아님) |
| NOT REQUIRED | WordPress 코어 변경 불필요. 이번 진단에서 GeneratePress가 오히려 문제를 완화하고 있음이 확인되어 테마 교체는 불필요 |

## 10. 수정하지 않은 이유

이번 작업은 "DIAGNOSTIC ONLY"로 명시적으로 범위가 제한되었다. Golden 10 콘텐츠 수정, WordPress 게시물 수정, 콘텐츠 생성 로직 수정, CSS 수정, GeneratePress 설정 변경 등 모든 수정 행위가 절대 금지 항목으로 지정되었으며, 목적은 "문제 해결"이 아니라 "정확한 원인 규명"이었다. 따라서 원인·영향 범위·수정 권장안만 보고하고 실제 수정은 수행하지 않았다.

## 11. Golden 10 보호 결과

```
post 수: 10 → 10 (무변경)
content hash(작업 전 스냅샷 대비): 10/10 전부 동일
  397=49b25b577b8ac8c3  398=4830e72747689680  399=3565e92b8fe6f381  400=44adf8535a13e40f
  401=829c768fbcd21f06  402=5eb0a1b37e4d28cc  403=74905af95ce8db72  404=4e7b99fa5a1d2bc5
  405=5a8d7e8f0f87ea85  406=29d700a2df8b66f8
status: 전부 publish 유지
```
진단 과정에서 데이터 변경 0건 — "FAIL" 조건에 해당하지 않는다.

## 12. Regression 결과

```
970 passed, 9 failed, 3 skipped (157.3s)
```
9건 실패 전부 `ModuleNotFoundError: No module named 'cairosvg'`(image_pipeline 계열, `cairosvg` 패키지가 현재 Python 환경에 설치돼 있지 않음 — `pip show cairosvg` 확인 결과 미설치). **EXISTING/UNRELATED로 분류**: (1) `image_pipeline/`은 추적되지 않는 고아 모듈로 이전 작업에서 이미 문서화된 상태이며, (2) 이번 세션에서 코드/의존성 변경을 전혀 수행하지 않았으므로(git status: 신규 스냅샷 JSON 1건 외 무변경) 이 실패는 순수 환경(의존성 미설치) 문제이지 이번 진단으로 인한 회귀가 아니다. 이전 세션의 기준값(976 passed/3 failed/3 skipped, cp949 계열)과 실패 종류·개수가 다른 것은 **환경 드리프트**(cairosvg 설치 여부가 세션마다 달라짐)이며, Blog 콘텐츠 렌더링 이슈와는 무관하다. **오늘 진단 작업으로 인한 신규 실패는 0건**(코드 변경이 없으므로 논리적으로도 회귀 발생 불가능).

## 13. 최종 판정

```
Markdown 원인            IDENTIFIED — CASE A, AI 원본 문제(카테고리 A)
Overflow 원인             IDENTIFIED — CASE A, 콘텐츠 HTML 구조 문제(카테고리 A)
GeneratePress 개입 여부   NO(Markdown) / 완화 요인(Overflow, 악화 아님)
재발 가능성                있음(둘 다 구조적 위험, 프롬프트/후처리 안전장치 부재)
Golden 10 변경             0
WordPress 변경             0
Calculator DB 변경         0
Repository 변경            0(스냅샷 JSON 1건 제외)
Regression 신규 실패       0(코드 변경 없음, 기존 image_pipeline 환경 이슈만 존재)
```

**FINAL VERDICT: DIAGNOSTIC PASS**

---

## STEP 15 — 결과표

| 항목 | 결과 |
|---|---|
| Markdown 원인 확인 | PASS — CASE A(콘텐츠 생성 단계, AI 원본) |
| Markdown 저장값 확인 | PASS — raw==rendered, `**` 그대로 저장 |
| Markdown 변환 경로 추적 | PASS — 변환 함수 0건, article 그대로 통과 확인 |
| Overflow 요소 특정 | PASS — `<pre>` 태그(post 398), scrollWidth 420 vs clientWidth 315 |
| Overflow 원인 분류 | PASS — CASE A(콘텐츠 HTML 구조, AI가 `<pre>` 선택) |
| GeneratePress 개입 여부 | PASS — 확인됨(완화 요인, 악화 아님) |
| 재발 가능성 판단 | PASS — 둘 다 구조적 위험으로 판정 |
| Golden 10 변경 | 0/PASS |
| WordPress 변경 | 0/PASS |
| Calculator DB 변경 | 0/PASS |
| Repository 변경 | 0(스냅샷 제외)/PASS |
| Regression 신규 실패 | 0/PASS |
