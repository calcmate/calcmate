# T1-A Slice 6 — D-5 프롬프트 직렬화 범위 필터링 READ_ONLY 설계 (2026-12-17)

- 상태: **구현됨 (2026-12-17).** D-5 구현 완료: `content/calculator/prompt.py::serialize_example_context_for_prompt`, 블로그 mock 경로 동일 적용, 영향 테스트 갱신. 이 문서는 설계 근거로 보존한다.
- 범위: `content/calculator/prompt.py`의 `get_faq_prompt`·`get_article_prompt`가 `example_context` 전체를 `json.dumps`로 직렬화하는 현행을, 허용 키 목록(`verified_examples`, `facts`)으로 필터링하는 계약. `prompt_hash`와 블로그 `input_hash`의 역할 분리.
- 선행 문서: `CALCMATE-T1A-SLICE6-S6-5-ENGINE-INPUT-FINGERPRINT-CONTRACT-READONLY-01.md`(§5.3 D-5), `docs/calculator_factory/CQ24-D3_판정_지문_계약.md`.
- 이 문서는 구현을 승인하지 않는다. 구현은 별도 승인 후 별도 PR로 진행한다.

## 1. 현행 확인 사실

| 항목 | 현행 | 근거 |
|---|---|---|
| FAQ 프롬프트 직렬화 | `example_str = json.dumps(example_context, ensure_ascii=False)` (전체 dict) | `content/calculator/prompt.py::get_faq_prompt` |
| 본문 프롬프트 직렬화 | 동일 (`json.dumps(example_context, ...)`) | `content/calculator/prompt.py::get_article_prompt` |
| 블로그 mock 직렬화 | `example_str = json.dumps(post.get("example_context", {}), ...)` | `content/blog/writer.py::_mock_generate_intent` |
| 블로그 `input_hash` | `example_context` **전체**를 정규 JSON으로 해시 | `content/blog/writer.py::_compute_input_hash` |
| example_context 구조 | `{verified_examples, facts, engine_provenance{schema,basis,hash,reason?}}` | `content/calculator/example_builder.py::_context` |
| S6-5 D-5 결정 | `verified_examples`·`facts`만 허용 키로 직렬화. `prompt_hash`와 `input_hash` 역할 분리 | S6-5 §8 |

## 2. 문제

1. LLM 프롬프트에 `engine_provenance`(해시·schema·basis)가 들어가 LLM이 메타데이터를 계산 근거로 오해하거나 프롬프트가 흔들린다.
2. 엔진 해시만 바뀌어도 `prompt_hash`가 바뀐다. 이는 재현성 신호로는 쓸모없고, `input_hash`가 이미 엔진 변경을 추적한다.
3. 두 해시가 같은 원인(엔진 변경)으로 함께 바뀌면 "프롬프트 변경"과 "입력 변경"을 구분할 수 없다.

## 3. 설계 원칙

1. **허용 키 목록(allow-list)만 직렬화한다.** `verified_examples`와 `facts`만. 그 외 키(`engine_provenance` 포함)는 프롬프트에서 제외한다.
2. **`input_hash`는 그대로 유지한다.** 블로그 `input_hash`는 `example_context` 전체를 계속 해시한다. 엔진 변경 추적은 `input_hash`의 역할이다.
3. **`prompt_hash`는 필터링 후 프롬프트만 반영한다.** 엔진 해시 변경에 영향받지 않는다.
4. **값을 만들지 못하면 기존 placeholder를 쓴다.** `example_context`가 `None`이거나 허용 키가 모두 없으면 `"제공된 계산 데이터 없음"`.
5. **결정론적 직렬화.** 허용 키만 뽑은 dict를 `json.dumps(..., ensure_ascii=False)`로 직렬화. 키 순서는 `verified_examples` → `facts`.

## 4. 직렬화 계약

### 4.1 허용 키

| 키 | 의미 | 직렬화 |
|---|---|---|
| `verified_examples` | LLM이 그대로 사용할 계산 예시 목록 | 포함 (없으면 `[]`로 대체하지 않고 키 자체를 생략? 아래 규칙) |
| `facts` | production SSOT 상수·규칙 | 포함 |

기타 키(`engine_provenance`, `_note`, 등)는 **프롬프트에서 제외**한다. `input_hash`에는 그대로 포함한다.

### 4.2 필터링 규칙 (제안)

