# CQ-10 독립 Ground Truth 검증 (GT6/GT7/GT8)

## 산출물
- `modules/factory/ground_truth/independent_loan.py` — mortgagemath 미사용 순수 Decimal 계산 경로 (ADAPT 5).
- `scripts/cq10_independent_gt_verify.py` — 독립 경로 × Reference Engine × Production JS 비교 스크립트.
- `mortgagemath_adapter.py` — `evidence_used` 기록 (GroundTruthGate 통과 시 evidence_id 기록, ADAPT 4).

## 검증 결과

| 케이스 | 독립 vs Reference | GT expected 오차 | 판정 |
|---|---|---|---|
| GT6 1조 5% 30년 | 일치 | monthly +140 (v1, 이미 v2에서 보정) | v2 GT6 PASS |
| GT7 1억 1000% 30년 | 일치 | total_payment/interest 100배 과대 (expected 오류) | QUARANTINED 유지 |
| GT8 1억 5% 100년 | 일치 | monthly 2856, total 4.99e11 (expected 오류) | QUARANTINED 유지 |

## 핵심 발견
- 독립 Decimal 경로와 Reference(mortgagemath) 경로가 GT6/GT7/GT8 모두 일치 → mortgagemath 결과 신뢰.
- GT7: monthly는 expected와 일치(83,333,333), total_payment/interest expected가 100배 과대. Production JS는 미반올림 monthly × n 사용 → Reference(반올림 monthly × n)와 TP-B 의미 차이.
- GT8: expected 값 자체 오류 (monthly 416,667 vs 실제 419,523).
- Production JS는 극단 입력(1조/100년)에서도 동작하나, 미반올림 정밀도 차이로 Reference와 소폭 다름.

## 처분
- GT6: v2.0.0에서 이미 보정 완료 (tolerance 1원).
- GT7/GT8: expected 값 정정 전까지 QUARANTINED 유지. 정정 시 새 GT 버전(v1.1.0 또는 v2.x)으로 발행 (DEC-CQ13-10: v1.0.0 불변).
- ADAPT 4 (evidence_used): 구현 완료. ADAPT 5 (독립 GT 분리): 구현 완료.

## 후속
- GT7/GT8 expected 값 정정 + v2.1.0 발행 — **승인 완료 (2026-12-17)**. status RELEASED.
- Production JS TP-B 정합성 재검토 — **완료 (2026-12-17)**: Production JS는 내부적으로 TP-B(미반올림 월상환액 × n)를 사용하고, 표시 단계에서 원 단위 반올림한다. 계약(CQ-12)의 GT 비교 기준은 TP-B(반올림 월상환액 × n)이다. 8건 GT에서 표시값은 TP-B 기대값과 1원 이내로 일치하고, 내부 residual 최대 0.496. 공개 출력(표시값) 변경 없이 현행 유지. 내부 계산을 TP-B로 바꾸는 변경은 공개 출력에 영향이 있어 별도 승인 필요.
"""