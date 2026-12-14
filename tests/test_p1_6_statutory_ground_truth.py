# -*- coding: utf-8 -*-
"""P1-6(2026-12-14): 퇴직금·구직급여·4대보험 Ground Truth를 실제 JS로 대조한다.

기대값: ground_truth/<slug>/v1.json (modules/statutory_reference.py 독립 산식으로 생성, 2026 기준).
대조 대상(D48-A):
  1) 생성기 출력 — app_generator._compute_js({"slug": ...}) 를 Node로 실행(다음 빌드가 낼 코드)
  2) 배포 스냅샷 — data/workspace/_site/<slug>/script.js 를 Node로 실행(지금 사용자가 쓰는 코드)
DB·네트워크를 쓰지 않는다(CI에서 그대로 실행).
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
SLUGS = ["severance-pay", "unemployment-benefit", "four-insurances"]
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def _suite(slug):
    return json.loads((ROOT / "ground_truth" / slug / "v1.json").read_text(encoding="utf-8"))


def _cases():
    return [(slug, c) for slug in SLUGS for c in _suite(slug)["cases"]]


def _ids():
    return [f"{slug}:{c['case_id']}" for slug, c in _cases()]


# 계산기 불일치 목록(target별). strict xfail: 계산기가 고쳐지면 XPASS로 실패하므로 목록에서 지운다.
# D52-a(2026-12-14): 생성기는 달력 기준 1년 판정으로 수정됨 → 생성기 목록은 비어 있다.
# 배포본(_site)은 배포 동결 중이라 옛 365일 판정 그대로다. 동결 해제 후 재빌드·배포하면 이 목록을 비운다.
_OLD_365_RULE = ("배포본은 재직일수 365일 이상이면 1년으로 본다. 2/29가 낀 기간이나 2/29 입사는 "
                 "365일이어도 달력상 1년에 하루 모자라 지급 대상이 아니다(D52 수정은 생성기에만 반영, 배포 동결).")
KNOWN_DISCREPANCIES = {
    "generator": {},
    "deployed": {
        ("severance-pay", "SP-06 윤년 걸친 1년 미달"): _OLD_365_RULE,
        ("severance-pay", "SP-08 2/29 입사 하루 모자람"): _OLD_365_RULE,
    },
}


def _js_params(target):
    out = []
    for slug, c in _cases():
        why = KNOWN_DISCREPANCIES[target].get((slug, c["case_id"]))
        marks = [pytest.mark.xfail(strict=True, reason=why)] if why else []
        out.append(pytest.param(slug, c, marks=marks, id=f"{slug}:{c['case_id']}"))
    return out


def _generator_js(slug):
    from modules.app_generator import _compute_js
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
        assert c["effective_from"] == "2026-01-01" and c["effective_to"] == "2026-12-31"


@pytest.mark.parametrize("slug,case", _cases(), ids=_ids())
def test_reference_reproduces_json(slug, case):
    """JSON 기대값이 기준 구현에서 그대로 나온다(손으로 숫자만 바뀌는 것 방지)."""
    exp = R.REFERENCES[slug](**case["inputs"])
    for k, want in case["expected_outputs"].items():
        assert abs(exp[k] - want) < 1e-5, (k, exp[k], want)


def test_known_discrepancies_point_at_real_cases():
    ids = {(slug, c["case_id"]) for slug, c in _cases()}
    for target, known in KNOWN_DISCREPANCIES.items():
        assert set(known) <= ids, target


def test_reference_constants_2026():
    assert R.UB_DAILY_MIN_2026 == 66048 and R.UB_DAILY_MAX_2026 == 68100
    assert R.four_insurances(3000000)["national_pension"] == 142500


# ── 실제 JS 대조 ───────────────────────────────────────────

@needs_node
@pytest.mark.parametrize("slug,case", _js_params("generator"))
def test_generator_js_matches_ground_truth(slug, case):
    st, got = _node_compute(_generator_js(slug), case["inputs"])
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
