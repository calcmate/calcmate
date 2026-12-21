#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CI 2027 드라이런용 계산기 시드 (고정 fixture 기반).

config/ci_dryrun_calculators.json의 15종을 DB에 upsert한다.
레지스트리(v3) slug와 fixture slug가 다르면 실패한다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIXTURE = ROOT / "config" / "ci_dryrun_calculators.json"


def load_fixture(path: Path = FIXTURE) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError(f"empty/invalid fixture: {path}")
    return data


def seed_ci_calculators(cfg: dict, rows: list[dict]) -> int:
    from adapters.db.factory import get_db_adapter
    from repositories.calculator_repository import CalculatorRepository
    db = get_db_adapter(cfg)
    repo = CalculatorRepository(db)
    for row in rows:
        repo.upsert_by_slug(dict(row))
    return len(rows)


def main():
    from modules.calculator_seed import seed_templates
    from modules.config_loader import load_config
    from modules.registry_loader import load_registry_v3

    cfg = load_config()
    rows = load_fixture()
    reg_slugs = set((load_registry_v3() or {}).keys())
    fixture_slugs = {r.get("slug") for r in rows}
    missing = sorted(reg_slugs - fixture_slugs)
    extra = sorted(fixture_slugs - reg_slugs)
    if missing or extra:
        raise SystemExit(f"[seed_ci_dryrun] slug mismatch: missing={missing} extra={extra}")
    templates = seed_templates(cfg)
    calculators = seed_ci_calculators(cfg, rows)
    print(json.dumps({"templates": templates, "calculators": calculators}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
