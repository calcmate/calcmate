# Phase 6-B — SEO Description 데이터 유실 버그 원인 조사

**작업일시:** 2026-08-22
**성격:** DIAGNOSTIC ONLY — 코드/파일/WordPress/DB/Golden10 수정 0건, 재발행 0건, 커밋 0건.

---

## FINAL DIAGNOSIS

### 1. 실제 원인

> **`modules/publisher.py`의 `meta_description` 키 참조는 원래 legacy 파이프라인(`main.py` + `modules/planner.py`, M1 Research AI가 `meta_description`이라는 키로 SEO를 생성하는 정책뉴스 자동화 시스템)을 위해 정확하게 작성된 코드였다. 이후 새로 구축된 Calculator/Blog Line(`modules/calculator_seo_generator.py`, `content/blog/__init__.py` 등)은 `seo_description`이라는 새 키 컨벤션을 채택했지만, `blog_scheduler_adapter.py`가 기존 `publisher.publish()`(legacy 시절 작성된 `_wordpress_api()` 포함)를 그대로 재사용하면서 키 이름이 갱신되지 않아 발생한 리팩터링 잔재(하위호환성 누락) 버그다.**
>
> 추가로, 이 버그와는 별개로 **Blog Line이 실제로 채우는 `seo["seo_description"]` 값 자체도 SEO 메타 설명 목적으로 설계되지 않은 것으로 보이는 짧은 명사구(23~32자)** — `content/blog/__init__.py`의 `GOLDEN_10[i].description`(개발자가 하드코딩한 콘텐츠 구성 요약)이며, AI가 실시간 생성한 값이 아니다.

즉 **버그 범위는 "Publisher 단일 키 불일치"가 1차 확정 원인이지만, 그 위에 "Blog Line의 seo_description 소스 자체가 SEO 메타 설명용으로 설계되지 않았다"는 2차 이슈가 함께 존재하는 복합 상황**이다. 아래에서 근거를 데이터 흐름과 실측값으로 증명한다.

---

## 2. 데이터 흐름

```
[Golden10 정의 — "생성"이 아니라 하드코딩된 고정값]
content/blog/__init__.py : GoldenContent.description
  (예: "주휴수당 이용 절차, 계산 예시, 주의사항" — 23~32자, 명사구 나열, 완전한 문장 아님)
   ↓
[Blog 발행 어댑터]
modules/blog_scheduler_adapter.py:352-355
  seo = {"seo_title": gc.title, "seo_description": gc.description}
   ↓ (seo dict 그대로 전달, 값 정상 존재)
modules/blog_scheduler_adapter.py:357
  publisher.publish(post_id, seo, article, {}, cfg)
   ↓
[Publisher — 유실 지점]
modules/publisher.py:69-92  publish() → _wordpress_api(seo_data, html_body, wp_image_urls, cfg) 호출
modules/publisher.py:305-311
  payload = {
      "title": seo.get("seo_title", ""),      ← 정상(같은 키 사용)
      "excerpt": seo.get("meta_description", ""),  ← ★ 존재하지 않는 키 조회 → "" 반환
      "content": full_content,
      ...
  }
   ↓
[WP REST payload]
POST /wp-json/wp/v2/posts  body.excerpt = ""
   ↓
[WordPress DB]
wp_posts.post_excerpt = ''  (실측 확인: post 400 GET ?context=edit → excerpt.raw == '')
```

| 단계 | 파일/함수 | 필드명 | 실제 값 존재 여부 |
|---|---|---|---|
| Golden10 정의(하드코딩) | `content/blog/__init__.py:GoldenContent.description` | `description` | 존재(23~32자, 명사구 나열) |
| Blog 발행 어댑터 | `modules/blog_scheduler_adapter.py:352-355` | `seo["seo_description"]` | **정상 존재**(빈 값 아님, 10/10 확인) |
| Publisher 호출 | `modules/blog_scheduler_adapter.py:357` | `publisher.publish(..., seo, ...)` | seo dict 그대로 전달 |
| Publisher 내부(payload 구성) | `modules/publisher.py:308` | `seo.get("meta_description", "")` | **키 불일치 → 항상 `""` 반환** |
| WP REST payload | `modules/publisher.py:305-311` | `payload["excerpt"]` | `""` |
| WordPress DB(실측) | `wp_posts.post_excerpt`(post 400) | `excerpt.raw` | `''`(실측 확인됨) |

