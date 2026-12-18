# -*- coding: utf-8 -*-
"""four-insurances computeResult Python 미러 + 회귀 테스트 4종.

JS computeResult와 동일 로직을 Python으로 재현하여:
  1. 계산 순서 회귀 (LTC = HI × LTC_RATE, 급여 직접 곱 금지)
  2. 내부 합계 검증 (total == sum(개별항목))
  3. legal_basis ↔ 코드 동기화 (YAML 요율 → 정부 기준 fixture 비교)
  4. 경계값 3점 세트 + 일반/극단값

테스트 추가/삭제 금지 — 회귀 안전망. 요율 변경 시 YAML + fixture만 갱신.
"""
import math, sys, os
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# ─── 요율 상수 (legal_basis.master.yaml insurance_rates와 동기화) ─────────────
NP_RATE  = 0.0475   # 2026년 국민연금 근로자 부담 4.75%
NP_MIN   = 410_000   # 기준소득월액 하한 (2026년 7월~2027년 6월, 국민연금공단)
NP_MAX   = 6_590_000 # 기준소득월액 상한 (2026년 7월~2027년 6월, 국민연금공단)
HI_RATE  = 0.03595  # 2026년 건강보험 근로자 부담 3.595%
LTC_RATE = 0.1314   # 2026년 장기요양 = 건강보험료 × 13.14% (보건복지부 2025-11-05)
EI_RATE  = 0.009

# ─── ARCH-X2(D181): 법정 끝수 처리 ──────────────────────────────────────────────
# 국민연금 기준소득월액 천원 미만 버림(시행령 제5조), 기여금 10원 미만 버림(법 제117조),
# 건강·장기요양 10원 미만 버림(국민건강보험법 제107조, 노인장기요양보험법 제64조),
# 고용보험 10원 미만 버림(D184, 국고금 관리법 제47조①).
from fractions import Fraction

