"""CQ-09: failing-injection tests proving validation failures block READY/deploy/build."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import modules.app_factory as af
from modules.app_factory import promote_to_ready


def _registry_entry(tmp_path, monkeypatch, *, checklist_ok=True, status="HOLD"):
    import yaml
    reg_dir = tmp_path / "registry"
    reg_dir.mkdir(exist_ok=True)
    entry = {
        "test-calc": {
            "source": "app_factory",
            "status": status,
            "category": "",
            "review_checklist": [
                {"id": "c1", "severity": "critical", "checked": checklist_ok},
            ],
            "formula_confirmation": {
                "status": "operator_confirmed",
                "formula_sha256": "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881",
            },
        }
    }
    (reg_dir / "test_af.yaml").write_text(
        yaml.dump(entry, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    monkeypatch.setattr(af, "_REG_DIR", reg_dir)
    from modules import registry_loader as rl
    monkeypatch.setattr(rl, "_REG_DIR", reg_dir)
    rl.invalidate()
    return reg_dir


def test_promote_blocks_on_incomplete_checklist(tmp_path, monkeypatch):
    import modules.app_factory as af
    monkeypatch.setattr(af, "_has_successful_build", lambda slug: True)
    _registry_entry(tmp_path, monkeypatch, checklist_ok=False)
    ok, msg = promote_to_ready("test-calc", current_formula="x")
    assert ok is False
    assert "필수 검토 항목" in msg or "미완료" in msg


def test_promote_blocks_on_missing_content_gate(tmp_path, monkeypatch):
    import modules.app_factory as af
    monkeypatch.setattr(af, "_has_successful_build", lambda slug: True)
    _registry_entry(tmp_path, monkeypatch, checklist_ok=True)
    from modules import content_gate as cg
    # force content gate to deny
    monkeypatch.setattr(cg.storage if hasattr(cg, "storage") else cg, "content_gate_transition_allowed",
                       lambda *a, **k: False, raising=False)
    ok, msg = promote_to_ready("test-calc", current_formula="x")
    # Either blocked by content gate or by another gate; must not succeed silently
    assert ok is False


def test_build_blocks_on_qa_failure(monkeypatch):
    import api.services.calculator_service as cs
    # make _get_calc_or_raise return a minimal calc
    fake_calc = {"slug": "t", "name": "t", "template_id": None}
    monkeypatch.setattr(cs, "_get_calc_or_raise", lambda slug: (fake_calc, {}, {}))
    # make generate_calculator return files
    import modules.app_generator as AG
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg: {
        "index.html": "<html></html>", "style.css": "", "script.js": "",
        "_formula_valid": True, "_formula_msg": "",
    })
    # make pre_build_qa return a failing step
    from modules.review_center import pre_build_qa as real_pqa
    monkeypatch.setattr("modules.review_center.pre_build_qa", lambda *a, **k: [
        {"step": 1, "label": "s", "passed": False, "skipped": False, "detail": "fail"}
    ])
    # validate_html_js_completeness pass
    monkeypatch.setattr("modules.review_center.validate_html_js_completeness",
                       lambda html: (True, "ok", []))
    # site snapshot write no-op
    monkeypatch.setattr("modules.site_snapshot.write_site_snapshot", lambda *a, **k: "/tmp/x")
    # evaluate_build_qa_gate real (should block)
    res = cs.build_calculator("t")
    assert res["ok"] is False


def test_has_successful_build_real_filesystem(tmp_path, monkeypatch):
    import modules.app_factory as af
    import modules.site_snapshot as ss
    fake_site = tmp_path / "_site"
    monkeypatch.setattr(ss, "PRODUCTION_SITE_DIR", fake_site)
    slug = "real-snap-test"
    base = fake_site / slug
    assert af._has_successful_build(slug) is False
    base.mkdir(parents=True)
    (base / "index.html").write_text("<html></html>", encoding="utf-8")
    assert af._has_successful_build(slug) is True


def test_promote_blocks_without_build_snapshot(monkeypatch):
    import modules.app_factory as af
    monkeypatch.setattr(af, "_has_successful_build", lambda slug: False)
    # minimal registry entry that otherwise passes
    import yaml, tempfile, os
    from pathlib import Path
    d = Path(tempfile.mkdtemp()) / "reg"
    d.mkdir()
    entry = {
        "snap-calc": {
            "source": "app_factory", "status": "HOLD", "category": "",
            "review_checklist": [{"id": "c1", "severity": "critical", "checked": True}],
            "formula_confirmation": {"status": "operator_confirmed",
                                     "formula_sha256": "2d711642b726b04401627ca9fbac32f5c8530fb1903cc4db02258717921a4881"},
        }
    }
    (d / "af.yaml").write_text(yaml.dump(entry, allow_unicode=True, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(af, "_REG_DIR", d)
    from modules import registry_loader as rl
    monkeypatch.setattr(rl, "_REG_DIR", d)
    rl.invalidate()
    ok, msg = af.promote_to_ready("snap-calc", current_formula="x")
    assert ok is False
    assert "스냅샷" in msg or "Build" in msg


def test_deploy_blocks_without_build_snapshot(direct_push_allowed, monkeypatch):
    import api.services.calculator_service as cs
    monkeypatch.setattr("modules.app_factory._has_successful_build", lambda slug: False)
    fake_calc = {"slug": "t", "name": "t", "id": "t"}
    fake_v3 = {"t": {"source": "seed", "status": "READY"}}
    monkeypatch.setattr(cs, "_get_calc_or_raise", lambda slug: (fake_calc, fake_v3, {}))
    from modules.deploy_freeze import is_frozen
    monkeypatch.setattr("modules.deploy_freeze.is_frozen", lambda: False)
    # legal gate pass
    monkeypatch.setattr("modules.registry_loader.legal_gate", lambda *a, **k: (True, "ok", False))
    res = cs.deploy_calculator("t")
    assert res["ok"] is False
    assert res["stage"] == "gate"


def test_deploy_blocks_on_hold(direct_push_allowed, monkeypatch):
    import api.services.calculator_service as cs
    fake_calc = {"slug": "t", "name": "t", "id": "t"}
    fake_v3 = {"t": {"source": "app_factory", "status": "HOLD"}}
    monkeypatch.setattr(cs, "_get_calc_or_raise", lambda slug: (fake_calc, fake_v3, {}))
    from modules.deploy_freeze import is_frozen
    monkeypatch.setattr("modules.deploy_freeze.is_frozen", lambda: False)
    res = cs.deploy_calculator("t")
    assert res["ok"] is False
    assert res["stage"] == "gate"