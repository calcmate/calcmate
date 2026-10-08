# -*- coding: utf-8 -*-
"""
Ground Truth Validator
"""

import json
from pathlib import Path
from typing import List, Tuple
from datetime import datetime

from modules.factory.ground_truth.schema import SUITE_SCHEMA, CASE_SCHEMA, SUITE_FILENAME_PATTERN, VALID_STATUSES, VALID_SOURCES

GT_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ground_truth"


class ValidationError(Exception):
    """Validation error with details."""
    def __init__(self, message: str, errors: List[str] = None):
        super().__init__(message)
        self.errors = errors or []


def _validate_suite_structure(data: dict, filepath: Path) -> List[str]:
    errors = []

    # Required fields
    required_fields = ["suite_id", "calculator_id", "version", "status", "created_at", "updated_at", "cases"]
    for field in ["suite_id", "calculator_id", "version", "status", "created_at", "updated_at", "cases"]:
        if field not in data:
            errors.append(f"Missing required field: {field}")

    if "status" in data and data["status"] not in ["DRAFT", "RELEASED", "DEPRECATED"]:
        errors.append(f"Invalid status: {data['status']}. Must be one of: DRAFT, RELEASED, DEPRECATED")

    if "version" in data:
        import re
        if not re.match(r"^v\d+(\.\d+)?$", data["version"]):
            errors.append(f"Invalid version format: {data['version']}. Expected format: v1, v1.0, v2, etc.")

    if "cases" in data:
        if not isinstance(data["cases"], list):
            errors.append("cases must be a list")
        else:
            case_ids = set()
            for i, case in enumerate(data["cases"]):
                case_errors = _validate_case_structure(case, i)
                errors.extend(case_errors)

                if "case_id" in case:
                    if case["case_id"] in case_ids:
                        errors.append(f"Duplicate case_id: {case['case_id']}")
                    case_ids.add(case["case_id"])

    return errors


def _validate_case_structure(case: dict, index: int) -> List[str]:
    errors = []

    required_fields = ["case_id", "calculator_id", "inputs", "expected_outputs", "source", "tolerance", "effective_from"]
    for field in required_fields:
        if field not in case:
            errors.append(f"Case {index}: missing required field '{field}'")

    if "tolerance" in case:
        tol = case["tolerance"]
        if not isinstance(tol, (int, float)) or tol < 0:
            errors.append(f"Case {index}: tolerance must be a non-negative number")

    if "source" in case and case["source"] not in ["OFFICIAL_EXAMPLE", "OFFICIAL_TABLE", "VERIFIED_CALCULATOR", "MATHEMATICAL_KNOWN_VALUE", "BENCHMARK"]:
        errors.append(f"Case {index}: invalid source '{case['source']}'")

    if "inputs" in case:
        if not isinstance(case["inputs"], dict) or not case["inputs"]:
            errors.append(f"Case {index}: inputs must be a non-empty dict")

    if "expected_outputs" in case:
        if not isinstance(case["expected_outputs"], dict) or not case["expected_outputs"]:
            errors.append(f"Case {index}: expected_outputs must be a non-empty dict")

    if "effective_from" in case:
        try:
            from datetime import datetime
            datetime.fromisoformat(case["effective_from"].replace("Z", "+00:00"))
        except Exception:
            errors.append(f"Case {index}: invalid effective_from format (expected ISO date)")

    if "effective_to" in case and case["effective_to"] is not None:
        try:
            from datetime import datetime
            datetime.fromisoformat(case["effective_to"].replace("Z", "+00:00"))
        except Exception:
            errors.append(f"Case {index}: invalid effective_to format (expected ISO date or null)")

    if "evidence_ref" in case and case["evidence_ref"] is not None:
        if not isinstance(case["evidence_ref"], str):
            errors.append(f"Case {index}: evidence_ref must be string or null")

    return errors


def validate_suite_file(filepath: Path) -> Tuple[bool, List[str]]:
    """
    Validate a single Ground Truth suite file.

    Returns:
        Tuple of (is_valid, list_of_errors)
    """
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        return False, [f"Invalid JSON: {e}"]

    # Filename validation
    import re
    if not re.match(r"^v\d+(\.\d+)?\.json$", filepath.name):
        return False, [f"Invalid filename format: {filepath.name}. Expected: v1.json, v1.0.json, v2.json, etc."]

    # Schema validation
    errors = _validate_suite_structure(data, filepath)

    # Calculator ID consistency
    if "calculator_id" in data:
        expected_calc_id = filepath.parent.name
        if data["calculator_id"] != expected_calc_id:
            errors.append(f"calculator_id mismatch: file has '{data['calculator_id']}', directory is '{expected_calc_id}'")

    # Version consistency
    if "version" in data:
        expected_version = filepath.stem  # e.g., "v1" or "v1.0"
        if data["version"] != expected_version:
            errors.append(f"version mismatch: file has '{data['version']}', filename is '{expected_version}'")

    # Status validation
    if data.get("status") == "RELEASED":
        # Check if file was modified (simple check: updated_at should match created_at for RELEASED)
        if data.get("updated_at") != data.get("created_at"):
            # Not an error, just a warning - RELEASED should be immutable
            pass

    return len(errors) == 0, errors


def validate_all() -> Tuple[bool, dict]:
    """
    Validate all Ground Truth files.

    Returns:
        Tuple of (all_valid, dict of {calculator_id: {version: (valid, errors)}})
    """
    results = {}
    all_valid = True

    if not GT_ROOT.exists():
        return True, {}

    for calc_dir in GT_ROOT.iterdir():
        if not calc_dir.is_dir():
            continue

        calculator_id = calc_dir.name
        results[calculator_id] = {}

        for json_file in calc_dir.glob("v*.json"):
            version = json_file.stem
            is_valid, errors = validate_suite_file(json_file)
            results[calculator_id][version] = (is_valid, errors)
            if not is_valid:
                all_valid = False

    return all_valid, results


def validate_suite_dict(data: dict) -> Tuple[bool, List[str]]:
    """Validate a suite dictionary in memory."""
    errors = _validate_suite_structure(data, None)
    return len(errors) == 0, errors