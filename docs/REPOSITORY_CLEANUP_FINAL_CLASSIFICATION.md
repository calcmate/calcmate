# CalcMate Repository Cleanup — 최종 분류표

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (Calculator 자동 Scheduler 제거 완료 이후)

분류: **KEEP** / **ARCHIVE**(이동, 삭제 아님) / **REMOVE**(실제 삭제, 0참조 확인된 것만) / **REVIEW**(판단 보류, 미변경)

---

## 1. 운영 문서 (STEP1 — 실제 수정 실행)

| 파일 | 분류 | 근거 |
|---|---|---|
| `docs/OPERATIONS.md` | **수정(KEEP)** | §서두/§3발행/§4관찰 — `run_scheduler.bat`/자동발행/구탭명("📅 Schedule") 참조를 현재 구조(수동 생성 + Blog Schedule)로 교체 |
| `docs/OPS_TASK_SCHEDULER_GUIDE.md` | **수정(KEEP)** | Publish Scheduler(Calculator) 관련 절반 삭제, Content Sync 절차만 보존. Blog Schedule의 동일한 브라우저-의존 한계는 정보성 각주로 추가(신규 launcher 설계는 범위 밖) |
| `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/REGISTRY.md`, `docs/APP_FACTORY.md`, `docs/DEVELOPER_GUIDE.md`, `docs/ISSUES.md` | KEEP(무변경) | grep 검사 결과 Scheduler 모순 문구 없음 |
| `docs/GOLDEN10_AI_GENERATION_10OF10_REPORT.md`, `docs/P2_0_AUDIT.md` | KEEP(무변경) | Scheduler 언급이 있으나 전부 "당시 시점 기준 정확한 스냅샷"(예: `PUBLISH_SCHEDULE.enabled: false`) — 현재도 사실과 일치, 모순 아님 |

## 2. OpenRouter 전수조사 (STEP2~3, 신규)

| 대상 | 분류 | 근거 |
|---|---|---|
| `modules/ai_provider.py` (`OpenRouterProvider`, `AI_PROFILE_MAP`의 `or_deepseek`/`or_qwen_coder`/`or_free`) | **KEEP (A)** | tracked, `build_provider`/`build_provider_for_role`가 17개 모듈(ai_roles, writer, editor, strategist, planner, calculator_reviewer, publish_quality 등)에서 import — Calculator·Blog(RSS) 파이프라인 공통 AI Provider 추상화의 일부. OpenRouter 분기가 기본 선택은 아니나 코드 경로는 살아있고 유지보수 대상 |
| `tools/dev_assistant.py` | **KEEP (A)** | tracked, git log 2건(`2f585db`,`1b21f6a`)으로 정식 커밋된 기능. "Claude Code 사용량 많을 때 OpenRouter 무료 모델로 코드 리뷰" 목적의 현역 개발자 CLI. `config/secrets.yaml`에 **실제 유효한 `OPENROUTER_API_KEY` 값 확인됨**(사용 가능 상태) |
| `tests/test_openrouter_provider.py` | **KEEP (A)** | tracked, `ai_provider.py`의 `OpenRouterProvider`/`build_provider`/`AI_PROFILE_MAP`을 직접 테스트. 회귀(`pytest tests/`)에 포함되어 통과 중 |
| `config/secrets.yaml`, `config/secrets.example.yaml`의 `OPENROUTER_API_KEY`/`OPENROUTER_MODEL` | **KEEP (A)** | 실사용 확인(실제 키 존재), 삭제 대상 아님 |
| `model_launcher/` (전체 8파일 + `tests/` 7파일, untracked) | **REVIEW (D)** | "CalcMate 작업 지시서 분류 및 실행 경로 분기 모듈" — `dev_assistant.py`(08-15, tracked)보다 5일 뒤(08-20) 작성된 후속/대체 실험으로 추정. **repository 전체에서 import/실행/문서 참조 0건**(dashboard.py/main.py/modules/ 어디서도 미사용, 자체 `tests/`도 최상위 `pytest tests/`에 포함 안 됨). 완성도 높은 독립 코드라 REMOVE는 과도함 — **계속 개발/사용할 계획인지 사용자 결정 필요** |
| `docs/BLOG_LINE_EXISTING_WP_SCHEDULER_INTEGRATION_AUDIT.md`(현재 `docs/archive/`)의 OpenRouter 언급 | KEEP(무변경, ARCHIVE로 이동됨) | "AI provider (OpenAI/OpenRouter)" 서술 — 사실 설명, 수정 불필요 |

## 3. 문서 클러스터 정리 (STEP7, 실제 이동 완료 — `docs/archive/`)

