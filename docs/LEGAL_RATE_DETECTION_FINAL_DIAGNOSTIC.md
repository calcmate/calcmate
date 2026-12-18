# 법령·요율 변경 감지 주기 및 Telegram 알림 최종 전수검증

**작업일시:** 2026-08-22
**기준 HEAD:** `27afbe2` (branch: `master`)
**작업 유형:** 진단 전용(코드/config/데이터 변경 없음)

---

## STEP 0 — 작업 전 상태

```
branch: master / HEAD: 27afbe2
git status --short: 219개 항목(작업 전후 무변경)
PUBLISH_SCHEDULE.enabled: false / BLOG_SCHEDULE.enabled: false (둘 다 OFF, 무변경)
```

---

## 핵심 발견 — **시스템이 하나가 아니라 둘이다**

repository에는 "법령/요율 변경 감지"라는 이름으로 **성격이 완전히 다른 두 시스템**이 공존한다. 이 둘을 구분하지 않으면 "감지 주기"를 잘못 이해하게 된다.

| | **A. `modules/revision_detector.py`** | **B. RMS (`modules/rms.py` + `scripts/rms_check.py` 등)** |
|---|---|---|
| 성격 | **완전 자동** — 정부 URL 실제 HTTP 조회 + hash 비교 | **사람 주도 체크리스트** — 값 출력만, 실제 조회는 사람이 함 |
| 진입점 | `main.py --detect-revisions` (CLI 전용) | `scripts/rms_check.py`(기본: 값 출력) / `--draft`(사람이 수치 입력) / `rms_promote.py`(사람이 승격) |
| 현재 실행 상태 | **수동 트리거만 존재, 자동 실행 경로 없음** | Windows Task Scheduler "매년 12/1" 등록을 **문서에서 안내만 함, 실제 미등록**(§3) |
| 실사용 가능 여부 | **사실상 비활성** — 대상 8개 법령 엔티티 전부 `verification.source_url` 미입력(§9) | 정상 동작(단, "감지"가 아니라 "안내+수동입력") |

---

## 1. 실제 감지 진입점

- **A(자동 hash 비교)**: `modules/revision_detector.py:detect_revisions(cfg, only=None, fetch=fetch_official)`
- **B(체크리스트)**: `scripts/rms_check.py:cmd_show()`(인자 없이 실행 시 기본값), `--draft`로 사람이 변경값 직접 입력

## 2. 실제 호출 경로

```
A: main.py --detect-revisions (CLI 플래그)
     └─ modules.revision_detector.detect_revisions(cfg)
          └─ registry_loader.load_legal_master() → 8개 엔티티 순회
               └─ entity.verification.source_url 있어야 fetch 시도 (현재 8/8 없음 → 전부 skip)
               └─ (있었다면) fetch_official(url) → hash 비교 → 변경 시 telegram_ops.notify_level()

B: run_scheduled_check.bat (Windows Task Scheduler 등록 안내만, 미등록)
     └─ python -m scripts.rms_annual_check
          ├─ subprocess: python -m scripts.rms_check          ← 인자 없음 = cmd_show()만 실행(값 출력)
          ├─ if docs/legal_basis.draft.yaml 파일 존재?          ← ⚠️ 내용이 아니라 "파일 존재 여부"만 검사
          │     NO  → modules.telegram_notifier.send_message(cfg, "정기 점검 완료, 변경사항 없음")
          │     YES → subprocess: python -m scripts.rms_regression (자체 알림 발송)
          └─ (사람이 수동으로) scripts/rms_check.py --draft ... → modules.rms.create_draft() → docs/legal_basis.draft.yaml
               └─ (사람이 수동으로 검토 후) scripts/rms_promote.py --approve → modules.rms.promote() → docs/legal_basis.master.yaml 갱신
```

**A는 CLI 실행 시 코드 스스로 "조회→비교→알림"을 자동 수행**하지만, **B의 "감지"는 사람이 `scripts/rms_check.py`가 출력한 현재값을 보고 정부 사이트를 직접 확인한 뒤 `--draft`로 변경값을 입력해야만 성립**한다 — B에는 자동 HTTP 조회나 hash 비교 코드가 없다.

