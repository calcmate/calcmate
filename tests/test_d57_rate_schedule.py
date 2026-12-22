# -*- coding: utf-8 -*-
"""D57-A(2026-12-14): 레지스트리 rate_schedule — 기준일에 따라 2027 요율이 적용되는지 확인.

- 로더 단위: apply_rate_schedule / rate_as_of
- 실제 SSOT(legal_basis.master.yaml): 2026-12-31 빌드는 2026 값, 2027-01-01 빌드는 2027 확인값
- 생성 JS: 주휴수당 최저임금 경고가 2027 빌드에서 10,700원 기준으로 바뀐다
- HOLD 항목(고용보험 요율, 구직급여 상·하한)은 2027 빌드에서도 바뀌지 않는다
- D167(2026-12-15): 장기요양 13.90% 계산 보류(발표값만 기록), 실업급여 이직일 구간·하한 우선
"""
import shutil
from datetime import date

import pytest

import modules.registry_loader as RL
from modules.review_center import _node_compute

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


# ── 로더 단위 ────────────────────────────────────────────────

def test_apply_rate_schedule_by_date():
    entry = {"rates": {"a": 1, "b": 2}, "year": 2026, "rate_schedule": [
        {"effective_from": "2028-01-01", "overrides": {"rates": {"a": 3}}},
        {"effective_from": "2027-01-01", "overrides": {"rates": {"a": 2}, "year": 2027}},
    ]}
    assert RL.apply_rate_schedule(entry, date(2026, 12, 31))["rates"] == {"a": 1, "b": 2}
    got = RL.apply_rate_schedule(entry, date(2027, 1, 1))
    assert got["rates"] == {"a": 2, "b": 2} and got["year"] == 2027
    assert RL.apply_rate_schedule(entry, date(2028, 6, 1))["rates"] == {"a": 3, "b": 2}
    assert entry["rates"] == {"a": 1, "b": 2} and entry["year"] == 2026   # 원본 불변


def test_apply_rate_schedule_without_schedule_returns_same():
    e = {"rates": {"a": 1}}
    assert RL.apply_rate_schedule(e, date(2027, 1, 1)) is e


def test_rate_schedule_must_be_list():
    with pytest.raises(RL.RegistryTypeError):
        RL.apply_rate_schedule({"rate_schedule": {"x": 1}}, date(2027, 1, 1))


def test_rate_as_of_env_and_explicit(monkeypatch):
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, "2027-03-02")
    assert RL.rate_as_of() == date(2027, 3, 2)
    assert RL.rate_as_of("2026-05-01") == date(2026, 5, 1)
    monkeypatch.delenv(RL.RATE_AS_OF_ENV)
    assert isinstance(RL.rate_as_of(), date)


# ── 실제 SSOT ─────────────────────────────────────────────

def test_master_four_insurances_switches_on_2027_01_01():
    r26 = RL.load_registry(as_of="2026-12-31")["four-insurances"]["insurance_rates"]
    r27 = RL.load_registry(as_of="2027-01-01")["four-insurances"]["insurance_rates"]
    assert (r26["np_rate"], r26["hi_rate"], r26["ltc_rate"], r26["ei_rate"]) == (0.0475, 0.03595, 0.1314, 0.009)
    # D167: 장기요양 13.90%는 발표값(시행령 제4조 미개정) → 계산 적용 보류, 2027 빌드에서도 0.1314
    assert (r27["np_rate"], r27["hi_rate"], r27["ltc_rate"]) == (0.05, 0.03595, 0.1314)
    assert r27["ei_rate"] == 0.009                       # HOLD: 인상안 법 개정 확인 전
    assert (r27["np_min"], r27["np_max"]) == (410000, 6590000)   # 2027-06까지 현행
    assert r27["reference_year"] == 2027


def test_master_min_wage_switches_on_2027_01_01():
    c26 = RL.load_registry(as_of="2026-12-31")["weekly-holiday-allowance"]["compute_rules"]
    c27 = RL.load_registry(as_of="2027-01-01")["weekly-holiday-allowance"]["compute_rules"]
    assert (c26["min_wage"], c26["min_wage_year"]) == (10320, 2026)
    assert (c27["min_wage"], c27["min_wage_year"]) == (10700, 2027)


