# -*- coding: utf-8 -*-
"""
Ground Truth Loader
"""

import json
import os
from pathlib import Path
from typing import Optional
from datetime import datetime

from modules.factory.ground_truth import GroundTruthSuite, GroundTruthCase
from modules.factory.ground_truth.schema import SUITE_SCHEMA, SUITE_FILENAME_PATTERN, VALID_STATUSES

GT_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ground_truth"


class LoaderError(Exception):
    """Ground Truth loading error."""
    pass


def _validate_calculator_id_match(data: dict, calculator_id: str) -> None:
    if data.get("calculator_id") != calculator_id:
        raise LoaderError(
            f"calculator_id mismatch: file has '{data.get('calculator_id')}', expected '{calculator_id}'"
        )


def _validate_version_match(data: dict, version: str) -> None:
    # Normalize version for comparison (strip 'v' prefix if present)
    expected_version = version
    if expected_version.startswith("v"):
        expected_version = expected_version[1:]
    if data.get("version") != expected_version:
        raise LoaderError(
            f"version mismatch: file has '{data.get('version')}', expected '{expected_version}'"
        )


def _validate_suite_schema(data: dict) -> None:
    required_fields = ["suite_id", "calculator_id", "version", "status", "created_at", "updated_at", "cases"]
    for field in required_fields:
        if field not in data:
            raise LoaderError(f"Missing required field: {field}")

    if data["status"] not in ["DRAFT", "RELEASED", "DEPRECATED"]:
        raise LoaderError(f"Invalid status: {data['status']}")

    if not isinstance(data.get("cases"), list):
        raise LoaderError("cases must be a list")

    case_ids = set()
    for i, case in enumerate(data["cases"]):
        required_case_fields = ["case_id", "calculator_id", "inputs", "expected_outputs", "source", "tolerance", "effective_from"]
        for field in required_case_fields:
            if field not in case:
                raise LoaderError(f"Case {i}: missing required field '{field}'")

        if case["case_id"] in case_ids:
            raise LoaderError(f"Duplicate case_id: {case['case_id']}")
        case_ids.add(case["case_id"])

        if case["calculator_id"] != data["calculator_id"]:
            raise LoaderError(f"Case {case['case_id']}: calculator_id mismatch")

        if not case.get("inputs") or not isinstance(case["inputs"], dict):
            raise LoaderError(f"Case {case['case_id']}: inputs must be a non-empty dict")

        if not case.get("expected_outputs") or not isinstance(case["expected_outputs"], dict):
            raise LoaderError(f"Case {case['case_id']}: expected_outputs must be a non-empty dict")

        if case.get("tolerance", -1) < 0:
            raise LoaderError(f"Case {case['case_id']}: tolerance must be >= 0")


def _load_suite_from_file(filepath: Path, calculator_id: str, version: str) -> 'GroundTruthSuite':
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise LoaderError(f"Invalid JSON in {filepath}: {e}")

    _validate_calculator_id_match(data, calculator_id)
    _validate_version_match(data, version)
    _validate_suite_schema(data)

    cases = [GroundTruthCase.from_dict(c) for c in data["cases"]]
    suite = GroundTruthSuite(
        suite_id=data["suite_id"],
        calculator_id=data["calculator_id"],
        version=data["version"],
        cases=cases,
        created_at=data["created_at"],
        updated_at=data["updated_at"],
    )
    return suite


def load_suite(calculator_id: str, version: str) -> 'GroundTruthSuite':
    """
    Load a specific Ground Truth suite.

    Args:
        calculator_id: Calculator identifier
        version: Version string (e.g., "v1", "v1.0", "v2")

    Returns:
        GroundTruthSuite object

    Raises:
        LoaderError: If file not found, invalid JSON, or validation fails
    """
    # Normalize version to filename format
    if not version.startswith("v"):
        version = f"v{version}"
    filename = f"{version}.json"

    filepath = GT_ROOT / calculator_id / filename
    if not filepath.exists():
        raise LoaderError(f"Ground Truth suite not found: {filepath}")

    return _load_suite_from_file(filepath, calculator_id, version)


def load_latest(calculator_id: str) -> 'GroundTruthSuite':
    """
    Load the latest version of a Ground Truth suite.

    Args:
        calculator_id: Calculator identifier

    Returns:
        GroundTruthSuite object (latest version)

    Raises:
        LoaderError: If no suites found for calculator
    """
    calc_dir = GT_ROOT / calculator_id
    if not calc_dir.exists() or not calc_dir.is_dir():
        raise LoaderError(f"No Ground Truth directory for calculator: {calculator_id}")

    json_files = list(calc_dir.glob("v*.json"))
    if not json_files:
        raise LoaderError(f"No Ground Truth versions found for calculator: {calculator_id}")

    # Sort by version (natural sort)
    def version_key(f):
        stem = f.stem[1:]  # remove 'v' prefix
        parts = stem.split(".")
        return tuple(int(p) for p in parts)

    json_files.sort(key=version_key)
    latest_file = json_files[-1]
    version = latest_file.stem  # e.g., "v1" or "v1.0"

    return _load_suite_from_file(latest_file, calculator_id, version)