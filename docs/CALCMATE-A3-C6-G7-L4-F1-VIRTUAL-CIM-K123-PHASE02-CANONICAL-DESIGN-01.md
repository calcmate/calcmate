# CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM-K123-PHASE02-CANONICAL-DESIGN-01

## 0. 문서 메타데이터 및 상태

| 항목 | 값 |
|---|---|
| 문서 상태 | **DRAFT — USER REVIEW REQUIRED** |
| 지위 | Phase-02 통합 설계 명세 초안 (canonical 최종 승인: 미완료) |
| 생성 근거 | 사용자 승인 "K123-PHASE02-CANONICAL-DESIGN-DOCUMENT-CREATE-01" (2026-11-10) |
| 원천 | K123-PHASE02-CANONICAL-DESIGN-DRAFT-READONLY-01 (채팅 초안) + K123-PHASE02-CANONICAL-DESIGN-DRAFT-CLARIFICATION-01 정정 2건 반영 + K123-PHASE02-CANONICAL-DESIGN-DOCUMENT-CLARITY-FIX-01 2건 + K123-PHASE02-CONTRACT-RESTORATION-APPROVED-DOCUMENT-EDIT-01 복원 |
| 이 문서가 아닌 것 | 기술적 증명 완료 보고가 아님. 구현·실험·실행·위험 수용·HOLD 해제 승인이 아님 |
| 불변 상태 | K2: HOLD / G-LEN: HOLD / K3: HOLD / 운영 E③: NOT_VERIFIABLE / E① 앵커: UNSELECTED / Phase-02 구현 승인: 없음 / Phase-02 실험 승인: 없음 |
| 보호 상태 | DEPLOY_FREEZE: ACTIVE / SNAPSHOT_UPDATE_ALLOWED: NO |

**본 설계 문서의 생성 자체는 위 어떤 상태도 변경하지 않는다.**

## 1. 목적과 적용 범위

Phase-02는 Phase-01의 순수-bytes 검증 프로토타입을 파일 I/O 계층으로 확장하기 위한
설계 명세다. 적용 범위는 격리 환경의 Python 프로토타입 설계까지이며, 다음을 포함하지
않는다: 실제 wrapper(vc_exec_control_01.sh)·bl.txt의 실행 또는 변경, 운영 배포,
Bash 경로의 측정(G-LEN HOLD), K3 실행 게이트 해제. Phase-02의 어떤 결과도
"격리 프로토타입 한정"을 넘어 운영 증거로 승격되지 않는다.

네 증명 목표(확대 해석 금지):
(1) 단일 읽기 (2) 파일 객체 동일성 (3) 파일 내용 안정성 — 일반 파일에서 완전 보장
불가 (4) 실행 입력 동일성.

## 2. 용어 및 증거 모델

전제 기호:
- P①: stat/cat(또는 fstat/read)이 동일 객체를 참조한다 — 미해결(D2).
- P②: 측정 중 파일 무변경 — 미해결(D3).
- P③: 캡처 비팽창 — bash 5.3.9 격리 관측 한정(§87).
- P④: `${#S}` ≤ 저장 바이트 길이 — 동일 한정.

증거 기호(독립, 자동 함의 금지):
- E①: 원본 파일 바이트의 승인 SHA-256 + 크기 쌍. 외부에서 고정 승인된 값이며
  재읽기로 생성하지 않는다.
- E②: 검증 캡처 bytes의 SHA-256 + 크기 — 단일 순회에서 확보한 bytes 전체(A-5).
- E③: 실제 실행 경계에 전달된 bytes의 증거. E3-T(송신)/E3-R(수신)/E3-I(해석)로
  3분할(§9).

표기 규율: "E②=pin"은 캡처=승인 바이트까지만 의미한다. 완전 일치 주장은
E①=E②=E③으로만 표기하며, E③은 별도 실행 경계 증거를 요구한다.

## 3. Phase-01 기존 계약 (유지)

격리 Python 프로토타입(k123_proto.py, SHA 947e0eaa…, 6,647 B)의 계약:
- 순수 bytes 검증: decode()·str 변환 금지, 문자열 길이를 바이트 길이로 쓰지 않음.
- verify_capture(capture, expected_sha, expected_size): 형식 검사 → 빈 입력
  (INPUT_EMPTY, allow_empty 아닐 때) → 크기 → SHA 순. 전체 try로 감싸 예외는
  VALIDATION_EXCEPTION — 미지 상태를 성공으로 바꾸지 않는다.
- _TOKEN 게이트: verify_capture 성공 시에만 발급. 우발적 우회 방지용이며
  **Python 프로세스 내 보안 경계가 아니다**(독립 검토 소견 — 모듈 접근으로 위조
  가능, VerificationResult 가변).
- MockExecutionBoundary: E③을 경계에서 독립 계산, E③≠E② 시
  EXECUTION_INPUT_MISMATCH로 거부하고 call_count 미집계. 실패 시 실행 0회.
- 오류 코드 12종: INPUT_MISSING, INPUT_TYPE_INVALID, INPUT_EMPTY,
  EXPECTED_SHA_MISSING/INVALID, EXPECTED_SIZE_MISSING/INVALID, SHA_MISMATCH,
  SIZE_MISMATCH, EVIDENCE_MISSING, EXECUTION_INPUT_MISMATCH,
  VALIDATION_EXCEPTION. 운영 코드 10–21과의 매핑은 UNRESOLVED(§11 참조).
- 검증 결과: 테스트 20/20, fixture 10/10, 독립 검토 PASS(소견 3건 기록) —
  전부 격리 프로토타입 한정.

