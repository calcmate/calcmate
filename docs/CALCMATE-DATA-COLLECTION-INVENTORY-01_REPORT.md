# CALCMATE-DATA-COLLECTION-INVENTORY-01 — 데이터 수집 인벤토리 보고서

- 문서 ID: CALCMATE-DATA-COLLECTION-INVENTORY-01
- 작성 일시: 2026-10-17T06:30Z (KST 기준 작업)
- 작업 모드: 읽기 전용 조사 및 인벤토리 작성만 (파일 수정·동기화·커밋·푸시·배포 없음)
- 저장소 상태: 브랜치 `docs/quality-roadmap`, HEAD `27fdfefa52436f348a1c3defabe62788b7310ca2`, origin/master `ad82cf8bdec3d145f88ba6eb602b9aa0c4f8d402`
- 기준선: modified 63 / untracked 395 / staged 0 (기존 더티 상태 보존, 미건드림)
- 최종 상태: **PARTIAL** (인벤토리 작성 완료 ≠ 법적 검증 완료 ≠ 배포 승인)

---

## 1. 검증된 데이터 흐름도

가정 흐름 `legal sources → legal_master/legal_basis → registry → app_generator.py → content_ssot → _site`는 **일부 잘못**임. 실제 코드·참조 관계로 수정한 흐름:

```
[외부 법령 출처] (law.go.kr, easylaw.go.kr, nts.go.kr, gov.kr, lbox.kr, 국민연금공단, 고용노동부, 국토교통부, 국방부/병무청)
        │ (사람이 수동 기록·마이그레이션)
        ▼
docs/legal_master/*.yaml  (법령 조항 엔티티 SSOT; scripts/migrate_legal_master.py 생성)
        │
        ▼ (마이그레이션/수동 기록)
docs/legal_basis.master.yaml  (RMS 큐레이션, schema_version 2, 계산기별 content_ssot 섹션 포함)
        │  rms_promote.py 워크플로(DRAFT→APPROVED→PROMOTED), master.yaml이 우선
        ▼
docs/legal_basis.draft.yaml   (변경 검토 워크스페이스. 계산기에 반영 안 됨)
docs/legal_basis.archive/2026.yaml  (연간 스냅샷, rms.py _archive_snapshot 생성)
        │
        ▼ modules/registry_loader.py
load_registry()         = master.yaml(우선) + registry_auto.yaml(자동생성) 병합
load_registry_v3()      = docs/registry/*.yaml (8개 파일) 병합
resolve(slug)           = legal_master 필드(legal_refs 경유) + registry v3 필드 병합
        │
        ▼
modules/app_generator.py  → _registry()는 load_registry() 사용(보험료율·최저임금 등 읽음)
modules/law_ssot.py       → legal_basis.master.yaml의 content_ssot 섹션 직접 읽음
                          (생성 프롬프트 주입, G-LEGAL-CURRENT 게이트)
        │
        ▼
_site/*.js  (빌드 출력물; app_generator.py generate_calculator() 생성물.
             독립 법적 기준 원천 아님. 배포 대상 값만 보유.)
```

**수정 사항(가정→실제):**
- `content_ssot`는 별도 디렉터리가 아님. `docs/legal_basis.master.yaml` 내 각 계산기 항목 하위의 `content_ssot` 섹션이며, `app_generator.py` downstream이 아니라 `law_ssot.py`가 독립적으로 읽음.
- `content_ssot` 값이 `_site` JS로 흐르지 않음(콘텐츠 생성 프롬프트·게이트 용도).
- `registry_auto.yaml`은 존재하므로 App Factory 자동생성 경로 유효.

---

## 2. 공식 출처·시행일·버전 인벤토리 (A)

### 2.1 docs/legal_master/*.yaml (법령 조항 엔티티 SSOT)

