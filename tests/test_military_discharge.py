# -*- coding: utf-8 -*-
"""tests/test_military_discharge.py — 군인 전역일 계산기 (Tier2-B) 테스트

검증 범위:
  - 전역일 계산식: 입영일 + N개월 - 1일 (관행 계산식)
  - 5개 군별 TC (TC-1~5) + 월말 (TC-6) + 미래 (TC-7)
  - 윤년 2월29일 입대 (TC-윤년)
  - 말일 클램프 (TC-말일)
  - build_contract Tier2-B 기본 검증
  - HOLD-3 발동 확인 (military_service_act_18/30 confidence=medium)
  - _build_tier2b_app 반환 필드 검증
"""
import re
import sys
from pathlib import Path
from datetime import date

ROOT = Path(__file__).resolve().parent.parent

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from dateutil.relativedelta import relativedelta

from modules.app_factory import build_contract, check_hold_rules, _build_tier2b_app
from modules.js_node_runner import run_calculator

_DUTY_MONTHS = {
    "army": 18,
    "marine": 18,
    "navy": 20,
    "air_force": 21,
    "social_service": 21,
}


def calc_discharge_date(enlistment: date, branch: str) -> date:
    import calendar
    from datetime import timedelta
    months = _DUTY_MONTHS[branch]
    candidate = enlistment + relativedelta(months=months)
    last = calendar.monthrange(candidate.year, candidate.month)[1]
    if enlistment.day <= last:
        return candidate - timedelta(days=1)
    return candidate


# ─── 1. 전역일 계산 정확성 ──────────────────────────────────────────────────────

@pytest.mark.parametrize("enlistment,branch,expected", [
    (date(2025, 1, 15), "army",           date(2026, 7, 14)),   # TC-1: 육군 18개월
    (date(2025, 1, 15), "navy",           date(2026, 9, 14)),   # TC-2: 해군 20개월
    (date(2025, 1, 15), "air_force",      date(2026, 10, 14)),  # TC-3: 공군 21개월
    (date(2025, 1, 15), "marine",         date(2026, 7, 14)),   # TC-4: 해병대 18개월
    (date(2025, 1, 15), "social_service", date(2026, 10, 14)),  # TC-5: 사복요원 21개월
    (date(2025, 1, 31), "navy",           date(2026, 9, 30)),   # TC-6: 월말 입대 (Sep=30일 → clamp, 말일)
    (date(2027, 6,  1), "army",           date(2028, 11, 30)),  # TC-7: 미래 입대
    (date(2024, 2, 29), "army",           date(2025, 8, 28)),   # TC-윤년: 2월29일 입대
    (date(2025, 5, 31), "air_force",      date(2027, 2, 28)),   # TC-말일: Feb=28일 clamp(해당일 없음 → 말일)
])
def test_calc_discharge_date(enlistment, branch, expected):
    assert calc_discharge_date(enlistment, branch) == expected


# ─── 2. 스코프 제외 항목 확인 ───────────────────────────────────────────────────

def test_scope_exclusions_in_contract():
    contract = build_contract(
        slug="military-discharge-date",
        name="군인 전역일 계산기",
        category="병역/공무",
        tier="Tier2-B",
        input_fields=["enlistment_date", "branch"],
        output_fields=["discharge_date", "remaining_days", "progress_pct"],
        formula=None,
        formula_status="operator_confirmed",
        scope_exclusions=["군기교육 복무 미산입", "복무이탈 미산입", "개인별 복무기간 조정"],
        test_cases=[],
        desc="입영일과 군별을 선택하면 예상 전역일을 계산합니다.",
        legal_refs=["military_service_act_18", "military_service_act_30"],
    )
    excl = contract.get("scope_exclusions", [])
    assert "군기교육 복무 미산입" in excl
    assert "복무이탈 미산입" in excl
    assert "개인별 복무기간 조정" in excl


# ─── 3. Contract 생성 (Tier2-B) ──────────────────────────────────────────────

def test_build_contract_tier2b():
    contract = build_contract(
        slug="military-discharge-date",
        name="군인 전역일 계산기",
        category="병역/공무",
        tier="Tier2-B",
        input_fields=["enlistment_date", "branch"],
        output_fields=["discharge_date", "remaining_days", "progress_pct"],
        formula=None,
        formula_status="operator_confirmed",
        scope_exclusions=[],
        test_cases=[],
        desc="",
        legal_refs=["military_service_act_18", "military_service_act_30"],
    )
    assert contract["tier"] == "Tier2-B"
    assert contract["slug"] == "military-discharge-date"
    assert "enlistment_date" in contract["input_fields"]
    assert "discharge_date" in contract["output_fields"]
    assert contract.get("formula_status") == "operator_confirmed"
    assert "military_service_act_18" in contract.get("legal_refs", [])
    assert "military_service_act_30" in contract.get("legal_refs", [])