**기대값 출처 (CLARIFICATION-01 확인):** Phase-01의 기대 SHA·크기는 전부
fixture 내부 계산값에서 파생되었다(k123_proto_test.py `pin_of` = 구현과 동일한
sha256_hex, k123_fixture_report.py `pin = sha256_hex(orig…)`, run_pipeline의
`e1 = sha256_hex(original)`). 독립 hashlib 재검산(독립 검토)은 구현 자기 참조를
부분 보완했을 뿐 **외부 승인 known-answer 상수를 대신하지 않는다.** 내부 fixture
비교 성공을 외부 승인 증거로 승격하지 않는다. 기존 Phase-01 테스트 결과 자체는
부정되지 않는다(FIXTURE 수준 증거로 유지).

## 4. E① 승인 증거와 외부 신뢰 앵커

계약 B (원 B-1~B-6: CONTRACT-INTEGRATION-01 §4. B-3·B-5는 CLARIFICATION-02 §B의 B-iv로 흡수, B-1·B-4는 B-i, B-2는 §2 E① 정의에 대응):
- B-i 승인 값: SHA-256과 크기는 결합 쌍이다. 부분 갱신(한쪽만 교체)은 무효.
- B-ii 기록 무결성: 자체 해시는 "현재 기록과 현재 해시의 정합"만 보인다. 기록과
  해시를 함께 바꾸면 불탐 — 자체 해시만으로 진위·변경 방지를 증명하지 않는다(순환).
- B-iii 승인 주체·이력: 기록 내용과 별개로 증명 필요.
- B-iv 외부 신뢰 앵커: 기록이 변경 불가능한 외부 지점에 고정되어야 B-ii·B-iii이
  검증 가능해진다. 후보 4종(대화 직접 승인 / Notion 기록 / Git 서명 커밋 /
  별도 보관 매체)은 TRUST-ANCHOR-01에서 8개 항목으로 비교 완료. 선택은
  **UNSELECTED** — 사용자 결정 사항(위협 모델 결정 선행).
- B-v 사용 시점 검증: 실행 직전 앵커 대조. 앵커 미확정 동안 불가.
- B-6: E① 불충족(누락·형식·결합 위반)은 검증 진입 전 거부 — Phase-01의 EXPECTED_* 코드 계열에 대응.
  (대응이 확인된 범위: 누락·형식. 결합 위반의 코드 대응은 UNRESOLVED.)
- 앵커 확정 전까지 "E① 승인 기록 신뢰성" = UNPROVEN / SOURCE_REQUIRED이며,
  어떤 E 비교 결과도 이보다 강해질 수 없다(최약 고리 원칙).

## 5. E② 단일 FD 읽기 및 bytes 검증

계약 A — 단일 읽기 (원문: CONTRACT-INTEGRATION-01 §3):
- A-1: 파일 open은 정확히 **1회** (`os.open` 경로 해석 1회)
- A-2: 동일 FD에서 EOF까지 **단일 순회** 1회
- A-3: 순회 안에서 `read()`가 부분 반환할 수 있으므로 **여러 번의 read() 호출은 허용** — "단일 읽기"는 순회 단위의 개념이며 **시스템 호출 1회로 정의하지 않는다**
- A-4: 경로 재개방 0회 (재`open`, 경로 기반 재읽기, 실행용 재개방 전부 금지 — 정적 검사 대상)
- A-5: E②는 그 단일 순회에서 확보한 bytes 전체
- A-6: SHA와 크기는 **동일한 E② bytes 객체**에서 계산 (다른 원천 혼용 금지)

해설 (계약 A의 조항이 아님):
- fstat(fd) 메타 조회는 경로 재개방이 아니며 A-4와 양립한다 (출처: CLARIFICATION-02 §4 충돌 점검의 해석.
  fstat(fd)에 한하며 stat(path)에는 적용하지 않는다 — F8 UNRESOLVED).
- 캡처는 bytes로 유지하며 디코딩하지 않는다 (Phase-01 계약, §3 참조).

절차 (P2-1~P2-9, 원문: REFINEMENT-01 §6):

```text
P2-1 fd = os.open(path, O_RDONLY | O_BINARY)        # 경로 해석은 이 1회
P2-2 meta_open = os.fstat(fd)                       # FD 기준 메타 (기준점)
P2-3 data = read-loop(fd → EOF)                     # 단일 읽기(E② 원천)
P2-4 meta_after = os.fstat(fd)                      # 읽기 후 재관측 (부분 탐지용)
P2-5 meta_path = os.stat(path)                      # 경로 재해석 관측 (신원 비교용)
P2-6 검증: len(data)=E①크기, SHA(data)=E①SHA        # Phase-01 verify_capture 재사용
P2-7 신원 기록: (st_dev,st_ino) fstat vs stat 비교   # 불일치 = 경로 교체 신호(코드 분리)
P2-8 안정성 기록: meta_open vs meta_after 비교       # 크기·mtime 변화 = 읽기 중 변경 신호
P2-9 모든 불일치 → fail-closed(실행 경계 미호출), close(fd)는 검증 완료 후
```

- 경로 교체 처리: P2-7 불일치는 **독립 오류 코드**로 거부(단, A형 교체는 원리상 불탐 — pin만 방어임을 코드 주석과 증거 기록에 명시).
- 동시 쓰기·제자리 수정: P2-8은 **부분 탐지**일 뿐이며, **일반 파일에서 읽기 중 동시 쓰기를 완전히 방지·탐지할 수 있다고 가정하지 않는다** — 최종 방어는 E②=E① 비교 하나.
- OS별 차이: st_ino·mtime 입도·열린 파일 rename 의미는 Phase-02 시작 시 **플랫폼 사전 측정 항목**(SOURCE_REQUIRED 해소)으로 분리.
- 테스트가 증명할 수 있는 범위: Python 계층의 단일 읽기·바이트 보존·메타 비교의 탐지/불탐 경계. 증명하지 못하는 것: Bash 운영 경로, 실제 wrapper/bl.txt, TOCTOU 제거, K3.

