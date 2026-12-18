# CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM-K123-MINIMAL-PROOF-CLOSURE-DESIGN-01

## 1. 문서 메타데이터 및 상태

| 항목 | 값 |
|---|---|
| 문서 성격 | **DESIGN-01 원안 기반 / DESIGN-04 통합 정정 반영본** |
| 지위 | 설계 비교 보고서 (PROPOSAL_NOT_APPROVED — 어떤 대안도 채택되지 않음) |
| 생성 근거 | 사용자 승인 "…K123-DESIGN-04-CANONICAL-DOCUMENT-CREATION-01" (2026-11-10) |
| 반영된 정정 | ICP-1~ICP-6 (추적 ID F-01~F-09 전부 포함) |
| 이 문서가 아닌 것 | 기술적 증명 완료 보고가 아님. 실행·구현·위험 수용·HOLD 해제 승인이 아님 |
| 보호 상태 | DEPLOY_FREEZE: ACTIVE / SNAPSHOT_UPDATE_ALLOWED: NO |

## 2. 출처와 작성 이력

| 출처 | 내용 | 비고 |
|---|---|---|
| DESIGN-01 (채팅 보고, "K123-MINIMAL-PROOF-CLOSURE-DESIGN-01") | 원안: G-LEN/K2/K3 최소 설계 비교 | 본 문서의 3~11절 골격 |
| DESIGN-02 ("…DESIGN-02-LOGIC-CORRECTION-READONLY") | R1~R4 논리 정정 | ICP의 원천 |
| DESIGN-03 ("…DESIGN-03-POST-CORRECTION-CONSISTENCY-READONLY") | F-01~F-09 충돌 식별 | 부록 A 추적표 |
| DESIGN-04 ("…DESIGN-04-INTEGRATED-CORRECTION-PACKAGE-READONLY") | ICP-1~ICP-6 통합 정정안 | 사용자 승인됨(문안 한정) |
| §87 격리 측정 (P-LEN1·P-LEN2·A-CAP) | Cygwin Bash 5.3.9 관측값 | 보편 증명 아님 |

- 원안(DESIGN-01~04)은 모두 채팅 보고로만 존재했고, 본 문서가 최초의 canonical 파일이다.
- DESIGN-02~04의 검토 결과는 본 문서에서 "정정 반영"으로 표기하며, DESIGN-01의 원래 내용으로 서술하지 않는다.
- **SOURCE_NOT_AVAILABLE:** Notion 운영 기록 기재본(§82~§91 등)은 이번 작업에서 조회하지 않았으므로, 본 문서와 Notion 기재본의 대조는 수행되지 않았다.

## 3. 작업 목적과 K123 증명 구조

G-LEN, K2, K3의 미해결 증거 공백을 해소할 수 있는 **최소 설계 대안**을 비교한다. 산출물은 사용자 결정을 위한 비교 자료이며, 어떤 대안도 채택하지 않는다.

세 계약(독립 — 어느 하나가 다른 것을 함의하지 않음):

- **K1** 도구 출력 레코드 계약: 외부 도구 출력 바이트의 형식 검증
- **K2** 파일 캡처 계약: wrapper·bl.txt 원본 바이트의 단일 획득과 보존
- **K3** 실행 동일성 계약: 검증 바이트와 실제 실행 입력의 동일성

## 4. 전제 P①~P④ (조건·전제 기호)

| 기호 | 정의 | 현재 상태 |
|---|---|---|
| P① | stat과 cat이 동일한 파일 객체를 대상으로 한다 | **미해결** (D2) |
| P② | cat 읽기와 stat 조회 사이에 파일 내용 변경이 없다 | **미해결** (D3) |
| P③ | A-CAP: 캡처 과정에서 바이트 확장이 발생하지 않는다 | §87에서 관측 (Bash 5.3.9 Cygwin 한정, 보편 증명 아님) |
| P④ | P-LEN1: `${#S}`가 저장 바이트 길이를 초과하지 않는다 | §87에서 관측 (동일 한정) |

## 5. 증거 E①~E③ (SHA·바이트 동일성 기호)

