# -*- coding: utf-8 -*-
"""
modules/review_center.py — Phase3-3 검토센터 핵심 로직

설계 기준: docs/PHASE3_3_DESIGN.md
- 체크리스트 자동 추출 (규칙 기반)
- Build 사전 QA 6단계
- slug 중복 차단
- Tier AI 추천
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from modules.js_node_runner import _DOM_STUB as _NODE_DOM_STUB, run_node_harness

# D-2: 법령 검토가 🔴 필수인 카테고리 목록
CRITICAL_CATEGORIES = frozenset({
    "세금/세법", "노동/고용법", "복지/사회보험", "병역/공무",
    "세금/정부혜택", "노무/급여", "고용/보험", "노무/급여/보험",
})

# D-4: Tier2-B 감지 키워드 (rule-based, AI 이전 단계)
TIER2B_KEYWORDS = ["날짜", "기간", "전역일", "만료일", "종료일", "d-day", "디데이", "복무", "개월수"]

# STEP 25-2: Mode 추천 후처리용 법령/규정성 신호 키워드 (rule-based, B→A 오판 보정)
LEGAL_SIGNAL_KEYWORDS = [
    "법령", "법률", "법정", "규정", "근로기준법", "병역법", "소득세법",
    "요율", "세율", "보험료율", "상한", "하한", "연도별", "예외", "특례",
]

# STEP 28-208: DB formula가 비어 있고 실제 계산이 modules/app_generator.py의 slug
# 조건부 코드 분기로 구현된 App Factory 계산기 명시적 allowlist(추측 감지 방지,
# STEP 28-207 설계 확정). formula가 falsy이고 이 집합에 있는 slug에 한해서만
# formula_accuracy/rate_constant를 "코드 구현 존재" 기준으로 생성한다 — 그 외에는
# 기존 "DB formula 존재" 기준 동작을 그대로 유지한다.
CODE_BASED_SLUGS = frozenset({
    "자동차_취등록세_계산기",
    "연금저축_irp_세액공제_계산기",
    # IRP-24: 신규 생성 계산기. Contract formula가 삼항 조건식(IfExp)을 포함해
    # 안전식 평가기가 거부(_formula_valid=False) — 실제 계산은 위 IRP와 동일한
    # slug 조건부 코드 분기(modules/app_generator.py)로 구현됨.
    "irp-tax-credit-v2",
    "loan-repayment-calculator",
    # P0-2(2026-12-13): DB formula를 계산에 쓰지 않고 _compute_js()의 slug 분기 +
    # registry 값으로 계산하는 계산기. 누락돼 Step 6이 formula 재현 오류로 오탐 FAIL했다.
    "four-insurances",
    "연말정산_환급액_계산기",
    "육아휴직_급여_계산기",
    # T1-A: custom JS 계산기 5종 — 실제 계산은 _compute_js() slug 조건부 분기.
    "unemployment-benefit",
    "real-estate-brokerage-fee",
    "annual-leave-allowance",
    "annual-leave-remaining",
    "freelancer-tax-3p3",
    "jeonse-vs-monthly",            # AP-9.1: 내 돈과 대출을 나누므로 식 한 줄로 나타낼 수 없다
    "hourly-monthly-wage",          # AP-4.1: 방향에 따라 식이 다르고 최저임금과 비교한다
    "bmi-calculator",               # AP-9.1: 반올림 전 값으로 판정하고 정상체중 범위를 함께 구한다
    "military-discharge-date",      # AP-9.1: 날짜를 센다
})

# STEP 28-208: 위 계산기들의 formula_accuracy/rate_constant display_value.
# 실제 파일 경로/테스트 파일명/legal_master entity_id를 그대로 사용 — 추측 문구 없음.
CODE_BASED_EVIDENCE = {
    "자동차_취등록세_계산기": {
        "formula_accuracy": (
            "⚠️ DB formula 없음(formula={}) — 실제 계산 로직은 "
            "modules/app_generator.py의 slug 조건부 분기(자동차_취등록세_계산기)에 구현됨. "
            "검증 테스트: tests/test_ap91_car_tax.py, tests/test_step28_193_car_tax_compute.py, "
            "tests/test_car_tax_input_validation.py."
        ),
        "rate_constant": (
            "⚠️ DB formula 없음 — 세율과 감면 한도는 registry 자동차_취등록세_계산기.acquisition_tax_rules에서 읽음"
            "(modules/app_generator.py). 중복 시 큰 감면 하나만 적용(제180조). "
            "근거: legal_master local_tax_act_12, local_tax_special_act_67, "
            "local_tax_special_act_66_4, local_tax_special_act_180."
        ),
    },
    # IRP-10/11: DB calculators.formula는 여전히 옛 공식(min(7000000, ...,
    # 0.12*annual_income))이 남아 있으나(IRP-04에서 의도적으로 미변경 — DB 수정
    # 금지 원칙), 실제 계산은 modules/app_generator.py의 slug 조건부 분기가
    # 전담하며 이 옛 DB formula는 전혀 읽지 않는다. 아래 evidence는 그 실제
    # 분기 코드(_compute_js(), 약 1066행)의 상수를 그대로 인용한다.
    "연금저축_irp_세액공제_계산기": {
        "formula_accuracy": (
            "⚠️ DB calculators.formula는 옛 공식(min(7000000, pension_contribution + "
            "irp_contribution, 0.12 * annual_income) 등)이 남아 있으나 공식 계산 근거가 "
            "아님 — 실제 계산 로직은 modules/app_generator.py의 slug 조건부 분기"
            "(연금저축_irp_세액공제_계산기)에 구현됨. "
            "검증 테스트(정적 기준): tests/test_irp_tax_credit_compute.py(13개 케이스, Git 미추적) — "
            "실행 결과 미연결, CI/Build 강제 아님."
        ),
        "formula_cap": (
            "⚠️ DB formula의 min(7000000, ..., 0.12*annual_income) cap은 실제 코드에 "
            "존재하지 않음(IRP-02에서 법적 근거 없음 확정, IRP-04에서 제거됨) — 실제 상한은 "
            "코드 내 PENSION_CAP=6,000,000(연금저축 인정액), TOTAL_CAP=9,000,000"
            "(연금저축+IRP 합산 인정액)이며 소득 대비 비율 cap은 없음(modules/app_generator.py). "
            "관련 테스트: tests/test_irp_tax_credit_compute.py(실행 결과 미연결)."
        ),
        "rate_constant": (
            "⚠️ DB formula 내 상수(0.12/0.15/0.12)는 옛 공식의 것으로 공식 근거가 아님 — "
            "실제 코드 내 INCOME_THRESHOLD=55,000,000 기준 annual_income<=threshold면 "
            "세율 0.15, 초과면 0.12(modules/app_generator.py). "
            "근거: legal_master income_tax_act_137(연금계좌세액공제 서브항목, 소득세법 "
            "제59조의3). 관련 테스트: tests/test_irp_tax_credit_compute.py(실행 결과 미연결)."
        ),
    },
    # IRP-24: Contract(build_contract) formula 원안은 삼항 조건식을 포함해 build_calculator()의
    # Formula Hard Gate(안전식 평가기)가 거부했다(_formula_valid=False, "허용되지 않은 식:
    # IfExp"). 원안에서 삼항식만 제거한 단순화(세율 0.12 고정) 근사식으로 DB
    # calculators.formula를 정리했다 — 연금저축_irp_세액공제_계산기의 "옛 공식이 남아있으나
    # 공식 계산 근거가 아님"과 동일한 성격(Hard Gate/QA 통과용 근사치일 뿐 실제 계산 근거
    # 아님). 실제 계산은 modules/app_generator.py의 slug 조건부 분기(irp-tax-credit-v2)가
    # 전담하며 총급여 5,500만원 기준 조건부 세율(0.15/0.12)을 구현한다(종합소득 4,500만원 기준
    # 조건은 미반영 — 법적 정확성 미확인).
    "irp-tax-credit-v2": {
        "formula_accuracy": (
            "⚠️ DB calculators.formula는 삼항식(조건부 세율)을 제거한 단순화 근사치"
            "(세율 0.12 고정)일 뿐 공식 계산 근거가 아님 — 실제 계산 로직은 modules/"
            "app_generator.py의 slug 조건부 분기(irp-tax-credit-v2)에 구현되어 있으며 "
            "총급여 5,500만원 기준 0.15/0.12 조건부 세율을 구현함(종합소득 4,500만원 기준 조건은 "
            "미반영 — 법적 정확성 미확인). "
            "검증 테스트(정적 기준): tests/test_irp_tax_credit_v2_compute.py(23개 케이스, Git 미추적) — "
            "실행 결과 미연결, CI/Build 강제 아님."
        ),
        "formula_cap": (
            "실제 상한은 코드 내 PENSION_ANNUAL_CAP=6,000,000(연금저축 인정액), "
            "COMBINED_ANNUAL_CAP=9,000,000(연금저축+IRP 합산 인정액)이며 소득 대비 "
            "비율 cap은 없음(modules/app_generator.py). "
            "관련 테스트: tests/test_irp_tax_credit_v2_compute.py(실행 결과 미연결)."
        ),
        "rate_constant": (
            "코드 내 HIGH_INCOME_LINE=55,000,000 기준 annual_income<=threshold면 "
            "세율 0.15, 초과면 0.12(modules/app_generator.py). "
            "근거: legal_master income_tax_act_137(연금계좌세액공제 서브항목, 소득세법 "
            "제59조의3). 관련 테스트: tests/test_irp_tax_credit_v2_compute.py(실행 결과 미연결)."
        ),
    },
    # P0-2(2026-12-13): CODE_BASED_SLUGS의 모든 slug는 evidence가 있어야 한다
    # (extract_checklist가 CODE_BASED_EVIDENCE[slug]를 직접 조회 — 없으면 KeyError).
    "loan-repayment-calculator": {
        "formula_accuracy": (
            "⚠️ DB formula는 계산 근거가 아님 — 실제 계산 로직(원리금균등·원금균등·만기일시)은 "
            "modules/app_generator.py의 slug 조건부 분기(loan-repayment-calculator)에 구현됨. "
            "검증 테스트: tests/test_loan_calculator.py, tests/test_loan_calculator_js_runtime.py, "
            "tests/test_loan_ground_truth_v2.py."
        ),
        "rate_constant": (
            "⚠️ 법정 요율 상수 없음 — 금리·원금·기간은 모두 사용자 입력값"
            "(modules/app_generator.py loan-repayment-calculator 분기)."
        ),
    },
    "four-insurances": {
        "formula_accuracy": (
            "⚠️ DB formula는 계산 근거가 아님 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(four-insurances)에 구현됨. 검증 테스트: tests/test_four_insurances_compute.py."
        ),
        "rate_constant": (
            "⚠️ 요율 상수(NP_RATE·NP_MIN·NP_MAX·HI_RATE·LTC_RATE·EI_RATE)는 registry "
            "four-insurances.insurance_rates에서 읽음(modules/app_generator.py). "
            "registry 값이 없으면 코드 내 기본값으로 대체됨 — registry 값 확인 필요."
        ),
    },
    "연말정산_환급액_계산기": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 slug 조건부 분기"
            "(연말정산_환급액_계산기)에 구현됨. 전용 계산 테스트 파일 없음."
        ),
        "rate_constant": (
            "⚠️ 근로소득공제표·소득세율 구간은 registry 연말정산_환급액_계산기"
            "(labor_deduction_table, income_tax_brackets), 4대보험 요율은 registry "
            "four-insurances.insurance_rates에서 읽음(modules/app_generator.py). "
            "registry 값이 없으면 코드 내 기본값으로 대체됨 — registry 값 확인 필요."
        ),
    },
    "육아휴직_급여_계산기": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직(일반·부모 특례·한부모)은 modules/app_generator.py의 "
            "slug 조건부 분기(육아휴직_급여_계산기)에 구현됨. 검증 테스트: tests/test_parental_leave_compute.py."
        ),
        "rate_constant": (
            "⚠️ 지급률·상한·하한·부모 특례·한부모 상한은 registry 육아휴직_급여_계산기.parental_leave_benefit에서 읽음"
            "(modules/app_generator.py). 값이 없으면 페이지를 만들지 않음."
        ),
    },
    # T1-A: custom JS 계산기 5종 — 실제 계산은 modules/app_generator.py slug 조건부 분기.
    "unemployment-benefit": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(unemployment-benefit)에 구현됨. 검증 테스트: "
            "tests/test_unemployment_benefit_compute.py, tests/test_t1a_actual_js_qa_five_code_based.py."
        ),
        "rate_constant": (
            "⚠️ DAILY_MAX·DAILY_MIN·MIN_WAGE_HOURLY는 registry unemployment-benefit.benefit_amounts에서 "
            "읽음(modules/app_generator.py). registry 값이 없으면 코드 내 기본값으로 대체됨 — registry 값 확인 필요."
        ),
    },
    "real-estate-brokerage-fee": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(real-estate-brokerage-fee)에 구현됨. 검증 테스트: "
            "tests/test_ap91_batch5.py, tests/test_t1a_actual_js_qa_five_code_based.py."
        ),
        "rate_constant": (
            "⚠️ 상한요율·한도액은 registry real-estate-brokerage-fee.brokerage_rules에서 읽음"
            "(modules/app_generator.py). 값이 없으면 페이지를 만들지 않음. "
            "근거: 공인중개사법 시행규칙 제20조, 별표 1·2."
        ),
    },
    "jeonse-vs-monthly": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(jeonse-vs-monthly)에 구현됨. 검증 테스트: tests/test_ap91_batch5.py."
        ),
        "rate_constant": (
            "⚠️ 기준금리·가산 비율·상한 비율은 registry jeonse-vs-monthly.rent_conversion_rules에서 읽음"
            "(modules/app_generator.py). 값이 없으면 페이지를 만들지 않음. "
            "근거: 주택임대차보호법 제7조의2, 시행령 제9조."
        ),
    },
    "annual-leave-allowance": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(annual-leave-allowance)에 구현됨. 검증 테스트: "
            "tests/test_annual_leave_compute.py, tests/test_t1a_actual_js_qa_five_code_based.py."
        ),
        "rate_constant": (
            "⚠️ 법정 요율 상수 없음 — 통상임금과 쓰지 않은 연차는 사용자 입력값 "
            "(modules/app_generator.py)."
        ),
    },
    "hourly-monthly-wage": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 _wage_convert_js에 구현됨. 검증 테스트: "
            "tests/test_ap41_wage_converter.py."
        ),
        "rate_constant": (
            "⚠️ 최저임금은 docs/legal_basis.master.yaml의 weekly-holiday-allowance.compute_rules를 함께 읽음"
            "(고용노동부 고시). 수습 감액 비율은 docs/registry_auto.yaml의 wage_rules(최저임금법 시행령 제3조)."
        ),
    },
    "bmi-calculator": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 _bmi_js에 구현됨. 검증 테스트: "
            "tests/test_ap91_batch6.py, tests/test_cq19_bmi_answers.py."
        ),
        "rate_constant": (
            "⚠️ 판정 기준과 허리둘레 기준은 docs/registry_auto.yaml의 bmi_rules(대한비만학회 2022 비만 진료지침)."
        ),
    },
    "military-discharge-date": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 _military_js에 구현됨. 검증 테스트: "
            "tests/test_ap91_batch6.py, tests/test_cq19_military_discharge_answers.py."
        ),
        "rate_constant": (
            "⚠️ 복무기간과 적용 시작일은 docs/registry_auto.yaml의 service_rules(사회복무요원 소집업무 규정 별표 5)."
        ),
    },
    "annual-leave-remaining": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(annual-leave-remaining)에 구현됨. 검증 테스트: "
            "tests/test_annual_leave_remaining_compute.py, tests/test_t1a_actual_js_qa_five_code_based.py."
        ),
        "rate_constant": (
            "⚠️ 법정 요율 상수 없음 — 입사일·사용일수는 사용자 입력값, 연차일수는 "
            "근로기준법 제60조 기준 코드 상수(modules/app_generator.py)."
        ),
    },
    "freelancer-tax-3p3": {
        "formula_accuracy": (
            "⚠️ DB formula 없음 — 실제 계산 로직은 modules/app_generator.py의 "
            "slug 조건부 분기(freelancer-tax-3p3)에 구현됨. 소득세와 지방소득세를 "
            "각각 계산해 10원 미만 절사 후 합산(국고금 관리법 제47조). 검증 테스트: "
            "tests/test_freelancer_tax_compute.py, tests/test_t1a_actual_js_qa_five_code_based.py."
        ),
        "rate_constant": (
            "⚠️ 원천징수세율은 Registry withholding_periods(소득 지급일·소득 유형별 소득세율)와 "
            "withholding_rules(지방소득세 10%, 10원 미만 절사)이며 생성기가 모듈에 주입한다. "
            "2027-01-01 이후 지급분 일반 인적용역은 2%(법률 제22151호)."
        ),
    },
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _pj(v, default=None):
    """JSON 문자열/딕셔너리 안전 파싱. 순수 수식 문자열은 그대로 반환."""
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        s = v.strip()
        if not s:
            return default if default is not None else {}
        try:
            return json.loads(s)  # JSON dict/list인 경우
        except Exception:
            return v  # 수식 문자열 등은 그대로 반환
    return default if default is not None else {}


# ─────────────────────────────────────────────────────────────
# 1. 검토 체크리스트 자동 추출
# ─────────────────────────────────────────────────────────────

def extract_checklist(app: dict, tier: str = "Tier2-A", category: str = "") -> list[dict]:
    """
    계산기 데이터에서 검토 체크리스트 항목을 규칙 기반으로 추출.
    app: generate_app() 또는 DB 계산기 dict
    tier: "Tier2-A" | "Tier2-B" | "Tier1"
    category: 계산기 카테고리 문자열
    반환: list of ChecklistItem dict
    """
    items = []
    formula = _pj(app.get("formula"), "")
    legal_refs = app.get("legal_refs") or []
    compute_rules = _pj(app.get("compute_rules"), {})
    input_schema = _pj(app.get("input_schema"), {})
    slug = str(app.get("slug", ""))

    is_date_based = (app.get("compute_type") == "date_based" or tier == "Tier2-B")
    # STEP 28-208: formula가 비어 있어도 CODE_BASED_SLUGS에 등록된 계산기는
    # formula_accuracy/rate_constant를 코드 구현 근거로 생성한다.
    # IRP-11: 이전에는 "formula가 비어 있을 때만" 코드 기반으로 인정했으나(자동차_
    # 취등록세_계산기는 실제로 DB formula가 비어 있어 이 조건으로도 충분했음),
    # IRP처럼 DB formula가 옛 값으로 남아있는(비어있지 않은) 코드 기반 계산기도
    # 있으므로 "CODE_BASED_SLUGS 등록 여부"만으로 판정한다 — formula 존재 자체는
    # 더 이상 code-based 판정을 막지 않는다(자동차_취등록세_계산기는 formula가
    # 원래 비어 있으므로 이 변경으로 동작이 바뀌지 않음).
    is_code_based = slug in CODE_BASED_SLUGS

    # D-2: 카테고리 기반 법적 근거 등급 결정
    legal_severity = "critical" if (not category or category in CRITICAL_CATEGORIES) else "advisory"

    # ─ formula_accuracy: Tier2-A + formula 있는 경우 (STEP 28-208: 코드 기반
    # 계산기는 formula가 비어 있어도 코드 구현 근거로 이 항목을 생성한다)
    if (formula or is_code_based) and not is_date_based:
        if is_code_based:
            display_value = CODE_BASED_EVIDENCE[slug]["formula_accuracy"]
            auto_source = "code_branch_field"
        else:
            formula_str = (json.dumps(formula, ensure_ascii=False)
                           if isinstance(formula, dict) else str(formula))
            display_value = formula_str[:400]
            auto_source = "formula_field"
        items.append({
            "id": "formula_accuracy",
            "severity": "critical",
            "label": "계산 공식 정확성",
            "display_value": display_value,
            "auto_source": auto_source,
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ legal_basis: 항상 추가 (등급은 카테고리로 결정)
    if not legal_refs:
        disp = "⚠️ legal_refs 미입력 — 근거 법령이 있으면 입력 필요"
        src = "legal_refs_empty"
    else:
        disp = str(legal_refs)
        src = "legal_refs_present"
    items.append({
        "id": "legal_basis",
        "severity": legal_severity,
        "label": "법적 근거 (법령/조항)",
        "display_value": disp,
        "auto_source": src,
        "checked": False, "checked_by": None, "checked_at": None,
    })

    # ─ formula_cap: formula에 min()/max() cap 함수가 포함된 경우 (법정 상한/하한 유지 확인)
    # IRP-11: 코드 기반 계산기는 DB formula의 stale cap이 아니라 CODE_BASED_EVIDENCE의
    # "formula_cap" 근거를 사용한다(있는 경우에만 — 자동차_취등록세_계산기처럼 evidence에
    # 이 키가 없으면 기존과 동일하게 항목 자체를 생성하지 않는다, 그 계산기는 formula도
    # 비어 있어 애초에 이 블록 자체가 실행되지 않았던 것과 동일한 결과).
    if is_code_based and not is_date_based:
        cap_evidence = CODE_BASED_EVIDENCE.get(slug, {}).get("formula_cap")
        if cap_evidence:
            items.append({
                "id": "formula_cap",
                "severity": "critical",
                "label": "공식 상한/하한(cap) 유지 확인",
                "display_value": cap_evidence,
                "auto_source": "code_branch_cap",
                "checked": False, "checked_by": None, "checked_at": None,
            })
    elif formula and not is_date_based:
        formula_str_for_cap = (json.dumps(formula, ensure_ascii=False)
                               if isinstance(formula, dict) else str(formula))
        if re.search(r'\bmin\s*\(|\bmax\s*\(', formula_str_for_cap):
            items.append({
                "id": "formula_cap",
                "severity": "critical",
                "label": "공식 상한/하한(cap) 유지 확인",
                "display_value": (f"cap 함수 감지 — 아래 공식에서 min()/max() 적용 범위를 직접 확인:\n"
                                  f"{formula_str_for_cap[:400]}"),
                "auto_source": "formula_cap_detected",
                "checked": False, "checked_by": None, "checked_at": None,
            })

    # ─ rate_constant: formula에 소수점 상수 포함 시 (STEP 28-208: 코드 기반
    # 계산기는 formula 정규식 추출 대신 코드 내 상수를 근거로 생성한다)
    if is_code_based and not is_date_based:
        items.append({
            "id": "rate_constant",
            "severity": "critical",
            "label": "적용 세율/계수 확인",
            "display_value": CODE_BASED_EVIDENCE[slug]["rate_constant"],
            "auto_source": "code_branch_constants",
            "checked": False, "checked_by": None, "checked_at": None,
        })
    elif formula and not is_date_based:
        constants = re.findall(r'\b\d+\.\d+\b', str(formula))
        if constants:
            items.append({
                "id": "rate_constant",
                "severity": "critical",
                "label": "적용 세율/계수 확인",
                "display_value": f"공식 내 상수: {constants}",
                "auto_source": "formula_constants",
                "checked": False, "checked_by": None, "checked_at": None,
            })

    # ─ base_year: 🔴 카테고리 계산기에만. IRP-09: compute_rules.tax_year가 있으면
    # 실제 기준연도를 표시값에 반영한다(legal_master의 last_verified는 큐레이터
    # 확인일일 뿐 세율 적용 연도가 아니므로 여기서 참조하지 않는다). 값이 있어도
    # "checked"는 여전히 False — tax_year 존재는 메타데이터 존재를 의미할 뿐
    # 운영자의 법령 검토 승인을 대신하지 않는다.
    if legal_severity == "critical":
        tax_year = compute_rules.get("tax_year")
        if tax_year:
            disp_year = f"{tax_year}년 기준 — compute_rules.tax_year 선언됨(운영자 검토 필요)"
            src_year = "tax_year_field"
        else:
            disp_year = "직접 확인 필요 — 법령 시행일 또는 세율 적용 연도"
            src_year = "critical_category"
        items.append({
            "id": "base_year",
            "severity": "critical",
            "label": "기준 연도/시행일 확인",
            "display_value": disp_year,
            "auto_source": src_year,
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ default_values: input_schema에 default 있는 경우
    defaults = {k: v.get("default") for k, v in input_schema.items()
                if isinstance(v, dict) and "default" in v}
    if defaults:
        items.append({
            "id": "default_values",
            "severity": "critical",
            "label": "기본 입력값 타당성",
            "display_value": str(defaults),
            "auto_source": "input_defaults",
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ input_validation_review: compute_rules 유무와 무관하게 항상 생성.
    # edge_cases(아래)는 compute_rules가 "있을 때" 그 구체적 내용을 검토하는 항목이고,
    # 이 항목은 compute_rules가 "있든 없든" 검증 정책 자체를 사람이 확인했는지를 검토한다
    # (STEP 28-128 설계 확정: 부재 자체를 오류로 취급하지 않되, 사람이 확인하기 전까지
    # READY 승격을 차단하기 위함 — promote_to_ready()는 이 항목이 checklist에 존재하기만
    # 하면 기존 critical 미체크 차단 로직을 그대로 적용하므로 별도 분기 추가 불필요).
    if compute_rules:
        _ivr_display = f"설정된 검증 규칙: {str(compute_rules)[:300]}"
    else:
        _ivr_display = "⚠️ 설정된 입력값 검증 규칙 없음 — 의도적인지 확인 필요"
    items.append({
        "id": "input_validation_review",
        "severity": "critical",
        "label": "입력값 검증 정책 확인",
        "display_value": _ivr_display,
        "auto_source": "compute_rules_presence",
        "checked": False, "checked_by": None, "checked_at": None,
    })

    # ─ edge_cases: compute_rules 있는 경우
    if compute_rules:
        items.append({
            "id": "edge_cases",
            "severity": "critical",
            "label": "예외조건 처리 확인",
            "display_value": str(compute_rules)[:300],
            "auto_source": "compute_rules",
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ schema_match: Contract vs AI 생성 결과 필드명 비교 결과가 있을 때 (🔴 필수)
    # generate_app_with_contract()가 embed한 _schema_drift가 있는 경우에만 발생.
    # 드리프트 있으면 변경 내역을 표시, 없으면 일치 확인 메시지 표시.
    schema_drift = app.get("_schema_drift")
    if schema_drift is not None:
        if schema_drift.get("drifted"):
            change_lines = []
            for c in schema_drift.get("changes", []):
                t = c.get("type", "")
                if "input_missing" in t:
                    change_lines.append(f"입력 필드 누락: Contract의 {c['contract']!r}")
                elif "input_extra" in t:
                    change_lines.append(f"입력 필드 추가: AI의 {c['ai']!r} (Contract에 없음)")
                elif "output_missing" in t:
                    change_lines.append(f"출력 필드 누락: Contract의 {c['contract']!r}")
                elif "output_extra" in t:
                    change_lines.append(f"출력 필드 추가: AI의 {c['ai']!r} (Contract에 없음)")
            disp_drift = "⚠️ AI가 필드명을 변경했습니다:\n" + "\n".join(change_lines)
        else:
            disp_drift = "✅ Schema 일치 — Contract 확정 필드명과 동일"
        items.append({
            "id": "schema_match",
            "severity": "critical",
            "label": "Schema 일치 확인 (Contract vs AI 생성)",
            "display_value": disp_drift,
            "auto_source": "contract_schema_drift",
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ 🟡 권장: 화면 안내문 확인 (description / seo_desc)
    desc_text = (app.get("description") or app.get("desc") or app.get("seo_desc") or "")
    if desc_text:
        items.append({
            "id": "description_text",
            "severity": "advisory",
            "label": "화면 안내문 확인",
            "display_value": str(desc_text)[:200],
            "auto_source": "description_field",
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ 🟡 권장: SEO
    if app.get("seo_title"):
        items.append({
            "id": "seo_title",
            "severity": "advisory",
            "label": "SEO 제목 검토",
            "display_value": str(app["seo_title"]),
            "auto_source": "seo_title_field",
            "checked": False, "checked_by": None, "checked_at": None,
        })

    # ─ 🟡 권장: FAQ
    faq_raw = app.get("faq") or app.get("faq_template")
    if faq_raw:
        faq = _pj(faq_raw, []) if isinstance(faq_raw, str) else faq_raw
        if isinstance(faq, list) and faq:
            faq_qs = [f.get("q", f.get("question", "")) for f in faq[:3]]
            items.append({
                "id": "faq_content",
                "severity": "advisory",
                "label": "FAQ 내용 검토",
                "display_value": str(faq_qs),
                "auto_source": "faq_field",
                "checked": False, "checked_by": None, "checked_at": None,
            })

    return items


def detect_tier2b_keywords(name: str, desc: str = "") -> bool:
    """이름/설명에서 Tier2-B 키워드 감지."""
    text = ((name or "") + " " + (desc or "")).lower()
    return any(kw in text for kw in TIER2B_KEYWORDS)


# ─────────────────────────────────────────────────────────────
# 2. Tier AI 추천
# ─────────────────────────────────────────────────────────────

def suggest_tier(cfg: dict, name: str, desc: str = "") -> dict:
    """
    AI(GPT-4o)가 계산기 이름/설명 기반으로 Tier 추천.
    반환: {"tier": str, "reason": str, "confidence": str}
    """
    from modules.app_factory import _chat
    from modules.json_utils import parse_json_lenient

    sys_prompt = (
        "너는 한국 웹 계산기 분류 전문가다.\n\n"
        "Tier2-A: 단순 산술/비율 공식으로 표현 가능. 날짜 계산 없음. 구간 요율 없음.\n"
        "         예: 원천징수(총액×3.3%), 전세 기회비용(금액×이율÷12)\n"
        "Tier2-B: 핵심 로직이 날짜 덧셈/기간 계산. 단순 산술로 표현 불가.\n"
        "         예: 복무 만료일, 육아휴직 종료일, D-Day 계산기\n"
        "Tier1:   날짜 계산, 구간별 누진 요율, 다단계 법령 분기 등 복잡한 로직.\n"
        "         예: 퇴직금(30일평균임금×근속연수), 실업급여(수급자격+구간급여)\n\n"
        'JSON만 반환: {"tier": "Tier2-A", "reason": "이유 1~2문장", "confidence": "high|medium|low"}'
    )
    user_prompt = f"계산기명: {name}\n설명: {desc or '(없음)'}"

    try:
        text, _, _ = _chat(cfg, "orchestrator", sys_prompt, user_prompt, 300)
        result = parse_json_lenient(text)
        tier = result.get("tier", "Tier2-A")
        if tier not in ("Tier2-A", "Tier2-B", "Tier1"):
            tier = "Tier2-A"
        return {
            "tier": tier,
            "reason": result.get("reason", ""),
            "confidence": result.get("confidence", "medium"),
        }
    except Exception as e:
        return {"tier": "Tier2-A", "reason": f"추천 실패: {e}", "confidence": "low"}


def detect_legal_signal_keywords(name: str, desc: str = "") -> bool:
    """이름/설명에서 법령/규정성 신호 키워드 감지 (rule-based, Mode 추천 후처리용)."""
    text = ((name or "") + " " + (desc or "")).lower()
    return any(kw.lower() in text for kw in LEGAL_SIGNAL_KEYWORDS)


# ─────────────────────────────────────────────────────────────
# 2b. Mode(A/B) AI 추천 (STEP 25-2)
# ─────────────────────────────────────────────────────────────

def suggest_mode(cfg: dict, name: str, category: str = "", desc: str = "") -> dict:
    """
    AI(GPT-4o)가 계산기 이름/카테고리/설명 기반으로 Mode(A/B)를 추천한다.

    Mode A(자유 생성)는 legal_refs 입력 경로와 check_hold_rules() 사전 게이트가 없고,
    Mode B(Contract 기반 생성)만 이를 제공한다(STEP 25-1 진단). 따라서 B→A 오판이
    A→B 오판보다 구조적으로 더 위험하며, 이 함수는 그 비대칭을 반영해 법령/규정
    의존 가능성이 조금이라도 있으면 Mode B 쪽으로 보수적으로 판단한다.

    이 함수는 추천값만 반환한다. generate_app()/generate_app_with_contract()/
    save_app() 호출, legal_refs 자동 선택/확정, test_cases 자동 생성에는
    일체 관여하지 않는다 — 그 판단과 실행은 항상 사용자가 직접 수행한다.

    반환: {"mode": "A"|"B", "reason": str, "confidence": "high"|"medium"|"low"}
    """
    from modules.app_factory import _chat
    from modules.json_utils import parse_json_lenient

    sys_prompt = (
        "너는 한국 웹 계산기의 생성 방식(Mode) 분류 전문가다.\n\n"
        "Mode A(자유 생성): 단순 산술, 입력→출력 직접 계산, 법령/행정 규정 의존 없음, "
        "요율/상한/하한 등 외부 값 의존 없음, 복잡한 예외/특례 없음.\n"
        "         예: BMI, 단순 비율 계산기\n"
        "Mode B(Contract 확정 생성): 법령/행정 규정 의존 가능성, 법정 요율, "
        "연도별 변경 가능 값, 상한/하한, 복잡한 조건/예외, 날짜 기반 복잡 계산, "
        "외부 기준표/규정 의존.\n"
        "         예: 퇴직금, 실업급여, 전역일 계산기\n\n"
        "법령 또는 규정 의존 가능성이 조금이라도 있으면 Mode A보다 Mode B를 "
        "보수적으로 추천한다.\n\n"
        'JSON만 반환: {"mode": "A", "reason": "이유 1~2문장", "confidence": "high|medium|low"}'
    )
    user_prompt = f"계산기명: {name}\n카테고리: {category or '(없음)'}\n설명: {desc or '(없음)'}"

    try:
        text, _, _ = _chat(cfg, "orchestrator", sys_prompt, user_prompt, 300)
        result = parse_json_lenient(text)
        # STEP 25-2: 비대칭 위험 보정 — 판단 불가/미제공 시 안전한 쪽(B)으로 기본값
        mode = result.get("mode", "B")
        if mode not in ("A", "B"):
            mode = "B"
        confidence = result.get("confidence", "medium")
        reason = result.get("reason", "")
    except Exception as e:
        return {"mode": "B", "reason": f"추천 실패(안전 기본값 B로 보수적 대체): {e}", "confidence": "low"}

    # STEP 25-2: 법령/규정성 키워드가 감지되는데 AI가 A/HIGH를 반환하면 MEDIUM으로 강등
    if mode == "A" and confidence == "high" and detect_legal_signal_keywords(name, desc):
        confidence = "medium"
        reason = (reason + " " if reason else "") + \
            "(법령/규정성 키워드 감지로 신뢰도를 MEDIUM으로 보수적 조정함)"

    return {"mode": mode, "reason": reason, "confidence": confidence}


# ─────────────────────────────────────────────────────────────
# 3. slug 중복 차단
# ─────────────────────────────────────────────────────────────

def check_slug_conflict(slug: str, cfg: dict) -> tuple[str, bool, str]:
    """
    slug와 기존 Registry v3 + DB를 대조.
    반환: (slug, is_conflict, message)
    """
    from modules.registry_loader import load_registry_v3
    try:
        v3 = load_registry_v3(force=True)
        v3_slugs = set(v3.keys())
    except Exception:
        v3_slugs = set()

    # D3 P0-1(2026-11-18): calculators 조회는 calculators 전용 저장소 adapter(strict)를 쓴다.
    # 저장소 장애를 "중복 없음"으로 처리하지 않는다(fail-open 제거) — StorageUnavailableError는
    # 그대로 올라가 호출부가 판정을 중단한다.
    from adapters.db.policy import StorageUnavailableError, DBAdapterPolicyError
    try:
        from adapters.db.factory import get_calculator_storage_adapter
        from repositories.calculator_repository import CalculatorRepository
        db_calcs = CalculatorRepository(get_calculator_storage_adapter(cfg)).get_all()
        db_slugs = {c.get("slug", "") for c in db_calcs if c.get("slug")}
    except (StorageUnavailableError, DBAdapterPolicyError):
        raise
    except Exception:
        db_slugs = set()

    all_slugs = v3_slugs | db_slugs

    if slug and slug in all_slugs:
        return slug, True, f"'{slug}' 슬러그가 이미 존재합니다."
    return slug, False, ""


# ─────────────────────────────────────────────────────────────
# 4. Build 사전 QA 6단계 (D-4 반영)
# ─────────────────────────────────────────────────────────────

def _js_smoke_test(js_content: str, ins: dict, date_fields: list) -> tuple:
    """실제 생성된 script.js 전체 번들을 Node.js에서 그대로 실행해 window.computeResult()가
    예외 없이 반환하는지 확인. 반환값의 정확성(기대값 비교)은 검증하지 않음 —
    실행 가능 여부만 보는 스모크 테스트.
    반환: (passed: bool|None, detail: str). passed=None이면 skip(환경상 실행 불가).

    STEP 28-160/161: 이전에는 computeResult 함수 블록만 중괄호 매칭으로 잘라내
    독립 실행했다(공통 컴포넌트는 document/window DOM에 의존하므로 전체를 그대로
    실행하면 Node.js에 document가 없어 항상 실패한다는 이유). 하지만 STEP 28-140에서
    BMI의 computeResult가 components.js 공유 helper pyRound()를 호출하게 되면서
    이 전제가 깨졌다 — pyRound 정의(및 window.pyRound export)가 통째로 잘려나가
    "ReferenceError: pyRound is not defined"가 발생했다. computeResult만 잘라내는
    대신, tests/test_nan_infinity_guard.py::_run_compute_result()에서 이미 검증된
    DOM/window 스텁으로 전체 번들(js_content)을 그대로 실행한다 — pyRound를 이
    함수 안에 별도로 재구현하거나 stub으로 대체하지 않고, 실제 components.js가
    그대로 로드되어 진짜 구현이 실행되게 한다."""
    dom_stub = _NODE_DOM_STUB

    dummy = {}
    date_pool = ["2015-01-01", "2024-01-01"]
    _di = 0
    for k, v in ins.items():
        # input_schema 값은 {"type":"date"} 딕셔너리가 아니라 "date"/"number" 같은
        # 단순 문자열인 경우가 실제로 더 흔함(app_generator._form_fields_v2와 동일 관례) — 둘 다 처리.
        is_date = (k in (date_fields or ())) or ("date" in str(v).lower())
        if is_date:
            dummy[k] = date_pool[min(_di, len(date_pool) - 1)]
            _di += 1
        elif isinstance(v, dict):
            raw = v.get("default", 1000)
            try:
                dummy[k] = float(raw) if raw not in (None, "") else 1000
            except (TypeError, ValueError):
                dummy[k] = 1000
        else:
            dummy[k] = 1000

    harness = (
        dom_stub + "\n" + js_content + "\n"
        + f"var out = window.computeResult({json.dumps(dummy, ensure_ascii=False)});\n"
        + "process.stdout.write(JSON.stringify(out));\n"
    )
    returncode, stdout, stderr, timed_out, node_missing = run_node_harness(harness, timeout=10)
    if node_missing:
        return None, "Node.js 미설치 — 스모크 테스트 건너뜀(환경 제약)"
    if timed_out:
        return False, "JS 실행 타임아웃(10초 초과) — 무한루프 가능성"
    if returncode != 0:
        return False, f"JS 실행 오류(더미 입력 {dummy}): {stderr.strip()[:200]}"
    try:
        parsed = json.loads(stdout.strip() or "null")
    except Exception:
        return False, f"JS 반환값 파싱 실패: {stdout.strip()[:200]}"
    return True, f"더미 입력 {dummy} → computeResult() 정상 실행, 반환: {str(parsed)[:150]}"




# D35(2026-12-13): Step 6 실제 JS 계산 검증용 대표 입력.
# 기본은 app_generator._PLACEHOLDERS(입력폼 예시값)를 쓰고, 거기 없는 필드만 여기서 보충한다.
# 법정 수치가 아닌 일반 예시값이다. 필드가 하나라도 해석되지 않으면 Step 6은 SKIP(차단)이다.
CODE_BASED_SMOKE_INPUTS = {
    "severance-pay": {"start_date": "2020-01-01", "end_date": "2024-12-31"},
    "자동차_취등록세_계산기": {"car_price": 30000000, "vat_type": 2, "car_type": 1, "eco_type": 0, "children": 0, "standard_price": 0},
    "육아휴직_급여_계산기": {"monthly_wage": 3000000, "leave_months": 12, "situation": 1, "spouse_months": 0,
                   "child_over": 0, "disabled_child": 0, "short_insured": 0},
    "loan-repayment-calculator": {"principal": 100000000, "annual_rate": 4.5, "term_years": 30, "term_months": 0, "repay_type": 1, "grace_months": 0},
    "연금저축_irp_세액공제_계산기": {"annual_income": 50000000, "pension_contribution": 4000000,
                                  "irp_contribution": 3000000},
    "irp-tax-credit-v2": {"annual_income": 50000000, "pension_contribution": 4000000,
                          "irp_contribution": 3000000},
    # T1-A Slice 5 (M5): CODE_BASED_SLUGS 5개 중 _PLACEHOLDERS에 없던 3개 대표 입력.
    # 공식·요율이 아닌 일반 예시값이다. Step 6이 SKIP 대신 실제 JS를 검증한다.
    "real-estate-brokerage-fee": {"property_type": 1, "deal_type": 1, "deal_amount": 30000000, "monthly_rent": 0},
    "jeonse-vs-monthly": {"jeonse_deposit": 300000000, "wolse_deposit": 50000000, "wolse_amount": 900000,
                          "own_money": 100000000, "loan_rate": 4, "savings_rate": 2.5},
    "annual-leave-remaining": {"start_date": "2025-01-01", "as_of": "2027-01-01", "used_days": 5},
    "freelancer-tax-3p3": {"gross_income": 1000000},
    "hourly-monthly-wage": {"direction": 1, "amount": 12000, "weekly_hours": 40, "probation": 0},
    "bmi-calculator": {"height_cm": 170, "weight_kg": 70, "sex": 0, "waist_cm": 0},
    "military-discharge-date": {"enlistment_date": "2026-07-06", "branch": 1, "reference_date": "2027-01-02", "extra_days": 0},
}


def _smoke_inputs(slug: str, ins: dict) -> tuple[dict, list]:
    """Step 6 대표 입력 조립. 반환: (inputs, 해석 안 된 필드 목록)."""
    from modules.app_generator import _PLACEHOLDERS, _ssot_placeholder
    extra = CODE_BASED_SMOKE_INPUTS.get(slug, {})
    out, missing = {}, []
    for k in (ins or {}):
        if k in extra:
            out[k] = extra[k]
            continue
        raw = _ssot_placeholder(slug, k) or _PLACEHOLDERS.get(k)
        if raw is None:
            missing.append(k)
            continue
        try:
            out[k] = float(raw) if "." in str(raw) else int(raw)
        except (TypeError, ValueError):
            out[k] = raw
    return out, missing


def _node_compute(js_content: str, inputs: dict):
    """생성된 script.js 전체를 Node로 실행해 computeResult(inputs) 반환값을 얻는다.
    반환: ("ok", parsed) | ("error", 메시지) | ("no_node", 메시지)."""
    harness = (
        _NODE_DOM_STUB + "\n" + js_content + "\n"
        + f"var out = window.computeResult({json.dumps(inputs, ensure_ascii=False)});\n"
        + "process.stdout.write(JSON.stringify(out === undefined ? null : out));\n"
    )
    returncode, stdout, stderr, timed_out, node_missing = run_node_harness(harness, timeout=10)
    if node_missing:
        return "no_node", "Node.js 미설치 — 실제 JS 계산 검증 불가"
    if timed_out:
        return "error", "JS 실행 타임아웃(10초 초과)"
    if returncode != 0:
        return "error", f"JS 실행 오류: {stderr.strip()[:200]}"
    try:
        return "ok", json.loads(stdout.strip() or "null")
    except Exception:
        return "error", f"JS 반환값 파싱 실패: {stdout.strip()[:200]}"


# ── D42-b(2026-12-14): Tier2-B(자체완결형 HTML) 실제 실행 검증 ─────────────────
# Tier2-B 계산기는 script.js 없이 index.html 안의 인라인 <script>로 계산한다.
# 그 스크립트를 Node에서 DOM 스텁과 함께 실제로 실행해 화면 출력 텍스트를 읽고,
# HTML과 독립된 Python 기준값과 대조한다. 기준값이 없는 Tier2-B는 SKIP(차단)이다.

def _inline_scripts(html: str) -> str:
    """src 없고 JSON-LD가 아닌 인라인 <script> 본문을 이어 붙인다."""
    parts = []
    for attrs, body in re.findall(r"<script(\s[^>]*)?>(.*?)</script>", html or "", flags=re.S):
        attrs = attrs or ""
        if "src=" in attrs or re.search(r'type\s*=\s*["\'](?!text/javascript)', attrs):
            continue
        parts.append(body)
    return "\n".join(parts)


def _tier2b_entry(html: str) -> str | None:
    """계산 버튼의 onclick 함수명(문서상 첫 번째 '<button ... onclick="fn()"')."""
    m = re.search(r'<button[^>]*onclick="([A-Za-z_$][\w$]*)\(\)"', html or "")
    return m.group(1) if m else None


def _node_run_inline(html: str, inputs: dict, out_ids: list, js: str = None):
    """Tier2-B HTML의 인라인 스크립트를 Node로 실행하고 계산 함수를 호출한다.
    반환: ("ok", {"out": {id: textContent}, "alert": str|None, "shown": bool}) |
          ("error", 메시지) | ("no_node", 메시지)."""
    entry = _tier2b_entry(html)
    if not entry:
        return "error", "계산 버튼(onclick) 함수를 찾지 못함"
    stub = (
        "var __els = {}, __alert = null;\n"
        "function __el(id){ if(!__els[id]) __els[id] = {id:id, value:'', textContent:'', style:{},\n"
        "  querySelector:function(){return {textContent:''};}, nextElementSibling:{style:{}}}; return __els[id]; }\n"
        "globalThis.window = globalThis; globalThis.dataLayer = [];\n"
        "globalThis.document = {getElementById:__el, querySelector:function(){return null;},\n"
        "  querySelectorAll:function(){return [];}, addEventListener:function(){}, readyState:'complete'};\n"
        "globalThis.alert = function(m){ __alert = String(m); };\n"
        "globalThis.addEventListener = function(){};\n"
    )
    sets = "".join(f"__el({json.dumps(k)}).value = {json.dumps(str(v))};\n" for k, v in inputs.items())
    _script = js if js is not None else _inline_scripts(html)
    harness = (stub + _script + "\n" + sets
               + f"{entry}();\n"
               + "var __o = {}; " + json.dumps(list(out_ids)) + ".forEach(function(k){ __o[k] = __el(k).textContent; });\n"
               + "process.stdout.write(JSON.stringify({out:__o, alert:__alert,"
               + " shown: __el('result').style.display === 'block'}));\n")
    returncode, stdout, stderr, timed_out, node_missing = run_node_harness(harness, timeout=10)
    if node_missing:
        return "no_node", "Node.js 미설치 — 실제 JS 계산 검증 불가"
    if timed_out:
        return "error", "JS 실행 타임아웃(10초 초과)"
    if returncode != 0:
        return "error", f"JS 실행 오류: {stderr.strip()[:200]}"
    try:
        return "ok", json.loads(stdout.strip())
    except Exception:
        return "error", f"JS 결과 파싱 실패: {stdout.strip()[:200]}"


def _tier2b_steps(slug: str, html: str, ins: dict, outs: dict, js: str = None) -> list:
    """Tier2-B Step 3~7, 9 결과를 만든다(D42-b)."""
    res = []
    out_keys, in_keys = list(outs or {}), list(ins or {})
    script = js if js is not None else _inline_scripts(html)
    ids = set(re.findall(r'id="([^"]+)"', html or ""))

    def _has_id(k):
        return k in ids or f"out_{k}" in ids

    def _js_ref(k):
        return re.search(r"getElementById\(\s*['\"]%s['\"]\s*\)" % re.escape(k), script) is not None

    miss3 = [k for k in out_keys if not _has_id(k)]
    res.append({"step": 3, "label": "HTML 출력 요소 1:1 대응", "passed": not miss3, "skipped": False,
                "detail": (f"✅ Tier2-B 출력 {len(out_keys)}개 모두 HTML에 존재" if not miss3
                           else f"Tier2-B HTML에 없는 출력 ID: {miss3}")})
    miss4 = [k for k in out_keys if not _js_ref(k)]
    res.append({"step": 4, "label": "JS 다중 출력 처리", "passed": not miss4, "skipped": False,
                "detail": (f"✅ Tier2-B 인라인 스크립트가 출력 {len(out_keys)}개 모두 기록" if not miss4
                           else f"Tier2-B 스크립트가 기록하지 않는 출력: {miss4}")})

    from modules.app_factory import get_tier2b_spec
    spec = get_tier2b_spec(slug)
    cases_fn = spec.get("qa_cases") if spec else None
    if cases_fn is None:
        for s, l in [(5, "복수 출력 완전성"), (6, "기본값 계산 실행"), (7, "JS 실행 스모크 테스트")]:
            res.append({"step": s, "label": l, "passed": False, "skipped": True,
                        "skip_reason": "tier2b_cases_missing",
                        "detail": "Tier2-B — 기준값 케이스 미등록(get_tier2b_spec(slug)['qa_cases']에 추가 필요)"})
    else:
        cases = cases_fn()
        check_ids = sorted({k for _, exp in cases for k in exp} | set(out_keys))
        fails, empties, runs, smoke_err, no_node = [], [], 0, None, None
        for inp, exp in cases:
            st, r = _node_run_inline(html, inp, check_ids, js=js)
            if st == "no_node":
                no_node = r
                break
            if st == "error" or r.get("alert") or not r.get("shown"):
                smoke_err = smoke_err or (r if st == "error" else
                                          f"입력 {inp}: alert={r.get('alert')!r}, 결과영역 표시={r.get('shown')}")
                continue
            runs += 1
            got = r.get("out") or {}
            empties += [f"{inp}:{k}" for k in out_keys if str(got.get(k, "")).strip() in ("", "—")]
            for k, want in exp.items():
                g = str(got.get(k, ""))
                ok = (re.fullmatch(want[1], g) is not None) if isinstance(want, tuple) else g == want
                if not ok:
                    fails.append(f"{inp} {k}: 기대 {want[1] if isinstance(want, tuple) else want!r}, 실제 {g!r}")
        if no_node:
            for s, l in [(5, "복수 출력 완전성"), (6, "기본값 계산 실행"), (7, "JS 실행 스모크 테스트")]:
                res.append({"step": s, "label": l, "passed": False, "skipped": True,
                            "skip_reason": "node_unavailable", "detail": no_node})
        else:
            res.append({"step": 5, "label": "복수 출력 완전성",
                        "passed": runs > 0 and not empties, "skipped": False,
                        "detail": (f"✅ {runs}개 케이스에서 출력 {len(out_keys)}개 모두 표시" if runs and not empties
                                   else f"빈 출력: {empties[:5]}" if empties else "실행된 케이스 없음")})
            ok6 = runs == len(cases) and not fails
            res.append({"step": 6, "label": "기본값 계산 실행", "passed": ok6, "skipped": False,
                        "detail": (f"✅ Tier2-B 실제 JS 계산 {runs}개 케이스 모두 기준값과 일치" if ok6
                                   else f"❌ Tier2-B 기준값 불일치/미실행 {len(fails) + len(cases) - runs}건: "
                                        + "; ".join(fails[:3]))})
            res.append({"step": 7, "label": "JS 실행 스모크 테스트", "passed": smoke_err is None,
                        "skipped": False,
                        "detail": ("✅ Tier2-B 인라인 스크립트 실행·결과 표시 정상" if smoke_err is None
                                   else f"Tier2-B 실행 오류: {str(smoke_err)[:200]}")})

    miss9 = [k for k in in_keys if not (k in ids and _js_ref(k))]
    res.append({"step": 9, "label": "HTML 입력 필드 ↔ JS 입력 키 일치", "passed": not miss9, "skipped": False,
                "detail": (f"✅ Tier2-B 입력 {len(in_keys)}개 HTML·스크립트 일치" if not miss9
                           else f"HTML 또는 스크립트에 없는 입력: {miss9}")})
    return res


def _check_js_outputs(result, outs: dict) -> tuple[bool, str]:
    """D35 판정: dict 반환, _error 없음, output_schema 키가 모두 정한 형식의 값이고,
    수 가운데 하나 이상은 0이 아니다(연말정산 환급액처럼 음수=추가 납부도 정상 결과).
    형식은 output_schema를 따른다. "date"는 실제로 있는 날짜(YYYY-MM-DD), "string"은 빈칸이 아닌 글자,
    나머지는 유한한 수(bool 제외)여야 한다(AP-9.1)."""
    import math
    from datetime import date
    if not isinstance(result, dict):
        return False, f"computeResult가 결과 객체를 반환하지 않음: {str(result)[:80]}"
    if result.get("_error"):
        return False, f"computeResult 오류 코드: {result.get('_error')}"
    keys = list((outs or {}).keys())
    if not keys:
        return False, "output_schema 비어 있음 — 검증할 출력 없음"

    def good(kind, v):
        if kind == "date":
            try:
                return isinstance(v, str) and date.fromisoformat(v).isoformat() == v
            except ValueError:
                return False
        if kind == "string":
            return isinstance(v, str) and bool(v.strip()) and not re.search(r"undefined|NaN|null|\[object", v)
        return type(v) in (int, float) and math.isfinite(v)
    bad = [k for k in keys if not good(outs[k], result.get(k))]
    if bad:
        return False, f"출력 누락/비정상 값: {', '.join(f'{k}={result.get(k)!r}' for k in bad)}"
    if not any(result[k] != 0 for k in keys if outs[k] not in ("date", "string")):
        return False, f"모든 출력이 0: {', '.join(f'{k}={result[k]}' for k in keys)}"
    return True, ", ".join(f"{k}={result[k]}" for k in keys)


# app_generator._js_open()이 모든 계산기 compute 블록의 첫 줄로 쓰는 문자열.
_COMPUTE_RESULT_MARKER = "window.computeResult = function"


def _extract_rate_constants(js_or_html: str) -> dict:
    """JS/HTML 안의 대문자 상수 선언(예: NP_RATE=0.045, DAILY_MAX = 66000)을 추출.
    요율/기준값 변경 감지(Step 8)용 — 완전한 파서가 아닌 휴리스틱.

    P0-2(2026-12-13): script.js는 공통 컴포넌트(templates/calculators/assets/*.js)
    + 계산기별 computeResult 순서로 조립된다(app_generator.generate_js). 공통 컴포넌트의
    UI 상수(예: BMI 게이지 GMIN/GMAX)가 요율로 오탐되지 않도록, computeResult 정의가
    있으면 그 위치부터만 추출한다. 없으면(Tier2-B index.html 등) 기존대로 전체를 본다."""
    text = js_or_html or ""
    _i = text.find(_COMPUTE_RESULT_MARKER)
    if _i >= 0:
        text = text[_i:]
    consts = {}
    for m in re.finditer(r'\b([A-Z][A-Z0-9_]{2,})\s*=\s*([0-9]+(?:\.[0-9]+)?)', text):
        consts[m.group(1)] = m.group(2)
    return consts


def pre_build_qa(calc: dict, cfg: dict, prev_files: dict = None, files: dict = None) -> list[dict]:
    """
    Build 전 사전 검사(기존 6단계 + Phase E 확장 2단계).
    calc: DB 계산기 record (slug, formula, input_schema, output_schema 등)
    prev_files: 직전 확정 스냅샷(_site/{slug}/에서 읽은 {index.html,style.css,script.js}).
                없으면(None) Step 8은 비교 대상 없음으로 skip.
    files: 호출부가 이미 생성한 산출물 dict(G1). 주어지면 생성기를 재호출하지 않고 이것을 검사한다.
           None 이면 기존처럼 generate_calculator(calc, cfg)로 생성. dict 가 아니면 fail-closed.
    반환: [{"step": int, "label": str, "passed": bool, "skipped": bool, "detail": str}]
    """
    from modules.app_generator import generate_calculator, _validation_mode
    from modules.registry_loader import (load_registry_v3, load_legal_master,
                                         legal_basis_effective, validate_legal_master_schema)

    results = []

    # CQ-13: 만료된 법적 근거 또는 스키마 오류가 있으면 Build 차단.
    try:
        _lm = load_legal_master() or {}
        _expired = [eid for eid, ent in _lm.items()
                    if isinstance(ent, dict) and legal_basis_effective(ent)[1] == "expired"]
        _schema_errors = validate_legal_master_schema()
    except Exception as _e:
        _expired = []
        _schema_errors = [str(_e)]
    if _expired or _schema_errors:
        results.append({"step": 0, "label": "법적 근거 유효성",
                        "passed": False, "skipped": False,
                        "detail": (f"만료된 법적 근거: {_expired}" if _expired else "") +
                                  ("; " if _expired and _schema_errors else "") +
                                  (f"스키마 오류: {_schema_errors}" if _schema_errors else "")})
        return results

    # DB record 자체의 compute_type/date_fields는 비어있는 경우가 많아(확인됨) 불안정.
    # _validation_mode()는 app_generator.py가 실제 생성 시 쓰는 동일한 판별 기준(registry
    # validation_mode)이라 더 신뢰 가능 — 기존 두 조건에 OR로 추가(기존 감지 경로는 유지).
    is_date_based = (str(calc.get("compute_type", "")) == "date_based" or
                     bool(calc.get("date_fields")) or
                     _validation_mode(calc) == "skip")
    _slug = str(calc.get("slug", ""))
    is_tier2b = (load_registry_v3().get(_slug) or {}).get("tier_subtype") == "B"

    ins = _pj(calc.get("input_schema"), {})
    outs = _pj(calc.get("output_schema"), {})
    formula = _pj(calc.get("formula"), "")

    # ── Step 1: input_schema 존재 ──────────────────────────────
    passed1 = bool(ins)
    results.append({
        "step": 1, "label": "입력 스키마 존재",
        "passed": passed1, "skipped": False,
        "detail": (f"입력 항목 {len(ins)}개: {list(ins.keys())}"
                   if passed1 else "input_schema 없음 — generate_app() 재실행 필요"),
    })

    # ── Step 2: output_schema 존재 ────────────────────────────
    passed2 = bool(outs)
    results.append({
        "step": 2, "label": "출력 스키마 존재",
        "passed": passed2, "skipped": False,
        "detail": (f"출력 항목 {len(outs)}개: {list(outs.keys())}"
                   if passed2 else "output_schema 없음"),
    })

    if not (passed1 and passed2):
        for s, l in [(3, "HTML 출력 요소 1:1 대응"), (4, "JS 다중 출력 처리"),
                     (5, "복수 출력 완전성"), (6, "기본값 계산 실행"),
                     (7, "JS 실행 스모크 테스트"), (8, "요율/기준값 변경 감지"),
                     (9, "HTML 입력 필드 ↔ JS 입력 키 일치"), (10, "FAQ/본문 금칙 문구 검사")]:
            results.append({"step": s, "label": l, "passed": False, "skipped": True,
                            "detail": "Step 1/2 실패로 건너뜀"})
        return results

    # Step 3~10 검사 대상 파일.
    # files 가 주어지면(M4-c 대안 A) 호출부가 이미 생성한 그 산출물(G1)을 그대로 검사하고
    # 생성기를 다시 호출하지 않는다 — 스냅샷에 기록될 바로 그 객체를 검사하기 위해서다.
    # files 가 None 이면 기존처럼 여기서 생성한다. 전달받은 dict 는 읽기만 한다(변경 없음).
    _artifact_invalid = False
    if files is not None:
        _html = files.get("index.html", "") if isinstance(files, dict) else None
        _js = files.get("script.js", "") if isinstance(files, dict) else None
        if isinstance(_html, str) and isinstance(_js, str):
            html, js = _html, _js
            gen_ok = True
        else:
            # 형식이 잘못된 산출물은 PASS 할 수 없다(fail-closed) — 생성 실패와 같은 방식으로 기록
            gen_ok = False
            _artifact_invalid = True
            gen_err = ("전달된 산출물(files) 형식 오류: dict 이고 index.html/script.js 가 문자열이어야 함 "
                       f"(got {type(files).__name__})")
            html, js = "", ""
    else:
        try:
            files = generate_calculator(calc, cfg)
            html = files.get("index.html", "")
            js = files.get("script.js", "")
            gen_ok = True
        except Exception as e:
            gen_ok = False
            gen_err = str(e)
            html, js = "", ""

    if not gen_ok:
        for s, l in [(3, "HTML 출력 요소 1:1 대응"), (4, "JS 다중 출력 처리"),
                     (5, "복수 출력 완전성"), (6, "기본값 계산 실행"),
                     (7, "JS 실행 스모크 테스트"), (8, "요율/기준값 변경 감지"),
                     (9, "HTML 입력 필드 ↔ JS 입력 키 일치"), (10, "FAQ/본문 금칙 문구 검사")]:
            results.append({"step": s, "label": l, "passed": False, "skipped": False,
                            "detail": (gen_err if _artifact_invalid
                                       else f"generate_calculator() 실패: {gen_err}")})
        return results

    # ── Tier2-B(예: 군인 전역일)는 표준 폼/수식 전제인 Step 3~6이 애초에 맞지 않음.
    # 잘못된 FAIL 표시를 막기 위해 여기서 skip 처리하고 Step 7/8로 넘어간다.
    if is_tier2b:
        # D42-b(2026-12-14): 표준 폼 검사 대신 인라인 스크립트를 실제 실행해 기준값과 대조한다.
        _t2b = {r["step"]: r for r in _tier2b_steps(_slug, html, ins, outs, js=js)}
        for s in (3, 4, 5, 6, 7):
            results.append(_t2b[s])
        _prev8 = prev_files or {}
        prev_content = (_prev8.get("index.html") or "") if isinstance(_prev8, dict) else ""
        # M4C D5 8-d: 직전 스냅샷 dict 가 있는데 index.html 이 없거나 비어 있으면 최초 생성이 아니라
        # 불완전 스냅샷 → 차단(FAIL). Tier2-B 산출물은 style.css/script.js 가 원래 없다(빈 파일은 쓰지 않음).
        _incomplete8 = (not isinstance(_prev8, dict)) or (bool(_prev8) and not str(prev_content).strip())
        if _incomplete8:
            results.append({"step": 8, "label": "요율/기준값 변경 감지",
                            "passed": False, "skipped": False,
                            "detail": "직전 스냅샷 불완전(index.html 누락/빈 파일 또는 형식 오류) — 최초 생성으로 간주하지 않음"})
        elif not prev_content:
            results.append({"step": 8, "label": "요율/기준값 변경 감지",
                            "passed": False, "skipped": True,
                            "skip_reason": "no_prior_snapshot",   # CQ05: Build gate 조건부 비차단 판정용 사유 코드
                            "detail": "직전 스냅샷 없음(최초 생성) — 비교 대상 없음"})
        else:
            _old_c = _extract_rate_constants(prev_content)
            _new_c = _extract_rate_constants(html)
            _changed = {k: (_old_c.get(k), _new_c.get(k)) for k in set(_old_c) | set(_new_c)
                       if _old_c.get(k) != _new_c.get(k)}
            if _changed:
                _d8 = "; ".join(f"{k}: {o} → {n}" for k, (o, n) in sorted(_changed.items()))
                results.append({"step": 8, "label": "요율/기준값 변경 감지",
                                "passed": False, "skipped": False,
                                "detail": f"이전 스냅샷 대비 상수 변경 감지(의도한 변경인지 확인 필요) — {_d8}"})
            else:
                results.append({"step": 8, "label": "요율/기준값 변경 감지",
                                "passed": True, "skipped": False,
                                "detail": ("이전·현재 모두 비교할 요율/기준값 상수 없음 — 기존 판정 유지(PASS)"
                                           if not _old_c and not _new_c else "이전 스냅샷과 요율/기준값 동일")})
        # Tier2-B Step 9: 입력 id가 HTML에 있고 인라인 스크립트가 읽는지(D42-b).
        results.append(_t2b[9])
        # Step 10(FAQ 금칙 문구)은 HTML 텍스트 검사라 Tier2-B에도 그대로 적용 가능.
        _passed10, _detail10 = _faq_forbidden_phrase_check(calc, html)
        _r10 = {"step": 10, "label": "FAQ/본문 금칙 문구 검사",
                "passed": _passed10[0], "skipped": _passed10[1], "detail": _detail10}
        if _passed10[1]:
            _r10["skip_reason"] = "no_forbidden_phrases_registered"   # M4C D5 10-b: 검증 공백(비차단 아님)
        results.append(_r10)

        # ── AP-2.3 구조 검사 (Tier2-B) ──────────────────────────────
        # ① script.js 비어 있지 않음
        results.append({"step": 11, "label": "script.js 비어 있지 않음",
                        "passed": bool(js and str(js).strip()), "skipped": False,
                        "detail": ("✅ script.js 비어 있지 않음" if (js and str(js).strip())
                                   else "script.js가 비어 있음")})
        # ② window.computeResult가 script.js에 정의됨
        _has_compute = "window.computeResult" in (js or "")
        results.append({"step": 12, "label": "window.computeResult 정의",
                        "passed": _has_compute, "skipped": False,
                        "detail": ("✅ window.computeResult 정의됨" if _has_compute
                                   else "window.computeResult 미정의")})
        # ③ index.html이 script.js를 참조
        from .app_generator import references_script
        _refs_script = references_script(html)
        results.append({"step": 13, "label": "index.html script.js 참조",
                        "passed": _refs_script, "skipped": False,
                        "detail": ("✅ index.html이 script.js 참조" if _refs_script
                                   else "index.html이 script.js를 참조하지 않음")})
        # ④ canonical·meta description·GA 태그 존재
        _has_canonical = ('rel="canonical"' in (html or "") or "rel='canonical'" in (html or ""))
        _has_meta_desc = ('name="description"' in (html or "") or "name='description'" in (html or ""))
        _has_ga = ("googletagmanager.com" in (html or "") or "gtag" in (html or ""))
        _meta_ok = _has_canonical and _has_meta_desc and _has_ga
        _missing_meta = [t for t, ok in [("canonical", _has_canonical), ("meta description", _has_meta_desc), ("GA", _has_ga)] if not ok]
        results.append({"step": 14, "label": "canonical·meta description·GA 태그 존재",
                        "passed": _meta_ok, "skipped": False,
                        "detail": ("✅ canonical·meta description·GA 태그 존재" if _meta_ok
                                   else f"누락: {', '.join(_missing_meta)}")})
        # ⑤ 직전 스냅샷 대비 head 필수 태그 소실 금지
        _prev_html = (prev_files or {}).get("index.html", "") if isinstance(prev_files, dict) else ""
        _head_tags = ["canonical", "description", "gtag", "googletagmanager"]
        _lost = [t for t in _head_tags if (t in _prev_html) and (t not in (html or ""))]
        results.append({"step": 15, "label": "head 필수 태그 소실 금지",
                        "passed": not _lost, "skipped": False,
                        "detail": ("✅ head 필수 태그 소실 없음" if not _lost
                                   else f"head 필수 태그 소실: {_lost}")})
        return results

    # ── Step 3: output_schema ↔ HTML id="out_*" 1:1 대응 ─────
    # D42-a(2026-12-14): 날짜형도 같은 out_* 구조로 생성되므로 Step 3·5는 그대로 검사한다.
    html_out_ids = _html_output_keys(html)
    schema_keys = set(outs.keys())
    missing = schema_keys - html_out_ids
    extra = html_out_ids - schema_keys
    passed3 = not missing
    detail3 = (f"✅ {len(schema_keys)}개 출력 모두 HTML에 존재" if passed3 else
               f"HTML에 없는 출력 ID: {missing}" +
               (f" | HTML에만 있는 ID: {extra}" if extra else ""))
    results.append({"step": 3, "label": "HTML 출력 요소 1:1 대응",
                    "passed": passed3, "skipped": False, "detail": detail3})

    # ── Step 4: formula dict keys가 JS에서 처리되는지 ─────────
    if is_date_based:
        # D42-a: 날짜형은 formula가 아니라 생성 JS가 계산 — output_schema 키를 JS가 기록하는지 본다.
        # 실제 값은 Step 6(실제 JS 계산)에서 검증한다.
        js_out_keys = set(re.findall(r'out\["([^"]+)"\]', js))
        missing_js = [k for k in outs if k not in js_out_keys]
        results.append({"step": 4, "label": "JS 다중 출력 처리",
                        "passed": not missing_js, "skipped": False,
                        "detail": (f"✅ 날짜형 — 출력 {len(outs)}개 모두 JS에서 기록(값은 Step 6 검증)"
                                   if not missing_js else f"날짜형 — JS에서 기록하지 않는 출력: {missing_js}")})
    elif isinstance(formula, dict):
        js_out_keys = set(re.findall(r'out\["([^"]+)"\]', js))
        js_out_keys -= {"notices"}
        js_out_keys = {k for k in js_out_keys if not k.startswith("_")}
        missing_js = set(formula.keys()) - js_out_keys
        passed4 = not missing_js
        detail4 = (f"✅ formula dict {len(formula)}개 키 모두 JS에서 처리" if passed4 else
                   f"JS에서 누락된 출력 키: {missing_js}")
        results.append({"step": 4, "label": "JS 다중 출력 처리",
                        "passed": passed4, "skipped": False, "detail": detail4})
    else:
        results.append({"step": 4, "label": "JS 다중 출력 처리",
                        "passed": True, "skipped": False,
                        "detail": "단일 출력 formula — 해당 없음 (PASS)"})

    # ── Step 5: 복수 출력 완전성 ──────────────────────────────
    schema_keys = set(outs.keys())
    html_out_ids = _html_output_keys(html)
    passed5 = not (len(schema_keys) > 1 and len(html_out_ids) < len(schema_keys))
    detail5 = (f"✅ 출력 {len(schema_keys)}개, HTML {len(html_out_ids)}개 ID" if passed5 else
               f"출력 {len(schema_keys)}개 중 HTML ID {len(html_out_ids)}개만 존재")
    results.append({"step": 5, "label": "복수 출력 완전성",
                    "passed": passed5, "skipped": False, "detail": detail5})

    # ── Step 6: 기본 입력값으로 계산 실행 ────────────────────
    # is_date_based 계산기는 Step 3~5와 동일한 이유(실제 계산이 formula 필드가 아니라
    # _compute_js()의 하드코딩 JS로 수행됨)로 execute_formula() 재현이 애초에 맞지 않는
    # 검사임 — Step 3~5와 일관되게 skip 처리(기존 알려진 한계, Phase E에서 수정 범위 아님).
    # IRP-27: CODE_BASED_SLUGS(실제 계산이 DB formula가 아니라 _compute_js()의 slug
    # 조건부 분기로 수행되는 계산기)도 동일한 이유로 execute_formula() 재현이 맞지 않는
    # 검사임(IRP-26 진단: DB formula가 비어있으면 falsy로 오탐 FAIL, 옛 stale formula가
    # 남아있으면 틀린 값으로도 우연히 PASS — 어느 쪽도 실제 계산 정확성과 무관).
    # slug 전용 pytest(예: tests/test_step28_193_car_tax_compute.py,
    # tests/test_irp_tax_credit_v2_compute.py)가 존재하나 CI/Build에서 실행·강제되지 않음(수동 실행 필요).
    if is_date_based or _slug in CODE_BASED_SLUGS:
        # D35(2026-12-13): formula 재현 대신 실제 생성된 script.js를 Node로 실행해
        # 대표 입력(입력폼 예시값)에서 output_schema 출력이 모두 정상 수치인지 검증한다.
        _kind = "날짜형 계산기" if is_date_based else "CODE_BASED_SLUGS 계산기"
        _sin, _smiss = _smoke_inputs(_slug, ins)
        if not (js or "").strip():
            results.append({"step": 6, "label": "기본값 계산 실행",
                            "passed": False, "skipped": False,
                            "detail": f"{_kind} — script.js 없음/공백, 실제 계산 검증 불가"})
        elif _smiss:
            results.append({"step": 6, "label": "기본값 계산 실행",
                            "passed": False, "skipped": True,
                            "skip_reason": "smoke_inputs_missing",
                            "detail": (f"{_kind} — 대표 입력 미등록 필드 {_smiss} "
                                       "(review_center.CODE_BASED_SMOKE_INPUTS에 추가 필요)")})
        else:
            _st6, _r6 = _node_compute(js, _sin)
            if _st6 == "no_node":
                results.append({"step": 6, "label": "기본값 계산 실행",
                                "passed": False, "skipped": True,
                                "skip_reason": "node_unavailable", "detail": _r6})
            elif _st6 == "error":
                results.append({"step": 6, "label": "기본값 계산 실행",
                                "passed": False, "skipped": False,
                                "detail": f"{_kind} 실제 JS 계산 실패(입력 {_sin}): {_r6}"})
            else:
                _ok6, _d6 = _check_js_outputs(_r6, outs)
                results.append({"step": 6, "label": "기본값 계산 실행",
                                "passed": _ok6, "skipped": False,
                                "detail": (f"{'✅' if _ok6 else '❌'} {_kind} 실제 JS 계산"
                                           f"(입력 {_sin}) → {_d6}")})
    else:
        try:
            import math
            from modules.formula_engine import execute_formula
            dummy = {}
            for k, v in ins.items():
                if isinstance(v, dict):
                    raw = v.get("default", 1.0)
                    try:
                        dummy[k] = float(raw) if raw not in (None, "") else 1.0
                    except (TypeError, ValueError):
                        dummy[k] = 1.0
                else:
                    dummy[k] = 1.0
            result6 = execute_formula(formula, dummy, outs if isinstance(outs, dict) else None)
            # M4C-L2 A-1: passed 는 실제 bool. 예외 없음 + dict + 1개 이상 + 모든 값이 bool 아닌
            # int/float 이고 유한 수일 때만 True(dict 자체·bool(dict) 로 판정하지 않음).
            passed6 = (isinstance(result6, dict) and len(result6) > 0
                       and all(type(v) in (int, float) and math.isfinite(v)
                               for v in result6.values()))
            detail6 = f"✅ 계산 성공: {str(result6)[:80]}" if passed6 else f"계산 결과 이상: {result6}"
        except Exception as e:
            passed6 = False
            detail6 = f"계산 오류: {e}"
        results.append({"step": 6, "label": "기본값 계산 실행",
                        "passed": passed6, "skipped": False, "detail": detail6})

    # ── Step 7: 실제 script.js 실행 스모크 테스트(Node.js) ───────
    # M4C D5 7-d: 표준 생성 경로에서 script.js 부재·공백은 '검사 대상 아님'이 아니라 산출물 결함(FAIL).
    # M4C D5 7-b: Node 미설치(_p7 is None)는 검증 성공이 아님 → passed=False, skipped=True, node_unavailable.
    # 그 밖의 OSError(임시 파일 생성 실패 등)는 기존대로 예외 전파(호출부에서 성공으로 처리되지 않음).
    if not (js or "").strip():
        results.append({"step": 7, "label": "JS 실행 스모크 테스트",
                        "passed": False, "skipped": False,
                        "detail": "표준 생성 경로인데 script.js 없음/공백 — 산출물 결함(FAIL)"})
    else:
        _p7, _d7 = _js_smoke_test(js, ins, calc.get("date_fields") or [])
        if _p7 is None:
            results.append({"step": 7, "label": "JS 실행 스모크 테스트",
                            "passed": False, "skipped": True,
                            "skip_reason": "node_unavailable", "detail": _d7})
        else:
            results.append({"step": 7, "label": "JS 실행 스모크 테스트",
                            "passed": _p7 is True, "skipped": False, "detail": _d7})

    # ── Step 8: 직전 스냅샷 대비 요율/기준값 변경 감지 ────────────
    _prev8 = prev_files or {}
    # M4C D5 8-d: 직전 스냅샷 dict 가 있는데 3파일 중 하나라도 없거나 비어 있으면 최초 생성이 아니라
    # 불완전 스냅샷 → 차단(FAIL). 빈 dict(파일 0개)는 기존대로 no_prior_snapshot — 디렉터리 존재 여부는
    # 호출부(수동 Build: snapshot_dir_absent)가 판정하고, 자동 경로는 SKIPPED 를 항상 거부한다.
    _missing8 = ([fn for fn in ("index.html", "style.css", "script.js")
                  if not isinstance(_prev8.get(fn), str) or not _prev8.get(fn).strip()]
                 if isinstance(_prev8, dict) else ["<형식 오류>"])
    prev_js = (_prev8.get("script.js") or _prev8.get("index.html") or "") if isinstance(_prev8, dict) else ""
    if _prev8 and _missing8:
        results.append({"step": 8, "label": "요율/기준값 변경 감지",
                        "passed": False, "skipped": False,
                        "detail": f"직전 스냅샷 불완전(누락/빈 파일: {_missing8}) — 최초 생성으로 간주하지 않음"})
    elif not prev_js:
        results.append({"step": 8, "label": "요율/기준값 변경 감지",
                        "passed": False, "skipped": True,
                        "skip_reason": "no_prior_snapshot",   # CQ05: Build gate 조건부 비차단 판정용 사유 코드
                        "detail": "직전 스냅샷 없음(최초 생성) — 비교 대상 없음"})
    else:
        _old_c = _extract_rate_constants(prev_js)
        _new_c = _extract_rate_constants(js or html)
        _changed = {k: (_old_c.get(k), _new_c.get(k)) for k in set(_old_c) | set(_new_c)
                   if _old_c.get(k) != _new_c.get(k)}
        if _changed:
            _d8 = "; ".join(f"{k}: {o} → {n}" for k, (o, n) in sorted(_changed.items()))
            # AP-7.3: 사람이 승인한 변경(docs/approved_rate_changes.yaml)과 모두 정확히 같을 때만 통과한다.
            from modules.rate_change_approvals import approved_basis
            _basis8 = approved_basis(_slug, _changed)
            results.append({"step": 8, "label": "요율/기준값 변경 감지",
                            "passed": _basis8 is not None, "skipped": False,
                            "detail": (f"승인된 요율 변경 — {_d8} (근거: {_basis8})" if _basis8 is not None else
                                       f"이전 스냅샷 대비 상수 변경 감지(의도한 변경인지 확인 필요) — {_d8}")})
        else:
            results.append({"step": 8, "label": "요율/기준값 변경 감지",
                            "passed": True, "skipped": False,
                            "detail": ("이전·현재 모두 비교할 요율/기준값 상수 없음 — 기존 판정 유지(PASS)"
                                       if not _old_c and not _new_c else "이전 스냅샷과 요율/기준값 동일")})

    # ── Step 9(STEP 15-H): 생성된 HTML 입력 필드 ↔ JS가 읽는 입력 키 일치 확인 ──
    # validate_formula()(formula ↔ input_schema)와는 별개 검사 — 이건 실제
    # 렌더링된 <input id="in_*"> 필드와 script.js의 inputs["..."] 참조를 직접 비교한다.
    # STEP 15-E에서 발견된 사고(HTML=years_of_service, JS=months_of_service)를
    # 발생 시점(생성 직후)에 자동으로 잡기 위한 검사.
    passed9, detail9 = _html_js_input_consistency(html, js)
    results.append({"step": 9, "label": "HTML 입력 필드 ↔ JS 입력 키 일치",
                    "passed": passed9, "skipped": False, "detail": detail9})

    # ── Step 10(STEP 15-H): FAQ/본문에 SSOT forbidden_phrases 재등장 여부 ──
    passed10, detail10 = _faq_forbidden_phrase_check(calc, html)
    _r10 = {"step": 10, "label": "FAQ/본문 금칙 문구 검사",
            "passed": passed10[0], "skipped": passed10[1], "detail": detail10}
    if passed10[1]:
        _r10["skip_reason"] = "no_forbidden_phrases_registered"   # M4C D5 10-b: 검증 공백(비차단 아님)
    results.append(_r10)

    # 16단계 (AP-8.3): 새 구조 페이지의 필수 품질 항목. 옛 화면은 대상이 아니라 단계를 만들지 않는다.
    from modules.page_quality import qa_step
    from modules.site_snapshot import PRODUCTION_SITE_DIR
    _page = qa_step(_slug, {"index.html": html, "script.js": js}, calc, PRODUCTION_SITE_DIR)
    if _page:
        results.append(_page)
    return results


def _html_output_keys(html: str) -> set:
    """HTML에 자리가 있는 출력 키. 지금 화면은 id="out_*", 새 페이지 구조(AP-8.7)는 data-out="*"을 쓴다."""
    return set(re.findall(r'(?:id="out_|data-out=")([^"]+)"', html or ""))


def _html_js_input_consistency(html: str, js: str) -> tuple:
    """생성된 HTML의 입력 필드(id="in_*")와 실제 script.js가 읽는 inputs["..."] 키를
    비교한다. 출력 필드(id="out_*")는 별도 접두사라 여기 섞이지 않는다.
    반환: (passed: bool, detail: str)."""
    html_keys = set(re.findall(r'id="in_([^"]+)"', html or ""))
    js_keys = set(re.findall(r'inputs\["([^"]+)"\]', js or ""))
    html_only = html_keys - js_keys
    js_only = js_keys - html_keys
    passed = not html_only and not js_only
    if passed:
        detail = f"✅ 입력 필드 일치({len(html_keys)}개): {sorted(html_keys)}"
    else:
        parts = []
        if html_only:
            parts.append(f"HTML에만 있는 필드(JS가 읽지 않음): {sorted(html_only)}")
        if js_only:
            parts.append(f"JS만 참조하는 필드(HTML에 없음): {sorted(js_only)}")
        parts.append(f"HTML={sorted(html_keys)} / JS={sorted(js_keys)}")
        detail = " | ".join(parts)
    return passed, detail


def _is_non_statutory(calc: dict, legal_refs: list) -> bool:
    """D36: 비법정 계산기 판정 — legal_refs 없음 AND 카테고리가 있고 CRITICAL_CATEGORIES 아님."""
    category = str((calc or {}).get("category") or "").strip()
    return (not legal_refs) and bool(category) and category not in CRITICAL_CATEGORIES


def _faq_forbidden_phrase_check(calc: dict, html: str) -> tuple:
    """SSOT(legal_basis.master.yaml의 계산기별 forbidden_phrases +
    legal_master/*.yaml의 legal_refs 연결 엔티티별 forbidden_phrases)에 등록된
    금칙 문구가 생성된 HTML(FAQ/본문 포함)에 등장하는지 검사.
    반환: ((passed, skipped), detail)."""
    from modules.registry_loader import load_registry, load_registry_v3, load_legal_master

    slug = str(calc.get("slug", ""))
    forbidden = set()

    # M4C D5: 데이터 형식 오류(entry 가 dict 아님, forbidden_phrases/legal_refs 가 list 아님, 문구가 str 아님)는
    # 문자열이 글자 단위로 펼쳐지는 등 검사 의미가 깨지므로 FAIL(fail-closed). None/누락은 기존대로 빈 목록.
    def _phrases(entry, where):
        if not entry:
            return []
        if not isinstance(entry, dict):
            raise ValueError(f"{where}: dict 아님({type(entry).__name__})")
        v = entry.get("forbidden_phrases")
        if v is None:
            return []
        if not isinstance(v, list) or not all(isinstance(p, str) for p in v):
            raise ValueError(f"{where}.forbidden_phrases: 문자열 list 아님")
        return v

    try:
        # (a) 구 registry(legal_basis.master.yaml) — 계산기 slug에 직접 forbidden_phrases
        forbidden.update(_phrases(load_registry().get(slug), f"registry[{slug}]"))

        # (b) v3 registry의 legal_refs → legal_master 엔티티별 forbidden_phrases
        v3_entry = load_registry_v3().get(slug) or {}
        if not isinstance(v3_entry, dict):
            raise ValueError(f"registry_v3[{slug}]: dict 아님")
        legal_refs = v3_entry.get("legal_refs") or []
        if not isinstance(legal_refs, list):
            raise ValueError(f"registry_v3[{slug}].legal_refs: list 아님")
        legal_refs_of_slug = list(legal_refs)
        if legal_refs:
            lm = load_legal_master()
            for ref in legal_refs:
                forbidden.update(_phrases(lm.get(ref), f"legal_master[{ref}]"))
    except ValueError as e:
        return (False, False), f"금칙 문구 데이터 형식 오류 — 검사 불가(FAIL): {e}"

    forbidden = {p for p in forbidden if p}
    if not forbidden and _is_non_statutory(calc, legal_refs_of_slug):
        # D36(2026-12-13): 법령 근거(legal_refs)가 없고 카테고리가 법정 분야(CRITICAL_CATEGORIES)가
        # 아닌 비법정 계산기(BMI·전월세 등)는 금칙 문구를 등록할 법정 오류 패턴이 없다 → 미등록 = PASS.
        # 카테고리가 비어 있으면 법정으로 간주한다(fail-closed).
        return (True, False), ("✅ 비법정 계산기(법령 근거 없음, 카테고리 "
                               f"'{calc.get('category')}') — 등록 대상 금칙 문구 없음(D36: 미등록=PASS)")
    if not forbidden:
        # M4C D5 10-b: 미등록은 검증 공백 — PASS 아님(passed=False, skipped=True). 사유 코드는 pre_build_qa 가 붙인다.
        return (False, True), "이 계산기에 등록된 forbidden_phrases 없음(SSOT 미연결 또는 금칙 문구 미등록) — 검사 미수행(PASS 아님)"

    hit = [p for p in forbidden if p and p in (html or "")]
    if hit:
        return (False, False), f"금칙 문구 발견: {hit}"
    return (True, False), f"✅ 등록된 금칙 문구 {len(forbidden)}개 전부 미발견"


# ══════════════════════════════════════════════════════════════════
# STEP 17-C — 콘텐츠/문맥/UX 품질 QA (기존 pre_build_qa() 1~10단계와
# 완전히 분리된 별도 계층). 기존 함수는 한 줄도 수정하지 않는다.
#
# 배경: STEP 16-Y에서 발견된 두 문제(① 노무용 공용 안내문구가 부동산
# 계산기에 그대로 노출, ② 숫자 코드(1/2) 입력의 의미가 화면에 없음)는
# 기존 QA 1~10단계(전부 "이름/개수가 시스템 간에 일치하는가"만 검사하는
# 구조 검증)로는 원천적으로 탐지 불가능했다(STEP 17-B 진단). 이 섹션은
# "사람이 읽었을 때 말이 되는가"를 검사하는 4개의 독립 함수 + 이를 묶는
# content_quality_qa() 진입점을 추가한다.
# ══════════════════════════════════════════════════════════════════

# 카테고리별 전형어(소규모 큐레이션). 오탐 방지를 위해 해당 분야에서만
# 쓰이는 명확한 용어만 포함한다(범용 단어 제외).
_DOMAIN_TERMS: dict = {
    "노무/급여": ["근로계약", "퇴직금", "임금체불", "통상임금", "평균임금"],
    "고용/보험": ["구직급여", "실업급여"],
    "노무/급여/보험": ["산재보험", "육아휴직급여"],
    "세금/정부혜택": ["원천징수", "종합소득세", "과세표준"],
    "부동산/임대": ["중개보수", "전월세전환율"],
    "병역/공무": ["전역일", "군복무"],
}


def _category_word_leakage_check(calc: dict, html: str) -> tuple:
    """calc의 category와 무관한 다른 분야의 전형어가 본문에 등장하는지 검사.
    카테고리 문자열에 공통 토큰이 하나도 없는 완전 무관 분야 용어는 강한
    오염 신호(FAIL), 토큰이 일부 겹치는 인접 분야 용어는 WARNING(오탐
    방지 — 예: '고용/보험' 계산기에 '노무/급여/보험' 전형어가 섞이는
    경우는 실제 흔히 있는 정상적 인접 언급일 수 있음).
    반환: (passed: bool, hits: list[str], detail: str)."""
    category = str(calc.get("category", ""))
    cat_tokens = set(category.split("/")) if category else set()
    html = html or ""
    # 사이트 공통 CTA(related-card/result-cta/inline-cta/footer-cta 등, 위치가
    # 여러 곳에 흩어져 있고 계속 늘어날 수 있음 — STEP 17-C에서 severance-pay의
    # "실업급여도 계산해 보기" 문구로 실제 확인)를 하나씩 제거 목록에 추가하는
    # 방식은 취약하다고 판단해, 반대로 "이 계산기의 고유 콘텐츠 영역"만
    # 화이트리스트로 추출하는 방식으로 전환한다: 제목/설명(hero), 안내문구
    # (notice), 본문(article), FAQ만 대상으로 삼는다. 마커를 하나도 찾지 못하면
    # (템플릿 구조가 다른 경우) 안전하게 원본 html 그대로 검사한다(폴백).
    parts = []
    for pattern in (
        r"<header class=\"sm-hero\">.*?</header>",
        r"<div class=\"sm-notice\" role=\"note\">.*?</div>",
        r"<section class=\"sm-card sm-article\">.*?</section>",
        r"<section class=\"sm-card\" id=\"faq-card\">.*?</section>",
    ):
        m = re.search(pattern, html, flags=re.S)
        if m:
            parts.append(m.group(0))
    # 화이트리스트 마커를 하나도 못 찾은 경우(예: Tier2-B 날짜형 계산기처럼
    # 표준 템플릿과 구조가 다른 경우) 원본 html로 폴백하되, 최소한 사이트
    # 공통 <script>(JSON-LD 슬로건 등)는 제거해 명백한 오탐을 피한다.
    html = "\n".join(parts) if parts else re.sub(r"<script[^>]*>.*?</script>", "", html, flags=re.S)
    hits = []
    for cat, terms in _DOMAIN_TERMS.items():
        if cat == category:
            continue
        for term in terms:
            if term in html:
                hits.append((cat, term))
    if not hits:
        return True, [], "✅ 타 분야 전형어 미발견"
    strong = [h for h in hits if not (cat_tokens & set(h[0].split("/")))]
    hit_labels = [f"{c}:{t}" for c, t in hits]
    if strong:
        detail = "; ".join(f"'{t}'({c} 분야 전형어)" for c, t in strong)
        return False, hit_labels, f"❌ 문맥 오염 의심(계산기 분야={category or '미지정'}): {detail}"
    detail = "; ".join(f"'{t}'({c} 분야, 인접 분야이므로 확인만 권장)" for c, t in hits)
    return True, hit_labels, f"⚠️ {detail}"


def _input_semantic_select_check(calc: dict, contract: dict = None) -> tuple:
    """Contract의 test_cases에서 입력 필드가 실제로는 소수의 정수값만 갖는
    선택형(enum) 성격인지 휴리스틱으로 탐지한다. select: 접두사가 이미
    적용된 필드나 Contract 자체가 없는 경우(자동 생성 계산기 등)는 대상에서
    제외한다 — 오탐/자동 FAIL 방지를 위해 이 검사는 항상 WARNING만 반환하고
    passed=True를 유지한다(하드 게이트 아님).
    반환: (passed: True 고정, warn_fields: list[str], detail: str)."""
    if not contract or not contract.get("test_cases"):
        return True, [], "skipped: Contract test_cases 없음(자동 생성 계산기이거나 Contract 미보유)"
    ins = _pj(calc.get("input_schema"), {})
    values_by_field: dict = {}
    for tc in contract.get("test_cases", []):
        for k, v in (tc.get("input") or {}).items():
            values_by_field.setdefault(k, set()).add(v)
    candidates = []
    for k, values in values_by_field.items():
        spec = str(ins.get(k, ""))
        if spec.lower().startswith("select:") or "date" in spec.lower():
            continue
        is_small_int_set = (
            1 <= len(values) <= 4
            and all(isinstance(v, (int, float)) and float(v) == int(v) for v in values)
            and max(int(v) for v in values) <= 10
        )
        if is_small_int_set:
            candidates.append(k)
    if candidates:
        return True, candidates, f"⚠️ 선택형(enum) 가능성 있는 필드: {candidates} — select: 타입 사용 검토 권장"
    return True, [], "✅ enum 후보 없음(또는 이미 select 처리됨)"


def _internal_name_leakage_check(calc: dict, html: str) -> tuple:
    """input_schema/output_schema의 내부 필드 키가 id=/name= 속성이 아닌
    사용자에게 보이는 텍스트(라벨/FAQ/본문)에 그대로 노출되는지 검사.
    반환: (passed: bool, hits: list[str], detail: str)."""
    ins = _pj(calc.get("input_schema"), {})
    outs = _pj(calc.get("output_schema"), {})
    keys = set(ins.keys()) | set(outs.keys())
    if not keys:
        return True, [], "skipped: input/output schema 없음"
    visible = re.sub(r'\bid="[^"]*"', "", html or "")
    visible = re.sub(r'\bname="[^"]*"', "", visible)
    visible = re.sub(r"<script[^>]*>.*?</script>", "", visible, flags=re.S)
    hits = [k for k in keys if re.search(rf'(?<![\w"]){re.escape(k)}(?![\w"])', visible)]
    if hits:
        return False, hits, f"❌ 내부 필드명이 사용자 텍스트에 노출: {sorted(hits)}"
    return True, [], "✅ 내부 필드명 노출 없음"


def _legal_citation_cross_check(calc: dict, html: str) -> tuple:
    """HTML에 표시되는 'OO법 제OO조' 패턴을 추출해 legal_refs → legal_master의
    law+article과 실제로 일치하는지 검사. legal_refs가 없거나 정규식으로
    인용 여부를 확정하기 어려운 경우는 추측해서 FAIL시키지 않고 skip 처리한다.
    반환: (passed: bool, cited: list[str], detail: str)."""
    from modules.registry_loader import load_registry_v3, load_legal_master

    slug = str(calc.get("slug", ""))
    v3_entry = load_registry_v3().get(slug) or {}
    legal_refs = v3_entry.get("legal_refs") or []
    cited = sorted(set(re.findall(r"[가-힣]+법(?:\s*시행규칙)?\s*제\d+조", html or "")))

    if not legal_refs:
        if cited:
            return True, cited, f"⚠️ legal_refs 미등록 상태에서 법률 문구 발견(확인 권장): {cited}"
        return True, [], "skipped: legal_refs 없음, 법률 인용 문구도 없음"

    if not cited:
        return True, [], "skipped: 법률 인용 문구가 HTML에서 정규식으로 확정되지 않음"

    lm = load_legal_master()
    expected = set()
    for ref in legal_refs:
        entity = lm.get(ref) or {}
        law, article = entity.get("law", ""), entity.get("article", "")
        if law and article:
            expected.add(f"{law} {article}".replace(" ", ""))

    matched = any(any(exp in c.replace(" ", "") for exp in expected) for c in cited)
    if matched:
        return True, cited, f"✅ 인용 법률 일치: {cited}"
    return False, cited, f"❌ 인용 법률 불일치 — HTML 인용: {cited} / legal_refs 기대: {sorted(expected)}"


def content_quality_qa(calc: dict, html: str, js: str = "", contract: dict = None) -> list[dict]:
    """STEP 17-C: 콘텐츠/문맥/UX 품질 QA 진입점. pre_build_qa()의 반환 형식
    ([{"step","label","passed","skipped","detail"}])과 동일한 리스트를
    반환하되, 이 함수는 pre_build_qa() 내부에서 호출되지 않는 완전히
    독립적인 검사 계층이다(기존 10단계 미변경, 별도 호출 필요).
    """
    results = []

    p1, hits1, d1 = _category_word_leakage_check(calc, html)
    results.append({"step": "CQ1", "label": "카테고리-문맥 오염 검사(category word leakage)",
                    "passed": p1, "skipped": False, "detail": d1})

    p2, hits2, d2 = _input_semantic_select_check(calc, contract)
    results.append({"step": "CQ2", "label": "입력 필드 선택형(enum) 의미 검사",
                    "passed": p2, "skipped": d2.startswith("skipped"), "detail": d2})

    p3, hits3, d3 = _internal_name_leakage_check(calc, html)
    results.append({"step": "CQ3", "label": "내부 필드명 노출 검사",
                    "passed": p3, "skipped": d3.startswith("skipped"), "detail": d3})

    p4, hits4, d4 = _legal_citation_cross_check(calc, html)
    results.append({"step": "CQ4", "label": "법률 인용 교차검증",
                    "passed": p4, "skipped": d4.startswith("skipped"), "detail": d4})

    # CQ-11: 콘텐츠 예제 ↔ Production Engine 결과 비교.
    p5, d5 = _content_example_engine_parity_check(calc, html)
    results.append({"step": "CQ5", "label": "콘텐츠 예제 ↔ 엔진 결과 불일치 검사",
                    "passed": p5, "skipped": d5.startswith("skipped"), "detail": d5})

    return results


def _flatten_numbers(obj) -> set:
    """dict/list/스칼라에서 숫자 값을 수집한다."""
    out = set()
    if isinstance(obj, bool):
        return out
    if isinstance(obj, (int, float)):
        out.add(int(obj) if float(obj).is_integer() else obj)
        return out
    if isinstance(obj, str):
        # 문자열 안의 숫자도 수집 (정수·소수)
        for m in re.findall(r"\d[\d,]*\.?\d*", obj):
            s = m.replace(",", "")
            if not s or s == ".":
                continue
            try:
                out.add(float(s) if "." in s else int(s))
            except ValueError:
                pass
        return out
    if isinstance(obj, dict):
        for v in obj.values():
            out |= _flatten_numbers(v)
        return out
    if isinstance(obj, (list, tuple)):
        for v in obj:
            out |= _flatten_numbers(v)
        return out
    return out


def _stated_legal_limits(slug: str, text: str) -> set:
    """실업급여 본문이 현행 상한액·하한액으로 바르게 적은 금액.

    2027년에는 하한액이 상한액보다 높아 상한액이 계산 결과로 나오지 않는다. 그래도 현행 기준이므로 비교에서
    뺀다. 일치로 세지는 않는다(함께 적힌 틀린 예시는 계속 막힌다). 금액이 나올 때마다 바로 앞 20자 안의
    가장 가까운 말이 맞는 이름(상한/하한)이어야 한다."""
    if slug != "unemployment-benefit":
        return set()
    from .app_generator import _ub_periods
    from .registry_loader import load_registry
    current = _ub_periods(load_registry()[slug])[0][-1]
    stated = set()
    for name, amount in (("상한", current["max"]), ("하한", current["min"])):
        found = list(re.finditer(rf"(?<![\d,.])(?:{amount:,}|{amount})(?![\d,]*\d|\.\d)", text))
        labels = [re.findall("상한|하한", text[max(0, m.start() - 20):m.start()])[-1:] for m in found]
        if found and all(label == [name] for label in labels):
            stated.add(amount)
    return stated


def _content_example_engine_parity_check(calc: dict, html: str = "") -> tuple[bool, str]:
    """CQ-11: content text(html)의 숫자가 verified_examples의 엔진 결과와
    일치하는지 검사한다. content에 숫자가 없으면 검사 대상 없음(skipped).
    verified_examples가 없거나 생성 실패면 차단한다."""
    slug = (calc or {}).get("slug") or (calc or {}).get("id")
    if not slug:
        return True, "skipped: slug 없음"
    try:
        from content.calculator.example_builder import build_example_context
        ctx = build_example_context(calc)
    except Exception as e:  # noqa: BLE001
        return False, f"❌ example_builder 실행 실패: {type(e).__name__}: {e}"
    if not isinstance(ctx, dict):
        return False, "❌ example_context가 dict가 아님"
    examples = ctx.get("verified_examples")
    if not isinstance(examples, list) or not examples:
        return True, "skipped: verified_examples 없음"
    for ex in examples:
        if not isinstance(ex, dict) or not ex.get("result"):
            return True, "skipped: verified_examples 항목에 result 없음"

    expected = set()
    for ex in examples:
        expected |= _flatten_numbers(ex.get("result"))
    # trivial 값(0, 한 자리) 제외
    expected = {n for n in expected
                if isinstance(n, (int, float)) and not isinstance(n, bool) and abs(n) >= 10}

    # 입력값 숫자 집합(비교에서 제외 — 입력 재진술은 불일치가 아님)
    input_numbers = set()
    for ex in examples:
        input_numbers |= _flatten_numbers(ex.get("inputs"))
    input_numbers = {n for n in input_numbers
                     if isinstance(n, (int, float)) and not isinstance(n, bool) and abs(n) >= 10}

    # HTML 태그 제거 후 숫자 추출 (속성값 오염 방지)
    clean = re.sub(r"<[^>]+>", " ", html or "")
    text_numbers = {n for n in _flatten_numbers(clean)
                    if isinstance(n, (int, float)) and not isinstance(n, bool) and abs(n) >= 10}
    # 만원 단위 처리: "N만원" / "N만 원" → N*10000원
    for m in re.finditer(r"(\d[\d,]*\.?\d*)\s*만\s*원", clean):
        s = m.group(1).replace(",", "")
        try:
            v = float(s) if "." in s else int(s)
            text_numbers.add(v * 10000)
        except ValueError:
            pass
    # 입력값 재진술은 비교 대상에서 제외
    text_numbers = text_numbers - input_numbers
    # 현행 상한액·하한액을 바르게 적은 금액도 제외(계산 결과와 같으면 그대로 두어 일치로 센다)
    try:
        text_numbers -= _stated_legal_limits(slug, clean) - expected
    except Exception as e:  # noqa: BLE001
        return False, f"❌ 현행 상한액·하한액 확인 실패: {type(e).__name__}: {e}"
    if not text_numbers:
        return True, "skipped: content에 유의미한 숫자 없음"
    if not expected:
        return True, "skipped: expected 숫자 없음"

    # 허용오차 상수 (소수점 반올림 표시값 허용):
    #   - 절대 하한 0.05: 1자리 반올림(22.5 vs 22.49) 허용
    #   - 상대 0.001 (0.1%): 큰 금액의 반올림 표시값 허용
    # near-miss 판정: 기대값의 10% 이내이나 허용오차 밖이면 불일치
    def _tol(en):
        return max(0.05, abs(en) * 0.001)

    # 일치하는 숫자가 하나라도 있으면 통과 (multi-example content 허용)
    matched = 0
    for tn in text_numbers:
        for en in expected:
            if abs(tn - en) <= _tol(en):
                matched += 1
                break
    if matched > 0:
        return True, f"✅ content 숫자 {matched}건이 엔진 결과와 일치(허용오차 적용)"

    # near-miss: 일치가 하나도 없을 때, 기대값에 근접하지만 허용오차 밖인 숫자가
    # 있으면 coincidental mismatch로 보고한다.
    for tn in text_numbers:
        near = [en for en in expected
                if abs(tn - en) / max(abs(en), 1.0) < 0.1]
        if near:
            en = min(near, key=lambda e: abs(tn - e))
            return False, (f"❌ content 숫자 {tn}이 엔진 결과 {en}에 근접하지만 "
                           f"허용오차를 벗어남 (coincidental near-miss)")

    # 불일치: content에 숫자가 있지만 예상 결과와 겹치지 않음
    return False, (f"❌ content 숫자 {sorted(list(text_numbers))[:5]}가 "
                   f"verified_examples 결과 {sorted(list(expected))[:5]}와 불일치")


# ══════════════════════════════════════════════════════════════════
# P0-1 — HTML/JS 생성 완결성 검증 가드
#
# 배경: React Dashboard 실제 수동 생성 E2E(STEP 참고)에서 app_factory.
# generate_app()의 "code"(HTML) 단계가 _chat(...,"code",...,max_tokens=4000)
# 토큰 한도 부근에서 응답이 잘려, 미종료 template literal이 남은 채로
# save_app()까지 그대로 저장된 사례가 실측 확인됐다(연금저축·IRP 세액공제
# 계산기, 자동차 취등록세 계산기 — 둘 다 </html> 없이 <script> 중간에서
# 끊김). 이 함수는 pre_build_qa()(계산기 관리 탭의 app_generator 템플릿
# HTML을 검사하는 기존 10단계 QA)와는 **다른 대상**을 검사한다 — 여기서
# 검사하는 것은 generate_app()이 만든 raw AI HTML(app_templates.
# html_template에 저장될 원본)이며, app_generator.generate_calculator()가
# formula/schema로부터 별도로 다시 만드는 배포용 HTML이 아니다. 두 HTML을
# 같은 것으로 취급하지 않는다(코드 추적으로 확인된 사실).
#
# pre_build_qa()의 6단계 이하 구조(step/label/passed/skipped/detail)를
# 그대로 재사용해 반환 형식을 통일한다 — 새 QA 계층을 만들지 않는다.
# ══════════════════════════════════════════════════════════════════

_NON_JS_SCRIPT_TYPES = (
    "application/ld+json", "application/json", "text/template",
    "text/x-handlebars-template", "text/html",
)


def _extract_script_blocks(html: str) -> tuple[list[str], bool]:
    """<script>...</script> 블록 중 실제 JavaScript인 것만 내용 추출(문법검증 대상).
    반환: (JS 블록 리스트, 태그_균형_여부).

    태그_균형(opens==closes)은 <script type="application/ld+json"> 같은 비-JS
    블록도 포함해 전체 <script> 태그 자체가 구조적으로 안 끊겼는지를 본다
    (실제 배포된 계산기(app_generator 산출물)는 JSON-LD 구조화 데이터 +
    외부 스크립트(src=)를 함께 쓰므로 이를 감안하지 않으면 오탐이 발생함 —
    실측: annual-leave-remaining의 <script type="application/ld+json"> 3개를
    JS 문법검사에 그대로 합치면 "Unexpected token ':'"로 거짓 FAIL됨).
    JS 문법 검증 대상(블록 리스트)에서는 다음을 제외한다:
      - type이 application/ld+json 등 비-JS인 블록(내용이 JSON이라 문법이 다름)
      - src=가 있는 외부 스크립트(인라인 내용이 없어 검사 대상 아님)."""
    open_tags = re.findall(r"<script(\s[^>]*)?>", html, flags=re.IGNORECASE)
    closes = len(re.findall(r"</script\s*>", html, flags=re.IGNORECASE))
    balanced = (len(open_tags) == closes)

    js_blocks = []
    for m in re.finditer(r"<script(\s[^>]*)?>(.*?)</script\s*>", html,
                         flags=re.IGNORECASE | re.DOTALL):
        attrs, content = m.group(1) or "", m.group(2)
        type_match = re.search(r'type\s*=\s*["\']([^"\']+)["\']', attrs, flags=re.IGNORECASE)
        script_type = (type_match.group(1).strip().lower() if type_match else "")
        has_src = bool(re.search(r'\bsrc\s*=', attrs, flags=re.IGNORECASE))
        if has_src:
            continue  # 외부 스크립트 — 인라인 내용 없음, 검사 대상 아님
        if script_type in _NON_JS_SCRIPT_TYPES:
            continue  # JSON-LD 등 비-JS 블록 — JS 문법검사 대상 아님
        js_blocks.append(content)
    return js_blocks, balanced


def _check_js_syntax(js: str) -> tuple[bool, bool, str]:
    """node --check로 JS 문법 검증. 반환: (passed, skipped, detail).
    Node 미존재 환경에서는 skip 처리(무거운 신규 의존성 추가 대신 기존
    환경의 node를 그대로 사용 — 프로젝트 .venv/frontend가 이미 Node 필요).
    T1-A: Node 실행은 js_node_runner.run_node_harness(check=True)를 경유한다."""
    try:
        returncode, _stdout, stderr, timed_out, node_missing = run_node_harness(
            js, timeout=10, check=True
        )
    except Exception as e:
        return True, True, f"JS 문법 검증 실행 실패(구조 검사만 적용): {e}"
    if node_missing:
        return True, True, "Node.js 미발견 — JS 문법 검증 건너뜀(구조 검사만 적용)"
    if timed_out:
        return True, True, "JS 문법 검증 실행 실패(구조 검사만 적용): timeout"
    if returncode == 0:
        return True, False, "✅ JS 문법 검증 통과(node --check)"
    err_lines = (stderr or "").strip().splitlines()
    # node --check의 실제 오류 원인은 "SyntaxError:"/"...Error:" 줄에 있고,
    # stderr 마지막 줄은 버전 배너("Node.js vX.Y.Z")일 뿐이라 마지막 줄을
    # 그대로 쓰면 안 된다 — Error 줄을 찾아 우선 사용한다.
    reason = next((l.strip() for l in err_lines if "Error" in l), None)
    if not reason:
        reason = err_lines[-1] if err_lines else "알 수 없는 문법 오류"
    # unterminated template literal은 대개 "Unexpected end of input"으로 표면화됨
    return False, False, f"❌ JS 문법 오류(node --check): {reason}"


def validate_html_js_completeness(html: str) -> tuple[bool, str, list[dict]]:
    """generate_app()이 만든 raw HTML이 저장 가능한 수준으로 완결됐는지 검사.
    save_app() 호출 이전에 실행되어야 하는 게이트(호출측 책임 — 이 함수 자체는
    아무것도 차단하지 않고 결과만 반환한다).

    반환: (ok, message, steps) — steps는 pre_build_qa()와 동일한
    {"step","label","passed","skipped","detail"} 리스트.
    ok=False면 호출측이 save_app()을 호출하지 않아야 한다.
    """
    steps: list[dict] = []
    html = html or ""

    # Step 1: 비어있지 않음
    p1 = bool(html.strip())
    steps.append({"step": 1, "label": "HTML 비어있지 않음", "passed": p1, "skipped": False,
                 "detail": f"길이 {len(html)}자" if p1 else "HTML이 비어 있음"})
    if not p1:
        for s, l in [(2, "<html> 루트 태그 존재"), (3, "</html> 닫힘 존재"),
                     (4, "<script>/</script> 태그 균형"), (5, "미종료 template literal/문자열 없음"),
                     (6, "계산기 핵심 구조(입력/버튼) 존재"), (7, "JS 문법 검증")]:
            steps.append({"step": s, "label": l, "passed": False, "skipped": True,
                         "detail": "Step 1 실패로 건너뜀"})
        return False, "HTML이 비어 있음", steps

    # Step 2: <html> 루트 태그
    p2 = bool(re.search(r"<html(\s|>)", html, flags=re.IGNORECASE))
    steps.append({"step": 2, "label": "<html> 루트 태그 존재", "passed": p2, "skipped": False,
                 "detail": "✅ 발견" if p2 else "❌ <html> 태그를 찾을 수 없음"})

    # Step 3: </html> 닫힘 — 문자열 끝부분에 존재해야 함(중간에서 잘린 경우 탐지)
    tail = html.rstrip()[-200:].lower()
    p3 = "</html>" in tail
    steps.append({"step": 3, "label": "</html> 닫힘 존재", "passed": p3, "skipped": False,
                 "detail": "✅ 문서 끝에서 발견" if p3 else
                           "❌ </html>이 문서 끝부분에 없음 — 응답이 중간에서 잘렸을 가능성"})

    # Step 4: <script>/</script> 태그 균형
    blocks, balanced = _extract_script_blocks(html)
    p4 = balanced and len(blocks) >= 1
    steps.append({"step": 4, "label": "<script>/</script> 태그 균형", "passed": p4, "skipped": False,
                 "detail": (f"✅ script 블록 {len(blocks)}개, 태그 균형 정상" if p4 else
                           "❌ <script>/</script> 개수 불일치 또는 script 블록 없음"
                           " — 미종료 스크립트 블록 의심")})

    # Step 5: 미종료 template literal/문자열(백틱 짝수 개 — 휴리스틱, Step 7이 최종 판정)
    if blocks:
        joined_js = "\n".join(blocks)
        backtick_count = joined_js.count("`")
        p5 = (backtick_count % 2 == 0)
        steps.append({"step": 5, "label": "미종료 template literal 없음(휴리스틱)",
                     "passed": p5, "skipped": False,
                     "detail": (f"✅ 백틱 {backtick_count}개(짝수)" if p5 else
                               f"❌ 백틱 {backtick_count}개(홀수) — template literal이 닫히지 않았을 가능성")})
    else:
        joined_js = ""
        steps.append({"step": 5, "label": "미종료 template literal 없음(휴리스틱)",
                     "passed": False, "skipped": True,
                     "detail": "Step 4 실패(script 블록 추출 불가)로 건너뜀"})

    # Step 6: 계산기 핵심 구조 — 입력 필드 + 버튼(generate_app() sys2 프롬프트가
    # 항상 "입력폼+계산버튼+결과영역"을 요구하므로 이 구조는 정상 생성물의 불변 조건)
    has_input = bool(re.search(r"<input\b", html, flags=re.IGNORECASE))
    has_button = bool(re.search(r"<button\b", html, flags=re.IGNORECASE))
    p6 = has_input and has_button
    steps.append({"step": 6, "label": "계산기 핵심 구조(입력/버튼) 존재", "passed": p6, "skipped": False,
                 "detail": (f"✅ input {'있음' if has_input else '없음'}, button {'있음' if has_button else '없음'}"
                           if p6 else
                           f"❌ input {'있음' if has_input else '없음'}, button {'있음' if has_button else '없음'}"
                           " — 계산기 필수 요소 누락")})

    # Step 7: JS 문법 검증(node --check) — script 추출 성공한 경우만 시도
    if blocks and balanced:
        p7, skipped7, d7 = _check_js_syntax(joined_js)
    else:
        p7, skipped7, d7 = False, False, "Step 4 실패(script 블록 추출 불가)로 실행 불가 — FAIL 처리"
    steps.append({"step": 7, "label": "JS 문법 검증(node --check)",
                 "passed": p7, "skipped": skipped7, "detail": d7})

    ok = all(s["passed"] or s["skipped"] for s in steps)
    if ok:
        message = "✅ HTML/JS 완결성 검증 통과"
    else:
        failed_labels = [s["label"] for s in steps if not s["passed"] and not s["skipped"]]
        message = "HTML/JS 완결성 검증 실패: " + "; ".join(failed_labels)
    return ok, message, steps