# ─── 4. HOLD-3 발동 확인 ─────────────────────────────────────────────────────

def test_hold3_fires_for_medium_confidence():
    """military_service_act_18/30 (confidence=medium) 참조 시 HOLD-3가 발동한다."""
    contract = build_contract(
        slug="military-discharge-date",
        name="군인 전역일 계산기",
        category="병역/공무",
        tier="Tier2-B",
        input_fields=["enlistment_date", "branch"],
        output_fields=["discharge_date", "remaining_days", "progress_pct"],
        formula=None,
        formula_status="operator_confirmed",
        scope_exclusions=[],
        test_cases=[],
        desc="",
        legal_refs=["military_service_act_18", "military_service_act_30"],
    )
    hold = check_hold_rules(contract)
    assert "HOLD-3" in hold.get("rules", []), (
        "military_service_act_18/30은 confidence=medium → HOLD-3가 발동해야 함"
    )


# ─── 5. _build_tier2b_app 반환 필드 검증 ────────────────────────────────────────

def test_build_tier2b_app_returns_required_fields():
    contract = {
        "name": "군인 전역일 계산기",
        "category": "병역/공무",
        "slug": "military-discharge-date",
        "desc": "테스트 설명",
        "tier": "Tier2-B",
    }
    app = _build_tier2b_app(contract)
    assert app["html"], "html 필드가 비어있음"
    assert app["calculator_type"] == "date_based"
    assert app["compute_type"] == "date_based_custom"
    assert app["tier"] == 2
    assert "_tokens" in app
    assert "_steps" in app
    assert app.get("_formula_valid") is True
    assert "enlistment_date" in app["input_schema"]
    assert "discharge_date" in app["output_schema"]
    assert "병무청 확인" in app["html"], "면책 문구(병무청 확인) 미포함"
    assert "참고용" in app["html"], "면책 문구(참고용) 미포함"


# ─── 6. HTML 인라인 스크립트 == script.js 동일성 검증 ─────────────────────────

def test_military_html_inline_script_equals_script_js():
    """_site의 military HTML 인라인 스크립트가 script.js와 바이트 단위로 동일해야 한다."""
    html_path = ROOT / "data" / "workspace" / "_site" / "military-discharge-date" / "index.html"
    js_path = ROOT / "data" / "workspace" / "_site" / "military-discharge-date" / "script.js"
    html = html_path.read_text(encoding="utf-8")
    js = js_path.read_text(encoding="utf-8")

    inline = None
    for attrs, body in re.findall(r"<script(\s[^>]*)?>(.*?)</script>", html, flags=re.S):
        attrs = attrs or ""
        if "src=" in attrs:
            continue
        if "computeResult" in body or "function calculate" in body:
            inline = body
            break
    assert inline is not None, "military 인라인 스크립트를 찾지 못함"
    assert inline == js, "HTML 인라인 스크립트와 script.js가 일치하지 않음"


def test_build_tier2b_app_html_references_script_js():
    """_build_tier2b_app이 생성한 HTML은 script.js를 참조하고 js 필드와 원천 파일이 동일해야 한다."""
    from modules.app_factory import _build_tier2b_app, _MILITARY_DISCHARGE_JS_FILE

    contract = {
        "name": "군인 전역일 계산기",
        "category": "병역/공무",
        "slug": "military-discharge-date",
        "desc": "입영일과 군별을 선택하면 예상 전역일을 계산합니다.",
        "tier": "Tier2-B",
    }
    app = _build_tier2b_app(contract)
    assert 'src="script.js"' in app["html"]
    assert app["js"] == _MILITARY_DISCHARGE_JS_FILE.read_text(encoding="utf-8")


# ─── 7. Node JS 결과 패리티 (실제 JS 실행 vs Python 레퍼런스) ────────────────────