```
def _prompt_example_str(example_context):
    if not isinstance(example_context, dict):
        return "제공된 계산 데이터 없음"
    filtered = {}
    if "verified_examples" in example_context:
        filtered["verified_examples"] = example_context["verified_examples"]
    if "facts" in example_context:
        filtered["facts"] = example_context["facts"]
    if not filtered:
        return "제공된 계산 데이터 없음"
    return json.dumps(filtered, ensure_ascii=False)
```

- `verified_examples`가 빈 목록이면 `{"verified_examples": [], "facts": [...]}` 형태로 직렬화한다(기존과 동일하게 빈 목록도 직렬화).
- 허용 키가 하나도 없으면 placeholder.
- `None` 입력은 placeholder.

### 4.3 적용 위치

| 파일/함수 | 변경 |
|---|---|
| `content/calculator/prompt.py::get_faq_prompt` | `example_str` 계산을 필터링 함수로 교체 |
| `content/calculator/prompt.py::get_article_prompt` | 동일 |
| `content/blog/writer.py::_mock_generate_intent` | `example_str` 계산을 동일 필터링으로 교체(일관성) |
| `content/blog/writer.py::_compute_input_hash` | **변경 없음** — 전체 `example_context` 유지 |
| `content/calculator/writer.py::build_content_observation` | **변경 없음** — `examples_hash`는 `verified_examples`만 쓰고, `engine` 블록은 별도 필드 |

### 4.4 공통 헬퍼 위치

`content/calculator/prompt.py`에 모듈 수준 헬퍼 `_serialize_example_context_for_prompt(example_context) -> str`를 추가한다. 블로그 writer mock은 import해서 재사용하거나 동일 로직을 복제한다(import 경로가 가벼운지 확인 필요).

## 5. `prompt_hash`·`input_hash` 역할 분리

| 해시 | 입력 | 엔진 해시 변경 시 | 예시 입출력 변경 시 |
|---|---|---|---|
| `prompt_hash` | 실제 LLM에 전달된 (system, user) — 필터링 후 프롬프트 | 변경 없음 | 변경 |
| `input_hash` | slug/name/category/formula/input_schema/output_schema/intent/example_context **전체** | 변경 | 변경 |

- 두 해시가 함께 봐야 완전한 재현성 신호(METADATA-02 경계 유지).
- `prompt_hash`만으로 엔진 변경을 추적하지 않는다.

## 6. 테스트 영향 (구현 PR에서 함께 처리, D-6)

- `tests/test_article_prompt_example_contract.py::test_b_verified_examples_raw_json_preserved`: `_EXAMPLE_CONTEXT`는 허용 키만 가지므로 filtered == full. 영향 없음.
- `tests/test_calculator_faq_example_context.py::test_get_faq_prompt_injects_verified_data_block`: ctx도 허용 키만. 영향 없음.
- `tests/test_calculator_faq_example_context.py::test_real_jeonse_context_values_preserved_through_faq_prompt`: jeonse ctx에 `engine_provenance`가 있다. `json.dumps(ctx)` 전체 일치 단언이 깨진다. **갱신 필요**: `json.dumps(filtered)` 또는 `verified_examples`/`facts`만 포함하는 부분 문자열 단언으로 변경.
- 신규 테스트 후보: engine_provenance가 있는 context를 넣었을 때 프롬프트에 해시 문자열이 **없음**을 단언. engine_provenance가 없는 context에서는 기존과 동일.

## 7. 결정 필요 항목

| ID | 결정 | 권장안 |
|---|---|---|
| D-5 | 프롬프트 직렬화 범위 | `verified_examples`·`facts`만 허용 키로 직렬화 (이 문서) |
| D-5a | `_note` 같은 예시 내부 메타 키 처리 | 예시 항목 내부는 직렬화 대상(verified_examples 전체를 그대로). 항목 단위 필터링은 하지 않음 |
| D-5b | 블로그 mock 경로 일관성 | 동일 필터링 적용 (LLM mock이 metadata를 보지 않게) |

## 8. 구현 분할 (미승인)

1. `prompt.py` 헬퍼 추가 + 두 함수 교체.
2. `blog/writer.py` mock 경로 교체.
3. 테스트 갱신 (jeonse 경로 단언).
4. 신규 회귀 테스트 (engine_provenance 미노출).

각 단계는 별도 승인·별도 커밋. 이 문서는 아무 단계도 승인하지 않는다.

## 9. 변경 없음 확인

- 코드·테스트·Registry·DB·Contract·운영 JS·배포 설정 변경 없음.
- 기존 dirty·untracked 파일을 수정하지 않았다.