---

## 3. SEO description 품질 (Blog Line이 실제로 사용하는 GOLDEN_10.description 기준)

키 불일치를 걷어내고 "publisher가 seo_description을 정상적으로 읽었다면 어떤 값이 들어갔을 것인가"를 실측했다.

| Sample(slug) | 존재 | 길이 | 내용 | 판정 |
|---|---|---|---|---|
| severance-pay | 있음 | 32자 | "퇴직금 지급 대상, 근로시간 조건, 제외 대상, 계산 방법" — 명사구 나열, 완전한 문장 아님 | WARN |
| weekly-holiday-allowance | 있음 | 23자 | "주휴수당 이용 절차, 계산 예시, 주의사항" | WARN |
| unemployment-benefit | 있음 | 24자 | "실업급여 지급 대상, 핵심 조건, 제외 대상" | WARN |
| four-insurances | 있음 | 24자 | "4대보험 계산 원리, 지급 조건, 계산 예시" | WARN |
| annual-leave-allowance | 있음 | 23자 | "연차수당 이용 절차, 계산 예시, 주의사항" | WARN |
| severance-pay-documents | 있음 | 23자 | "퇴직금 필수 서류, 발급 방법, 제출 기한" | WARN |
| 육아휴직_급여_계산기 | 있음 | 27자 | "육아휴직 급여 지급 대상, 핵심 조건, 계산 방법" | WARN |
| 연말정산_환급액_계산기 | 있음 | 25자 | "연말정산 계산 원리, 입력값 설명, 결과 해석" | WARN |
| unemployment-benefit-howto | 있음 | 24자 | "실업급여 이용 절차, 필요한 정보, 주의사항" | WARN |
| four-insurances-documents | 있음 | 24자 | "4대보험 필수 서류, 발급 방법, 제출 방법" | WARN |

**판정 근거**: 전부 "존재"는 PASS(빈 값 아님, `Case B`가 아님을 확정). 그러나 길이가 일반적인 SEO 메타 설명 권장 범위(한글 기준 약 50~80자)에 크게 못 미치고(23~32자), 형식이 완전한 문장이 아니라 콤마로 구분된 명사구 나열이며 클릭을 유도하는 서술이 없다 — **전부 WARN**(FAIL은 아님: 완전히 비어있거나 무의미한 값은 아니고, 콘텐츠 구성을 정확히 요약하고 있어 "내용 관련성"은 있음).

### 참고 비교: DB(calculators.seo_description, Calculator Line이 실제 AI로 생성한 값)

Blog Line은 이 값을 **전혀 사용하지 않지만**, 비교를 위해 확인했다.

| slug | DB calculators.seo_description(AI 생성) |
|---|---|
| severance-pay | "입사일과 퇴사일만 입력하면 퇴직금을 자동으로 계산해 드립니다. 간편하게 사용하세요!" (완전한 문장, CTA 포함) |
| severance-pay-documents | 위와 동일 값(공유) |
| 그 외 8개 slug | DB에 값 없음(None) |

DB의 AI 생성값(존재하는 2건)은 완전한 문장형이며 SEO 메타 설명으로서 품질이 더 높다. 이는 **Blog Line이 "이미 존재하는 더 나은 소스"를 두고도 참조하지 않고, 별도의(품질이 낮은) GOLDEN_10 하드코딩 값을 사용하고 있다는 구조적 공백**을 보여준다. 단, DB 값도 10건 중 2건만 존재해 완전한 대안은 아니다.

---

## 4. Golden10 확인 — Case 판정

