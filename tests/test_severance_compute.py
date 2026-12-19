# -*- coding: utf-8 -*-
"""tests/test_severance_compute.py — 퇴직금 computeResult 회귀 테스트 (영구 등록)

2026-07-19 버그 수정(SP-1/SP-3/SP-4) 이후 안전망.
CQ-17-09(2026-12-19): 운영 JS와 미러를 동기화했다.
  - 계속근로 1년 판정은 일수(365)가 아니라 달력 기준(입사일의 1년 뒤 같은 날,
    2/29 입사는 대응일이 없으면 그 달 말일 만료 후 다음 날)이다(D52-a).
  - 퇴직일이 입사일과 같거나 앞서면 None(입력 오류)이다.
  - 정상 계산에도 기준·가정 notice 3건(30일분 기준, 14일 지급기한, 15시간 요건)을 표시한다.
  - 1년 미만 notice는 취업규칙·근로계약 특약 가능성을 함께 안내한다.
"""
import calendar
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

# ── 검증 대상: app_generator._compute_js()의 date_based 분기와 동일한 Python 구현 ──
NOTICE_BASIS = (
    "퇴직금은 1일 평균임금 × 30일 × (재직일수 ÷ 365) 기준입니다. "
    "입력한 평균 월임금은 30일분 평균임금으로 보아 계산했습니다 (근로자퇴직급여 보장법 제8조). "
    "실제 1일 평균임금은 퇴직 사유 발생일 이전 3개월 임금총액 ÷ 3개월 총일수로 산정하며, "
    "평균임금이 통상임금보다 적으면 통상임금을 적용합니다 (근로기준법 제2조)."
)
NOTICE_DEADLINE = (
    "퇴직금은 지급사유가 발생한 날부터 14일 이내에 지급해야 합니다 (근로자퇴직급여 보장법 제9조)."
)
NOTICE_PART_TIME = (
    "4주간 평균하여 1주 소정근로시간이 15시간 미만인 근로자는 법정 퇴직금 대상에서 제외됩니다 "
    "(근로자퇴직급여 보장법 제4조). 이 계산기는 주간 근로시간을 입력받지 않으므로 "
    "15시간 이상 여부를 별도로 확인하세요."
)
NOTICE_UNDER_ONE_YEAR = (
    "계속근로기간이 1년 미만이면 법정 퇴직금 지급 의무가 없습니다 "
    "(근로자퇴직급여 보장법 제4조·제8조). 다만 취업규칙이나 근로계약에서 지급하기로 한 경우에는 그에 따릅니다."
)


def _one_year_reached_on(s: date) -> date:
    """계속근로 1년이 충족되는 가장 이른 퇴직일(달력 기준, 민법 제160조)."""
    y = s.year + 1
    last = calendar.monthrange(y, s.month)[1]
    if s.day > last:
        return date(y, s.month + 1, 1)
    return date(y, s.month, s.day)


def _date_diff(start: str, end: str):
    if not start or not end:
        return None
    try:
        s = date.fromisoformat(start)
        e = date.fromisoformat(end)
        return (e - s).days, s, e
    except ValueError:
        return None


def compute_severance(avg_monthly_wage: float, start_date: str, end_date: str) -> dict | None:
    """JS computeResult(severance-pay) Python 미러. None → JS null."""
    parsed = _date_diff(start_date, end_date)
    if parsed is None:
        return None
    total_days, s, e = parsed
    # CQ-17-09: 퇴직일이 입사일과 같거나 앞서면 기간 오류 → null
    if total_days <= 0:
        return None
    if avg_monthly_wage <= 0:
        return None

    out = {"notices": []}
    if e < _one_year_reached_on(s):
        out["severance_pay"] = 0.0
        out["notices"].append(NOTICE_UNDER_ONE_YEAR)
        out["_detail"] = [{"label": "재직일수", "value": f"{total_days}일 (1년 미만)"}]
        out["_formula"] = f"{total_days}일 근무 — 계속근로 1년 미만으로 퇴직금 미발생"
    else:
        result = avg_monthly_wage * (total_days / 365)
        out["severance_pay"] = result
        out["_detail"] = [{"label": "재직일수", "value": f"{total_days}일"}]
        out["_formula"] = (
            f"{avg_monthly_wage:,.0f}원(30일분) × ({total_days}÷365) = {int(result + 0.5):,}원"
        )
    out["notices"].extend([NOTICE_BASIS, NOTICE_DEADLINE, NOTICE_PART_TIME])
    return out