def _py_reference(enlistment, branch, reference_date=None):
    """Python 레퍼런스 계산 (dateutil.relativedelta). JS와 바이트 단위 일치해야 한다."""
    import calendar
    from datetime import timedelta
    months = _DUTY_MONTHS[branch]
    candidate = enlistment + relativedelta(months=months)
    last = calendar.monthrange(candidate.year, candidate.month)[1]
    if enlistment.day <= last:
        discharge = candidate - timedelta(days=1)
    else:
        discharge = candidate
    total = (discharge - enlistment).days + 1
    out = {"discharge_date": discharge.isoformat(), "total_days": total}
    if reference_date is not None:
        remaining = (discharge - reference_date).days
        served = min(max(0, (reference_date - enlistment).days), total)
        progress = min(100, max(0, round(served / total * 100)))
        out["remaining_days"] = remaining
        out["progress_pct"] = progress
    return out


@pytest.mark.parametrize("enlistment,branch,expected", [
    (date(2025, 1, 15), "army",           date(2026, 7, 14)),
    (date(2025, 1, 15), "navy",           date(2026, 9, 14)),
    (date(2025, 1, 15), "air_force",      date(2026, 10, 14)),
    (date(2025, 1, 15), "marine",         date(2026, 7, 14)),
    (date(2025, 1, 15), "social_service", date(2026, 10, 14)),
    (date(2025, 1, 31), "navy",           date(2026, 9, 30)),
    (date(2027, 6,  1), "army",           date(2028, 11, 30)),
    (date(2024, 2, 29), "army",           date(2025, 8, 28)),
    (date(2025, 5, 31), "air_force",      date(2027, 2, 28)),
])
def test_military_node_js_matches_python_reference(enlistment, branch, expected):
    """운영 _site/script.js를 Node로 실행한 결과가 Python 레퍼런스와 일치해야 한다.

    Node 실패 시 Python으로 대체하지 않는다 — meta['ok']가 False면 테스트 실패.
    """
    inputs = [{"enlistment_date": enlistment.isoformat(), "branch": branch}]
    results, meta = run_calculator("military-discharge-date", inputs)
    assert meta["ok"] is True, f"Node 실행 실패: {meta.get('error')}"
    assert meta["process_calls"] == 1
    assert len(results) == 1
    r = results[0]
    assert not (isinstance(r, dict) and "_error" in r), f"JS 오류: {r}"
    assert r is not None
    ref = _py_reference(enlistment, branch)
    assert r["discharge_date"] == ref["discharge_date"]
    assert r["total_days"] == ref["total_days"]
    assert r["discharge_date"] == expected.isoformat()


def test_military_node_js_remaining_days_parity_with_reference_date():
    """reference_date를 명시적으로 주면 remaining_days/progress_pct도 Python과 일치한다."""
    enlistment = date(2025, 1, 15)
    branch = "army"
    reference = date(2025, 6, 15)
    inputs = [{"enlistment_date": enlistment.isoformat(), "branch": branch,
               "reference_date": reference.isoformat()}]
    results, meta = run_calculator("military-discharge-date", inputs)
    assert meta["ok"] is True, f"Node 실행 실패: {meta.get('error')}"
    r = results[0]
    assert not (isinstance(r, dict) and "_error" in r)
    ref = _py_reference(enlistment, branch, reference_date=reference)
    assert r["discharge_date"] == ref["discharge_date"]
    assert r["total_days"] == ref["total_days"]
    assert r["remaining_days"] == ref["remaining_days"]
    assert r["progress_pct"] == ref["progress_pct"]


def test_military_node_js_invalid_input_returns_error_not_crash():
    """잘못된 입력은 JS가 _error를 반환하고 Node는 정상 종료해야 한다."""
    inputs = [{"enlistment_date": "not-a-date", "branch": "army"}]
    results, meta = run_calculator("military-discharge-date", inputs)
    assert meta["ok"] is True, f"Node 실행 실패: {meta.get('error')}"
    r = results[0]
    assert isinstance(r, dict) and "_error" in r


def test_military_node_js_batch_ordering():
    """배치 실행 시 입력 순서와 결과 순서가 일치해야 한다."""
    cases = [
        (date(2025, 1, 15), "army"),
        (date(2025, 1, 31), "navy"),
        (date(2024, 2, 29), "army"),
    ]
    inputs = [{"enlistment_date": e.isoformat(), "branch": b} for e, b in cases]
    results, meta = run_calculator("military-discharge-date", inputs)
    assert meta["ok"] is True and meta["process_calls"] == 1
    assert len(results) == len(cases)
    for (e, b), r in zip(cases, results):
        ref = _py_reference(e, b)
        assert r["discharge_date"] == ref["discharge_date"]


# ─── 8. JS 단일 원천 파일 (templates/calculators/military_discharge.js) ──────────