| 기호 | 정의 | 현재 상태 |
|---|---|---|
| E① | 원본 파일 바이트의 SHA | 독립 읽기로 측정 가능하나 **시점·객체 동일성 한계**(P①·P② 유보) 아래에서만 해석됨 |
| E② | 검증에 사용한 캡처 바이트의 SHA | 설계상 계산 지점 확정 |
| E③ | 실제 실행 입력 바이트의 SHA | wrapper: NOT_VERIFIABLE / bl.txt: 격리 fixture에서만 직접 관측 후보 존재 |

**증거 계약 (ICP-2 / F-03·F-04·F-08):**

- "E② = pin"은 **검증 캡처가 승인된 바이트와 일치한다**는 의미로만 사용한다.
- E②가 E① 또는 E③과 같다는 결론을 자동으로 도출하지 않는다.
- 바이트 완전 일치 요건은 항상 **E①=E②=E③**으로 표기한다.
- 전제 기호(P)와 증거 기호(E)를 혼용하지 않는다 (ICP-5 / F-09).

## 6. G-LEN 대안 비교 (G1~G4)

| 기준 | G1. `${#S}` + `local LC_ALL=C` | G2. `wc -c` | G3. 바이트 스트림 직접 대조 | G4. G-LEN 폐지, pin(E②)으로 대체 |
|---|---|---|---|---|
| NUL 소실 탐지 | **조건부 가능 — P①~P④가 모두 성립하는 경우에 한함** (ICP-1). P①·P②가 미해결인 현재, **운영 환경에서 보장되는 탐지 방법으로 표현하지 않는다.** §87은 전제가 성립한 격리 측정에서의 관측이다 | 바이트 정의상 가능하나 출력 캡처가 K1 레코드 계약 대상이 됨 | 파일 재대조로 가능 | NUL 소실 자체는 E②≠pin으로 거부됨. 단 "NUL 삽입 X의 투영이 승인 Y와 같아지는" 사례에서 **디스크 원본(E①)≠실행 바이트의 탐지를 상실**(E①=E②=E③ 요건 미충족) |
| false accept 배제 | **P①~P④ 전체를 전제로 한 조건부 배제.** 전제가 성립하지 않을 때 배제된다고 주장하지 않는다. 또한 **P③·P④만으로 "모든 NUL 소실이 반드시 길이 불일치를 일으킨다"는 증명이 완성된 것은 아니다** — P①·P②가 빠지면 cat·stat이 서로 다른 객체·시점을 볼 수 있기 때문이다 | 값 위조는 도구가 해당 숫자를 직접 출력해야 가능(투영 분석) | 재읽기 시점 변경 시 양방향 오판 가능 | E② 수준에서는 pin이 막음 |
| false reject | 로케일 고정 실패 시 멀티바이트 과소 집계(거부 방향) | 형식 위반 시 | 가능 | 없음 |
| 후행 LF 보존 | 캡처(sentinel) 성질로 직교 — §87에서 0/1/복수 보존 관측 | 동일 | 동일 | 동일 |
| 멀티바이트·malformed | C 로케일 바이트 집계 관측(깨진 열 포함) — Bash 5.3.9 한정 | 로케일 무관(관측) | 해당 없음 | 해당 없음 |
| 외부 출력 신뢰 경계 | 외부 출력 캡처 추가 없음(stat만 잔존) | wc 출력 캡처 추가 | cmp 신뢰 + **2차 내용 읽기 발생(단일 읽기 위반, 새 TOCTOU 창)** | 추가 없음 |
| 플랫폼 의존 | bash 버전 동작(5.3.9 관측) | coreutils wc, 형식 상수 미확정 | cmp, 파이프 | 없음 |

**상태:** HOLD_GLEN_BYTE_SEMANTICS_UNPROVEN 유지. G-LEN 방식(G1~G4) 미채택. 길이 계산 방식 미채택.

## 7. K2 — 단일 읽기·객체 동일성·TOCTOU

보장의 분리: (1) 경로에서 여는 시점 (2) 열린 객체의 식별 (3) 검증 바이트의 단일 획득 (4) SHA 검증(E②) (5) 동일 바이트의 실행 전달 — 각각 독립 보장이다.