# ── 헬퍼 ──────────────────────────────────────────────────────────────────────
def _datestr(base: date, delta_days: int) -> str:
    return (base + timedelta(days=delta_days)).isoformat()


START = date(2025, 1, 1)   # 평년 시작: 365일 = 달력 1년
S = START.isoformat()


def _end(days: int) -> str:
    return _datestr(START, days)


# ── 7+1개 핵심 케이스 ────────────────────────────────────────────────────────
def run_tests():
    cases = [
        # SP-1: 1년 경계 4점 세트 (1년 미만 여부는 달력 기준)
        ("재직 1일   → 0원+안내",   3_000_000, S, _end(1),   0.0,         True,  False),
        ("재직 364일 → 0원+안내",   3_000_000, S, _end(364), 0.0,         True,  False),
        ("재직 365일 → 정상계산",   3_000_000, S, _end(365), 3_000_000.0, False, False),
        ("재직 366일 → 정상계산",   3_000_000, S, _end(366), 3_008_219.0, False, False),
        # SP-3: 날짜 미입력 → None
        ("날짜 미입력 → None",      3_000_000, "",           "",           None,  None,  True),
        # SP-4: 평균임금 0/음수 → None
        ("평균임금 음수 → None",    -1_000_000, S, _end(365), None,        None,  True),
        ("평균임금 0   → None",     0,           S, _end(365), None,        None,  True),
        # 정상 케이스: 월300만 × 2년
        ("정상(300만×730일)→600만", 3_000_000, S, _end(730), 6_000_000.0, False, False),
    ]

    all_ok = True
    print("=" * 72)
    print(" 퇴직금 computeResult 회귀 테스트 — 8케이스")
    print("=" * 72)

    for desc, wage, sd, ed, exp_wa, exp_below, exp_null in cases:
        result = compute_severance(wage, sd, ed)
        if exp_null:
            ok = result is None
            detail = "None(입력오류)" if result is None else f"unexpected:{result}"
        else:
            ok = result is not None
            if ok and exp_wa is not None:
                ok = ok and abs(result["severance_pay"] - exp_wa) < 1.0
            if ok and exp_below is not None:
                has_below = any("1년 미만" in n for n in result.get("notices", []))
                ok = ok and (has_below == exp_below)
            detail = (
                f"sp={result['severance_pay']:,.1f}  notices={len(result.get('notices', []))}건"
                if result else "None"
            )

        mark = "OK" if ok else "NG"
        if not ok:
            all_ok = False
        print(f"[{mark}] {desc}")
        print(f"     임금={wage:,}원 / {sd}~{ed}  →  {detail}")
        if result and result.get("_formula"):
            print(f"     _formula: {result['_formula']}")
        if result and result.get("notices"):
            for n in result["notices"]:
                print(f"     notice: {n}")

    print()
    print("=" * 72)
    print("전체:", "ALL PASS" if all_ok else "FAIL 있음")
    return all_ok


# pytest 호환 개별 테스트 함수 ─────────────────────────────────────────────────
def test_1day_returns_zero_with_notice():
    """SP-1: 1일 재직 → 0원 + 법령 안내."""
    r = compute_severance(3_000_000, S, _end(1))
    assert r is not None
    assert r["severance_pay"] == 0.0
    assert "1년 미만" in r["notices"][0]
    assert "근로자퇴직급여 보장법 제4조·제8조" in r["notices"][0]
    assert len(r["notices"]) == 4


def test_364days_returns_zero_with_notice():
    """SP-1: 364일 재직(평년) → 0원 + 1년 미만 안내."""
    r = compute_severance(3_000_000, S, _end(364))
    assert r is not None
    assert r["severance_pay"] == 0.0
    assert len(r["notices"]) == 4


def test_365days_computes_normally():
    """SP-1 경계: 평년 365일(정확히 1년) → 정상 계산, 1년 미만 notice 없음."""
    r = compute_severance(3_000_000, S, _end(365))
    assert r is not None
    assert abs(r["severance_pay"] - 3_000_000.0) < 1.0
    assert not any("1년 미만" in n for n in r["notices"])
    assert len(r["notices"]) == 3
    assert "30일분" in r["_formula"]


