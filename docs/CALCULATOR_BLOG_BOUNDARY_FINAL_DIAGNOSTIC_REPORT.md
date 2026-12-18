# Calculator Line 외부 의존성 전수 진단 보고서

**작업일시:** 2026-08-22
**진단 유형:** DIAGNOSTIC ONLY (코드/설정/DB/Git 변경 없음)
**HEAD:** `27afbe2afed1523fbb1a76dde712f7e81bf610fa` (branch: `master`)

---

## STEP 0 — 작업 전 상태 보존

```
git status --short   → 다수의 M/D/?? 항목 (이전 세션들의 미커밋 작업, 본 진단에서 생성/수정 없음)
git branch --show-current → master
git rev-parse HEAD        → 27afbe2afed1523fbb1a76dde712f7e81bf610fa
```

보존 대상 파일(전부 READ ONLY로 열람, 수정 없음): `modules/calculator_pipeline.py`(M, uncommitted), `modules/blog_scheduler_adapter.py`(??, untracked), `modules/scheduler.py`(M, uncommitted), `main.py`(M, uncommitted), `dashboard.py`(M, uncommitted), `config/config.yaml`(M, uncommitted). `config/secrets.yaml`은 gitignore 대상이라 git status에 안 잡힘(존재 여부만 확인, 내용 미열람).

---

## STEP 1 — Calculator Scheduler 실제 진입점 추적

| # | 질문 | 답 |
|---|------|-----|
| 1 | 실제 진입점 | `dashboard.py:_start_scheduler_thread()` (스레드명 `scheduler-loop`), CLI는 `main.py --scheduler` |
| 2 | 실제 callback | `main.resolve_publish_fn(cfg)` → `PUBLISH_MODE=calculator`(기본)일 때 `modules.calculator_pipeline.run_calculator_once` |
| 3 | `run_calculator_once()` 호출되는가 | **PASS** — `run_scheduler_loop(cfg, resolve_publish_fn(cfg))` → `execute_due_post` → `run_once_fn(cfg, max_count=1)` 경유로 확정 호출 |
| 4 | Calculator Pipeline 최종 출력 | `final_html`(계산기 위젯 CTA 삽입된 HTML) + `image_urls`(썸네일/본문 이미지) → `publisher.publish()`로 WordPress에 전달, `art_repo.save()`로 DB(`articles`) 저장 |
| 5 | 웹앱 배포 연결 함수 | `calculator_pipeline.py:424`의 `from .app_generator import generate_calculator, render_inline_calculator` — 이 위젯은 WP 본문에 **삽입**되는 용도로만 쓰이고 있고, 별도의 "정적 웹앱 배포"(`app_factory.py`/`app_generator.generate_calculator` 파일 저장 경로)는 calculator_pipeline이 아니라 **대시보드의 App Factory 탭에서 별도로 트리거**됨(스케줄러 경로 밖) |

**핵심 발견**: Calculator Scheduler가 최종적으로 도달하는 곳은 "웹앱"이 아니라 **WordPress 본문(계산기 위젯을 삽입한 블로그 글)**이다. 순수 "웹앱 배포"(정적 파일 생성)는 스케줄러와 무관한 별도 수동 경로.

---

## STEP 2 — Calculator → WordPress 전수 추적

`modules/calculator_pipeline.py` 전체 스캔 결과:

```python
# Line 26  (모듈 최상단, 무조건 로드)
from . import image_generator

# Line 547 (run_calculator_once 내부, PASS/WARN 발행 분기, 조건부이나 정상 경로에서 항상 실행)
from . import publisher  # WP 발행 시점에만 로드(계산기앱 라인과 분리)

# Line 549-554
img_prompts = _image_pair(cfg, calc)
image_urls = image_generator.generate(post_id, {...}, cfg)

# Line 556-562
pub = publisher.publish(post_id, {...}, final_html, image_urls, cfg)
```

**구조 확인됨**:
```
run_calculator_once()
    ↓
calculator_pipeline (본문 생성 + 품질검수 PASS/WARN)
    ↓
image_generator.generate()   ← 이미지 생성 (무조건 실행)
    ↓
publisher.publish()          ← WordPress REST API 발행 (무조건 실행)
    ↓
art_repo.save()               ← DB 저장(articles 테이블)
```

`requests.post`/`wp-json`/`wp/v2` 등은 `modules/publisher.py` 내부에만 있고 `calculator_pipeline.py`는 `publisher.publish()`를 통해서만 간접 호출 — 직접 HTTP 호출 없음. `blog_scheduler_adapter`/`content.blog`/`GOLDEN_10` 문자열은 `calculator_pipeline.py`에 **주석 1건**(line 221, "V2 블로그 엔진용으로 content/blog/에 예약됨")만 존재 — import/호출 없음.

