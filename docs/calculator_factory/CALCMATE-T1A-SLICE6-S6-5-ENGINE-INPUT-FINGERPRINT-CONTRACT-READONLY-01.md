# T1-A Slice 6 — S6-5 `engine.hash`·`input_fingerprint` 연결 계약 READ_ONLY 설계 (2026-12-17)

- 상태: **READ_ONLY 설계 초안. 미승인.** 코드·테스트·Contract·Registry·DB·운영 JS 변경 없음.
- 범위: `content/calculator/writer.py::build_content_observation`의 `engine.hash`와 `input_fingerprint`를 채우는 계약, 운영 JS 스크립트 해시와 `examples_hash`·블로그 `input_hash`의 관계, `modules/content_gate/fingerprint.py` 규칙과의 정합성.
- 선행 문서: `CALCMATE-T1A-SLICE6-CONTENT-ENGINE-CONNECTION-READONLY-01.md`(S6-5), `docs/calculator_factory/CQ24-D3_판정_지문_계약.md`(W1·W2·W3 계약).
- 이 문서는 구현을 승인하지 않는다. 구현은 별도 승인 후 별도 PR로 진행한다.

## 1. 현행 확인 사실 (정적 + 읽기 전용 확인)

| 항목 | 현행 | 근거 |
|---|---|---|
| 관찰 결과 `engine` | `{"basis": None, "hash": None, "reason": "NOT_AVAILABLE_AT_CONTENT_STAGE"}` | `content/calculator/writer.py` `build_content_observation` |
| 관찰 결과 `input_fingerprint` | `None`, `input_fingerprint_reason="DEFERRED_W5"` | 같은 함수, `CQ24-D3_판정_지문_계약.md` §11.1 |
| 예시 실행기 | `modules/js_node_runner.run_calculator()`가 `_site/{slug}/script.js`를 한 번 읽어 Node로 실행 | `modules/js_node_runner.py` |
| 실행기 반환 `meta` | `{"ok", "process_calls", "elapsed_ms", "error"}` — 스크립트 해시 없음 | 같은 파일 |
| 예시 provider | 15개 모두 `_node_results()` 경유(운영 JS 결과 소비) | `content/calculator/example_builder.py` |
| 운영 스크립트 블록 | 2026-12-17 읽기 전용 확인 기준 15개 `_site/{slug}/script.js` 모두 `window.computeResult = function` 블록 추출 가능 | `fingerprint.extract_engine_block()` 일회 확인. 커밋된 테스트 증거는 아님 |
| `examples_hash` 입력 | `example_context["verified_examples"]`만 정규 JSON SHA-256 | `fingerprint.examples_hash`, `writer.build_content_observation` |
| 프롬프트 입력 | `example_context` **전체**를 `json.dumps`로 삽입 | `content/calculator/prompt.py` `get_faq_prompt`·`get_article_prompt` |
| 블로그 `input_hash` 입력 | calc 필드 + intent + `example_context` **전체** | `content/blog/writer.py::_compute_input_hash` |
| 계약의 엔진 지문 | `engine_hash(extract_engine_block(script_js))` = `computeResult` 블록 SHA-256. `engine_basis`는 `generated`/`built`/`deployed` | `fingerprint.py` §엔진 블록, 계약 §3 |
| `deployed` 의미 | 진단 전용. READY는 `generated`, Build는 `built`만 근거로 쓴다 | 계약 §3, `verdict.engine_basis_allowed` |
| 알려진 불일치 | `verdict.evaluate_engine_basis(basis="deployed", hash)`가 `PASS`를 반환(S-13). 패키지 C 미승인 | 계약 §3 |
| 현행 회귀 테스트 | 관찰 결과 `engine`·`input_fingerprint`가 `null`과 사유 코드를 유지하는지 고정(E-07 등) | `tests/test_content_gate_w3_wiring.py` |
| 선행 미결 | `ssot_version` 권위 출처 해결(U-2, 2026-12-17), W5 저장 스키마 미승인, `tolerance_policy_ref` 미결 | 계약 §9·§12 |

## 2. 설계 원칙