주: P2-5의 os.stat(path)가 A-4의 "경로 기반 재읽기"에 해당하는지는 UNRESOLVED(F8)이다. 원문은 이를
"경로 재해석 관측"으로만 표기한다.

## 6. EOF / 크기 / SHA 검증 (계약 A-7~A-12, fail-closed)

- A-7: open 또는 read 오류(예외·오류 반환) → 거부.
- A-8: EOF 미도달 상태로 순회 종료(중단·예외) → 거부.
- A-9: EOF 시점 fstat(fd).st_size ≠ E① 기대 크기 → 거부.
- A-10: 누적 읽기 바이트 수 ≠ E① 기대 크기 → 거부 (A-9와 독립: 메타와 실측의
  교차 검증 — 의도된 중복).
- A-11: 순회 중 관측된 크기 변화(읽기 전/후 fstat 불일치 등) → 거부 (P2-4·P2-8).
- A-12: SHA-256·크기는 동일 E② bytes에서 계산(A-6 재확인).

한계: A-7~A-12 전부 통과해도 제자리 수정 전체 탐지를 주장하지 않는다. 같은 크기의
내용 교체, 타임스탬프 입도 내 수정 후 복원, 읽기 사이의 경쟁은 남으며, 최종 방어는
E②=E① SHA 비교뿐이고 그것도 §7의 D-3 한정 아래에서다.

## 7. 파일 객체 동일성과 내용 안정성

- fstat 전후 (st_dev, st_ino) 일치 + stat(path) 신원 일치는 "open 이후 경로
  교체"의 탐지 후보일 뿐이다. st_ino의 플랫폼 신뢰성은 SOURCE_REQUIRED.
  (P2-5 관측, P2-7 비교. stat(path) 분류는 F8 UNRESOLVED.)
- **fstat/stat 일치는 내용 불변성 증명이 아니다.** 신원이 같아도 내용은 바뀔 수
  있다(제자리 수정).
- F-10(갱신 문안): "open 이후의 경로 교체는, 그 교체가 해당 플랫폼에서 허용되는
  경우, FD가 읽는 객체에 영향을 주지 못한다(POSIX 이론 예상). 열린 파일에 대한
  rename/replace의 허용 여부와 의미는 Windows 네이티브·MSYS·Cygwin에서 각각
  미확인(SOURCE_REQUIRED)이며, open 이전 교체와 제자리 수정은 어떤 경우에도
  별개 위험으로 잔존한다."
- 내용 안정성: 일반 파일에서 lock/스냅샷 없이 PASS 기준이 성립하지 않는다.
  D-3(메타 미탐 + SHA 일치)을 안정성 PASS로 취급하는 것을 금지한다.
- D-3 SHA 일치의 허용 결론은 하나뿐이다: "충돌 저항성에 근거한 실용적 바이트
  무결성 — 읽어낸 바이트가 승인 바이트와 같다"까지. 금지 주장 4종: ① 읽는 동안
  미변경 ② 의도한 객체였음 ③ 시간적 안정성 ④ 실제 실행 입력 동일성 증명됨.

## 8. K2 교체 및 동시 수정 시나리오

다섯 시나리오 (원문: REFINEMENT-01 §3 표 전문. 이론적 예상이며 Windows/MSYS 특이점은 SOURCE_REQUIRED):

표기: O=원래 의도한 객체, N=교체된 새 객체. "pin"은 E①(외부 고정 기대값).

| 항목 | A. open 이전 경로 교체 | B. open 직후 경로 교체 | C. FD 열린 채 제자리 수정(읽기 전) | D. 읽기 진행 중 제자리 수정 | E. 동일 크기 파일로 경로 교체 |
|---|---|---|---|---|---|
| FD가 가리키는 객체 | **N** (처음부터 N을 엶) | O (POSIX 예상: rename은 열린 객체에 영향 없음. Windows 네이티브·MSYS에서 열린 파일의 rename/교체 허용 여부는 **SOURCE_REQUIRED**) | O (수정된 상태) | O (수정 중) | open 이후 교체면 O / open 이전 교체면 N |
| 경로가 가리키는 객체 | N | N | O | O | N |
| 실제 읽은 bytes | N의 내용 | O의 내용 | O의 **수정 후** 내용 | O의 **섞인** 내용 가능(원자성 없음) | open 이후: O의 내용 / 이전: N의 내용 |
| fstat(fd) | N의 메타 | O의 메타 | O 메타(수정 반영: size·mtime 갱신 가능) | 읽기 전후 호출 시점에 따라 다름 | O 또는 N의 메타 |
| stat(path) | N의 메타 | **N의 메타** | O의 메타 | O의 메타 | N의 메타 |
| 변경 탐지 | **메타로 불가** (fd와 path가 같은 N을 봄) | **원리상 가능**: fstat vs stat의 (st_dev, st_ino) 불일치 — 단 Windows st_ino 신뢰성 SOURCE_REQUIRED | **메타로 거의 불가**(같은 객체): size/mtime 변화가 남을 때만 부분 탐지. 같은 크기 수정은 size로 불탐 | 읽기 전후 fstat 재비교로 부분 탐지(크기 변화 시). 같은 크기·타임스탬프 입도 내 변경은 불탐 | open 이후 교체: B처럼 inode 불일치로 탐지 후보. open 이전: A처럼 불탐 |
| 불탐 원인 | 교체가 관측 시작 전에 완료 — "의도한 객체"라는 기준 자체가 경로에만 있음 | — | 동일 객체라 신원 비교가 무력 | 원자적 스냅샷 없음 | 크기가 같아 size 비교 무력 |
| 단일 읽기 영향 | 없음(읽기는 1회) | 없음 | 없음 | 없음(1회 읽기 안에서 발생) | 없음 |
| 객체 동일성 영향 | **깨짐**(의도≠실체) — 탐지 불가 | 유지(FD 기준) — path 변화만 발생 | 유지 | 유지 | open 시점에 따라 A 또는 B와 동일 |
| 내용 안정성 영향 | 해당 없음(N을 일관 읽음) | 없음 | **깨짐** | **깨짐** | open 이후 교체면 없음 |
| 잔여 위험 | **pin만이 방어**: E②≠E①이면 거부, E②=E①이면 승인 바이트 실행(디스크 신원은 미보장) | path가 더 이상 O가 아니라는 사실 자체는 기록 가능 | 수정 결과가 승인 바이트와 같을 때만 통과(그 경우 실행 바이트는 안전) | E②≠pin이면 거부. E②=pin이면 승인 바이트 실행(D-3의 한정 결론만 적용) | B·A의 위험과 동일 |