def test_366days_computes_normally():
    """SP-1: 366일 → 정상 계산."""
    r = compute_severance(3_000_000, S, _end(366))
    assert r is not None
    assert abs(r["severance_pay"] - 3_008_219.0) < 1.0
    assert r["_formula"].endswith("3,008,219원")


def test_empty_dates_returns_none():
    """SP-3: 날짜 미입력 → None."""
    assert compute_severance(3_000_000, "", "") is None
    assert compute_severance(3_000_000, S, "") is None
    assert compute_severance(3_000_000, "", _end(365)) is None


def test_negative_wage_returns_none():
    """SP-4: 음수 임금 → None."""
    assert compute_severance(-1_000_000, S, _end(365)) is None


def test_zero_wage_returns_none():
    """SP-4: 0원 임금 → None."""
    assert compute_severance(0, S, _end(365)) is None


def test_normal_case_2years():
    """정상: 월300만×730일 → 6,000,000원."""
    r = compute_severance(3_000_000, S, _end(730))
    assert r is not None
    assert abs(r["severance_pay"] - 6_000_000.0) < 1.0
    assert len(r["notices"]) == 3


def test_formula_string_populated():
    """정상 케이스 _formula 생성 확인."""
    r = compute_severance(3_000_000, S, _end(365))
    assert r is not None
    assert r["_formula"] and "원" in r["_formula"]


def test_seo_article_example():
    """SEO 글 예시: 월300만×2년=600만원 정합성."""
    r = compute_severance(3_000_000, S, _end(730))
    assert r is not None
    assert abs(r["severance_pay"] - 6_000_000.0) < 1.0


def test_longterm_10years():
    """장기근속: 월500만×10년(3650일)=5천만원."""
    r = compute_severance(5_000_000, S, _end(3650))
    assert r is not None
    assert abs(r["severance_pay"] - 50_000_000.0) < 1.0


# ── CQ-17-09 추가: 날짜 오류·달력 1년·2/29·notice 인용 ────────────────────────
def test_reversed_or_same_dates_return_none():
    """퇴직일이 입사일과 같거나 앞서면 0원+안내가 아니라 입력 오류(None)."""
    assert compute_severance(3_000_000, "2025-02-01", "2025-01-01") is None
    assert compute_severance(3_000_000, "2025-01-01", "2025-01-01") is None
    assert compute_severance(3_000_000, "2025-01-01", "2024-12-31") is None


def test_leap_year_365_days_is_not_calendar_one_year():
    """2024-01-01~2024-12-31은 365일이지만 달력 1년(2025-01-01) 전이라 0원."""
    r = compute_severance(3_000_000, "2024-01-01", "2024-12-31")
    assert r is not None
    assert r["severance_pay"] == 0.0
    assert "1년 미만" in r["notices"][0]
    # 2024-01-01~2025-01-01은 윤년을 포함한 366일이며 1년 충족
    full = compute_severance(3_000_000, "2024-01-01", "2025-01-01")
    assert full["severance_pay"] == 3_000_000 * 366 / 365
    assert not any("1년 미만" in n for n in full["notices"])


def test_feb29_start_boundary():
    """2/29 입사: 2025-02-28은 1년 미만, 2025-03-01부터 충족."""
    before = compute_severance(3_000_000, "2024-02-29", "2025-02-28")
    assert before["severance_pay"] == 0.0
    after = compute_severance(3_000_000, "2024-02-29", "2025-03-01")
    assert after["severance_pay"] == 3_000_000 * 366 / 365


def test_normal_notices_cover_official_basis():
    """정상 계산 공통 notice 3건: 30일분·통상임금, 14일 기한, 15시간 요건."""
    r = compute_severance(3_000_000, S, _end(365))
    n = r["notices"]
    assert len(n) == 3
    assert "1일 평균임금 × 30일 × (재직일수 ÷ 365)" in n[0]
    assert "근로자퇴직급여 보장법 제8조" in n[0]
    assert "통상임금" in n[0] and "근로기준법 제2조" in n[0]
    assert "14일 이내" in n[1] and "근로자퇴직급여 보장법 제9조" in n[1]
    assert "15시간 미만" in n[2] and "근로자퇴직급여 보장법 제4조" in n[2]


if __name__ == "__main__":
    ok = run_tests()
    sys.exit(0 if ok else 1)
