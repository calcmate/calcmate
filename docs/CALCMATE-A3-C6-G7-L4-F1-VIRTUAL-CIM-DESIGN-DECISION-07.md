# CALCMATE-A3-C6-G7-L4-F1-VIRTUAL-CIM DESIGN-DECISION-07

- 상태: 신규 작성본 (DRAFT, 승인 전)
- 작성 근거: Notion 운영 기록 §§15~21, FINAL-REVIEW-01, FINAL-DOCUMENT-CORRECTION-01, FINAL-ACCEPTANCE-REVIEW-02, RFC 3629
- 적용 범위: 설계 기록 및 검토 기록. 구현·실행·배포 권한을 부여하지 않는다.
- 상태 표기: `PASS`(검증 완료), `UNTESTED`(절차만 정의, 실행 증거 없음), `NOT_VERIFIABLE`(현재 방법으로 판정 불가), `HOLD`(보류), `OPEN QUESTION`(미결), `UNAPPROVED`(미승인)

---

## 1. 목적과 범위

VIRTUAL-CIM 경로에서 wrapper와 `bl.txt`를 대상으로 바이트 동일성을 확보하는 설계 결정을 기록한다. 이 문서는 다음 두 가지를 분리해 기록한다.

1. **RFC 3629의 규범 요구사항**
2. **wrapper가 추가로 선택한 fail-closed 정책**

두 항목을 혼동하지 않는다. wrapper 정책을 RFC의 MUST로 표현하지 않는다.

---

## 2. RFC 3629 대조 근거

### 2.1 확인 방법과 한계