| 방식 | 내용 | 잔여 위험 |
|---|---|---|
| **K2-a. 경로 2회 참조 (현 R/C1: cat + stat)** | 내용 읽기 1회 + 메타 조회 1회, 둘 다 경로 기준. **K2-a는 경로 기반 조회를 유지하는 설계 선택이며, 동일 파일 객체임을 증명하는 방식이 아니다** (ICP-4 / F-07) | 경로 교체·symlink 재지정·같은 크기 교체·동시 변경(D2·D3) 전부 잔존. 수용 안전은 **E②=pin에만 의존**하며 E①·E③은 별도 증거다 (ICP-2) |
| K2-b. FD 고정 (`exec {fd}<file` 1회, 내용·메타를 동일 FD에서) | 열기 1회로 객체 식별을 open 시점에 고정 — open 이후의 경로 교체·symlink 재지정은 무효화 | open 이전 교체, 열린 객체에 대한 제자리 동시 쓰기 잔존. `/proc/self/fd`의 MSYS/Windows 동작 UNTESTED |
| K2-c. 사설 snapshot (전용 디렉터리 복사 후 복사본 검증) | 복사 이후 외부 변경과 격리 | 복사 순간의 TOCTOU로 위험 이동, 임시 파일 정책 변경 필요, 원본과의 일치 여전히 미보장 |

**공통 사실:** 어느 방식이든 수용 조건은 **E②(검증 캡처 바이트) = pin**이다. 이는 캡처 바이트가 승인 바이트와 같음까지만 증명하며, E①(디스크 원본)·E③(실행 입력)의 동일성을 자동으로 증명하지 않는다. "실행 시점 디스크의 그 경로가 같은 내용"은 어떤 방식도 증명하지 못한다.

**D2/D3 잔여 위험의 수용은 K2-a 추천 채택과 독립된 별도 사용자 결정이며, 사용자는 아직 위험을 수용하지 않았다** (ICP-4).

## 8. K3-wrapper — 실행 입력 동일성 (현재 셸 top-level eval)

| 항목 | 내용 (ICP-3 / F-05·F-06·F-08) |
|---|---|
| 직접 관측 지점 | **현재 wrapper 구조에서 직접 관측 지점을 확인하지 못했다.** 검토한 후보 — DEBUG trap의 `BASH_COMMAND`는 미전개 문자열만 보여 부적합, `set -v`는 출력 인용·완전성 UNTESTED |
| 현재 운영 증거 | E③은 **NOT_VERIFIABLE** |
| 향후 가능성 | **구조 변경을 통한 증명 가능성은 아직 평가하지 않았다** (미평가 — 가능·불가능 어느 쪽도 판정하지 않음) |
| 도달 가능한 간접 증거 묶음 | 동일 변수 사용 + `readonly` + 실행 직전 재해시(E②=pin 재확인, C5-d 후보) + 재읽기 부재 정적 증거 + fixture 기전 시연 — 전부 간접 근거이며 합쳐도 E③의 직접 증명이 아님 |
| 게이트 | **간접 증거 묶음을 K3 실행 게이트 충족으로 인정하는 것은 별도 사용자 승인 사항**(미승인). 증명 미완이면 wrapper 실행 HOLD |

## 9. K3-bl.txt — 실행 입력 동일성 (자식 bash -c)

| 항목 | 내용 |
|---|---|
| 관측 지점 | 자식 프로세스의 argv — ⓐ 실행 내용 내부의 `BASH_EXECUTION_STRING` 자가 보고(fixture 전용: 운영 bl.txt는 수정 금지라 불가), ⓑ PATH shim bash가 argv 해시를 기록 후 진짜 bash를 exec(운영 적용에는 shim 승인 필요) |
| 증거 요건 | **E①=E②=E③** 일치를 ⓐⓑ로 직접 관측 |
| fixture vs 운영 | `FIXTURE_EXECUTION_IDENTITY_VERIFIED`(미충족)와 `PRODUCTION_EXECUTION_IDENTITY_VERIFIED`(NOT_VERIFIABLE)를 분리 유지. **fixture PASS는 운영 PASS로 승격하지 않는다** |
| fail-closed | 운영 직접 증거 확보 전 bl.txt 실행 HOLD |

## 10. 대안 비교 요약과 추천 조합

