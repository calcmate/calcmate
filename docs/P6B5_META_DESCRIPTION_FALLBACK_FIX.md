# P6B-5 — publisher.py meta description 키 불일치 수정 (fallback 방식)

**작업일시:** 2026-08-22
**선행 진단:** [docs/PHASE6B_SEO_DESCRIPTION_BUG_DIAGNOSTIC.md](PHASE6B_SEO_DESCRIPTION_BUG_DIAGNOSTIC.md)
**범위:** P6B-1(데이터 유실 버그) 수정만. P6B-2(SEO description 자체 품질)는 이번 범위 아님.

---

## FINAL VERDICT: **PASS**

---

## 1. 수정 전 코드

`modules/publisher.py:308`
```python
"excerpt": seo.get("meta_description", ""),
```

## 2. 수정 후 코드

`modules/publisher.py:308`
```python
"excerpt": seo.get("meta_description") or seo.get("seo_description", ""),
```
한 줄만 수정. 주변 로직(payload의 다른 필드, `full_content` 조립, 함수 시그니처 등) 전혀 건드리지 않음.

## 3. Legacy 경로와 Blog Line의 함수 공유 여부(STEP1 재확인)

코드로 재확인한 결과, 두 경로가 **정확히 동일한 `publish()` → `_wordpress_api()` 함수를 공유**함을 확정했다:

```
main.py:251           pub_result = publisher.publish(post_id, seo, final_html, image_urls, pub_cfg)
                       (seo는 modules/planner.py:SYSTEM_M1이 "meta_description" 키로 생성)

blog_scheduler_adapter.py:357
                       pub_result = publisher.publish(post_id, seo, article, {}, cfg)
                       (seo는 gc.description으로 "seo_description" 키만 채움)

publisher.py:69-92    def publish(...): ... res = _wordpress_api(seo_data, html_body, wp_image_urls, cfg)
publisher.py:305-311  payload = {..., "excerpt": seo.get("meta_description") or seo.get("seo_description", ""), ...}
```
두 경로 모두 `_wordpress_api()`를 거치므로, fallback 방식(단순 rename이 아닌)이 반드시 필요하다는 선행 진단(PHASE6B)의 결론이 재확인됐다.

## 4. WordPress payload 필드명 확인 결과

`payload["excerpt"]`는 WordPress REST API(`POST /wp-json/wp/v2/posts`)의 **코어 네이티브 `excerpt` 파라미터**이며, Yoast/Rank Math 전용 커스텀 메타 필드(`_yoast_wpseo_metadesc`, `rank_math_description` 등)가 아니다(선행 진단과 동일 결론, 이번 STEP1에서 코드 재확인으로 재검증).

## 5. 테스트 결과 (Case A~D + payload 테스트)

`tests/test_publisher_seo_description_fallback.py` 신규 6개, `_wordpress_api()`를 `requests.post`만 mock하여 실제 네트워크 호출 없이 payload를 캡처하는 방식으로 작성:

```
test_case_a_legacy_meta_description_preserved            PASSED  (meta_description 있으면 그대로 사용)
test_case_b_blog_seo_description_used_when_no_meta_description  PASSED  (없으면 seo_description 사용)
test_case_c_neither_key_present_returns_empty             PASSED  (둘 다 없으면 "", 예외 없음)
test_case_d_empty_meta_description_falls_back_to_seo_description PASSED  (빈 문자열은 없는 것으로 취급)
test_payload_excerpt_field_is_wordpress_native_field       PASSED  (excerpt 필드로 정확히 전달, title은 무영향)
test_payload_no_network_call_made_beyond_mocked_post       PASSED  (실제 API 호출 0건, mock 1회만 호출됨)

6 passed in 1.44s
```

## 6. 회귀 테스트 결과

```
수정 전(baseline): 985 passed, 9 failed, 3 skipped (166.99s)
수정 후          : 991 passed, 9 failed, 3 skipped (151.14s)
```
991 = 985(기존) + 6(신규 fallback 테스트) — 정확히 일치. 9 failed는 전부 기존과 동일한 `ModuleNotFoundError: No module named 'cairosvg'`(image_pipeline 계열, 환경 문제, 무관). **신규 실패 0건.**