**Case A(단순 publisher 키 불일치 데이터 유실)에 가장 가깝지만, "생성값 = 정상"이라는 전제는 정확히는 "AI 생성값"이 아니라 "개발자 하드코딩값 = 항상 존재함(빈 값 아님)"으로 정정해야 한다.**

- Case B(생성 단계부터 empty)에 해당하지 않음 — `seo["seo_description"]`은 GOLDEN_10 10건 전부 non-empty로 확인됨(§3).
- Case C(pipeline 전달 중 유실)에 해당하지 않음 — `blog_scheduler_adapter.py`가 `seo` dict를 구성해 `publisher.publish()`에 그대로 전달하는 데 유실 지점이 없음(§2 흐름표에서 중간 손실 없이 그대로 전달됨을 확인).
- **Case D(WP payload 구성에서 사라짐)에 해당 — `modules/publisher.py:308`에서 `seo.get("meta_description", "")`로 다른 키를 조회하는 지점이 정확한 유실 지점이다.**

**최종 판정: Case A와 Case D의 경계에 있는 "Publisher 단일 키 불일치"이며, 사용자가 제시한 Case 정의 중에서는 실질적으로 Case A(생성/전달까지는 정상, publisher가 존재하지 않는 키를 읽어 유실)로 확정한다.** 다만 "생성값이 정상"이라는 표현은 "AI가 정상 생성함"이 아니라 "GOLDEN_10에 정의된 고정값이 정상적으로 존재하고 정상적으로 전달됨"으로 정정해서 이해해야 한다.

---

## 5. `meta_description` vs `seo_description` 의미 확인

**두 키는 서로 다른 두 개의 파이프라인에서 유래한, 원래는 각각 유효했던 별개의 컨벤션이다. 무조건 rename하면 안 된다.**

- **`meta_description`**: `modules/planner.py`(M1 Research AI, "STEP 6: SEO 기획", Gemini Flash 기반)의 AI 응답 JSON 스키마에 명시적으로 포함된 표준 키(`SYSTEM_M1` 프롬프트 라인 40). 이 값은 `main.py`(레거시 "블로그자동화 v11.6" 12단계 정책뉴스 자동화 파이프라인, `main.py:251`에서 `publisher.publish(post_id, seo, ...)`로 발행)에서 실제로 사용되며, `main.py:272`에서 `ArticleRepository`에도 "메타설명" 필드로 저장된다.
- **`seo_description`**: `modules/calculator_seo_generator.py:_seo_pair()`(Calculator Line SEO 생성)와 `content/calculator/prompt.py:get_seo_prompt()`(AI 프롬프트 자체가 이 키로 응답하도록 지시)에서 유래한, **이후에 새로 구축된** Calculator/Blog Line의 표준 키. `content/blog/writer.py`, `modules/calculator_reviewer.py`, `modules/calculator_pipeline.py`, `modules/blog_scheduler_adapter.py`, `dashboard.py`, `modules/app_generator.py` 등 현재 활성 코드 대부분이 이 키를 사용한다(전체 검색 결과 30여 개 매칭 중 `seo_description` 사용처가 압도적 다수).
- **레거시(`main.py`) 파이프라인은 여전히 살아있다**: `dashboard.py:75, 395`에서 `import main as _PIPE`/`PIPE`로 import되어 대시보드 UI에서 호출 가능한 상태다 — 완전히 죽은 코드가 아니다.
- **결론**: 두 키는 "과거 리팩터링 과정에서 이름만 바뀐 흔적"이 맞지만, **legacy 쪽(`meta_description`)이 아직 완전히 폐기되지 않고 살아있다.** 따라서 `modules/publisher.py`의 `meta_description` 참조를 `seo_description`으로 단순 치환(rename)하면 **legacy `main.py`+`planner.py` 경로가 반대로 깨진다**(그쪽은 `seo["meta_description"]`만 채우고 `seo["seo_description"]`은 채우지 않으므로).

---

## 6. Publisher 코드 확인

