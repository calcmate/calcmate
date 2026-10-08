# -*- coding: utf-8 -*-
"""
Ground Truth Persistence Repository
"""

import json
import os
import shutil
from pathlib import Path
from typing import Optional, List
from datetime import datetime

from modules.factory.ground_truth import GroundTruthSuite, GroundTruthCase, GroundTruthRegistry
from modules.factory.ground_truth.loader import LoaderError, load_suite, load_latest
from modules.factory.ground_truth.validator import validate_suite_file, ValidationError

GT_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "ground_truth"


class RepositoryError(Exception):
    """Repository operation error."""
    pass


class PersistenceGroundTruthRegistry(GroundTruthRegistry):
    """
    Ground Truth Registry backed by JSON files.
    Implements the same interface as the in-memory GroundTruthRegistry.
    """

    def __init__(self):
        self._gt_root = GT_ROOT
        self._gt_root.mkdir(parents=True, exist_ok=True)

    def _get_suite_path(self, calculator_id: str, version: str) -> Path:
        """Get the path to a suite file."""
        calc_dir = self._gt_root / calculator_id
        calc_dir.mkdir(parents=True, exist_ok=True)
        if not version.startswith("v"):
            version = f"v{version}"
        return calc_dir / f"{version}.json"

    def _suite_to_dict(self, suite: 'GroundTruthSuite') -> dict:
        """Convert suite to dictionary for JSON serialization."""
        return {
            "suite_id": suite.suite_id,
            "calculator_id": suite.calculator_id,
            "version": suite.version,
            "spec_version": getattr(suite, "spec_version", "1.0.0"),
            "status": getattr(suite, "status", "DRAFT"),
            "created_at": suite.created_at,
            "updated_at": suite.updated_at,
            "cases": [c.to_dict() for c in suite.cases]
        }

    def add(self, suite: 'GroundTruthSuite') -> 'GroundTruthSuite':
        """
        Add a new suite. Creates a new file.
        Raises error if suite/version already exists.
        """
        filepath = self._get_suite_path(suite.calculator_id, suite.version)

        if filepath.exists():
            raise RepositoryError(f"Suite already exists: {suite.suite_id} (version {suite.version})")

        # Set status to DRAFT by default if not specified
        if not hasattr(suite, "status"):
            suite.status = "DRAFT"

        # Ensure directory exists
        filepath.parent.mkdir(parents=True, exist_ok=True)

        # Atomic write: temp file -> fsync -> atomic replace
        suite_data = self._suite_to_dict(suite)
        temp_path = filepath.with_suffix(".json.tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(suite_data, f, ensure_ascii=False, indent=2)
                os.fsync(f.fileno())
            os.replace(temp_path, filepath)
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise RepositoryError(f"Failed to write suite file: {e}")

        return suite

    def get(self, suite_id: str) -> Optional['GroundTruthSuite']:
        """
        Get a suite by suite_id.
        Searches across all calculators and versions.
        """
        for calc_dir in self._gt_root.iterdir():
            if not calc_dir.is_dir():
                continue
            for json_file in calc_dir.glob("v*.json"):
                try:
                    suite = load_suite(calc_dir.name, json_file.stem)
                    if suite.suite_id == suite_id:
                        return suite
                except LoaderError:
                    continue
        return None

    def get_by_calculator(self, calculator_id: str) -> List['GroundTruthSuite']:
        """Get all suites for a calculator, sorted by version."""
        calc_dir = self._gt_root / calculator_id
        if not calc_dir.exists() or not calc_dir.is_dir():
            return []

        suites = []
        for json_file in calc_dir.glob("v*.json"):
            try:
                suite = load_suite(calculator_id, json_file.stem)
                suites.append(suite)
            except LoaderError:
                continue

        # Sort by version
        def version_key(suite):
            stem = suite.version[1:] if suite.version.startswith("v") else suite.version
            parts = stem.split(".")
            return tuple(int(p) for p in parts)

        suites.sort(key=version_key)
        return suites

    def update(self, suite: 'GroundTruthSuite') -> 'GroundTruthSuite':
        """
        Update an existing suite.
        For RELEASED suites, creates a new version instead of modifying.
        """
        existing = self.get(suite.suite_id)
        if not existing:
            raise RepositoryError(f"Suite not found: {suite.suite_id}")

        # Check if existing is RELEASED
        if getattr(existing, "status", "DRAFT") == "RELEASED":
            # Create new version instead of modifying
            # Parse current version
            ver = existing.version
            if not ver.startswith("v"):
                ver = "v" + ver
            parts = ver[1:].split(".")
            major = int(parts[0])
            minor = int(parts[1]) if len(parts) > 1 else 0
            new_version = f"v{major}.{minor + 1}"

            suite.version = new_version
            suite.suite_id = f"{suite.calculator_id}-v{major}.{minor + 1}"
            suite.status = "DRAFT"
            suite.created_at = datetime.now().isoformat()
            return self.add(suite)

        # For DRAFT, allow update (overwrite)
        suite.updated_at = datetime.now().isoformat()
        if not hasattr(suite, "status"):
            suite.status = "DRAFT"

        filepath = self._get_suite_path(suite.calculator_id, suite.version)
        if not filepath.exists():
            raise RepositoryError(f"Suite file not found for update: {suite.suite_id}")

        suite_data = self._suite_to_dict(suite)
        temp_path = filepath.with_suffix(".json.tmp")
        try:
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(suite_data, f, ensure_ascii=False, indent=2)
            os.fsync(f.fileno())
            os.replace(temp_path, filepath)
        except Exception as e:
            if temp_path.exists():
                temp_path.unlink()
            raise RepositoryError(f"Failed to update suite file: {e}")

        return suite

    def delete(self, suite_id: str) -> bool:
        """
        Mark a suite as DEPRECATED instead of physically deleting.
        """
        existing = self.get(suite_id)
        if not existing:
            return False

        # Mark as DEPRECATED by updating the file
        existing.status = "DEPRECATED"
        existing.updated_at = datetime.now().isoformat()
        self.update(existing)
        return True

    def all(self) -> List['GroundTruthSuite']:
        """Get all suites across all calculators, sorted by calculator_id then version."""
        all_suites = []
        for calc_dir in self._gt_root.iterdir():
            if not calc_dir.is_dir():
                continue
            suites = self.get_by_calculator(calc_dir.name)
            all_suites.extend(suites)

        # Sort by calculator_id, then version
        def sort_key(s):
            ver = s.version[1:] if s.version.startswith("v") else s.version
            parts = ver.split(".")
            ver_tuple = tuple(int(p) for p in parts)
            return (s.calculator_id, ver_tuple)

        all_suites.sort(key=sort_key)
        return all_suites


# Global instance
_global_persistence_registry = None


def get_ground_truth_registry() -> 'GroundTruthRegistry':
    """
    Get the global Ground Truth Registry instance.
    Returns the persistence-backed registry.
    """
    global _global_persistence_registry
    if _global_persistence_registry is None:
        _global_persistence_registry = PersistenceGroundTruthRegistry()
    return _global_persistence_registry