## 3. 감지 방식 (STEP2 A/B/C 구분)

| 시스템 | 방식 |
|---|---|
| A(`revision_detector`) | **B. 수동 실행** — `main.py --detect-revisions`로 사람이 CLI를 직접 실행해야만 작동. Dashboard 버튼 없음(확인됨, grep 0건). 어떤 .bat/.ps1/Task Scheduler에도 이 CLI 호출이 등록돼 있지 않음(전수검색 결과 0건). |
| B(`rms_annual_check`) | **C. 외부 스케줄러(설계상)** — `docs/RMS_SCHEDULER_SETUP.md`가 Windows Task Scheduler에 "매년 12/1" 트리거로 `run_scheduled_check.bat`를 등록하라고 안내하나, **문서 자체에 "실제 등록은 사용자가 직접 수행해야 합니다"라고 명시**돼 있고, 현재 `schtasks /query`로 확인한 결과 **해당 작업이 등록돼 있지 않음**(§12). 즉 현재는 사실상 미실행 상태.

## 4. 정확한 감지 주기 — 시스템별로 다름

### A. `revision_detector.detect_revisions()`
```
감지 방식:  수동 (main.py --detect-revisions CLI 실행 시에만)
감지 주기:  UNCONFIRMED — 코드에 스스로 반복 실행하는 루프/sleep/cron 바인딩이 전혀 없음.
            누군가 "얼마나 자주" 실행할지는 순전히 사람이 언제 CLI를 치느냐에 달림.
실행 시각:  UNCONFIRMED (자동 실행 경로 자체가 없어 "시각"이라는 개념이 성립하지 않음)
시간대:     N/A
최초 실행:  main.py --detect-revisions 최초 수동 실행 시 (baseline만 기록, 알림 없음 — §8 테스트로 확인)
실행 실패 시: 재시도 로직 없음(엔티티별 fetch 실패는 rep["errors"]에 기록되고 다음 엔티티로 넘어갈 뿐,
            같은 run 안에서 재시도하지 않음. 다음 재시도는 사람이 CLI를 다시 실행해야 함)
```

### B. `scripts/rms_annual_check.py` (Windows Task Scheduler 등록 시 기준 — 현재 미등록)
```
감지 방식:  외부 스케줄러(Windows Task Scheduler) — 단, 설계 문서 기준이며 현재 미등록(§12)
감지 주기:  연 1회 ("매년" 트리거, docs/RMS_SCHEDULER_SETUP.md §트리거탭 명시)
실행 시각:  "예정된 시간" 트리거, 시작 날짜 12월 1일(문서 명시). 정확한 시:분은 문서에 없음 — UNCONFIRMED.
시간대:     서버(Windows 호스트) 로컬 시간 — 코드/문서 어디에도 KST 명시적 지정 없음. 서버가 KST로
            설정돼 있다면 KST로 동작하겠으나, 코드 레벨의 타임존 처리는 없음 — UNCONFIRMED(추정만 가능).
최초 실행:  Task Scheduler 등록 후 다음 트리거 시각(12월 1일) 도래 시. 로그온 필요 여부는 설정 탭 선택에 따름.
실행 실패 시: 문서 권장값 — "1시간 간격 재시도, 최대 3회"(Windows Task Scheduler 자체 재시도 기능,
            코드가 아니라 OS 설정으로 구현). 코드 자체에는 재시도 로직 없음.
```

## 5. Scheduler와의 관계 (STEP4)

```
Calculator Scheduler → 법령 감지 호출 여부:   0건(이미 제거된 자동 Scheduler와도, 현재 수동 실행 경로와도 무관 — grep 확인)
Blog Scheduler       → 법령 감지 호출 여부:   0건(modules/blog_scheduler_adapter.py에 참조 없음)
법령 감지(A/B 모두)  → Calculator 생성 호출:  0건
법령 감지(A/B 모두)  → Blog 생성 호출:        0건
```
법령/요율 감지는 Calculator·Blog 어느 스케줄러와도 완전히 독립된 **제3의 별도 프로세스**다(공유 코드/공유 트리거 없음).

## 6. Detect Only 경계 검증 — **PASS (A), 조건부 확인 (B)**

