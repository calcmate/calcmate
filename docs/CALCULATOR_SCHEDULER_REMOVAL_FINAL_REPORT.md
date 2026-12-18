# Calculator Scheduler 제거 — 최종 보고서

**작업일시:** 2026-08-22
**작업 유형:** 실제 코드 제거(STEP4 승인 범위 내 최소 변경) + 검증
**HEAD:** `27afbe2afed1523fbb1a76dde712f7e81bf610fa` (branch: `master`)

---

## FINAL VERDICT: **PASS**

---

## 1. 제거 대상 (STEP4 승인안 그대로 실행)

| # | 파일 | 대상 |
|---|---|---|
| 1 | `dashboard.py` | `_start_scheduler_thread()` 함수 + 활성화 블록(`scheduler_line="calculator"`, `PUBLISH_SCHEDULE.enabled` 체크) |
| 2 | `dashboard.py` | Quick Action "🌐 워드프레스 발행" 버튼(`SCH.immediate_publish(..., resolve_publish_fn(cfg), ...)`) |
| 3 | `dashboard.py` | "📅 오늘 발행 일정" 탭 내 Calculator 컨트롤 패널/일정표시/자동새로고침/재시도/즉시발행 확인창/슬롯 에디터/저장버튼 |
| 4 | `dashboard.py` | `NAV_GROUPS`의 탭 라벨 `"📅 오늘 발행 일정"` → `"📝 Blog Schedule"` |
| 5 | `main.py` | `resolve_publish_fn()` 함수 |
| 6 | `main.py` | `--scheduler` argparse 옵션 |
| 7 | `main.py` | `main()` 하단 Calculator 스케줄러 디스패치 블록 |
| 8 | `run_scheduler.bat.disabled` | 파일 삭제 |

## 2. 실제 제거 결과

전부 계획대로 실행 완료. 추가로 STEP15(전수검색) 과정에서 발견된 **직접 참조 잔여물 2건**을 함께 정리함(승인 범위를 벗어나지 않는 1줄 텍스트 수정):
- `dashboard.py`의 "⚙️ 운영 설정" 캡션 — 삭제된 `run_scheduler.bat`/"📅 오늘 발행 일정" 탭을 가리키던 문구를 현재 구조에 맞게 갱신.
- `run_sync.py` 모듈 docstring — "Publish Scheduler(main.py --scheduler / run_scheduler.bat)" 언급을 "Blog Schedule" 기준으로 갱신(Content Sync 자체 동작은 무변경, 주석만 수정).

## 3. Calculator 수동 기능 보존 결과 — **PASS**

정적 추적 + import 테스트로 확인(실제 AI 호출 없음):

| 진입점 | 위치 | 상태 |
|---|---|---|
| "🧮 계산기 생성"(빠른 실행) | `dashboard.py:436-438` | `run_calculator_once(cfg, max_count=1)` 직접 호출, 유지 |
| "🧮 계산기 관리" 탭 생성 버튼 | `dashboard.py:1420-1422` | 동일 패턴, 유지 |
| 통합 실행 버튼(`_run_calc`) | `dashboard.py:399-400` | 동일 패턴, 유지 |

```
from modules.calculator_pipeline import run_calculator_once
→ callable(run_calculator_once) == True   (import 테스트 PASS)
```

세 진입점 모두 스케줄러/락/오늘일정 파일을 전혀 거치지 않고 파이프라인을 직접 호출 — 자동 Scheduler 제거와 무관하게 항상 정상 동작.

## 4. Dashboard 변경 결과 — **PASS**

```
있음: "📝 Blog Schedule" (NAV_GROUPS["📅 Scheduler"][0], dashboard.py:205,849)
없음: "📅 오늘 발행 일정" (grep 0건)
없음: Calculator scheduler ON/OFF, slots, retry, immediate publish (grep 0건 — 세션state 15개 포함 전부 제거 확인)
유지: 🧮 계산기 생성 / 🧮 계산기 관리 / 🧮 Calculator Builder / 🏭 App Factory (전부 무변경)
유지: Content Sync 수동 트리거 — "📝 Blog Schedule" 탭 안으로 그대로 보존(위치만 이동, 로직 무변경)
유지: Blog Schedule 설정 UI — 완전 무변경
```