## 7. Golden 10 영향 확인 결과

```
비교 대상 11건(Golden10 397~406 + 이전 세션 테스트 게시물 409) 전부:
  content(rendered) hash: 작업 전/후 100% 동일
  status: 전부 publish 유지
```
이번 작업은 코드 수정 + 로컬 pytest 실행만 수행했고 실제 WordPress 재발행을 하지 않았으므로 당연한 결과다. Golden10의 실제 WordPress상 description(excerpt)도 재발행하지 않았으므로 그대로다(변경 없음).

## 8. Calculator 영향 확인 결과

```
modules/calculator_pipeline.py: 이번 세션 diff 0(전혀 편집하지 않음)
Calculator DB(calculators 테이블): 접촉 없음(발행/재발행을 수행하지 않아 DB 쓰기 자체가 발생하지 않음)
```

## 9. Repository 변경 범위

```
git diff --stat modules/publisher.py   → 1 file changed, 1 insertion(+), 1 deletion(-)
신규 파일                              → tests/test_publisher_seo_description_fallback.py (1개)
```
변경 파일이 지시받은 범위(`publisher.py` 해당 함수 + 신규 테스트 파일)로 정확히 한정됨을 확인했다.

## 10. P6B-2(SEO description 품질 개선)로 분리된 사항

이번 수정은 `excerpt`에 값이 **채워지도록** 만들 뿐, 그 값(`GOLDEN_10[i].description`, 23~32자 명사구 나열)의 **품질**은 전혀 개선하지 않는다. 선행 진단(PHASE6B §3, §9-2차)에서 이미 지적한 대로, Blog Line이 채우는 `seo_description` 자체를 SEO 메타 설명에 적합한 완전한 문장으로 재작성할지, DB의 AI 생성값을 우선 사용하도록 소스를 바꿀지는 **별도 작업(P6B-2)으로 남는다.** 이번 단계에서는 건드리지 않았다.

## 11. 실제 WordPress 재발행 여부

**수행하지 않았다(0건).** 이번 수정은 코드 레벨 변경 + mock 기반 단위테스트로만 검증했다. 따라서 이미 발행된 Golden10 게시물들의 WordPress상 실제 `excerpt` 값은 이번 작업으로 전혀 바뀌지 않는다(§7과 동일 결론). 향후 새로 발행되는 글부터 이 수정이 적용된다. 기존 게시물에 소급 반영하려면 별도의 재발행 작업(및 그에 따른 Golden10 보호 절차)이 필요하며, 이는 이번 지시서에서도 명시적으로 금지된 범위였다.

## 12. Rank Math 설치 여부

수행하지 않았다(0건). Phase 6 조사 이후 어떤 플러그인도 설치/활성화하지 않았다.

---

## STEP 9 — 결과표

| 항목 | 결과 |
|---|---|
| Legacy meta_description 경로 보존 | PASS |
| Blog seo_description 정상 fallback | PASS |
| Case A~D 테스트 | PASS(4/4) |
| payload 필드 정상 확인 | PASS |
| 회귀 테스트(985+ 유지) | PASS(991) |
| 신규 실패 | 0 |
| Golden 10 무변경 | PASS |
| Calculator 무영향 | PASS |
| 실제 WP 재발행 여부 | 0(안 함, 정상) |
| Rank Math 설치 여부 | 0(안 함, 정상) |
| Repository 변경 범위 | publisher.py(1줄) + 테스트 1개 파일만(초과 없음) |

---

## 최종 판정

```
Legacy 경로 보존           PASS
Blog Line fallback 정상    PASS
Case A~D                   4/4 PASS
Payload 필드 검증          PASS
Regression 신규 실패       0
Golden10 무변경             PASS
Calculator 무영향           PASS
WP 재발행                  0(범위 밖, 미수행)
Rank Math 설치             0(범위 밖, 미수행)
Repository 변경 범위        지시 범위 내로 한정
```

**FINAL VERDICT: PASS**
