# 2027-01-01 요율 전환 사전 점검 (드라이런)과 전환 계획

- 작성일: 2026-12-20
- 성격: **READ_ONLY 드라이런 결과 + 전환 계획**. 이 문서 작성 시 요율·레지스트리·`_site`는 변경하지 않았다.
- 관련: `docs/calculator_factory/운영재개_런북.md` §3.1, `docs/calculator_factory/P5_2027_LAW_RATE_READONLY_VERIFICATION_PLAN.md`, D56/D57/D63/D166/D167

---

## 1. 2027-01-01에 바뀌는 계산기 (생성 JS 비교)

방법: `CALCMATE_RATE_AS_OF`를 `2026-12-31`과 `2027-01-01`로 바꿔가며 16개 slug의 `_compute_js` 출력을 비교했다.

| slug | 바뀌는 내용 | 근거 |
|---|---|---|
| four-insurances | 국민연금 근로자 요율 4.75% → **5.0%** (`np_base * 47500` → `* 50000`, 기준 연도 2026 → 2027). 기준 notice·`_formula` 문구 변경. **장기요양 13.14%는 유지**, 2027년 빌드에서만 "13.90% 인상안은 시행령 개정·공포 전" 보류 notice 추가. | `rate_schedule` `effective_from: 2027-01-01` (`np_rate: 0.05`, `reference_year: 2027`). 국민연금법 법률 제20903호 부칙 |
| weekly-holiday-allowance | 최저임금 경고 기준 10,320원(2026) → **10,700원(2027)** | `rate_schedule` `effective_from: 2027-01-01` (`min_wage: 10700`, `min_wage_year: 2027`). 고시 제2026-60호 |
| unemployment-benefit | 2027-01-01 이직일 구간이 빌드에 활성화됨: `PENDING_FROM: "2027-01-01"` → `null`, `PERIODS`에 `{from:"2027-01-01", max:68100, min:68480}` 추가. 하한(68,480) > 상한(68,100)이라 **하한 우선**. 요율·상한(68,100)은 그대로. | `benefit_periods` `separation_from: 2027-01-01` (`min_wage_hourly: 10700` VERIFIED, `daily_max: 68100` `CURRENT_LAW_AS_OF_2026-12-15`) |
| 자동차_취등록세_계산기 | 전기자동차 취득세 감면(`electric`) `active: true` → **false** (감면 종료). 경차·수소차는 유지(2027-12-31까지). | 감면 종료일 2026-12-31, `app_generator`의 `_asof <= "2026-12-31"` |
| freelancer-tax-3p3 | **안내 문구만** 변경 (2027-01-01 이후 지급분 2.2% 인하 예고). 세율 3.3% 계산값은 변경 없음. | `_asof` 분기 |

**바뀌지 않는 것 (HOLD, 확인됨):**
- four-insurances: 건강보험 3.595% 동결, 장기요양 13.14% 유지(13.90%는 `announced_not_applied`), 고용보험 0.9% 유지, 국민연금 기준소득월액 410,000 / 6,590,000원 유지(2027-06까지)
- unemployment-benefit: 2027 상한 68,100원 유지(`daily_max_recheck`에 "2027-01-01 적용 전 시행령 제68조 개정 공포 여부 재확인" 메모)
- 연말정산_환급액_계산기: `tax_year: 2026` 고정 → 2027 빌드에서도 2026 귀속 기준(국민연금 4.75%, 장기요양 13.14%)
- 나머지 11개 slug: 변경 없음

---

## 2. `rate_schedule` 점검 결과

`effective_from: 2027-01-01` 항목이 있는 slug는 **2개**다 (AP-1.4 매핑표와 일치).

| slug | 키 | 값 | 상태 |
|---|---|---|---|
| four-insurances | `insurance_rates.np_rate`, `insurance_rates.reference_year` | 0.05, 2027 | VERIFIED (법률 제20903호) |
| weekly-holiday-allowance | `compute_rules.min_wage`, `compute_rules.min_wage_year` | 10700, 2027 | VERIFIED (고시 제2026-60호) |

참고:
- `unemployment-benefit`는 `rate_schedule`이 아니라 `benefit_periods`(이직일 `separation_from`)로 구간을 나눈다. `2027-01-01` 구간이 이미 등록되어 있다.
- `announced_not_applied`: `four-insurances.insurance_rates.ltc_rate = 0.139` (ANNOUNCED_NOT_APPLIED, 시행령 제4조 미개정). 계산에 쓰지 않는다.
- `hi_premium_recheck`: 2027년도 건강보험 월 보험료 상·하한 고시(2026-12 말 예정, 2026-12-19 기준 미고시) 확인 후 갱신.

---

## 3. xfail·테스트 점검 결과

