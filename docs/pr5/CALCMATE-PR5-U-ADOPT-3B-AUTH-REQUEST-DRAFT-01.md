# CALCMATE-PR5-U-ADOPT-3B-AUTH-REQUEST-DRAFT-01 (FINAL-DRAFT-03)

**문서 상태: DOCUMENT_DRAFT / NOT_APPROVED / NOT_ADOPTED**

- 작성 기준일: 2026-12-05
- 근거 출처:
  - (a) Notion 「계산기 품질강화」 결정 기록. 페이지 ID `3f5d5decc0e78122bd29e4bf39278732`
  - (b) 이 대화의 승인된 실행 출력: F6 1차 실행, REV2.11 재실행
- 문서 목적: U-ADOPT-3b 실행 승인 요청 준비
- 파일 저장: NOT_GRANTED
- 문서 채택: NOT_GRANTED
- U-ADOPT-3b 실행: NOT_GRANTED

> 이 문서는 실행 승인을 요청하기 위한 후보 문서다. 이 문서를 작성·저장·승인해도, 별도의 명시적 권한 부여가 없으면 다음 권한은 생기지 않는다: 파일 사용, 코드 실행, 테스트, Git 작업, Archive, Register 반영, 배포.

## 0. 증거 및 상태 표기

| 표기 | 의미 |
|---|---|
| CONFIRMED | 이 대화에서 확인할 수 있는 승인된 실행 출력, 또는 대조한 결정 기록 원문으로 사실을 확인한 경우. 실행 담당자의 보고만 확인한 경우에는 USER_REPORTED로 표시한다 |
| USER_REPORTED | 사용자나 실행 담당자가 보고한 사실. 독립적으로 재측정하지 않음 |
| NOT_VERIFIED | 증거가 부족하거나 독립 검증을 마치지 못함 |
| SOURCE_REQUIRED | 판단에 필요한 원문 출처를 확보하지 못함 |
| OPEN / PENDING | 미결 사항 |
| NOT_GRANTED | 해당 작업 권한이 부여되지 않음 |
| NOT_AUTHORIZED | 해당 작업 권한 없음 |
| HOLD | 보류 상태 |

Notion에 기록되어 있다는 사실과, 그 기록에 적힌 실행 결과를 독립적으로 검증했다는 사실은 구분한다.

## 1. 문서 목적 및 상태

U-ADOPT-3b 실행 승인에 필요한 다음 내용을 정리한다: 기존 승인, 실행 결과, 미결 결정, 선행조건, 실행 후보 절차, 권한 경계.

현재 상태: `DOCUMENT_DRAFT / NOT_APPROVED / NOT_ADOPTED`

## 2. U-ADOPT-3b 정의와 적용 범위

- F1=A에 따라 3a와 3b를 분리하고, 각각 따로 승인한다.
  - 3a: 도구 작성, 정적 검토, PIC 보고. 실행은 하지 않는다.
  - 3b: §2 step 1~8을 하나의 연속 절차로 1회 실행한다.
  - 이 분리는 Notion 결정 기록 원문과 대조해 CONFIRMED. 채택 spec §2의 본문은 SOURCE_REQUIRED.
- F7=B에 따라 Rev6 전체 동일성은 3b의 선행조건이 아니다. 보고서에는 `REV6_FULL_IDENTITY: NOT_VERIFIED`를 유지한다. (CONFIRMED, 결정 기록)
- 채택 spec의 SHA-256 기준값은 `2341abf0a0b31e74ee8b48584da6c3e9acb0a96a95199bd9a8e83b4c95e58b4a`이다.
  - 이 기준값은 결정 기록에 있다.
  - 실제 파일이 지금도 같은지, 실제 경로가 어디인지는 NOT_VERIFIED.
- K1-7(D-5)에 따라 Archive(F3-2)와 Notion 요약(F9=C)은 3b 실행 범위에서 빼고 별도로 승인한다. (CONFIRMED, 결정 기록)

## 3. 기존 승인 및 실행 완료 사실