**결론: Calculator → WordPress 발행 경로 실재 확인 (무조건 실행, 조건분기 없음, PASS/FAIL 아님 — 명백히 존재)**

---

## STEP 3 — Calculator → Blog 의존성 검사

| 검사 | 결과 | 근거 |
|---|---|---|
| Blog module import | **PASS**(의존성 없음) | `calculator_pipeline.py` 전체에 `modules.blog*`/`content.blog*` import 0건 |
| Blog function call | **PASS** | `run_blog_once`/`run_blog_once_wp`/`blog_scheduler_adapter` 호출 0건 |
| Golden 10 접근 | **PASS** | `GOLDEN_10` 문자열 0건 |
| Blog schedule 접근 | **PASS** | `BLOG_SCHEDULE`/`data/schedule/blog` 참조 0건 |
| Blog lock 접근 | **PASS** | 동일 |

Calculator Line은 Blog 관련 어떤 것도 참조하지 않음 — **완전 격리 확인**.

---

## STEP 4 — Calculator → Image 의존성 검사

`calculator_pipeline.py:549-554`:
```python
img_prompts = _image_pair(cfg, calc)   # modules/calculator_image_prompt_generator.py
image_urls = image_generator.generate(post_id, {
    **seo,
    "image_prompt_thumbnail": img_prompts.get("thumbnail", ""),
    "image_prompt_body": img_prompts.get("body", ""),
}, cfg)
```
그리고 이 `image_urls`는 즉시:
```python
pub = publisher.publish(post_id, {..., "alt_thumbnail": f"{calc_name} 썸네일 이미지",
                         "alt_body_image": f"{calc_name} 계산 원리 설명 이미지"}, final_html, image_urls, cfg)
```
로 **WordPress 발행 함수에 그대로 전달**된다.

**판정**:
- **A. 계산기 웹앱 자체에 필요한 이미지인가?** → **아니오**. `modules/app_generator.py`(계산기 위젯/정적앱 생성기, `generate_calculator`/`render_inline_calculator`)를 전수 검색한 결과 `image_generator`/`image_prompt` 참조 **0건**. 계산기 위젯은 순수 HTML/CSS/JS이며 AI 이미지가 필요 없음.
- **B. 블로그 콘텐츠용 이미지인가?** → 개념적으로 유사하지만 이 경로는 Blog Line(`blog_scheduler_adapter.py`)이 아니라 **Calculator Line 내부에서 직접 생성**됨.
- **C. WordPress 발행의 부산물인가?** → **예, 명백히 그렇다.** 변수명 자체가 `alt_thumbnail`/`alt_body_image`이고, 생성 직후 바로 `publisher.publish()`의 인자로만 쓰이며, 계산기 위젯(HTML)이나 DB(calculators 테이블)의 다른 어디에도 저장/참조되지 않는다.

**결론: Calculator Line의 이미지 생성은 100% WordPress 발행용 부산물(C)이며, "계산기 웹앱" 최종 목적지와는 무관하다. → DESIGN REVIEW 대상.**

(참고: 저장소에 별도의 `image_pipeline/` 패키지(untracked, `pipeline.py`/`wordpress_connector.py`/`content_connector.py`)가 존재하나, `calculator_pipeline.py`·`blog_scheduler_adapter.py` 어느 쪽에서도 import되지 않음 — 현재 두 Line 어디에도 연결되지 않은 고아 모듈. `scripts/_p4_wp_e2e.py`, `tests/test_image_pipeline_p1~p4.py`에서만 참조.)

---

## STEP 5 — Calculator 최종 목적지 추적

```
Calculator Scheduler
    ↓
run_calculator_once()
    ↓
Calculator Pipeline (키워드 선정 → SEO/FAQ 생성 → writer → 품질게이트 → 계산기 위젯 삽입)
    ↓
[실제 출력] final_html(위젯 삽입된 블로그형 HTML) + image_urls(썸네일/본문 이미지)
    ↓
[실제 최종 목적지] publisher.publish() → WordPress(salarymate.test) 포스트 + art_repo.save() → articles 테이블(DB)
```

**최종 설계("Calculator Line → 웹앱")와 현재 코드의 일치 여부: 불일치.**
Calculator Line의 실제 최종 목적지는 "웹앱"이 아니라 **"WordPress 포스트(계산기 위젯이 삽입된 SEO 블로그 글)"**다. 순수 "웹앱 정적 배포"는 이 파이프라인의 산출물이 아니라, 대시보드 App Factory 탭에서 계산기 저장 시 `app_generator.generate_calculator()`가 파일로 저장하는 별도 경로(스케줄러와 무관, 수동 트리거)다.

