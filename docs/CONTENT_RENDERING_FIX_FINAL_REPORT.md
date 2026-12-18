# Markdown/HTML + 모바일 Overflow 재발 방지 수정 — 최종 보고서

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트, `blog.genon.app` 접근 0건)
**선행 진단:** [docs/CONTENT_RENDERING_ISSUES_FINAL_DIAGNOSTIC.md](CONTENT_RENDERING_ISSUES_FINAL_DIAGNOSTIC.md)(DIAGNOSTIC PASS)

---

## FINAL VERDICT: **PASS**

---

## 1. 발견된 기존 문제 (선행 진단 요약)

1. **Markdown "**" 노출**: AI가 "HTML로 출력하라"는 지시를 받고도 강조 표현을 `**text**`(Markdown 문법)로 비결정적으로 생성. WordPress `content.raw`에 그대로 저장되어 브라우저에 `**국민연금**`처럼 노출됨(post 400, 401).
2. **모바일 Overflow**: AI가 계산 공식을 `<pre>` 태그(자동 줄바꿈 없음)로 감싸 생성. 모바일 폭(375px)에서 박스 내부 가로 스크롤 발생(post 398).

## 2. 정확한 원인

두 문제 모두 **콘텐츠 생성 단계(AI 출력)에서 비롯**되며, 파이프라인 어디에도 이를 검증·정규화하는 단계가 없었다(`modules/cleaner.py`는 `[BODY_HTML_START]` 추출과 프롬프트 잔재 제거만 수행, Markdown→HTML 변환이나 `<pre>` 검증 로직 0건). WordPress/GeneratePress는 저장값을 그대로 통과시킬 뿐 원인이 아니다.

## 3. 수정한 파일

| 파일 | 변경 내용 |
|---|---|
| [modules/cleaner.py](../modules/cleaner.py) | `normalize_bold_markdown()`, `normalize_pre_blocks()`, `normalize_html_output()` 3개 함수 신규 추가(55줄) |
| [content/calculator/writer.py](../content/calculator/writer.py) | `generate_article()`에서 `cleaner.strip_prompt_artifacts()` 직후 `cleaner.normalize_html_output()` 호출 추가(본문 생성 경로 + 검수(review) 경로 양쪽) |
| [content/calculator/prompt.py](../content/calculator/prompt.py) | `_HTML_OUTPUT_RULE` 신규 규칙 블록 추가, `get_article_prompt()`의 system 프롬프트에 삽입 |
| [tests/test_html_normalization.py](../tests/test_html_normalization.py) | 신규 테스트 파일, 15개 테스트(Case A~E + pre 처리 + 통합) |

**변경하지 않은 파일**: `modules/calculator_pipeline.py`(Calculator Pipeline), `modules/blog_scheduler_adapter.py`(Blog Scheduler), `modules/publisher.py`, GeneratePress 테마 파일/Customizer, WordPress 게시물, Golden 10 콘텐츠 — 전부 이번 작업에서 무변경.

## 4. 수정 범위

`content/calculator/writer.py:generate_article()`는 Calculator Line(`auto_generate_all()`)과 Blog Line(`content/blog/writer.py:generate_blog_article()`)이 **공유하는 콘텐츠 생성 라이브러리**이며, 이번 수정은 이 공유 계층(콘텐츠 생성 단계) 한 곳에만 적용했다. Calculator Pipeline의 스케줄링/자동화 로직, Blog Scheduler의 발행 흐름, publisher/WordPress/이미지 연동 로직은 전혀 건드리지 않았다.

## 5. Markdown 처리 방식

`modules/cleaner.py:normalize_bold_markdown()`:
```python
_MD_BOLD_RE = re.compile(r'\*\*([^*\n<>]+?)\*\*')
```
- `**text**` → `<strong>text</strong>`로 변환.
- 캡처 범위에서 `*`, `<`, `>`, 개행을 제외 — 이미 존재하는 `<strong>` 태그나 다른 HTML 태그 경계를 침범하지 않음(이미 정상적인 HTML은 재변환하지 않음).
- 혼합 HTML(기존 `<strong>` + 신규 Markdown `**`)에서 Markdown만 선택적으로 변환.

## 6. `<pre>` 처리 방식