| 엔티티 ID | 파일 | 법령·조항 | 값/요율 | authority | last_verified | confidence | needs_human_legal | 검증 출처 | 비고 |
|---|---|---|---|---|---|---|---|---|---|
| income_tax_act_137 | legal_master/tax.yaml | 소득세법 제137조 | 연말정산 공제 규칙(의료비 15%·신용카드 15/30/40%·교육비 15%·연금계좌 12/15% 등) | 국세청 | 2026-07-05 | medium | true | law.go.kr, nts.go.kr | 연말정산_환급액_계산기 법적 근거 |
| income_tax_act_127 | legal_master/tax.yaml | 소득세법 제127조 | 원천징수 3% + 지방소득세 0.3% = 3.3% | 국세청 | 2026-08-08 | high | false | law.go.kr, nts.go.kr | freelancer-tax-3p3 |
| local_tax_act_12 | legal_master/tax.yaml | 지방세법 제12조 | 차종별 표준세율(비영업승용 7%·경차·영업용 4%·승합·화물·특수 5%·이륜차 2%) | 행정안전부 | 2026-08-29 | medium | true | easylaw.go.kr, 정부24, KB금융 | law.go.kr 원문 전체 대조 미완료(UNVERIFIED 부분) |
| local_tax_act_decree_23 | legal_master/tax.yaml | 지방세법 시행령 제23조 | 제12조 표준세율 세부 적용 기준 | 행정안전부 | 2026-08-29 | medium | true | easylaw.go.kr, 정부24 | 시행령 원문 전체 대조 미완료 |
| local_tax_special_act_67 | legal_master/tax.yaml | 지방세특례제한법 제67조 | 경차 감면 한도 산출 세액 기준 75만원 | 행정안전부 | 2026-08-29 | medium | true | lbox.kr, easylaw.go.kr | 원문 전체 대조 미완료 |
| local_tax_special_act_66_4 | legal_master/tax.yaml | 지방세특례제한법 제66조제4항 | 친환경차 감면 한도 세액 기준 140만원(전기 2026-12-31까지, 수소 2027-12-31까지) | 행정안전부 | 2026-08-29 | medium | true | 정부24, easylaw.go.kr | 하이브리드 2024-12-31 일몰 |
| real_estate_agent_act_rule_20 | legal_master/realty.yaml | 공인중개사법 시행규칙 제20조·별표1 | 중개보수 상한요율(매매 0.4~0.7%, 임대차 0.3~0.6%, 정액 한도액 구간 있음) | 국토교통부 | 2026-08-26 | high | false | law.go.kr, easylaw.go.kr | 상한요율 명시(확정요율 아님) |
| labor_standards_act_55 | legal_master/labor.yaml | 근로기준법 제55조 | 주휴수당(주 15시간 미만 제외, 제18조제3항) | 고용노동부 | 2026-07-05 | high | true | law.go.kr, easylaw.go.kr | 주휴수당 계산기 |
| worker_retirement_benefit_act_8 | legal_master/labor.yaml | 근로자퇴직급여 보장법 제8조 | 계속근로 1년당 30일분 평균임금 | 고용노동부 | 2026-07-05 | high | true | law.go.kr, easylaw.go.kr | 퇴직금 계산기 |
| labor_standards_act_60 | legal_master/labor.yaml | 근로기준법 제60조 | 연차 15일(1년 80% 이상)·매월 1일(1년 미만)·2년마다 1일 가산(25일 상한) | 고용노동부 | 2026-08-26 | high | true | law.go.kr, easylaw.go.kr | 연차수당/연차 잔여일 |
| four_major_insurances | legal_master/insurance.yaml | 4대보험법(복합) | 국민연금 4.5%·건강 3.545%·장기요양 12.96%·고용 0.9% **(2024년 기준, stale)** | 보건복지부/고용노동부 | 2026-07-05 | high | true | law.go.kr, easylaw.go.kr, mohw.go.kr | 2024년 기준값, master의 2026년 값과 불일치(아래 B.4 참조) |
| employment_insurance_act_40 | legal_master/employment.yaml | 고용보험법 제40조 | 구직급여(평균임금 60%, 180일 이상, 120~270일) | 고용노동부 | 2026-07-05 | medium | true | law.go.kr, easylaw.go.kr | 상한·하한액 매년 변경 |
| employment_insurance_act_70 | legal_master/employment.yaml | 고용보험법 제70조 | 육아휴직 급여(일반 80%·6+6 특례 100%, 상·하한 매년 변경) | 고용노동부 | 2026-07-05 | high | true | law.go.kr, easylaw.go.kr | 구체 금액 본문 미언급 정책 |
| military_service_act_18 | legal_master/defense.yaml | 병역법 제18조 | 현역 복무기간(고시 단축: 육·해병 18개월, 해군 20개월, 공군 21개월) | 국방부/병무청 | 2026-08-15 | medium | true | 법제처 국가법령정보센터 | 전역일 계산식은 병무청 공식 미확인 |
| military_service_act_30 | legal_master/defense.yaml | 병역법 제30조 | 사회복무요원 21개월(소집업무규정 별표5) | 병무청 | 2026-08-15 | medium | true | easylaw.go.kr, 법제처 | 행정규칙 의존, 변경 가능 |

