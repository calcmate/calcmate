# -*- coding: utf-8 -*-
"""P1-6(2026-12-14): 퇴직금·구직급여·4대보험 Ground Truth를 실제 JS로 대조한다.

기대값: ground_truth/<slug>/v1.json (modules/statutory_reference.py 독립 산식으로 생성, 2026 기준).
대조 대상(D48-A):
  1) 생성기 출력 — app_generator._compute_js({"slug": ...}) 를 Node로 실행(다음 빌드가 낼 코드)
  2) 배포 스냅샷 — data/workspace/_site/<slug>/script.js 를 Node로 실행(지금 사용자가 쓰는 코드)
DB·네트워크를 쓰지 않는다(CI에서 그대로 실행).

2027(D57/D58): 케이스마다 effective_from이 있다. 생성기는 CALCMATE_RATE_AS_OF=effective_from으로 고정해
그 날짜에 빌드했을 때의 코드를 대조한다. 배포본은 DEPLOYED_RATE_DATE 기준으로 유효한 케이스만 대조한다.
"""
import json
import math
import shutil
from pathlib import Path

import pytest

import modules.statutory_reference as R
from modules.factory.ground_truth.validator import validate_suite_file
from modules.review_center import _node_compute

ROOT = Path(__file__).resolve().parent.parent
SLUGS = ["severance-pay", "unemployment-benefit", "four-insurances", "연말정산_환급액_계산기"]   # D66-A: 연말정산 추가
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")

# 배포 스냅샷이 빌드된 기준일. 재빌드·배포하면 그 빌드 날짜로 바꾼다.
# 2026-12-14: 동결 해제 후 전체 재빌드(_site 커밋 2ee916c). 2027 요율 반영 재빌드 때 다시 바꾼다.
DEPLOYED_RATE_DATE = "2026-12-14"
# 허용 적용기간: 2026 요율 / 2027 상반기 요율(기준소득월액 7월 조정) / 연도 무관(퇴직금 — 요율 없음)
ALLOWED_PERIODS = {("2026-01-01", "2026-12-31"), ("2027-01-01", "2027-06-30"), ("2026-01-01", None)}


def _suite(slug):
    return json.loads((ROOT / "ground_truth" / slug / "v1.json").read_text(encoding="utf-8"))


def _cases():
    return [(slug, c) for slug in SLUGS for c in _suite(slug)["cases"]]


def _valid_on(case, day):
    return case["effective_from"] <= day and (case["effective_to"] is None or day <= case["effective_to"])


def _ids():
    return [f"{slug}:{c['case_id']}" for slug, c in _cases()]


# 계산기 불일치 목록(target별). strict xfail: 계산기가 고쳐지면 XPASS로 실패하므로 목록에서 지운다.
# D52-a(2026-12-14): 생성기는 달력 기준 1년 판정으로 수정됨 → 생성기 목록은 비어 있다.
# 2026-12-14 동결 해제 후 재빌드(_site 커밋 2ee916c)로 배포본도 수정됨 → SP-06·SP-08을 목록에서 지웠다.
# D167(2026-12-15): 2027 장기요양 13.90%는 발표값(시행령 제4조 미개정)이라 계산 적용 보류 → 생성기는 2027 빌드에서도
# 13.14%를 쓴다. GT(FI27-*)는 발표값 기준이므로 시행령 개정 확인·적용 승인 전까지 strict xfail로 둔다.
_LTC_HOLD = "D167: 장기요양 2027 13.90% 발표값 계산 보류(시행령 제4조 미개정) — 적용 승인 시 목록에서 삭제"
KNOWN_DISCREPANCIES = {
    "generator": {("four-insurances", c["case_id"]): _LTC_HOLD
                  for c in _suite("four-insurances")["cases"] if c["case_id"].startswith("FI27-")},
    "deployed": {},
}


def _js_params(target):
    out = []
    for slug, c in _cases():
        if target == "deployed" and not _valid_on(c, DEPLOYED_RATE_DATE):
            continue
        why = KNOWN_DISCREPANCIES[target].get((slug, c["case_id"]))
        marks = [pytest.mark.xfail(strict=True, reason=why)] if why else []
        out.append(pytest.param(slug, c, marks=marks, id=f"{slug}:{c['case_id']}"))
    return out


