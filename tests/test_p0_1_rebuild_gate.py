# -*- coding: utf-8 -*-
"""P0-1(2026-12-14): 전체 재빌드(scripts/_rebuild_site.py)의 계산기별 Build QA 게이트.

- 차단된 계산기는 _site 디렉터리를 덮어쓰지 않고(직전 스냅샷 유지) published_url 도 기록하지 않는다.
- 게이트 예외는 [ERROR] 로 기록하고 쓰지 않는다(fail-closed).
- 실제 생성기 경로(ag 미주입)는 기본 게이트를 쓴다.
- FastAPI 요약은 [BLOCKED] 줄을 오류가 아닌 gate_blocked 로 센다.
운영 DB·운영 _site 미접근(가짜 repo/생성기, tmp_path).
"""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("_rebuild_site_p01", ROOT / "scripts" / "_rebuild_site.py")
RS = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RS)


class _Repo:
    def __init__(self, calcs):
        self.calcs = calcs
        self.updates = []

    def get_all(self):
        return [dict(c) for c in self.calcs]

    def update(self, cid, data):
        self.updates.append((cid, data))


class _AG:
    @staticmethod
    def generate_calculator(c, cfg):
        return {"index.html": f"<html>new {c['slug']}</html>", "style.css": "body{}", "script.js": "//new"}


class _SG:
    @staticmethod
    def generate_all(cfg):
        return {}


CALCS = [{"id": "1", "slug": "p01-good"}, {"id": "2", "slug": "p01-bad"}]
CFG = {"SITE_URL": "https://example.test"}


def _gate_blocking(bad_slug):
    def gate(c, cfg, files, slug_dir):
        return (c["slug"] != bad_slug, [] if c["slug"] != bad_slug else [10])
    return gate


def test_blocked_calculator_keeps_previous_snapshot(tmp_path):
    site = tmp_path / "_site"
    (site / "p01-bad").mkdir(parents=True)
    (site / "p01-bad" / "index.html").write_text("<html>old</html>", encoding="utf-8")
    repo = _Repo(CALCS)
    res = RS.main(cfg=CFG, repo=repo, site_dir=site, ag=_AG, sg=_SG, gate=_gate_blocking("p01-bad"))
    assert (site / "p01-bad" / "index.html").read_text(encoding="utf-8") == "<html>old</html>"
    assert not (site / "p01-bad" / "script.js").exists()
    assert (site / "p01-good" / "index.html").read_text(encoding="utf-8") == "<html>new p01-good</html>"
    assert res["gate_blocked"] == [{"slug": "p01-bad", "steps": [10]}]
    assert res["errors"] == []
    assert [cid for cid, _ in repo.updates] == ["1"]          # 차단 계산기는 published_url 미기록


def test_blocked_calculator_without_snapshot_is_not_created(tmp_path):
    site = tmp_path / "_site"
    repo = _Repo(CALCS)
    RS.main(cfg=CFG, repo=repo, site_dir=site, ag=_AG, sg=_SG, gate=_gate_blocking("p01-bad"))
    assert not (site / "p01-bad").exists()


def test_gate_exception_is_error_and_not_written(tmp_path):
    def boom(c, cfg, files, slug_dir):
        raise RuntimeError("qa crashed")
    site = tmp_path / "_site"
    repo = _Repo(CALCS)
    res = RS.main(cfg=CFG, repo=repo, site_dir=site, ag=_AG, sg=_SG, gate=boom)
    assert not (site / "p01-good").exists() and not (site / "p01-bad").exists()
    assert len(res["errors"]) == 2 and repo.updates == []


def test_gate_receives_generated_files_and_target_dir(tmp_path):
    seen = []

    def gate(c, cfg, files, slug_dir):
        seen.append((c["slug"], files["script.js"], slug_dir))
        return True, []
    site = tmp_path / "_site"
    RS.main(cfg=CFG, repo=_Repo(CALCS[:1]), site_dir=site, ag=_AG, sg=_SG, gate=gate)
    assert seen == [("p01-good", "//new", site / "p01-good")]