def test_unemployment_benefit_held_at_2026_values():
    """HOLD: 2027 구직급여 상한액 미확정 → 상한·하한 기준 모두 2026 값 유지."""
    ba = RL.load_registry(as_of="2027-01-01")["unemployment-benefit"]["benefit_amounts"]
    assert (ba["daily_max"], ba["min_wage_hourly"]) == (68100, 10320)


# ── 생성 JS ──────────────────────────────────────────────

def _weekly_js(monkeypatch, as_of):
    from modules.app_generator import _compute_js
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, as_of)
    # 산식은 레지스트리 주석의 코드정합 산식(hourly_wage*(weekly_hours/40*8)). 검증 대상은 최저임금 경고 주입이다.
    return _compute_js({"slug": "weekly-holiday-allowance",
                        "formula": {"weekly_holiday_pay": "hourly_wage * (weekly_hours / 40 * 8)"},
                        "input_schema": {"hourly_wage": "number", "weekly_hours": "number"},
                        "output_schema": {"weekly_holiday_pay": "number"}})


@needs_node
@pytest.mark.parametrize("as_of,warn", [("2026-12-31", False), ("2027-01-01", True)])
def test_weekly_holiday_min_wage_warning(monkeypatch, as_of, warn):
    js = _weekly_js(monkeypatch, as_of)
    st, got = _node_compute(js, {"hourly_wage": 10500, "weekly_hours": 40})
    assert st == "ok", got
    notices = " ".join(got.get("notices") or [])
    assert ("2027년 최저임금(10,700원)" in notices) is warn
    assert "2026년 최저임금" not in notices   # 10,500 ≥ 10,320


def test_year_end_tax_uses_tax_year_rates(monkeypatch):
    """D63-A: 연말정산은 귀속연도(tax_year=2026) 말일 기준 요율 — 2027 빌드에서도 2026 요율, 화면에 귀속연도 표시."""
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, "2027-01-01")
    yt = RL.load_registry()["연말정산_환급액_계산기"]
    assert yt["tax_year"] == 2026 and RL.tax_year_rates_as_of(yt) == "2026-12-31"
    from modules.app_generator import _compute_js
    js = _compute_js({"slug": "연말정산_환급액_계산기"})
    assert "var NP_RATE=0.0475;" in js and "var LTC_RATE=0.1314;" in js
    assert "2026년 귀속 기준: 총급여" in js and "2026년 귀속 기준 요율로" in js
    from modules.income_tax_calculator import compute_insurance_deduction
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, "2026-06-01")
    d26 = compute_insurance_deduction(36_000_000)
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, "2027-06-01")
    assert compute_insurance_deduction(36_000_000) == d26      # 빌드일과 무관


def test_tax_year_rates_as_of_helper():
    assert RL.tax_year_rates_as_of({"tax_year": 2027}) == "2027-12-31"
    assert RL.tax_year_rates_as_of({"tax_year": 2027, "insurance_rates_as_of": "2027-06-30"}) == "2027-06-30"
    assert RL.tax_year_rates_as_of({}) is None and RL.tax_year_rates_as_of(None) is None


# ── D167: 장기요양 발표값 보류 ─────────────────────────────────

def test_ltc_2027_announced_not_applied():
    import yaml
    from pathlib import Path
    raw = yaml.safe_load((Path(RL.__file__).resolve().parent.parent / "docs" / "legal_basis.master.yaml")
                         .read_text(encoding="utf-8"))["four-insurances"]
    for item in raw["rate_schedule"]:
        assert "ltc_rate" not in item["overrides"].get("insurance_rates", {})
    ann = {a["key"]: a for a in raw["announced_not_applied"]}
    assert ann["insurance_rates.ltc_rate"]["announced_value"] == 0.139
    assert ann["insurance_rates.ltc_rate"]["status"] == "ANNOUNCED_NOT_APPLIED"
    from modules.app_generator import _compute_js
    for as_of in ("2026-12-31", "2027-01-01"):
        import os
        os.environ[RL.RATE_AS_OF_ENV] = as_of
        try:
            js = _compute_js({"slug": "four-insurances"})
        finally:
            os.environ.pop(RL.RATE_AS_OF_ENV, None)
        assert "0.139" not in js, as_of


# ── D167: 실업급여 이직일 구간·하한 우선 ─────────────────────────

def _ub_js(monkeypatch, as_of):
    from modules.app_generator import _compute_js
    monkeypatch.setenv(RL.RATE_AS_OF_ENV, as_of)
    return _compute_js({"slug": "unemployment-benefit"})


