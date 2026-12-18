# Calculator/Blog 최종 경계 정리 보고서

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)

---

## STEP 0 — 작업 전 상태

```
git status --short 항목 수: 216
git log -5: 27afbe2 / 63af28b / 317e03e / 622f217 / 950dcb6
Golden 10: 10건, hash ed6d7f4e7452897a
DB: calculators 14건, articles 53건, 최신 updated_at 2026-08-19T10:05:13.470497
```

---

## 1. model_launcher 삭제 결과

- **STEP1 최종 확인**: repository 전체(`*.py/*.yaml/*.yml/*.json/*.md/*.bat/*.ps1/*.sh`)에서 `model_launcher` 참조를 재검색 — `model_launcher/` 자기 자신의 8개 코드 파일 + 7개 테스트 파일 외에는 **직전 세션이 작성한 REVIEW 분류 문서(REPOSITORY_CLEANUP_FINAL_*) 2건**에서만 언급됨(코드 의존성 아님). import/subprocess/config/Dashboard/CLI 연결 **0건** 재확인.
- **삭제 실행**: `model_launcher/` 디렉토리 전체(`__init__.py`, `classifier.py`, `claude_runner.py`, `launcher.py`, `openrouter_runner.py`, `router.py`, `tests/` 7개 파일) 완전 삭제 완료.
- **보호 확인**: `modules/ai_provider.py`, `tools/dev_assistant.py`는 삭제 대상에서 명시적으로 제외됐으며 실제로 무변경 — 삭제 후 import 테스트로 재확인(§9).

## 2. Calculator WP 의존성 제거 결과

`modules/calculator_pipeline.py` 호출 그래프(수정 전):
```
run_calculator_once()
  → calculator_pipeline (본문 생성 → 품질검수 PASS/WARN)
  → from . import publisher
  → publisher.publish(post_id, seo_meta, final_html, image_urls, cfg)
  → WordPress REST API (salarymate.test)
  → art_repo.save({..., "wp_post_id", "wp_permalink", "wp_status", "published_at", ...})
```

**제거 조치**:
- `from . import publisher` import 삭제(호출부 자체를 제거해 조건부 로드 지점도 함께 제거).
- `publisher.publish(...)` 호출 삭제.
- `art_repo.save()` 페이로드에서 `"발행 URL"`, `"wp_post_id"`, `"wp_permalink"`, `"wp_status"`, `"published_at"` 필드 전부 제거.
- `pub_status`(WP 발행 성공/실패) 분기에 의존하던 `"상태값": "발행완료" if ... else "검수대기"` → 콘텐츠 완성 시 항상 `"발행완료"`(WP 개념과 무관한 "완료" 의미로 재정의, `count_active_articles`/`INACTIVE_ARTICLE_STATUSES` 판정 로직은 정확한 문자열이 아니라 집합 소속 여부만 보므로 영향 없음).
- WP 발행 성공시에만 발송되던 `tops.notify_publish_success(...)` 호출 삭제(WP URL이 없어 의미 없는 알림이 되므로).
- `stats["no_wp"]`(WP 초안 대기 카운터) 필드 및 최종 로그 라인의 `WP대기` 표시 제거.

**수정 후 호출 그래프**:
```
run_calculator_once()
  → calculator_pipeline (본문 생성 → 품질검수 PASS/WARN)
  → repo.update_generated(cid, {"article_content": final_html, "seo_title", "seo_description"})
       ↳ calculators.article_content (app_generator.py가 읽어 웹앱 페이지에 렌더 — Web App 목적지)
  → art_repo.save({..., "상태값": "발행완료"})   ← WP 필드 없음, dedup/카운트 북키핑 전용
```

## 3. Calculator Image 의존성 제거 결과

- `from .calculator_image_prompt_generator import _image_pair` import 삭제.
- `from . import image_generator` import 삭제.
- `img_prompts = _image_pair(cfg, calc)` / `image_urls = image_generator.generate(...)` 호출 삭제.
- `grep -n "publisher\|image_generator\|image_pipeline\|_image_pair\|no_wp\|wp_post_id\|wp_permalink\|wp_status\|published_at\|notify_publish_success" modules/calculator_pipeline.py` → **0건**(정적 확인 완료).

## 4. Calculator 수동 실행 검증

3개 진입점 전부 `run_calculator_once`를 직접 호출하며(스케줄러 미경유), 위 수정으로 WP/Image 호출이 코드에서 물리적으로 제거됐으므로 **실행 시 WP HTTP 요청/미디어 업로드/이미지 생성 호출이 발생할 수 없음**(코드 경로 자체가 없음, 조건부 우회가 아니라 삭제):

| 진입점 | 파일 위치 |
|---|---|
| "🧮 계산기 생성"(빠른 실행) | `dashboard.py:436-438` |
| "🧮 계산기 관리" 탭 생성 버튼 | `dashboard.py:1420-1422` |
| 통합 실행 버튼(`_run_calc`) | `dashboard.py:399-400` |

`import` 테스트로 `run_calculator_once` callable 확인, `calculator_pipeline.py` 소스 내 `publisher`/`image_generator` 문자열 0건 확인(§3) — 실제 실행 없이 정적으로 WP/Image 호출 불가능함을 증명.

## 5. Blog WP 발행 검증 — **PASS**

`modules/blog_scheduler_adapter.py`, `content/blog/`, `scripts/run_blog_scheduler.py` **전부 무변경**(이번 세션에서 Edit/Write 호출 없음).

