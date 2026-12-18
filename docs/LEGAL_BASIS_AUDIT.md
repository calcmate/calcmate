# LEGAL_BASIS_AUDIT.md — 법령 변경 이력 (RMS G-7)

법령/요율 변경 승인 이력. `rms_promote.py` 가 자동 기록합니다.
직접 편집하지 마세요.

| 날짜 | slug | 액션 | 출처 | 영향 계산기 | 상세 |
|------|------|------|------|------------|------|
| 2026-07-23 | ALL (7종) | PROMOTED (초기 마이그레이션) | legal_basis.draft.yaml (3차 검토 완료) | all | G-1 Phase G: draft.yaml → master.yaml 최초 마이그레이션 |
| 2026-12-17 | ALL (6종) | U-2b (content_ssot.version 마이그레이션) | 수동 승인 (U-2b) | weekly-holiday-allowance, severance-pay, unemployment-benefit, four-insurances, 연말정산_환급액_계산기, 육아휴직_급여_계산기 | 6개 content_ssot에 version 추가(5개=verified_at, 1개="1"). 백업: docs/legal_basis.backup/legal_basis.master.pre-u2b.yaml sha256=c4bcebde46cd3ee9a4d2987976782a8e10ac9c058598547e1ed302d651ca106a |