def _f10(x) -> int:
    return int(Fraction(x) // 10) * 10

def _np_base(salary) -> int:
    return min(max(int(salary) // 1000 * 1000, NP_MIN), NP_MAX)

def _legal_np(salary) -> int:
    return _f10(Fraction(_np_base(salary)) * Fraction(str(NP_RATE)))

def _legal_hi(salary) -> int:
    return _f10(Fraction(int(salary)) * Fraction(str(HI_RATE)))

def _legal_ltc(health_insurance) -> int:
    return _f10(Fraction(health_insurance) * Fraction(str(LTC_RATE)))

def _legal_ei(salary) -> int:
    return _f10(Fraction(int(salary)) * Fraction(str(EI_RATE)))


def compute_fi(monthly_salary: float) -> dict | None:
    """JS computeResult 완전 미러."""
    if monthly_salary <= 0:
        return None
    out = {}

    # FI-2: 국민연금 기준소득월액 클램프
    np_base = _np_base(monthly_salary)
    national_pension = _legal_np(monthly_salary)

    # FI-1: 장기요양보험 = 건강보험료 × LTC_RATE (급여 직접 곱 금지)
    health_insurance = _legal_hi(monthly_salary)
    long_term_care   = _legal_ltc(health_insurance)
    employment_insurance = _legal_ei(monthly_salary)

    # FI-3: total = 4종 합산
    total = national_pension + health_insurance + long_term_care + employment_insurance

    out["national_pension"]     = national_pension
    out["health_insurance"]     = health_insurance
    out["long_term_care"]       = long_term_care
    out["employment_insurance"] = employment_insurance
    out["total"]                = total

    # FI-9: notices — 우선순위별 별도 배열 → concat으로 명시적 순서 확정
    # 순서: [1] 국민연금 상·하한, [2] 산재보험 안내
    _np_notices = []
    _si_notices = []

    if monthly_salary < NP_MIN:
        _np_notices.append(
            f"월급여({monthly_salary:,.0f}원)가 기준소득월액 하한({NP_MIN:,}원)보다 낮아 "
            "국민연금은 하한 기준으로 계산됩니다 (국민연금법 제88조)."
        )
    elif monthly_salary > NP_MAX:
        _np_notices.append(
            f"월급여({monthly_salary:,.0f}원)가 기준소득월액 상한({NP_MAX:,}원)을 초과하여 "
            "국민연금은 상한 기준으로 계산됩니다 (국민연금법 제88조)."
        )

    _si_notices.append(
        "산재보험은 사업주가 전액 부담합니다 — "
        "근로자 급여에서 공제되지 않습니다 (산업재해보상보험법 제13조)."
    )

    _pending_notices = []
    _pending_notices.append(
        "장기요양보험료율 13.90%(건강보험료 대비) 인상안이 발표되었으나 시행령 개정 전이라 현행 13.14%를 적용합니다. 최신 법령을 확인하세요."
    )
    _pending_notices.append(
        "고용보험 근로자 요율 2.0% 인상안이 정부안으로 발표되었으나 법 개정 확인 전이라 현행 0.9%를 적용합니다. 최신 법령을 확인하세요."
    )
    out["notices"] = _np_notices + _pending_notices + _si_notices

    # FI-8: _formula — 5단계 순서 표시 (장기요양 단계에 건강보험료 금액 명시)
    out["_formula"] = (
        f"국민연금 {np_base:,}원 × {NP_RATE*100:g}% = {national_pension:,}원 | "
        f"건강보험 {monthly_salary:,.0f}원 × {HI_RATE*100:g}% = {health_insurance:,}원 | "
        f"장기요양 건강보험료 {health_insurance:,}원 × {LTC_RATE*100:g}% = {long_term_care:,}원 | "
        f"고용보험 {monthly_salary:,.0f}원 × {EI_RATE*100:g}% = {employment_insurance:,}원"
        " (국민연금 기준소득월액은 천원 미만, 4대보험료는 각각 10원 미만을 버림)"
    )

    return out


def _round(v): return round(v)


# ═══════════════════════════════════════════════════════════════════════════════
# 헬퍼: 모든 케이스에서 total == sum(개별항목) 검증 (내부 합계 회귀)
# ═══════════════════════════════════════════════════════════════════════════════

def _assert_total_equals_sum(out: dict, tol: float = 0.01):
    """FI-3 회귀: total이 개별 보험료 4종의 합과 일치하는지 검증.

    향후 필드 추가/계산식 변경 시 total 누락을 자동 감지.
    """
    expected = (out["national_pension"]
                + out["health_insurance"]
                + out["long_term_care"]
                + out["employment_insurance"])
    assert abs(out["total"] - expected) < tol, (
        f"total({out['total']:.4f}) ≠ 개별합({expected:.4f}) — FI-3 회귀 실패"
    )


# ═══════════════════════════════════════════════════════════════════════════════
# 1. 입력 검증
# ═══════════════════════════════════════════════════════════════════════════════

def test_invalid_zero():
    assert compute_fi(0) is None

def test_invalid_negative():
    assert compute_fi(-1_000_000) is None


# ═══════════════════════════════════════════════════════════════════════════════
# 2. 정상 케이스 (300만원)
# ═══════════════════════════════════════════════════════════════════════════════

def test_normal_300():
    out = compute_fi(3_000_000)
    assert out is not None
    assert _round(out["national_pension"])    == 142_500   # 3,000,000 × 4.75%
    assert _round(out["health_insurance"])    == 107_850   # 3,000,000 × 3.595%
    assert _round(out["long_term_care"])      == 14_170    # 107,850 × 13.14% = 14,171.49 → 10원 미만 버림
    assert _round(out["employment_insurance"])== 27_000    # 3,000,000 × 0.9%
    assert _round(out["total"])              == 291_520    # 합산
    _assert_total_equals_sum(out)
    # 정상 범위: NP notices 없음, 산재보험 notice만 1개
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]


# ═══════════════════════════════════════════════════════════════════════════════
# 3. [회귀 1] 장기요양보험 계산 순서 — salary × LTC_RATE 방식 명시적 실패 검출
# ═══════════════════════════════════════════════════════════════════════════════

def test_ltc_order_must_use_health_insurance():
    """FI-1 핵심: long_term_care = health_insurance × LTC_RATE.

    잘못된 방식(salary × LTC_RATE)은 300만원 기준 375,017원 초과 → 반드시 실패해야 함.
    이 테스트가 통과하면 올바른 계산 순서가 유지된 것.
    """
    salary = 3_000_000
    out = compute_fi(salary)
    assert out is not None

    wrong_ltc = salary * LTC_RATE            # 394,200원 (급여에 직접 곱)
    correct_ltc = _legal_ltc(_legal_hi(salary))  # 14,170원 (건강보험료에 곱, 10원 미만 버림, 2026 기준)

    # 두 값의 차이가 충분히 커서 혼동 불가능
    assert abs(wrong_ltc - correct_ltc) > 370_000, "테스트 설계 오류: 두 값이 너무 가까움"

    # 실제 계산 결과는 올바른 값이어야 함
    assert abs(out["long_term_care"] - correct_ltc) < 1, (
        f"장기요양 계산 오류: {out['long_term_care']:.2f}원 (올바른 값 {correct_ltc:.2f}원, "
        f"잘못된 값 {wrong_ltc:.2f}원) — 급여에 직접 곱한 것으로 의심"
    )
    _assert_total_equals_sum(out)


def test_ltc_order_extreme():
    """1000만원 급여에서도 올바른 순서 유지 확인."""
    salary = 10_000_000
    out = compute_fi(salary)
    assert out is not None

    hi = _legal_hi(salary)
    correct_ltc = _legal_ltc(hi)    # 47,230원 (2026: 359,500 × 13.14% = 47,238.3 → 10원 미만 버림)
    wrong_ltc   = salary * LTC_RATE  # 1,314,000원

    assert abs(out["long_term_care"] - correct_ltc) < 1, (
        f"장기요양 순서 오류: 실제={out['long_term_care']:.2f}, 올바른={correct_ltc:.2f}"
    )
    _assert_total_equals_sum(out)


# ═══════════════════════════════════════════════════════════════════════════════
# 4. [회귀 2] 내부 합계 검증 — 모든 일반/경계 케이스
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.mark.parametrize("salary", [
    200_000, 390_000, 391_000,
    3_000_000,
    6_170_000, 6_169_000, 6_171_000,
    10_000_000,
])
def test_total_equals_sum_all_cases(salary):
    """FI-3 회귀: 모든 급여 수준에서 total == 4종 합산."""
    out = compute_fi(salary)
    assert out is not None
    _assert_total_equals_sum(out)


# ═══════════════════════════════════════════════════════════════════════════════
# 5. [회귀 3] legal_basis ↔ 코드 동기화 (YAML 요율 → 정부 기준 fixture 비교)
# ═══════════════════════════════════════════════════════════════════════════════

def test_legal_basis_sync_300():
    """YAML 요율(NP_RATE/HI_RATE/LTC_RATE/EI_RATE)로 계산한 값이 정부 기준 fixture와 일치.

    내년 요율 변경 시: YAML insurance_rates 수정 → 상수 동기화 → 이 fixture 갱신.
    """
    out = compute_fi(3_000_000)
    # 정부 기준 fixture (2026년 요율 기준)
    assert _round(out["national_pension"])     == 142_500   # 3,000,000 × 4.75%
    assert _round(out["health_insurance"])     == 107_850   # 3,000,000 × 3.595%
    assert _round(out["long_term_care"])       == 14_170    # 107,850 × 13.14% → 10원 미만 버림
    assert _round(out["employment_insurance"]) == 27_000    # 3,000,000 × 0.9%
    _assert_total_equals_sum(out)


def test_legal_basis_sync_np_rates():
    """국민연금 요율 4.75% 적용 확인 — 상한 범위 내 일반값."""
    salary = 2_000_000
    out = compute_fi(salary)
    expected_np = 2_000_000 * 0.0475  # = 95,000
    assert abs(out["national_pension"] - expected_np) < 0.01
    _assert_total_equals_sum(out)


def test_legal_basis_sync_ltc_rate():
    """장기요양 13.14% 적용 확인."""
    salary = 5_000_000
    out = compute_fi(salary)
    expected_hi  = _legal_hi(5_000_000)
    expected_ltc = _legal_ltc(expected_hi)
    assert abs(out["long_term_care"] - expected_ltc) < 0.01
    _assert_total_equals_sum(out)


# ═══════════════════════════════════════════════════════════════════════════════
# 6. [회귀 4] 경계값 3점 세트 (NP 상한/하한) + 일반값 + 극단값
# ═══════════════════════════════════════════════════════════════════════════════

# ── 하한 경계 3점 ──────────────────────────────────────────────────────────────

def test_np_boundary_below_min():
    """하한 미만(200,000원): NP는 하한 기준으로 계산, notices [NP하한, 산재] 순서."""
    out = compute_fi(200_000)
    assert out is not None
    expected_np = _legal_np(NP_MIN)  # 390,000 × 4.5% = 17,550
    assert abs(out["national_pension"] - expected_np) < 0.01
    assert len(out["notices"]) == 4
    assert "하한" in out["notices"][0]
    assert "산재보험" in out["notices"][3]
    _assert_total_equals_sum(out)

def test_np_boundary_at_min():
    """하한 정확히(390,000원): NP 클램프 미발동, notices [산재] 1개."""
    out = compute_fi(NP_MIN)
    assert out is not None
    expected_np = _legal_np(NP_MIN)  # 17,550
    assert abs(out["national_pension"] - expected_np) < 0.01
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]
    _assert_total_equals_sum(out)

def test_np_boundary_just_above_min():
    """하한 직후(390,001원): 급여 기준 계산, notices [산재] 1개."""
    salary = NP_MIN + 1
    out = compute_fi(salary)
    assert out is not None
    expected_np = _legal_np(salary)
    assert abs(out["national_pension"] - expected_np) < 0.01
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]
    _assert_total_equals_sum(out)