| 항목 | 필요한 보장 | 가능한 최소 설계 | 남는 위험 | 추가 승인 |
|---|---|---|---|---|
| G-LEN | 바이트 단위 무결성(NUL 소실 탐지) | G1 — 외부 캡처 추가 없음, §87 관측 뒷받침 | **P①·P② 미해결(K2 의존), P③·P④의 보편성 미증명**, 로케일 고정 실패 시 false reject | §87 관측의 증거 인정 + HOLD 해제 + 방식 채택 (각각 별도) |
| K2 | 동일 객체·동일 바이트 | K2-a 유지 (**수용 여부는 별도 결정**) | 경로 교체·같은 크기 교체·원자성 (D2/D3) | D2/D3 수용 결정 또는 K2-b 채택 + `/proc/self/fd` 격리 측정 |
| K3-wrapper | 검증 바이트(E②) = eval 입력(E③) | 간접 증거 묶음 + fixture 기전 시연 | **현 구조에서 직접 관측 지점 미확인** → 운영 E③ NOT_VERIFIABLE (구조 변경 시 가능성 미평가) | 간접 증거를 게이트 기준으로 인정하는 명시 결정 |
| K3-bl.txt | 검증 바이트(E②) = 자식 bash 입력(E③) | fixture probe + shim 직접 증명, 운영은 shim 1회 입회 | shim 자체 신뢰, MSYS argv 변환 UNTESTED | fixture 실행 승인 + 운영 shim 승인 |

**추천 조합 (설계 검토 의견일 뿐, 사용자 결정·기술적 PASS가 아님) — ICP-6:**

> G1 + K2-a + K3-wrapper 간접 증거 묶음 + K3-bl.txt fixture/shim.
>
> 단, 다음을 포함해 읽는다.
> (1) **D2/D3 미해결 상태에서는 G1의 운영 보장을 주장할 수 없다.** G1은 P①~P④가 모두 충족되는 경우의 조건부 탐지 계층으로만 기술한다.
> (2) **K2-a는 객체 동일성 증명이 아니다.** D2/D3 잔여 위험 수용은 본 추천의 채택과 독립된 별도 사용자 결정이다.
> (3) **K3-wrapper 간접 증거 게이트는 미승인 상태다.**
> (4) 본 추천의 채택이 수용·해제·실행 승인 어느 것도 발생시키지 않는다.

추천 근거: (1) 새 도구 의존·임시 파일·UNTESTED 플랫폼 기능을 추가하지 않는 최소 구성 (2) 수용 조건은 모든 조합에서 E②=pin이며(그 이상을 주장하지 않음), G1·C5-d·shim은 각각 사유 구분·실행 직전 재확인·argv 직접 관측이라는 서로 다른 공백을 최소 비용으로 메움 (3) K3-wrapper는 현 구조에서 관측 지점이 확인되지 않았으므로, 설계 확장 대신 게이트 기준의 명시적 사용자 결정으로 전환하는 것이 최소 경로.

## 11. 미해결 OPEN 항목과 위험

- OPEN-1~OPEN-8 전부 OPEN (outvar 검사 위치, 반환 코드 canonical, 출력 형식·오류 코드, helper 격리, 후행 LF 경계·플랫폼 상수, C5 recheck, readonly-unset 정정, NUL 탐지 tier)
- D2(경로·symlink 신원) / D3(writer lock·원자성) / D4(CR·parser 의미) 미해결
- C-13(readonly-unset UNTESTED 정정)·C-14(§81 과장 정정): 정정 후보 — 문서·Matrix 반영 미승인
- HOLD_GLEN_BYTE_SEMANTICS_UNPROVEN / HOLD_B3_ORIGINAL_RECORD_VALIDITY_NOT_CERTIFIABLE 유지
- K3 운영 E③: wrapper·bl.txt 모두 NOT_VERIFIABLE

## 12. 사용자 별도 결정·승인 목록

1. §87 관측의 증거 인정 + HOLD_GLEN_BYTE_SEMANTICS_UNPROVEN 해제 + G-LEN 방식 채택 (3건 각각)
2. D2/D3 잔여 위험 수용 (추천 채택과 독립) 또는 K2-b 채택(+격리 측정 승인)
3. K3-wrapper 게이트 충족 기준(간접 증거 묶음) 인정
4. K3-bl.txt 격리 fixture 실행 승인, 운영 shim 입회 실행 승인
5. OPEN-8 tier 선택, OPEN-1~7 canonical 확정, D4 정책
6. C-13/C-14 및 F-01~F-09 정정의 Matrix·Notion 반영
7. D-01d wrapper 정적 읽기, 구현, 새 wrapper SHA, ev_*, base0, ledger/lock/result, CASE/CIM/V1~V10 — 전부 별도