1. **실행 시점에 캡처한다.** 예시를 계산한 바로 그 스크립트 내용에서 해시를 만든다. 관찰 단계에서 `_site` 파일을 다시 읽어 해시하지 않는다. 실행과 해시 사이에 파일이 바뀌면 다른 엔진을 가리키는 지문이 되기 때문이다(TOCTOU).
2. **값을 만들지 못하면 `null` + 사유를 남긴다.** 해시를 추정하거나 현재 파일 해시로 대체하지 않는다.
3. **엔진 해시는 `computeResult` 블록 해시다.** 전체 `script.js` 해시가 아니다. CTA·동적 FAQ 문구 변경은 엔진 변경으로 잡으면 안 된다(계약 §3 경계 규칙).
4. **예시 해시와 엔진 해시를 분리한다.** `examples_hash`는 입출력 예시의 지문이고, `engine_hash`는 그 예시를 만든 엔진의 지문이다.
5. **콘텐츠 단계의 정직한 basis는 `deployed`다.** 콘텐츠 예시는 `_site/{slug}/script.js`를 실행해 만든다. 이는 계약의 `deployed`에 해당하며 진단 전용이다. READY·Build 근거로 승격하지 않는다.
6. **관찰은 판정·저장을 바꾸지 않는다.** 새 필드는 반환값에만 붙고 DB payload·저장 조건·최종 판정에 쓰지 않는다(계약 §11.4).

## 3. 운영 JS 스크립트 해시 계약

### 3.1 해시 정의

```
engine_hash = fingerprint.engine_hash(
    fingerprint.extract_engine_block(script_content_that_was_executed)
)
```

- `script_content_that_was_executed`: `run_calculator()`가 `path.read_text(encoding="utf-8")`로 읽어 harness에 넣은 바로 그 문자열.
- `extract_engine_block()`이 CRLF/CR을 LF로 바꾸고, 첫 `window.computeResult = function`부터 `window.SM_CTA_RULES = ` 또는 `window.SM_DYNAMIC_FAQ = ` 직전까지 자른 뒤 끝 공백만 제거한다.
- 결과는 64자리 소문자 16진수 SHA-256. 형식은 `fingerprint.is_sha256()`으로 검증한다.
- 전체 파일 SHA-256은 쓰지 않는다. 전체 해시가 필요하면 진단용으로 별도 이름을 쓴다(이 계약 범위 밖).

### 3.2 실행기 반환 확장(구현 시)

`run_calculator()`의 `meta`에 다음을 추가하는 계약을 제안한다.

| 키 | 값 |
|---|---|
| `engine_hash` | 위 해시. 블록이 없거나 읽기 실패 시 `None` |
| `engine_block_reason` | 정상이면 없음 또는 `None`. 블록 없음이면 `"NO_ENGINE_BLOCK"` |

- `elapsed_ms`·`process_calls`·`error`는 진단용 실행 메타데이터다. 해시·예시 컨텍스트·입력 지문에 넣지 않는다(계약 §1 실행 메타데이터 제외와 같은 원칙).
- `script.js`의 절대 경로, OS 경로 구분자, Node 실행 경로, Node 버전, 실행 시각은 해시와 예시 컨텍스트에 넣지 않는다. 환경 의존 값이라 재현 지문을 흔든다.
- `engine_hash`는 스크립트를 읽은 뒤 한 번만 계산한다. Node 실행 전후로 파일을 다시 읽지 않는다.

### 3.3 블록이 없을 때

- `engine_hash=None`, `engine_block_reason="NO_ENGINE_BLOCK"`으로 반환한다. `sha256("")` 같은 가짜 값을 만들지 않는다.
- 예시 provider 경로(`_node_results`)는 **fail-closed**를 권장한다. 즉 `meta["engine_hash"]`가 유효한 SHA-256이 아니면 `RuntimeError`를 내고 `build_example_context()`를 실패시킨다. 근거 없는 예시를 조용히 콘텐츠로 보내지 않기 위해서다.
- 이 fail-closed는 별도 결정 항목이다(§8 D-2). 채택하지 않으면 provider는 예시를 만들되 `engine_provenance`에 `hash: null`, `reason: "NO_ENGINE_BLOCK"`을 남기고, 관찰 단계에서 `engine.hash=null`이 된다.