`modules/publisher.py:273-327` (`_wordpress_api`) 기준:

1. **excerpt에 어떤 값을 넣도록 되어 있는가**: `seo.get("meta_description", "")` — 단일 키만 조회, fallback 없음.
2. **WP excerpt와 SEO meta field를 구분하고 있는가**: 구분하지 않는다. WordPress의 네이티브 `excerpt` 필드를 그대로 SEO 메타 설명 용도로 재사용하는 설계이며, Rank Math/Yoast 같은 SEO 플러그인 전용 메타 필드(`rank_math_description`, `_yoast_wpseo_metadesc` 등 커스텀 필드)는 사용하지 않는다.
3. **Rank Math 설치 전/후 어떤 필드가 필요한가**: 현재는 SEO 플러그인이 없으므로(Phase 6 조사 확인) `excerpt`가 유일한 메타 설명 소스다. Rank Math를 설치하면 플러그인이 자체 필드(`rank_math_description`)를 우선 사용하거나 `excerpt`를 폴백으로 사용할 수 있어(플러그인 설정에 따라 다름), `excerpt`가 채워지면 Rank Math 쪽에도 유리하게 작용할 가능성이 있다(Phase 6 보고서에서 이미 언급).
4. **`seo_description`을 읽도록 바꾸면 기존 다른 흐름에 영향을 주는가**: **그렇다.** `main.py`(legacy) → `publisher.publish()` 경로가 `meta_description` 키만 채우므로, 단순 치환 시 legacy 경로의 excerpt가 반대로 비게 된다(§5).

---

## 7. 기존 테스트 확인

- 리포지토리 전체에서 `excerpt`/`meta_description`/`seo_description`을 검색한 결과, **`modules/publisher.py:_wordpress_api()`의 WP REST payload 구성(특히 `excerpt` 필드)을 직접 검증하는 pytest 테스트는 0건**이다.
- 유일하게 매칭된 `tests/test_image_pipeline_p4.py`는 `excerpt="테스트 초안 요약"`을 사용하지만, 이는 `image_pipeline/wordpress_connector.py:connect_image_to_draft()`(별도 draft 생성 함수, `_wordpress_api`와 무관)에 전달되는 값이며 `_wordpress_api()`의 excerpt 로직과 무관하다.
- `test_existing_publisher_compatibility()`(같은 파일)는 `_wp_auth`/`is_wordpress_ready` 인증 헬퍼 재사용만 검증하며 payload 필드는 검사하지 않는다.
- `tests/test_blog_scheduler.py`, `tests/test_blog_schedule_slots.py`(Blog Line 발행 흐름 테스트)에도 `publisher`/`excerpt`/`seo_description`/`meta_description` 관련 assert가 **전혀 없다**.

**왜 현재 버그를 잡지 못했는가**: `_wordpress_api()`가 만드는 WP REST payload의 `excerpt` 필드값을 검증하는 테스트 자체가 애초에 작성된 적이 없기 때문이다. 발행 성공/실패(`status`, `wp_post_id` 등)는 여러 테스트에서 검증되지만, "excerpt에 올바른 SEO 설명이 들어갔는가"라는 관점의 assertion은 존재하지 않는다.

---

## 8. 버그 범위

- [x] **Publisher 단일 키 불일치** ← 1차 확정 원인
- [ ] SEO 생성 단계 문제 — 아니다(값은 항상 존재)
- [ ] Pipeline 전달 문제 — 아니다(중간 유실 없음)
- [ ] WP payload 문제 — Publisher 키 불일치와 동일 지점(중복 표기)
- [x] **복합 문제** ← 부가적으로, Blog Line이 사용하는 `seo_description` 소스(GOLDEN_10 하드코딩값) 자체가 SEO 메타 설명 목적으로 설계되지 않은 짧은 명사구라는 별개의 품질 이슈가 함께 존재함(§3)

---

## 9. 권장 수정 범위 (제안만, 이번 단계에서 실행하지 않음)