## 13. 금지 사항과 실행 게이트

- wrapper·bl.txt 열람·수정·실행 금지 (D-01d 미승인)
- fixture·prototype·shim·`/proc/self/fd` 실험 금지 (별도 승인 전)
- PowerShell/pwsh, CIM/VIRTUAL-CIM, `vc_run_case`, `_vc_run_locked`, runner, pytest, harness, flow-check, CASE/V1~V10 금지
- Git staging/commit/cleanup, snapshot update, deploy, DEPLOY_FREEZE 해제 금지
- base0, ledger, lock, result, ev_* 생성 금지
- **K3 필수 실행 게이트: HOLD** — 필수 증거 완성(또는 게이트 기준의 명시 승인) 전 wrapper·bl.txt 실행 불허. fixture PASS의 운영 승격 금지
- FAIL_CLOSED_EXECUTION_ZERO_COUNT = DESIGN_REQUIREMENT_NOT_EXECUTION_VERIFIED

## 14. 최종 상태 및 후속 작업 경계

본 문서의 존재는 **설계 문안의 canonical 기록**일 뿐이다. ICP-1~ICP-6은 승인된 문안 정정이지 기술적 증명 완료·실행 승인이 아니다. G-LEN·K2·K3의 기술적 HOLD, 모든 OPEN, NOT_VERIFIABLE, 미채택·미승인 상태는 본 문서 생성 전후로 동일하다.

DEPLOY_FREEZE: ACTIVE / SNAPSHOT_UPDATE_ALLOWED: NO

---

## 부록 A. F-01~F-09 정정 추적표

| 추적 ID | 원안(DESIGN-01 채팅본) 위치 | 문제 | 반영 위치(본 문서) | 통합 ID |
|---|---|---|---|---|
| F-01 | §1 G1 행 "NUL 소실 탐지: 가능" | 무조건 표기 | §6 G1 열 — P①~P④ 조건부 표기 | ICP-1 |
| F-02 | §1 G1 행 false accept "P-LEN1+A-CAP 전제 하 배제" | P①·P② 누락 | §6 — P①~P④ 전체 명시 + P③·P④만으로 증명 미완성 한계 명시 | ICP-1 |
| F-03 | §2 공통 문장 "실행된 바이트의 SHA=pin이 최종 안전 조건" | E②·E③ 압축 | §7 공통 사실 — E②=pin으로 한정, E③은 K3 영역 | ICP-2 |
| F-04 | §2 K2-a 행 "수용 안전은 pin에만 의존" | 동일 | §7 K2-a 행 — "E②=pin에만 의존, E①·E③은 별도 증거" | ICP-2 |
| F-05 | §3 "운영 NOT_VERIFIABLE 영구 유지" | 미래 단정 | §8 — 현 구조 미확인 / 운영 NOT_VERIFIABLE / 구조 변경 후 미평가로 3분 | ICP-3 |
| F-06 | §4 표 "직접 관측 구조적 불가 → 영구" | 동일 | §10 표 K3-wrapper 행 | ICP-3 |
| F-07 | §4·§5 "K2-a(잔여 수용)" | 추천과 수용 결합 | §7 말미·§10 표·§10 추천 (2) — 독립 결정으로 분리 | ICP-4 |
| F-08 | §5 근거 2 "모든 조합에서 최종 방어는 pin" / 근거 3 "구조적으로 불가" | E 혼동 / 미래 단정 | §10 추천 근거 (2)·(3) | ICP-2·ICP-3 |
| F-09 | DESIGN-02의 전제 ①~④ / 증거 ①~③ 동일 기호 | 혼동 위험 | 전 문서 P①~P④ / E①~E③ 분리 (§4·§5) | ICP-5 |

## 부록 B. 출처 확인 불가 항목 (SOURCE_NOT_AVAILABLE)

1. Notion 운영 기록 기재본(DESIGN-01~04가 기재된 § 항목들) — 이번 작업에서 조회 금지, 본 문서와의 대조 미실시
2. Matrix 문서(`…EVIDENCE-PROVENANCE-MATRIX-01.md`)의 현재 본문과 본 문서의 상호 참조 정합 — 열람하지 않음
3. 원안 채팅 보고 이전의 선행 문서(VAL-01~03, DD-01~06 원문) — 본 문서는 원안이 인용한 수준까지만 반영
