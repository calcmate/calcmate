# -*- coding: utf-8 -*-
"""AP-7.2: 2027 예행연습이 생성 결과를 그 결과의 기준일에 맞는 검증값과 비교한다."""
import sys

import pytest

from modules.registry_loader import invalidate, rate_as_of
from scripts import dryrun_2027_rate_isolation as D


@pytest.fixture(autouse=True)
def _restore_cache():
    yield
    invalidate()


def test_parity_uses_the_date_each_output_was_generated_for(monkeypatch, tmp_path):
    seen = []

    def fake_generate(asof, calcs, cfg, out_root):
        D._set_asof(asof)
        return {"x": {"files": {"script.js": asof}, "script_js_sha256": asof}}

    def fake_parity(slug, js):
        seen.append((js, rate_as_of().isoformat()))
        return {"status": "MATCH"}

    monkeypatch.setenv("CALCMATE_RATE_AS_OF", "2026-12-22")
    monkeypatch.setattr(D, "_load_calcs", lambda cfg: [{"slug": "x"}])
    monkeypatch.setattr(D, "_generate_for_asof", fake_generate)
    monkeypatch.setattr("modules.engine_parity.evaluate_engine_parity", fake_parity)
    monkeypatch.setattr(D, "_snapshot_protected", lambda: {})
    monkeypatch.setattr(D, "_site_diff", lambda *a: [])
    monkeypatch.setattr(D, "_impact_analysis", lambda changed: {"rate_schedule_effective_2027_plus": []})
    monkeypatch.setattr(D, "_revision_linkage", lambda *a: {
        "available": False, "entities": [], "severity": None, "detectable_entities": 0})
    monkeypatch.setattr(sys, "argv", ["dryrun", "--out", str(tmp_path),
                                      "--asof-2026", "2026-12-31", "--asof-2027", "2027-01-01"])
    D.main()

    assert seen == [("2026-12-31", "2026-12-31"), ("2027-01-01", "2027-01-01")]
    assert rate_as_of().isoformat() == "2026-12-22"  # 끝나면 원래 기준일로 돌아온다