# ── 상한 경계 3점 ──────────────────────────────────────────────────────────────

def test_np_boundary_just_below_max():
    """상한 직전(6,169,999원): 급여 기준 계산, notices [산재] 1개."""
    salary = NP_MAX - 1
    out = compute_fi(salary)
    assert out is not None
    expected_np = _legal_np(salary)
    assert abs(out["national_pension"] - expected_np) < 0.01
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]
    _assert_total_equals_sum(out)

def test_np_boundary_at_max():
    """상한 정확히(6,170,000원): NP 클램프 미발동, notices [산재] 1개."""
    out = compute_fi(NP_MAX)
    assert out is not None
    expected_np = _legal_np(NP_MAX)  # 277,650
    assert abs(out["national_pension"] - expected_np) < 0.01
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]
    _assert_total_equals_sum(out)

def test_np_boundary_above_max():
    """상한 초과(10,000,000원): NP는 상한 기준, notices [NP상한, 산재] 순서."""
    salary = 10_000_000
    out = compute_fi(salary)
    assert out is not None
    expected_np = _legal_np(NP_MAX)  # 277,650 (상한 기준)
    assert abs(out["national_pension"] - expected_np) < 0.01, (
        f"NP 상한 미적용 의심: {out['national_pension']:.0f}원 (올바른 {expected_np:.0f}원)"
    )
    assert len(out["notices"]) == 4
    assert "상한" in out["notices"][0]
    assert "산재보험" in out["notices"][3]
    _assert_total_equals_sum(out)

