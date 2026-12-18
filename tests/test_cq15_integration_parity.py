import modules.registry_loader as rl


def test_run_regression_with_engine_parity_real():
    res = rl.run_regression_with_engine_parity(
        ["bmi-calculator"],
        {"bmi-calculator": ""},
        approved_versions={"bmi-calculator": "1.0.0"},
    )
    assert len(res) == 1
    r = res[0]
    assert r["slug"] == "bmi-calculator"
    assert r["passed"] is False  # empty js -> UNDETERMINED
    assert r["candidate_version"] == "1.0.0-candidate"
    assert r["overwrite_approved"] is False