주(시나리오 D 잔여 위험): 원문의 해당 셀은 "섞인 내용은 거의 확실히 E②≠pin → 거부. 우연히 pin과 같으면 승인 바이트 실행"이다. "거의 확실히"는 측정 근거가 없는
확률적 설명이며 계약 규칙이나 보장이 아니므로, 표에는 규칙 부분만 적었다.

주(stat(path) 행): stat(path) 행은 원문에 기재된 관측값을 보존한다. 이 표의 기재만으로 stat(path)의 A-4 해당 여부를
확정하지 않으며, F8은 UNRESOLVED로 유지한다.

**핵심 귀결(전 시나리오 공통):** 어떤 경우에도 **실행이 허용되는 바이트는 E②=pin을 통과한 바이트뿐**이다. 메타 비교는 "거부 사유를 더 일찍, 더 정확히" 만들 뿐, 수용의 안전 상한을 바꾸지 않는다. 그리고 "디스크의 그 경로가 지금 승인 내용인가"는 어떤 설계로도 증명되지 않는다(D2/D3 유지).

동시 수정 4분류 (계약 D, 원문: CONTRACT-INTEGRATION-01 §6):

| # | 결과 | 관측 사실 | 가능한 해석 | 허용되는 결론 | 금지되는 결론 | fail-closed | 추가 증거 |
|---|---|---|---|---|---|---|---|
| D-1 | 메타 변경 **탐지** (fstat 전후 또는 fstat/stat 불일치) | 메타가 달라짐 | 교체 또는 수정 발생 | "변경 신호 발생 → 거부" | 변경의 종류·시점 특정 | **거부** | 불필요(거부로 종결) |
| D-2 | 메타 미탐지 + **SHA 불일치** | E②≠E① | 내용이 승인과 다름(원인 불명) | "승인 바이트 아님 → 거부" | "메타가 조용했으므로 교체는 없었다" | **거부** | 원인 분석은 선택 |
| D-3 | 메타 미탐지 + **SHA 일치** | E②=E①, 메타 조용 | ⒜ 아무 일 없었음 ⒝ 같은 크기·입도 내 변경 후 복원 ⒞ 승인 내용으로의 교체 | "읽은 바이트는 승인 바이트다" | **"파일 내용이 안정적이었다"(G-안정성 PASS) — 금지.** "객체가 의도한 것이었다"(G-객체 PASS)도 금지 | 수용(바이트 기준) | 안정성 주장에는 lock·스냅샷 등 별도 기전(D3 결정) |
| D-4 | **변경 시점 통제 실패** (테스트에서 주입 타이밍이 비결정) | 재현 불능 | 실험 설계 결함 | "해당 시행은 증거 무효" | 무효 시행을 탐지 성공·실패 어느 쪽의 증거로도 사용 | 시행 폐기(결과 미산입) | 동기화 장치(배리어·hook) 후 재시행 |

D-3의 세 해석 (원문 "가능한 해석" 셀):

| 해석 | 원문 |
|---|---|
| (a) | 아무 일 없었음 |
| (b) | 같은 크기·입도 내 변경 후 복원 |
| (c) | 승인 내용으로의 교체 |

해설 (원문 계약이 아님):
- D-1은 SHA 조건을 두지 않으므로 SHA 결과와 무관하게 거부한다.
- D-3의 세 해석은 관측만으로 구별할 수 없으므로 허용 결론은 바이트 수준에서 멈춘다. 안정성 PASS나 객체 PASS로
  확대하지 않는다.
- "G-안정성", "G-객체"는 원문 표기이며 §1의 증명 목표 (3), (2)에 해당한다.

K2는 HOLD로 유지된다. 본 설계는 K2 운영 증명이 아니다.

## 9. E③ 송신·수신·해석 관측 계약 (TRUST-ANCHOR-01 §4)

E3-T(송신): 송신 직전 bytes의 SHA·크기, write 반환값·오류 관측 가능. 증명 가능:
"송신자가 이 bytes를 보내려 했다", 부분 쓰기 여부. 증명 불가: 수신 완료, 전송층
무변형. fail-closed: write 오류·부분 쓰기·flush/close 오류 → 중단.

E3-R(수신): 수신 측이 읽은 bytes의 SHA·크기·EOF — 단 수신 측 자체 보고는 보편적
증거가 아니다(보고 코드 자체가 검증 대상). 증명 불가: 송신 바이트와의 제3자 대조,
해석기 전달 동일성. fail-closed: read 오류·EOF 미도달·크기/SHA 불일치 → 해석
진입 금지(Phase-01 Gate 3와 동형).

