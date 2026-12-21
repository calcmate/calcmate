# -*- coding: utf-8 -*-
"""tests/test_revision_detector.py — revision_detector detect_revisions 동작 검증.

가짜 fetch와 임시 _root를 사용한다. 운영 docs/ 및 data/legal/에는 쓰지 않는다.
- baseline: 최초 조회 시 상태/스냅샷 기록
- 변경 없음: 동일 내용이면 unchanged
- 변경 감지: 내용 변경 시 changed + 영향 분석
- CHECK_REQUIRED: 조회 실패·빈 내용·교차 도메인 리다이렉트는 변경 없음으로 처리하지 않는다
"""
from pathlib import Path

import pytest

import modules.registry_loader as RL
import modules.revision_detector as RD

SOURCES = [
    {
        "id": "lm:test_act_1:source:NA:aaa111",
        "entity_id": "test_act_1",
        "url": "https://example.test/law1",
        "law_ref": "테스트법 제1조",
        "origin": "legal_master",
    },
    {
        "id": "master:calc-a:rate_schedule:2027-01-01:bbb222",
        "entity_id": "calc-a",
        "url": "https://example.test/rate-2027",
        "law_ref": "calc-a rate_schedule 2027-01-01",
        "origin": "master_yaml",
    },
    {
        "id": "master:calc-a:announced:key:ccc333",
        "entity_id": "calc-a",
        "url": "https://example.test/announced",
        "law_ref": "calc-a announced key",
        "origin": "master_yaml",
    },
]

CONTENTS = {
    "https://example.test/law1": "테스트법 제1조 요율 10%",
    "https://example.test/rate-2027": "2027 요율 10%",
    "https://example.test/announced": "발표 요율 10%",
}


@pytest.fixture
def detector_env(tmp_path, monkeypatch):
    monkeypatch.setattr(RD, "_collect_sources", lambda cfg: [dict(s) for s in SOURCES])
    monkeypatch.setattr(RL, "load_legal_master", lambda force=False: {})
    monkeypatch.setattr(RL, "calculator_name", lambda slug: f"{slug} 계산기")
    monkeypatch.setattr(RD, "_notify_change", lambda *a, **k: None)
    monkeypatch.setattr(RD, "_notify_summary", lambda *a, **k: None)
    return {"_root": str(tmp_path)}


def _fetch(contents):
    def _fake_fetch(url, etag=None):
        return {"status": "ok", "content": contents.get(url, ""), "etag": "etag-1"}
    return _fake_fetch


def test_baseline_records_state_and_snapshots(detector_env):
    cfg = detector_env
    rep = RD.detect_revisions(cfg, fetch=_fetch(CONTENTS))

    assert rep["checked"] == len(SOURCES)
    assert len(rep["baseline"]) == len(SOURCES)
    assert rep["unchanged"] == 0
    assert rep["changed"] == []
    assert rep["errors"] == []

    state = RD._load_state(cfg)
    for src in SOURCES:
        st = state[src["id"]]
        assert st["status"] == "VERIFIED"
        assert st["source_hash"].startswith("sha256:")
        assert st["last_changed"] is None
        assert st["snapshot_path"]
    snaps = list((Path(cfg["_root"]) / "data" / "legal" / "snapshots").glob("*.json"))
    assert len(snaps) == len(SOURCES)


def test_unchanged_when_content_is_same(detector_env):
    cfg = detector_env
    RD.detect_revisions(cfg, fetch=_fetch(CONTENTS))
    rep = RD.detect_revisions(cfg, fetch=_fetch(CONTENTS))

    assert rep["checked"] == len(SOURCES)
    assert rep["unchanged"] == len(SOURCES)
    assert rep["baseline"] == []
    assert rep["changed"] == []
    assert rep["errors"] == []

    state = RD._load_state(cfg)
    for src in SOURCES:
        assert state[src["id"]]["last_changed"] is None
    snaps = list((Path(cfg["_root"]) / "data" / "legal" / "snapshots").glob("*.json"))
    assert len(snaps) == len(SOURCES)


def test_change_detected_with_impact_for_rate_schedule_source(detector_env):
    cfg = detector_env
    RD.detect_revisions(cfg, fetch=_fetch(CONTENTS))

    changed_contents = dict(CONTENTS)
    changed_contents["https://example.test/rate-2027"] = "2027 요율 12%"
    rep = RD.detect_revisions(cfg, fetch=_fetch(changed_contents))

    assert rep["checked"] == len(SOURCES)
    assert rep["unchanged"] == len(SOURCES) - 1
    assert len(rep["changed"]) == 1
    item = rep["changed"][0]
    assert item["legal_id"] == "calc-a"
    assert item["change_type"] == ["rate_changed"]
    assert item["severity"] == "HIGH"
    assert item["affected"] == [{"slug": "calc-a", "name": "calc-a 계산기"}]
    assert rep["reeval_candidates"] == ["calc-a"]

    state = RD._load_state(cfg)
    changed_id = "master:calc-a:rate_schedule:2027-01-01:bbb222"
    st = state[changed_id]
    assert st["status"] == "CHANGE_DETECTED"
    assert st["last_changed"] is not None
    assert st["prev_hash"]
    assert len(st["snapshot_history"]) == 2


@pytest.mark.parametrize(
    "response, expected_error",
    [
        ({"status": "error", "error": "HTTP 500"}, "HTTP 500"),
        ({"status": "ok", "content": "   ", "etag": "etag-1"}, "empty content"),
        (
            {
                "status": "ok",
                "content": "요율 10%",
                "requested_url": "https://example.test/a",
                "final_url": "https://other.test/a",
                "status_code": 200,
                "cross_domain_redirect": True,
            },
            "cross-domain redirect",
        ),
    ],
)
def test_check_required_on_fetch_failures(detector_env, response, expected_error):
    cfg = detector_env
    rep = RD.detect_revisions(cfg, fetch=lambda url, etag=None: dict(response))

    assert rep["checked"] == len(SOURCES)
    assert rep["unchanged"] == 0
    assert rep["baseline"] == []
    assert rep["changed"] == []
    assert len(rep["errors"]) == len(SOURCES)
    assert any(expected_error in e["error"] for e in rep["errors"])

    state = RD._load_state(cfg)
    for src in SOURCES:
        st = state[src["id"]]
        assert st["status"] == "CHECK_REQUIRED"
        assert expected_error in (st.get("last_error") or "")
        assert "source_hash" not in st
