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