## 4. 예시 컨텍스트에 출처를 싣는 방법

### 4.1 위치: `verified_examples` 밖, 최상위 키

권장 구조:

```json
{
  "verified_examples": [
    {"inputs": {}, "result": {}}
  ],
  "facts": [],
  "engine_provenance": {
    "schema": "calcmate-engine-provenance@1",
    "basis": "deployed",
    "hash": "<64자리 소문자 16진수>"
  }
}
```

- `engine_provenance`는 `verified_examples` 항목 안에 넣지 않는다. 항목 안에 넣으면 `examples_hash`가 엔진 변경까지 포함하게 되어 "예시 지문"과 "엔진 지문"이 섞이고, G-CALC·프롬프트 예시 JSON도 오염된다.
- 필드는 최소한으로 둔다. `schema`(구조 버전), `basis`(현행 `"deployed"` 고정), `hash`만 해시 입력으로 쓴다. `reason`은 `hash=null`일 때만 선택적으로 둔다.
- provider가 `_node_results()`를 여러 번 호출하면 모든 호출의 `engine_hash`가 같은지 확인한다. 다르면 fail-closed다(중간에 스크립트가 바뀐 빌드).
- 공통 헬퍼(`_context()` 등)에서 provenance를 붙이면 provider 15개가 같은 형식을 쓴다.

### 4.2 `null`/사유 규칙

| 상황 | `engine_provenance` | 관찰 `engine` | 관찰 `input_fingerprint` |
|---|---|---|---|
| Node 실행 성공 + 유효 해시 | `{schema, basis:"deployed", hash}` | `{basis:"deployed", hash, reason:null}` | 계산 시도(§6) |
| 블록 없음( fail-closed 미채택 시) | `{..., basis:"deployed", hash:null, reason:"NO_ENGINE_BLOCK"}` | `{basis:null, hash:null, reason:"NO_ENGINE_BLOCK"}` | `null`, 사유 `ENGINE_HASH_UNAVAILABLE` |
| `engine_provenance` 자체가 없음(수동·레거시 `example_context`) | 없음 | `{basis:null, hash:null, reason:"PROVENANCE_MISSING"}` | `null`, 사유 `PROVENANCE_MISSING` |
| 해시 형식 오류 | 거부(관찰 시 `ENGINE_HASH_INVALID`) | `{basis:null, hash:null, reason:"ENGINE_HASH_INVALID"}` | `null`, 사유 `ENGINE_HASH_INVALID` |
| 예시 없음(`example_context=None` 또는 `verified_examples=[]`) | 해당 없음 | 현행과 동일하게 값 없음 + 사유 | `null`, 사유 `EXAMPLES_MISSING`(또는 현행 `DEFERRED_W5` 유지) |
| 관찰 계산 예외 | — | 오류 경로 반환(§11.2 유지) | 오류 경로에는 넣지 않음 |

- 기존 사유 코드 `NOT_AVAILABLE_AT_CONTENT_STAGE`는 "정말 출처를 확보할 수 없는 경로"에만 남긴다. 새 코드(`PROVENANCE_MISSING`, `ENGINE_HASH_UNAVAILABLE`, `ENGINE_HASH_INVALID`, `NO_ENGINE_BLOCK`)는 사유를 구분해 기록한다.

## 5. `examples_hash`·블로그 `input_hash`와의 관계

### 5.1 `examples_hash`

- 정의 유지: `examples_hash = fingerprint.examples_hash(example_context["verified_examples"])`.
- `engine_provenance`가 `verified_examples` 밖에 있으므로 **엔진만 바뀌고 예시 입출력이 같으면 `examples_hash`는 그대로다.** 이는 의도한 동작이다.
- 같은 예시 입출력이라도 엔진 버전이 다르면 검증 의미가 달라지므로, 재현성·무효화 판단에는 `examples_hash` 단독이 아니라 `engine_hash`를 함께 봐야 한다. `input_fingerprint`가 둘을 모두 포함하는 이유다.
- `examples_hash`는 `canonical_json(..., allow_nan=False)` 규칙을 그대로 쓴다. `engine_provenance`는 `examples_hash` 입력이 아니므로 이 규칙의 영향을 받지 않는다. `engine_hash`는 `fingerprint.is_sha256()` 형식 검증으로 막는다.

