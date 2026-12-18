# -*- coding: utf-8 -*-
"""tests/test_rms_u2c.py — U-2c: RMS rejects content_ssot changes without version bump."""
import copy
import hashlib
from pathlib import Path

import pytest
import yaml

import modules.rms as rms

SLUG = "test-slug"
OTHER = "other-slug"

MASTER_TEXT = """\
# header
#
schema_version: 2
{other}:
  name: other
{slug}:
  name: test
  content_ssot:
    version: "1"
    effective_year: 2026
    source:
      authority: "A"
      verified_at: "2026-08-17"
    items:
      - item: "x"
        value: "10"
""".format(slug=SLUG, other=OTHER)


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture
def env(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    paths = {
        "master": docs / "legal_basis.master.yaml",
        "draft": docs / "legal_basis.draft.yaml",
        "audit": docs / "LEGAL_BASIS_AUDIT.md",
        "archive_dir": docs / "legal_basis.archive",
        "backup_dir": docs / "legal_basis.backup",
        "lock": docs / ".rms_write.lock",
    }
    monkeypatch.setattr(rms, "_BASE", tmp_path)
    monkeypatch.setattr(rms, "_MASTER", paths["master"])
    monkeypatch.setattr(rms, "_DRAFT", paths["draft"])
    monkeypatch.setattr(rms, "_AUDIT", paths["audit"])
    monkeypatch.setattr(rms, "_ARCHIVE_DIR", paths["archive_dir"])
    monkeypatch.setattr(rms, "_BACKUP_DIR", paths["backup_dir"])
    monkeypatch.setattr(rms, "_LOCK_PATH", paths["lock"])
    paths["master"].write_text(MASTER_TEXT, encoding="utf-8")
    # draft base: same content but value changed, version unchanged
    data = yaml.safe_load(MASTER_TEXT)
    entry = copy.deepcopy(data[SLUG])
    entry["content_ssot"]["items"][0]["value"] = "20"
    entry["rms_status"] = "APPROVED"
    entry["rms_detected"] = "2026-10-18"
    entry["rms_source"] = "test"
    entry["rms_changes"] = {}
    entry["rms_approved_by"] = "운영자"
    entry["rms_approved_at"] = "2026-10-18"
    paths["draft"].write_text(yaml.safe_dump({SLUG: entry}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    monkeypatch.setattr(rms, "run_regression", lambda: (True, "stub"))
    monkeypatch.setattr(rms, "_notify_rms", lambda *a, **k: None)
    yield paths


def test_u2c_rejects_content_change_without_version_bump(env):
    before = env["master"].read_bytes()
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "REJECTED", r
    assert "U-2c" in r["message"]
    assert env["master"].read_bytes() == before


def test_u2c_allows_content_change_with_version_bump(env):
    # bump version in draft
    d = yaml.safe_load(env["draft"].read_text(encoding="utf-8"))
    d[SLUG]["content_ssot"]["version"] = "2"
    env["draft"].write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "PROMOTED", r


def test_u2c_allows_unchanged_content_same_version_rejected_as_identical(env):
    # make draft identical to master
    d = yaml.safe_load(env["master"].read_text(encoding="utf-8"))
    entry = copy.deepcopy(d[SLUG])
    entry["rms_status"] = "APPROVED"
    entry["rms_detected"] = "2026-10-18"
    entry["rms_source"] = "test"
    entry["rms_changes"] = {}
    entry["rms_approved_by"] = "운영자"
    entry["rms_approved_at"] = "2026-10-18"
    env["draft"].write_text(yaml.safe_dump({SLUG: entry}, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "REJECTED"
    assert "이미 같음" in r["message"]


def test_u2c_rejects_missing_version_on_content_change(env):
    d = yaml.safe_load(env["draft"].read_text(encoding="utf-8"))
    del d[SLUG]["content_ssot"]["version"]
    env["draft"].write_text(yaml.safe_dump(d, allow_unicode=True, sort_keys=False), encoding="utf-8")
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "REJECTED"