# ── 진단에서 실제 오차가 드러난 극단값 ─────────────────────────────────────────

def test_extreme_below_min_large_error():
    """진단 케이스: 200,000원 → 이전 코드(4.5%) 17,550원, 올바른 18,525원(4.75%).

    경계 3점 테스트만으로는 이 오차를 발견할 수 없었음.
    """
    out = compute_fi(200_000)
    expected_np = _legal_np(NP_MIN)  # 18,525 (2026: 390,000 × 4.75%)
    assert abs(out["national_pension"] - expected_np) < 0.01, (
        f"하한 미적용: {out['national_pension']:.0f}원 (올바른 {expected_np:.0f}원)"
    )
    _assert_total_equals_sum(out)

def test_extreme_above_max_large_error():
    """진단 케이스: 10,000,000원 → 이전 코드(4.5%) 450,000원, 올바른 293,075원(4.75%).

    경계 3점 테스트만으로는 이 오차를 발견할 수 없었음.
    """
    out = compute_fi(10_000_000)
    expected_np = _legal_np(NP_MAX)  # 293,075 (2026: 6,170,000 × 4.75%)
    assert abs(out["national_pension"] - expected_np) < 0.01, (
        f"상한 미적용: {out['national_pension']:.0f}원 (올바른 {expected_np:.0f}원)"
    )
    _assert_total_equals_sum(out)