## 5. Blog Scheduler 불변성 — **PASS**

`modules/blog_scheduler_adapter.py`, `scripts/run_blog_scheduler.py`는 이번 세션에서 **한 번도 Edit/Write 호출 없이** 그대로 유지(`git status`상 untracked 상태 불변).

Import 테스트:
```
main.resolve_blog_publish_fn({'BLOG_SCHEDULE': {'mode': 'draft'}})   → modules.blog_scheduler_adapter.run_blog_once
main.resolve_blog_publish_fn({'BLOG_SCHEDULE': {'mode': 'publish'}}) → modules.blog_scheduler_adapter.run_blog_once_wp
dashboard.py의 "blog-scheduler-loop" 스레드/_start_blog_scheduler_thread() → 무변경(grep 확인)
```

Blog 설정(`BLOG_SCHEDULE.enabled/mode/publish_slots/weekday_only`) 스키마 무변경. `data/schedule/blog/` 디렉토리는 이번 세션에서도 여전히 미생성 상태(한 번도 실행된 적 없음 — Blog Scheduler가 항상 OFF였다는 뜻이지 이번 작업으로 인한 영향 아님).

## 6. Blog Image 호출 0 — **PASS**

```
grep "image_generator|image_pipeline" modules/blog_scheduler_adapter.py → 0건
```
정적 분석 결과 이전 진단(STEP11)과 동일 — Blog Line은 이번에도 이미지 생성 코드를 전혀 참조하지 않음.

## 7. Calculator ↔ Blog 격리 — **PASS**

| 방향 | 결과 |
|---|---|
| Calculator → Blog Scheduler / Golden 10 | PASS(참조 0건, 기존과 동일) |
| Blog → Calculator Scheduler / Pipeline | PASS(참조 0건, 기존과 동일) |
| Blog → Image Pipeline | PASS(참조 0건) |
| Blog → Blog Adapter → WP | PASS(mode=publish에서만 정상 동작) |
| Calculator → Calculator Pipeline(수동) | PASS(3개 진입점 정상) |
| 공통 scheduler infra(`modules/scheduler.py`) 공유 | 허용대로 유지, Blog가 `scheduler_line="blog"`로 계속 사용 |

`modules/calculator_pipeline.py`의 `image_generator.generate()`/`publisher.publish()` 문제는 **STEP13 지시대로 이번 작업에서 건드리지 않음**(별도 후속 과제로 유지).

## 8. DB 상태 — **UNCHANGED**

```
calculators 테이블: 14건 (작업 전/후 동일)
최신 updated_at: 2026-08-19T10:05:13 (작업 전/후 동일 — 이번 세션 write 0건)
```

## 9. Golden 10 상태 — **UNCHANGED**

`content/blog/__init__.py`의 `GOLDEN_10` — 이번 세션에서 미접촉, import 테스트로 10건 그대로 확인됨.

## 10. WP 상태 — **UNCHANGED**

이번 세션에서 `publisher.publish`/`requests.post`/WordPress REST 관련 호출 0건(실행한 코드는 py_compile/import-only 정적 테스트와 `pytest tests/`뿐 — 둘 다 실 네트워크 호출 없음).

## 11. 테스트 결과

```
pytest tests/ -q → 975 passed, 3 failed, 4 skipped, 3 warnings (104.07s)
```

| 구분 | 내용 |
|---|---|
| **기존 실패(무변경)** | `test_image_pipeline_p1/p2/p3.py`의 CLI `--help` subprocess 테스트 3건 — cp949 인코딩 환경 이슈, 이전 세션 진단서(`CALCULATOR_BLOG_BOUNDARY_FINAL_DIAGNOSTIC_REPORT.md`)에서 이미 "기존 문제"로 확정된 것과 완전히 동일 |
| **신규 실패** | **0건** — Scheduler 제거로 인한 회귀 없음 |
| **수정으로 해결된 실패** | 없음(cp949 이슈는 이번 작업 범위 밖, 손대지 않음) |