def test_ub_benefit_periods_registry():
    ub = RL.load_registry(as_of="2026-12-15")["unemployment-benefit"]
    p = {x["separation_from"]: x for x in ub["benefit_periods"]}
    assert (p["2026-01-01"]["min_wage_hourly"], p["2026-01-01"]["daily_max"]) == (10320, 68100)
    assert (p["2027-01-01"]["min_wage_hourly"], p["2027-01-01"]["daily_max"]) == (10700, 68100)
    assert p["2027-01-01"]["min_wage_status"] == "VERIFIED"
    assert p["2027-01-01"]["daily_max_status"] == "CURRENT_LAW_AS_OF_2026-12-15"
    assert "재확인" in p["2027-01-01"]["daily_max_recheck"]
    assert ub["extra_inputs"]["separation_date"]["type"] == "date"


def test_ub_2026_build_excludes_2027_min_wage_hourly(monkeypatch):
    js = _ub_js(monkeypatch, "2026-12-31")
    assert "10700" not in js
    assert 'var PENDING_FROM = "2027-01-01";' in js


def test_ub_2027_build_includes_both_periods(monkeypatch):
    js = _ub_js(monkeypatch, "2027-01-01")
    assert '{from:"2026-01-01",max:68100,min:66048}' in js
    assert '{from:"2027-01-01",max:68100,min:68480}' in js
    assert "var PENDING_FROM = null;" in js


def _ub(js, wage, sep=None, age=40, months=48):
    inp = {"avg_daily_wage": wage, "age": age, "employment_months": months}
    if sep is not None:
        inp["separation_date"] = sep
    st, got = _node_compute(js, inp)
    assert st == "ok", got
    return got


@needs_node
def test_ub_floor_prevails_over_cap_2027(monkeypatch):
    """고용보험법 제46조 제2항: 하한(68,480) > 상한(68,100)이면 하한 적용."""
    js = _ub_js(monkeypatch, "2027-01-01")
    for wage in (80000, 112000, 150000, 300000):
        got = _ub(js, wage, "2027-01-01")
        assert got["daily_benefit"] == 68480, wage
        assert got["total_benefit"] == 68480 * 180
    assert any("하한액이 적용" in n for n in _ub(js, 150000, "2027-01-01")["notices"])


@needs_node
@pytest.mark.parametrize("as_of", ["2026-12-31", "2027-01-01"])
def test_ub_separation_date_boundary(monkeypatch, as_of):
    js = _ub_js(monkeypatch, as_of)
    assert _ub(js, 150000, "2026-12-31")["daily_benefit"] == 68100
    assert _ub(js, 80000, "2026-12-31")["daily_benefit"] == 66048
    got = _ub(js, 150000, "2027-01-01")
    if as_of == "2026-12-31":
        assert got["daily_benefit"] == 68480
        assert any("상한액 연동" in n for n in got["notices"])
    else:
        assert got["daily_benefit"] == 68480


@needs_node
@pytest.mark.parametrize("wage,want", [(80000, 66048), (112000, 67200), (150000, 68100)])
def test_ub_2026_results_unchanged(monkeypatch, wage, want):
    """2026 빌드: 이직일 미입력·2026 이직일 모두 기존 결과와 같다(하한 ≤ 상한이면 순서 무관)."""
    js = _ub_js(monkeypatch, "2026-12-15")
    assert _ub(js, wage)["daily_benefit"] == want
    assert _ub(js, wage, "2026-06-30")["daily_benefit"] == want


@needs_node
def test_ub_invalid_separation_date_rejected(monkeypatch):
    js = _ub_js(monkeypatch, "2026-12-15")
    st, got = _node_compute(js, {"avg_daily_wage": 100000, "age": 40, "employment_months": 48,
                                 "separation_date": "2026/12/01"})
    assert st == "ok" and got is None


def test_ub_form_has_separation_date_and_8h_notice(monkeypatch):
    from modules.app_generator import _input_schema, _effective_labels
    calc = {"slug": "unemployment-benefit",
            "input_schema": {"avg_daily_wage": "number", "age": "number", "employment_months": "number"}}
    ins = _input_schema(calc)
    assert list(ins)[-1] == "separation_date" and ins["separation_date"] == "date"
    assert _effective_labels(calc)["separation_date"] == "이직일 — 선택, 비우면 최신 기준"
    assert _input_schema({"slug": "four-insurances", "input_schema": {"monthly_salary": "number"}}) == {"monthly_salary": "number"}
    js = _ub_js(monkeypatch, "2026-12-15")
    assert "1일 소정근로시간 8시간 기준" in js