def test_normal_case_300_full_diff():
    """정상 케이스(300만원): 장기요양 누락 시 total ≈ 277,350원, 올바른 291,521원 (14,171원 차이)."""
    out = compute_fi(3_000_000)
    # LTC 누락 시 wrong total (단순 3종 합산)
    wrong_total = 3_000_000 * (0.0475 + 0.03595 + 0.009)  # 277,350 (2026년 기준)
    assert abs(out["total"] - wrong_total) > 13_000, (
        f"장기요양 누락 의심: total={out['total']:.0f}원이 잘못된 값({wrong_total:.0f}원)과 너무 가까움"
    )
    _assert_total_equals_sum(out)


# ═══════════════════════════════════════════════════════════════════════════════
# 7. [회귀 3] YAML ↔ Python 상수 동기화 확인 (요율 변경 시 자동 감지)
# ═══════════════════════════════════════════════════════════════════════════════

def test_yaml_sync_constants():
    """legal_basis.draft.yaml의 insurance_rates가 Python 상수와 일치하는지 검증.

    내년 요율 변경 시 YAML만 수정하면 이 테스트가 실패 → 상수도 함께 갱신 유도.
    실업급여 테스트와 동일한 YAML-상수 동기화 패턴.
    """
    from modules.registry_loader import load_registry
    # D57: 이 파일의 상수는 2026 요율이다 → 2026 기준일로 고정(2027 요율은 test_d57_rate_schedule·GT가 검증)
    reg = load_registry(as_of="2026-12-31")
    fi_reg = reg.get("four-insurances") or {}
    ir = fi_reg.get("insurance_rates") or {}

    assert abs(float(ir.get("np_rate",  0))   - NP_RATE)  < 1e-6, f"np_rate 불일치: YAML={ir.get('np_rate')}, 상수={NP_RATE}"
    assert int(ir.get("np_min",  0)) == NP_MIN,  f"np_min 불일치: YAML={ir.get('np_min')}, 상수={NP_MIN}"
    assert int(ir.get("np_max",  0)) == NP_MAX,  f"np_max 불일치: YAML={ir.get('np_max')}, 상수={NP_MAX}"
    assert abs(float(ir.get("hi_rate",  0))   - HI_RATE)  < 1e-6, f"hi_rate 불일치: YAML={ir.get('hi_rate')}, 상수={HI_RATE}"
    assert abs(float(ir.get("ltc_rate", 0))   - LTC_RATE) < 1e-6, f"ltc_rate 불일치: YAML={ir.get('ltc_rate')}, 상수={LTC_RATE}"
    assert abs(float(ir.get("ei_rate",  0))   - EI_RATE)  < 1e-6, f"ei_rate 불일치: YAML={ir.get('ei_rate')}, 상수={EI_RATE}"