### 2.2 docs/legal_basis.master.yaml (RMS 큐레이션, schema_version 2, 753줄)

계산기 엔트리 10개: weekly-holiday-allowance, severance-pay, annual-leave-allowance, unemployment-benefit, four-insurances, 연말정산_환급액_계산기, 육아휴직_급여_계산기, freelancer-tax-3p3. (군인전역일·부동산·자동차·BMI는 registry v3 /_af 파일에 별도 존재, master에는 없음)

`content_ssot` 섹션 보유 계산기(6개): weekly-holiday-allowance, severance-pay, unemployment-benefit, four-insurances, 연말정산_환급액_계산기, 육아휴직_급여_계산기. 대표 항목:
- weekly-holiday-allowance: 최저임금 시급 10,320원(2026년, 고용노동부 고시 제2025-47호), verified_at 2026-08-17
- four-insurances: 건강보험료 3.595%(총 7.19%), 국민연금 4.75%(총 9.5%), 장기요양 13.14%(소득 대비 0.9448%), np_min 410,000원, np_max 6,590,000원(2026년 7월~2027년 6월), verified_at 2026-08-17
- unemployment-benefit: 구직급여 1일 상한액 68,100원, 하한액 66,048원(2026년), verified_at 2026-08-17
- 육아휴직_급여_계산기: forbid_amounts true(게시물 본문 금액 미언급), 6+6 특례 월별 상한 200만~450만원

### 2.3 docs/legal_basis.draft.yaml (RMS DRAFT 워크스페이스, 3줄)

- unemployment-benefit: benefit_amounts.min_wage_hourly: 10500
- master.yaml의 동일 항목 값: 10320 → **값 충돌(10500 vs 10320)**. draft는 계산기에 반영되지 않음(registry_loader 주석). UNVERIFIED.

### 2.4 아카이브

- `docs/legal_basis.archive/2026.yaml`: 존재(22,082 바이트, 2026-07-23). rms.py `_archive_snapshot()`이 생성.
- `.archive/2026.yaml` (문서에서 명시된 경로): **존재하지 않음** — 경로 불일치. 실제는 `docs/legal_basis.archive/2026.yaml`.

### 2.5 시행일·공식 근거 확인 불가 항목 (UNVERIFIED 기록)

| 항목 | 사유 |
|---|---|
| local_tax_act_12/23/67/66_4 세부 항·호 및 예외 규정 | law.go.kr 원문 전체 조문 대조 미완료(confidence medium) |
| military_service_act_18/30 전역일 계산식("입영일+N개월-1일") | 병무청 공식 문서에 명시 없음(관행 계산식) |
| loan-repayment-calculator 법적 근거 | legal_refs 빈 배열, legal_requirement NOT_REQUIRED, 법령 출처 없음 |
| irp-tax-credit-v2 | registry_auto/tax_af.yaml 빈 파일, master 없음, _site 스냅샷 없음 |
| .archive/2026.yaml 경로 | 실제 파일 경로와 불일치 |

---

## 3. 계층별 값 및 SHA-256 비교표 (B)

### 3.1 파일 전체 SHA-256 (원본 바이트)