E3-I(해석): 외부 관측 지점이 원칙적으로 없다. BASH_EXECUTION_STRING(bash -c
한정, 자체 보고)·interposer류(가용성 SOURCE_REQUIRED)는 보편 증거로 취급 금지.
관측 가능한 것은 해석 결과의 부수 효과뿐. fail-closed는 사전 차단형만: NUL 등
해석기 비수용 바이트는 전달 전 거부, 해석기 환경 고정(--norc --noprofile,
env -u BASH_ENV).

확대 금지(명문): 송신 성공 ≠ 수신 완료. 수신 바이트 일치 ≠ 해석기 입력 동일성.
완전 주장에는 세 단계 각각의 독립 증거가 필요하며 E3-I는 현재 증거 수단 부재 —
운영 E③ NOT_VERIFIABLE의 핵심 원인. mock E③(Phase-01)를 운영 E③ 증거로
확대하지 않는다.

## 10. 전달 방식별 한계 (계약 C + TRUST-ANCHOR-01 §5)

**10.1 계약 C 원문 표** (원문: CONTRACT-INTEGRATION-01 §5 "계약 C — E③ 전달 형태별 관측")

| 전달 형태 | 관측 지점 | 관측 가능한 것 | 인코딩·변형 가능성 | 관측 이후 변경 | 주장 가능 범위 | 추가 증거 필요 |
|---|---|---|---|---|---|---|
| 인터프리터 argv (`bash -c "$S"`) | shim이 기록하는 argv / 자식의 `BASH_EXECUTION_STRING`(bash -c 한정) | argv 문자열 바이트 | **argv는 NUL을 운반할 수 없음**(NUL 종단 — NUL 포함 페이로드는 이 경로 자체가 불가). MSYS↔네이티브 변환 SOURCE_REQUIRED | execve 후 자식 입력은 동결. 관측~execve 사이 창은 잔존 | 관측된 argv = E②와 일치함까지 | shim 신뢰, 플랫폼 변환 측정 |
| stdin 파이프 | 중간 관측자(tee형 interposer)가 흐른 바이트를 해시 | NUL 포함 **전체 바이트 투명** | 없음(파이프는 바이트 투명 — 이론) | 소비 측(bash가 stdin에서 명령을 읽는 모드)의 해석 의미가 -c와 다름 | 흐른 바이트 = E② | interposer 신뢰, 소비 측 의미(D4 유사) |
| 임시 파일 | 실행 직전 파일 해시 | 파일 바이트 | 없음 | **실행자가 경로를 다시 여는 순간 D2/D3이 재귀** — 해시 시점≠실행자 읽기 시점 | 해시 시점의 파일 = E② 까지만 | 사실상 K2 문제를 그대로 상속 |
| 실행 문자열 (현재 셸 `eval "$S"`) | **외부 관측 지점 없음**(프로세스 경계 부재) | — | — | — | 주장 불가 — **K3-wrapper, 운영 E③ NOT_VERIFIABLE 유지** | 구조 변경(미평가) 또는 간접 묶음의 게이트 인정(사용자 결정) |
| 별도 채널 (FD 전달 / 환경 변수) | interposer 또는 수신 측 자가 보고 | FD: 바이트 투명. 환경 변수: **NUL 불가**, 크기 제한 | env는 MSYS 변환 가능성 SOURCE_REQUIRED | 수신 측 처리 의존 | 채널 통과 바이트 = E② | 채널별 측정 |

**규율:** argv·`BASH_EXECUTION_STRING`은 **bash -c 계열에만 유효한 관측 수단**이며 모든 실행 방식의 보편 증거가 아니다. 운영 E③은 NOT_VERIFIABLE 유지.

**10.2 보충 설명** (출처: TRUST-ANCHOR-01 §5 표 '비고' 열의 요약. 계약 C의 조항이 아님. 원문 표의 "별도 채널" 행은 아래에서 별도 FD와 환경 변수 두 항목으로 나누어 적는다.)

- bash -c (argv): NUL 운반 불가(인자 종결자) — NUL 포함 입력에 원천 부적격.
  MSYS argv 변환 SOURCE_REQUIRED.
- stdin: 운반은 바이트 투명(이론)하나 해석기(bash)가 NUL 비수용 — 운반 가능 ≠
  해석 가능. 파이프 부분 쓰기·SIGPIPE 공백.
- 임시 파일: 재검증이 D2/D3를 재귀 도입 — 공백이 줄지 않고 이동.
- 현재 셸 eval: 송신=수신 동일 프로세스로 수신 관측 개념 소멸 + 이중 해석.
  관측 지점 최소 — 운영 wrapper 경로이며 운영 E③ NOT_VERIFIABLE의 직접 근거.
- 별도 FD(/dev/fd): 가용성·의미 플랫폼 의존 SOURCE_REQUIRED. 경로 교체 창은
  좁으나 D3 잔존.
- 환경 변수: NUL 운반 불가, 크기 상한·MSYS 변환 SOURCE_REQUIRED — 코드 전달
  매체로 부적합.

어떤 형태도 E3-I 관측을 제공하지 않는다.

**10.3 미결 사항**

wrapper 전달 방식 변경 여부는 UNRESOLVED(사용자 결정).

## 11. fail-closed 및 오류 처리