### 5.2 블로그 `input_hash` (`content/blog/writer.py`)

- 현행 `_compute_input_hash()`는 `example_context` 전체를 정규 JSON으로 해시한다. `engine_provenance`가 결정론적 값만 담으면:
  - 엔진 해시가 바뀌면 `input_hash`가 바뀐다 → 생성 입력이 바뀐 것을 재현성 신호로 잡는다(바람직).
  - 같은 스크립트·같은 입력이면 `elapsed_ms`·시각·경로가 빠져 있으므로 `input_hash`는 재실행해도 같다.
- 코드 변경은 필요 없다. 다만 **기존에 저장된 `input_hash` 값은 소급 변경되지 않는다.** 새 필드가 붙은 뒤 생성분부터 값이 달라진다.
- 운영 경로별 `example_context` 생성 방식이 다르면(예: 수동 주입, `content_pipeline` 위임) provenance 유무가 달라져 `input_hash`도 달라진다. 이는 입력 차이를 그대로 반영한 것이다.

### 5.3 프롬프트(`content/calculator/prompt.py`)

- 현행은 `example_context` 전체를 JSON 문자열로 프롬프트에 넣는다. 그대로 두면 `engine_provenance`가 LLM 프롬프트와 `prompt_hash`에 들어간다.
- **권장:** 두 프롬프트 함수가 `example_context`에서 `verified_examples`와 `facts`만 골라 직렬화한다(허용 키 목록). 그러면:
  - LLM은 계산 예시·사실값만 본다(메타데이터로 프롬프트가 흔들리지 않음).
  - `prompt_hash`는 엔진 해시 변경에 영향받지 않고, `input_hash`만 엔진 변경을 추적한다.
- 이 필터링은 구현 시 별도 승인 항목이다(§8 D-5). 필터링하지 않으면 `prompt_hash`도 엔진 해시 변경에 따라 바뀐다.

## 6. `input_fingerprint` 계약

### 6.1 필드 매핑

`fingerprint.build_input_fingerprint(**fields)`에 정확히 11개 필드를 넘긴다. 키 누락·추가·제외 필드는 `ValueError`다.

| 필드 | 콘텐츠 관찰 단계의 값 | 비고 |
|---|---|---|
| `target_slug` | `str(calc.get("slug", "") or "")` | 관찰 `slug`와 같은 값 |
| `calc_id` | `calc.get("id")`, 없거나 `""`이면 `None` | 관찰 `calc_id`와 같은 규칙 |
| `content_hash` | `FP.content_hash(article_html or "")` | 관찰 `content_hash`와 같은 값 |
| `ssot_status` | 관찰과 같은 `ssot_status` | `SSOT_STATUSES` 중 하나 |
| `ssot_version` | `None` 또는 `content_ssot.version` | **U-2 해결 (2026-12-17).** 권위 출처는 `content_ssot.version`. 값이 없거나 빈 값이면 `None`을 유지한다. `ssot_items_hash`가 내용 변화를 추적한다 |
| `ssot_items_hash` | 관찰과 같은 값 | `FP.ssot_items_hash()` 결과 |
| `examples_hash` | 관찰과 같은 값 | `verified_examples` 기준. 예시 없음은 `None` |
| `engine_basis` | `"deployed"` | 콘텐츠 예시가 실행한 `_site` 스크립트. **진단 전용** |
| `engine_hash` | `engine_provenance["hash"]` | `FP.is_sha256()` 유효값 |
| `gate_version` | `V.GATE_VERSION` | 관찰 메타와 같은 값 |
| `policy_fingerprint` | 관찰 `policy_fingerprint` | 같은 정책 지문 |