---

## STEP 6 — Blog Line 독립성 재확인

`modules/blog_scheduler_adapter.py` 전체(424줄) 정독 결과:

| 검사 | 결과 | 근거 |
|---|---|---|
| Calculator Pipeline import | **PASS(=0건)** | `run_calculator_once`는 docstring 주석(line 290, "동일 시그니처") 1건뿐, import/호출 없음 |
| Calculator DB write | **PASS(=0건)** | `_load_calculator()`가 `sqlite3.connect` 후 `SELECT * FROM calculators WHERE slug=?` 1건만 수행, `INSERT`/`UPDATE`/`DELETE`/`commit` 검색 결과 0건 |
| Calculator Scheduler 호출 | **PASS(=0건)** | `_start_scheduler_thread`/`resolve_publish_fn` 참조 없음 |
| Image Pipeline 호출 | **PASS(=0건)** | `image_generator`/`image_pipeline` 문자열 검색 결과 0건 |
| Blog 전용 schedule 사용 | **PASS** | `modules/scheduler.py:_schedule_dir()`가 `cfg["scheduler_line"]=="blog"`일 때 `data/schedule/blog/` 사용(코드 확인됨), 단 실제 디렉토리는 아직 미생성(한 번도 실행 안 됨) |
| Blog 전용 lock 사용 | **PASS** | 동일 `_schedule_dir()` 경유, calculator와 물리적으로 다른 경로 |
| Blog 전용 history 사용 | **PASS** | `data/schedule/blog/history.jsonl` 경로(코드 기준, 미생성) |
| WP 호출은 publish mode에서만 | **PASS** | `run_blog_once`(mode=draft)는 WP 호출 0건(격리 출력만), `run_blog_once_wp`(mode=publish)만 `publisher.publish()` 호출 |

**Blog Line은 설계대로 완전히 격리되어 있음. 확인.**

---

## STEP 7 — 양방향 교차 호출 검사

| 호출 방향 | 허용 여부 | 실제 결과 |
|---|---|---|
| Calculator → Blog | ❌ | **PASS**(호출 없음, 주석 1건뿐) |
| Calculator → WordPress | ❌ | **FAIL**(실제로 `publisher.publish()` 무조건 호출됨) |
| Calculator → Image Pipeline | 설계 확인 필요 | **FAIL**(호출됨, 단 WP 발행용 부산물 — STEP4 참고, DESIGN REVIEW) |
| Blog → Calculator | ❌ | **PASS**(주석뿐, 실제 호출 없음) |
| Blog → Calculator DB | ❌ | **PASS**(SELECT 읽기 전용만, write 0건) |
| Blog → Image Pipeline | ❌ | **PASS**(참조 0건) |
| Blog → WordPress | ✅ | **PASS**(mode=publish일 때만 의도대로 호출) |
| Calculator Scheduler → Blog Scheduler | ❌ | **PASS**(dashboard.py 두 `_start_*_thread` 함수 완전 분리, 상호 참조 없음) |
| Blog Scheduler → Calculator Scheduler | ❌ | **PASS**(동일) |

---

## STEP 8 — Scheduler 리소스 격리

```
Calculator:
  data/schedule/today_schedule.json   ← 존재(2026-08-20 최종 갱신)
  data/schedule/history.jsonl         ← 존재(2026-06 ~ 2026-08-20 이력 누적)
  data/schedule/scheduler.lock        ← 미존재(현재 실행 중 아님)

Blog:
  data/schedule/blog/                 ← 디렉토리 자체가 아직 미생성(한 번도 실행 안 됨)
```

`_schedule_dir(cfg)`가 `cfg["scheduler_line"]`으로 물리 경로를 완전히 분기하므로, 두 라인이 같은 파일을 공유할 코드 경로 자체가 없음. lock/schedule/history 공유 없음, `scheduler_line` 혼용 코드 없음(dashboard.py에서 Calculator는 `"calculator"`, Blog는 `"blog"`로 하드코딩 후 각자의 cfg 사본에 세팅) — **격리 확인**.

---

## STEP 9 — Dashboard 연결 확인

`dashboard.py`(uncommitted 워킹트리 기준):