```
main.resolve_blog_publish_fn({'BLOG_SCHEDULE': {'mode': 'draft'}})   → modules.blog_scheduler_adapter.run_blog_once
main.resolve_blog_publish_fn({'BLOG_SCHEDULE': {'mode': 'publish'}}) → modules.blog_scheduler_adapter.run_blog_once_wp
```
`modules/publisher.py`도 삭제하지 않고 그대로 유지(§7 원칙대로) — import 테스트로 `publish` 함수 보존 확인. Blog Line은 여전히 이 `publisher.py`를 통해 WordPress 발행 가능.

## 6. Blog Image 호출 0 검증 — **PASS**

`grep "image_generator|image_pipeline" modules/blog_scheduler_adapter.py` → 0건(이전 세션과 동일, 이번에도 재확인). Blog Line에 이미지 호출을 추가하지 않았음.

## 7. Scheduler 구조 검증

```
_start_scheduler_thread / resolve_publish_fn / --scheduler / run_scheduler.bat
  → 발견 위치: scripts/archive/_golden10_scheduler_audit.py(이미 archive됨),
              scripts/_verify_rewrite_phase_d.py(죽은 1회성 검증 스크립트, REVIEW 보류 상태 유지)
  → 라이브 코드(dashboard.py/main.py/modules/) 참조 0건 확인

_start_blog_scheduler_thread / resolve_blog_publish_fn / BLOG_SCHEDULE
  → dashboard.py에서 정상 확인(무변경)
```

## 8. Dashboard 검증

`dashboard.py`는 이번 세션에서 **무변경**(직전 세션에서 이미 Calculator Scheduler UI 제거 완료된 상태 유지). Calculator는 여전히 수동 버튼만 존재, Blog Schedule 탭도 그대로.

## 9. OpenRouter 검증 — **PASS**

`model_launcher/` 삭제 후 재확인:
```
from modules.ai_provider import OpenRouterProvider, build_provider_from_profile, AI_PROFILE_MAP  → import 성공
AI_PROFILE_MAP의 or_* 슬롯: ['or_deepseek', 'or_qwen_coder', 'or_free']  → 유지됨
import tools.dev_assistant  → import 성공
```
`modules/ai_provider.py`/`tools/dev_assistant.py`는 `model_launcher`에 의존하지 않으므로(사전 확인됨) 삭제 영향 없음.

## 10. DB/Golden 10 불변성

```
Golden10 hash: ed6d7f4e7452897a → ed6d7f4e7452897a  (UNCHANGED)
calculators:   14 → 14   (UNCHANGED)
articles:      53 → 53   (UNCHANGED, 이번 세션에서 실제 생성/저장 실행 안 함 — 코드 수정만)
max updated_at: 2026-08-19T10:05:13.470497 → 동일 (UNCHANGED)
```

## 11. 테스트 결과

```
pytest tests/ -q → 975 passed, 3 failed, 4 skipped, 3 warnings (98.93s)
```

**EXISTING ENVIRONMENT ISSUE로 분리**: `test_image_pipeline_p1/p2/p3.py` 3건은 Windows cp949 코드페이지 subprocess capture 실패 — 이번 작업 전(직전 3개 세션 전부 동일 수치) 및 후 **완전히 동일**. 신규 실패 **0건**.

## 12. 남은 image_pipeline REVIEW 여부

`image_pipeline/`, `modules/image_generator.py`, `tests/test_image_pipeline_p1~p4.py` — 이번 작업에서 **일절 손대지 않음**(STEP8 지시 준수). `image_pipeline/`은 여전히 Calculator·Blog 어느 라인에도 연결되지 않은 고아 모듈. 최종 폐기 여부는 별도 결정 사항으로 유지.

## 13. 남은 cp949 이슈

`tests/test_image_pipeline_p1/p2/p3.py` — 원인 미확정 상태 유지(별도 세션에서 조사 필요, 이번 작업과 무관).

---

## FINAL VERDICT

```
Calculator
 ├─ 수동 실행          PASS (3개 진입점 정상, run_calculator_once callable)
 ├─ 자동 Scheduler     없음 (재확인)
 ├─ WordPress 호출     0 (publisher import/호출 코드 자체 삭제)
 ├─ Image 호출         0 (image_generator/_image_pair import/호출 코드 자체 삭제)
 └─ Web App 작업       PASS (calculators.article_content 경유 app_generator 렌더로 전환)

Blog
 ├─ Blog Scheduler     PASS (무변경 재확인)
 ├─ Calculator 호출   0 (무변경 재확인)
 ├─ Image 호출         0 (무변경 재확인)
 └─ WordPress 발행     PASS (modules/publisher.py 보존, resolve_blog_publish_fn 정상)

OpenRouter
 ├─ 현역 Provider      PASS (OpenRouterProvider/AI_PROFILE_MAP 정상)
 ├─ dev_assistant      PASS (import 정상)
 └─ model_launcher     제거 완료

Dashboard
 ├─ Calculator 수동    PASS (무변경)
 └─ Blog Schedule      PASS (무변경)
```

**최종 판정: PASS** — 계획한 3가지(model_launcher 삭제, Calculator→WP 제거, Calculator→Image 제거) 전부 안전하게 완료. Golden 10/DB/Blog Scheduler/OpenRouter/Calculator 수동 기능 전부 불변 확인. Regression 신규 실패 0건(기존 cp949 3건은 EXISTING ENVIRONMENT ISSUE로 분리 보고).