원칙: 모든 불확실 상태는 거부로 수렴한다. 예외·미지 상태를 성공으로 변환하지
않는다(VALIDATION_EXCEPTION 경로). 검증 실패 시 실행 호출 0회가 설계 요구이며,
이는 DESIGN_REQUIREMENT_NOT_EXECUTION_VERIFIED — 실행으로 검증된 사실이
아니다. Phase-02 오류 분류는 Phase-01 12종을 승계하되 파일 계층 오류
(open/read/fstat/stat 실패, EOF 미도달, 크기 변화 관측)를 추가 분류한다.
P2-7 불일치(경로 교체 신호)는 독립 오류 코드로 거부한다(REFINEMENT-01 §6. 코드 이름은
원문에 없으며 UNRESOLVED).
운영 코드 10–21과의 canonical 매핑은 UNRESOLVED — 관련 OPEN 항목(canonical
원문 gloss 기준): **OPEN-2(반환 코드 canonical), OPEN-3(출력 형식·오류 코드)**.
이 표기는 후속 재정리(R-C1-NUL-SAFE-OUTPUT-DESIGN-READONLY-03 §7)에 대응하는 요약으로 보인다(직접 출처 미확인). 최초 정의는 OPEN-2 "코드 13/18/10의
복수 의미 분리 여부", OPEN-3 "§77 내부 불일치(17 vs 19)의 canonical 확정"이다
(BYTE-EXACT-R-C1-DESIGN-INTERNAL-CONSISTENCY-READONLY-01 §7). 어느 쪽을 기준으로 삼을지는 미결이다.

## 12. G-LEN Bash 바이트 보존 문제 (HOLD)

Bash 경로의 `$()` 캡처는 NUL 삭제·후행 LF 삭제를 수행한다. R/C1 sentinel 설계
(RAW=$(cat -- "$path" && printf x); S=${RAW%x})는 후행 LF를 보존하며, G-LEN은
NUL 소실 탐지 계층(P①~P④ 조건부)이다 — TOCTOU·원자성·신원 보장이 아니다.
NUL 투영은 바이트 삽입·재배열은 불가하나 NUL 구분 단편의 융합이 가능
(12<NUL>3→123 반례) — B-3 단독으로 원본 레코드 유효성 인증 불가
(HOLD_B3_ORIGINAL_RECORD_VALIDITY_NOT_CERTIFIABLE). §87 격리 측정(bash
5.3.9 cygwin 한정)에서 P-LEN1·A-CAP 위반 0건 관측 — 해당 환경 한정 관측이며
보편 보장이 아니다. Python 결과를 Bash로, Bash 결과를 Python으로 확대하지
않는다(독립성). G-LEN: HOLD(HOLD_GLEN_BYTE_SEMANTICS_UNPROVEN) 유지.
tier 조합(B-1 sha256sum -c / B-2′ od HEX envelope / B-3)은 OPEN-8.

## 13. K3 실제 wrapper 실행 경계 (HOLD)

운영 wrapper의 top-level eval과 bl.txt의 bash -c 경로는 실행 불허(K3 실행
게이트 HOLD). 운영 E③은 두 경로 모두 NOT_VERIFIABLE. wrapper 본문의 정적
읽기(D-01d)는 별도 승인 대기. FIXTURE_EXECUTION_IDENTITY와
PRODUCTION_EXECUTION_IDENTITY_VERIFIED는 분리 유지 — 승격 금지. K3 게이트
해제 기준은 사용자 결정 사항.

## 14. 플랫폼별 SOURCE_REQUIRED

Python 바이트 I/O 의미(네이티브/MSYS), st_ino·파일 ID 신뢰성, 열린 파일
rename/replace 허용 여부와 의미(Windows 네이티브/MSYS/Cygwin 각각), mtime
정밀도, MSYS argv·env 변환 규칙, /dev/fd·process substitution 의미, 파이프
버퍼·SIGPIPE 동작, BASH_EXECUTION_STRING 바이트 충실도, interposer류 가용성.
확인 전까지 해당 항목 의존 보장은 전부 이론적 예상으로만 표기한다.

## 15. 테스트 설계와 증명 범위

Phase-02 테스트(설계만, 실행 미승인):
- 정상 경로: fixture 파일 작성 → 단일 open-순회 → A-1~A-12 전 조항 통과 확인.
- 거부 경로: 크기 불일치, SHA 불일치, EOF 전 중단, 읽기 중 truncate/append
  (A-11), 빈 파일, open 실패.
- 신원 경로: open 후 rename/replace 시도(시나리오 B) — 플랫폼 허용 여부 자체가
  관측 대상, D-4 분류 적용(무효 시행은 탐지 성공·실패 어느 쪽 증거로도 쓰지 않음,
  결과 미산입, 동기화 장치 후 재시행).
- 제자리 수정(시나리오 C·E): 같은 크기 변경이 메타를 통과하고 SHA에서만 잡히는지.
- known-answer 상수 테스트(독립 검토 권고): 기대 SHA를 구현과 같은 함수로
  생성하지 않고 외부 상수로 고정(자기 참조 제거).

증명 범위: 전부 격리 Python 프로토타입 한정. Bash·운영 wrapper·실제 배포에 대한
어떤 증명도 산출하지 않는다.

## 16. 전체 증명 매트릭스 (12항목)