- 결과 dict는 `build_input_fingerprint()` 반환값 그대로다. `input_fp_hash`가 필요하면 `fingerprint.input_fp_hash()`로 계산하지만, 관찰 결과의 기존 필드명은 `input_fingerprint`이므로 이번 계약에서는 **dict를 그 필드에 넣고**, 별도 해시 필드를 새로 만들지 않는다(새 필드 추가는 W5 스키마 결정 때).
- `build_input_fingerprint()` 반환 뒤 `validate_fingerprint_hashes()`로 `content_hash`·`policy_fingerprint`(필수), `ssot_items_hash`·`examples_hash`·`engine_hash`(선택)의 SHA-256 형식을 검증한다. `engine_hash`는 정상 경로에서 유효해야 한다.
- `input_fingerprint_reason`은 정상 계산 시 `None`으로 둔다. 실패 시 §4.2의 사유 코드를 남기고 `input_fingerprint=None`을 유지한다.
- 관찰 계산 예외 경로(§11.2)는 현행처럼 최소 필드만 반환하고 지문을 넣지 않는다.

### 6.2 `deployed` 진단 전용 제약 (필수)

현행 계약은 `input_fingerprint`가 `DEFERRED_W5`인 이유를 "콘텐츠 단계에서는 `engine_basis`를 정할 수 없다"로 적고 있다. 이 설계는 그 전제를 바꾼다.

- 콘텐츠 단계에서 정할 수 있는 basis는 **`deployed`뿐**이다. `generated`(`_compute_js(calc)` 출력)나 `built`(Build 직전 `generate_js()` 결과)가 아니다.
- 계약 §3은 `deployed`를 진단 전용으로 정하고 READY·Build 근거로 쓰지 않는다. 따라서 이 `input_fingerprint`는 **콘텐츠 관찰용 진단 지문**이며, READY·Build의 ACCEPTED 근거가 될 수 없다.
- 현재 `verdict.evaluate_engine_basis(basis="deployed", hash)`는 `PASS`를 반환한다(S-13, 패키지 C 미승인). 이 함수나 `input_fingerprint`를 판정 저장·READY·Build 판단에 연결하기 전에 **패키지 C에서 deployed 처리 불일치를 먼저 해소**해야 한다. `engine_basis_allowed(stage, basis)` 기준으로는 READY=`generated`, BUILD=`built`만 허용된다.
- 구현 시 `build_content_observation`은 `evaluate_engine_basis()`를 호출하지 않는다. `engine` 블록은 관찰 메타데이터로만 채운다. `final_verdict`·`gates`·`verdict`·저장 로직은 바꾸지 않는다.
- 이 변경은 계약 §11.1(`input_fingerprint=null`, `input_fingerprint_reason="DEFERRED_W5"`, `engine` 고정값)과 E-07 고정 테스트를 바꾼다. **계약 문서 갱신과 테스트 갱신은 구현 PR에서 함께 승인받는다.** 현재 dirty 상태인 `CQ24-D3_판정_지문_계약.md`는 이 READ_ONLY 작업에서 수정하지 않는다.

### 6.3 왜 `ssot_version=None`인가

- `build_input_fingerprint()`는 값 `None`을 허용하지만 키 누락은 `ValueError`다. U-2 해결 후에도 값이 없거나 빈 값이면 `None`을 넣는다(값 지어내기 금지).
- SSOT 내용이 바뀌면 `ssot_items_hash`가 바뀌어 `input_fingerprint`도 바뀐다. `ssot_version`에 값이 생기면 그때 지문이 추가로 바뀌며 기존 판정은 `STALE`이 된다(계약 §1·§4 원리와 같음).
- `None`을 "버전 확인됨"으로 해석하지 않는다. 값이 없을 때는 `ssot_status`·`ssot_items_hash`가 SSOT 근거다.

### 6.4 예시 없음·수동 컨텍스트 처리

