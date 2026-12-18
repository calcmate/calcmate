# W5 콘텐츠 게이트 저장 스키마 제안 (READ_ONLY, 2026-12-17)

- 상태: **구현됨 (2026-12-17).** 마이그레이션 스크립트 `scripts/migrate_content_gate_storage.py` 추가 및 적용. 세 테이블·인덱스·FK 생성(0행). GATE_VERSION 변경 없음. 이 문서는 설계 근거로 보존한다.
- 범위: `content_gate_runs`·`content_reviews`·`skip_policies` 세 테이블의 SQLite 스키마 제안. 증거 무결성 검증은 외부 증거 참조(D1) 범위로 둔다.
- 근거: `docs/calculator_factory/CQ24-D3_판정_지문_계약.md` §1·§5·§6·§7·§11·§12(U-2), `modules/content_gate/*`.
- 구현·마이그레이션 완료(2026-12-17): `scripts/migrate_content_gate_storage.py` 추가 및 적용. 이 문서는 설계 근거로 보존한다.

## 1. 원칙

1. **SQLite 전용, Sheets 제외** (D1).
2. **append-only**. 판정 이력은 수정하지 않는다. 입력 지문이 바뀌면 새 레코드를 추가하고 조회 시 `STALE`로 표시한다(D9).
3. **판정 결과 필드는 계약 §1.1을 따른다.** `executed` 필드는 게이트 결과에 넣지 않는다(실행 여부는 `status`·`reason_code`로 드러남).
4. **증거는 외부 참조만 저장.** 파일 본문·무결성 대조는 W5 이후 범위. `evidence_ref`·`evidence_sha256`만 보관.
5. **SSOT `ssot_version`은 U-2 미결**이므로 컬럼은 nullable로 두고 값은 만들지 않는다.

## 2. 테이블: `content_gate_runs`

관찰 모드·READY·Build 모든 판정 실행 이력. 한 실행 = 한 행.

| 컬럼 | 타입 | NULL | 설명 |
|---|---|---|---|
| `run_id` | TEXT PK | NO | 실행 식별자 (UUID) |
| `slug` | TEXT | NO | 대상 slug (인덱스) |
| `calc_id` | TEXT | YES | 계산기 id (없으면 null) |
| `mode` | TEXT | NO | `observe` / `ready` / `build` (현행 `observe`만) |
| `scope` | TEXT | NO | `legacy` / `new` |
| `observed_at` | TEXT | NO | UTC ISO-8601 `...Z` |
| `gate_version` | TEXT | NO | `content-gate@N` |
| `numscan_version` | TEXT | NO | `numscan@N` |
| `policy_fingerprint` | TEXT | NO | 64 hex |
| `input_fp_hash` | TEXT | YES | 입력 지문 해시 (11필드 정규 JSON SHA-256). 없으면 null |
| `target_slug` | TEXT | NO | 입력 지문 필드 |
| `content_hash` | TEXT | NO | 64 hex |
| `ssot_status` | TEXT | NO | SSOT_STATUSES 중 하나 |
| `ssot_version` | TEXT | YES | U-2 미결 → null |
| `ssot_items_hash` | TEXT | YES | 64 hex 또는 null |
| `examples_hash` | TEXT | YES | 64 hex 또는 null |
| `engine_basis` | TEXT | YES | `generated`/`built`/`deployed` 또는 null |
| `engine_hash` | TEXT | YES | 64 hex 또는 null |
| `gates_json` | TEXT | NO | 게이트 결과 배열 JSON (§1.1 구조) |
| `numscan_json` | TEXT | NO | `{status, unverified, legal_claims}` |
| `review_items_hash` | TEXT | NO | 64 hex |
| `verdict` | TEXT | NO | `ACCEPTED`/`REJECTED`/`PENDING_REVIEW`/`INCOMPLETE` |
| `verdict_reasons_json` | TEXT | NO | 사유 문자열 배열 JSON |
| `review_required` | INTEGER | NO | 0/1 |
| `ssot_evidence_json` | TEXT | YES | 근거 풀 JSON (관찰 전용) |
| `error` | TEXT | YES | 오류 경로 메시지 |
| `created_at` | TEXT | NO | 행 생성 시각 |

인덱스: `(slug, observed_at)`, `(slug, input_fp_hash)`, `(verdict)`.

## 3. 테이블: `content_reviews`

사람 승인 레코드. `run_id`에 결속.