| # | 항목 | 상태 | 비고 |
|---|---|---|---|
| 1 | 단일 파일 open | UNPROVEN | Phase-02 실험 필요 |
| 2 | 단일 FD 순회(EOF 1회, read 다회 허용) | UNPROVEN | 동일 |
| 3 | EOF 도달·전체 크기 일치(A-8~A-10) | UNPROVEN | 같은 크기 변경 불탐 한계 |
| 4 | 경로 재개방 없음 | UNPROVEN | eval되는 wrapper 본문 사각(D-01d) |
| 5 | FD 객체 동일성(fstat 전후) | UNPROVEN | st_ino SOURCE_REQUIRED, 제자리 수정 통과 (P2-2·P2-4 관측, P2-8 안정성 비교) |
| 6 | 경로 객체=FD 객체 | UNPROVEN | open 이전 교체 불탐 → 상한 PARTIAL (P2-7) |
| 7 | 파일 내용 안정성 | UNPROVEN (D3) | 일반 파일에서 기준 성립 불가 |
| 8 | E① 승인 기록 신뢰성 | UNPROVEN / SOURCE_REQUIRED | 외부 앵커 UNSELECTED |
| 9 | E①=E② (엄밀 의미: 외부 승인 E① 대비) | **NOT_ESTABLISHED** — 세분: ⓐ FIXTURE_EXPECTED_SHA_SIZE_MATCH_PASS(격리 프로토타입 내부 기대값 대비 일치, 테스트 20/20·fixture 10/10) ⓑ E1_TRUST_UNPROVEN(외부 앵커 UNSELECTED, §4 B-iv) | fixture 기대값은 구현 내부 계산값(§3 기대값 출처 참조)이며 known-answer 외부 상수 아님. 독립 hashlib 재검산은 외부 승인 상수를 대신하지 않음. ⓐ의 PASS는 유지되나 ⓑ로 승격되지 않음. D-3 한정 결론(§7)은 ⓐ에도 동일 적용 |
| 10 | E②=E③ | mock 한정 PASS / 운영 NOT_VERIFIABLE | E3-T/R/I 분리(§9). 내부 비교이며 외부 승인 주장 아님 |
| 11 | Bash 바이트 보존 | UNPROVEN (G-LEN HOLD) | §87은 환경 한정 관측 |
| 12 | 실제 wrapper 실행 안전성 | UNPROVEN (K3 HOLD) | 게이트 기준 미결 |

승격 없음. 9-ⓐ·10의 PASS는 해당 격리 범위 한정 기록이다.

## 17. 미해결 사항과 사용자 결정 사항

UNRESOLVED / SOURCE_REQUIRED: E① 앵커 선택, 위협 모델, pin 재기재 규율,
플랫폼 의미 차이 전체(§14), E3-I 독립 관측 가능성, 운영 오류 코드 canonical
(OPEN-2: 반환 코드 canonical, OPEN-3: 출력 형식·오류 코드), wrapper 전달 방식
변경 여부, OPEN-1~8, D2/D3/D4 정책, C-13/C-14·F-11의 문서 반영, 그리고 F-10/F-11의 기존 canonical·Matrix 반영(갱신 문안·실질 내용은 본 문서 §7·§3에 수록됨),
E3-I 공백 수용 여부.

사용자 결정 필요: 위 전부 + Phase-02 구현 승인, K3 게이트 기준, D-01d wrapper
정적 읽기, 본 문서의 canonical 최종 승인.

## 18. Phase-02 구현 진입 조건

구현 착수는 다음 전부의 사용자 승인·확정을 요구한다(REQUIRED):
(1) 본 설계문서의 승인 (2) 격리 디렉터리 경로와 fixture 범위 승인
(3) known-answer 상수 세트 승인 (4) 플랫폼 관측 항목 중 구현이 의존하는
최소 집합(st_ino 의미, rename 허용 여부)의 측정 승인 — 측정 자체도 별도 승인.

OPTIONAL(구현을 막지 않음): E① 앵커 확정, 운영 코드 매핑. 단 앵커 미확정 동안
모든 결과에 "E① 신뢰성 UNPROVEN 전제" 표기를 의무화한다.

## 19. 구현·실험·운영 승인 경계

- 본 문서 승인 ≠ 구현 승인. 구현 승인 ≠ 실험(파일 I/O·동시 수정) 승인.
- 격리 실험 결과 ≠ 운영 증거. FIXTURE→PRODUCTION 승격 금지.
- wrapper·bl.txt의 읽기·수정·실행, Git 변경, Notion 쓰기, snapshot/deploy,
  DEPLOY_FREEZE 해제, K2/G-LEN/K3 HOLD 해제는 각각 독립된 명시 승인 사항이다.
- bp45wk28w.output(232 B)은 보호 대상으로 유지한다.

---

## 부록 A. 참조 추적표 (CLARIFICATION-01 검증 및 계약 복원 반영)