def test_real_generator_path_uses_default_gate(tmp_path, monkeypatch):
    """ag 미주입(실제 생성기) 경로는 gate 를 주지 않아도 _default_gate 가 적용된다."""
    import modules.app_generator as AG
    calls = []
    monkeypatch.setattr(AG, "generate_calculator", _AG.generate_calculator)
    monkeypatch.setattr(RS, "_default_gate", lambda c, cfg, files, d: calls.append(c["slug"]) or (False, [6]))
    site = tmp_path / "_site"
    res = RS.main(cfg=CFG, repo=_Repo(CALCS[:1]), site_dir=site, sg=_SG)
    assert calls == ["p01-good"] and res["gate_blocked"] == [{"slug": "p01-good", "steps": [6]}]
    assert not (site / "p01-good").exists()


# ── _default_gate: 단일 Build 와 같은 pre_build_qa + evaluate_build_qa_gate ──

def _qa_all_pass(skip8_reason=None):
    steps = [{"step": n, "passed": True, "skipped": False} for n in range(1, 11) if n != 8]
    if skip8_reason:
        steps.append({"step": 8, "passed": False, "skipped": True, "skip_reason": skip8_reason})
    else:
        steps.append({"step": 8, "passed": True, "skipped": False})
    return steps


def test_default_gate_first_build_snapshot_skip_is_non_blocking(tmp_path, monkeypatch):
    import modules.review_center as RC
    got = {}

    def fake_qa(c, cfg, prev_files=None, files=None):
        got["prev"], got["files"] = prev_files, files
        return _qa_all_pass("no_prior_snapshot")
    monkeypatch.setattr(RC, "pre_build_qa", fake_qa)
    files = {"index.html": "x", "style.css": "y", "script.js": "z"}
    ok, bad = RS._default_gate({"slug": "s"}, {}, files, tmp_path / "absent")
    assert (ok, bad) == (True, []) and got["prev"] == {} and got["files"] is files


def test_default_gate_snapshot_skip_blocks_when_dir_exists(tmp_path, monkeypatch):
    import modules.review_center as RC
    monkeypatch.setattr(RC, "pre_build_qa", lambda *a, **k: _qa_all_pass("no_prior_snapshot"))
    d = tmp_path / "s"
    d.mkdir()
    ok, bad = RS._default_gate({"slug": "s"}, {}, {}, d)
    assert ok is False and bad == [8]


def test_default_gate_reads_previous_snapshot(tmp_path, monkeypatch):
    import modules.review_center as RC
    got = {}
    monkeypatch.setattr(RC, "pre_build_qa",
                        lambda c, cfg, prev_files=None, files=None: got.update(prev=prev_files) or _qa_all_pass())
    d = tmp_path / "s"
    d.mkdir()
    (d / "index.html").write_text("old-i", encoding="utf-8")
    (d / "script.js").write_text("old-j", encoding="utf-8")
    assert RS._default_gate({"slug": "s"}, {}, {}, d) == (True, [])
    assert got["prev"] == {"index.html": "old-i", "script.js": "old-j"}


@pytest.mark.parametrize("qa", [[], None, [{"step": 6, "passed": False, "skipped": True}]])
def test_default_gate_fail_closed(tmp_path, monkeypatch, qa):
    import modules.review_center as RC
    monkeypatch.setattr(RC, "pre_build_qa", lambda *a, **k: qa)
    assert RS._default_gate({"slug": "s"}, {}, {}, tmp_path / "absent")[0] is False


# ── FastAPI 요약 ─────────────────────────────────────────────────────────────

def test_service_summary_counts_blocked_separately():
    from api.services.site_rebuild_service import _summarize_output
    out = ("  [OK] a\n  [BLOCKED] b — Build QA 게이트 차단(step [10]), 직전 스냅샷 유지\n"
           "  [ERROR] c: boom\n  [SKIP] d — HOLD\n")
    s = _summarize_output(out)
    assert (s["ok_count"], s["error_count"], s["skip_count"], s["gate_blocked_count"]) == (1, 1, 1, 1)
    assert s["gate_blocked"] == ["b"] and s["errors"] == ["c"]