- **A(`revision_detector`)**: 코드 전체 재확인 — DB UPDATE 없음, `legal_master`/`registry`/`calculator`/`article_content` 수정 없음, WordPress/Image 호출 없음, Calculator/Blog 생성 호출 없음. 변경 감지 시 하는 일은 **①자체 상태 파일(`data/legal/revision_state.json`) 갱신 ②Telegram 알림 2건(개별+요약) 발송**뿐 — 정확히 "감지→기록/알림→STOP" 구조.
- **B(RMS)**: `create_draft()`는 `docs/legal_basis.draft.yaml`(별도 스테이징 파일)에만 쓰고 `master.yaml`은 건드리지 않음 — Detect Only 원칙 준수. 단, `promote()`는 **사람이 명시적으로 실행할 때만** `master.yaml`을 갱신한다(자동 승격 없음, docstring에도 "사람이 최종 게이트"로 명시) — 이는 "감지 즉시 자동 수정"이 아니라 **사람이 게이트를 여는 별도의 명령**이므로 원칙 위반은 아니나, "Detect Only"보다는 "Detect → Draft → 사람 승인 → Promote"라는 **다단계 워크플로**임을 명확히 구분해 보고한다.

## 7. Telegram 호출 경로

**두 개의 서로 다른 Telegram 발송 경로**가 존재한다(하나로 통일돼 있지 않음):

```
A: revision_detector._notify_change()/_notify_summary()
     → modules.telegram_ops.notify_level(cfg, "WARNING", title, detail, event="legal_revision")
        → _enabled(cfg, "legal_revision") 확인: config.yaml의 TELEGRAM_EVENTS 딕셔너리에
          "legal_revision" 키가 없음 → _enabled()의 기본값(cfg.get(event, True))에 의해 기본 ON 처리
          (코드 확인: modules/telegram_ops.py:_enabled, 누락 키는 True로 취급 — 억제되지 않음)
        → modules.telegram_notifier.send()(TN.send) 경유 실제 발송

B: modules.rms._notify_rms() / scripts/rms_annual_check.py
     → modules.telegram_notifier.notify() 또는 .send_message() 직접 호출
        → TELEGRAM_EVENTS 게이팅 없음(이벤트 키 개념 자체가 없는 별도 함수) — 토큰/chat_id만 있으면 항상 발송
```
발송 조건: 변경 있음 → 발송 / 변경 없음(A: unchanged, B: draft 파일 미존재) → 미발송(A) 또는 "변경없음" 메시지 발송(B, §9 참고 — B는 "무발송"이 아니라 "변경없음이라는 메시지"를 보낸다는 점이 A와 다름). 감지 오류(A의 fetch 실패)는 알림 없이 `errors` 목록에만 기록됨(별도 오류 알림 없음, 코드 확인).

## 8. 변경 있음/없음 테스트 결과 — 안전한 mock으로 실증(A만 가능, 근거는 §근거 참고)

`revision_detector.detect_revisions()`의 `fetch` 인자(테스트 주입용으로 이미 설계됨)를 가짜 함수로 교체, `registry_loader.load_legal_master`를 임시 monkeypatch(가짜 1개 엔티티만 사용), `_root`를 임시 디렉토리로 지정(실제 `data/legal/revision_state.json` 미접촉), `telegram_ops.notify_level`을 카운터로 monkeypatch(실제 발송 0건) — **실제 정부 사이트 HTTP 호출도, 실제 Telegram 발송도 0건**으로 검증:

| 실행 | 내용 | changed | Telegram 호출 누적 |
|---|---|---|---|
| RUN 1(baseline) | 최초 조회 | 0 | 0 |
| RUN 2(Case A, 무변경) | 동일 내용 재조회 | 0 | **0** ✅ |
| RUN 3(Case B, 변경) | 내용 변경("100%"→"150%") | 1(severity=HIGH, change_type=rate_changed) | **2**(개별알림+요약알림) ✅ |

Case A/B 모두 기대값과 정확히 일치. **content update = 0 / WP = 0 / Calculator·Blog 생성 = 0** 전 구간에서 확인(코드 자체에 해당 호출이 없으므로 실행 여부와 무관하게 도달 불가능).