| 계층 | 파일 경로 | SHA-256 |
|---|---|---|
| 법적 근거(master) | docs/legal_basis.master.yaml | B4C2228C340D7BF7507C68884063A1E8915038625640539B2D8A87D5E720AEC6 |
| 법적 근거(draft) | docs/legal_basis.draft.yaml | 00BD3C3F46B616AEF5B6FBD66EAC74AF6E86050D56891E628069A940C39CE826 |
| 법적 근거 | docs/legal_master/tax.yaml | 26E5B5CDDD6710ABB9965B5D8BD6C302AE4A318B4352E87992105ACBFE099BD6 |
| 법적 근거 | docs/legal_master/realty.yaml | 95FC2505480561BE1EAC6E73949DEF186A3FE8BA3C9D852A4BC5BA88547D6628 |
| 법적 근거 | docs/legal_master/labor.yaml | 3E0D043D6169CAB619ECF6EDAF4508D73B587F8D96F54902AA8C6925ADD19C96 |
| 법적 근거 | docs/legal_master/insurance.yaml | 00A0D637315B7790FB1B723E74A7219C5135B19CD8D815CA0C25DA740D6BF86D |
| 법적 근거 | docs/legal_master/employment.yaml | 1FBC30BDB90372E8E1F1274E36FF09CBCB612100E49792921CADBF841D1D30AB |
| 법적 근거 | docs/legal_master/defense.yaml | 2BBE1355AACD441A825FFB90D6ED48F4A3D1859ADC51C58E4F1B7A0B7EA60B63 |
| 레지스트리 | docs/registry/tax.yaml | C48CF204F04D65424CDE026507340F74A2F354E7F311A7F04940A5F18ED16CF4 |
| 레지스트리 | docs/registry/labor.yaml | E36CB957C9BE17F13227778E169B2FB85802F1608364CF91D86B92764F698815 |
| 레지스트리 | docs/registry/insurance.yaml | D8CB530C22736433D821F179BB57E1C7176A890056850B8D4A06B78424C6A79A |
| 레지스트리 | docs/registry/employment.yaml | 821779885F3F9AC5D8A9D1E71FF651046AADB80D75E6DB08FF27FAB8114821F9 |
| 레지스트리(af) | docs/registry/defense_af.yaml | EAA933E39E3433841588B3859DA5295B14A1AA3039CB80AA24F3E00461F25AF5 |
| 레지스트리(af) | docs/registry/realty_af.yaml | 424A7D63E710BD23C1E5B7B5ED835C77B6AD8BD3955A8A7D8A03AECC40DC5F9D |
| 레지스트리(af) | docs/registry/labor_af.yaml | A4DA03FC100F167B584AEAFDEDA35FDC90302AD75D725C1B6114DB6BCC017A52 |
| 레지스트리(af) | docs/registry/tax_af.yaml | 1ED39BDDD83BDE33946024CF1F2A2B9241CB019BBC8C4B0EAEFDC0E75D96BE96 |
| 구현 로직 | modules/app_generator.py | CC1A232FCC60DFF896C5678B792E041F80F70033BCAEA0D8B155313C2104E0A9 |
| content_ssot 로더 | modules/law_ssot.py | 0666D4F12EF4409087B4E1C4AEE9633ED478F1F8C8E95731037356030280543E |
| RMS 코어 | modules/rms.py | D182D02FBE8447AE58FF26D0BD72FF6431BC2536FCB7184DAE3298C6A0FBE921 |
| RMS 승격 CLI | scripts/rms_promote.py | C58571B5BBE92425AA88B493E630EEF96351A6352E44C65DD308858D7AFE603A |
| 레지스트리 로더 | modules/registry_loader.py | 80618D9FF67BABF91FD25A813217D7491B346510E6B3A765D6B792891F0874EA |

### 3.2 _site 빌드 산출물 script.js SHA-256 (독립 법적 기준 아님)

| _site 폴더 | script.js SHA-256 |
|---|---|
| unemployment-benefit | 0A4E9A56F0A90FC0AFAF1C299BF84826D4554D61491D7E78BA2CF8234D91A293 |
| severance-pay | D38B2F7B8303D5A402A40B8017594EDBC51A6B3B5BE4B40BED8738401B68F63A |
| real-estate-brokerage-fee | FBCA3995A9AA5AAB81D7F2D87F2E41AFDA9933BDB28F7FC6975F2A5FD84947C7 |
| weekly-holiday-allowance | D814DB43CFF09BE23E3A98D426F87D977EC543443B1E256A08D5197FD166985B |
| 자동차_취등록세_계산기 | 60F3ADF579E4E1B3EDE1C298FFAD4494F57F251E9976BD94004EFD97D515ADCD |
| 육아휴직_급여_계산기 | 93A5230F4DCFCCA9ED64CE4851F290D929844C91729376594AC5D31CBACEA892 |
| 연말정산_환급액_계산기 | 328234EB29C2B44F40B9276ECD578AD413A99A4F51588DE3D42DC901D3AA1B20 |
| bmi-calculator | BB53E0F26667946A3F89322C2FA0FC87956C82D819B65D43F5D617CDCC6B6CDD |
| annual-leave-remaining | 216615BBB3F4B173D0C37EED1A1956820C18341FB58DA8650223F8449993787B |
| annual-leave-allowance | CEB5B0CDCD3D1073671832875652D13C27AC8C2A9DF48682B61D9BC909F457F7 |
| four-insurances | 53420AA51DDB29C59A506113E6FB2FF04AE3A0AD59EC3706DFBA47E74ADBAED0 |
| loan-repayment-calculator | 3A0ED04B13A8BB036F22AFC64F28B545DA6459FD7AB04D61FCEE4AEA0484ADEC |
| jeonse-vs-monthly | 034F75647C9406528B7FD2419FC9B1639933EFE40E89DA4ADF44B153E068B40E |
| freelancer-tax-3p3 | 7AB30549861308481C5ED6B131279AF95559F60F97EF7084535F23441C6C6480 |