- `example_context`가 없거나 `verified_examples`가 비면 `examples_hash=None`이고, `engine_hash`도 없다. 이때 `input_fingerprint`를 만들지 않는다(사유 `EXAMPLES_MISSING`, 또는 계약 유지 시 `DEFERRED_W5`). 근거 없는 지문을 만들지 않는다.
- `content_pipeline/example_context_builder.py`처럼 `inputs`·`result`를 직접 넘겨 만든 컨텍스트에는 provenance가 없다. 관찰은 `engine.hash=None`, 사유 `PROVENANCE_MISSING`, `input_fingerprint=None`으로 남긴다.
- 관찰 단계에서 현재 `_site/{slug}/script.js`를 읽어 해시를 채우는 대체는 하지 않는다(§2 원칙 1).

## 7. `fingerprint.py` 규칙과의 정합성 점검

| 규칙 | 이 설계 | 정합 |
|---|---|---|
| `build_input_fingerprint()`는 `INPUT_FIELDS` 11개 전부 요구, 키 누락·추가·제외 필드 `ValueError` | §6.1의 11개 필드만 전달. `run_id`·`executed_at`·`observed_at` 등은 넣지 않음 | 예 |
| `engine_basis`는 `generated`/`built`/`deployed`만 허용 | `"deployed"` 사용 | 예(값 형식). 단 진단 전용 제약은 §6.2 |
| `engine_hash`는 `SHA256_OPTIONAL_FIELDS`, `None` 허용, 값이 있으면 64자리 소문자 hex | 정상 경로는 유효 해시, 실패 경로는 `None` + 사유 | 예 |
| `examples_hash`는 list일 때만 계산, `None`/빈 목록 `None` | 현행 그대로. provenance는 list 밖 | 예 |
| `canonical_json(..., allow_nan=False)` | `verified_examples`·`input_fingerprint` 모두 JSON 직렬화 가능한 값만 사용. 해시는 hex 문자열 | 예 |
| `policy_fingerprint`는 `gate_version`·`numscan_version` 필수 | 관찰의 현행 `policy_fingerprint`를 그대로 사용 | 예 |
| `validate_fingerprint_hashes()`는 형식만 검증, `None` 사유 확인은 판정 단계 책임 | 관찰 생성 시 형식 검증. 사유 코드는 관찰 계층이 기록 | 예 |
| 실행 메타데이터·증거 필드는 해시 입력 금지 | `elapsed_ms`·경로·시각·`observed_at`·증거 참조 제외 | 예 |
| `engine_hash(block)`는 `None`이면 `None`, 아니면 SHA-256 | `extract_engine_block()` 결과를 그대로 전달 | 예 |
| 계약 §11 "`input_fingerprint`는 `null`, `DEFERRED_W5`" | **변경 제안.** 계약·테스트 갱신 필요 | 계약 변경 승인 필요 |
| 계약 §3 "`deployed`는 진단 전용" | `engine.basis="deployed"`를 진단용으로만 기록. 판정 근거로 미사용 | 예(단 S-13 해소 전 판정 연결 금지) |
| 계약 §11.4 저장과 분리 | 관찰 반환값에만 추가, DB payload 불변 | 예 |

### 7.1 현재 테스트에 미치는 영향(구현 시)

- `tests/test_content_gate_w3_wiring.py`: E-07 등에서 `engine` 고정값과 `input_fingerprint=None`·`DEFERRED_W5`를 단언한다. 정상 provenance 경로는 새 계약으로 갱신하고, provenance 없는 경로의 `null`+사유 테스트는 유지·추가한다.
- `tests/test_content_gate_fingerprint.py`: 기존 `deployed` 포함 `build_input_fingerprint` 테스트와 충돌 없음.
- `tests/test_example_builder.py`: 현재 `verified_examples`·`facts` 중심 단언. 최상위 `engine_provenance` 추가를 고정하는 테스트와 `examples_hash` 불변·`input_hash` 변화 테스트를 추가 후보로 둔다.
- `tests/content_pipeline_test.py`: 수동 `inputs`/`result` 컨텍스트는 키 집합이 그대로라 영향 없음(대상 아님).

## 8. 구현 전 결정이 필요한 항목