`create_draft()`/`promote()`(B)는 모듈 최상단에 실제 프로젝트 파일 경로(`docs/legal_basis.master.yaml` 등)가 하드코딩돼 있어 **안전한 격리 실행이 불가능**(경로를 주입받는 파라미터가 없음) — "법령/요율 데이터 변경 금지" 원칙에 따라 **동적 실행을 하지 않고 정적 코드 검토로만 검증**(§6에서 이미 확인).

## 9. 감지 대상 확인

| 대상 | 감지 여부 | Source | 비교 방식 |
|---|---|---|---|
| 법령(8개 엔티티: weekly-holiday-allowance/severance-pay/annual-leave-allowance/unemployment-benefit/four-insurances/육아휴직_급여_계산기/연말정산_환급액_계산기/freelancer-tax-3p3) | **코드상 지원되나 현재 미작동** | `legal_master.yaml`의 `verification.source_url` — **8/8 전부 미입력**(직접 확인: `verification: None`) | A는 hash(sha256) 비교, B는 사람이 눈으로 비교 |
| 요율(최저임금/4대보험 요율/구직급여 상한/육아휴직 급여 상하한) | B의 체크리스트로만 확인(9개 항목, `scripts/rms_check.py:CHECK_ITEMS`) | 각 항목에 정부기관 URL 안내 텍스트만 있음(코드가 조회하지 않음, 사람이 방문) | 사람이 수동 대조 |
| 기타(소득세 구간 등) | 위와 동일(체크리스트 항목 중 하나) | 동일 | 동일 |

**중요**: A 시스템은 "법령 원문 hash 비교"를 자동으로 할 수 있는 코드가 있지만, 그 대상 데이터(`source_url`)가 하나도 채워져 있지 않아 **현재 실행하면 8개 전부 `skipped(no_source_url)`로 끝나고 아무것도 감지하지 못한다.** 실제로 작동하는 "감지"는 사실상 B(사람이 `rms_check.py` 출력을 보고 정부 사이트를 방문해 대조하는 것)뿐이다.

## 10. 데이터 변경 감시 (STEP10)

```
data/legal/revision_state.json : {} → {} (무변경, 실제 파일 미접촉 확인)
docs/legal_basis.draft.yaml     : 무변경(진단 중 rms_check --draft 실행 안 함)
legal_master.yaml / registry / calculators / articles / Golden 10 / Blog data : 전부 무접촉
```

## 11. Dashboard와의 관계 — **없음**

`dashboard.py` 전체에서 `revision_detector`/`detect_revisions`/`RMS`/`rms_check`/`rms_annual`/"법령 감지" 관련 문자열 **grep 0건**. 마지막 감지 시각/다음 감지 시각/마지막 변경/Telegram 상태 등을 표시하는 UI가 **전혀 없다** — 운영자가 이 시스템의 상태를 확인하려면 CLI 실행 결과(JSON 출력)나 `data/legal/revision_state.json` 파일을 직접 열어봐야 한다.

## 12. 운영 서버 배포 시 필요한 조건

| 질문 | 답 (코드/설정 근거) |
|---|---|
| 서버가 켜져 있으면 자동 실행되는가? | **아니오.** A는 순수 CLI(사람이 쳐야 함), B는 Windows Task Scheduler 등록이 **전제조건**인데 `schtasks /query` 확인 결과 현재 미등록. 둘 다 서버가 켜져 있는 것만으로는 실행되지 않는다. |
| Dashboard가 실행 중이어야 하는가? | **아니오.** 두 시스템 모두 Dashboard(`dashboard.py`)와 무관한 완전 별도 프로세스(§11에서 확인한 대로 Dashboard는 이 시스템을 알지도 못함). |
| Blog Scheduler가 실행 중이어야 하는가? | **아니오.** §5에서 교차 호출 0건 확인. |
| Calculator 관련 프로세스가 필요한가? | **아니오.** 마찬가지로 독립. |
| 별도 scheduler 등록이 필요한가? | **예, B만 해당.** `docs/RMS_SCHEDULER_SETUP.md` 절차대로 Windows Task Scheduler에 `run_scheduled_check.bat`를 "매년 12/1" 트리거로 직접 등록해야 함(현재 미등록, §12 재확인). A는 자동 실행 경로 자체가 코드에 없으므로, 서버에서 자동화하려면 **A용 스케줄 작업을 별도로 새로 만들어야 함**(현재 존재하지 않음 — 이번 작업은 진단 전용이라 만들지 않음). |
| **Windows 전용 이슈** | `run_scheduled_check.bat`는 `.venv\Scripts\activate`(Windows 배치 문법)를 사용 — 리눅스 서버로 배포 시 이 launcher 자체가 그대로 작동하지 않음(cron+venv activate 스크립트로 별도 재작성 필요, 이번 진단 범위 밖이라 수정하지 않음). |

