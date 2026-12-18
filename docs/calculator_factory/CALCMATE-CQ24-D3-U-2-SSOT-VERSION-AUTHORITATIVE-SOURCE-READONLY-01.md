# U-2 `ssot_version` 권위 출처 READ_ONLY 분석 (2026-12-17)

- 상태: **READ_ONLY 분석. 미승인.** 코드·테스트·Contract·Registry·DB·YAML 값을 변경하지 않는다.
- 범위: 입력 지문 필드 `ssot_version`(계약 §1)의 권위 있는 출처를 정의한다. 구현·마이그레이션·커밋은 별도 승인 후 진행한다.
- 선행 문서: `docs/calculator_factory/CQ24-D3_판정_지문_계약.md` §1·§4·§9·§12(U-2), `CALCMATE-T1A-SLICE6-S6-5-ENGINE-INPUT-FINGERPRINT-CONTRACT-READONLY-01.md` §6.3(D-4), `CALCMATE-W5-CONTENT-GATE-STORAGE-SCHEMA-PROPOSAL-READONLY-01.md` §1·§7.
- 이 문서는 구현을 승인하지 않는다.

## 1. 현재 상태

- `modules/content_gate/fingerprint.py::INPUT_FIELDS`는 `ssot_version`을 11개 필수 필드 중 하나로 요구한다. 값은 `None`을 허용하지만 키 누락은 `ValueError`다.
- 현행 모든 경로에서 `ssot_version=None`으로 전달된다 (`content/calculator/writer.py::build_content_observation`, `ssot_version=None`).
- `content_gate_runs.ssot_version` 컬럼은 nullable이며 0행이다 (W5 마이그레이션).
- U-2는 계약 §12에서 "권위 있는 출처가 정의되지 않았다. SSOT 내용 변화는 `ssot_items_hash`가 추적"으로 미결 상태다.

## 2. 후보 출처 조사 (읽기 전용)

`docs/legal_basis.master.yaml` (8개 slug, 6개에 `content_ssot` 블록)에서 관찰한 필드:

| 후보 | 위치 | 현재 값 예 | 특성 |
|---|---|---|---|
| A. 최상위 `schema_version` | YAML 루트 | `2` | 레지스트리 스키마 버전. 모든 slug 공통. content_ssot 변경과 무관하게 바뀌지 않는다 |
| B. `content_ssot.effective_year` | content_ssot 블록 | `2026` | 값 적용 연도. 항목별로도 존재. 연 1회 수준의 粗粒度 |
| C. `content_ssot.source.verified_at` | content_ssot.source | `"2026-08-17"` (5/6 블록) | 사람 검증 일자. 재검증 시 바뀔 수 있음 |
| D. slug 최상위 `last_verified` | slug 블록 | `"2026-07-05"` | slug 전체 검증 일자. content_ssot와 무관하게 바뀔 수 있음 |
| E. `content_ssot` 블록 전체의 정규 JSON 해시 | 파생 | (없음) | 결정론적. 메타데이터까지 포괄. 그러나 `ssot_items_hash`(items만)와 부분 중복 |
| F. 신규 명시 필드 `content_ssot.version` | (미존재) | (없음) | 0/6 블록에 존재. RMS 승격 워크플로로 관리 가능 |
| G. Git 커밋 해시 of master.yaml | 외부 | (환경 의존) | 재현성 없음. 테스트·다른 머신에서 불안정 |

`modules/law_ssot.py`는 현재 `get_slug_entry`·`get_slug_ssot`·`content_ssot_hash`(items만)만 제공한다. `content_ssot.version`을 읽는 함수는 없다.

## 3. 평가 기준

1. **권위성**: RMS 승격 워크플로(`rms_promote.py`, draft→master)를 통과한 값이어야 한다. 직접 편집 금지 원칙(마스터 파일 헤더)과 일치해야 한다.
2. **결정성**: 같은 파일 내용이면 같은 값. 환경·시각·경로에 의존하지 않는다.
3. **粒度**: content_ssot의 items **또는** 메타데이터(source·effective_year)가 바뀌면 값이 바뀌어야 한다. 반대로 값이 바뀌지 않았는데 STALE이 되는 일은 최소화해야 한다.
4. **중복 회피**: `ssot_items_hash`가 이미 items 정체성을 추적한다. `ssot_version`은 items 외의 메타데이터 변화 또는 사람 검증 세대를 추적하는 역할로 분리하는 것이 좋다.
5. **STALE 영향**: 값이 바뀌면 기존 판정이 STALE이 되고 사람 승인이 무효가 된다(계약 §4). 따라서 불필요한 변경 빈도를 낮춰야 한다.

