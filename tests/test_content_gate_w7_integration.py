# -*- coding: utf-8 -*-
"""tests/test_content_gate_w7_integration.py — W7 READY/Build 차단 통합 검증."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest


@pytest.fixture(autouse=True)
def _cq09_snapshot_available(monkeypatch):
    import modules.app_factory as _af
    monkeypatch.setattr(_af, "_has_successful_build", lambda slug: True)


def _write_af_yaml(tmp_path, yaml_name, slug, entry):
    import yaml
    data = {slug: entry}
    (tmp_path / f"{yaml_name}.yaml").write_text(
        yaml.dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )


def test_promote_blocked_when_content_gate_not_ok(tmp_path, monkeypatch):
    from modules import app_factory as AF

    entry = {
        "source": "app_factory", "status": "HOLD", "category": "세금/세법",
        "review_checklist": [
            {"id": "input_validation_review", "severity": "critical",
             "label": "입력값 검증 정책 확인", "checked": True},
        ],
    }
    _write_af_yaml(tmp_path, "labor_af", "diag-ready-block", entry)
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {"diag-ready-block": entry})
    monkeypatch.setattr(AF, "_REG_DIR", tmp_path)
    monkeypatch.setattr("modules.registry_loader.invalidate", lambda: None)
    monkeypatch.setattr("modules.content_gate.storage.content_gate_transition_allowed", lambda *a, **k: False)

    ok, msg = AF.promote_to_ready("diag-ready-block")
    assert not ok
    assert "content gate" in msg


def test_promote_blocked_when_stale_verdict(tmp_path, monkeypatch):
    from modules import app_factory as AF

    entry = {
        "source": "app_factory", "status": "HOLD", "category": "세금/세법",
        "review_checklist": [
            {"id": "input_validation_review", "severity": "critical",
             "label": "입력값 검증 정책 확인", "checked": True},
        ],
    }
    _write_af_yaml(tmp_path, "labor_af", "diag-ready-stale", entry)
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {"diag-ready-stale": entry})
    monkeypatch.setattr(AF, "_REG_DIR", tmp_path)
    monkeypatch.setattr("modules.registry_loader.invalidate", lambda: None)
    # Simulate a stale verdict: ready_ok returns False due to fp mismatch.
    monkeypatch.setattr("modules.content_gate.storage.content_gate_ready_ok", lambda *a, **k: False)

    ok, msg = AF.promote_to_ready("diag-ready-stale")
    assert not ok
    assert "content gate" in msg


def test_promote_requires_reevaluation_when_missing_verdict(tmp_path, monkeypatch):
    from modules import app_factory as AF

    entry = {
        "source": "app_factory", "status": "HOLD", "category": "세금/세법",
        "review_checklist": [
            {"id": "input_validation_review", "severity": "critical",
             "label": "입력값 검증 정책 확인", "checked": True},
        ],
    }
    _write_af_yaml(tmp_path, "labor_af", "diag-ready-reeval", entry)
    monkeypatch.setattr("modules.registry_loader.load_registry_v3", lambda force=False: {"diag-ready-reeval": entry})
    monkeypatch.setattr(AF, "_REG_DIR", tmp_path)
    monkeypatch.setattr("modules.registry_loader.invalidate", lambda: None)
    # current_fp_hash supplied with no run → needs_reevaluation True
    h = "a" * 64

    ok, msg = AF.promote_to_ready("diag-ready-reeval", current_fp_hash=h)
    assert not ok
    assert "재평가" in msg