Windows Task Scheduler 등록 여부 확인(READ-ONLY):
```
schtasks /query /fo LIST | grep -i "RMS\|법령\|revision"  → 결과 없음(미등록 확정)
```

## 13. 발견된 문제 (수정하지 않음, 위치·영향만 보고)

1. **A(`revision_detector`) 사실상 비활성**: `legal_master.yaml`의 8개 엔티티 전부 `verification.source_url` 미입력. 코드는 완성돼 있으나 데이터 누락으로 실행해도 `checked:0`(전부 skip)에 그침. 위치: `docs/legal_basis.master.yaml`. 영향 범위: A 시스템 전체 무력화(단, WP/Content 등 다른 곳엔 영향 없음).
2. **B의 "annual check" 트리거 로직이 파일 존재 여부만 검사**: `scripts/rms_annual_check.py:20-21`(`draft_file.exists()`)가 **내용이 아니라 파일 존재만** 검사. 현재 `docs/legal_basis.draft.yaml`에 과거 남은 draft 1건(`unemployment-benefit.benefit_amounts.min_wage_hourly: 10500`, `rms_status` 필드 없음 — `create_draft()` 정규 산출물 형식과도 다름, 수동/테스트로 만들어진 것으로 추정)이 **이미 존재**하므로, 지금 이 상태로 연간 점검이 실행되면 실제로 올해 새로 감지된 변경이 없어도 "변경 있음(회귀 실행)" 분기를 타게 된다. 위치: `scripts/rms_annual_check.py:20`. 영향 범위: B의 "변경없음" 자동 알림 신뢰도(오탐 가능성), 실제 데이터 변경은 유발하지 않음(회귀 테스트만 추가 실행됨).
3. **B의 Windows Task Scheduler 미등록**: 문서상 설계는 있으나 실제 등록이 안 돼 있어 **현재 아무 것도 자동 실행되지 않는다.** 서버 배포 전 반드시 사람이 직접 등록해야 함(§12).
4. **Telegram 발송 경로 이원화**: A는 `telegram_ops.notify_level`(이벤트 게이팅 있음), B는 `telegram_notifier.notify/send_message`(게이팅 없음, 토큰만 있으면 항상 발송) — 두 경로가 통일돼 있지 않아 향후 "왜 이 알림은 TELEGRAM_EVENTS로 안 꺼지지?"라는 혼동 소지가 있음(현재는 정상 동작, 개선 여지로만 기록).

## 14. Regression 결과

```
976 passed, 3 failed, 3 skipped (100.6s)
```
`test_image_pipeline_p1/p2/p3.py`의 cp949 실패 — 기존에 이미 flaky로 확인된 것과 동일 계열(EXISTING/UNRELATED). **오늘 진단으로 인한 신규 실패 0건.**

---

## STEP 15 — 최종 경로 다이어그램