(미상주: military-discharge-date는 script.js 없음, index.html만 존재)

### 3.3 개별 요율값 교차 검증 (정규화 없이 원문 값 비교)

| 요율 항목 | legal_master 값 | legal_basis.master.yaml content_ssot | Registry(insurance_rates/master) | app_generator.py 코드값(기본값) | _site script.js 실제값 | 판정 |
|---|---|---|---|---|---|---|
| 4대보험 국민연금 요율 | 4.5%(2024년 기준, stale) | 4.75%(2026년) | np_rate 0.0475 | 0.045(default) | 0.0475 | master/script.js 일치; legal_master·코드 default는 2024년 stale |
| 4대보험 건강보험 요율 | 3.545%(2024년 기준, stale) | 3.595%(2026년, 총 7.19%) | hi_rate 0.03595 | 0.03545(default) | 0.03595 | master/script.js 일치; stale 상이 |
| 4대보험 장기요양 요율 | 12.96%(2024년 기준, stale) | 13.14%(2026년) | ltc_rate 0.1314 | 0.1296(default) | 0.1314 | master/script.js 일치; stale 상이 |
| 4대보험 고용보험 요율 | 0.9%(2024년 기준) | — | ei_rate 0.009 | 0.009(default) | 0.009 | 일치 |
| 4대보험 국민연금 하한 | 590만원(2024년, stale) | 410,000원(2026년 7월~) | np_min 410000 | 390000(default) | 410000 | master/script.js 일치 |
| 4대보험 국민연금 상한 | 590만원(2024년, stale) | 6,590,000원(2026년 7월~) | np_max 6590000 | 6170000(default) | 6590000 | master/script.js 일치 |
| 실업급여 1일 상한 | 66,000원(2024년 기준, stale) | 68,100원(2026년) | — | 68100(default line 1525) | — | master 68,100 |
| 주휴수당 최저임금 시급 | — | 10,320원(2026년, 고시 제2025-47호) | compute_rules.min_wage 10320 | placeholder "10320" | — | 일치 |
| draft 최저임금 | — | **10500 (draft, 미승격)** | — | — | — | master 10320와 **충돌**(draft는 반영 안 됨) |
| 프리랜서 원천징수 | 3.3%(소득세 3%+지방 0.3%) | 3.3% | legal_refs income_tax_act_127 | 3.3%(line 1030) | — | 일치 |
| 부동산 중개보수(매매 5천~2억) | 0.5%·한도80만(실ty.yaml) | — | — | rate 0.005 cap 800000(JS) | 0.005, cap 800000 | legal_master·JS 일치 |
| 부동산 중개보수(contract formula) | — | — | — | — | — | contract formula min(deal_amount*0.004,800000) flat 0.4%는 **JS tiered와 불일치**(아래 5.1) |

**참고:** app_generator.py의 `insurance_rates` 기본값(NP 0.045/390000/6170000, HI 0.03545, LTC 0.1296)은 Registry 값이 존재할 때 덮어쓰여 사용되지 않음. 그러나 Registry 값 누락 시 2024년 stale 값이 적용되는 불일치 위험 존재.

---

## 4. rms.py 실제 매핑과 승인 게이트

### 4.1 modules/rms.py (Regulation Management System, Phase G)

워크플로: `DETECTED → DRAFT → UNDER_REVIEW → APPROVED → PROMOTED / REJECTED`

