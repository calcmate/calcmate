import modules.registry_loader as rl


def test_make_version_candidate_does_not_overwrite():
    assert rl.make_version_candidate("2.0.0") == "2.0.0-candidate"
    assert rl.make_version_candidate("") == "0.0.0-candidate"


def test_regression_candidates_no_overwrite():
    cands = rl.regression_candidates(["calc_a", "calc_b"])
    assert len(cands) == 2
    assert all(c["overwrite_approved"] is False for c in cands)
    assert all(c["action"] == "regression" for c in cands)
