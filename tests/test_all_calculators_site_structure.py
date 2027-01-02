# -*- coding: utf-8 -*-
"""15개 계산기 운영 _site 구조 검사(읽기 전용) 테스트."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def _load_mod():
    spec = importlib.util.spec_from_file_location(
        "_check_all_calculators_site_structure",
        ROOT / "scripts" / "_check_all_calculators_site_structure.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_all_calculators_site_structure_passes():
    mod = _load_mod()
    result = mod.check()
    assert result["status"] == "PASS", result.get("message")
    from modules.registry_loader import load_registry_v3
    assert sorted(r["slug"] for r in result["results"]) == sorted(load_registry_v3())
    assert all(r.get("status") == "PASS" for r in result["results"])