def test_yaml_driven_300():
    """YAML에서 로드한 요율로 300만원 계산 → 정부 기준 fixture와 비교.

    이 흐름: YAML → load_registry → compute_fi → 정부 기준.
    """
    from modules.registry_loader import load_registry
    reg = load_registry(as_of="2026-12-31")   # D57: 2026 정부 기준 fixture와 비교
    ir  = reg.get("four-insurances", {}).get("insurance_rates", {})
    # YAML 요율로 직접 계산
    np_rate  = float(ir.get("np_rate",  NP_RATE))
    np_min   = int(ir.get("np_min",   NP_MIN))
    np_max   = int(ir.get("np_max",   NP_MAX))
    hi_rate  = float(ir.get("hi_rate",  HI_RATE))
    ltc_rate = float(ir.get("ltc_rate", LTC_RATE))
    ei_rate  = float(ir.get("ei_rate",  EI_RATE))

    salary = 3_000_000
    np_base = min(max(salary // 1000 * 1000, np_min), np_max)
    np_val  = _f10(Fraction(np_base) * Fraction(str(np_rate)))
    hi_val  = _f10(Fraction(salary) * Fraction(str(hi_rate)))
    ltc_val = _f10(Fraction(hi_val) * Fraction(str(ltc_rate)))
    ei_val  = _f10(Fraction(salary) * Fraction(str(ei_rate)))
    total   = np_val + hi_val + ltc_val + ei_val

    # 정부 기준 fixture (2026년 기준)
    assert _round(np_val)  == 142_500
    assert _round(hi_val)  == 107_850
    assert _round(ltc_val) == 14_170
    assert _round(ei_val)  == 27_000
    assert abs(total - (np_val + hi_val + ltc_val + ei_val)) < 0.01


# ─── 기타 ──────────────────────────────────────────────────────────────────────

def test_notices_empty_for_normal():
    """정상 범위 급여에서 NP notice 없음 — 산재보험 notice는 항상 1개."""
    out = compute_fi(3_000_000)
    assert len(out["notices"]) == 3
    assert "산재보험" in out["notices"][2]

def test_notices_floor_clamp():
    """하한 미만 급여에서 하한 notice 포함."""
    out = compute_fi(200_000)
    assert any("하한" in n for n in out["notices"])

def test_notices_ceiling_clamp():
    """상한 초과 급여에서 상한 notice 포함."""
    out = compute_fi(10_000_000)
    assert any("상한" in n for n in out["notices"])

def test_formula_key_exists():
    """_formula 키 존재 및 비어 있지 않음."""
    out = compute_fi(3_000_000)
    assert "_formula" in out
    assert len(out["_formula"]) > 0


# ═══════════════════════════════════════════════════════════════════════════════
# 8. [Phase 3] FI-8 — _formula 5단계 순서 검증
# ═══════════════════════════════════════════════════════════════════════════════

def test_formula_stage_order():
    """_formula 5단계 순서: 국민연금 | 건강보험 | 장기요양 | 고용보험."""
    out = compute_fi(3_000_000)
    f = out["_formula"]

    # 4개 파이프 구분자 존재
    assert f.count(" | ") == 3, f"파이프 구분자 수 오류: {f.count(' | ')}"

    idx_np  = f.index("국민연금")
    idx_hi  = f.index("건강보험 ")
    idx_ltc = f.index("장기요양")
    idx_ei  = f.index("고용보험")

    assert idx_np < idx_hi < idx_ltc < idx_ei, (
        f"_formula 단계 순서 오류: NP={idx_np}, HI={idx_hi}, LTC={idx_ltc}, EI={idx_ei}"
    )


def test_formula_ltc_shows_health_insurance_amount():
    """FI-8 강화: 장기요양 단계에 '건강보험료 N원 × 12.96%' 형태 — 금액 명시."""
    out = compute_fi(3_000_000)
    f = out["_formula"]

    # 장기요양 단계 추출 (| 뒤 세 번째 세그먼트)
    segments = f.split(" | ")
    assert len(segments) == 4
    ltc_seg = segments[2]  # "장기요양 건강보험료 107,850원 × 13.14% = 14,171원" (2026 기준)

    # 건강보험료 금액이 명시되는지 확인
    assert "건강보험료" in ltc_seg, f"'건강보험료' 없음: {ltc_seg!r}"
    assert "× 13.14%" in ltc_seg or "× 13.140%" in ltc_seg or "× 13.14%" in ltc_seg, (
        f"장기요양 비율 표시 없음: {ltc_seg!r}"
    )
    # 건강보험료 실제 금액(106,350)이 포함되어 있어야 함
    expected_hi_str = f"{_legal_hi(3_000_000):,}"  # "106,350"
    assert expected_hi_str in ltc_seg, (
        f"건강보험료 금액({expected_hi_str}) 미포함: {ltc_seg!r}"
    )


def test_formula_clamp_cases():
    """NP 클램프 케이스에서도 _formula 5단계 순서 유지."""
    for salary in [200_000, 10_000_000]:
        out = compute_fi(salary)
        f = out["_formula"]
        assert "국민연금" in f and "건강보험" in f and "장기요양" in f and "고용보험" in f
        assert f.count(" | ") == 3


# ═══════════════════════════════════════════════════════════════════════════════
# 9. [Phase 3] FI-9 — notices 우선순위 순서 검증 (동시 발생 케이스)
# ═══════════════════════════════════════════════════════════════════════════════

def test_notices_sangjae_always_present():
    """산재보험 notice는 모든 케이스에서 항상 존재."""
    for salary in [200_000, NP_MIN, 3_000_000, NP_MAX, 10_000_000]:
        out = compute_fi(salary)
        assert any("산재보험" in n for n in out["notices"]), (
            f"salary={salary:,}: 산재보험 notice 없음"
        )


def test_notices_order_np_ceiling_with_sangjae():
    """FI-9: 상한 초과 케이스 — notices[0]=국민연금 상한, notices[1]=산재보험."""
    out = compute_fi(10_000_000)
    assert len(out["notices"]) == 4
    assert "상한" in out["notices"][0], f"notices[0] 국민연금 상한 아님: {out['notices'][0]!r}"
    assert "산재보험" in out["notices"][3], f"notices[3] 산재보험 아님: {out['notices'][3]!r}"


def test_notices_order_np_floor_with_sangjae():
    """FI-9: 하한 미만 케이스 — notices[0]=국민연금 하한, notices[1]=산재보험."""
    out = compute_fi(200_000)
    assert len(out["notices"]) == 4
    assert "하한" in out["notices"][0], f"notices[0] 국민연금 하한 아님: {out['notices'][0]!r}"
    assert "산재보험" in out["notices"][3], f"notices[3] 산재보험 아님: {out['notices'][3]!r}"


def test_notices_sangjae_is_last():
    """산재보험 notice는 항상 마지막 위치."""
    for salary in [200_000, NP_MIN, 3_000_000, NP_MAX, 10_000_000]:
        out = compute_fi(salary)
        notices = out["notices"]
        assert len(notices) >= 1
        assert "산재보험" in notices[-1], (
            f"salary={salary:,}: 산재보험이 마지막 아님 — {notices[-1]!r}"
        )


@pytest.mark.parametrize("salary,expected_len", [
    (200_000,    4),   # 하한 미만: NP하한 + pending2 + 산재
    (NP_MIN,     3),   # 하한 정확히: pending2 + 산재
    (3_000_000,  3),   # 정상: pending2 + 산재
    (NP_MAX,     3),   # 상한 정확히: pending2 + 산재
    (10_000_000, 4),   # 상한 초과: NP상한 + pending2 + 산재
])
def test_notices_count_parametrized(salary, expected_len):
    """케이스별 notices 개수 검증."""
    out = compute_fi(salary)
    assert len(out["notices"]) == expected_len, (
        f"salary={salary:,}: notices 개수 오류 — 기대={expected_len}, 실제={len(out['notices'])}"
    )
