import modules.registry_loader as rl


def test_make_version_candidate_does_not_overwrite():
    assert rl.make_version_candidate("2.0.0") == "2.0.0-candidate"
    assert rl.make_version_candidate("") == "0.0.0-candidate"


def test_regression_candidates_no_overwrite():
    cands = rl.regression_candidates(["calc_a", "calc_b"])
    assert len(cands) == 2
    assert all(c["overwrite_approved"] is False for c in cands)
    assert all(c["action"] == "regression" for c in cands)


def test_run_regression_for_impacted_records_and_candidates():
    import modules.registry_loader as rl
    approved = {"calc_a": "1.0.0", "calc_b": "2.0.0"}

    def compare(slug):
        return (slug == "calc_a", "ok" if slug == "calc_a" else "mismatch")

    res = rl.run_regression_for_impacted(["calc_a", "calc_b"], compare, approved_versions=approved)
    assert len(res) == 2
    assert res[0]["passed"] is True
    assert res[1]["passed"] is False
    assert res[0]["candidate_version"] == "1.0.0-candidate"
    assert res[1]["candidate_version"] == "2.0.0-candidate"
    assert all(r["overwrite_approved"] is False for r in res)
    # approved versions unchanged
    assert approved == {"calc_a": "1.0.0", "calc_b": "2.0.0"}


def test_persist_regression_results(tmp_path):
    import modules.registry_loader as rl
    import json
    res = [{"slug": "a", "passed": True}]
    out = tmp_path / "reg.json"
    path = rl.persist_regression_results(res, out)
    assert path == str(out)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data == res