- `promote(slug, source, skip_regression)`: `docs/legal_basis.draft.yaml`의 slug 항목을 `docs/legal_basis.master.yaml`로 승격. 선행: `rms_status`가 APPROVED/UNDER_REVIEW여야 함. 회귀 테스트(`pytest tests/`) 실패 시 REJECTED. 성공 시 master.yaml 저장 + `docs/LEGAL_BASIS_AUDIT.md` 기록 + `docs/legal_basis.archive/{year}.yaml` 스냅샷 갱신 + Telegram 알림(선택).
- `approve_draft(slug, approver)`: DRAFT/UNDER_REVIEW → APPROVED 전환.
- `create_draft(slug, changes, source)`: 법령 변경 감지 시 DRAFT 항목 생성(dot-notation 필드 변경 지원). master.yaml에 slug가 없으면 ERROR.
- `run_regression()`: `pytest tests/ -q --tb=short` (타임아웃 120초). returncode 0이면 passed.
- `find_impacted(field_key)`: `IMPACT_MAP` 하드코딩 테이블(법령 필드 → 영향 계산기 slug). 예: `min_wage_hourly → [weekly-holiday-allowance, unemployment-benefit]`, `np_rate → [four-insurances, 연말정산_환급액_계산기]`.

### 4.2 scripts/rms_promote.py (RMS 승격 CLI)

- `python -m scripts.rms_promote <slug>`: draft → master 승격(회귀 테스트 포함)
- `--approve`: APPROVED 상태 전환
- `--status`: draft 항목 상태 출력
- `--skip-regression`: 회귀 테스트 생략(비상용)

### 4.3 승인 게이트 (registry_loader.py legal_gate)

- `legal_gate(slug, gate)`: gate ∈ {article, deploy}.
- v3 엔트리에 `legal_requirement` 필드가 있으면 `evaluate_legal_requirement()`로 판정(REQUIRED는 legal_refs 1개 이상 + legal_master 해석 필요 / NOT_REQUIRED 통과 / REVIEW 불통과).
- v3 엔트리에 필드 없으면 legacy 규칙: `article` 게이트는 `needs_human_legal AND (law/article/authority 전부 공백)`이면 차단; `deploy` 게이트는 `needs_human_legal`이면 차단.
- `_read_yaml`은 파싱 오류 시 예외 전파(CQ-06: 빈 dict 반환으로 게이트 우회 방지). `docs/registry_auto.yaml` 파싱 실패도 전파.

### 4.4 registry_loader 데이터 흐름 (단일 소스)

- `load_registry()`: `docs/registry_auto.yaml`(자동) 위에 `docs/legal_basis.master.yaml`(큐레이션)을 덮어씀 → 동일 slug는 master 우선. `app_generator.py`, `calculator_pipeline`, `publish_quality`가 이 함수 위임.
- `load_registry_v3()`: `docs/registry/*.yaml` 8개 파일 병합.
- `resolve(slug)`: legal_master(legal_refs 경유) + registry v3 병합.

---

## 5. 불일치·누락·중복·미확인 항목 목록

### 5.1 값 불일치 (MISMATCH)

| # | 항목 | 계층 간 불일치 내용 | 심각도 | 근거 |
|---|---|---|---|---|
| M-1 | 4대보험 국민연금·건강·장기요양 요율 | legal_master/insurance.yaml은 2024년 기준(4.5%/3.545%/12.96%), content_ssot·Registry·_site는 2026년(4.75%/3.595%/13.14%) | 높음 | legal_master/insurance.yaml deduction_rules, master.yaml content_ssot, app_generator.py:616-621, _site/four-insurances/script.js:593-599 |
| M-2 | 4대보험 국민연금 상·하한 | legal_master 590만원(2024년, stale) vs master/Registry/_site 410,000원/6,590,000원(2026년) | 높음 | 同上 |
| M-3 | 주휴수당 최저임금 | legal_basis.draft.yaml min_wage_hourly 10500 vs master 10320 | 중간 | draft.yaml line 3, master.yaml line 54 |
| M-4 | app_generator.py fallback 기본값 | 코드 default가 2024년 stale 값(0.045/390000/6170000/0.03545/0.1296). Registry 값 존재 시 미사용이나 누락 시 stale 적용 | 중간 | app_generator.py:616-621, 838-843 |
| M-5 | 부동산 중개보수 공식 | contract_schema(instances/real-estate-brokerage-fee.yaml) formula `min(deal_amount*0.004, 800000)`(flat 0.4%) vs 실제 JS tiered 구간(0.003~0.007, 정액 한도액) vs legal_master/realty.yaml tiered | 높음 | contract_schema line 12, app_generator.py:675-687, _site/real-estate-brokerage-fee/script.js, legal_master/realty.yaml |
| M-6 | 부동산 contract test_cases vs formula | test_cases 5건(180,000/250,000/1,200,000/150,000/600,000원)과 flat formula `deal_amount*0.004` (120,000/200,000/800,000/120,000/800,000) 전원 불일치 | 높음 | contract_schema line 18-43, CQ-04 정정 기록 |

