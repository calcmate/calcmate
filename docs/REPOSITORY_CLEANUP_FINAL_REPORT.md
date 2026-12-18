# CalcMate Repository Cleanup — 최종 보고서

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)
**분류 상세:** [REPOSITORY_CLEANUP_FINAL_CLASSIFICATION.md](REPOSITORY_CLEANUP_FINAL_CLASSIFICATION.md)

---

## 1. 삭제 파일 (실제 REMOVE, 2건)

| 파일 | 근거 |
|---|---|
| `data/calcmate.db` | 0바이트, 코드/설정 전체 참조 0건(실사용 DB는 `data/blog_auto.db`) |
| `data/{checkpoints,logs,outputs,dlq}` (디렉토리) | 브레이스 확장 실패로 생긴 완전히 빈 폴더, 참조 0건 |

두 건 모두 삭제 직전 재검증(0바이트/빈 폴더 확인, 코드 전체 grep 0건) 후 실행.

## 2. Archive 파일 (이동, 66건)

- **문서 35건** → `docs/archive/`(기존 tracked archive 관례 재사용): Calculator Scheduler 역사 7건, Golden10 진화 9건, Blog Scheduler ON 준비 4건, 이미지 PoC 8건, WP 연결 검증 3건, 기타 완료보고 4건.
- **스크립트 31건** → `scripts/archive/`(신설): 이미지 PoC/Golden10 1회성 실행 스크립트(`_` 접두 명명, 전부 코드 참조 0건 재확인 후 이동).

이동 전 KEEP 문서들의 상대링크(`](...)`)를 전수 검색해 깨진 링크 없음을 확인.

## 3. 유지 파일 (KEEP, 핵심)

- 운영 참조 문서: `ARCHITECTURE.md`, `ROADMAP.md`, `REGISTRY.md`, `APP_FACTORY.md`, `DEVELOPER_GUIDE.md`, `ISSUES.md` 등 — grep 검사 결과 Scheduler 관련 모순 없어 무변경.
- 현재 기준 문서: `CALCULATOR_SCHEDULER_REMOVAL_FINAL_REPORT.md`, `CALCULATOR_BLOG_BOUNDARY_FINAL_DIAGNOSTIC_REPORT.md`, `GOLDEN10_CONTENT_STRUCTURING_REPORT.md`(Golden10 authoritative source), `GOLDEN10_AI_GENERATION_10OF10_REPORT.md`(최신 AI생성 검증).
- OpenRouter 관련: `modules/ai_provider.py`(OpenRouterProvider 포함), `tools/dev_assistant.py`, `tests/test_openrouter_provider.py`, `config/secrets*.yaml`의 OPENROUTER 키.
- Blog Scheduler 전체: `modules/blog_scheduler_adapter.py`, `scripts/run_blog_scheduler.py`, `content/blog/`, Dashboard `📝 Blog Schedule` 탭 — 전부 무변경.
- Calculator 수동 기능: 계산기 생성/관리/Builder/App Factory, `modules/calculator_pipeline.py`(WP/Image 이슈 포함 무변경) — 전부 무변경.
- 공유 인프라: `modules/scheduler.py`, `tests/test_scheduler_line_isolation.py`, `tests/test_blog_schedule_slots.py`, `tests/test_golden10_protection.py` — 전부 무변경.
- 안전 백업: `data/backup/`, `docs/_backup_ca1b/` — 무변경.

## 4. REVIEW 파일 (판단 보류, 미변경)

| 항목 | 이유 |
|---|---|
| `model_launcher/`(8파일+테스트 7개, untracked) | 완성도 높은 독립 개발자도구 코드지만 repository 어디서도 import/실행/문서 참조 0건. `tools/dev_assistant.py`(tracked, 08-15)보다 5일 뒤(08-20) 만들어진 후속/대체 실험으로 추정 — **계속 개발할지 폐기할지 사용자 결정 필요** |
| `image_pipeline/`, `modules/image_generator.py`, `tests/test_image_pipeline_p1~p4.py` | STEP6 지시대로 이번 라운드 미변경. 고아 모듈(재확인), p1~p3가 상시 cp949 실패 원인이나 image_pipeline 최종 폐기 여부는 별도 결정 사항 |
| `scripts/_verify_rewrite_phase_d.py` | `--scheduler` 플래그 관련 단언이 이제 실패하는 죽은 1회성 스크립트. 재실행 가능성 낮아 무해하므로 이번엔 보류 |

## 5. OpenRouter 정리 결과

- **의존성 그래프**: `modules/ai_provider.py`(OpenRouterProvider, AI_PROFILE_MAP의 `or_deepseek`/`or_qwen_coder`/`or_free`) → `ai_roles.py`/`writer.py`/`editor.py`/`strategist.py`/`planner.py`/`calculator_reviewer.py`/`publish_quality.py` 등 17개 모듈에서 `build_provider`/`build_provider_for_role` 경유로 import. Calculator·Blog(RSS) 공통 AI Provider 추상화의 정식 구성 요소.
- **현재 실사용 확인**: `config/secrets.yaml`에 유효한 `OPENROUTER_API_KEY` 존재(마스킹 없이 실제 키 확인, 값 자체는 보고서에 미기재). `tools/dev_assistant.py`(tracked, 커밋 2건)가 이 키로 실제 개발자 코드리뷰 CLI를 구동.
- **REMOVE 0건**: OpenRouter 관련 코드 중 삭제한 것 없음. `model_launcher/`만 REVIEW로 보류(위 4번 참조).

