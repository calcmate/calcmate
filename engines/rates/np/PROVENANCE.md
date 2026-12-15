# engines/rates/np — 출처 기록 (PROVENANCE)

국민연금(E2-NP) 요율 엔진을 별도 저장소 `law-rate-engine`에서 v12로 이관한 기록이다 (D177, 2026-12-16).

## 출처
- 원본 저장소: 로컬 `law-rate-engine` (원격 없음)
- 원본 커밋: `648a19cf5b60e48a4dc38bb2ae3ccf56c16f07f8` (브랜치 `e2-np-manual-gazette-record`)
- 이관 범위: E2-NP 파일만 (코드 5개, 테스트 4개, 관보·법령 대조 기록 5개). E2 코어(`src/e2/`)는 이관하지 않음 (설계 미채택·구현 미승인 상태).
- 원본 전체 보관본: 로컬 압축 파일(`.git`·미커밋 변경·미추적 파일 포함, 527개 파일). 공개 저장소에는 넣지 않음.

## 변경 내용 (동작 변경 없음)
- import 경로: `src.e2_np_*` → `engines.rates.np.e2_np_*`
- 기록 파일 경로 상수: `docs/project-records/E2/results/` → `engines/rates/np/records/` (경로 검증 규칙 포함)
- 테스트의 모듈 경로: `src/` → `engines/rates/np/`
- 기록 파일 5개는 바이트 그대로 복사 (sha256 동일). `.gitattributes`로 LF 고정.

## 파일별 해시 (sha256 앞 16자리)
| 원본 | 이관 위치 | 원본 해시 | 이관본 해시 | 상태 |
|---|---|---|---|---|
| `docs/project-records/E2/results/CALCMATE-E2-NP-2026-GAZETTE-TEXTLAYER-VS-API-270511-RECORD-01.md` | `engines/rates/np/records/CALCMATE-E2-NP-2026-GAZETTE-TEXTLAYER-VS-API-270511-RECORD-01.md` | `2d1bc57d3ce3d18c` | `2d1bc57d3ce3d18c` | 동일 |
| `docs/project-records/E2/results/CALCMATE-E2-NP-2027-2032-ARTICLE4-ITEM-EXTRACTION-RECORD-01.md` | `engines/rates/np/records/CALCMATE-E2-NP-2027-2032-ARTICLE4-ITEM-EXTRACTION-RECORD-01.md` | `37099fdf2ce1cc4c` | `37099fdf2ce1cc4c` | 동일 |
| `docs/project-records/E2/results/CALCMATE-E2-NP-EMPLOYER-SHARE-AND-TOTAL-SCOPE-RECORD-01.md` | `engines/rates/np/records/CALCMATE-E2-NP-EMPLOYER-SHARE-AND-TOTAL-SCOPE-RECORD-01.md` | `7c65d2c102d36e2a` | `7c65d2c102d36e2a` | 동일 |
| `docs/project-records/E2/results/CALCMATE-E2-NP-INCOME-LIMITS-AND-ROUNDING-RECORD-01.md` | `engines/rates/np/records/CALCMATE-E2-NP-INCOME-LIMITS-AND-ROUNDING-RECORD-01.md` | `7af4d97b2cd3a3db` | `7af4d97b2cd3a3db` | 동일 |
| `docs/project-records/E2/results/CALCMATE-E2-NP-ROUNDING-CALCULATOR-CHECK-RECORD-01.md` | `engines/rates/np/records/CALCMATE-E2-NP-ROUNDING-CALCULATOR-CHECK-RECORD-01.md` | `578c803a8e59470d` | `578c803a8e59470d` | 동일 |
| `src/e2_np_contribution_calc.py` | `engines/rates/np/e2_np_contribution_calc.py` | `702f77a4d7632fb6` | `3a0a8995e2f0e94d` | 경로 수정 |
| `src/e2_np_manual_gazette_record.py` | `engines/rates/np/e2_np_manual_gazette_record.py` | `51ac609f85489b13` | `6510f6fe6349d4bc` | 경로 수정 |
| `src/e2_np_rate_lookup.py` | `engines/rates/np/e2_np_rate_lookup.py` | `f75b9fdd07dc0672` | `f75b9fdd07dc0672` | 동일 |
| `src/e2_np_snapshot.py` | `engines/rates/np/e2_np_snapshot.py` | `b59e1e745651add1` | `b59e1e745651add1` | 동일 |
| `src/e2_np_snapshot_export.py` | `engines/rates/np/e2_np_snapshot_export.py` | `d2e4739d400fff62` | `e6fb2a2f537b1be5` | 경로 수정 |
| `tests/test_e2_np_contribution_calc.py` | `tests/test_e2_np_contribution_calc.py` | `8d3d30c0460d7a7c` | `261a7a39ca47373c` | 경로 수정 |
| `tests/test_e2_np_manual_gazette_record.py` | `tests/test_e2_np_manual_gazette_record.py` | `8cc960d2197de744` | `3438c4aefc60436d` | 경로 수정 |
| `tests/test_e2_np_rate_lookup.py` | `tests/test_e2_np_rate_lookup.py` | `6bcb8d2eaa4524b7` | `9c9e0e252352820a` | 경로 수정 |
| `tests/test_e2_np_snapshot.py` | `tests/test_e2_np_snapshot.py` | `9c4175b000c0f8e4` | `f0b46e60a2d3d0be` | 경로 수정 |

## 검증
- 원본 커밋에서 테스트: 67 passed, 121 subtests passed
- 이관본 테스트(v12 conftest·pytest.ini 적용): 67 passed, 121 subtests passed

## 상태
- 운영 판정: `E2 PASS 아님 / 판정 미실시` (원본 상태 유지)
- v12의 다른 코드와 연결 없음. 계산기·레지스트리·사이트에 영향 없음.