| ID | 결정 | 권장안 |
|---|---|---|
| D-1 | provenance 이름·위치 | `example_context["engine_provenance"]` 최상위, `{schema, basis, hash}`. `verified_examples` 안에는 넣지 않음 |
| D-2 | 블록 없음 시 예시 provider 동작 | `_node_results` fail-closed(`RuntimeError`). 사유 코드 `NO_ENGINE_BLOCK` 유지 |
| D-3 | `input_fingerprint`를 콘텐츠 단계에서 채울지 | 채우되 `engine_basis="deployed"` 진단 전용으로 명시. 패키지 C 전에는 판정·READY·Build에 연결 금지. 더 보수적으로 가려면 패키지 C·W5 승인까지 `null`+`DEFERRED_W5` 유지 |
| D-4 | `ssot_version` | `content_ssot.version` 사용(U-2 해결). 값이 없으면 `None` |
| D-5 | 프롬프트 직렬화 범위 | **구현됨 (2026-12-17):** `verified_examples`·`facts`만 허용 키로 직렬화. `prompt_hash`는 엔진 해시 변경에 영향받지 않고, `input_hash`가 엔진 변경을 추적. 구현: `content/calculator/prompt.py::serialize_example_context_for_prompt`, 블로그 mock 경로 동일 적용 |
| D-6 | 계약 문서·회귀 테스트 갱신 시점 | 구현 PR에서 `CQ24-D3_판정_지문_계약.md` §3·§11과 E-07 테스트를 함께 갱신(현 dirty 파일은 별도 보존) |
| D-7 | 기존 `input_fingerprint_reason="DEFERRED_W5"` 유지 범위 | 예시 없음·provenance 없음 경로에만 사유 코드를 구분해 남김. 정상 경로는 `None` |

## 9. 구현 분할 제안 (미승인)

1. **S6-5a — 실행기 해시 캡처:** `modules/js_node_runner.run_calculator()`가 실행에 쓴 `script_content`에서 `extract_engine_block()`·`engine_hash()`로 해시를 계산해 `meta`에 `engine_hash`·`engine_block_reason`을 넣는다. 실행 결과·DOM 스텁·캐시 금지 원칙은 변경 없음. 테스트: 블록 해시가 `fingerprint.engine_hash(extract_engine_block(...))`와 같음, 블록 없음 시 `None`+사유, 파일 재읽기 없음(TOCTOU 방지) 정적 확인.
2. **S6-5b — 예시 컨텍스트 provenance:** `example_builder._node_results()`가 유효 해시를 요구(또는 사유 전파)하고, `_context()`가 최상위 `engine_provenance`를 붙인다. 테스트: 15개 provider provenance 형식, `examples_hash`가 엔진 해시와 무관, 블로그 `input_hash`는 엔진 해시 변경 시 변화·재실행 시 동일.
3. **S6-5c — 관찰 지문 연결:** `writer.build_content_observation()`이 `engine_provenance`를 검증해 `engine`·`input_fingerprint`를 채운다. provenance 없음·형식 오류는 `null`+사유. `gates`·`verdict`·`_db_payload`·저장 조건 불변. 계약 문서·E-07 테스트 갱신. `result["_content_verdict"]`·API 응답 전달 테스트 유지.
4. **선행/후속:** `deployed` 판정 불일치(S-13)는 패키지 C, 저장 스키마는 W5, READY·Build 연결은 W7에서 별도 승인. 이 설계는 그 연결을 승인하지 않는다.

각 단계는 별도 승인·별도 커밋으로 진행하며, 이 문서는 S6-5a~c 중 어느 것도 승인하지 않는다.

## 10. 변경 없음 확인

- 이 작업은 READ_ONLY 설계 문서 작성이다. 코드·테스트·Registry·DB·Contract·운영 JS·배포 설정을 변경하지 않았다.
- 기존 dirty·untracked 파일(`CQ24-D3_판정_지문_계약.md` 포함)을 수정하지 않았다.
- 2026-12-17 운영 스크립트 블록 추출 가능 여부는 읽기 전용 일회 확인이며, 커밋된 테스트·런타임 검증 증거가 아니다.