def _generator_js(slug, as_of, monkeypatch):
    from modules.app_generator import _compute_js
    from modules.registry_loader import RATE_AS_OF_ENV
    monkeypatch.setenv(RATE_AS_OF_ENV, as_of)
    return _compute_js({"slug": slug})


def _deployed_js(slug):
    return (ROOT / "data" / "workspace" / "_site" / slug / "script.js").read_text(encoding="utf-8")


def _compare(case, got):
    assert isinstance(got, dict), f"결과 객체 아님: {got!r}"
    bad = []
    for k, want in case["expected_outputs"].items():
        tol = case.get("tolerance_total", case["tolerance"]) if k == "total" else case["tolerance"]
        g = got.get(k)
        if not isinstance(g, (int, float)) or isinstance(g, bool) or not math.isfinite(g) or abs(g - want) > tol:
            bad.append(f"{k}: 기대 {want} (±{tol}), 실제 {g!r}")
    return bad


# ── 파일·기준 구현 정합성 ──────────────────────────────────────

@pytest.mark.parametrize("slug", SLUGS)
def test_suite_file_is_valid(slug):
    ok, errs = validate_suite_file(ROOT / "ground_truth" / slug / "v1.json")
    assert ok, errs
    s = _suite(slug)
    assert s["calculator_id"] == slug and len(s["cases"]) >= 5
    for c in s["cases"]:
        assert (c["effective_from"], c["effective_to"]) in ALLOWED_PERIODS, c["case_id"]


@pytest.mark.parametrize("slug,case", _cases(), ids=_ids())
def test_reference_reproduces_json(slug, case):
    """JSON 기대값이 기준 구현에서 그대로 나온다(손으로 숫자만 바뀌는 것 방지)."""
    exp = R.reference(slug, case["inputs"], int(case["effective_from"][:4]))
    for k, want in case["expected_outputs"].items():
        assert abs(exp[k] - want) < 1e-5, (k, exp[k], want)


def test_known_discrepancies_point_at_real_cases():
    ids = {(slug, c["case_id"]) for slug, c in _cases()}
    for target, known in KNOWN_DISCREPANCIES.items():
        assert set(known) <= ids, target


def test_reference_constants_2026():
    assert R.UB_DAILY_MIN_2026 == 66048 and R.UB_DAILY_MAX_2026 == 68100
    assert R.four_insurances(3000000)["national_pension"] == 142500


def test_reference_constants_2027():
    """2027 확인값(보건복지부): 국민연금 근로자 5.0%, 건강 3.595% 동결, 장기요양 13.90%. 고용 0.9%는 HOLD(현행)."""
    r = R.four_insurances(3000000, year=2027)
    # ARCH-X2(D181): 장기요양은 10원 미만 버림(107,850 × 13.90% = 14,991.15 → 14,990)
    want = {"national_pension": 150000, "health_insurance": 107850, "long_term_care": 14990,
            "employment_insurance": 27000}
    for k, v in want.items():
        assert abs(r[k] - v) < 1e-6, (k, r[k])


def test_four_insurances_has_2027_cases():
    ids = [c["case_id"] for c in _suite("four-insurances")["cases"] if c["effective_from"] == "2027-01-01"]
    assert len(ids) >= 5


# ── 실제 JS 대조 ───────────────────────────────────────────

@needs_node
@pytest.mark.parametrize("slug,case", _js_params("generator"))
def test_generator_js_matches_ground_truth(slug, case, monkeypatch):
    st, got = _node_compute(_generator_js(slug, case["effective_from"], monkeypatch), case["inputs"])
    assert st == "ok", got
    bad = _compare(case, got)
    assert not bad, f"[생성기] {case['case_id']} ({case.get('note')}): " + "; ".join(bad)


@needs_node
@pytest.mark.parametrize("slug,case", _js_params("deployed"))
def test_deployed_js_matches_ground_truth(slug, case):
    st, got = _node_compute(_deployed_js(slug), case["inputs"])
    assert st == "ok", got
    bad = _compare(case, got)
    assert not bad, f"[배포본] {case['case_id']} ({case.get('note')}): " + "; ".join(bad)