| 항목 | 기록상 상태 | 증거 등급 및 한계 |
|---|---|---|
| U-ADOPT-3a | 완료 보고 | USER_REPORTED |
| 3a-R1 A1/A2 staging | 정적 산출물 작성 및 검토 | USER_REPORTED. 승인 기록 있음 |
| DIFF_REVIEW_PASS | 승인 기록 있음. hunk 수 정정: meas_ta 20, audit 4 | CONFIRMED (기록 대조) |
| STATIC_ARTIFACT_ADOPTION | A1/A2 SHA에 한정해 채택 승인 | CONFIRMED (기록 대조) |
| D-F3 r1 caller: 검토 승인 | READONLY_REVIEW_PASS. 검토 시점 기준 SHA는 `5256afcc…deef5`, 9,295 B | CONFIRMED (이 대화의 승인 기록) |
| D-F3 r1 caller: 실행 시점 동일성 | REV2.11의 P0와 P0R 출력이 PASS. 기준 SHA와 크기 일치, 측정 중 변동 없음. 마지막 확인은 T3 실행 직전 | CONFIRMED (대화 내 실행 출력) |
| D-F3 r1 caller: T3 이후 및 현재 동일성 | 재측정하지 않음 | NOT_VERIFIED |
| F6 1차 실행 | `STOPPED:T3:POSTPROCESS (49)` | CONFIRMED (대화 내 실행 출력) |
| F6 REV2.11 재실행 | `F6_OVERALL=AGGREGATE_MATCH` | §4.2 참조 |
| D-A6 후속 단계 | U-ADOPT-3b 승인 요청 준비 | CONFIRMED (기록 대조) |

정적 산출물 채택은 다음을 인증하지 않는다: 런타임 유효성, 테스트 통과, 실제 동작 정확성, 3b 실행 준비 완료.

## 4. F6 실행 결과와 한계

### 4.1 1차 실행

- **CONFIRMED (대화 내 실행 출력):** `T3=NOT_VERIFIED:POSTPROCESS:RuntimeException`, 종료 코드 49. 이에 따라 `STOPPED:T3:POSTPROCESS`가 되었고, T4와 T5는 실행하지 않았다. 이 이력은 보존한다.
- **원인 판단:** 함수 출력에서 배열 언래핑이 일어났다는 분석은 REV2.11 정적 검토의 결론이다. 이 검토는 `STATIC_REVIEW_PASS_WITH_LIMITATIONS`로 사용자 승인을 받았다.
- **NOT_VERIFIED:** 1차 실행의 예외 메시지 원문은 관측하지 못했다.
- **참고:** REV2.11 재실행에서 같은 구간이 예외 없이 통과했다. 이 사실은 대화 내 출력으로 CONFIRMED.

### 4.2 REV2.11 재실행

**(a) 대화에 표시된 실행 출력: CONFIRMED**

| 단계 | 결과 |
|---|---|
| P0 / P0R | PASS |
| P1 | C1~C5 모두 PASS |
| T1 | PASS |
| T2A | `GIT_EXIT=0`, OBSERVED |
| T2B | `GIT_EXIT=0`, OBSERVED |
| T3 | caller 출력 중 아래 항목 |
| T4 | `ENTRIES=1`, `PIDS=14224`, UNIQUE_PID, OBSERVED |
| T5 | 변수 6개 모두 False, OBSERVED |

T3의 caller 출력 항목:
- `A1_SHA=OK S1_SHA=OK S2_SHA=OK S12_SHA=OK`
- `GIT_EXIT_CODE: 0`
- `RESULT: OK`
- `COUNTS: total=6 bang=6 other=0`
- `JUDGEMENT: AGGREGATE_MATCH`
- `PYTHON_EXIT=0`, `CALLER_EXIT=0`
- `T3=PASS`

**(b) 실행 담당자의 서술: USER_REPORTED**

출력 줄로 직접 증명되지 않는 사항이다.
- 각 단계를 직전 단계의 결과를 확인한 뒤 순차로 실행했다.
- Git 호출 3회, Python 호출 1회, 재시도 0회였다.
- Table 6은 실행하지 않았다.
- 파일 생성, 수정, 저장은 없었다.