| 항목 | Calculator | Blog |
|---|---|---|
| ON/OFF | `PUBLISH_SCHEDULE.enabled` | `BLOG_SCHEDULE.enabled` (별도 키) |
| 발행 건수 | `DAILY_POST_COUNT` | `BLOG_SCHEDULE.publish_slots` 개수 |
| 발행 시간 | `PUBLISH_SCHEDULE.weekday/weekend` | `BLOG_SCHEDULE.publish_slots` |
| 실행 상태 | `scheduler-loop` thread alive 체크 | `blog-scheduler-loop` thread alive 체크(별도 변수 `_blog_alive`) |
| 마지막/다음 실행 | `SCH.summarize(sched)` (Calculator schedule dir) | 현재 UI 코드상 Blog 전용 summarize 호출은 미구현(설정 패널만 존재, 실행 KPI 표시는 아직 없음) |

**Calculator OFF → Blog 영향**: 코드상 두 `if` 게이트가 완전히 다른 config 키(`PUBLISH_SCHEDULE.enabled` vs `BLOG_SCHEDULE.enabled`)를 참조하므로 **PASS**(영향 없음).
**Blog OFF → Calculator 영향**: 동일 이유로 **PASS**.

이번 단계에서 실제 스케줄러를 ON 하지 않았음(둘 다 현재 `enabled: false` 상태를 그대로 유지, 조회만 함).

---

## STEP 10 — 실제 실행 없이 side-effect 경로 검증(정적 코드 분석)

실제 실행(WordPress publish/AI 생성/DB write)은 금지 사항이므로, **코드를 정독하여 호출 그래프로 검증**(동적 실행 없음):

**Calculator**: `run_scheduler_loop` → `execute_due_post` → `run_once_fn(cfg, max_count=1)` = `run_calculator_once` → (내부에서) `image_generator.generate()` 호출 **경로 존재 확인**, `publisher.publish()` 호출 **경로 존재 확인**, Blog 관련 호출 **경로 없음 확인**.

**Blog**: `run_scheduler_loop` → `execute_due_post` → `run_once_fn` = `resolve_blog_publish_fn(cfg)`의 반환값 — mode=draft면 `run_blog_once`(Calculator 호출 없음/Image 호출 없음/WP 호출 없음, 코드 확인), mode=publish면 `run_blog_once_wp`(WP만 호출, Calculator/Image 호출 없음, 코드 확인).

정적 분석 결과는 STEP 2~7과 동일 — 실제 실행 없이도 import 그래프와 함수 본문 전수 검토로 결론이 명확히 도출됨.

---

## STEP 11 — 현재 구조와 최종 설계 비교

### 판정: **B — 구조는 분리됐지만 Calculator에 불필요한 WP 의존성이 남아 있음**

```
Calculator
  → Calculator Pipeline
  → image_generator.generate()   (modules/calculator_pipeline.py:550)
  → publisher.publish()          (modules/calculator_pipeline.py:556)
  → WordPress (salarymate.test)
```

정확한 파일/라인: `modules/calculator_pipeline.py:26`(import), `:547`(import), `:549-554`(image 호출), `:556-562`(publish 호출). Blog/Calculator 간 실제 교차 호출(C)은 **발견되지 않음** — Blog Line은 설계대로 완전 격리됨.

수정은 하지 않았으며, 정확한 위치만 보고함.

---

## STEP 12 — Regression

```
pytest tests/ -q
→ 975 passed, 3 failed, 4 skipped, 3 warnings in 107.37s
```

| 실패 테스트 | 에러 | 이번 진단과 관련성 | 기존 문제 여부 |
|---|---|---|---|
| `tests/test_image_pipeline_p1.py::test_cli_has_raw_assets_flag` | `TypeError: argument of type 'NoneType' is not iterable` (subprocess stdout이 None) | **무관** — 이번 진단은 조회만 수행, 이 파일을 건드리지 않음 | **기존 문제**(원인: Windows 콘솔 cp949 코드페이지에서 subprocess stdout capture 실패로 추정, 별도 검증 필요) |
| `tests/test_image_pipeline_p2.py::test_cli_has_generate_and_existing_flags` | 동일 | 무관 | 기존 문제 |
| `tests/test_image_pipeline_p3.py::test_content_connector_cli_help` | 동일 | 무관 | 기존 문제 |

세 실패 모두 STEP4에서 언급한 고아 모듈 `image_pipeline/`의 CLI `--help` subprocess 테스트이며, 이번 세션의 Calculator/Blog 경계 진단과 인과관계 없음(코드 무변경 상태에서 조회만 했음에도 재현되는 환경성 이슈).