```
[A. revision_detector — 실제 자동 hash 비교 코드]
main.py --detect-revisions (사람이 CLI 실행)
      ↓
legal_master.yaml 8개 엔티티 순회
      ↓
verification.source_url 있음? ── NO(8/8 현재 전부 NO) → skip, 아무 것도 안 함
      ↓ YES(현재 해당 없음)
공식 소스 fetch → hash 비교
      ↓
 ┌────┴────┐
동일        변경
 ↓           ↓
STOP     상태갱신 + Telegram(개별+요약)
              ↓
             STOP (legal_master/registry/Calculator/Blog/WP 전부 미접촉)


[B. RMS — 사람 주도 체크리스트 + 스테이징 승격]
(Windows Task Scheduler, 연1회 12/1 — 현재 미등록)
      ↓
scripts.rms_check (인자없음) → 현재값 9개 항목 콘솔 출력만
      ↓
docs/legal_basis.draft.yaml 파일 존재? ── NO → Telegram "변경없음"
      ↓ YES(현재 이 상태 — 과거 잔여 draft 때문)
scripts.rms_regression 실행(자체 알림)

(별도, 사람이 언제든 수동 실행 가능)
사람이 정부 사이트 확인 → rms_check.py --draft 실행
      ↓
create_draft() → docs/legal_basis.draft.yaml 갱신(master 미접촉) + Telegram
      ↓
(사람이 검토) rms_promote.py --approve → APPROVED
      ↓
promote() → 회귀테스트 PASS 시 → legal_basis.master.yaml 갱신 + Telegram + Audit기록
```

---

## STEP 13 — 최종 판정표

| 항목 | 결과 |
|---|---|
| 감지 기능 존재 | PASS(단, A는 데이터 누락으로 사실상 비활성 — §9/§13-1) |
| 자동 실행 여부 | A: 없음(수동만) / B: 설계는 있으나 미등록(현재 없음) |
| 감지 주기 | A: UNCONFIRMED(자동 주기 자체가 없음) / B: 연 1회, 12월 1일(문서 명시, 시:분 UNCONFIRMED) |
| 실행 시각 | A: N/A / B: UNCONFIRMED(문서에 날짜만 있고 시각 없음) |
| 시간대 | UNCONFIRMED(코드/문서 어디에도 타임존 명시 없음, 서버 로컬시간 추정만 가능) |
| 외부 Scheduler 필요 | B만 YES(현재 미등록) / A는 필요 시 별도 신설해야 함(현재 없음) |
| Dashboard 필요 | NO(둘 다 무관) |
| Calculator Scheduler 의존 | NO |
| Blog Scheduler 의존 | NO |
| Detect Only | PASS(A 완전 준수) / B는 draft까지는 PASS, promote는 사람이 여는 별도 게이트(원칙 위반 아님, 구조가 다름을 구분 보고) |
| 변경 시 Telegram | PASS(A: mock 테스트로 2건 발송 확인) |
| 변경 없을 때 Telegram | PASS(A: mock 테스트로 0건 확인) |
| Calculator 자동 수정 | 0 / PASS |
| Blog 자동 수정 | 0 / PASS |
| WP 호출 | 0 / PASS |
| WP Media 호출 | 0 / PASS |
| DB 의도 외 변경 | 0 / PASS |

---

## FINAL VERDICT: **PASS WITH ISSUES**

Detect-Only 경계, Telegram 조건부 발송(변경시만), Scheduler 독립성, DB/Golden10/Blog 무변경은 전부 코드 검토 + 안전한 mock 테스트로 확인됐다(PASS). 다만 다음 이유로 "완전 PASS"가 아니라 "PASS WITH ISSUES"로 판정한다:

1. **감지 주기가 코드로 확정되지 않는다** — A는 자동 주기 자체가 없고(수동 CLI만), B는 문서상 "연 1회 12/1"이나 실제로는 Windows Task Scheduler에 **등록돼 있지 않아 현재 전혀 실행되지 않는 상태**다.
2. A 시스템은 **완성된 자동 감지 코드가 있음에도 대상 데이터(source_url) 누락으로 사실상 아무것도 감지하지 못하는 상태**다.
3. B의 "변경없음" 자동 알림 로직이 파일 내용이 아닌 존재 여부만 검사해 **현재 남아있는 과거 draft 때문에 오탐 가능성**이 있다.

이번 진단에서는 지시대로 **어떤 코드/config/데이터도 수정하지 않았다.** 위 3가지는 문제 위치와 영향 범위만 보고하며, 실제 조치(source_url 채우기, 미등록 스케줄 등록, 파일-존재 검사를 내용 기반으로 바꾸는 것 등)는 별도 승인 후 후속 작업으로 남긴다.