def test_military_js_single_source_file():
    """모든 경로가 같은 JS 원천 파일을 읽어야 한다."""
    from modules.app_factory import (
        _MILITARY_DISCHARGE_JS_FILE,
        _load_military_discharge_js, _extract_military_inline_script,
    )
    file_text = _MILITARY_DISCHARGE_JS_FILE.read_text(encoding="utf-8")
    assert _MILITARY_DISCHARGE_JS_FILE.is_file()
    assert _load_military_discharge_js() == file_text

    app = _build_tier2b_app({
        "name": "군인 전역일 계산기",
        "category": "병역/공무",
        "slug": "military-discharge-date",
        "desc": "테스트 설명",
        "tier": "Tier2-B",
    })
    assert app["js"] == file_text
    assert 'src="script.js"' in app["html"]


def test_military_site_reads_single_source_file():
    """_site의 script.js와 index.html 인라인 스크립트가 원천 파일과 같아야 한다."""
    from modules.app_factory import _MILITARY_DISCHARGE_JS_FILE, _extract_military_inline_script
    file_text = _MILITARY_DISCHARGE_JS_FILE.read_text(encoding="utf-8")
    site = ROOT / "data" / "workspace" / "_site" / "military-discharge-date"
    js = (site / "script.js").read_text(encoding="utf-8")
    html = (site / "index.html").read_text(encoding="utf-8")
    assert js == file_text
    assert _extract_military_inline_script(html) == file_text


def _load_sync_module():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_sync_military_template_mod", ROOT / "scripts" / "_sync_military_template.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _FakeTemplateRepo:
    def __init__(self, tpl):
        self.tpl = dict(tpl)
        self.updates = []

    def get_by_id(self, template_id):
        if template_id == self.tpl.get("template_id"):
            return dict(self.tpl)
        return None

    def update(self, template_id, data):
        self.updates.append((template_id, dict(data)))
        self.tpl.update(data)


def test_sync_military_template_updates_stale_db_html():
    """DB 템플릿이 오래되면 원천 파일 기준으로 갱신한다."""
    from modules.app_factory import build_military_discharge_html
    mod = _load_sync_module()
    repo = _FakeTemplateRepo({"template_id": "tpl_x", "html_template": "<html>old</html>"})
    result = mod.main(cfg={}, tpl_repo=repo, template_id="tpl_x")
    expected = build_military_discharge_html()
    assert result["updated"] is True
    assert repo.tpl["html_template"] == expected
    assert repo.updates == [("tpl_x", {"html_template": expected})]


def test_sync_military_template_noop_when_in_sync():
    """이미 원천 파일과 같으면 DB를 쓰지 않는다."""
    from modules.app_factory import build_military_discharge_html
    mod = _load_sync_module()
    expected = build_military_discharge_html()
    repo = _FakeTemplateRepo({"template_id": "tpl_x", "html_template": expected})
    result = mod.main(cfg={}, tpl_repo=repo, template_id="tpl_x")
    assert result["updated"] is False
    assert repo.updates == []


def test_military_js_loader_normalizes_crlf_to_lf(tmp_path, monkeypatch):
    """원천 JS 파일이 CRLF여도 로더는 LF 문자열을 반환한다."""
    import modules.app_factory as AF
    p = tmp_path / "military_discharge.js"
    p.write_bytes(b"var a = 1;\r\nvar b = 2;\r\n")
    monkeypatch.setattr(AF, "_MILITARY_DISCHARGE_JS_FILE", p)
    assert AF._load_military_discharge_js() == "var a = 1;\nvar b = 2;\n"


def test_sync_military_template_db_html_has_no_crlf():
    """DB 템플릿 동기화 결과는 LF UTF-8 바이트와 같아야 한다."""
    from modules.app_factory import build_military_discharge_html, sync_military_template
    repo = _FakeTemplateRepo({"template_id": "tpl_x", "html_template": "<html>old</html>"})
    result = sync_military_template(repo, "tpl_x")
    html = result["html"]
    assert "\r" not in html
    assert repo.tpl["html_template"].encode("utf-8") == build_military_discharge_html().encode("utf-8")


def test_sync_military_template_normalizes_crlf_db_html():
    """DB에 CRLF 템플릿이 있어도 LF 원천 HTML로 갱신한다."""
    from modules.app_factory import build_military_discharge_html, sync_military_template
    expected = build_military_discharge_html()
    repo = _FakeTemplateRepo({"template_id": "tpl_x",
                              "html_template": expected.replace("\n", "\r\n")})
    result = sync_military_template(repo, "tpl_x")
    assert result["updated"] is True
    assert repo.tpl["html_template"] == expected


