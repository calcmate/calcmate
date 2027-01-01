# 표시 정의 (AP-8.7)

계산기 페이지에 무엇을 어떤 순서로 보여 줄지 적는 파일이다. 구조는 [AP-8.4 설계](../calculator_factory/AP-8.4_공통_페이지_구조_설계.md)를 따른다.

- `docs/page_display/<slug>.yaml`이 **있으면** 새 구조(`calculator_v3.html`)로 만든다.
- **없으면** 지금 화면을 그대로 만든다. 결과는 한 글자도 달라지지 않는다.
- 파일을 넣거나 고친 뒤 재빌드해야 페이지가 바뀐다. 시험용 예시는 `tests/fixtures/page_display/`에 있다.

## 원칙

- **계산식을 적지 않는다.** 금액과 요율은 `{이름}`으로 엔진 값을 가져온다. 결과 문구에 `4.75%`나 `6,590,000원`처럼 숫자를 직접 적으면 빌드가 막힌다. "계산 기준" 표의 값은 Registry 경로로 가져온다.
- **빠진 것이 있으면 만들지 않는다.** 입력칸 설명, 결론, 전제, 주의 문구, 공식 링크가 없거나 계산 결과 중 화면에 안 나오는 값이 있으면 `PageDisplayError`로 멈춘다.
- **FAQ는 한 곳에만 둔다.** 본문에 FAQ 제목이 있으면 막는다.

## 항목

| 항목 | 내용 |
|---|---|
| `version` | 공통 틀 버전. 지금은 `3` |
| `intro` | 무엇을 계산하는지 한 문장 |
| `basis` | 적용 기준. `from`, `until`(날짜)이나 `text` |
| `inputs.<이름>` | `help`(필수), `example`(예시 불러오기), `default`(빈칸이면 쓰는 값), `empty_text`(비웠을 때 보일 말), `advanced`(상세 조건으로 접기), `decimal`(소수 자판) |
| `result.headline` | 결론. 아래 표의 `kind`에 따라 적는다. 자격이 필요하면 `conditional: true` |
| `result.breakdown` | 내역 `items`(`value`, `label`, `format`). 더해서 결론이 되면 `sum: true` |
| `result.status` | 조건에 맞을 때만 보이는 표시. 예: 상한 적용 |
| `result.steps` | 계산 과정. `label`, `text`, 필요하면 `when`. `engine`이라고 적으면 엔진의 `_detail`을 쓴다 |
| `result.unavailable` | 조건에 맞으면 금액 대신 이유를 보여 준다 |
| `result.premises`, `caution` | 항상 보이는 전제와 짧은 주의 문구 |
| `result.decimals` | 값별 소수 자릿수(기본 0). 화면의 숫자끼리 계산이 맞게 정한다 |
| `compare` | `title`, `note`, `cases`. `set`은 그 값으로, `add`는 지금 값에 더해 같은 엔진을 다시 실행한다 |
| `next` | 다음에 할 일. `text`, 필요하면 `url`과 `link` |
| `criteria` | `items`(`label`과 `registry` 또는 `text`), `links`(공식 링크, 필수), `changes`(올해 바뀐 점. 공포된 값만) |
| `related` | 관련 계산기 `slug`와 추천 이유 `reason` |

| `kind` | 쓰는 곳 | 필요한 것 |
|---|---|---|
| `amount` | 금액 | `label`, `period`(1회, 1일, 1개월, 총액 등) |
| `limit` | 법정 최대 금액. "최대"가 붙는다 | `label`, `period` |
| `plain` | 날수, 지수 | `label` |
| `direction` | 돌려받을 세금과 더 낼 세금. 음수를 쓰지 않는다 | `positive`, `negative`, `zero` |
| `compare` | 어느 쪽이 유리한지 문장으로 | `label`, `positive`, `negative`, `zero` |

- 문구의 `{이름}`은 단위까지 붙는다. `{이름|won}`, `{이름|percent}`, `{이름|number}`, `{이름|abs}`로 바꿀 수 있다. `percent`는 0.0475를 4.75%로 보여 준다.
- 밑줄로 시작하는 이름(`{_np_rate}`)은 엔진이 화면용으로 주는 값이다.
- 조건은 `{field: 이름, lt: 6}`처럼 적는다. `eq ne lt lte gt gte` 중 하나를 쓰고, 목록으로 적으면 모두 맞아야 한다.
- 본문에 `<!-- page:criteria -->`를 넣으면 그 자리에 "계산 기준"이 들어간다. 없으면 본문 뒤에 붙는다.

## 확인

`modules/page_display.py`의 `engine_problems()`가 예시 입력으로 엔진을 실행해 확인한다. 예시가 정상 결과를 내는지, 내역의 합이 결론과 같은지, 문구에 쓴 값이 있는지, 비교 결과가 달라지는지를 본다. 빌드와 CI가 [페이지 품질 검사](../page_quality/README.md)에서 자동으로 부른다(AP-8.3).

형식 검사와 이 확인은 문구의 뜻을 판단하지 않는다. "법령 내용이 맞는가", "`text`로 적은 적용 기준이 지났는가"는 사람이 본다.

## 새 구조에서 빠지는 것

결과에 따라 바뀌던 링크(`docs/cta_rules.yaml`)와 조건부 FAQ, 본문 중간과 아래쪽의 광고성 버튼, 모든 결과에 붙던 "법정 절사 미적용" 안내는 새 구조에 나오지 않는다. 필요한 내용은 `next`, `status`, `caution`에 적는다. 엔진이 주는 안내(`notices`)는 "함께 확인할 내용"에 접혀 들어가므로, 결과를 바꾸는 중요한 안내는 `status`에도 적는다.
