# -*- coding: utf-8 -*-
"""Contract parity-schema lint.

Reject contract files missing test_cases, tolerance, or gt_independence so
parity discovery cannot silently skip them.
"""
import argparse
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTRACT_DIR = ROOT / "docs" / "contract_schema" / "instances"
REQUIRED = ("test_cases", "tolerance", "gt_independence")
# Known contract outside the production JS parity scope.
EXEMPT_SLUGS = frozenset({"irp-tax-credit-v2"})


def missing_fields(data):
    if not isinstance(data, dict):
        return list(REQUIRED)
    missing = []
    for key in REQUIRED:
        value = data.get(key)
        if key == "test_cases":
            if not value:
                missing.append(key)
        elif key not in data or value is None:
            missing.append(key)
    return missing


def lint_contracts(contract_dir=CONTRACT_DIR, exempt_slugs=EXEMPT_SLUGS):
    errors = {}
    checked = 0
    for path in sorted(Path(contract_dir).glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors[path.name] = [f"invalid YAML: {exc}"]
            continue
        slug = data.get("slug") if isinstance(data, dict) else None
        if slug in exempt_slugs or path.stem in exempt_slugs:
            continue
        checked += 1
        missing = missing_fields(data)
        if missing:
            errors[path.name] = missing
    return errors, checked


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lint CalcMate contract parity schema.")
    parser.add_argument("--contract-dir", default=str(CONTRACT_DIR))
    args = parser.parse_args(argv)
    errors, checked = lint_contracts(args.contract_dir)
    if errors:
        for name, missing in sorted(errors.items()):
            print(f"CONTRACT_SCHEMA_FAIL {name}: missing {', '.join(missing)}")
        return 1
    print(f"CONTRACT_SCHEMA_OK {checked} contracts checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
