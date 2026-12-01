# External Integrity Runbook — 운영 파일을 읽지 않는 테스트 실행

CALCMATE-CALCULATOR-QUALITY-R42. 테스트 프로세스(및 AI 에이전트)가 운영 파일 내용을 읽지 않고도
"테스트 실행 중 운영 파일이 바뀌지 않았다"를 입증하기 위한 운영자 절차다.

## 1. 두 가지 모드

| 모드 | 설정 | 운영 파일 내용 읽기 | 무결성 판정 주체 |
|---|---|---|---|
| internal (기본) | `CALCMATE_TEST_INTEGRITY_MODE` 미설정 또는 `internal` | 세션 fingerprint는 운영 DB 5개·`config/config.yaml`·`config/secrets.yaml`의 내용을 읽지 않고 stat 메타데이터(크기·mtime_ns·파일 유형)만 비교하며, `data/logs/budget.json`만 SHA-256으로 읽는다(B1). 일부 테스트는 큐·budget 해시를 위해 내용을 읽는다 | `tests/conftest.py`가 세션 종료 시 판정(fingerprint 오류 표식은 fail-closed) |
| external | `CALCMATE_TEST_INTEGRITY_MODE=external` | 테스트 프로세스는 읽지 않는다 | 운영자가 실행하는 `scripts/test_integrity_snapshot.py` (pre → post → verify) |

