# CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM — D1–D8 근거·출처 대조표 01

> **DRAFT / NOT USER-APPROVED**
>
> 각 주장과 선택지의 출처를 추적하기 위한 표다. 출처를 찾지 못한 내용에는 출처를 만들어 넣지 않았다.

## 0. 출처 경로

| 약어 | 정확한 경로 또는 ID |
|---|---|
| TX | `C:\Users\연수\.claude\projects\C--Users----Desktop-------v12\7d7bc9f2-d361-4cd0-9d45-80165b50fa3a.jsonl` (레코드 번호는 0부터 센 줄 번호) |
| N | Notion 페이지 `412d5dec-c0e7-81ec-a9a4-e8bad02b1abb` (2026-11-09 Fetch. §1–§40은 본문 118,283자 전체 순차 열람, §41–§46은 이후 Fetch에서 해당 절 열람. §68은 2026-11-10 KST 작업에서 해당 절 열람) |
| DD07 | `docs/CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM-DESIGN-DECISION-07.md` (SHA-256 `f6625df839612b6b0a85cec13346ceb768b7f29974e8a26790e02846570304c2`) |
| PREP | `docs/CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM-D1-D8-DECISION-PREPARATION-DRAFT-01.md` (SHA-256 `74f42509bd70bfa4a01a06480918aab9e6ca297a660f98067c60297279d8bae2`) |

"직접 검증" 열은 이번 작업에서 원문을 직접 읽어 문장을 확인했는지를 뜻한다. 기술적 주장 자체를 재시험했다는 뜻이 아니다. 이번 작업에서는 어떤 시험도 실행하지 않았다.

**보조 표기 `INTERPRETATION`:** 원문에 직접 적힌 대응이 아니라, 정의 내용이 같다는 데서 나온 해석상 대응을 뜻한다. 8개 근거 등급과 별도로 쓰며, VERIFIED_SOURCE로 승격하지 않는다.

**원문 확인 범위:** DD-01(TX-24091)과 DD-06(TX-24181)은 전문을 확인했다. VALIDATION-03(TX-24021)은 §2·§4, VALIDATION-02(TX-23943)는 §12, DD-03(TX-24131)은 §3만 확인했다. DD-05 작업 지시(TX-24157, 사용자 메시지)는 "Policy 3 바이트 범위" 문단만, DD-06 작업 지시(TX-24173, 사용자 메시지)는 "정책 1 / 정책 1a" 문단만 확인했다. DD-07-READONLY-01 결과(TX-24197)는 절 제목 목록 확인과 R·C 명칭 문자열 검색만 했고 본문을 정독하지 않았다. 잠정 통합본 보고(TX-24869)는 §1 E1–E7 정의표와 §2 근거 인덱스의 해당 행만 확인했다. DD-02·DD-04·DD-05 결과(TX-24116, TX-24146, TX-24162)는 제목만 확인했고 근거로 인용하지 않는다. P60·P61은 VALIDATION-02 작업 중의 명령·출력 기록(TX-23877·23885, TX-23927·23935, TX-23939·23941)을 직접 확인했다. 재실행은 하지 않았다.

## 1. 대조표