- **strict xfail 6건** (`tests/test_p1_6_statutory_ground_truth.py`, `KNOWN_DISCREPANCIES["generator"]`): `four-insurances:FI27-01 ~ FI27-06` — D167(장기요양 2027 13.90% 보류) 이유. GT가 13.90% 기대값이므로 시행령 공포·적용 승인 전까지 유지한다. 적용 승인 시 목록에서 삭제해야 한다(XPASS로 실패해 갱신을 강제).
- `tests/test_d57_rate_schedule.py` + `test_p1_6` + `test_cq17_registry_contract`:
  - 기본(기준일 2026-12-20): **189 passed, 6 xfailed**
  - `CALCMATE_RATE_AS_OF=2027-01-01` 강제: **189 passed, 6 xfailed** (같음)
- 넓은 점검(16개 테스트 파일, `CALCMATE_RATE_AS_OF=2027-01-01` 강제): 418 passed, 9 failed.
  - 4건(`test_step28_193_car_tax_compute.py` 전기차 감면): 파일이 `os.environ.setdefault("CALCMATE_RATE_AS_OF", "2026-12-18")`로 고정하는데 외부 env가 우선해 2027로 실행된 결과. **env 없이 실행하면 38 passed** — 전환으로 인한 실패가 아니다.
  - 5건(HTML 문구: annual-leave-allowance, four-insurances, severance-pay, unemployment-benefit, yearend): env 없이도 실패하는 **기존 실패**(이 브랜치의 `_site` HTML과 테스트 기대 불일치). 이번 전환과 무관하다.
- 배포본 `data/workspace/_site`는 2026-12-14 빌드라 2026 값(국민연금 `47500`, 주휴 `10320`, `PENDING_FROM = "2027-01-01"`, 전기차 감면 active)을 담고 있다. script.js에 빌드일 요율이 고정되므로 **재빌드 전까지 실사이트는 2026 값**이다.
- `pre_build_qa` 8단계(직전 스냅샷 대비 상수 변경 감지): 전환 후 재빌드에서 위 4개 계산기의 상수가 바뀌므로 FAIL이 아니라 "의도한 변경인지 확인 필요" 경고성 결과가 나온다. 의도된 변경으로 확인한다.

---

## 4. 전환 계획 (실행은 모두 별도 승인 후)

### T-0. 2027-01-01 전 재확인 (READ_ONLY, 변경 없음)
1. 2027년도 건강보험 월 보험료 상·하한 고시 공표 여부 (`hi_premium_recheck`)
2. 노인장기요양보험법 시행령 제4조 13.90% 개정 공포 여부 (공포 시에만 `rate_schedule` 반영 + xfail 제거 + GT 갱신을 별도 DATA 승인으로)
3. 고용보험법 개정(근로자 1.0%) 공포 여부
4. 고용보험법 시행령 제68조(구직급여 상한) 개정 공포 여부 (`daily_max_recheck`, 입법예고안 103% 연동은 반영하지 않음)
5. 연말정산 `tax_year`는 2026 유지가 맞는지 확인 (2026 귀속 정산기)

변경이 필요하면 값 변경 없이 "변경 후보"로 보고하고 별도 승인을 받는다.

### T-1. 2027-01-02(KST) 이후 — 전환 빌드 (승인: DATA + 사용자 빌드)
1. 기준일 확인: `rate_as_of()`가 2027-01-01 이상인지 확인한다.
2. 전체 재빌드를 1회 실행한다.
3. `pre_build_qa` 결과 확인:
   - 4개 계산기(four-insurances, weekly-holiday-allowance, unemployment-benefit, 자동차_취등록세_계산기)의 상수 변경은 의도된 변경으로 확인
   - 5개 계산기(four-insurances, weekly-holiday-allowance, unemployment-benefit, 자동차_취등록세_계산기, freelancer-tax-3p3)의 `script.js` diff가 1절 표와 같은지 확인
   - 연말정산은 바뀌지 않아야 함
4. 생성 JS 확인값:
   - four-insurances: 국민연금 5.0%, 장기요양 13.14% + 보류 notice, 고용보험 0.9%
   - weekly-holiday-allowance: 최저임금 경고 10,700원
   - unemployment-benefit: 2027 이직일 구간 활성화, 하한 68,480원 우선, 상한 68,100원 유지
   - 자동차_취등록세_계산기: 전기차 감면 종료, 경차·수소차 유지

### T-2. 커밋·기준선·배포 (승인: GIT + 사용자 병합)
1. 바뀐 `_site`를 커밋한다(동결 가드 통과 전에는 배포하지 않는다).
2. `python scripts/deploy_freeze_guard.py update --baseline .github/deploy_freeze_baseline.json`으로 기준선을 재생성한다.
3. 브랜치 → PR → CI 확인 → 병합(사용자).
4. Cloudflare Pages 배포 로그 `FREEZE_GUARD_OK`와 실사이트 해시를 확인한다.

### T-3. 전환 후 갱신 (승인: CODE)
1. `tests/test_p1_6_statutory_ground_truth.py`의 `DEPLOYED_RATE_DATE`를 새 빌드 날짜로 바꾼다.
2. `운영재개_런북.md` §3.1의 확인 목록에서 "장기요양 13.90%"를 "13.14% 유지 + 보류 notice"로 정정한다(D167과 불일치).
3. xfail 6건 유지 여부를 확인한다(13.90% 적용 시 삭제).
4. `content_ssot`(`effective_year: 2026`, 최저임금 10,320원 등)는 콘텐츠 재생성 여부와 함께 별도 결정한다. 이번 전환에서는 값 변경 없음.