**1차(확정 원인) 수정 제안**: `modules/publisher.py:308` — 단순 rename이 아니라 **두 키를 모두 허용하는 fallback**으로 수정하는 것이 legacy(`main.py`+`planner.py`) 경로를 깨뜨리지 않는 안전한 방향이다.

```python
# 예시(제안, 미실행)
"excerpt": seo.get("meta_description") or seo.get("seo_description", ""),
```

이렇게 하면:
- Legacy(`main.py` → `planner.py`, `meta_description` 키만 채움) 경로: 기존과 동일하게 동작(무영향).
- 신규(`blog_scheduler_adapter.py`, `seo_description` 키만 채움) 경로: 처음으로 excerpt가 채워짐(현재 버그 해결).

**2차(품질 이슈) 수정 제안 — 별도 작업으로 분리 권장**: `content/blog/__init__.py`의 `GOLDEN_10[i].description`을 SEO 메타 설명 용도로 재작성(완전한 문장, 50~80자 권장)하거나, Blog Line이 DB의 AI 생성 `seo_description`(존재하는 경우)을 우선 사용하도록 소스를 변경하는 것 — 이는 Golden10 콘텐츠 정의 자체를 건드리는 작업이라 이번 조사 범위를 벗어나며, 별도의 명시적 작업 지시가 필요하다.

---

## 10. Regression 위험

| 영역 | 위험도 | 근거 |
|---|---|---|
| Golden10(콘텐츠 본문) | **LOW** | `article_content`/제목/본문 HTML은 전혀 영향받지 않음. excerpt 필드만 영향 |
| Blog Line | **LOW** | 발행 로직 자체(성공/실패 판정)는 무영향, excerpt 값만 채워짐(빈 값→값 존재로 개선) |
| Calculator Line | **없음(N/A)** | Calculator Pipeline은 이미 `publisher`/WordPress 연동이 완전히 제거된 상태(이전 조사에서 확인됨) — 이 함수 자체를 호출하지 않음 |
| Scheduler | **LOW** | 발행 트리거/스케줄링 로직과 무관, payload 구성 로직만 영향 |
| WP publishing | **MEDIUM** | 신규 발행분부터 `post_excerpt`가 채워지기 시작 — 이미 발행된 Golden10 게시물은 재발행하지 않는 한 자동으로 소급 반영되지 않음(별도 결정 필요) |
| SEO metadata | **MEDIUM** | 값은 채워지지만 §3에서 확인했듯 품질(짧은 명사구)이 낮아, 키만 고치면 "빈 값" → "저품질 값"으로 바뀔 뿐 완전한 해결은 아님(§9 2차 이슈와 연계) |
| excerpt(WP 네이티브 필드) | **MEDIUM** | GeneratePress 등 테마/위젯이 excerpt를 목록에 노출하는 경우 표시 내용이 바뀜(현재는 빈 값이라 표시 안 되거나 auto-excerpt 사용 중일 가능성) |
| Rank Math(향후 설치 시) | **LOW** | excerpt가 채워지면 오히려 Rank Math의 폴백 소스로 유리하게 작용할 가능성 — Phase 6 조사와 일치 |
| **Legacy(`main.py`+`planner.py`)** | **HIGH(단순 rename 시)** / **없음(fallback 방식 시)** | 단순 `meta_description`→`seo_description` 치환은 legacy 경로의 excerpt를 반대로 비게 만든다(§5, §6-4). fallback 방식(§9 제안)으로 수정하면 이 위험은 제거됨 |

---

## Golden10/Repository 보호 확인

```
Golden10 post 수: 10 → 10 (무변경)
Golden10 content(rendered) hash: 조사 시작 전/후 비교 불필요(WordPress 쓰기 자체를 수행하지 않음 — REST GET만 사용)
코드 수정: 0건
WordPress 수정: 0건
DB 수정: 0건
재발행: 0건
플러그인 설치/활성화: 0건
테스트 게시물 생성: 0건
커밋: 0건
```

이번 단계: **원인 확정만 완료 / 수정 0건**.