`modules/cleaner.py:normalize_pre_blocks()`:
- `<pre>` 내부에 코드 토큰(`function`, `def `, `class `, `{`, `}`, `;`, `<?php`, `SELECT `, `import `, ``` ``` ```, `//`, `#!`, `==`, `->`, `::`, `$변수` 등)이 있으면 **그대로 유지**(실제 코드/고정폭 표현으로 판단).
- 코드 토큰이 없으면(일반 계산식으로 판단) 줄 단위로 분리해 각각 `<p>` 태그로 변환 — `<p>`는 기본적으로 자동 줄바꿈되므로 모바일에서 overflow가 발생하지 않음.

## 7. AI 프롬프트 변경 내용

`content/calculator/prompt.py`에 `_HTML_OUTPUT_RULE` 추가, `get_article_prompt()` system 프롬프트에 삽입:
```
[HTML 출력 규칙 — 반드시 준수]
- Markdown 문법을 절대 사용하지 않는다.
- 강조 표현에 '**bold**' 사용 금지. 강조는 반드시 <strong>...</strong> 태그로 작성한다.
- 일반적인 계산식·수식에 <pre> 태그를 사용하지 않는다. 계산식은 <p> 태그의 짧은 문장으로 작성한다.
- 긴 한 줄 텍스트를 <pre>에 담지 않는다. <pre>는 실제 코드 또는 고정폭이 반드시 필요한
  다중 라인 내용에만 사용한다(일반 계산 공식에는 사용하지 않는다).
- 생성하는 HTML은 모바일 화면(폭 375px 기준)에서 가로 스크롤이 발생하지 않는 구조여야 한다.
  긴 문장은 자연스럽게 줄바꿈되는 <p>로 작성하고, 고정폭 요소로 감싸지 않는다.
```
이는 1차 방어선이며, AI가 규칙을 어겨도 STEP2/6의 정규화가 2차(최종) 방어선으로 항상 동작한다.

## 8. Deterministic normalization 여부

**예.** `normalize_html_output()`은 순수 정규식 기반 함수로 AI 호출을 포함하지 않으며, 동일 입력에 대해 항상 동일 출력을 보장한다(비결정적 AI 재시도/재생성에 의존하지 않음). `content/calculator/writer.py:generate_article()`의 반환 직전(본문 생성 경로 + 검수 경로 양쪽)에 무조건 호출되므로, AI가 프롬프트 규칙을 어기더라도 최종 `article_content`에는 반영되지 않는다.

## 9. 테스트 결과

`tests/test_html_normalization.py` 신규 15개, 전체 통과:
```
test_case_a_plain_markdown_bold_converts PASSED
test_case_b_existing_strong_untouched PASSED
test_case_c_mixed_html_only_markdown_converts PASSED
test_case_d_multiple_bold_markers_all_convert PASSED
test_case_e_structure_preserved_around_bold PASSED
test_no_bold_markers_returns_unchanged PASSED
test_empty_string_safe PASSED
test_pre_formula_converts_to_paragraphs PASSED
test_pre_with_code_marker_is_preserved PASSED
test_pre_with_semicolon_marker_preserved PASSED
test_pre_no_tag_returns_unchanged PASSED
test_pre_empty_block_unchanged PASSED
test_normalize_html_output_handles_both_issues PASSED
test_normalize_html_output_idempotent_on_clean_html PASSED
test_normalize_html_output_empty_safe PASSED
15 passed in 0.31s
```

## 10. 신규 테스트 콘텐츠

Golden 10과 겹치지 않는 계산기(`freelancer-tax-3p3`, 프리랜서 3.3% 원천징수 계산기 — Golden 10에 포함되지 않은 실제 존재 계산기)를 사용해 두 단계로 실증했다.

**10-1. 실제 AI 생성(라이브 API)**: 새 프롬프트 규칙이 적용된 상태로 `generate_article(..., intent='howto')`를 실제 OpenAI API로 1회 호출 — AI가 이번에는 `**`/`<pre>`를 전혀 생성하지 않음(프롬프트 규칙 효과 확인, 재현 실패는 AI 출력의 비결정성상 자연스러운 결과).

**10-2. Mocked 재현(결정적 증명)**: 원본 버그(post 400/401/398)에서 실제 관측된 패턴을 **그대로 재현**하는 AI 응답을 모킹(`**지급액 입력**`, `**원천징수율 확인**`, 3줄짜리 `<pre>` 계산식, `**신고 누락**`)해 `generate_article()`의 실제 파이프라인(`parse_html_body`→`strip_prompt_artifacts`→`normalize_html_output`)에 통과시킴 — AI가 문제를 재현하더라도 정규화 단계가 확실히 이를 교정함을 증명.

## 11. WordPress 저장 결과

10-2의 정규화 결과를 실제 `publisher.publish()`로 `salarymate.test`에 신규 게시물로 발행(WP post ID **409**, Golden 10과 무관한 slug `diagfix_test_freelancer_howto`).

```
content.raw    — ** 잔존: 없음 / <pre> 잔존: 없음 / <strong> 존재: 있음
content.rendered — ** 잔존: 없음 / <pre> 잔존: 없음 / <strong> 존재: 있음
status: publish
```

## 12. PC 결과

viewport 기본(데스크톱) 확인 — `**` 잔존 0, `<pre>` 0, `<strong>` 3개 정상 렌더링. 본문 텍스트 정상 표시(강조 표현이 굵게 렌더링됨).

## 13. 375px 결과

```
innerWidth: 375, scrollWidth: 375 (전체 페이지 overflow 없음)
entry-content 내부 overflow 요소: 0건
** 잔존: 없음
```

## 14. 390px 결과

```
innerWidth: 390, scrollWidth: 390 (전체 페이지 overflow 없음)
entry-content 내부 overflow 요소: 0건
```

## 15. Overflow 측정값

375px/390px 두 폭 모두 `.entry-content` 내부 전 요소를 순회해 `scrollWidth > clientWidth`인 요소를 탐색한 결과 **0건**(기존 문제였던 `<pre>` 자체가 더 이상 생성되지 않아 애초에 overflow 후보가 없음). Console 오류 0건(both viewports).

## 16. Golden 10 hash 비교

```
post 397~406 (10건) — content.raw hash / content.rendered hash / status 전부 작업 전(STEP0) 스냅샷과 100% 일치
```
사전 스냅샷: [docs/_content_fix_pre_snapshot.json](_content_fix_pre_snapshot.json). 이번 수정은 콘텐츠 **생성 시점**에만 적용되는 로직이므로 이미 발행된 Golden 10 게시물에는 어떤 영향도 줄 수 없다(재생성/재발행을 수행하지 않았음).

## 17. Calculator 영향

```
modules/calculator_pipeline.py: 이번 세션 무변경(diff 0)
publisher/image_generator/blog_scheduler 참조: calculator_pipeline.py 내 0건(기존과 동일)
```
`content/calculator/writer.py:generate_article()`은 Calculator Line(`auto_generate_all()`)도 호출하는 공유 함수이므로 정규화 자체는 Calculator Line 콘텐츠 생성에도 동일하게(개선 방향으로) 적용되지만, Calculator→WordPress/Calculator→Image 연동 경로(`calculator_pipeline.py`)는 이번 세션에서 전혀 수정하지 않았고 정적 검사 결과 참조 0건으로 기존 상태와 동일함을 재확인했다.

## 18. Regression 결과

```
985 passed, 9 failed, 3 skipped (144.2s)
```
- 970(수정 전 기존 baseline) + 15(신규 정규화 테스트) = 985 passed — 정확히 일치.
- 9 failed 전부 `ModuleNotFoundError: No module named 'cairosvg'`(image_pipeline 계열) — 수정 전(선행 진단 시점)과 동일한 9건, `cairosvg` 패키지가 이 Python 환경에 설치되지 않은 기존 환경 문제이며 이번 코드 변경과 무관(**EXISTING/UNRELATED**).
- **신규 실패 0건.**

## 19. 최종 PASS/FAIL

| 검증 항목 | 결과 |
|---|---|
| Markdown "**" 자동 방지 | PASS |
| `<strong>` 정상 출력 | PASS |
| 기존 HTML 보존 | PASS |
| 불필요한 `<pre>` 방지 | PASS |
| 긴 계산식 모바일 표시 | PASS |
| PC 렌더링 | PASS |
| 375px 렌더링 | PASS |
| 390px 렌더링 | PASS |
| horizontal overflow | 0/PASS |
| WordPress raw HTML | PASS |
| WordPress rendered HTML | PASS |
| Golden 10 hash | 변경 0/PASS |
| Calculator 영향 | 0/PASS |
| Regression 신규 실패 | 0/PASS |

**FINAL VERDICT: PASS**

---

## 부록 — 후속 참고 사항

- **테스트 게시물(WP post ID 409, "[TEST] 재발방지 검증용 게시물(삭제예정)")**: 이번 실증 검증을 위해 `salarymate.test`에 실제 발행했다. Golden 10과 무관하며 삭제해도 안전하지만, 이번 작업 지시서에 삭제 지시가 없어 임의로 삭제하지 않고 유지했다. 정리가 필요하면 별도로 요청 바란다.
- 이번 수정은 향후 생성되는 **모든** Blog/Calculator 콘텐츠에 적용되는 예방 조치이며, 이미 발행된 Golden 10 등 기존 콘텐츠의 `**`/`<pre>` 문제 자체를 소급 수정하지는 않는다(그 부분은 이번 작업의 절대 금지 항목 — "Golden 10 콘텐츠 직접 수정 금지", "WordPress 기존 Golden 10 게시물 수정 금지" — 이므로 그대로 두었다). 기존 Golden 10 게시물의 `**`/`<pre>` 문제 자체를 고치려면 별도의 명시적 작업 지시가 필요하다.
