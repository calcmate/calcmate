# T1-A Slice 6 — 콘텐츠 엔진 ↔ 검증된 계산 결과 연결 구조 READ_ONLY 조사 (2026-12-16)

- 범위: T1-A 대상 6번 "콘텐츠 엔진과 검증된 계산 결과 연결 구조"의 READ_ONLY 현황 조사.
- 방법: 소스 정적 읽기만 수행했다. 코드·데이터·Registry·DB·Contract·운영 JS 변경 없음.
- 목적: 현재 연결 지점(생산자·소비자·게이트)과 구조적 공백을 기록하고, 후속 구현 승인 범위를 정하기 위한 근거를 남긴다.

## 1. 연결 구조 요약

```
content/calculator/example_builder.py::build_example_context(calc)
        │  반환: {"verified_examples": [{inputs, result, formula?, _note?}], "facts": [...]} | None
        ▼
호출 지점
  ├─ modules/calculator_wp_publish.py::publish_calculator_post()
  ├─ modules/topic_generation_request.py::build_generation_post()  → calc["example_context"]
  └─ api/services/calculator_service.py
        ├─ generate_calculator_content_body()
        └─ generate_calculator_content_full()
        ▼
content/calculator/writer.py::auto_generate_all(example_context=...)
  ├─ generate_faq(example_context=...)          → prompt.py::get_faq_prompt()
  ├─ generate_article(example_context=...)      → prompt.py::get_article_prompt()
  ├─ auto_review_and_fix(example_context=...)
  ├─ check_g_calc(article, example_context=...) → modules/content_integrity.py
  └─ build_content_observation(..., example_context)
        → modules/content_gate verdict.evaluate_g_calc(examples) / examples_hash
```

- `content/blog/writer.py`는 `post["example_context"]`를 그대로 `generate_article()`에 전달하고, `input_hash` 계산에 포함한다.
- `content/calculator/prompt.py`는 `example_context`를 JSON 문자열로 프롬프트에 넣고, "계산 예시" 섹션은 `verified_examples` 중 하나를 변경 없이 사용하도록 지시한다. 금액은 정수 원 단위·천 단위 쉼표 표기를 지시한다.

## 2. 생산자: `example_builder.py` provider 15개

`PROVIDERS`는 active 계산기 15개와 1:1이다. `build_example_context(calc)`는 미등록 slug에 `None`을 반환한다(암묵적 fallback 없음).

| 계산 방식 | provider | 비고 |
|---|---|---|
| Node 러너(`_node_results` → `js_node_runner.run_calculator`) | `freelancer-tax-3p3`, `four-insurances`, `annual-leave-remaining`, `연말정산_환급액_계산기`, `severance-pay`, `unemployment-benefit`, `real-estate-brokerage-fee`, `육아휴직_급여_계산기`, `자동차_취등록세_계산기`, `military-discharge-date`, `loan-repayment-calculator` (11개) | 운영 JS 결과를 그대로 사용 |
| Python `formula_engine.execute_formula` | `jeonse-vs-monthly`, `weekly-holiday-allowance`, `annual-leave-allowance`, `bmi-calculator` (4개) | `calc["formula"]`를 Python으로 평가 |

- Node 러너 provider는 결과 키를 provider마다 일부만 골라 `result`에 담는다(전체 `computeResult` 반환을 그대로 쓰지 않음).
- `real-estate-brokerage-fee`, `자동차_취등록세_계산기`는 JS 리터럴 요율표를 Python `facts`에 전사한다(유지보수 시 양쪽 동기화 필요).
- `unemployment-benefit`은 예시는 Node 결과, `facts`는 registry `benefit_days_table`에서 만든다. 예시 `result`에는 `benefit_days`가 포함되지만 `output_schema`에는 없다(Slice 5 M1).
- `military-discharge-date`는 `reference_date`를 명시 입력으로 넣고 `_note`로 실제 오늘 날짜와 다를 수 있음을 기록한다.

## 3. 소비자·게이트

| 소비자 | 위치 | 사용 방식 |
|---|---|---|
| 본문 프롬프트 | `content/calculator/prompt.py::get_article_prompt` | `example_context` JSON 전체를 `[검증된 계산 데이터]`로 삽입 |
| FAQ 프롬프트 | `content/calculator/prompt.py::get_faq_prompt` | 같은 `example_context` JSON 삽입 |
| G-CALC 검사 | `modules/content_integrity.py::check_g_calc` (`run_integrity_gates`에서 호출) | `verified_examples[].result` 숫자가 본문에 있는지 검사 |
| 관찰 판정 | `content/calculator/writer.py::build_content_observation` | `evaluate_g_calc(examples)`와 `examples_hash` 기록. `engine.hash`는 `NOT_AVAILABLE_AT_CONTENT_STAGE`, `input_fingerprint`는 `DEFERRED_W5` |
| 블로그 라인 | `content/blog/writer.py` | `post["example_context"]`를 본문 생성과 `input_hash`에 사용 |
| WP 게시 | `modules/calculator_wp_publish.py::publish_calculator_post` | `build_example_context(calc)` 결과를 `auto_generate_all`에 전달 |

## 4. 구조적 공백 (READ_ONLY 확인)