| 컬럼 | 타입 | NULL | 설명 |
|---|---|---|---|
| `review_id` | TEXT PK | NO | UUID |
| `run_id` | TEXT FK→content_gate_runs.run_id | YES | 결속 실행 (관찰 모드에서는 null 가능) |
| `slug` | TEXT | NO | 대상 slug |
| `bound_input_fp_hash` | TEXT | NO | 64 hex |
| `bound_review_items_hash` | TEXT | NO | 64 hex |
| `bound_gate_results` | TEXT | YES | run_id 참조 JSON (참조용) |
| `decision` | TEXT | NO | `APPROVE`/`REJECT`/... |
| `reviewer` | TEXT | NO | 검토자 |
| `reviewed_at` | TEXT | NO | ISO-8601 |
| `evidence_ref` | TEXT | YES | 외부 증거 위치 |
| `evidence_sha256` | TEXT | YES | 64 hex (형식만, 내용 대조는 W5 이후) |
| `created_at` | TEXT | NO | 행 생성 시각 |

인덱스: `(slug, bound_input_fp_hash)`, `(reviewer)`.

## 4. 테이블: `skip_policies`

G-LEGAL-CURRENT SKIPPED 정책 레지스트리.

| 컬럼 | 타입 | NULL | 설명 |
|---|---|---|---|
| `policy_ref` | TEXT PK | NO | 정책 식별자 |
| `gate_id` | TEXT | NO | `G-LEGAL-CURRENT` |
| `scope_json` | TEXT | NO | 적용 slug 목록 JSON |
| `reason` | TEXT | NO | 사유 |
| `approved_by` | TEXT | NO | 승인자 |
| `approved_at` | TEXT | NO | ISO-8601 |
| `valid_until` | TEXT | YES | ISO-8601 (있으면 now ≤ valid_until) |
| `review_condition` | TEXT | YES | 재검토 조건 |
| `revoked` | INTEGER | NO | 0/1 |
| `counts_as_satisfied` | INTEGER | NO | 0/1 |
| `created_at` | TEXT | NO | 행 생성 시각 |
| `updated_at` | TEXT | NO | 행 수정 시각 |

인덱스: `(gate_id)`, `(revoked)`.

## 5. 저장·조회 규칙

1. **STALE**: 조회 시 `record_fp_hash != current_fp_hash`이면 `STALE`. 레코드는 수정하지 않는다.
2. **승인 유효성**: `review_valid()` 조건(§6 계약) — APPROVE + reviewer/reviewed_at + evidence_present + bound 해시 일치.
3. **증거 무결성**: `evidence_sha256` 형식만 검증. 내용 대조는 W5 이후 범위.
4. **Sheets 제외**: 세 테이블 모두 SQLite에만 둔다.
5. **관찰 모드**: 저장 여부·저장 조건·DB payload를 바꾸지 않는다(§11.4). 저장은 별도 승인 후.

## 6. 마이그레이션·승인

- 테이블 생성·인덱스·FK는 별도 마이그레이션 스크립트로 수행한다. 이 문서는 SQL을 제공하지 않는다.
- staged 13개 변경 처리 결정(2026-12-17): 기존 dirty/untracked 파일은 보존(커밋·stash·reset 없음). W5 마이그레이션은 신규 테이블 추가만 수행하며 기존 변경에 영향을 주지 않는다. 구현 완료.
- `GATE_VERSION`·`numscan_version`은 변경하지 않는다(스키마는 판정 로직이 아님).

## 7. 미결 항목

| ID | 항목 | 상태 |
|---|---|---|
| U-2 | `ssot_version` 권위 출처 | 미결 — 컬럼 nullable 유지 |
| U-1 | `scope` 정책 지문 포함 여부 | 미결 — 컬럼만 보관 |
| 증거 무결성 대조 | 파일 대조 | W5 이후 범위 |
| READY·Build 연결 | W7 별도 승인 | 미승인 |

## 8. 구현 결과 (2026-12-17)

- DB: `content_gate_runs`·`content_reviews`·`skip_policies` 3테이블 + 인덱스 7개 + FK 1개 생성(0행). `data/blog_auto.db`에 적용됨.
- 코드: `scripts/migrate_content_gate_storage.py` 신규(마이그레이션). 판정 로직·`GATE_VERSION` 변경 없음.
- 기존 dirty·untracked 파일은 보존하였다(커밋·stash·reset 없음).
