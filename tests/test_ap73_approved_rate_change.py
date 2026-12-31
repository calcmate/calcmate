# -*- coding: utf-8 -*-
"""AP-7.3: 품질 검사 8단계는 승인 목록과 정확히 같은 요율 변경만 통과시킨다."""
import json
import re

import pytest

import modules.rate_change_approvals as RA
import modules.review_center as RC
from modules.app_generator import generate_calculator
from modules.engine_parity import _ROOT
from modules.registry_loader import invalidate

SLUG = "unemployment-benefit"
ROW = {"slug": SLUG, "constant": "DAILY_MIN", "old": "66048", "new": "68480",
       "effective_from": "2027-01-01", "basis": "시험용 근거"}
CHANGE = {"DAILY_MIN": ("66048", "68480")}


def write(path, *rows):
    body = "".join("\n  - " + "\n    ".join(f'{k}: "{v}"' for k, v in r.items()) for r in rows)
    path.write_text("changes:" + (body or " []") + "\n", encoding="utf-8")
    return path


def test_exact_change_passes(tmp_path):
    p = write(tmp_path / "a.yaml", ROW)
    assert RA.approved_basis(SLUG, CHANGE, p, "2027-01-01") == "시험용 근거"


@pytest.mark.parametrize("slug, changed, as_of", [
    (SLUG, CHANGE, "2026-12-31"),                                                   # 적용 전
    ("freelancer-tax-3p3", CHANGE, "2027-01-01"),                                   # 다른 계산기
    (SLUG, {"DAILY_MIN": ("66048", "68481")}, "2027-01-01"),                        # 새 값이 다름
    (SLUG, {"DAILY_MIN": ("66047", "68480")}, "2027-01-01"),                        # 이전 값이 다름
    (SLUG, {"DAILY_MIN": ("68480", "66048")}, "2027-01-01"),                        # 반대 방향
    (SLUG, {"DAILY_MAX": ("66048", "68480")}, "2027-01-01"),                        # 다른 상수
    (SLUG, {**CHANGE, "DAILY_MAX": ("68100", "70000")}, "2027-01-01"),              # 승인 밖의 변경이 섞임
    (SLUG, {"DAILY_MIN": ("66048", None)}, "2027-01-01"),                           # 상수가 사라짐
    (SLUG, {}, "2027-01-01"),
])
def test_anything_else_is_blocked(tmp_path, slug, changed, as_of):
    assert RA.approved_basis(slug, changed, write(tmp_path / "a.yaml", ROW), as_of) is None


@pytest.mark.parametrize("text", [
    None, "", "changes: 1", "[", "changes:\n  - slug: x\n",
    'changes:\n  - {slug: "%s", constant: DAILY_MIN, old: 66048, new: 68480, effective_from: "2027-01-01", basis: b}' % SLUG,
    'changes:\n  - {slug: "%s", constant: DAILY_MIN, old: "66048", new: "68480", effective_from: "2027-01-01", basis: ""}' % SLUG,
])
def test_missing_or_broken_file_approves_nothing(tmp_path, text):
    p = tmp_path / "a.yaml"
    if text is not None:
        p.write_text(text, encoding="utf-8")
    assert RA.approved_basis(SLUG, CHANGE, p, "2027-01-01") is None


def test_repo_list_is_valid():
    RA.load_approvals()


CAP_ROW = {**ROW, "constant": "DAILY_MAX", "old": "68100", "new": "70568.64"}


@pytest.mark.parametrize("rows, passed", [
    ([ROW, CAP_ROW], True), ([ROW], False), ([CAP_ROW], False), ([], False), ([{**ROW, "new": "68481"}, CAP_ROW], False)])
def test_step8_uses_the_list(monkeypatch, tmp_path, rows, passed):
    """실제 품질 검사에서 2026년 스크립트를 2027년 스크립트로 바꿀 때의 8단계 결과."""
    data = json.loads((_ROOT / "config" / "ci_dryrun_calculators.json").read_text(encoding="utf-8"))
    calc = next(c for c in (data if isinstance(data, list) else data["calculators"]) if c["slug"] == SLUG)
    files = []
    for as_of in ("2026-12-31", "2027-01-01"):
        monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
        invalidate()
        files.append(generate_calculator(calc, {}))
    monkeypatch.setattr(RA, "PATH", write(tmp_path / "a.yaml", *rows))
    steps = {r["step"]: r for r in RC.pre_build_qa(calc, {}, prev_files=files[0], files=files[1])}
    assert steps[8]["passed"] is passed and steps[8]["skipped"] is False
    assert re.search(r"DAILY_MIN: 66048 → 68480", steps[8]["detail"])