| ID | 내용 | 영향 |
|---|---|---|
| S6-1 | `content_pipeline/example_context_builder.py`·`engine_adapter.py`가 별도 `example_context` 스키마(`calculator`, `inputs`, `calculation_result`, `source`)를 만든다. `engine_adapter.py`는 `tests.test_weekly_holiday_compute`를 import하고 주휴수당만 하드코딩한다 | 스키마 이중화·레거시 경로. `content.calculator` 경로와 연결되지 않음 |
| S6-2 | `annual-leave-allowance`·`bmi-calculator`는 `CODE_BASED_SLUGS`(운영 JS)이지만 `example_builder`는 Python `formula_engine`으로 예시를 만든다. `jeonse-vs-monthly`·`weekly-holiday-allowance`도 formula 기반 | 콘텐츠 예시가 운영 JS와 어긋날 수 있음(CQ-11·CQ-20, ARCH-S1) |
| S6-3 | `_provide_freelancer_tax_3p3` docstring은 "execute_formula로 구한 뒤 Python 뺄셈"이라고 쓰지만 실제 코드는 Node 러너 결과를 사용한다 | 문서와 코드 불일치 |
| S6-4 | `api/services/calculator_service.py::generate_calculator_content_faq`는 `example_context`를 만들지 않고 `generate_faq(cfg, calc)`만 호출한다 | FAQ 단독 생성 경로는 검증 예시를 받지 않음 |
| S6-5 | `build_content_observation`의 `engine.hash`가 `NOT_AVAILABLE_AT_CONTENT_STAGE`이고 `input_fingerprint`가 `DEFERRED_W5`다 | 검증 결과와 운영 JS 버전·입력 지문을 연결하는 계약이 아직 없음 |
| S6-6 | `example_builder` provider가 `result` 키를 일부만 선택하고, 원값/표시 반올림 혼용(M8·M9)이 그대로 콘텐츠로 전달될 수 있다 | 프롬프트의 "정수 원 단위" 지시에 의존. GT·검증과 표시값 혼용 위험 |
| S6-7 | `real-estate-brokerage-fee`·`자동차_취등록세_계산기` 요율표가 JS와 Python `facts`에 이중 존재 | 요율 변경 시 동기화 누락 위험 |

## 5. 후속 구현 후보 (미승인, 제안)

1. **S6-1 정리**: `content_pipeline` 레거시 경로의 사용처를 확인하고, 사용하지 않으면 제거 후보로 기록한다. 사용하면 `content.calculator.example_builder`로 위임한다.
2. **S6-2 정리**: formula 기반 4개 provider를 Node 러너 결과 소비로 전환한다(대표 입력값은 유지, 계산부만 교체). `annual-leave-allowance`·`bmi-calculator`부터 우선 적용.
3. **S6-3 정정**: `_provide_freelancer_tax_3p3` docstring을 실제 동작에 맞춘다.
4. **S6-4 보완**: FAQ 단독 생성 경로에도 `build_example_context(calc)` 결과를 전달한다(실패 시 fail-closed 여부는 별도 결정).
5. **S6-5 설계**: `verified_examples`에 운영 JS 출처(스크립트 해시·입력 지문)를 기록하는 계약을 설계한다. 기존 `examples_hash`·`input_hash`와의 관계를 먼저 정한다.
6. **S6-6·S6-7**: 표시 반올림 규칙을 문서화하고, 요율표 이중화는 Registry 단일 출처화(T1-B) 범위와 함께 검토한다.

## 6. S6-6 표시 반올림 규칙 결정 (2026-12-16)

- **결정:** `example_context.verified_examples[].result`에는 운영 JS `computeResult` 원값을 그대로 담는다. provider는 반올림·버림을 하지 않는다.
- **이유:** `content/calculator/prompt.py`는 금액을 소수점 이하 버리고 정수 원 단위로 쓰라고 지시하고, `modules/content_integrity.py::_pick_check_amounts`는 `int()` 버림으로 검사한다. 반올림 표기(예: `91,666.66666666663`을 반올림한 `91,667원`)는 G-CALC 실패가 된다. provider에서 소수 2자리로 반올림하면 경계값(예: `x.999`)에서 `int()` 결과가 원값과 달라질 수 있고, CQ-12 계약(GT는 표시 반올림 전 값으로 비교)과 S6-5 입력 지문 추적도 깨진다.
- **표시 규칙:** 금액(원) 필드는 본문·FAQ에서 소수점 이하를 버리고 정수 원 단위 + 천 단위 쉼표로 쓴다(예: `708,333원`, `91,666원`). JS가 이미 정수로 반환하는 값(`brokerage_fee`, `withholding_tax`)과 JS가 자체 반올림한 값(`bmi`, 소수 2자리)은 그대로 소비하고 다시 반올림하거나 되돌리지 않는다. 일수·나이·비율·점수 같은 비금액 값은 버리지 않는다.
- **검증 테스트(`tests/test_example_builder.py`):** jeonse-vs-monthly 원값 유지, 표시 버림과 `check_g_calc` 일치(반올림 표기 실패 포함), 전체 provider 1만원 이상 숫자의 버림 표기 가드, 이미 반올림된 출력 보존.

## 7. 변경 없음 확인

- 이 조사는 READ_ONLY다. 코드·테스트·Registry·DB·Contract·운영 JS·배포 설정을 변경하지 않았다.
- 구현은 별도 승인 범위 내에서만 진행한다.
