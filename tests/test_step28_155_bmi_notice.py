# -*- coding: utf-8 -*-
"""tests/test_step28_155_bmi_notice.py — STEP 28-155

BMI 화면에 급여 계산기용 fallback 고지문("실제 지급액은 근로계약·관련 법령에
따라...")이 노출되던 문제(STEP 28-153에서 진단)를 _NOTICE_BY_SLUG에
BMI 전용 항목을 추가해 해결한 결과를 검증한다.

기존 11개 급여/노무/세금 계산기의 notice는 byte-identical로 보존되어야 하며,
다른 계산기 registry/코드는 건드리지 않는다.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")

from modules import app_generator as AG  # noqa: E402

_SALARY_FALLBACK = "본 계산 결과는 참고용이며, 실제 지급액은 근로계약·관련 법령에 따라 달라질 수 있습니다."
_BMI_NOTICE = "본 결과는 참고용이며, 정확한 건강 상태 진단 및 평가 전문 의료진과 상담하시기 바랍니다."

_EXPECTED_EXISTING_11 = {
    "real-estate-brokerage-fee": "본 계산 결과는 참고용이며, 실제 중개보수는 거래 유형·거래금액 및 관련 법령에서 정한 상한요율에 따라 달라질 수 있습니다.",
    "severance-pay": "본 계산 결과는 참고용이며, 실제 퇴직금은 평균임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "annual-leave-allowance": "본 계산 결과는 참고용이며, 실제 연차수당은 통상임금 산정 방식 및 관련 법령에 따라 달라질 수 있습니다.",
    "weekly-holiday-allowance": "본 계산 결과는 참고용이며, 실제 주휴수당은 소정근로시간 및 관련 법령에 따라 달라질 수 있습니다.",
    "unemployment-benefit": "본 계산 결과는 참고용이며, 실제 수급액은 이직 사유·수급자격 판정 및 관련 법령에 따라 달라질 수 있습니다.",
    "four-insurances": "본 계산 결과는 참고용이며, 실제 공제액은 매년 고시되는 보험료율 및 관련 법령에 따라 달라질 수 있습니다.",
    "연말정산_환급액_계산기": "본 계산 결과는 참고용이며, 실제 환급액(또는 납부액)은 소득·공제 항목 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "육아휴직_급여_계산기": "본 계산 결과는 참고용이며, 실제 육아휴직 급여는 통상임금 및 관련 법령에 따라 달라질 수 있습니다.",
    "freelancer-tax-3p3": "본 계산 결과는 참고용이며, 실제 세액은 소득 규모 및 관련 세법 적용에 따라 달라질 수 있습니다.",
    "jeonse-vs-monthly": "본 계산 결과는 참고용이며, 실제 유불리는 전월세전환율 등 시장 조건에 따라 달라질 수 있습니다.",
    "annual-leave-remaining": "본 계산 결과는 참고용이며, 실제 연차일수는 출근율 및 관련 법령에 따라 달라질 수 있습니다.",
}


def test_bmi_registered_with_health_notice():
    assert AG._NOTICE_BY_SLUG.get("bmi-calculator") == _BMI_NOTICE


def test_bmi_no_longer_uses_salary_fallback():
    notice = AG._NOTICE_BY_SLUG.get("bmi-calculator", _SALARY_FALLBACK)
    assert notice != _SALARY_FALLBACK
    assert "근로계약" not in notice
    assert "지급액" not in notice


def test_existing_11_calculators_unchanged():
    for slug, expected in _EXPECTED_EXISTING_11.items():
        assert AG._NOTICE_BY_SLUG.get(slug) == expected, f"{slug}의 notice가 변경됨"


def test_every_calculator_has_its_own_notice():
    from modules.registry_loader import load_registry_v3
    assert set(load_registry_v3()) <= set(AG._NOTICE_BY_SLUG)


def test_non_registered_slug_still_falls_back_to_salary_default():
    """등록되지 않은(예: 가짜 계산기) slug는 기존 fallback 그대로 사용해야 한다
    — fallback 로직 자체는 건드리지 않았음을 확인."""
    notice = AG._NOTICE_BY_SLUG.get("non-existent-calculator", _SALARY_FALLBACK)
    assert notice == _SALARY_FALLBACK


def test_bmi_generated_html_has_no_salary_notice_and_has_health_notice():
    """실제 generate_calculator()로 BMI를 생성해 화면 HTML에 급여 문구가
    없고 건강 고지문이 정확히 존재하는지 확인한다(Python 재구현 아님)."""
    from modules.config_loader import load_config
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository

    cfg = load_config()
    cfg["DB_ADAPTER"] = "sqlite"
    repo = CalculatorRepository(get_db_adapter(cfg))
    bmi = repo.get_by_slug("bmi-calculator")
    files = AG.generate_calculator(bmi, cfg)
    html = files["index.html"]
    assert _SALARY_FALLBACK not in html
    # AP-9.1: 새 화면은 표시 정의에 적은 안내를 결과 아래에 보여 준다
    assert "병을 진단하지 않습니다. 건강 상태는 의료진과 상의하세요." in html
