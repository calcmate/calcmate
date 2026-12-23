# -*- coding: utf-8 -*-
"""AP-6.6: CI 테스트 범위 목록과 실행기, 워크플로 연결을 확인한다."""
import importlib.util
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("run_ci_tests", ROOT / "scripts" / "run_ci_tests.py")
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)
SCOPE, FILES = R.load_scope(), R.test_files()
WORKFLOW = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))


def test_every_rule_matches_a_file():
    for pat in SCOPE["required"]:
        assert any(R.fnmatchcase(f, pat) for f in FILES), pat


@pytest.mark.parametrize("name", [
    "test_review_approval.py", "test_ap39b_no_direct_push.py", "test_ap61_law_watch.py",
    "test_ap72_transition_2027.py", "test_deploy_freeze.py", "test_p0_1_rebuild_gate.py",
    "test_p1_6_statutory_ground_truth.py", "test_step28_193_car_tax_compute.py", "test_ci_scope.py",
])
def test_core_checks_are_required(name):
    assert name in R.select("required", SCOPE, FILES)


def test_full_runs_every_file():
    assert R.select("full", SCOPE, FILES) == FILES
    nested = [p for p in (ROOT / "tests").rglob("test_*.py") if p.parent != ROOT / "tests"]
    assert not nested, "하위 폴더의 테스트는 실행기가 찾지 못한다"


def test_external_exclusions_exist_and_have_reasons():
    seen = set()
    for e in SCOPE["needs_external"]:
        assert set(e) == {"test", "reason"} and len(e["reason"].strip()) >= 10, e
        parts = e["test"].split("::")
        assert len(parts) >= 2, f"파일 전체를 빼지 않는다: {e['test']}"
        src = (ROOT / parts[0]).read_text(encoding="utf-8")
        assert re.search(rf"def {re.escape(parts[-1].split('[')[0])}\(", src), e["test"]
        assert e["test"] not in seen
        seen.add(e["test"])


def test_exclusions_become_deselect_options():
    scope = {"required": ["test_a.py"], "needs_external": [
        {"test": "tests/test_a.py::test_x", "reason": "x"}, {"test": "tests/test_b.py::test_y", "reason": "y"}]}
    cmd = R.command(scope, ["test_a.py"], ["-n", "4"])
    assert cmd[cmd.index("--deselect") + 1] == "tests/test_a.py::test_x"
    assert "tests/test_b.py::test_y" not in cmd and "tests/test_b.py" not in cmd and "tests/test_a.py" in cmd


def test_parts_cover_every_file_once():
    parts = [R.part_of(FILES, f"{k}/4") for k in range(1, 5)]
    assert sorted(f for p in parts for f in p) == FILES
    with pytest.raises(ValueError):
        R.part_of(FILES, "5/4")
    # 워크플로가 모든 묶음을 돌리고, 한 묶음이 실패해도 나머지를 멈추지 않는다.
    strategy = WORKFLOW["jobs"]["weekly-full-tests"]["strategy"]
    assert strategy == {"fail-fast": False, "matrix": {"part": [1, 2, 3, 4]}}


def test_bad_scope_is_rejected(tmp_path):
    p = tmp_path / "s.yaml"
    for text in ("required: []\nneeds_external: []\n", "required: [a]\n", "[]\n"):
        p.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError):
            R.load_scope(p)
    with pytest.raises(ValueError):
        R.select("required", {"required": ["none*"]}, FILES)


def test_workflow_uses_the_runner():
    jobs = WORKFLOW["jobs"]
    assert "if" not in jobs["required-tests"], "모든 실행에서 돌아야 한다"
    assert "required-tests" in jobs["summary"]["needs"]
    assert "schedule" in jobs["weekly-full-tests"]["if"]
    for job, kind in (("required-tests", "required"), ("weekly-full-tests", "full")):
        assert any(f"run_ci_tests.py {kind}" in str(s.get("run")) for s in jobs[job]["steps"])
        assert not any(s.get("continue-on-error") for s in jobs[job]["steps"])