| 클러스터 | 대표 문서(KEEP, docs/ 유지) | ARCHIVE 이동(35건) |
|---|---|---|
| A. Calculator Scheduler 역사 | `CALCULATOR_SCHEDULER_REMOVAL_FINAL_REPORT.md` | `SCHEDULER_HISTORY_FULL_TRACE_REPORT.md`, `SCHEDULER_OFF_RUNTIME_DIAGNOSTIC_REPORT.md`, `SCHEDULER_SHUTDOWN_FINAL_REPORT.md`, `CALCULATOR_SCHEDULER_FINAL_DIAGNOSTIC_REPORT.md`, `DASHBOARD_SCHEDULER_CONTROL_FULL_AUDIT_REPORT.md`, `DASHBOARD_FINAL_OPERATION_AUDIT_REPORT.md`, `CALCMATE_FULL_ARCHITECTURE_FINAL_AUDIT_REPORT.md` |
| B. Golden 10 진화 | `GOLDEN10_CONTENT_STRUCTURING_REPORT.md` + `GOLDEN10_AI_GENERATION_10OF10_REPORT.md` | `GOLDEN10_CONTENT_STRUCTURING_EXECUTION_REPORT.md`, `GOLDEN10_POST_STRUCTURING_AUDIT_REPORT.md`, `GOLDEN10_CONTENT_IDENTITY_AUDIT_REPORT.md`, `GOLDEN10_REPRODUCIBILITY_AUDIT_REPORT.md`, `GOLDEN10_V2_BLOG_ENGINE_INVESTIGATION_REPORT.md`, `GOLDEN10_BLOG_REPRODUCIBILITY_IMPLEMENTATION_REPORT.md`, `GOLDEN10_SCHEDULER_BLOG_LINE_AUDIT_REPORT.md`, `GOLDEN10_BLOG_LINE_FINAL_VERIFICATION_REPORT.md`, `GOLDEN10_AI_GENERATION_PATH_AUDIT_REPORT.md` |
| C. Blog Scheduler ON 준비 | `CALCULATOR_SCHEDULER_REMOVAL_FINAL_REPORT.md`(최신 상태 포함) | `BLOG_LINE_EXISTING_WP_SCHEDULER_INTEGRATION_AUDIT.md`, `BLOG_SCHEDULER_DASHBOARD_WP_INTEGRATION_REPORT.md`, `BLOG_SCHEDULER_DRY_RUN_VERIFICATION_REPORT.md`, `BLOG_SCHEDULER_PRE_ON_FINAL_AUDIT_REPORT.md` |
| D. Image PoC | (없음, 전부 실험기록) | `POC_V3_PREMIUM_PROMPT_REPORT.md`, `PROMPT_TEMPLATE_SAMPLE_DNA.md`, `HYBRID_FEASIBILITY_STUDY.md`, `REPRODUCTION_FEASIBILITY_STUDY.md`, `T2_BODY_V3/V4/V5_REPORT.md`, `CALC_V1_PIPELINE_REPORT.md` |
| E. WordPress 연결 검증 | (없음, 전부 완료보고) | `WP_CONNECTION_VERIFICATION_REPORT.md`, `WP_DRAFT_SINGLE_POST_INTEGRATION_REPORT.md`, `P4_WP_DRAFT_REPORT.md` |
| 기타 완료 보고 | (없음) | `CONTACT_EMAIL_MIGRATION_REPORT.md`, `P4_5_AUTH_NORMALIZATION_REPORT.md`, `LEGACY_CONTENT_INVENTORY_REPORT.md`, `LEGACY_37_CLEANUP_REPORT.md` |

핵심 정보 누락 확인: 이동 전 KEEP 문서(`ARCHITECTURE.md`/`ROADMAP.md`/`OPERATIONS.md`/`OPS_TASK_SCHEDULER_GUIDE.md`)의 상대링크(`](...)`)를 전수 검색 — 이동 대상 파일을 가리키는 링크 0건 확인, 깨진 링크 없음.

## 4. 기타 불필요 파일 (STEP4/8)

| 항목 | 분류 | 근거 |
|---|---|---|
| `data/calcmate.db` | **REMOVE(실행됨)** | 0바이트, `grep -R "calcmate.db"` 코드/설정 전체 0건. 실사용 DB는 `data/blog_auto.db` |
| `data/{checkpoints,logs,outputs,dlq}`(브레이스 확장 실패 디렉토리) | **REMOVE(실행됨)** | 완전히 빈 디렉토리(2026-06-20 생성, git 미추적), 4개 폴더는 각각 `data/logs/`·`data/dlq/` 등으로 이미 정상 존재 |
| untracked `scripts/_*.py` 등 31건(이미지PoC/Golden10 1회성 스크립트) | **ARCHIVE(실행됨 → `scripts/archive/`)** | 코드 전체(`modules/`,`dashboard.py`,`main.py`,`content/`,`tests/`,`config/`) 참조 0건 재확인 후 이동. 삭제 아님(디자인 실험 재현 가치 보존) |
| `scripts/run_blog_scheduler.py` | KEEP(무변경) | Blog Scheduler 정식 CLI, 보호 대상 |
| `tests/test_image_pipeline_p1~p4.py`, `image_pipeline/`, `modules/image_generator.py` | **REVIEW(무변경)** | STEP6 지시대로 이번 라운드에서 삭제하지 않음. `image_pipeline/`은 Calculator/Blog 어느 라인에도 연결 안 된 고아 모듈(재확인), p1~p3 테스트가 상시 cp949 실패의 원인. 최종 폐기 여부는 별도 결정 |
| `scripts/_verify_rewrite_phase_d.py` | REVIEW(무변경) | `hasattr(args,"scheduler")` 단언이 이제 항상 실패하는 죽은 1회성 검증 스크립트지만 재실행 안 되므로 무해. 위험도 낮아 이번 라운드 보류 |
| `docs/_backup_ca1b/`, `data/backup/` | KEEP(무변경) | 안전 백업, STEP12 보호 대상 |

## 5. 삭제하지 않은 것 (재확인)

`modules/scheduler.py`, `modules/calculator_pipeline.py`, `modules/blog_scheduler_adapter.py`, `scripts/run_blog_scheduler.py`, `content/blog/`, `content/calculator/`, `Golden 10`(코드), DB, WordPress 데이터, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `tests/test_blog_*.py`, `tests/test_scheduler_line_isolation.py`, `tests/test_golden10_protection.py` — 전부 무변경 확인.