### 되돌리기
- 배포 후 문제가 있으면 전환 커밋을 되돌리는 PR을 만든다(자동 롤백 없음).

---

## 5. T-0 확인 결과 (2026-12-21 KST, law.go.kr·전자관보 직접 확인)

- 확인 방법: law.go.kr의 현행 법령·행정규칙 본문과 연혁(제정·개정문 목록), 대한민국 전자관보(gwanbo.go.kr) 제21388호(2026-12-22 발행예고) 목차.
- 이 확인으로 요율·레지스트리·`_site`는 바꾸지 않았다. 넷 다 아직 공포·고시되지 않았다.

| 항목 | law.go.kr 현행본 (확인 시점) | 현행 값 | 판단 |
|---|---|---|---|
| 2027년 건강보험 월 보험료 상·하한 고시 | 「월별 건강보험료액의 상한과 하한에 관한 고시」 [시행 2026-01-01] [보건복지부고시 제2025-222호, 2025-12-24] | 직장 보수월액 상한 9,183,480원, 소득월액·지역 상한 4,591,740원, 하한 20,160원 | **미고시**. 연혁 최신이 2025-222호이고, 12-22 발행예고 관보에도 해당 고시가 없다. 재검토기한은 2026-12-31. |
| 장기요양 13.90% (노인장기요양보험법 시행령 제4조) | [시행 2026-05-12] [대통령령 제36325호, 2026-05-12] | 100만분의 9,448 (13.14%) | **미공포**. 요율 개정은 2025-12-30(제35987호)이 마지막이다. 12-17 국무회의 통과 보도는 있으나 공포본이 없다. |
| 고용보험 근로자 1.0% (고용산재보험료징수법 시행령 제12조) | 시행령 [시행 2025-12-23] [대통령령 제35935호, 2025-12-23] / 고용보험법 [시행 2026-11-27] [법률 제21699호, 2026-05-26] | 시행령 제12조제1항제2호: 1천분의 18 (근로자·사업주 각 0.9%) | **미공포**. 요율을 정하는 조문은 시행령 제12조이며, 현행 값은 1.8% 그대로다. 법률에도 2026-12 공포분이 없다. |
| 구직급여 상한 (고용보험법 시행령 제68조) | [시행 2026-09-18] [대통령령 제36588호, 2026-08-18] | 제68조제1항: 기초일액 상한 11만 3,500원 (구직급여일액 68,100원) | **미공포**. 연혁 최신이 2026-09-18이고, 12-22 발행예고 관보의 대통령령 17건·고시 58건에도 해당 개정령이 없다. |

- 영향: T-1 전환 값은 계획(1·2절)과 같다. 장기요양 13.14% 유지(`announced_not_applied` 0.139), 고용보험 0.9% 유지, 구직급여 2027 구간은 상한 68,100원·하한 68,480원(하한 우선), 건강보험 상·하한은 2026년 고시 값에 대한 별도 메모(`hi_premium_recheck`)만 유지한다.
- T-1 재빌드 직전(2027-01-02 KST 이후)에 이 네 항목을 law.go.kr에서 다시 확인한다. 그 사이 공포·고시되면 값 변경 없이 "변경 후보"로 보고하고 별도 DATA 승인을 받는다.

---

## 6. 통합 계획서 개정 제안 (CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01)

아래는 제안이며, 이번 PR에서는 통합 계획서 본문을 수정하지 않는다. 별도 승인 후 반영한다.

1. **AP-2.6(15개 재빌드 검증과 반영) 완료 기준 보강:** "법령 요율 전환이 필요한 경우 재빌드 직전 T-0 재확인(READ_ONLY, 필수)을 수행하고 결과를 기록한다"를 추가한다.
2. **6절 실행 순서에 전환 트랙 연결:** "2027-01-01 요율 전환은 이 문서의 §4(T-0~T-3)와 `2027-01-01_RATE_SWITCH_PLAN.md`를 따른다"를 명시한다.
3. **8절 위험표에 항목 추가:** "요율 전환 시점 누락 → T-0 재확인 4항목 + `pre_build_qa` 8단계 경고 확인".
4. **12절 작업 상태표:** 전환 트랙을 별도 행(예: `RATE-2027`)으로 두거나 AP-2.6 비고에 T-0 결과 경로를 적는다. DONE은 병합 후 커밋 SHA와 함께만 기록한다.
5. **AP-3.1·AP-3.2(수집·분석 자동화) 범위 연결:** T-0 4항목(건강보험 상·하한 고시, 장기요양 시행령 제4조, 고용보험 시행령 제12조, 고용보험법 시행령 제68조)을 자동 수집·감지 대상에 포함한다.