| # | D | 주장 또는 사실 | 출처 문서 | 경로/ID | 위치 | 원문 인용 또는 정확한 요약 | 등급 | 직접 검증 | 사용자 승인 | 한계·충돌 |
|---|---|---|---|---|---|---|---|---|---|---|
| P01 | 전체 | D1–D8 번호와 정의가 처음 나온 문서 | DESIGN-DECISION-01-RESULT | TX | TX-24091 §12 | "사용자 선택이 필요한 결정 목록" D1–D8 표 | VERIFIED_SOURCE | 예 | 아니오 | 실행 에이전트 보고서. 사용자 승인 문서 아님 |
| P02 | 전체 | DD-01 결정 주제를 요구한 지시 | Notion 운영 기록 | N | N§9 "다음 작업 — READ-ONLY 최종 설계 결정안" | S 방식 의사코드, symlink (A)/(B), 원자성 (A)/(B), CR/LF 정책, 오류 처리 결정표 요구 | VERIFIED_SOURCE | 예 | 아니오 | ChatGPT 작성 지시 |
| P03 | 전체 | D1–D8 결정표 최신 갱신본 | DESIGN-DECISION-06-RESULT | TX | TX-24181 §6, §7 | 항목별 선택지·근거·보장·검증 상태·권고 | VERIFIED_SOURCE | 예 | 아니오 | 실행 에이전트 보고서 |
| P04 | 전체 | D1–D8 사용자 승인 원문 | Notion 운영 기록 | N | §1–§46 (§1–§40 전체 순차 열람, §41–§46 해당 절 열람) | 해당 원문 없음. §45·§46은 문서 정정 결과와 최소 정정 승인 기록이며 D1–D8 정책 승인이 아님 | OPEN | 예 | — | "승인한 적 없음"으로 확대하지 않음 |
| P05 | 전체 | 검토 권고 표 | Notion 운영 기록 | N | N§10 "결정 항목에 대한 검토 권고 — 사용자 승인 아님" | D1 권고 가능, D2 권고 가능, D3 권고 가능, D4 권고 가능, D5 동의, D6 권고 가능, D7 보류, D8 동의 | REVIEWER_RECOMMENDATION | 예 | 아니오 | "동의"는 ChatGPT 검토 의견 |
| P06 | 전체 | 승인 상태 서술 | Notion 운영 기록 | N | N§12 "사용자 결정 및 승인 상태" | "D1 S 방식, D2 symlink A, D3 pin-match-only 원자성, D5 도구 부재 시 즉시 거부, D6 길이 검사: 권고 또는 후보일 뿐 사용자 승인 아님" | REVIEWER_RECOMMENDATION | 예 | 아니오 | 검토 기록 안의 서술. 사용자 승인 원문 아님 |
| P07 | D1 | N·P·S 정의 | VALIDATION-03-RESULT | TX | TX-24021 §2 | "N = naive pipes, no `pipefail`", "P = `pipefail`", "S = stepwise exit-status checks, plus `pipefail`, a sentinel guard and a `xxd && printf x` form" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P08 | D1 | N은 실패 출력 수용, P·S는 거부 | VALIDATION-03 결과 기록 | N, TX | N§9 "검증된 사항", TX-24091 §2 | naive pipe(N)는 false accept, pipefail(P)과 S는 거부 | REPORTED_RESULT | 예 (문장) | 아니오 | P의 거부는 시험한 사례에 한정. 3종 도구 모두 부재 사례는 P 미시험 (P53). 보고된 표만 확인했고 원시 시험 출력은 재확인하지 않음 |
| P09 | D1 | 원래 정의와 권고 | DD-01-RESULT | TX | TX-24091 §12 | "D1 \| 캡처 방식 \| S 방식 (단계별 `rc` + `pipefail` + 센티널)" | VERIFIED_SOURCE / REVIEWER_RECOMMENDATION | 예 | 아니오 | — |
| P10 | D1 | 선택지 | DD-06-RESULT | TX | TX-24181 §6 | "S 방식 / `pipefail`만 / naive pipe(제외)" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P11 | D1 | 새 S0–S13 절차 UNTESTED | DD-06, DD07 | TX, DD07 | TX-24181 §4, DD07§10.2 | ① 03 fixture 검증 기록, ② 새 S 전체 UNTESTED, ③ S6·S10·C 로케일·S11·S12 UNTESTED | UNTESTED | 예 | 아니오 | — |
| P12 | D1 | PREP "N·P 정의 원문 없음" | PREP | PREP | D1 표 2행 | "N·P의 구체 정의는 근거에서 확인되지 않음" | — | 예 | — | **충돌:** P07과 상충. PREP는 수정하지 않음 |
| P13 | D2 | 선택지 A/B 원문 | DD-01-RESULT | TX | TX-24091 §6 | "A: 실제 symlink 거부 (fail-closed)", "B: 지원 환경에서 별도 검증 후 허용" | VERIFIED_SOURCE | 예 | 아니오 | 원형은 N§9 지시 3 |
| P14 | D2 | 판별 NOT_VERIFIABLE | VALIDATION-02/03 기록 | N | N§8, N§9 | 실제 symlink 생성 실패, NOT_VERIFIABLE | REPORTED_RESULT | 예 (문장) | 아니오 | — |
| P15 | D2 | 사전 검사 문구 | DD07 | DD07 | §11 | "사전 검사에서 마지막 구성요소가 symlink로 판별되지 않은 경우에만 … TOCTOU 문제를 해결하지 않는다." | VERIFIED_SOURCE | 예 (이전 작업에서 전문 열람) | 아니오 | 문구 원형 N§15 권장 문구 |
| P16 | D3 | 선택지 A/B 원문 | DD-01-RESULT | TX | TX-24091 §7 | "A (pin 일치 시에만 실행)", "B (스냅샷/불변 객체/작성자 배제)" | VERIFIED_SOURCE | 예 | 아니오 | 원형 N§9 지시 4 |
| P17 | D3 | hybrid 처리 결과 | VALIDATION-03 기록 | N | N§9 | pin과 다른 hybrid 거부, 승인 바이트와 같은 경우에만 실행 | REPORTED_RESULT | 예 (문장) | 아니오 | 원자성·writer lock 미입증 |
| P18 | D3 | "pin-match-only 원자성" 명칭 | Notion 검토 기록 | N | N§12 | "D3 pin-match-only 원자성" | VERIFIED_SOURCE | 예 | 아니오 | DD-01 D3의 선택지 A를 줄여 부른 이름. 명칭 대응 해소 |
| P19 | D4 | 원래 D4 정의 | DD-01-RESULT | TX | TX-24091 §8, §12 | "D4 \| CR/LF 정책 \| LF-only + CR 바이트 거부". 선택지 4개 표 | VERIFIED_SOURCE | 예 | 아니오 | — |
| P20 | D4 | CR-only가 LF-only가 아니라는 지적 | Notion 검토 기록 | N | N§11 | "선택지 (i)인 CR 바이트만 거부하는 정책은 엄밀한 의미의 LF-only allow-list가 아니다" | REVIEWER_RECOMMENDATION | 예 | 아니오 | — |
| P21 | D4 | CR-reject, ASCII-LF-STRICT, 정책 3, 정책 1a 명칭 | DD-03-RESULT | TX | TX-24131 §3 | 정책 1 "CR-reject", 정책 2 `{0a} ∪ {20–7e}` "ASCII-LF-STRICT", 정책 1a `0d`·`00` 거부, 정책 3 기본 집합은 정책 2에서 시작 | VERIFIED_SOURCE | 예 (해당 문단) | 아니오 | DD-03 본문 전체는 대조하지 않음 |
| P22 | D4 | "Policy 3" 바이트 범위 모순 | Notion / DD-05 지시 | N, TX | N§13, TX-24157 | 출처별로 분리: (1) N§13 — "보고서의 `80-ff` 범위가 조사 대상이라는 설명과 `80-9f` C1 기본 거부가 충돌한다" (충돌 지적과 해소 요구). 같은 항목의 범위 분리 지시도 포함: "범위를 명확히 분리한다: `80-9f`는 기본 거부이며, 추가 허용은 개별 바이트의 필요 근거와 별도 명시적 사용자 승인 없이는 불가하다. `a0-ff`는 별도 인코딩/문자 정책과 요구 근거를 확인해야 한다." (2) TX-24157 (DD-05 작업 지시) — 「"80-9f": C1 영역. 기본 거부.」, 「"a0-ff": 별도 인코딩 및 문자 정책 검토 대상.」 (범위 분리 지시). "`80-ff` 조사 대상" 표현은 N§13에만 있고 TX-24157에는 없음 | REVIEWER_RECOMMENDATION | 예 | 아니오 | 이후 N§14가 `80-9f`=C1 표현 자체를 오류로 지적 |
| P23 | D4 | 정책 1/1a NUL 차이 | Notion / DD-06 | N, TX | N§14 §3, TX-24181 §5 | 정책 1은 NUL이 S6 통과 가능, 1a는 CR과 NUL 거부 | VERIFIED_SOURCE | 예 | 아니오 | S6·S10·S11 UNTESTED |
| P24 | D4-R | R1/R1a/R2/R3 최초 정의 | DD-06-RESULT | TX | TX-24181 §6 "D4-R 원시 바이트 정책" | "R1 CR-only / R1a CR+NUL / R2 ASCII-LF-STRICT `{0a} ∪ {20–7e}` / R3 근거 기반 allow-list" | VERIFIED_SOURCE | 예 | 아니오 | 정의 문구 자체에 한정 |
| P24a | D4-R | R2 = ASCII-LF-STRICT 대응 | DD-06-RESULT | TX | TX-24181 §3.2, §6 | "R2 (ASCII-LF-STRICT)", "R2 ASCII-LF-STRICT `{0a} ∪ {20–7e}`" | VERIFIED_SOURCE | 예 | 아니오 | 원문에 직접 명시 |
| P24b | D4-R | R1 = 정책 1(CR-reject), R1a = 정책 1a, R3 = 정책 3 대응 | DD-06-RESULT, DD-03-RESULT | TX | TX-24181 §6, TX-24131 §3 | DD-06의 R1 "CR-only"·R1a "CR+NUL"·R3 "근거 기반 allow-list"와 DD-03의 정책 1 "CR-reject"·1a "`0d`와 `00`을 함께 거부"·정책 3 "정책 2와 같은 집합에서 시작하고, 조사로 확인된 필요 바이트만 추가"의 내용이 같음 | INTERPRETATION | 예 (양쪽 문장) | 아니오 | 원문에 대응 관계가 직접 적혀 있지 않음. 해석상 매핑 |
| P25 | D4-R/C | 계층 분리 근거 | Notion 검토 기록 | N | N§14 §1, N§15 §3 | "원시 바이트 허용 정책과 문자 인코딩/문자 허용 정책을 분리한다", "D4-R raw-byte policy와 D4-C character/encoding policy를 분리했다" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P26 | D4-C | C-none/C-UTF8/C-other 최초 정의 | DD-06-RESULT | TX | TX-24181 §6 "D4-C 문자 수준 정책" | "C-none(R2일 때만 의미 있음) / C-UTF8(형식 유효성 + 코드 포인트 거부 목록) / C-other(다른 인코딩)", "규칙 미정의, `UNTESTED`" | VERIFIED_SOURCE | 예 | 아니오 | C-UTF8 거부 목록·C-other 미정의 |
| P27 | D4-R/C | 계층 간 의존 | DD-06-RESULT | TX | TX-24181 §3.2 의존표 | R2 → D4-C 불필요. R1/R1a → 인코딩된 C1 통과 명시 필요. R3에서 `80` 이상 허용 → D4-C 필요 | VERIFIED_SOURCE | 예 | 아니오 | — |
| P28 | D4-R/C | R·C 명칭이 DD-07 §12에 있다는 주장 | PREP, Notion | PREP, N | PREP D4-R·D4-C 2행, N§39 | "DESIGN-DECISION-07 §12" 출처 표기 | — | 예 | — | **충돌:** DD07 파일 전체 검색 결과 R1/R2/R3/C-UTF8/C-none/C-other 0건. DD-07-READONLY-01 보고(TX-24197)에도 없음. 실제 최초 출처는 P24·P26 |
| P29 | D4-R | census 성격 | DD-06-RESULT | TX | TX-24181 §7 | census는 "R2·R3 또는 D4-C를 고려할 때만 의미 있음. 결과는 존재 여부만 보여주며 허용 근거가 아님" | REVIEWER_RECOMMENDATION | 예 | 아니오 | census 미승인 (N§12–§15) |
| P30 | D4-C | UTF-8 형식 유효성 표 | DD07 | DD07 | §6 | RFC 3629 §4 ABNF와 행별 일치 표 | VERIFIED_SOURCE (문서) | 예 (이전 작업) | 아니오 | RFC 원문 독립 진위 UNCONFIRMED. validator UNTESTED |
| P31 | D5 | 원래 정의와 권고 | DD-01-RESULT | TX | TX-24091 §12 | "D5 \| 필수 도구 부재 \| 즉시 거부 (HOLD 아님)" | VERIFIED_SOURCE / REVIEWER_RECOMMENDATION | 예 | 아니오 | — |
| P32 | D5 | 선택지 | DD-06-RESULT | TX | TX-24181 §6 | "즉시 거부 / HOLD" | VERIFIED_SOURCE | 예 | 아니오 | HOLD 세부 동작 미서술 |
| P33 | D5 | 도구 부재 시험 결과 | DD-01 요약 | TX | TX-24091 §3 쟁점표 | "도구 부재 \| P0의 `command -v` + 단계 `rc` \| 03 검증됨 (xxd 부재, 3종 부재)" | REPORTED_RESULT | 예 (문장) | 아니오 | P0 코드 자체 UNTESTED. 이 행은 DD-01 §3의 S 알고리즘 쟁점표이며, "03 검증됨"은 VALIDATION-03 §4의 실제 시험 사례로 한정됨: `xxd` 부재는 N·P·S REJECT 0, 3종 도구 모두 부재는 S만 시험해 REJECT 0 (N·P 미시험) (P59). C9 충돌의 구성 항목(P57–P59)이 아니며, D5 충돌 맥락은 C9·OE-31 참조 |
| P34 | D5 | "D5 도구 부재 처리" 명칭 | Notion 검토 기록 | N | N§12, N§13 | "D5 도구 부재 시 즉시 거부", "D5 도구 부재 처리" | VERIFIED_SOURCE | 예 | 아니오 | DD-01 D5와 같은 항목. 명칭 대응 해소 |
| P35 | D6 | 원래 정의와 선택지 | DD-01, DD-06 | TX | TX-24091 §12, TX-24181 §6 | "D6 \| 길이 검증(7b) 추가 여부 \| 추가", "추가 / 미추가" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P36 | D6 | 7b 미검증, C 로케일 필요 | Notion 검토 기록 | N | N§10 §2 | "7b는 해시 비교를 대체하지 않는 보조 검사이며 아직 미검증이다" | UNTESTED | 예 | 아니오 | — |
| P37 | D7 | 원래 정의와 선택지 | DD-01, DD-06 | TX | TX-24091 §12, TX-24181 §6 | "D7 \| `bash -n` 사전 검사 추가 여부 \| 보류 (선택)", "도입 / 보류" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P38 | D7 | 과거 `bash -n` 통과 보고 | WRAPPER 최소 수정 결과 | N | N§6 "결과 요약" | "`bash -n` 및 격리 테스트 그룹 최종 통과" | REPORTED_RESULT | 예 (문장) | 아니오 | wrapper 문법 검사 결과이며 D7 설계 효과의 증거 아님 |
| P39 | D7 | 실행 보류·금지 유지 | Notion 지시 | N | N§40 "직전 READ-ONLY 보고서 검토" 1 | "D7의 현재 실행 보류·금지 제한은 기존 제한으로 계속 유지한다" | VERIFIED_SOURCE | 예 | 아니오 (ChatGPT 기록) | — |
| P40 | D8 | 원래 정의 | DD-01-RESULT | TX | TX-24091 §12 | "① 설계 결정 → ② 구현 승인(wrapper 수정) → ③ 새 SHA 승인 → ④ `ev_*` 값 승인 → ⑤ base0/CASE" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P41 | D8 | 순서를 무조건 마지막에 두지 않음 | Notion 지시 | N | N§40 3 | "D8을 무조건 마지막 결정으로 정하지 않는다" | VERIFIED_SOURCE | 예 | 아니오 | — |
| P42 | D8 | 미승인 대상 | Notion 승인 경계 | N | N§3, N§6–§9 | wrapper SHA, ev 후보값, base0, V1–V10 미승인 | VERIFIED_SOURCE | 예 | — | — |
| P43 | 관련 | bl.txt pin 승인 | Notion 사용자 승인 | N | N§2 항목 6 | "`bl.txt` pin SHA-256을 다음 값으로 승인한다: `68d49a41e2799fd846ac43d6de679d5a9b16bfa50116ae621d5fca016d209c90`" | USER_APPROVED | 예 | 예 (pin 값 한정) | `vc_bl_pin_ok` 결함 수정과 별개 |
| P44 | 관련 | vc_bl_pin_ok 해시 결함 | Notion / DD-01 | N, TX | N§6 "ChatGPT 검토 후속 결정", TX-24091 §2 | `printf '%s\n' "$VC_BL_SRC"` 해시와 실행 바이트 불일치 | REPORTED_RESULT | 예 (문장) | 아니오 | 수정 기록 미발견 |
| P45 | 관련 | VALIDATION-02 scope deviation | Notion | N | N§8 "실행 범위 이탈" | 실제 `bl.txt`가 검증된 문자열을 통해 1회 실행됨. 소급 승인하지 않음 | VERIFIED_SOURCE | 예 | 아니오 | 기존 문서는 "VALIDATION-03"으로 표기. 실제 기록 위치는 VALIDATION-02 결과(N§8). **정정 이력(C-12):** N§8의 "1회"는 불완전한 요약. 명령 기록상 실제 `bl.txt` 실행은 총 4회 (P61). 실제 wrapper 로딩은 P60. N§8 원문은 보존 |
| P46 | 관련 | 시작 기준선 누락 | Notion | N | N§9 "미해결 사항" 2 | 테스트 시작 전 기준선을 캡처하지 않음. 편차 | VERIFIED_SOURCE | 예 | 아니오 | 해소 기록 미발견 |
| P47 | 등급 | E1–E7 정의 (번호 목록) | Notion 지시 | N | N§31 "허용 범위" | 1 사용자 메시지 원문 직접 확인 … 6 명시적 사용자 승인, 7 미확인·미검증·사용자 결정 필요 | VERIFIED_SOURCE | 예 | 아니오 | E 라벨 없이 번호만 |
| P48 | 등급 | E1–E7 정의 (라벨 표) | PROVISIONAL-CONSOLIDATION-03 보고 | TX | TX-24869 §1 | "E1 사용자 메시지에 제공된 원문에서 직접 확인 … E6 명시적 사용자 승인 \| E7 미확인·미검증·사용자 결정 필요" | VERIFIED_SOURCE | 예 | 아니오 | N§31 목록과 순서·의미는 일치하나 문구는 완전히 같지 않음 (예: §31 1번 "원문 보고서에서 직접 확인" ↔ 표 E1 "원문에서 직접 확인", 표 E2에 "(검색 하이라이트 포함)" 추가). 정의표의 존재는 공식 채택을 뜻하지 않음. E1–E7은 UNDEFINED 유지 |
| P49 | 등급 | E6 정의 확정 불가 서술 | Notion 검토 기록 | N | N§35 보완 C | "E6의 공식 정의를 확정할 수 없다" | REVIEWER_RECOMMENDATION | 예 | 아니오 | **충돌:** N§31 6번 "명시적 사용자 승인"과 상충. 충돌은 해결하지 않음 (OPEN). 이후 N§41–§46도 E1–E7을 UNDEFINED·미확정으로 기록 |
| P50 | 등급 | 정의와 다른 E 사용 | 통합 보고 / Notion | TX, N | TX-24869 §2, N§34 | "Notion §20 (직접 읽음) … E6", "설계 문서 기재(E1)" | — | 예 | — | E1은 "사용자 메시지 원문"인데 설계 문서 작성 기록에 E1 적용. Notion 기록에 E6 적용 |
| P51 | D1 | DD-01 §2의 P 설명 | DD-01-RESULT | TX | TX-24091 §2 | "실패 전수 거부는 N 방식(naive pipe)에서 깨지고 P(`pipefail`)와 S(단계별 + 센티널)에서는 유지됩니다." | VERIFIED_SOURCE | 예 | 아니오 | P52와 충돌 |
| P52 | D1 | DD-01 §12의 P 설명 | DD-01-RESULT | TX | TX-24091 §12 D1 행 | "naive/단독 pipefail은 03에서 결함 확인. S는 거부 사유 분류까지 제공" | VERIFIED_SOURCE (문장 존재) | 예 | 아니오 | **충돌:** P51, P53과 상충. OPEN 보존 |
| P53 | D1 | VALIDATION-03 §4의 P 결과 | VALIDATION-03-RESULT | TX | TX-24021 §4 실패 행렬 | P 열은 시험한 모든 사례에서 REJECT 0. "`od`, `tr`, `xxd` all missing" 행은 "not run for N, P" | REPORTED_RESULT | 예 (표) | 아니오 | 3종 도구 모두 부재 사례는 P 미시험 (UNTESTED) |
| P54 | D4-C | DD-06 §7의 C-none 결합 | DD-06-RESULT | TX | TX-24181 §7 census 행 | "파일을 읽지 않는 경로는 R1/R1a + C-none(규칙 없음 명시) 또는 R2" | VERIFIED_SOURCE (문장 존재) | 예 | 아니오 | **충돌:** P26의 "C-none(R2일 때만 의미 있음)"과 상충. OPEN 보존 |
| P55 | D4-R | D4-R 미선택 시 S6 패턴 미정 | DD-06-RESULT | TX | TX-24181 §7 D4-R 행 | "S6 패턴 미정, HOLD" | VERIFIED_SOURCE | 예 | 아니오 | 구현상 연결. 정책 결정 순서와 구분 |
| P56 | 관련 | VALIDATION-02 실제 `bl.txt` 실행 | VALIDATION-02-RESULT | TX | TX-23943 §12 "Changes" | "the real `bl.txt` once through a verified string" | VERIFIED_SOURCE | 예 | 아니오 | P45의 원 보고. 소급 승인 없음. **정정 이력(C-12):** "once"는 불완전한 요약. 같은 작업의 명령 기록상 실제 `bl.txt` 실행은 총 4회 (P61). VALIDATION-02 §12 원문은 보존 |
| P57 | D5 | DD-01 §3의 도구 부재 서술 | DD-01-RESULT | TX | TX-24091 §3 쟁점표 "빈 HEX 와 empty-input 해시" 행 | "`xxd` 부재 + 빈 해시 pin에서 N만 ACCEPT했음" | VERIFIED_SOURCE (문장 존재) | 예 | 아니오 | P58과 충돌 |
| P58 | D5 | DD-01 §12의 D5 권고 이유 | DD-01-RESULT | TX | TX-24091 §12 D5 행 | "03에서 부재 시 모든 방식이 안전하게 거부되는지 확인됨" | VERIFIED_SOURCE (문장 존재) | 예 | 아니오 | **충돌:** P57, P59와 상충. OPEN 보존 |
| P59 | D5 | VALIDATION-03 §4의 도구 부재 결과 | VALIDATION-03-RESULT | TX | TX-24021 §4 실패 행렬 | "`xxd` missing from PATH": N·P·S REJECT 0. "`xxd` missing and pin = hash of empty input": N "ACCEPT (exec 0 only because the string was empty)", P·S REJECT 0. "`od`, `tr`, `xxd` all missing": "not run for N, P", S REJECT 0 | REPORTED_RESULT | 예 (표) | 아니오 | S의 거부는 시험 사례에 한정. 3종 부재 사례는 N·P 미시험 (UNTESTED) |
| P60 | 관련 | VALIDATION-02 중 실제 wrapper 로딩 (C-11) | VALIDATION-02 명령·출력 기록 | TX | TX-23927 (명령), TX-23935 (출력), TX-23943 §3 | 명령: `C="$SD/vc_exec_control_01.sh"`, `cap "$C" 56eee36e…; WS=$CAP_S` 뒤 (A) `A1=$( ( eval "$WS"; declare -f … ) )`, (B) `A2=$( ( source "$C"; declare -f … ) )`. 출력: `eval "$S"  : 3810c86b0dbc4eca 27`, `source file : 3810c86b0dbc4eca 27` | VERIFIED_SOURCE (명령·출력 기록 존재) / REPORTED_RESULT (출력값) | 예 (기록) | 아니오 | (A)와 (B)는 별개 행위이며 둘 다 서브셸 안에서 실행. (B)는 검증 문자열이 아니라 경로를 다시 읽음. 함수 해시 `3810c86b0dbc4eca`·함수 수 27은 당시 도구 출력. 출력 외 부작용은 NOT_VERIFIABLE. 승인 근거 없음. 범위: OPEN (사용자 결정 N§68. (A)·(B) 각각 OPEN. 소급 승인·위반 확정 아님). 결정 전 분류: SCOPE_CONFLICT_REQUIRES_USER_DECISION (TX-23865 §6 "실제 wrapper 본 실행" 차단과 "실제 운영 파일을 대상으로 실행하지 않는다" 사이의 해석 충돌). 같은 명령의 "blockers called: 0"은 부모 셸 카운터라 서브셸·자식 프로세스 안의 호출 부재를 증명하지 못함. 재현하지 않음 |
| P61 | 관련 | VALIDATION-02 중 실제 `bl.txt` 실행 횟수 (C-12) | VALIDATION-02 명령·출력 기록 | TX | TX-23877·23885, TX-23927·23935, TX-23939·23941 | (1) TX-23877 시작 기준선 `bash "$SD/bl.txt"` 직접 실행. (2) TX-23927 `env -u BASH_ENV bash --norc --noprofile -c "$BS"` 검증 문자열 실행. (3) TX-23927 `bash "$SD/bl.txt"` 직접 실행. (4) TX-23939 종료 기준선 `bl=$(bash "$SD/bl.txt" 2>&1)` 직접 실행. (2)·(3) 출력: `via S: e68acb10cbf9  direct: e68acb10cbf9  same` | VERIFIED_SOURCE (명령·출력 기록 존재) / REPORTED_RESULT (출력값) | 예 (기록) | 아니오 | 총 4회. VALIDATION-02 §12와 N§8의 "1회" 요약은 불완전 (정정 이력, 원문 보존). (2)·(3): OUTSIDE_EXPLICIT_SCOPE. (1)·(4): OPEN (사용자 결정 N§68. 기준선 목적의 제한적 허용으로 해석하지 않음. 소급 승인·위반 확정 아님). 결정 전 분류: SCOPE_CONFLICT_REQUIRES_USER_DECISION (TX-23865 §8 기준선 요구 ↔ §6 실제 운영 파일 대상 실행 금지). 실행 사실과 승인 사실은 별개. (2)·(3)의 출력 해시 일치는 입력 바이트 동일성이나 실행 안전성을 증명하지 않음. 종료 코드·출력 외 부작용 NOT_VERIFIABLE |