### 4.3 결과 해석

`AGGREGATE_MATCH`는 지정된 개수가 일치한다는 뜻일 뿐이다. 다음은 보증하지 않는다.
- 경로 집합의 완전한 동일성
- 파일 내용의 동일성
- T3 이후 caller 파일의 동일성
- U-ADOPT-3b 실행 준비 완료
- U-ADOPT-3b 실행 승인

### 4.4 잔여 NOT_VERIFIED

- Q4 경로 집합
- T3 이후 caller SHA
- Git R/C 레코드 형식
- T5에서 확인하지 않은 Python 프로세스 환경
- T4 PID 14224의 정체 및 종료 상태
- 잔여 프로세스 및 잠금 상태
- `--no-optional-locks`의 실제 효과

### 4.5 충돌 C-1: F6와 UD-5

- F6가 "UD-5 현재 기준선 READ_ONLY 재측정 승인 여부"와 연결된 항목으로 적힌 기록이 있다.
- F6=B 결정과 REV2.11 실행은 완료되었다.
- 그런데 기준 상태에는 `UD-5: NOT_AUTHORIZED`가 그대로 남아 있다.

판정: `OPEN / USER_DECISION_REQUIRED`

F6 실행을 UD-5 수행 승인으로 확대 해석하지 않는다. UD-5 권한은 별도 승인 전까지 `NOT_AUTHORIZED`로 둔다.

## 5. 기존 결정 및 적용 범위

| ID | 기록상 내용 | 현재 처리 |
|---|---|---|
| F1=A | 3a와 3b를 분리하고 각각 별도 승인 | CONFIRMED (결정 기록) |
| F6=B | 3b 전에 READ_ONLY 기준선을 확인. 실제 실행은 별도 승인 대상 | CONFIRMED (결정 기록). REV2.11로 실행 완료. UD-5 권한과는 별개 |
| F7=B | Rev6 전체 동일성은 3b 선행조건이 아님 | CONFIRMED (결정 기록) |
| F8=A | 아래 상세 참조 | CONFIRMED (결정 기록). §9.1 원문은 SOURCE_REQUIRED |
| F9=C | Notion 요약과 Archive 원본을 분리 | CONFIRMED (결정 기록) |
| K1-2 / D-3 | T-A 기한 1800초. `run/command.txt`를 기록한 시각부터 계산. 강제 종료 권한 없음 | CONFIRMED (결정 기록). 1800초가 적절한지는 NOT_VERIFIED |
| K1-3 / D-4 | 기한 안에 종료 증거가 없으면 다음 순서로 처리: `INCOMPLETE (TIMEOUT)` 기록, `AUDIT_INCOMPLETE(TIMEOUT)` 기록, TA_POST, §8.3 잔존 확인 | CONFIRMED (결정 기록) |
| K1-7 / D-5 | Archive와 Notion 요약은 3b 범위 밖 | CONFIRMED (결정 기록) |
| D-A2 | C1 원본은 `SUPERSEDED_REFERENCE_ONLY / PRESERVATION_NOT_GUARANTEED` | CONFIRMED (결정 기록) |
| D-A5 | Register 반영은 별도 승인 | CONFIRMED (결정 기록) |

**F8=A 상세**
- 3b 승인 범위에 TA_CMP를 조건부로 포함한다.
- 실행 조건: `PROCESS_EXIT_CONFIRMED`이고 §9.1의 1~3순위 조건이 없을 때만 실행한다.
- 실행하지 않으면 `T_A_ISOLATION: NOT_EVALUATED`로 보고한다.
- T-A가 시작된 뒤에는 Step 8 Report를 실행한다.
- T-A가 시작되기 전에 중단하면 P-b에 따라 중단 통지만 남긴다.
- 프로세스의 중지, 종료, 재시작, 조작은 포함하지 않는다.
- 이 조건부 결정은 실제 3b 실행 승인과 별개다.

**프로세스 판정 원칙** (CONFIRMED, 결정 기록)
- 명령행을 읽을 수 없는 프로세스는 `PROCESS_STATE_UNDETERMINED`로 취급한다.
- 사전 제외 목록은 두지 않는다.
- 이 상태만으로 PASS를 부여하지 않는다.