`test_scheduler_line_isolation.py`/`test_blog_schedule_slots.py`/`test_blog_scheduler.py`/`test_golden10_protection.py` — 전부 실패 목록에 없음(정상 통과, `modules/scheduler.py` 무변경 덕분에 shared 함수 대상 유닛테스트 영향 없음).

## 12. 남은 Calculator Pipeline WP/Image 이슈 (별도 유지)

`modules/calculator_pipeline.py:550`(`image_generator.generate()`), `:556`(`publisher.publish()`) — 이번 작업에서 **수정하지 않음**(STEP13 명시적 금지 사항 준수). 최종 설계("Calculator→웹앱")와의 정합화는 별도 후속 작업으로 남김.

## 13. 남은 cp949 테스트 이슈 (별도 유지)

`tests/test_image_pipeline_p1~p3.py` 3건 — Windows 콘솔 cp949 코드페이지에서 subprocess stdout capture 실패로 추정. 이번 Scheduler 제거와 무관, 원인 미확정 상태로 별도 유지.

## 14. 최종 운영 구조

```
Dashboard
 ├─ Calculator (수동)
 │    ├─ 🧮 계산기 생성 (Quick Action)     → run_calculator_once() 직접 호출
 │    ├─ 🧮 계산기 관리                     → 동일
 │    ├─ 🧮 Calculator Builder             → 무변경(레거시, nav 비노출 유지)
 │    └─ 🏭 App Factory                    → 무변경(계산기 생성/등록)
 │
 └─ 📝 Blog Schedule (탭)
      ├─ Content Sync(WordPress↔Sheets, 수동+03:00 자동)  → 무변경
      └─ Blog Schedule 설정(enabled/mode/publish_slots)
            → _start_blog_scheduler_thread() → "blog-scheduler-loop"
            → resolve_blog_publish_fn() → run_blog_once / run_blog_once_wp
            → Golden 10 Contract → (draft: isolated output / publish: WordPress)

CLI(main.py): --once, --calculator-id, --intent, --reevaluate-hold 등 유지.
              Calculator 자동 스케줄러(--scheduler)는 완전히 제거됨.
              Blog 예약 발행 CLI는 scripts/run_blog_scheduler.py로 별도 제공(무변경).
```

---

## 참고 — 정리하지 않은 잔여 참조(고아지만 무해, 이번 작업 범위 밖)

STEP15 전수검색 중 발견됐으나 손대지 않은 것들:
- `scripts/_verify_rewrite_phase_d.py:88` — 과거 일회성 검증 스크립트의 `hasattr(args, "scheduler")` 단언문. `test_`로 시작하지 않아 pytest 자동탐색 대상 아니며, 이미 자기 임무(과거 리라이트 검증)를 마친 이력 스크립트라 재실행될 일이 없음. 재실행 시에만 실패하는 죽은 코드.
- `scripts/_golden10_scheduler_audit.py:173` — 과거 감사 스크립트의 주석(문서화 목적) 1줄. 실행 코드 아님.

둘 다 파일명이 `_`로 시작하는 일회성 스크립트(pytest 미대상, 정규 파이프라인 미사용)라 "대규모 리팩터링 금지"/"확실하지 않은 코드 삭제 금지" 원칙에 따라 그대로 둠.

---

## FINAL VERDICT: **PASS**

- Calculator Scheduler 자동 실행 경로 제거 — ✅
- Calculator 수동 생성 정상 — ✅
- Blog Scheduler 정상 — ✅
- Blog → WP 정상 — ✅
- Blog → Image = 0 — ✅
- Calculator → Blog = 0 — ✅
- Blog → Calculator = 0 — ✅
- DB unchanged — ✅
- Golden 10 unchanged — ✅
- WP unintended changes = 0 — ✅
- Regression 신규 Scheduler 관련 실패 = 0 — ✅
