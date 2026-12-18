import modules.registry_loader as rl


def test_find_impacted_unions_v2_and_v3():
    orig_v2 = rl.load_registry
    orig_v3 = rl.load_registry_v3
    rl.load_registry = lambda force=False: {
        "calc_a": {"legal_refs": ["ent1"]},
        "calc_b": {"legal_refs": []},
    }
    rl.load_registry_v3 = lambda force=False: {
        "calc_b": {"legal_refs": ["ent1"]},
        "calc_c": {"legal_refs": ["ent2"]},
    }
    try:
        assert rl.find_impacted("ent1") == ["calc_a", "calc_b"]
        assert rl.find_impacted("ent2") == ["calc_c"]
        assert rl.find_impacted("ent_none") == []
    finally:
        rl.load_registry = orig_v2
        rl.load_registry_v3 = orig_v3


def test_detect_legal_changes():
    import modules.registry_loader as rl
    old = {"e1": {"law": "x", "effective_to": "2020-12-31", "version": "1.0.0"},
           "e2": {"law": "y", "version": "1.0.0"}}
    new = {"e1": {"law": "x", "effective_to": "2021-12-31", "version": "1.1.0"},
           "e3": {"law": "z", "version": "1.0.0"}}
    changes = rl.detect_legal_changes(old, new)
    assert ("e1", "modified") in changes
    assert ("e2", "removed") in changes
    assert ("e3", "added") in changes


def test_impacted_by_legal_change():
    import modules.registry_loader as rl
    orig_v2 = rl.load_registry
    orig_v3 = rl.load_registry_v3
    rl.load_registry = lambda force=False: {"calc_a": {"legal_refs": ["e1"]}}
    rl.load_registry_v3 = lambda force=False: {}
    old = {"e1": {"law": "x", "version": "1.0.0"}}
    new = {"e1": {"law": "x", "version": "2.0.0"}}
    try:
        assert rl.impacted_by_legal_change(old, new) == ["calc_a"]
    finally:
        rl.load_registry = orig_v2
        rl.load_registry_v3 = orig_v3