### 5.2 누락 (MISSING)

| # | 항목 | 누락 내용 | 근거 |
|---|---|---|---|
| MI-1 | docs/evidence/ | 디렉터리 미존재. Evidence 자동화 부재 | Test-Path False |
| MI-2 | .archive/2026.yaml | 명시 경로 미존재(실제 docs/legal_basis.archive/2026.yaml 존재) | glob/Test-Path |
| MI-3 | irp-tax-credit-v2 레지스트리 | docs/registry/tax_af.yaml 빈 파일(4줄 헤더만), legal_basis.master.yaml 미등록, _site 스냅샷 없음 | registry/tax_af.yaml, glob |
| MI-4 | loan-repayment-calculator 법적 근거 | legal_refs [], legal_requirement NOT_REQUIRED, 법령 출처·시행일 없음 | labor_af.yaml line 376-382 |
| MI-5 | military-discharge-date script.js | _site/military-discharge-date/에 index.html만, script.js 없음(JS 비교 경로 미확인) | _site 폴더 목록 |
| MI-6 | 계약 인스턴스 | docs/contract_schema/instances/에 4개만(bmi, real-estate, irp-v2, military). 나머지 11개 계산기 계약 없음 | contract_schema/registry.yaml |
| MI-7 | content_ssot 미보유 계산기 | annual-leave-allowance, freelancer-tax-3p3, jeonse-vs-monthly, 자동차_취등록세, 연차 잔여일, 대출, BMI, 군인전역일은 content_ssot 섹션 없음 | legal_basis.master.yaml |

### 5.3 미확인 (UNVERIFIED)

| # | 항목 | 사유 |
|---|---|---|
| U-1 | local_tax_* 세부 항·호·예외 | law.go.kr 원문 전체 조문 대조 미완료(confidence medium) |
| U-2 | military_service_* 전역일 계산식 | 병무청 공식 문서 미확인(관행 계산식) |
| U-3 | loan GT6~GT8 기대값 | 산술 불일치(월 상환액 차이 최대 2,855.91, 총 상환액 약 1000배), 출처 독립성 약함 |
| U-4 | irp-tax-credit-v2 계산 정확성 | 스냅샷·Registry·DB 미확보 |
| U-5 | Contract 기대값 출처(BMI·부동산) | 출처 필드 미기록. 부동산은 기대값·JS 분기·legal_master가 같은 커밋 252c77c → 독립 GT 아님 |

### 5.4 중복 (DUPLICATE)

| # | 항목 | 내용 |
|---|---|---|
| D-1 | four-insurances 보험료율 | legal_master/insurance.yaml(2024년 stale) ↔ legal_basis.master.yaml content_ssot(2026년) 이중 관리, 동기화 미확인 |
| D-2 | 주휴수당 최저임금 | master content_ssot(10320) ↔ draft.yaml(10500) ↔ app_generator placeholder(10320) |
| D-3 | 4대보험 요율 | app_generator.py 코드 default(2024년 stale) ↔ Registry(2026년) 이중 정의(코드 default는 폴백용) |

---

## 6. Evidence 자동화 갭과 우선순위별 후속 작업

### 6.1 Evidence 자동화 갭

- `docs/evidence/` 디렉터리 완전 미존재 → Evidence 수집·저장 자동화 없음(원안 Evidence Phase 1 HOLD 유지).
- `content_ssot_hash(slug)`(modules/law_ssot.py:229)는 존재하나, 이는 `content_ssot.items[]`만 해시화하고 `last_verified`·`confidence` 등 메타데이터는 제외. 법적 근거 파일 전체 해시·개별 요율 레코드 해시 자동 비교 도구 부재.
- Registry↔content_ssot↔app_generator↔_site 간 값 자동 교차 검증 도구 부재(이 인벤토리는 수동 읽기 기반).
- YAML 파싱 실패 시 게이트 우회 경로: registry_loader `_read_yaml`은 예외 전파로 개선됨(CQ-06), 하지만 `docs/evidence/` 부재로 파싱 실패 이력 추적 불가.

### 6.2 우선순위별 후속 작업 (제안)

