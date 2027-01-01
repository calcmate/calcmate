# -*- coding: utf-8 -*-
"""DB 템플릿으로 만드는 계산기(Tier2-B)의 공통 경로. 지금 등록된 계산기는 없다(AP-9.1에서 군인 전역일이 공통 생성으로 옮겨짐).

군인 전역일의 계산은 tests/test_ap91_batch6.py와 tests/test_cq19_military_discharge_answers.py가 본다.
"""
from pathlib import Path

import pytest

from modules.app_factory import _build_tier2b_app, build_contract, check_hold_rules

ROOT = Path(__file__).resolve().parent.parent


def test_new_tier2b_page_is_refused_with_a_reason():
    """예전에는 어떤 이름을 넣어도 군인 전역일 페이지가 나왔다."""
    with pytest.raises(ValueError, match="다음 휴가 계산기.*공통 화면"):
        _build_tier2b_app({"name": "다음 휴가 계산기", "slug": "next-leave", "tier": "Tier2-B"})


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


def _isolated_cfg(tmp_path):
    return {
        "_root": str(tmp_path),
        "DB_ADAPTER": "sqlite",
        "SQLITE_PATH": "data/blog_auto.db",
        "SITE_URL": "https://example.test",
    }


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
    calc = {"id": "calc_mil", "slug": "fake-tier2b", "name": "날짜 견본",
            "status": "active", "template_id": tpl_id}
    monkeypatch.setattr(svc, "_get_calc_or_raise",
                        lambda slug: (dict(calc), {"fake-tier2b": {"status": "READY"}}, cfg))
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg, calc: {})
    monkeypatch.setattr(
        "modules.review_center.pre_build_qa",
        lambda calc, cfg, prev_files=None, files=None: [
            {"step": 1, "label": "s", "passed": True, "skipped": False, "detail": "OK"}])
    monkeypatch.setattr("modules.engine_parity.run_engine_parity_advisory",
                        lambda slug, js: {"mode": "ENFORCED", "blocking": False})
    monkeypatch.setattr("modules.app_generator.generate_calculator", lambda *a, **k: {
        "index.html": "<html></html>", "style.css": "", "script.js": "", "_formula_valid": True, "_formula_msg": ""})
    monkeypatch.setattr("modules.review_center.validate_html_js_completeness", lambda html: (True, "", []))
    spec = {"sync_template": lambda repo, tid: repo.update(tid, {"html_template": "<html>new</html>"}) or {"updated": True}}
    monkeypatch.setattr("modules.app_factory.get_tier2b_spec", lambda slug: spec)
    return svc, cfg, tpl_repo, tpl_id


def test_single_build_blocks_when_template_sync_fails(tmp_path, monkeypatch):
    """DB 동기화 실패 시 Build는 차단되고 사이트 스냅샷을 쓰지 않는다."""
    svc, cfg, tpl_repo, tpl_id = _build_setup(tmp_path, monkeypatch)
    writes = []
    monkeypatch.setattr("modules.site_snapshot.write_site_snapshot",
                        lambda *a: writes.append(a) or str(tmp_path))
    monkeypatch.setattr("modules.app_factory.sync_tier2b_template_for_calc",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("db down")))
    res = svc.build_calculator("fake-tier2b")
    assert res["ok"] is False
    assert "DB 템플릿 동기화 실패" in res["message"]
    assert res["snapshot_dir"] is None
    assert writes == []
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == "<html>stale</html>"


def test_single_build_blocks_when_snapshot_write_fails(tmp_path, monkeypatch):
    """사이트 쓰기 실패 시 Build는 성공으로 보고하지 않는다."""
    svc, cfg, tpl_repo, tpl_id = _build_setup(tmp_path, monkeypatch)
    monkeypatch.setattr("modules.site_snapshot.write_site_snapshot",
                        lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    res = svc.build_calculator("fake-tier2b")
    assert res["ok"] is False
    assert "사이트 스냅샷 쓰기 실패" in res["message"]
    assert res["snapshot_dir"] is None
    assert tpl_repo.get_by_id(tpl_id)["html_template"] == "<html>new</html>"