| 항목 | 원본 식별자 (작업 ID / 문서) | 원본 위치 | 본 문서 대응 | 추적 판정 |
|---|---|---|---|---|
| OPEN-1~8 | CALCMATE-…-K123-MINIMAL-PROOF-CLOSURE-DESIGN-01.md (SHA 67205e26…, 16,667 B) | §11 (gloss 집약), §12-5 | §11·§12·§17 | CONFIRMED (파일 원문). 최초 정의 출처(위치만 확인. OPEN-1~8 자체는 모두 미결): OPEN-1~4는 BYTE-EXACT-R-C1-DESIGN-INTERNAL-CONSISTENCY-READONLY-01 (채팅 보고) §7, OPEN-5~7은 BYTE-EXACT-R-C1-DESIGN-EDGE-CASES-READONLY-02 (채팅 보고) §6, OPEN-8은 R-C1-NUL-SAFE-OUTPUT-DESIGN-READONLY-03 (채팅 보고) §7 |
| D2/D3/D4 | 동 파일 | §4, §11 | D2: §2·§8·§10·§17 / D3: §2·§8·§10·§16·§17 / D4: §17 (§10 원문 표에 "D4 유사" 표현) | CONFIRMED |
| C-13/C-14 | 동 파일 | §11 (정정 후보 — 반영 미승인) | §17 | CONFIRMED |
| F-01~F-09 | 동 파일 | 부록 A (ICP-1~6 반영 완료) | §2·§4의 표기 규율로 승계 | CONFIRMED |
| F-10 (갱신 문안) | K123-PHASE02-DESIGN-CONTRACT-CLARIFICATION-READONLY-02 (채팅 보고) | §A | §7 | CONFIRMED (본 문안이 구 문안을 대체). 파일 반영은 본 문서가 최초 |
| F-11 | K123-PHASE02-DESIGN-CONTRACT-INTEGRATION-READONLY-01 (채팅 보고) | §7 (표현 정밀화 표) | §3 (_TOKEN 프로세스 내 한정) | (1) 원문 존재: CONFIRMED / (2) 내용 일치: §3에 실질 내용 수록, 일치 판정은 후속 READ-ONLY 검토 대기 |
| A-1~A-6 | K123-PHASE02-DESIGN-CONTRACT-INTEGRATION-READONLY-01 (채팅 보고) | §3 | §5 | (1) 원문 존재: CONFIRMED / (2) 내용 일치: 복원 문안 적용(CONTRACT-RESTORATION-APPROVED-DOCUMENT-EDIT-01), 일치 판정은 후속 READ-ONLY 검토 대기 |
| 계약 B 원 B-1~B-6 | K123-PHASE02-DESIGN-CONTRACT-INTEGRATION-READONLY-01 (채팅 보고) | §4 | §4 (B-1·B-4→B-i, B-2→§2 E① 정의, B-3·B-5→B-iv, B-6) | (1) 원문 존재: CONFIRMED / (2) 내용 일치: B-6 추가 적용, 일치 판정은 후속 READ-ONLY 검토 대기. 결합 위반 코드 대응은 UNRESOLVED |
| A-7~A-12 | K123-PHASE02-DESIGN-CONTRACT-CLARIFICATION-READONLY-02 | §C | §6 | CONFIRMED |
| P2-1~P2-9 및 부속 문단 4개 | K123-PHASE02-DESIGN-REFINEMENT-READONLY-01 (채팅 보고) | §6 | §5 | (1) 원문 존재: CONFIRMED / (2) 내용 일치: 복원 문안 적용(CONTRACT-RESTORATION-APPROVED-DOCUMENT-EDIT-01), 일치 판정은 후속 READ-ONLY 검토 대기 |
| E3-T/R/I, 전달 형태표, 앵커 후보 비교 | K123-TRUST-ANCHOR-AND-E3-OBSERVABILITY-DESIGN-READONLY-01 | §2·§4·§5 | §4·§9·§10 | CONFIRMED |
| Phase-01 계약·오류 코드 12종 | k123_proto.py (SHA 947e0eaa…, 6,647 B) 외 3파일 | ERROR_CODES 등 원문 | §3·§11 | CONFIRMED (원문 직접 확인) |
| Phase-01 기대값 출처 | k123_proto_test.py (SHA 30e05076…) / k123_fixture_report.py (SHA 1190acb2…) | pin_of / pin 계산부 | §3 기대값 출처, §16-9 | CONFIRMED |
| 매트릭스 12항목 원형 | K123-PHASE02-DESIGN-CONTRACT-CLARIFICATION-READONLY-02 | §3 | §16 | CONFIRMED (9번 행만 CLARIFICATION-01 정정 반영) |
| 다섯 시나리오 A~E | K123-PHASE02-DESIGN-REFINEMENT-READONLY-01 (채팅 보고) | §3 | §8 | (1) 원문 존재: CONFIRMED / (2) 내용 일치: 복원 문안 적용(CONTRACT-RESTORATION-APPROVED-DOCUMENT-EDIT-01), 일치 판정은 후속 READ-ONLY 검토 대기 (시나리오 D 잔여 위험 셀은 의도된 예외) |
| 계약 D (D-1~D-4) | K123-PHASE02-DESIGN-CONTRACT-INTEGRATION-READONLY-01 (채팅 보고) | §6 | §8 | (1) 원문 존재: CONFIRMED / (2) 내용 일치: 복원 문안 적용(CONTRACT-RESTORATION-APPROVED-DOCUMENT-EDIT-01), 일치 판정은 후속 READ-ONLY 검토 대기 |
| 계약 C | K123-PHASE02-DESIGN-CONTRACT-INTEGRATION-READONLY-01 (채팅 보고) | §5 | §10 | (1) 원문 존재: CONFIRMED / (2) 내용 일치: CONFIRMED — §10.1 표와 규율 문단 원문과 글자 단위 일치 (K123-PHASE02-D1-D2-POST-EDIT-FINAL-READONLY-REVIEW-01) |

주: 추적 판정은 두 가지를 분리한다. (1) 원문 존재: 해당 조항이 원 보고에 존재하는지. 세션 전사에서 원문을
추출해 확인한 항목은 CONFIRMED로 적는다. (2) 내용 일치: 현 문서의 문안이 그 원문과 일치하는지. 원문 존재가
확인되었다고 내용 일치까지 판정된 것은 아니다. 복원 문안을 적용한 항목의 일치 판정은 후속 READ-ONLY 검토에서
한다. OPEN-1~8 최초 정의 보고의 출처와 절 번호는 OPEN-1~8 행에 적는다. 출처 확인은 OPEN 항목의 해결을 뜻하지 않는다.

## 부록 B. 출처 확인 불가 항목 (SOURCE_NOT_AVAILABLE)

1. Notion 운영 기록 기재본 — 본 작업에서 조회 금지, 대조 미실시.
2. Matrix 문서(…EVIDENCE-PROVENANCE-MATRIX-01.md)와의 상호 참조 정합 — 접근
   금지 대상, 열람하지 않음.
3. OPEN-1~8 최초 정의 채팅 보고의 절 번호 — 출처 위치가 확인되어 부록 A의 OPEN-1~8 행에 적는다(OPEN 항목 자체는 미결. 본 목록에서는 교차 참조만 둔다).

---

문서 끝. 상태: **DRAFT — USER REVIEW REQUIRED.**
본 문서의 생성은 canonical 승인, Phase-02 구현·실험 승인, E① 앵커 선택,
운영 E③ 증명, K2/G-LEN/K3 HOLD 해제, snapshot/deploy 중 어느 것도 아니다.

DEPLOY_FREEZE: ACTIVE / SNAPSHOT_UPDATE_ALLOWED: NO