def test_draft_yaml_marked_unused():
    from pathlib import Path
    t = (Path(RL.__file__).resolve().parent.parent / "docs" / "legal_basis.draft.yaml").read_text(encoding="utf-8")
    assert "미사용" in t and "계산과 연결되지 않는다" in t and "STALE" in t


# ── D168: 실업급여 CTA 상태 구분(수급요건 미충족) ──────────────────────

def _cta_pick(rules_data, inputs, outputs):
    """components.js renderCta와 같은 규칙: rules를 순서대로 평가해 첫 매칭, 없으면 default."""
    import json, subprocess
    src = ("const d=JSON.parse(require('fs').readFileSync(0,'utf8'));let m=null;"
           "for(const r of (d.rules.rules||[])){try{if((new Function('inputs','outputs','return !!('+r.condition+');'))(d.i,d.o)){m=r;break;}}catch(e){}}"
           "process.stdout.write(JSON.stringify((m||d.rules.default).analytics||null));")
    r = subprocess.run(["node", "-e", src], input=json.dumps({"rules": rules_data, "i": inputs, "o": outputs}),
                       capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


def _ub_cta(monkeypatch, as_of, inputs):
    from modules.app_generator import _cta_rules
    st, out = _node_compute(_ub_js(monkeypatch, as_of), inputs)
    assert st == "ok" and isinstance(out, dict), out
    return _cta_pick(_cta_rules("unemployment-benefit"), inputs, out), out


@needs_node
@pytest.mark.parametrize("sep", ["2027-01-01", "2027-03-15"])
def test_ub_cta_future_period_calculates(monkeypatch, sep):
    """CQ-17: 2026 빌드 + 2027 이직일 → 현행 법 기준으로 계산(하한 우선) + 안내."""
    cta, out = _ub_cta(monkeypatch, "2026-12-15",
                       {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": sep})
    assert out["total_benefit"] > 0
    assert cta == "cta_ub_eligible"
    assert any("상한액 연동" in n for n in out["notices"])
    # CQ-17-07: 수급 요건 심사 안내에는 피보험단위기간이 들어가지만, 미충족(수급 불가) 안내는 나오면 안 된다.
    assert not any("받을 수 없습니다" in n for n in out["notices"])


@needs_node
@pytest.mark.parametrize("sep", [None, "2026-06-30", "2027-01-01"])
def test_ub_cta_eligibility_not_met(monkeypatch, sep):
    """ELIGIBILITY_NOT_MET: 6개월 미만은 이직일과 무관하게 기존 수급요건 CTA 유지."""
    inp = {"avg_daily_wage": 100000, "age": 28, "employment_months": 5}
    if sep:
        inp["separation_date"] = sep
    cta, out = _ub_cta(monkeypatch, "2026-12-15", inp)
    assert out["total_benefit"] == 0 and cta == "cta_ub_ineligible"


@needs_node
@pytest.mark.parametrize("sep", [None, "2026-12-31"])
def test_ub_cta_calculated(monkeypatch, sep):
    inp = {"avg_daily_wage": 150000, "age": 40, "employment_months": 48}
    if sep:
        inp["separation_date"] = sep
    cta, out = _ub_cta(monkeypatch, "2026-12-15", inp)
    assert out["total_benefit"] == 68100 * 180 and cta == "cta_ub_eligible"


@needs_node
def test_ub_cta_2027_build_calculates(monkeypatch):
    cta, out = _ub_cta(monkeypatch, "2027-01-01",
                       {"avg_daily_wage": 150000, "age": 40, "employment_months": 48, "separation_date": "2027-01-01"})
    assert out["daily_benefit"] == 68480 and cta == "cta_ub_eligible"


def test_cta_rules_other_calculators_unchanged():
    """D168은 unemployment-benefit 규칙만 바꾼다 — 다른 계산기 CTA의 조건·문구·이벤트는 origin/master와 동일.
    링크 주소는 AP-7.4 C-1에서 끊긴 주소를 고쳤으므로 test_ap74_common_ui의 링크 검사가 맡는다."""
    import subprocess, yaml
    from pathlib import Path
    root = Path(RL.__file__).resolve().parent.parent
    r = subprocess.run(["git", "show", "origin/master:docs/cta_rules.yaml"], cwd=root,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        pytest.skip("origin/master 없음")
    base = yaml.safe_load(r.stdout)
    cur = yaml.safe_load((root / "docs" / "cta_rules.yaml").read_text(encoding="utf-8"))
    assert set(base) == set(cur)

    def _no_links(block):
        return {k: v for k, v in block.items() if k != "links"}

    for slug in base:
        assert _no_links(cur[slug]["default"]) == _no_links(base[slug]["default"]), slug
        if slug != "unemployment-benefit":
            assert [_no_links(r) for r in cur[slug]["rules"]] == [_no_links(r) for r in base[slug]["rules"]], slug


@needs_node
def test_cta_other_calculator_zero_result_unchanged():
    """다른 계산기 결과 0원: 공용 CTA 선택이 기존 규칙과 같다(주휴수당 15시간 미만 0원)."""
    import subprocess, yaml
    from pathlib import Path
    from modules.app_generator import _cta_rules
    root = Path(RL.__file__).resolve().parent.parent
    r = subprocess.run(["git", "show", "origin/master:docs/cta_rules.yaml"], cwd=root,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        pytest.skip("origin/master 없음")
    slug = "weekly-holiday-allowance"
    old = yaml.safe_load(r.stdout)[slug]
    st, out = _node_compute((root / "data" / "workspace" / "_site" / slug / "script.js").read_text(encoding="utf-8"),
                            {"hourly_wage": 10320, "weekly_hours": 10})
    assert st == "ok" and out.get("weekly_holiday_pay") == 0, out
    inp = {"hourly_wage": 10320, "weekly_hours": 10}
    assert _cta_pick(_cta_rules(slug), inp, out) == _cta_pick(old, inp, out)


# ── D169: 실업급여 동적 FAQ 상태 구분(CTA와 같은 판정) ─────────────────────

_Q_INELIGIBLE = "피보험단위기간 6개월 미만이라 실업급여를 받을 수 없나요?"
_Q_CLAMP = "구직급여 상한액/하한액이 적용됐는데 왜 그런가요?"
_Q_WHEN = "실업급여는 언제부터 받을 수 있나요?"


def _faq_pick(items, inputs, outputs):
    """components.js renderDynamicFaq와 같은 규칙: priority 오름차순, 조건이 참인 항목 전부."""
    import json, subprocess
    src = ("const d=JSON.parse(require('fs').readFileSync(0,'utf8'));"
           "const ev=c=>{try{return (new Function('inputs','outputs','return !!('+c+');'))(d.i,d.o);}catch(e){return false;}};"
           "process.stdout.write(JSON.stringify((d.f||[]).slice().sort((a,b)=>(a.priority||4)-(b.priority||4))"
           ".filter(x=>ev(x.condition)).map(x=>x.q)));")
    r = subprocess.run(["node", "-e", src], input=json.dumps({"f": items, "i": inputs, "o": outputs}),
                       capture_output=True, text=True, encoding="utf-8", check=True)
    return json.loads(r.stdout)


def _faq_items(slug):
    import json, re
    from modules.app_generator import _dynamic_faq_js
    js = _dynamic_faq_js({"slug": slug})
    m = re.match(r"window\.SM_DYNAMIC_FAQ = (.*);\n$", js, re.S)
    return json.loads(m.group(1)) if m else None


def _ub_state(monkeypatch, as_of, inputs):
    from modules.app_generator import _cta_rules
    st, out = _node_compute(_ub_js(monkeypatch, as_of), inputs)
    assert st == "ok" and isinstance(out, dict), out
    return (_cta_pick(_cta_rules("unemployment-benefit"), inputs, out),
            _faq_pick(_faq_items("unemployment-benefit"), inputs, out), out)


def _inp(wage, months, sep=None):
    d = {"avg_daily_wage": wage, "age": 40, "employment_months": months}
    if sep is not None:
        d["separation_date"] = sep
    return d


@needs_node
def test_ub_faq_future_period_calculates(monkeypatch):
    cta, faq, out = _ub_state(monkeypatch, "2026-12-15", _inp(150000, 48, "2027-01-01"))
    assert out["total_benefit"] > 0
    assert faq == [_Q_CLAMP, _Q_WHEN] and cta == "cta_ub_eligible"


@needs_node
def test_ub_faq_ineligible_priority_with_separation_date(monkeypatch):
    """판정 순서 고정: computeResult는 6개월 미만을 이직일 구간보다 먼저 판정 → 수급요건 미충족이 우선."""
    cta, faq, out = _ub_state(monkeypatch, "2026-12-15", _inp(100000, 5, "2027-01-01"))
    assert out["total_benefit"] == 0 and any("180일" in n for n in out["notices"])
    assert not any("반영될 예정" in n for n in out["notices"])
    assert faq == [_Q_INELIGIBLE] and cta == "cta_ub_ineligible"


@needs_node
@pytest.mark.parametrize("sep", [None, "2026-06-30"])
def test_ub_faq_ineligible(monkeypatch, sep):
    cta, faq, _ = _ub_state(monkeypatch, "2026-12-15", _inp(100000, 5, sep))
    assert faq == [_Q_INELIGIBLE] and cta == "cta_ub_ineligible"


@needs_node
@pytest.mark.parametrize("wage,want", [
    (150000, [_Q_CLAMP, _Q_WHEN]),   # 상한 적용
    (80000, [_Q_CLAMP, _Q_WHEN]),    # 하한 적용
    (112000, [_Q_WHEN]),             # 상·하한 미적용: 8시간 기준 안내만으로 상·하한 FAQ를 띄우지 않는다(D167 이전 동작)
])
@pytest.mark.parametrize("sep", [None, "2026-12-31"])
def test_ub_faq_calculated_keeps_existing(monkeypatch, wage, want, sep):
    cta, faq, out = _ub_state(monkeypatch, "2026-12-15", _inp(wage, 48, sep))
    assert out["total_benefit"] > 0 and faq == want and cta == "cta_ub_eligible"


@needs_node
def test_ub_faq_floor_over_cap_2027_build(monkeypatch):
    cta, faq, out = _ub_state(monkeypatch, "2027-01-01", _inp(150000, 48, "2027-01-01"))
    assert out["daily_benefit"] == 68480 and faq == [_Q_CLAMP, _Q_WHEN] and cta == "cta_ub_eligible"


@needs_node
@pytest.mark.parametrize("as_of", ["2026-12-15", "2027-01-01"])
def test_ub_cta_faq_consistent(monkeypatch, as_of):
    """CTA와 동적 FAQ가 같은 상태를 같은 방식으로 해석한다."""
    for wage in (80000, 150000):
        for months in (3, 5, 6, 48):
            for sep in (None, "2025-12-31", "2026-12-31", "2027-01-01"):
                cta, faq, out = _ub_state(monkeypatch, as_of, _inp(wage, months, sep))
                key = (as_of, wage, months, sep)
                assert (cta == "cta_ub_ineligible") == (_Q_INELIGIBLE in faq), key
                assert cta != "cta_ub_period_pending", key
                assert (cta == "cta_ub_eligible") == (out["total_benefit"] > 0), key


@pytest.mark.parametrize("slug", ["weekly-holiday-allowance", "severance-pay", "annual-leave-allowance",
                                  "four-insurances", "연말정산_환급액_계산기", "육아휴직_급여_계산기"])
def test_dynamic_faq_other_calculators_unchanged(slug):
    """다른 계산기 동적 FAQ = 배포 스냅샷(master 빌드)과 동일."""
    import json, re
    from pathlib import Path
    src = (Path(RL.__file__).resolve().parent.parent / "data" / "workspace" / "_site" / slug / "script.js").read_text(encoding="utf-8")
    m = re.search(r"window\.SM_DYNAMIC_FAQ = (.*?);\r?\n", src)
    assert m, slug
    assert _faq_items(slug) == json.loads(m.group(1))



@pytest.mark.parametrize("slug", ["weekly-holiday-allowance", "severance-pay", "annual-leave-allowance",
                                  "four-insurances", "연말정산_환급액_계산기", "육아휴직_급여_계산기"])
def test_cta_rules_other_calculators_match_deployed(slug):
    """D169: CI(얕은 체크아웃, origin/master 없음)에서도 돈다 — 다른 계산기 CTA 규칙 = 배포 스냅샷과 동일."""
    import json, re
    from pathlib import Path
    from modules.app_generator import _cta_rules
    src = (Path(RL.__file__).resolve().parent.parent / "data" / "workspace" / "_site" / slug / "script.js").read_text(encoding="utf-8")
    m = re.search(r"window\.SM_CTA_RULES = (.*?);\r?\n", src)
    assert m, slug
    assert _cta_rules(slug) == json.loads(m.group(1))