## 4. 후보 평가

- A (`schema_version`): content_ssot와 무관. **부적합** (粒度 0).
- B (`effective_year`): items 내부 `effective_year`와 중복. 메타데이터(source) 변경을 놓침. **부분 적합**.
- C (`verified_at`): 사람 검증 일자. 그러나 재검증만으로 값이 바뀌어 불필요한 STALE이 생길 수 있고, 같은 날 여러 변경이 충돌한다. **부분 적합**.
- D (`last_verified`): slug 전체 검증 일자. content_ssot와 무관한 변경에 반응. **부적합**.
- E (블록 해시): 결정론적이고 포괄적이지만, items 변경 시 `ssot_items_hash`와 동시에 바뀌어 중복 트리거가 된다. 메타데이터 변경만으로도 바뀌어 STALE을 유발할 수 있어粒度가 과도하다. **부분 적합 (진단용으로는 유용)**.
- F (명시 `version`): 권위성 최고(RMS 관리),粒度를 사람이 제어, 중복 없음. 단, YAML 마이그레이션(6개 블록)과 RMS 워크플로 갱신이 필요하다. **권장**.
- G (Git 해시): 결정성 없음. **부적합**.

## 5. 권장안

**권위 출처: `docs/legal_basis.master.yaml`의 slug별 `content_ssot.version` 필드 (신규).**

- 읽기 경로: `modules.law_ssot.get_slug_ssot(slug).get("version")` (또는 `get_ssot_version(slug)` 신규 헬퍼).
- 값 형식: 사람이 읽을 수 있는 문자열. RMS 승격 시마다 증가(예: `"2026-08-17"` 검증 세대 또는 `"1"`, `"2"` 정수 세대). 형식은 구현 시 확정한다.
- RMS 워크플로(`rms_promote.py`)가 content_ssot의 items **또는** 메타데이터(source·effective_year)가 바뀔 때 `version`을 함께 올린다. 올리지 않으면 승격이 거부되도록 워크플로 검증을 추가한다.
- `version`이 없거나 빈 값이면 `ssot_version=None`을 유지한다(값을 지어내지 않음, 계약 §6.3 원칙).

**중간 단계(마이그레이션 전) 동작**: 모든 slug가 `None`을 반환하므로 현행과 동일하다. STALE 트리거는 `ssot_items_hash`만으로 동작한다. 이는 "값을 만들 수 없으면 null + 사유" 원칙(§2 원칙 2, S6-5)과 일치한다.

## 6. 구현 분할 제안 (미승인)

1. **U-2a — law_ssot 헬퍼**: `get_ssot_version(slug) -> str | None` 추가. `content_ssot.get("version")`을 읽어 비어 있지 않은 문자열만 반환, 아니면 `None`. 테스트: 존재/부재/빈 값/비문자열 처리.
2. **U-2b — YAML 마이그레이션**: 6개 content_ssot 블록에 `version` 필드 추가(초기값은 `source.verified_at` 또는 `"1"`). 직접 편집 금지 원칙에 따라 RMS promote 경로 또는 별도 승인된 일괄 스크립트로 수행.
3. **U-2c — RMS 워크플로 갱신**: content_ssot 변경 시 `version` 증가를 필수로 검증.
4. **U-2d — writer 연결**: `build_content_observation`이 `ssot_version=law_ssot.get_ssot_version(slug)`로 전달. `input_fingerprint` 계산 시 `ssot_version` 필드에 사용. gates·verdict·_db_payload·저장 조건 불변.
5. **U-2e — 계약·테스트 갱신**: 계약 §12 U-2를 "해결됨"으로 갱신, `ssot_version` null 허용 테스트와 값 전달 테스트 추가.

각 단계는 별도 승인·별도 커밋으로 진행한다. 이 문서는 어느 단계도 승인하지 않는다.

## 7. 변경 없음 확인

- 코드·테스트·Registry·DB·Contract·YAML 값을 변경하지 않았다.
- `GATE_VERSION`·`numscan_version`은 변경하지 않는다.
- 기존 dirty·untracked 파일을 보존하였다.
- 이 분석은 READ_ONLY이며, U-2 구현은 별도 승인 후 진행한다.
EOF