R42는 internal 모드의 보호 동작을 바꾸지 않았다. 이후 CALCMATE-TEST-ISOLATION-B1(PR #7)에서 internal
세션 fingerprint 비교 방식이 위 표와 같이 바뀌었다(검증 범위: 가짜 저장소 대상 단위 테스트
`tests/test_conftest_fingerprint_meta.py`, 실제 운영 파일 대상 검증 아님). external 모드는 판정 책임을 운영자 도구로 옮긴 것이며,
external 실행의 pytest 결과만으로는 무결성이 확인된 것이 아니다.

## 2. 운영자가 정해야 하는 값 (아직 미확정)

- **결과 디렉터리** — 저장소 밖 절대경로. 도구는 만들지 않는다. 운영자가 미리 만들고, 운영자 계정만
  쓰기 가능하도록 ACL을 설정한다(설정 주체도 운영자가 정한다).
- **pre 만료 시간(분)** — `CALCMATE_TEST_PRE_MAX_AGE_MIN`과 `--max-age-min`에 같은 값을 쓴다.
  기존 제안값은 120분이며 확정 정책이 아니다.
- **운영 서비스 처리** — 기본 제안: 서비스는 유지하고, 사후 스냅샷에서 변화가 보이면 HOLD.
  서비스 중지는 별도 승인 사항이다.
- **`data/logs/pipeline.log` 포함 여부** — 현재 대상(TL-1)에 없다. 운영 서비스가 상시 기록하므로
  포함하면 HOLD가 잦아진다.

## 3. 절차

1. 사전 스냅샷(운영자)

   ```
   python scripts/test_integrity_snapshot.py pre --results-dir <결과 디렉터리>
   ```

   출력된 `run_id`를 기록한다. `result=failed`이면 진행하지 않는다.

2. 테스트 실행(external 모드)

   ```
   set CALCMATE_TEST_INTEGRITY_MODE=external
   set CALCMATE_TEST_RUN_ID=<run_id>
   set CALCMATE_TEST_INTEGRITY_DIR=<결과 디렉터리>
   set CALCMATE_TEST_PRE_MAX_AGE_MIN=<분>
   python -m pytest tests/test_integrity_snapshot_tool.py -p no:cacheprovider
   ```

   - `CALCMATE_TEST_INTEGRITY_MODE`는 정확히 `internal` 또는 `external`이어야 한다(대소문자·공백 차이 불가).
     그 외 값이면 conftest 로드 단계에서 운영 파일을 읽기 전에 거부된다.
   - external 모드에서 실행할 수 있는 테스트 파일은 `tests/test_integrity_snapshot_tool.py` 하나뿐이다.
     다른 파일·디렉터리·인자 없는 실행(testpaths 전체)·`--pyargs`는 테스트 모듈 수집 전에 거부된다.
   - 실행 경로는 반드시 `tests/` 아래 파일이어야 한다. `tests/` 밖의 테스트 파일을 지정하면
     `tests/conftest.py`(pre 검증 포함)가 로드되지 않는다. 저장소 루트 `conftest.py`(R49)가 external 모드에서
     허용 파일 외 실행을 거부하지만, `--noconftest`·`--confcutdir`·`-c`·`--rootdir`로 루트 conftest가 빠지거나
     `-p`·자동 로드 플러그인이 먼저 실행되는 경우는 막지 못한다 — 그런 실행은 금지.
   - **운영자 래퍼(R49)**: 위 `set` 다음 `python -m pytest …` 대신 아래를 쓸 수 있다. 실행되는 pytest 명령과
     테스트 범위·conftest 가드는 같고, 실행 전 검사와 실행 조건이 더해진다.

     ```
     python scripts/run_external_integrity_tests.py --check-only
     python scripts/run_external_integrity_tests.py
     ```

     - `--check-only`: 무결성 도구 로드와 실행 전 검사(아래 표의 "래퍼" 열: pytest 설정·가드 파일, 환경변수, pre.json)를
       수행하고, 통과하면 `command: …`와 `check-only: 검사 통과, pytest는 실행하지 않음`을 출력한 뒤 종료 코드 0으로
       끝난다. pytest는 실행하지 않으며, 0은 실행 전 검사 통과만 뜻한다. pre.json이 유효해야 통과하므로 1단계(pre) 이후에 쓴다.
     - 옵션 없이 실행: 같은 검사를 다시 수행하고, 통과하면 고정 명령으로 pytest를 실행한 뒤 `pytest_exitstatus: <코드>`와
       `integrity: NOT VERIFIED until operator post+verify returns NO_CHANGE`를 출력하고 pytest 종료 코드를 그대로
       돌려준다. 0은 pytest 통과일 뿐 무결성 PASS가 아니다. 래퍼는 post·verify를 실행하지 않으며, 운영자가 3·4단계를
       수행해 verify가 `NO_CHANGE`를 반환한 뒤에야 4절 판정 규칙을 적용한다.

     | 항목 | 직접 `python -m pytest …` | 래퍼 |
     |---|---|---|
     | pytest 명령·테스트 파일 | `tests/test_integrity_snapshot_tool.py -p no:cacheprovider` | 같음(고정) |
     | conftest(루트·tests) 가드, pre 검증 | 적용 | 적용 |
     | 실행 위치 | 현재 디렉터리에 따름 | 저장소 루트로 고정 |
     | 자동 로드(entry point) 플러그인 | 로드됨(conftest보다 먼저 실행) | `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`로 차단 |
     | 바이트코드(`__pycache__`) 기록 | 기록될 수 있음 | `PYTHONDONTWRITEBYTECODE=1` |
     | `PYTEST_ADDOPTS`·`PYTEST_PLUGINS` | 루트 conftest가 설정 단계에서 거부(플러그인 로드 이후) | 실행 전 거부 |
     | pytest 설정 파일의 `addopts`·다른 pytest 설정 파일 | 루트 conftest가 `addopts`와 설정 파일 경로(저장소 `pytest.ini`인지)를 확인 | 실행 전 거부(다른 pytest 설정 파일의 존재까지 확인) |
     | 가드·대상 파일 존재 | 존재 자체를 따로 확인하지 않음(없는 conftest는 로드되지 않는다) | `_pytest_config_errors()`가 저장소 루트 `pytest.ini`·`conftest.py`, `tests/conftest.py`, `tests/test_integrity_snapshot_tool.py`의 존재를 확인하고, 하나라도 없으면 pytest를 실행하지 않고 실행 전 거부 |
     | run_id 형식·결과 경로 경계, pre 유효성(만료 포함) | conftest가 세션 시작 전 확인 | 실행 전에도 확인 |
     | 같은 run_id의 post.json·verdict.json 존재 | 확인하지 않음 | 있으면 거부 |
     | 실행 전 거부 시 종료 코드 | — | 3(pytest의 내부 오류 코드와 같은 값이므로 메시지로 구분). 추가 인자는 argparse가 2로 거부 |

     래퍼를 거치지 않으면 위 추가 검사는 적용되지 않는다. 어느 쪽이든 실제 실행은 운영자 승인 후에만 한다.

   conftest는 pre.json을 검증하고, 하나라도 실패하면 세션 시작을 거부한다. 종료 시 터미널 요약의
   `CALCMATE EXTERNAL INTEGRITY (verdict deferred)` 구역에서 `session_start`, `session_end`,
   `pytest_exitstatus`, `deferred_check` 목록을 기록한다.

3. 사후 스냅샷(운영자, pytest 종료 후)

   ```
   python scripts/test_integrity_snapshot.py post --results-dir <결과 디렉터리> --run-id <run_id> --max-age-min <분>
   ```

4. 판정(운영자)

   ```
   python scripts/test_integrity_snapshot.py verify --results-dir <결과 디렉터리> --run-id <run_id> --max-age-min <분> --session-start <ISO> --session-end <ISO> --pytest-exitstatus <코드>
   ```

## 4. 판정 규칙 (fail-closed)

| 조건 | 판정 |
|---|---|
| verdict = NO_CHANGE, pytest_exitstatus = 0, 승인된 테스트가 모두 실행됨 | PASS |
| 위 핵심 조건은 충족하고, 사전에 명시적으로 허용한 비핵심 공백만 있음(예: external에서 skip된 운영 config `_root` 검사) | PASS WITH GAPS |
| verdict = CHANGED 또는 INVALID, post 누락, 도구 실패, 대상 집합 차이, 시각 연결 오류 | HOLD |
| pytest_exitstatus ≠ 0 | 테스트 실패(무결성과 별개로 보고) |

- 사전·사후 차이는 원인(테스트 vs 운영 서비스)을 추정하지 않고 HOLD한다.
- 핵심 무결성 증거(pre·post·verify)가 하나라도 없으면 PASS WITH GAPS도 쓰지 않는다.
- 미실행은 PASS가 아니다. 과거 실행 결과를 현재 결과로 쓰지 않는다.

## 5. 도구 계약 요약

- 대상은 도구 안의 상수 `TARGET_FILES`/`TARGET_DIRS`(TL-1)뿐이며 경로 인자를 받지 않는다.
  TL-1은 conftest internal fingerprint 대상 전체 + `data/sync/pending_sync.json`이다
  (conftest external 모드가 포함 관계를 시작 시 확인한다).
- 파일은 SHA-256, 디렉터리는 meta-v1(상대경로·크기·mtime_ns 정렬 SHA-256, conftest와 같은 규칙).
- 결과에는 해시·크기·mtime만 기록한다. 내용은 기록하지 않는다.
- pre와 post는 같은 `run_id`, 대상 목록 해시, 도구 소스 해시로 연결되고, post는 `pre_ref`로
  pre.json 파일 해시를 고정한다. verify는 이 연결을 검증한다. 기존 결과는 덮어쓰지 않는다(`x` 모드로 생성).
- verdict.json은 verify가 그 시점의 판정을 남기는 **기록**이다. `run_id`와 도구 소스 해시·`self_sha256`이
  기록되지만 대상 목록 해시나 pre/post 파일 해시는 담기지 않으며, **이 파일을 다시 읽어 검증하는 코드는 없다.**
  판정은 verify 실행 시점의 출력(`verdict=…`)과 종료 코드(NO_CHANGE면 0, 그 외 2, 거부 시 1)로 확인한다.
  인자 누락·형식 오류는 argparse가 종료 코드 2로 끝내며 `verdict=` 출력이 없다 — 0이 아니면 PASS가 아니다.
  나중에 verdict.json만 보고 판단하지 않는다(같은 OS 사용자 권한이면 고칠 수 있다).
- external 모드에서 conftest 가드는 테스트 실행 중 결과 디렉터리에 대한 쓰기 모드 `open`/`io.open`과
  `os.replace`/`os.rename`(대상 경로)을 차단한다. `os.open`·삭제·디렉터리 생성 등 다른 API와 테스트 수집·import
  시점은 이 가드의 범위 밖이다(완전한 쓰기 차단이 아님 — ACL은 7.1 참조).

## 6. 알려진 한계

- **위조 방지 아님(HMAC 미도입)**: 같은 OS 사용자 권한이면 결과 파일을 만들거나 고칠 수 있다.
  HMAC 도입은 별도 보안 설계·키 관리 승인 사항이다.
- external 모드에서 큐·budget 불변 확인은 테스트 단위가 아니라 세션 단위가 된다(원인 테스트 특정 불가).
- 아직 helper로 전환하지 않은 테스트(`tests/test_pending_sync_mutation_isolated.py`,
  `tests/test_calculator_storage_adapter.py` — 사용자 승인 대기)는 모듈 import 시점에 운영 큐를 읽는다.
  external 모드는 실행 범위를 `tests/test_integrity_snapshot_tool.py` 하나로 제한해(R47) 이 파일들이
  수집되기 전에 거부한다. 따라서 이 테스트들의 검증은 external 실행에서 공백이다.
- 운영 서비스가 실행 중이면 대상 파일이 바뀌어 HOLD가 날 수 있다.

## 7. 결과 파일 보호·플랫폼 제한·사전 확인 (R57·R58)

### 7.1 결과 디렉터리 ACL (권장, 운영자가 직접 설정)

- 결과 디렉터리는 **운영자 계정만 쓰기 가능**하게 둔다. 테스트 프로세스와 다른 계정에는 쓰기 권한을 주지 않는다.
- 도구의 검사(run_id 형식, 경계, 하드링크·symlink·파일 동일성)는 결과 디렉터리에 쓸 수 있는 사람이
  검사와 파일 열기 사이에 경로를 바꿔치는 경합(TOCTOU)을 **좁힐 뿐 완전히 제거하지 못한다**.
  남은 경합은 그 디렉터리에 쓸 수 있어야만 가능하므로, ACL 제한이 가장 효과적인 완화책이다.
- ACL도 같은 OS 사용자(운영자 본인 권한으로 실행되는 프로그램)의 행동은 막지 못한다. HMAC 미도입이므로
  같은 사용자 권한에서의 위조 가능성도 그대로다(6절).

### 7.2 도구가 하는 결과 파일 검사

- 읽기: 파일을 연 뒤 **같은 핸들**에서 일반 파일 여부, 경로가 symlink인지, 열린 파일과 현재 경로의 파일이
  같은지(장치·파일 번호), 하드링크 수가 1인지, 경로 해석이 바뀌지 않았는지 확인하고 통과해야 그 핸들로 읽는다.
  `pre_ref` 해시는 다시 읽지 않고 검증한 그 바이트로 계산한다.
- 쓰기: 기존 파일은 덮어쓰지 않는다(`x` 모드). 새 파일을 만든 직후 같은 검사를 하고, 실패하면 **내용을 쓰지 않고**
  거부한다. 이때 빈 파일이 남을 수 있다 — 그 run_id는 더 이상 쓸 수 없으므로 새 `pre`부터 다시 시작한다.
  빈 파일이 결과 디렉터리 밖(바꿔치기된 경로)에 생겼을 가능성이 있으면 운영자가 직접 확인한다.
- 경로 해석 오류(`OSError`)는 모두 거부로 처리된다(실행 중단, 결과 미기록).
- run 디렉터리 생성(`mkdir`)·결과 파일 생성(`x` 모드) 실패, 기록 도중의 I/O 오류는 traceback이 아니라
  "거부: …" 메시지로 끝난다(종료 코드 1, 다른 거부와 같음). 기록 도중 오류가 나면 **불완전한 파일이 남을 수 있으므로**
  그 run_id는 쓰지 말고 새 `pre`부터 다시 시작한다(같은 run_id의 재기록은 "기존 결과"로 거부된다).

### 7.3 플랫폼 제한

- 실행으로 확인된 환경: Windows · NTFS · Python 3.12 (하드링크 거부, 파일 동일성 비교, junction 경계 이탈 거부).
- Windows에서 symlink 생성 권한(개발자 모드 또는 관리자)이 없으면 symlink 경계 이탈 테스트는 **SKIP**되며
  검증되지 않은 것으로 본다(PASS 아님). 권한을 우회하지 않는다.
- 파일 번호(st_ino)를 제공하지 않거나 하드링크 수를 다르게 보고하는 파일시스템(FAT 계열, 일부 네트워크 드라이브 등)에서는
  검사가 **거부 쪽으로** 동작한다. 결과 디렉터리는 NTFS 로컬 디스크에 둔다.
- Linux·macOS, ReFS, 네트워크 드라이브에서의 동작은 검증되지 않았다.

### 7.4 도구 변경 후 호환성

- 스냅샷에는 도구 소스 SHA-256(`tool.source_sha256`)이 기록되고, 검증은 **현재 도구 소스와 같을 때만** 통과한다.
  도구 파일이 한 바이트라도 바뀌면 그 이전에 만든 pre/post는 의도적으로 거부된다.
- 따라서 도구를 수정·갱신한 뒤에는 진행 중인 run을 이어 쓰지 말고 **새 `pre`부터 다시 시작**한다.
  pre와 post·verify는 반드시 같은 도구 파일로 실행한다.

### 7.5 운영 스냅샷 생성 전 확인

1. 결과 디렉터리: 저장소 밖 절대경로, 운영자만 쓰기 가능, NTFS 로컬 디스크.
2. 도구 파일이 이번 실행 동안 바뀌지 않을 것(바뀌면 새 run으로 다시 시작).
3. 같은 run_id의 post.json·verdict.json이 이미 없을 것.
4. 운영 서비스가 대상 파일을 바꿀 수 있으면 CHANGED → HOLD가 날 수 있음을 감안한다.
5. 운영 스냅샷(`pre`·`post`)은 운영 파일(DB·config·secrets·budget·큐 포함)을 SHA-256용으로 읽는다 —
   실행 전에 운영자(사용자)의 명시적 승인을 받는다. AI 에이전트는 실행하지 않는다.
6. 실행 전후로 저장소 기준선(branch·HEAD·staged·modified·untracked와 그 해시)을 기록해 비교한다.
   예상하지 못한 차이가 있으면 결과와 무관하게 HOLD한다.

### 7.6 미결정 사항 (사용자 결정 대기 — 현재 동작만 기록)

- **verdict.json의 지위**: 현재 verify가 판정을 기록할 뿐 이 파일을 다시 읽어 검증하는 코드는 없다
  (도구 소스 해시·`self_sha256`은 기록만 된다). 기록용으로 확정할지, 자동 검증 대상에 포함할지는 정해지지 않았다.
  정해지기 전까지 판정은 verify 실행 시점의 출력과 종료 코드로 확인한다(5절).
- **결과 호환성**: pre/post는 현재 도구 소스 SHA-256과 일치해야만 통과한다. 결과 형식 버전은 도구 소스 버전과
  따로 관리되지 않는다(`schema_version`은 있으나 도구 변경과 별개로 쓰이지 않는다). 다음 중 어느 정책을 택할지는
  정해지지 않았다 — A: 현재 유지 / B: 별도 결과 형식 버전 도입 / C: 검토된 도구 해시 허용 목록(검증 범위가 넓어짐) /
  D: 버전 불일치 시 항상 새 pre. 정해지기 전까지는 현재 동작(A·D와 같음)대로 도구가 바뀌면 새 pre부터 시작한다.
- **이전 결과의 존재 여부**: 운영 결과 디렉터리에 이전 pre/post/verdict가 있는지는 확인되지 않았다(조회하지 않음).