def test_write_site_snapshot_keeps_lf_bytes(tmp_path):
    """Build 스냅샷 쓰기도 Windows에서 CRLF를 만들지 않는다."""
    from modules.site_snapshot import write_site_snapshot
    from modules.app_factory import build_military_discharge_html, _load_military_discharge_js
    cfg = _isolated_cfg(tmp_path)
    html = build_military_discharge_html()
    js = _load_military_discharge_js()
    out = write_site_snapshot(cfg, {"slug": "military-discharge-date"},
                              {"index.html": html, "style.css": "", "script.js": js})
    outdir = Path(out)
    assert (outdir / "index.html").read_bytes() == html.encode("utf-8")
    assert (outdir / "script.js").read_bytes() == js.encode("utf-8")
    assert b"\r" not in (outdir / "index.html").read_bytes()
    assert b"\r" not in (outdir / "script.js").read_bytes()


def _isolated_cfg(tmp_path):
    return {
        "_root": str(tmp_path),
        "DB_ADAPTER": "sqlite",
        "SQLITE_PATH": "data/blog_auto.db",
        "SITE_URL": "https://example.test",
    }


def test_generate_tier2b_reads_source_js_without_writing_db(tmp_path):
    """생성 경로는 원천 JS만 읽는다 — 오래된 DB 템플릿이 있어도 쓰지 않는다."""
    from modules import app_generator as AG
    from modules.app_factory import build_military_discharge_html
    from adapters.db.factory import get_template_storage_adapter
    from repositories.template_repository import TemplateRepository

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})

    out = AG._generate_tier2b({"slug": "military-discharge-date", "template_id": tpl_id}, cfg)
    assert out["index.html"] == build_military_discharge_html()
    from modules.app_factory import _load_military_discharge_js
    assert out["script.js"] == _load_military_discharge_js()
    assert "원천 JS" in out["_formula_msg"]
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == "<html>stale</html>"


def test_preview_qa_generation_does_not_touch_db(tmp_path, monkeypatch):
    """generate_calculator()(미리보기/QA 경로)는 DB 어댑터를 전혀 호출하지 않는다."""
    from modules import app_generator as AG
    from modules.app_factory import build_military_discharge_html
    from modules.registry_loader import load_registry_v3
    import adapters.db.factory as DBF
    from adapters.db.factory import get_template_storage_adapter
    from repositories.template_repository import TemplateRepository

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    assert (load_registry_v3().get("military-discharge-date") or {}).get("tier_subtype") == "B"

    def _no_db(*a, **k):
        raise AssertionError("생성 경로가 DB 어댑터를 호출하면 안 됨")

    monkeypatch.setattr(DBF, "get_template_storage_adapter", _no_db)
    monkeypatch.setattr(DBF, "get_db_adapter", _no_db)
    monkeypatch.setattr(DBF, "get_calculator_storage_adapter", _no_db)

    out = AG.generate_calculator({"slug": "military-discharge-date", "template_id": tpl_id}, cfg)
    assert out["index.html"] == build_military_discharge_html()
    assert "원천 JS" in out["_formula_msg"]
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == "<html>stale</html>"