## 6. 문서 정리 결과

- 운영 모순 문서 2건 실제 수정: `docs/OPERATIONS.md`, `docs/OPS_TASK_SCHEDULER_GUIDE.md`(둘 다 `run_scheduler.bat`/자동발행 참조 제거, Content Sync 절차는 100% 보존).
- 5개 클러스터 35건 `docs/archive/`로 이동(삭제 아님).
- 클러스터별 대표(기준) 문서 지정 완료(위 §2, 상세는 FINAL_CLASSIFICATION 참조).

## 7. 빈 파일/폴더 정리 결과

`data/calcmate.db`(0바이트), `data/{checkpoints,logs,outputs,dlq}`(빈 디렉토리) 2건 삭제 완료. 그 외 발견된 빈 파일/폴더 없음.

## 8. 테스트 결과

```
pytest tests/ -q → 975 passed, 3 failed, 4 skipped, 3 warnings (101.48s)
```

**"전체 PASS"라고 표현하지 않음** — 3건 실패는 `tests/test_image_pipeline_p1/p2/p3.py`의 CLI `--help` subprocess 캡처가 Windows cp949 코드페이지에서 깨지는 **기존(pre-existing) 환경 이슈**로, 이번 정리 작업 전후 동일하게 재현됨(원인 미확정, 이번 작업과 무관, 별도 문제로 분리 보고).

추가 기능 검증(전부 PASS):
- Calculator 수동 실행: `run_calculator_once` import/callable 확인
- Blog Scheduler resolve: `resolve_blog_publish_fn(mode=draft)` → `run_blog_once`, `(mode=publish)` → `run_blog_once_wp` 정상
- Blog Schedule config: `BLOG_SCHEDULE` 스키마 무변경 확인
- OpenRouter 현재 사용 경로: `AI_PROFILE_MAP`/`OpenRouterProvider` import 정상

## 9. Golden 10 hash 결과

```
작업 전: ed6d7f4e7452897a (10건)
작업 후: ed6d7f4e7452897a (10건)  → 일치, UNCHANGED
```

## 10. DB 결과

```
row count: 14 → 14 (무변경)
max updated_at: 2026-08-19T10:05:13.470497 → 2026-08-19T10:05:13.470497 (무변경)
```

## 11. WordPress side effect 결과

이번 세션에서 `publisher.publish`/`requests.post`/WordPress REST 호출 **0건**. 수행한 작업은 정적 grep/import 검사, 파일 이동(mv), 파일 삭제(rm), 문서 편집, `pytest tests/`뿐 — 전부 네트워크 호출 없음.

## 12. 남은 기술 부채

1. `modules/calculator_pipeline.py`의 `image_generator.generate()`/`publisher.publish()` 호출 — Calculator 최종 설계("웹앱 전용")와 불일치(이전 세션에서 이미 확정된 이슈, 이번에도 미수정).
2. `image_pipeline/` 패키지 최종 폐기 여부 미결정(REVIEW).
3. `model_launcher/` 계속 개발/폐기 여부 미결정(REVIEW).
4. `tests/test_image_pipeline_p1/p2/p3.py`의 cp949 인코딩 실패 — 원인 미확정.
5. `scripts/_verify_rewrite_phase_d.py` — 죽은 1회성 스크립트, 낮은 위험도로 보류.

## 13. 별도 후속 작업 제안

- Calculator Pipeline의 WP/Image 연결 여부를 "웹앱 전용"으로 확정할지, 아니면 설계 문서를 현실에 맞게 수정할지 결정.
- `image_pipeline/`·`model_launcher/`에 대해 "계속 개발" vs "archive 이동" vs "완전 폐기" 중 하나로 결정.
- cp949 subprocess 인코딩 이슈 근본 원인 조사(별도 세션).
- tracked docs(Phase P2/P3/CA1-4/TIER2 등 약 40여건)에 대한 2차 archive 라운드 — 이번엔 untracked 우선 처리, tracked 문서는 git history에 안전하게 남아있어 낮은 우선순위로 다음 라운드 권장.

---

## FINAL VERDICT

**PASS WITH ISSUES** — 계획한 정리(운영 문서 수정 2건, 문서 35건/스크립트 31건 archive, 빈 파일 2건 삭제) 전부 안전하게 완료. Golden 10/DB/Blog Scheduler/Calculator 수동 기능/WordPress 전부 무변경 확인. 다만 `model_launcher/`·`image_pipeline/` 최종 처리와 cp949 테스트 실패 3건은 **의도적으로 미해결 상태로 남김**(각각 REVIEW/별도 문제로 분류) — 이것이 "PASS WITH ISSUES"인 이유이며, "전체 PASS"로 표현하지 않는다.