- 원문 출처: RFC Editor 공식 RFC 3629 (https://www.rfc-editor.org/rfc/rfc3629 , TXT: https://www.rfc-editor.org/rfc/rfc3629.txt)
- 확인 방법: §3·§4 대조는 **사용자가 제공한 RFC 3629 원문**(RFC Editor TXT 원문으로 확보되어 전달된 텍스트)을 기준으로 수행되었다. 본 절과 §2.2·§2.3의 "발췌 확인" 표기는 이 사용자 제공 원문을 가리킨다.
- 검토자가 RFC Editor 원문을 독립적으로 직접 열어 확인한 것은 **아니다**. 사용자 제공 원문의 진위에 대한 독립 검증은 **완료되지 않았다**.
- 따라서 RFC 대조 상태는 "사용자 제공 원문 기준 대조 완료 / 독립 원문 진위 검증 미완료"이다. 독립 검증이 완료되기 전까지 "RFC 원문 PASS(독립 검증)"로 표기하지 않는다.

### 2.2 §3 규범 문장 (발췌 확인)

- "Implementations of the decoding algorithm above **MUST protect against decoding invalid sequences**."
- 같은 절에서 UTF-8 정의는 U+D800–U+DFFF의 인코딩을 금지한다. 이 범위는 UTF-16 surrogate 용도로 예약되어 있다.
- CESU-8은 UTF-16 코드 값을 인코딩하므로, 그 인코딩은 UTF-8로 유효하지 않다.

### 2.3 §4 UTF-8 ABNF (발췌 확인)

```
UTF8-1      = %x00-7F
UTF8-2      = %xC2-DF UTF8-tail
UTF8-3      = %xE0 %xA0-BF UTF8-tail / %xE1-EC 2( UTF8-tail ) /
              %xED %x80-9F UTF8-tail / %xEE-EF 2( UTF8-tail )
UTF8-4      = %xF0 %x90-BF 2( UTF8-tail ) / %xF1-F3 3( UTF8-tail ) /
              %xF4 %x80-8F 2( UTF8-tail )
UTF8-tail   = %x80-BF
```

---

## 3. 필수 문구 A — malformed 입력

> RFC 3629 §3은 decoder가 잘못된 시퀀스를 decode하지 않도록 보호할 것을 요구한다(MUST). 이 의무를 "첫 오류에서 입력 전체를 거부하고 건너뛰거나 삭제하지 않는" 방식으로 이행하는 것은 wrapper fail-closed 정책이다.

**출처 구분**

| 항목 | 출처 | 분류 |
|---|---|---|
| 잘못된 시퀀스를 decode하지 않을 의무 | RFC 3629 §3 MUST | RFC 규범 요구사항 |
| 첫 오류에서 입력 전체 거부 | wrapper 정책 | fail-closed 정책 |
| 건너뛰기·삭제 금지 | wrapper 정책 | fail-closed 정책 |

RFC는 "거부 방식"을 정하지 않는다. 따라서 거부 방식은 wrapper 정책이다.

---

## 4. 필수 문구 B — CESU-8 / surrogate

> **RFC 3629 §3 (UTF-8 정의):** U+D800–U+DFFF의 UTF-8 인코딩은 금지된다. CESU-8은 이 범위의 surrogate 값을 인코딩하므로 UTF-8로 유효하지 않다.
>
> **RFC 3629 §3 (decoder MUST):** decoder는 잘못된 시퀀스를 decode하지 않도록 보호해야 한다(MUST).
>
> **wrapper 정책:** surrogate 인코딩 및 CESU-8 surrogate-pair 시퀀스는 결합·복구하지 않고 거부한다. 이 처리 방식은 RFC 규범이 아니라 wrapper의 정책이다.

**바이트 범위 (완전한 3바이트 형태)**

- surrogate 인코딩 범위: `ED A0 80` – `ED BF BF` (U+D800–U+DFFF)
- 이 범위는 §4 ABNF의 `%xED %x80-9F UTF8-tail`에서 제외된다. 즉 `ED A0-BF xx`는 어떤 유효 시퀀스에도 속하지 않는다.
- 불완전한 축약 표기 `ed a0-bf`는 이 문서에서 사용하지 않는다.

**출처 구분**

| 항목 | 출처 |
|---|---|
| `ED A0 80`–`ED BF BF`의 UTF-8 인코딩 금지 | RFC 3629 §3 UTF-8 정의 |
| 잘못된 시퀀스를 decode하지 않을 보호 의무 | RFC 3629 §3 decoder MUST (별도 항목) |
| CESU-8 surrogate-pair 시퀀스를 유효 문자로 decode하지 않음 | RFC 3629 §3 (CESU-8은 UTF-8이 아님) |
| surrogate 쌍을 결합하거나 복구하지 않고 거부 | wrapper 정책 |

---

## 5. 선택 정정 C — F5–FF 및 U+10FFFF 초과

**RFC 규범 요구사항**
- 시작 바이트 `C0–C1`, `F5–FF`는 UTF-8 시작 바이트로 유효하지 않다(§4 ABNF에 포함되지 않음).
- U+10FFFF 초과를 나타내는 시퀀스는 `F4 90–BF`(UTF8-4의 F4 범위 밖)이다.

**보충 설명 (비규범, 설명용)**
- `F5–F7`로 시작하는 시퀀스는 U+10FFFF를 초과하는 값을 가리키도록 인코딩되는 형태로 설명할 수 있다. 이는 RFC의 직접 규범 문구가 아니라 설명이다.
- `F8–FF`는 RFC 3629의 UTF-8 시퀀스에 사용되지 않는다. 이 문장은 RFC의 직접 인용이 아니라 보충 설명이다.

**기존 표와의 관계**
- 시작 바이트 표의 `F5–FF` invalid 분류는 유지한다. 충돌 없음.

---

## 6. UTF-8 바이트 표 (RFC §4 대조)

| 시작 바이트 | 길이 | 2번째 | 3번째 | 4번째 | RFC §4 행 | 판정 |
|---|---|---|---|---|---|---|
| `00-7F` | 1 | – | – | – | UTF8-1 | 일치 |
| `C2-DF` | 2 | `80-BF` | – | – | UTF8-2 | 일치 |
| `E0` | 3 | `A0-BF` | `80-BF` | – | UTF8-3 (E0 행) | 일치 |
| `E1-EC`, `EE-EF` | 3 | `80-BF` | `80-BF` | – | UTF8-3 | 일치 |
| `ED` | 3 | `80-9F` | `80-BF` | – | UTF8-3 (ED 행) | 일치 |
| `F0` | 4 | `90-BF` | `80-BF` | `80-BF` | UTF8-4 (F0 행) | 일치 |
| `F1-F3` | 4 | `80-BF` | `80-BF` | `80-BF` | UTF8-4 | 일치 |
| `F4` | 4 | `80-8F` | `80-BF` | `80-BF` | UTF8-4 (F4 행) | 일치 |

**거부 대상**: 단독 continuation `80-BF`, `C0-C1`, `F5-FF`, 누락·추가 continuation, 잘린 마지막 시퀀스, overlong(`C0-C1`, `E0 80-9F`, `F0 80-8F`), surrogate(`ED A0-BF`), U+10FFFF 초과(`F4 90-BF`, `F5-FF`).

**C1 구분**: 원문 `80-9F`는 C1 제어 문자가 아니다. C1(U+0080–U+009F)은 UTF-8에서 `C2 80`–`C2 9F`로 인코딩된다. 이 구분은 D4-C 판정에 영향을 주지만, D4-C 자체는 미결이다.

---

## 7. U+FFFD 복구 금지

- U+FFFD(replacement character)로 잘못된 바이트를 대체하는 복구는 **금지**한다.
- 출처: §15 요구사항 및 wrapper 정책.
- RFC 3629는 U+FFFD를 요구하지 않는다. 따라서 **RFC 직접 요구사항으로 표기하지 않는다.**

---

## 8. NFC 정규화 — OPEN QUESTION

- Unicode NFC 정규화 금지는 규범적 요구사항으로 **복원하지 않는다**.
- 근거가 확정되지 않았으므로 `OPEN QUESTION`으로 유지한다.
- §15의 "정규화"는 잘못된 입력을 고쳐 허용하는 일로 한정해 읽는다. Unicode NFC를 의미하지 않는다.

---

## 9. 다섯 단계 바이트 동일성 모델

| 단계 | 보장 | 비보장 | 상태 |
|---|---|---|---|
| 1. Original file bytes | 승인된 내용이 pin과 같아야 한다는 요구 | 원자적 캡처, 캡처와 원본 동일성, writer 배제 | 보장 메커니즘 없음 |
| 2. HEX capture/decode | decode 결과가 HEX와 대응 | 원본 파일 바이트와의 동일성 | 기존 fixture 기록 존재, 신규 절차 `UNTESTED` |
| 3. Pin SHA | 캡처·decode 바이트가 pin과 일치 | 경로·객체 동일성, 원자성, writer 배제 | 기존 기록 존재, 신규 절차 `UNTESTED` |
| 4. Bash string | S10·S11 통과 시에만 decode 바이트와 동일 | NUL은 반드시 거부 | 신규 S10/S11 `UNTESTED` |
| 5. Parser semantics | 없음 | CR 차이 관찰됨, `eval` 부분 실행 위험 | 보장하지 않음 (UTF-8 validator도 미구현) |

**동일성 문장**: UTF-8 유효성 판정과 SHA 검증은 캡처·decode한 동일한 바이트를 대상으로 한다. 실행 입력과의 동일성은 S10·S11 절차로 별도 확인해야 하며, 해당 절차는 현재 `UNTESTED`다. 원본 파일 객체와 캡처 바이트의 동일성, 원자적 읽기, Bash parser 의미의 동일성은 보장하지 않는다.

---

## 10. 검증 상태: VALIDATION-03 fixture와 신규 S0–S13

### 10.1 VALIDATION-03 기존 fixture 기록 (시험 범위 한정)
기존 fixture 함수에 대해서만 기록한다. 현재 로케일, S6/S10 없음.
- HEX 문법, 도구 실패 매트릭스, 크기·SHA 표
- NUL `string_ne_decode`
- `bash -c` BASH_EXECUTION_STRING probe
- `eval` `set -v` 검사
- 캡처 중 변경 6개 사례

### 10.2 신규 절차 S0–S13 — 전부 `UNTESTED`
- S0 C 로케일 범위, S1 pin 형식/`command -v`, S2 선택적 `[ -L ]`, S3/S4 od/tr rc 검사, S5 HEX 문법, S6 HEX 토큰 바이트 정렬 및 raw 바이트 정책 검사, S7 `N=${#HEX}/2`, S8 decode SHA, S9 sentinel 문자열, S10 `${#S}==N` (C 로케일), S11 문자열 SHA == V, S12 V == pin, S13 실행 후보
- S6, S10, S11, C 로케일 적용·복원, UTF-8 validator, 전체 절차는 **검증되지 않았다.** 어떤 항목도 `PASS`로 표기하지 않는다.

---

## 11. §15 요구사항 및 D2 symlink 문구 (원문 보존)

**D2 문구 (변경 금지)**

> 사전 검사에서 마지막 구성요소가 symlink로 판별되지 않은 경우에만 다음 단계로 진행한다. 다만 해당 판별의 정확성은 검증되지 않았으며, 검사 이후 경로 교체 및 TOCTOU 문제를 해결하지 않는다.

- symlink 판별 및 Windows junction: `NOT_VERIFIABLE`
- 경로 교체 및 TOCTOU: 미해결
- 경로 객체 동일성 및 원자성: 보장하지 않음

§15 요구사항 본문은 Notion 운영 기록 §15에 있으며, 이 문서에서는 위 D2 문구와 U+FFFD 정책만 인용한다.

---

## 12. 결정 상태 (전부 미승인·미결)

| 항목 | 상태 |
|---|---|
| D1 (S 전략) | RECOMMENDED, 미승인 |
| D2 (symlink) | 사용자 선택 필요 (A) |
| D3 | RECOMMENDED (A), 미승인 |
| D4-R (raw 바이트 정책) | OPEN QUESTION |
| D4-C (문자·인코딩 정책) | OPEN QUESTION |
| D5 (즉시 거부) | RECOMMENDED, 미승인 |
| D6 (길이 검사) | UNTESTED |
| D7 (`bash -n`) | 보류 (실행 금지) |
| D8 (순서: 설계 → 구현 → SHA → ev 값 → base0/CASE) | 사용자 선택 필요 |

**census**: 실제 두 파일의 바이트 census는 **미승인**이다.

---

## 13. 승인 경계 및 Gate (변경 없음)

- wrapper SHA `56eee36e56061bc884a6db205af5f67a610230d98383e8e472dd93767a6c2bfb` 및 새 SHA: **미승인**
- evidence 후보값 `ev_pf_153857`, `ev_pf2_171411`: **미승인**
- base0 생성, ledger/lock/result 생성, V1–V10 CASE: **미승인**
- wrapper 및 `bl.txt` 실행: **미승인**
- 구현, Git 변경, cleanup, snapshot update, deploy: **미승인 / 금지**

| Gate | 상태 |
|---|---|
| H-1 | PASS_WITH_LIMITATIONS |
| R0 | FAIL_CORE_R0 |
| IC-3 | HOLD |
| U-4 | INCOMPLETE |
| L0 | HOLD |
| DEPLOY_FREEZE | ACTIVE |
| SNAPSHOT_UPDATE_ALLOWED | NO |

---

## 14. 미해결 항목

1. RFC 3629 §3·§4 대조는 **사용자 제공 원문 기준으로 완료**. 검토자의 RFC Editor 독립 직접 확인 및 원문 진위 독립 검증은 **미완료**.
2. NFC 정규화 근거 — OPEN QUESTION.
3. D4-R / D4-C 정책 — OPEN QUESTION.
4. S0–S13 전 절차 및 C 로케일, UTF-8 validator — UNTESTED.
5. symlink 판별 정확성 및 TOCTOU — NOT_VERIFIABLE / 미해결.
6. 실제 두 파일 census — 미승인.
7. D1–D8 사용자 선택 — 미결.
8. 프로젝트 문서 §15 **전체 본문 검증** 미완료 — UNTESTED (본 문서에는 §15 본문을 포함하지 않고 참조만 함).