def test_single_build_syncs_stale_military_template(tmp_path, monkeypatch):
    """명시적 단일 Build(build_calculator)는 DB 템플릿을 원천 JS로 동기화한다."""
    import api.services.calculator_service as svc
    from modules.app_factory import build_military_discharge_html
    from adapters.db.factory import get_template_storage_adapter
    from repositories.template_repository import TemplateRepository

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    calc = {"id": "calc_mil", "slug": "military-discharge-date", "name": "군인 전역일 계산기",
            "status": "active", "template_id": tpl_id}

    monkeypatch.setattr(svc, "_get_calc_or_raise",
                        lambda slug: (dict(calc), {"military-discharge-date": {"status": "READY"}}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg, calc: {})
    monkeypatch.setattr(
        "modules.review_center.pre_build_qa",
        lambda calc, cfg, prev_files=None, files=None: [
            {"step": 1, "label": "s", "passed": True, "skipped": False, "detail": "OK"}])
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ENFORCED", "blocking": False})

    res = svc.build_calculator("military-discharge-date")
    assert res["ok"] is True, res
    expected = build_military_discharge_html()
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == expected
    snapshot = tmp_path / "data" / "workspace" / "_site" / "military-discharge-date" / "index.html"
    assert snapshot.read_bytes() == expected.encode("utf-8")
    assert b"\r" not in snapshot.read_bytes()


def test_rebuild_site_auto_syncs_stale_military_template(tmp_path):
    """전체 재빌드가 오래된 DB 템플릿을 원천 파일로 자동 갱신하고 _site를 쓴다."""
    import importlib.util
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from repositories.template_repository import TemplateRepository
    from modules.app_factory import build_military_discharge_html, _load_military_discharge_js

    spec = importlib.util.spec_from_file_location("_rebuild_site_military_sync",
                                                 ROOT / "scripts" / "_rebuild_site.py")
    RS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RS)

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_db_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    repo = CalculatorRepository(get_db_adapter(cfg))
    calc_id = repo.save({"slug": "military-discharge-date", "name": "군인 전역일 계산기",
                         "status": "active", "published_url": None, "template_id": tpl_id})

    class _AG:
        @staticmethod
        def generate_calculator(c, cfg):
            raise AssertionError("Tier2-B는 ag를 타지 않아야 함")

    class _SG:
        @staticmethod
        def generate_all(cfg):
            return {}

    site = tmp_path / "_site"
    res = RS.main(cfg=cfg, repo=repo, site_dir=site, ag=_AG, sg=_SG)
    expected_html = build_military_discharge_html()
    expected_js = _load_military_discharge_js()
    assert res["errors"] == []
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == expected_html
    html_bytes = (site / "military-discharge-date" / "index.html").read_bytes()
    js_bytes = (site / "military-discharge-date" / "script.js").read_bytes()
    assert html_bytes == expected_html.encode("utf-8")
    assert js_bytes == expected_js.encode("utf-8")
    assert b"\r" not in html_bytes and b"\r" not in js_bytes
    assert repo.get_by_id(calc_id)["published_url"] == "https://example.test/military-discharge-date/"


def test_rebuild_site_two_consecutive_runs_are_idempotent(tmp_path):
    """전체 재빌드를 연속 2회 실행하면 산출물과 DB 상태가 그대로여야 한다."""
    import importlib.util
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from repositories.template_repository import TemplateRepository

    spec = importlib.util.spec_from_file_location(
        "_rebuild_site_idempotent", ROOT / "scripts" / "_rebuild_site.py")
    RS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RS)

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_db_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    repo = CalculatorRepository(get_db_adapter(cfg))
    calc_id = repo.save({"slug": "military-discharge-date", "name": "군인 전역일 계산기",
                         "status": "active", "published_url": None, "template_id": tpl_id})

    class _AG:
        @staticmethod
        def generate_calculator(c, cfg):
            raise AssertionError("Tier2-B는 ag를 타지 않아야 함")

    class _SG:
        @staticmethod
        def generate_all(cfg):
            return {}

    site = tmp_path / "_site"
    r1 = RS.main(cfg=cfg, repo=repo, site_dir=site, ag=_AG, sg=_SG)
    files1 = {str(p.relative_to(site)): p.read_bytes()
              for p in sorted(site.rglob("*")) if p.is_file()}
    tpl1 = tpl_repo.get_by_id(tpl_id)
    calc1 = repo.get_by_id(calc_id)

    r2 = RS.main(cfg=cfg, repo=repo, site_dir=site, ag=_AG, sg=_SG)
    files2 = {str(p.relative_to(site)): p.read_bytes()
              for p in sorted(site.rglob("*")) if p.is_file()}

    assert r1["errors"] == [] and r2["errors"] == []
    assert files2 == files1
    assert tpl_repo.get_by_id(tpl_id) == tpl1
    assert repo.get_by_id(calc_id) == calc1


def test_tier2b_spec_unknown_slug_returns_none():
    """미등록 Tier2-B 슬러그는 군인 전역일 스펙을 쓰지 않는다."""
    from modules.app_factory import get_tier2b_spec
    assert get_tier2b_spec("some-other-tier2b") is None