**DEC-10 및 DEC-11**
- DEC-10의 R-1~R-3이 3a-R1에 반영되었다는 기록이 있다.
- DEC-11의 규칙 1~10이 F6에서 사용되었다는 기록이 있다.
- 반영이나 사용 사실만으로 별도 결정이 확정되었다고 단정하지 않는다.
- 현재 상태: `IMPLEMENTATION_OR_USAGE_RECORDED / FORMAL_DECISION_STATUS_NOT_VERIFIED`

## 6. 미결 DEC 항목 (모두 PENDING)

아래는 기존 기록에 있는 권고안 또는 후보안이다. 채택된 결정이 아니다.

| ID | 쟁점 | 기록상 권고 또는 후보 | 상태 |
|---|---|---|---|
| DEC-2 | 종료 코드 2와 64 | A안: 도구 고유 코드로 구분하고 Report에 명시 | PENDING |
| DEC-3 | 위치 가드 | A안: 현행 채택 | PENDING |
| DEC-4 | 보호 이름 제외 | A안: 현행 채택, 제외 개수 보고 | PENDING |
| DEC-5 | env.txt 기록 시점 | A안: §2의 env -u를 적용한 뒤의 프로세스 환경으로 주석 | PENDING |
| DEC-6 | 신규 코드의 §9 매핑 | NETWORK_UNPARSED는 EXTERNAL과 같은 효과, OPEN_MODE_UNDETERMINED는 WRITE와 같은 효과, OUTSIDE_SIDE는 정보성 행으로 판정에서 제외 | PENDING |
| DEC-7 | data/** 집계 | 일반 파일과 단순 subtree는 현행 유지 | PENDING |
| DEC-8 | TA_CMP 열 비교 | 모든 열을 엄격 비교하고, 디렉터리 mtime 변화는 별도 표시 | PENDING |

항목별 부연:
- DEC-4: 같은 basename을 가진 무관한 파일이 누락될 위험이 있음을 표시한다.
- DEC-5: LOCAL_MODE의 원래 셸 상태는 `NOT_RECORDED`로 둔다.
- DEC-6: NETWORK_UNPARSED 매핑은 후속 기록에서 "§9 확인 전 조건부 제안"으로 낮춰졌다. §9 원문을 확보하기 전에는 확정하지 않는다.
- DEC-7: preflight find 기준과의 동일성은 NOT_VERIFIED.
- DEC-8: §9에 미치는 영향은 NOT_VERIFIED.
- DEC-1과 DEC-9는 이 문서에서 새로 결정하지 않는다.

## 7. 미결 OI 항목

| ID | 기록상 내용 | 상태 |
|---|---|---|
| OI-15 | AGGREGATE_MATCH 토큰을 meta에 기록할지 여부 | NOT_VERIFIED |
| OI-16 | R-2 예외 경로의 END_TIME_NS 계약 | NOT_VERIFIED |
| OI-17 | R-3 samples / config_sha_match 인터페이스 | NEEDS_SPECIFICATION |
| OI-18 | 실행 승인 요청서 §7과 §10의 허용 명령 범위 충돌 | NEEDS_CORRECTION. 해소 여부는 SOURCE_REQUIRED |
| OI-4~OI-10 | D-A6에서 "3b 승인 요청서에서 정리"하도록 지정한 항목 | SOURCE_REQUIRED |

- OI-15~OI-17은 구현에 반영되었는지와 별개로 승인 상태를 확인해야 한다. 현행 동작을 수용할지, 3a를 개정할지는 미결이다.
- OI-4~OI-10은 원문을 확보하기 전에는 내용을 추정하거나 채우지 않는다.

## 8. K1 및 3b 운영 절차 미결 항목

| 항목 | 후보 또는 미결 내용 | 상태 |
|---|---|---|
| §8.1 실행 방식 | 강제 종료 없이 실행하고 종료 코드를 기록하는 방식 | PENDING |
| Timeout 감지 | 래퍼가 경과 시간을 직접 판정하거나, 외부에서 관측 | PENDING |
| env 제거 | POSIX `env -u` 또는 PowerShell 프로세스 범위 제거 | PENDING |
| timeout 이후 관측 | 사후 종료 여부를 append-only로 기록 | PENDING |
| §7.5 guard_blocked | 산출 기준 | PENDING |
| §7.4 L2 | 로드 판정 및 stderr 판독 범위 | PENDING |
| proc_check | 프로세스 판정 세부 기준 | PENDING |
| Report 조립 | 최종 Report 구성 및 기록 규칙 | PENDING |

**PD-5=B의 근거와 적용 범위**
- 이 ID는 이 대화의 F6 결정 표(REV2.9와 REV2.10의 §0)에 "PowerShell로 `env -u`를 대체"라는 뜻으로 나온다.
- 사용자 정정 지시에서도 PD-1~PD-5로 직접 언급되었다. 따라서 대화 안의 사용자 결정 ID로서 CONFIRMED.
- 원래 승인 문구를 다시 대조하는 것과 Notion 기록 여부는 SOURCE_REQUIRED.
- 이 결정은 F6 실행에만 적용된 것이다. 3b 실행 환경으로 자동 확장하지 않는다.

세션이나 앱이 종료될 때 background 프로세스가 어떻게 동작하는지는 NOT_VERIFIED.

## 9. §9.1 및 F3-1/F3-2 선행조건

### 9.1 §9 및 §9.1
- 원문 미확보: `SOURCE_REQUIRED`
- 1~3순위 세부 조건: `PENDING`
- F8=A와 DEC-6을 적용하려면 이 원문을 확인해야 한다.

### 9.2 F3-1 출력 루트
- 상태: `OPEN / NOT_APPROVED`
- 사용자가 절대 경로를 지정해야 한다.
- 경로를 지정해도 그 경로의 존재 확인, 생성, 쓰기 권한은 생기지 않는다.
- 보호 경로와 겹치는지 따로 확인해야 한다.

### 9.3 F3-2 보존
- 상태: `NOT_GRANTED`
- 3b 실행 범위에서 제외하고, Report 이후 별도 승인 대상으로 둔다.

## 10. 파일별 SHA-256 기준 및 검증 대상

아래 값은 기존 기록의 기준값이다. A1만 F6 T3 출력으로 일치를 확인했다. 현재 파일의 존재, 실제 경로, 해시를 새로 확인한 결과가 아니다.

`<SCRATCH>` = `C:\Users\연수\AppData\Local\Temp\claude\09a504428d95eb33\03b960a8-e827-42c3-bba0-56575b3e23d2\scratchpad`

| 대상 | 기록상 경로 | 기준 SHA-256 | 크기 | 등급 |
|---|---|---|---|---|
| A1 `meas_ta.py` | `<SCRATCH>\pr5cr-staging-r1\meas_ta.py` | `9ce835afb8e84dd98c206c55ba7d567272eb0419b3a49d5d4421b48e00f3143a` | 31,601 B | 아래 설명 참조 |
| A2 `pr5cr_ta_audit.py` | `<SCRATCH>\pr5cr-staging-r1\pr5cr_ta_audit.py` | `a965f4423e702cc510649930d8cd95e4c8dac2ca5009cfa83da30e091e315f15` | 16,460 B | USER_REPORTED. 경로는 기록에서 추론 |
| C1 `meas_ta.py` | `pr5cr-staging` 하위. 절대 경로 미확보 | `9ca15c70d9c2afa004a28d594e155e74b9a8f6b4ffefc934a170fb0a2d31aecd` | 28,789 B | USER_REPORTED |
| C1 `pr5cr_ta_audit.py` | `pr5cr-staging` 하위. 절대 경로 미확보 | `e176d5760c64973b3e24991bde0b9f9352dac83e8c57998c76f61a31b5ff9f02` | 16,155 B | USER_REPORTED |
| 채택 spec | 경로 미확보 | `2341abf0a0b31e74ee8b48584da6c3e9acb0a96a95199bd9a8e83b4c95e58b4a` | 미확인 | 현재 동일성과 경로 모두 NOT_VERIFIED |

**A1 등급 설명**
- CONFIRMED 범위: T3 출력의 `A1_SHA=OK S1_SHA=OK S2_SHA=OK S12_SHA=OK` 항목뿐이다. caller r1에 고정된 기준값(크기, SHA)과 대조한 결과이며, 시각은 2026-12-05T04:32:10Z다.
- 그 이후의 동일성은 NOT_VERIFIED.

**처리 원칙**
- C1은 보존이 보장되지 않는 참조 원본이다. 파일이 없거나 해시가 다를 때의 처리 기준은 OPEN이다.
- SHA 대조 방식 후보는 REV2.11 P0와 같은 읽기 전용 측정이다. 구체적인 실행 방법과 대상 접근은 별도 승인 전까지 수행하지 않는다.
- 하나라도 확인할 수 없거나 일치하지 않으면 3b 진입을 중단하는 안을 제안한다. 이것은 아직 승인된 중단 규칙이 아니다.

## 11. U-ADOPT-3b 실행 후보 절차

상태: `PROPOSED / NOT_APPROVED`

채택 spec의 §2 전문과 §9/§9.1 원문을 다시 대조하기 전에는 아래 내용을 최종 실행 명령으로 취급하지 않는다.

1. 별도로 승인된 범위에서 A1, A2, C1, 채택 spec의 SHA 기준을 확인한다.
2. F3-1 출력 경로가 보호 경로와 겹치는지 확인한다.
3. §2 step 1~8의 원문 순서와 각 명령을 확보한다.
4. 승인된 실행 범위에서 TA_PRE, T-A, TA_POST를 진행하고 잔여 프로세스를 확인한다.
5. F8=A 조건이 충족되는 경우에만 TA_CMP를 조건부로 실행한다.
6. T-A가 시작된 뒤에는 Step 8 Report를 구성한다. T-A 시작 전에 중단하면 P-b에 따라 중단 통지만 남긴다.
7. 결과에 `REV6_FULL_IDENTITY: NOT_VERIFIED`를 유지한다.

**사전 경고: PID 13304와 14224**

- 근거 (CONFIRMED, 기록 원문 존재): Notion 기록에 다음 두 문장이 있다.
  - "PID 13304 및 14224는 명령행을 읽을 수 없어 T-A pytest 일치 여부를 판정할 수 없었음"
  - "PID 13304·14224는 PROCESS_STATE_UNDETERMINED 예상"
- 판독 불가라는 내용 자체는 그 기록이 "사용자 제출 보고 기준"으로 명시한 것이므로 USER_REPORTED.
- 예상되는 영향:
  - 두 PID가 `PROCESS_STATE_UNDETERMINED`로 남을 수 있다.
  - 그러면 `PROCESS_EXIT_CONFIRMED`를 얻지 못할 수 있다.
  - 그 경우 F8=A 조건이 충족되지 않아 TA_CMP를 실행하지 않고 `T_A_ISOLATION: NOT_EVALUATED`로 끝날 수 있다.
- 14224: F6 T4에서 포트 8000의 유일한 Listen PID로 관측되었다(CONFIRMED, 대화 내 출력). 정체와 현재 상태는 NOT_VERIFIED.
- 13304: 이 대화의 실행에서는 관측되지 않았다. 현재 상태는 NOT_VERIFIED.

각 step의 정확한 순서와 조건은 §2, §8, §9, §9.1 원문을 대조한 뒤 확정해야 한다.

## 12. 중단 조건 후보

아래는 제안된 중단 조건이며, 아직 승인된 규범이 아니다.

- SHA가 일치하지 않거나 확인할 수 없는 경우
- F3-1 경로가 보호 경로와 겹치는 경우
- 환경변수 제거 상태를 확인할 수 없는 경우
- 래퍼가 필수 기록을 남기지 못한 경우
- 도구 종료 코드가 0이 아닌 경우: T-A 전에 중단한다. DEC-2의 결정 여부와 무관하게 적용한다.
- §9.1 1~3순위 조건 때문에 TA_CMP를 실행할 수 없는 경우
- 승인 범위 밖의 명령이 필요한 경우
- OI-18의 명령 범위 충돌이 해소되지 않은 경우

재시도, 프로세스 강제 종료, 프로세스 조작은 별도 권한 없이는 수행하지 않는다.

## 13. 권한 및 금지 범위

| 항목 | 상태 |
|---|---|
| DEC-2~DEC-8 결정 승인 | NOT_GRANTED |
| DEC-10/DEC-11 확정 기록 | NOT_GRANTED |
| U-ADOPT-3b 실행 | NOT_GRANTED / NOT_READY |
| A1/A2를 3b에 사용 | NOT_GRANTED |
| SHA 대조 실행 | NOT_GRANTED |
| AST_PARSE / Python / Git / 테스트 | NOT_GRANTED |
| F3-2 보존 | NOT_GRANTED |
| Register 업데이트 | NOT_GRANTED |
| Archive | NOT_GRANTED |
| UD-5 | NOT_AUTHORIZED |
| E-a~E-d | NOT_APPROVED |
| CI / Build / Deploy | NOT_GRANTED |
| HOLD 해제 | NOT_GRANTED |

## 14. 사용자 승인 요청 항목

1. DEC-2~DEC-8 각 항목: 권고안 채택, 다른 안 지정, 미결 유지 중 선택
2. DEC-10과 DEC-11을 정식 결정으로 확정 기록할지 여부
3. OI-15~OI-17: 현행 동작 수용 또는 3a 개정
4. OI-4~OI-10 원문 확보 및 처리
5. OI-18의 §7/§10 명령 범위 충돌 해소
6. 운영 절차 결정: §8.1, guard_blocked, L2, proc_check, Report 조립 등
7. §9와 §9.1 원문 확보 및 순위 조건 확인
8. F3-1 출력 루트 절대 경로 지정
9. C-1: F6와 UD-5의 관계 판단
10. A1/A2/C1/spec SHA 대조 실행 승인
11. 선행조건 해소 후 U-ADOPT-3b 실행 승인

각 결정의 승인과 실제 파일 사용·실행은 별개의 권한으로 취급한다.

## 15. 미해결 사항 및 출처 요구 목록

**SOURCE_REQUIRED**
- OI-4~OI-10 원문
- OI-18 해소 여부
- §2, §9, §9.1 본문
- C1 원본의 절대 경로
- 채택 spec의 실제 경로
- Register 및 A2 brief 위치
- PD-5 원래 승인 문구 재대조 및 Notion 기록 여부

**NOT_VERIFIED**
- A2 현재 파일의 실제 SHA
- C1 원본의 존재 및 현재 SHA
- 채택 spec의 현재 동일성
- T3 이후 A1과 caller의 동일성
- 1차 F6 예외 메시지 원문
- Q4 경로 집합
- Git R/C 레코드 형식
- T5에서 확인하지 않은 Python 프로세스 환경
- PID 14224의 정체 및 종료 상태
- PID 13304의 현재 상태
- 잔여 프로세스 및 잠금 상태
- DEC-10/DEC-11의 정식 확정 여부
- `env -u` 사용 가능 여부
- background 프로세스 동작
- §9.1 순위 조건의 실제 적용

**OPEN / CONFLICT**
- C-1: F6와 UD-5의 관계
- OI-18: 승인 요청서 §7과 §10의 명령 범위 충돌
- C1 파일이 없는 경우의 처리
- F3-1 출력 루트
- 3b 운영 절차 세부사항

## 16. 기준 상태 (변경하지 않음)

- `DEPLOY_FREEZE: HOLD`
- `Factory CI: HOLD`
- `Evidence Phase 1 HOLD: ACTIVE`
- `CQ-05 HOLD: ACTIVE`
- `REGISTER_UPDATE: NOT_GRANTED`
- `ARCHIVE: NOT_GRANTED`
- `U-ADOPT-3b: NOT_GRANTED / NOT_READY`
- `UD-5: NOT_AUTHORIZED`
- `E-a~E-d: NOT_APPROVED`
- `REV6_FULL_IDENTITY: NOT_VERIFIED`