## 2. 충돌 요약

| 충돌 | 내용 | 처리 |
|---|---|---|
| C1 (P12) | PREP의 "N·P 정의 원문 없음" ↔ TX-24021 §2, N§9 | PREP은 수정하지 않음. 정의서에 정정 사실 기록 |
| C2 (P28) | PREP·N§39의 R·C "DD-07 §12" 출처 ↔ DD07 파일과 TX-24197에 해당 명칭 없음 | 최초 출처는 DD-06-RESULT(TX-24181). 기존 기록은 수정하지 않음 |
| C3 (P45) | 기존 통합 초안·PREP의 "VALIDATION-03 scope deviation" ↔ N§8의 VALIDATION-02 결과 | 실제 기록 위치는 VALIDATION-02(N§8). 기존 문서는 수정하지 않음 |
| C4 (P49) | N§35 "E6 정의 확정 불가" ↔ N§31·TX-24869 정의 | 정의 원문 존재. 기존 문서의 UNDEFINED 표기 변경 여부는 사용자 결정 |
| C5 (P50) | E 등급의 정의와 다른 적용 | 기록만 함 |
| C6 (P51–P53) | DD-01 §12 "단독 pipefail 결함" ↔ DD-01 §2·§3 및 VALIDATION-03 §4의 P 결과 | 원문 모순. 해결하지 않고 OPEN 보존 |
| C7 (P26, P54) | DD-06 §6 "C-none은 R2일 때만" ↔ DD-06 §7 "R1/R1a + C-none 또는 R2" | 원문 모순. 해결하지 않고 OPEN 보존 |
| C8 (P24b) | 정책 번호와 R 명칭의 대응이 원문에 직접 적혀 있지 않음 | INTERPRETATION으로 표시 |
| C9 (P57–P59) | DD-01 §12 D5 "모든 방식이 안전하게 거부" ↔ DD-01 §3 "N만 ACCEPT" 및 VALIDATION-03 §4의 N ACCEPT·N/P 미시험 | 원문 모순. C6(D1 P 충돌)과 별개. 해결하지 않고 OPEN 보존 |
| C10 (P60, P61) | VALIDATION-02의 실제 wrapper 로딩 (A)·(B)와 기준선 `bl.txt` 실행 (1)·(4) ↔ TX-23865 §6 금지와 §8 기준선 요구 | 사용자 결정(N§68): (A)·(B)·(1)·(4) 모두 OPEN 유지. 소급 승인·위반 확정 아님 (과거 행위를 소급 승인하거나 위반으로 확정하는 것으로 해석하지 않음). (A)와 (B)는 별개 행위이며 (B)는 경로 재읽기 특성 보존. (1)·(4)는 기준선 목적의 제한적 허용으로 해석하지 않음. 결정 전 분류: SCOPE_CONFLICT_REQUIRES_USER_DECISION |