def test_rebuild_site_generic_tier2b_behavior_unchanged(tmp_path, monkeypatch):
    """미등록 Tier2-B는 DB 템플릿만 index.html로 쓰고 script.js를 만들지 않는다."""
    import importlib.util
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from repositories.template_repository import TemplateRepository

    spec = importlib.util.spec_from_file_location(
        "_rebuild_site_generic_tier2b", ROOT / "scripts" / "_rebuild_site.py")
    RS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RS)

    monkeypatch.setattr(
        "modules.registry_loader.load_registry_v3",
        lambda *a, **k: {"generic-tier2b": {"status": "READY", "tier_subtype": "B"}})

    cfg = _isolated_cfg(tmp_path)
    tpl_html = '<html><body><script>var a = 1;</script></body></html>'
    tpl_repo = TemplateRepository(get_db_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": tpl_html, "template_type": "date_based"})
    repo = CalculatorRepository(get_db_adapter(cfg))
    repo.save({"slug": "generic-tier2b", "name": "일반 Tier2-B",
               "status": "active", "published_url": None, "template_id": tpl_id})

    class _AG:
        @staticmethod
        def generate_calculator(c, cfg):
            raise AssertionError("Tier2-B는 ag를 타지 않아야 함")

    class _SG:
        @staticmethod
        def generate_all(cfg):
            return {}

    site = tmp_path / "_site"
    res = RS.main(cfg=cfg, repo=repo, site_dir=site, ag=_AG, sg=_SG)
    assert res["errors"] == []
    assert (site / "generic-tier2b" / "index.html").read_text(encoding="utf-8") == tpl_html
    assert not (site / "generic-tier2b" / "script.js").exists()
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == tpl_html


def test_tier2b_spec_has_all_military_hooks():
    """군인 전역일 스펙 하나에 생성·동기화·추출·QA 훅이 모두 있다."""
    from modules.app_factory import (
        get_tier2b_spec, MILITARY_DISCHARGE_SLUG,
        build_military_discharge_html, _load_military_discharge_js,
    )
    spec = get_tier2b_spec(MILITARY_DISCHARGE_SLUG)
    assert spec is not None
    for key in ("load_js", "build_html", "extract_inline_js", "sync_template", "qa_cases"):
        assert callable(spec[key]), key
    assert spec["load_js"]() == _load_military_discharge_js()
    assert spec["build_html"]() == build_military_discharge_html()
    assert len(spec["qa_cases"]()) == 15


def test_generate_tier2b_uses_spec(monkeypatch):
    """생성 경로는 슬러그 하드코딩 대신 Tier2-B 스펙의 build_html을 쓴다."""
    from modules import app_generator as AG
    import modules.app_factory as AF
    monkeypatch.setattr(
        AF, "get_tier2b_spec",
        lambda slug: {"build_html": lambda: "<html>from spec</html>"}
        if slug == "fake-tier2b" else None)
    out = AG._generate_tier2b({"slug": "fake-tier2b"}, {})
    assert out["index.html"] == "<html>from spec</html>"
    assert out["_formula_valid"] is True
    assert "원천 JS" in out["_formula_msg"]


def test_tier2b_qa_uses_spec_cases(monkeypatch):
    """QA는 review_center 하드코딩 대신 Tier2-B 스펙의 qa_cases를 쓴다."""
    import modules.review_center as RC
    import modules.app_factory as AF
    called = []
    monkeypatch.setattr(
        AF, "get_tier2b_spec",
        lambda slug: {"qa_cases": lambda: called.append(slug) or []}
        if slug == "fake-tier2b" else None)
    RC._tier2b_steps("fake-tier2b", '<button onclick="calculate()"></button>', {}, {})
    assert called == ["fake-tier2b"]


def test_sync_cli_uses_spec(monkeypatch):
    """수동 동기화 CLI도 Tier2-B 스펙의 sync_template을 쓴다."""
    mod = _load_sync_module()
    called = []
    monkeypatch.setattr(
        mod, "get_tier2b_spec",
        lambda slug: {"sync_template": lambda repo, tid: called.append((slug, tid)) or {"updated": True}}
        if slug == "fake-tier2b" else None)
    result = mod.main(cfg={}, tpl_repo=object(), template_id="tpl_x", slug="fake-tier2b")
    assert result["updated"] is True
    assert called == [("fake-tier2b", "tpl_x")]


def test_sync_tier2b_template_for_calc_uses_spec(monkeypatch):
    """Build 동기화 헬퍼도 Tier2-B 스펙의 sync_template을 쓴다."""
    import modules.app_factory as AF
    called = []
    fake_spec = {"sync_template": lambda repo, tid: called.append(tid) or {"updated": True}}
    monkeypatch.setattr("adapters.db.factory.get_template_storage_adapter", lambda cfg: object())
    monkeypatch.setattr("repositories.template_repository.TemplateRepository", lambda adapter: object())
    result = AF.sync_tier2b_template_for_calc(fake_spec, {}, "tpl_x")
    assert result["updated"] is True
    assert called == ["tpl_x"]


def _build_setup(tmp_path, monkeypatch):
    import api.services.calculator_service as svc
    from adapters.db.factory import get_template_storage_adapter
    from repositories.template_repository import TemplateRepository

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    calc = {"id": "calc_mil", "slug": "military-discharge-date", "name": "군인 전역일 계산기",
            "status": "active", "template_id": tpl_id}
    monkeypatch.setattr(svc, "_get_calc_or_raise",
                        lambda slug: (dict(calc), {"military-discharge-date": {"status": "READY"}}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg, calc: {})
    monkeypatch.setattr(
        "modules.review_center.pre_build_qa",
        lambda calc, cfg, prev_files=None, files=None: [
            {"step": 1, "label": "s", "passed": True, "skipped": False, "detail": "OK"}])
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ENFORCED", "blocking": False})
    return svc, cfg, tpl_repo, tpl_id


def test_single_build_blocks_when_template_sync_fails(tmp_path, monkeypatch):
    """DB 동기화 실패 시 Build는 차단되고 사이트 스냅샷을 쓰지 않는다."""
    svc, cfg, tpl_repo, tpl_id = _build_setup(tmp_path, monkeypatch)
    writes = []
    monkeypatch.setattr("modules.site_snapshot.write_site_snapshot",
                        lambda *a: writes.append(a) or str(tmp_path))
    monkeypatch.setattr("modules.app_factory.sync_tier2b_template_for_calc",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down")))
    res = svc.build_calculator("military-discharge-date")
    assert res["ok"] is False
    assert "DB 템플릿 동기화 실패" in res["message"]
    assert res["snapshot_dir"] is None
    assert writes == []
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == "<html>stale</html>"


def test_single_build_blocks_when_snapshot_write_fails(tmp_path, monkeypatch):
    """사이트 쓰기 실패 시 Build는 성공으로 보고하지 않는다."""
    from modules.app_factory import build_military_discharge_html
    svc, cfg, tpl_repo, tpl_id = _build_setup(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.site_snapshot.write_site_snapshot",
                        lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    res = svc.build_calculator("military-discharge-date")
    assert res["ok"] is False
    assert "사이트 스냅샷 쓰기 실패" in res["message"]
    assert res["snapshot_dir"] is None
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == build_military_discharge_html()


def test_rebuild_site_write_failure_is_not_success(tmp_path):
    """전체 재빌드 사이트 쓰기 실패는 오류로 남고 published_url을 기록하지 않는다."""
    import importlib.util
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    from repositories.template_repository import TemplateRepository
    from modules.app_factory import build_military_discharge_html

    spec = importlib.util.spec_from_file_location(
        "_rebuild_site_write_fail", ROOT / "scripts" / "_rebuild_site.py")
    RS = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(RS)

    cfg = _isolated_cfg(tmp_path)
    tpl_repo = TemplateRepository(get_db_adapter(cfg))
    tpl_id = tpl_repo.save({"html_template": "<html>stale</html>", "template_type": "date_based"})
    repo = CalculatorRepository(get_db_adapter(cfg))
    calc_id = repo.save({"slug": "military-discharge-date", "name": "군인 전역일 계산기",
                         "status": "active", "published_url": None, "template_id": tpl_id})

    class _AG:
        @staticmethod
        def generate_calculator(c, cfg):
            raise AssertionError("Tier2-B는 ag를 타지 않아야 함")

    class _SG:
        @staticmethod
        def generate_all(cfg):
            return {}

    site_dir = tmp_path / "site"
    site_dir.mkdir()
    (site_dir / "military-discharge-date").write_text("x", encoding="utf-8")
    res = RS.main(cfg=cfg, repo=repo, site_dir=site_dir, ag=_AG, sg=_SG)
    assert res["errors"]
    assert not repo.get_by_id(calc_id)["published_url"]
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == build_military_discharge_html()


def test_concurrent_sync_same_source_is_consistent():
    """같은 원천으로 동시에 동기화해도 최종 DB는 원천 HTML과 같다."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from modules.app_factory import build_military_discharge_html, sync_military_template

    class _BarrierRepo:
        def __init__(self, tpl):
            self.tpl = dict(tpl)
            self.updates = []
            self.barrier = threading.Barrier(2)

        def get_by_id(self, template_id):
            row = dict(self.tpl)
            self.barrier.wait(timeout=5)
            return row

        def update(self, template_id, data):
            self.updates.append(dict(data))
            self.tpl.update(data)

    repo = _BarrierRepo({"template_id": "tpl_x", "html_template": "<html>stale</html>"})
    with ThreadPoolExecutor(max_workers=2) as ex:
        results = list(ex.map(lambda _: sync_military_template(repo, "tpl_x"), range(2)))
    expected = build_military_discharge_html()
    assert all(r["html"] == expected for r in results)
    assert repo.tpl["html_template"] == expected
    assert len(repo.updates) == 2
