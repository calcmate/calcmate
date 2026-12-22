# -*- coding: utf-8 -*-
"""tests/test_ci_dryrun_seed_fixture.py — CI 드라이런 시드 fixture 검증."""
import json
from pathlib import Path

from modules.registry_loader import load_registry_v3

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "config" / "ci_dryrun_calculators.json"
REQUIRED_FIELDS = {
    "slug", "name", "formula", "input_schema", "output_schema", "labels", "status",
}


def test_fixture_matches_registry_calculators():
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
    slugs = [r["slug"] for r in rows]
    assert len(slugs) == len(set(slugs)) == 15
    assert set(slugs) == set((load_registry_v3() or {}).keys())
    for row in rows:
        assert REQUIRED_FIELDS <= set(row), row.get("slug")
        assert row["status"] == "active", row["slug"]
