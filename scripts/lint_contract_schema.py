# -*- coding: utf-8 -*-
"""Contract parity-schema lint.

Reject contract files missing test_cases, tolerance, or gt_independence, and
require non-empty gt_source evidence with gt_independence=VERIFIED.
"""
import argparse
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTRACT_DIR = ROOT / "docs" / "contract_schema" / "instances"
REQUIRED = ("test_cases", "tolerance", "gt_independence")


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


def has_explicit_exemption(data):
    if not isinstance(data, dict) or data.get("parity_exempt") is not True:
        return False
    reason = data.get("parity_exempt_reason")
    return isinstance(reason, str) and reason.strip() != ""


def contract_problems(data):
    problems = missing_fields(data)
    if not isinstance(data, dict):
        return problems
    source = data.get("gt_source")
    if not isinstance(source, str) or not source.strip():
        problems.append("gt_source")
    if "gt_independence" not in problems and data.get("gt_independence") != "VERIFIED":
        problems.append(f"gt_independence={data.get('gt_independence')}")
    return problems


def lint_contracts(contract_dir=CONTRACT_DIR):
    errors = {}
    checked = 0
    for path in sorted(Path(contract_dir).glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            errors[path.name] = [f"invalid YAML: {exc}"]
            continue
        checked += 1
        problems = contract_problems(data)
        if problems and not has_explicit_exemption(data):
            errors[path.name] = problems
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
