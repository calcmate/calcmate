# -*- coding: utf-8 -*-
"""tests/test_cq13_legal_master_expiry.py — CQ-13 legal_master expiry (first slice).

CQ-13: legal_master 엔티티에 effective_from/effective_to/version을 추가하고,
만료된 근거는 차단한다.
"""
from datetime import date, timedelta

import modules.registry_loader as RL


def test_legal_master_entities_have_expiry_fields():
    lm = RL.load_legal_master(force=True)
    assert lm, "legal_master empty"
    for eid, ent in lm.items():
        assert isinstance(ent, dict), eid
        assert "effective_from" in ent, eid
        assert "effective_to" in ent, eid
        assert "version" in ent, eid
        assert ent.get("version"), eid


def test_real_legal_master_has_no_expired_entries():
    # as of a far-future date some might expire; use today's baseline (null effective_to → none expired)
    lm = RL.load_legal_master(force=True)
    expired = [eid for eid, ent in lm.items()
               if RL.legal_basis_effective(ent, as_of=date.today())[1] == "expired"]
    assert expired == [], expired


def test_expired_entity_is_blocked():
    ent = {"effective_from": "2020-01-01", "effective_to": "2020-12-31", "version": "1.0.0"}
    assert RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))[1] == "expired"
    ok, reason = RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))
    assert ok is False and reason == "expired"


def test_not_yet_effective_entity():
    ent = {"effective_from": "2030-01-01", "effective_to": None, "version": "1.0.0"}
    ok, reason = RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))
    assert ok is False and reason == "not_yet_effective"
    assert RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))[1] != "expired"


def test_missing_fields_backward_compat():
    ent = {"law": "x", "article": "y"}
    ok, reason = RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))
    assert ok is True and reason == "effective"
    assert RL.legal_basis_effective(ent, as_of=date(2026, 1, 1))[1] != "expired"


def test_schema_validator_passes_real_master():
    errors = RL.validate_legal_master_schema(force=True)
    assert errors == [], errors


def test_schema_validator_catches_bad_fields():
    import modules.registry_loader as rl
    orig = rl.load_legal_master
    rl.load_legal_master = lambda force=False: {
        "bad": {"law": "x", "article": "y", "effective_from": "not-a-date",
                "effective_to": "2020-01-01", "version": ""},
        "bad2": {"law": "", "article": "y", "effective_from": "2020-01-01",
                 "effective_to": "2019-01-01", "version": "1.0.0"},
    }
    try:
        errors = rl.validate_legal_master_schema(force=True)
        assert any("invalid effective_from" in e for e in errors)
        assert any("effective_to before effective_from" in e for e in errors)
        assert any("missing/invalid version" in e for e in errors)
        assert any("missing law" in e for e in errors)
    finally:
        rl.load_legal_master = orig


def test_evaluate_legal_requirement_blocks_expired():
    import modules.registry_loader as rl
    orig_lm = rl.load_legal_master
    orig_v3 = rl.load_registry_v3
    rl.load_legal_master = lambda force=False: {
        "ref_expired": {"law": "x", "article": "y", "effective_from": "2020-01-01",
                        "effective_to": "2020-12-31", "version": "1.0.0"},
    }
    rl.load_registry_v3 = lambda force=False: {
        "calc": {"legal_requirement": "REQUIRED", "legal_refs": ["ref_expired"]},
    }
    try:
        cleared, reason = rl.evaluate_legal_requirement(
            rl.load_registry_v3()["calc"], force=True)
        assert cleared is False
        assert "만료된 legal_refs" in reason
    finally:
        rl.load_legal_master = orig_lm
        rl.load_registry_v3 = orig_v3


def test_expired_legal_bases_filters_correctly():
    # monkeypatch load_legal_master? Use helper directly via a temp entity by patching
    import modules.registry_loader as rl
    orig = rl.load_legal_master
    rl.load_legal_master = lambda force=False: {
        "e1": {"effective_from": "2020-01-01", "effective_to": "2020-12-31", "version": "1.0.0"},
        "e2": {"effective_from": "2020-01-01", "effective_to": None, "version": "1.0.0"},
    }
    try:
        lm = rl.load_legal_master(force=True)
        res = [eid for eid, ent in lm.items()
               if rl.legal_basis_effective(ent, as_of=date(2026, 1, 1))[1] == "expired"]
        assert res == ["e1"]
    finally:
        rl.load_legal_master = orig


def test_legal_gate_legacy_blocks_expired_basis():
    import modules.registry_loader as rl
    orig_lm = rl.load_legal_master
    orig_v2 = rl.load_registry
    orig_v3 = rl.load_registry_v3
    rl.load_legal_master = lambda force=False: {
        "ref_expired": {"law": "x", "article": "y", "effective_from": "2020-01-01",
                        "effective_to": "2020-12-31", "version": "1.0.0"},
    }
    rl.load_registry = lambda force=False: {"calc": {"needs_human_legal": False}}
    rl.load_registry_v3 = lambda force=False: {"calc": {"legal_refs": ["ref_expired"]}}
    try:
        cleared, reason, explicit = rl.legal_gate("calc", "deploy")
        assert cleared is False
        assert explicit is False
    finally:
        rl.load_legal_master = orig_lm
        rl.load_registry = orig_v2
        rl.load_registry_v3 = orig_v3