**P0(즉시, 읽기 전용):**
1. M-4(app_generator fallback stale 값) 검토: Registry 값 누락 시 2024년 요율 적용 위험. 폴백 값을 현재값으로 동기화할지 제거할지 결정 필요.
2. M-5/M-6(부동산 contract formula 불일치): contract_schema flat formula가 실제 tiered JS와 다름. 정답(JS 또는 법령) 확정 후 계약 수정.
3. M-3(draft 10500 vs master 10320): draft 검토·폐기 또는 수정.

**P1(검증 근거 확보):**
4. U-3(loan GT6~GT8): 독립 Ground Truth 수립(공식 근거 + 독립 산출). GT7/GT8은 기존 QUARANTINED 유지.
5. U-4(irp-tax-credit-v2): registry_auto/tax_af.yaml 입국 여부 및 _site 스냅샷 확보.
6. U-1/U-2(local_tax 세부 조문, military 전역일 공식): 법령 원문 대조로 confidence 상향 또는 UNVERIFIED 유지.

**P2(자동화):**
7. docs/evidence/ 구축 + 법적 근거 파일 SHA-256 스냅샷 자동 기록.
8. Registry↔content_ssot↔_site 자동 교차 검증 테스트 추가(CQ-07·CQ-11 연계).
9. rms.py `find_impacted`를 registry_loader `find_impacted`(legal_refs 역인덱스)와 통합(현재 rms.py는 하드코딩 IMPACT_MAP).

---

## 7. 각 결론의 근거 파일 및 위치

| 결론 | 근거 파일 | 위치 |
|---|---|---|
| 데이터 흐름(실제) | modules/registry_loader.py | line 14-21(`_CURATED_PATH`, `_AUTO_PATH`), 46-53(`load_registry`), 92-97(`load_registry_v3`), 100-111(`resolve`) |
| | modules/app_generator.py | line 261-266(`_registry` → load_registry), 613-621(보험료율 읽음) |
| | modules/law_ssot.py | line 14(`_MASTER_PATH` = legal_basis.master.yaml), 53-55(`get_slug_ssot`) |
| rms 워크플로·승인 게이트 | modules/rms.py | line 62-89(`IMPACT_MAP`), 165-224(`promote`), 229-269(`create_draft`), 272-287(`approve_draft`) |
| | scripts/rms_promote.py | line 42-85(CLI) |
| | modules/registry_loader.py | line 152-169(`legal_gate`), 131-149(`evaluate_legal_requirement`) |
| 법적 근거 인벤토리 | docs/legal_master/*.yaml | 6개 파일(tax/realty/labor/insurance/employment/defense) |
| | docs/legal_basis.master.yaml | 753줄, 10 계산기 엔트리, content_ssot 6개 |
| | docs/legal_basis.draft.yaml | 3줄(unemployment-benefit min_wage_hourly 10500) |
| _site script.js 해시 | data/workspace/_site/*/script.js | 14개 파일(군인전역일은 script.js 없음) |
| 계약 인스턴스 | docs/contract_schema/registry.yaml | 4개(instance: military, real-estate, bmi, irp-v2) |
| | docs/contract_schema/instances/*.yaml | 개별 계약(real-estate formula flat 0.4%, bmi test_cases 5건) |
| Evidence 부재 | docs/evidence/ | 미존재(Test-Path False) |

---

## 8. 판정

**최종 상태: PARTIAL**

- 인벤토리 작성(A·B·C)은 완료: 법적 근거 6개 파일 + master/draft, 레지스트리 8개 파일, app_generator 구현값, _site 14개 script.js 해시, rms.py/rms_promote.py 게이트 매핑, 데이터 흐름도 모두 기록.
- 그러나 인벤토리 작성 완료는 **법적 검증 완료나 배포 승인을 의미하지 않음**.
- 미해결 항목(U-1~U-5), 불일치(M-1~M-6), 누락(MI-1~MI-7)이 잔류. 이들을 해소하려면 별도 승인 후 CQ-10·CQ-12·CQ-18 등 후속 Todo 진행 필요.
- Evidence Phase 1 HOLD, Loan 공개 의도 UNRESOLVED 유지.

다음 Todo ID: CQ-10(Loan GT 미해결 독립 검증), CQ-12(반올림·허용오차 계약), CQ-18(Contract Spec 확장) — 모두 BLOCKED/승인 대기.