**Baseline(978 passed, 4 skipped) 대비**: 총합 978(=975+3)로 테스트 개수는 일치하나, 3건이 pass에서 fail로 이동 — 억지로 PASS 처리하지 않고 있는 그대로 보고함.

---

## STEP 13 — pytest 위험 요소 확인

```
pytest 전체 탐색 위험: WARN
```

정적 분석 근거: `scripts/test_draft_verify.py`를 직접 열람한 결과, **모듈 최상단(전역 스코프)에 `if __name__ == "__main__":` 가드 없이** 다음 코드가 존재함:
```python
from modules.calculator_pipeline import run_calculator_once
cfg = load_config()
...
result = run_calculator_once(cfg, max_count=1, only_cid=JUHYU_CID,
                              allow_duplicate=True, skip_quality=False)
```
파일명이 `test_`로 시작하여 pytest 기본 discovery(`test_*.py`) 패턴에 매칭되며, pytest는 테스트 함수 수집을 위해 파일을 **import**하는데 이 파일은 import 시점에 곧바로 실제 파이프라인(`run_calculator_once`, 실 AI 호출 포함)을 실행한다. 이는 이전 세션에서 **실제로 재현되어 확인된 사실**(2026-08-22 앞선 진단 중 `pytest -s` 전체 스캔 시 실제 AI API 호출이 약 2분간 발생, 단 품질게이트 REWRITE 한도 초과로 발행/DB저장/WP호출은 없었음 — DB `updated_at` 대조로 무변경 확인됨). 이번 진단에서는 안전을 위해 **재현하지 않고** 코드 열람만으로 위험을 재확인함.

```
pytest tests/:  975 passed, 3 failed, 4 skipped, 3 warnings (107.37s) — 안전(scripts/ 미포함)
pytest 전체 (repo root, `pytest .`/`pytest -q`):  실행 안 함(WARN 확정된 상태에서 재실행은 불필요한 AI 비용 리스크로 판단, 안전을 위해 회피)
```

---

## 발견된 문제

1. `modules/calculator_pipeline.py:550,556` — Calculator Line이 `image_generator.generate()`/`publisher.publish()`를 무조건 호출 → 최종 설계("Calculator→웹앱")와 불일치. WP 발행에 쓰이는 이미지(썸네일/본문)는 계산기 웹앱 위젯(`app_generator`)과 무관한 부산물.
2. `scripts/test_draft_verify.py` — `test_` 접두 파일명 + 모듈 최상단 실행 코드 → pytest 전체 탐색 시 실제 AI 파이프라인이 우발적으로 실행되는 위험(WARN, 재확인됨).
3. `image_pipeline/`(untracked 패키지) — Calculator/Blog 어느 라인에도 연결되지 않은 고아 모듈. 현재 회귀 실패 3건이 전부 이 모듈의 CLI 테스트에서 발생.
4. `tests/test_image_pipeline_p1~p3.py` 3건 실패 — cp949 subprocess 인코딩 환경 이슈로 추정(원인 미확정).

## 수정하지 않은 문제

위 1~4 전부 — 이번 작업은 진단 전용이며 코드/설정/커밋 변경을 하지 않았음(명시적 금지 사항 준수).

---

## FINAL VERDICT

```
Calculator → Blog: PASS
Calculator → WordPress: FAIL
Calculator → Image: FAIL / DESIGN REVIEW (WordPress 발행 부산물로 판정, 계산기 웹앱과 무관)
Blog → Calculator: PASS
Blog → Image: PASS
Blog → WordPress: PASS

Scheduler Isolation: PASS
Dashboard Isolation: PASS
Regression: FAIL (3건, 이번 진단과 무관한 기존 환경 이슈로 판단되나 baseline 대비 차이 있어 PASS 처리하지 않음)

최종 설계 일치 여부: B

운영 전 반드시 수정해야 할 항목:
1. modules/calculator_pipeline.py의 publisher.publish() 호출 — Calculator Line 최종 목적지가 정말 "웹앱 전용"이 맞는지 사람이 확정 필요(맞다면 이 호출 제거/분리, 아니라면 최종 설계 문서를 "Calculator→WP도 허용"으로 수정)
2. modules/calculator_pipeline.py의 image_generator.generate() 호출 — 1번과 동일 판단에 종속(WP 발행을 유지한다면 현행 유지, 제거한다면 이미지 호출도 함께 제거)
3. scripts/test_draft_verify.py — pytest 전체 탐색 시 실제 AI 호출을 일으키는 위험 요소, pytest.ini에 testpaths=tests 추가 또는 스크립트에 __main__ 가드 추가 필요(운영 반영 전 조치 권장)
```
