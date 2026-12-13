# -*- coding: utf-8 -*-
"""CALCMATE-DEPLOY-FREEZE-GENERATION-JOB-STATE-FIX-01 — 배포 동결로 Build만 막힌 생성 Job의 상태.

생성·저장이 끝났는데 _site 쓰기만 동결로 차단되면 Job은 succeeded로 남고 result["build"]에
stage="freeze"로 기록된다(기존 Build 차단과 같은 계약). 생성·저장 실패는 계속 failed다.

- 저장소: tmp SQLite(slug UNIQUE)에 저장하는 save_app 대역 — 운영 DB/Registry에 닿지 않는다.
- _site: site_snapshot.PRODUCTION_SITE_DIR을 tmp로 바꾸고 실제 build_calculator()→
  write_site_snapshot()을 그대로 거친다. 동결 표식은 tmp에만 만든다.
"""
import sqlite3
import time

import pytest

import api.services.calculator_service as svc
from modules import deploy_freeze, site_snapshot

HTML = ('<html><body><input id="a">'
        '<button onclick="c()">계산</button>'
        '<script>function c(){}</script></body></html>')
FILES = {"index.html": HTML, "style.css": "a{}", "script.js": "var x=1;"}
SLUG = "freeze-job-test"


@pytest.fixture
def env(tmp_path, monkeypatch):
    import api.services.generation_job_store as job_store_module
    import modules.app_generator as AG
    import modules.review_center as RC
    job_store_module._store = None

    import requests

    def _no_http(*a, **k):
        raise AssertionError("외부 HTTP 호출 금지")
    for m in ("get", "post", "put", "patch", "delete", "request"):
        monkeypatch.setattr(requests, m, _no_http)

    prod_root = tmp_path / "prod"
    monkeypatch.setattr(site_snapshot, "PRODUCTION_SITE_DIR", (prod_root / "data" / "workspace" / "_site").resolve())

    db = sqlite3.connect(str(tmp_path / "calc.db"), check_same_thread=False)
    db.execute("create table calculators (slug text primary key, name text, formula text)")

    def _save_app(cfg, app, slug=None, **k):
        try:
            with db:
                db.execute("insert into calculators values (?, ?, ?)", (slug, app["name"], app["formula"]))
        except sqlite3.IntegrityError:
            return False, f"이미 등록된 계산기입니다(DB): {slug}"
        return True, "✅ 저장 완료"

    monkeypatch.setattr("modules.config_loader.load_config", lambda *a, **k: {})
    monkeypatch.setattr("modules.app_factory.generate_app",
                        lambda cfg, name, category="", desc="", tier=2, **k: {
                            "name": name, "formula": "a", "html": HTML,
                            "input_schema": {"a": "number"}, "output_schema": {"b": "number"},
                            "_formula_valid": True})
    monkeypatch.setattr("modules.app_factory.save_app", _save_app)

    # 실제 build_calculator()가 실제 write_site_snapshot()까지 가도록 앞단 게이트만 통과시킨다.
    class _Repo:
        def get_by_slug(self, slug):
            row = db.execute("select slug, name from calculators where slug=?", (slug,)).fetchone()
            return {"id": f"id-{row[0]}", "slug": row[0], "name": row[1]} if row else None

    builds = []
    real_build = svc.build_calculator

    def _counting_build(slug):
        builds.append(slug)
        return real_build(slug)

    monkeypatch.setattr(svc, "build_calculator", _counting_build)
    monkeypatch.setattr(svc, "_repo_and_cfg", lambda: (_Repo(), {"_root": str(prod_root)}))
    monkeypatch.setattr(svc, "_registry", lambda: {SLUG: {}})
    monkeypatch.setattr(svc, "read_site_snapshot", lambda cfg, calc: {})
    monkeypatch.setattr(AG, "generate_calculator", lambda calc, cfg: {**FILES, "_formula_valid": True, "_formula_msg": "OK"})
    monkeypatch.setattr(RC, "validate_html_js_completeness", lambda html: (True, "ok", []))
    monkeypatch.setattr(RC, "pre_build_qa", lambda calc, cfg, prev_files=None, files=None: [{"step": 1, "passed": True, "skipped": False}])

    yield {"db": db, "prod_site": site_snapshot.PRODUCTION_SITE_DIR, "builds": builds, "tmp": tmp_path}
    if job_store_module._store is not None:
        job_store_module._store.shutdown(wait=True)
        job_store_module._store = None
    db.close()


def _freeze(env, monkeypatch, on=True):
    marker = env["tmp"] / "DEPLOY_FREEZE"
    if on:
        marker.write_text("frozen\n", encoding="utf-8")
    else:
        monkeypatch.setattr(deploy_freeze, "DEFAULT_MARKER", marker)
        monkeypatch.delenv(deploy_freeze.MARKER_ENV, raising=False)
    monkeypatch.setenv(deploy_freeze.MARKER_ENV, str(marker))


def _run_job(slug=SLUG):
    job = svc.submit_calculator_generation(name="동결테스트", category="", description="", tier=2, slug=slug)
    from api.services.generation_job_store import get_job_store
    for _ in range(300):
        j = get_job_store().get(job["job_id"]).to_public_dict()
        if j["status"] in ("succeeded", "failed"):
            return j
        time.sleep(0.02)
    raise AssertionError("job did not finish")


def _rows(db):
    return db.execute("select slug, name, formula from calculators order by slug").fetchall()


def test_frozen_build_keeps_job_succeeded_with_freeze_stage(env, monkeypatch):
    _freeze(env, monkeypatch, on=True)
    job = _run_job()
    assert job["status"] == "succeeded", job
    b = job["result"]["build"]
    assert b == {"ok": False, "stage": "freeze", "message": deploy_freeze.FROZEN_MESSAGE, "snapshot_dir": None}
    assert "Build 미완료(freeze)" in job["result"]["message"]
    assert _rows(env["db"]) == [(SLUG, "동결테스트", "a")]
    assert not env["prod_site"].exists(), "동결 중 운영 _site에 아무것도 쓰면 안 된다"


def test_unfrozen_build_success_unchanged(env, monkeypatch):
    _freeze(env, monkeypatch, on=False)
    job = _run_job()
    assert job["status"] == "succeeded"
    assert job["result"]["build"]["ok"] is True and job["result"]["build"]["stage"] == "build"
    assert "Build 완료" in job["result"]["message"]
    assert (env["prod_site"] / SLUG / "index.html").is_file()


def test_save_failure_still_fails_without_build(env, monkeypatch):
    _freeze(env, monkeypatch, on=True)
    monkeypatch.setattr("modules.app_factory.save_app", lambda cfg, app, slug=None, **k: (False, "저장 실패"))
    job = _run_job()
    assert job["status"] == "failed" and "저장 실패" in job["error"]
    assert env["builds"] == [] and _rows(env["db"]) == []


def test_generation_failure_still_fails(env, monkeypatch):
    _freeze(env, monkeypatch, on=True)

    def _gen_fail(*a, **k):
        raise RuntimeError("AI 생성 실패")
    monkeypatch.setattr("modules.app_factory.generate_app", _gen_fail)
    job = _run_job()
    assert job["status"] == "failed" and "AI 생성 실패" in job["error"]
    assert env["builds"] == [] and _rows(env["db"]) == []


def test_retry_same_slug_still_blocked_as_duplicate_and_data_intact(env, monkeypatch):
    _freeze(env, monkeypatch, on=True)
    first = _run_job()
    assert first["status"] == "succeeded" and first["result"]["build"]["stage"] == "freeze"
    before = _rows(env["db"])

    second = _run_job()
    assert second["status"] == "failed" and "이미 등록된 계산기" in second["error"]
    assert _rows(env["db"]) == before == [(SLUG, "동결테스트", "a")]
    assert env["builds"] == [SLUG], "중복 저장 실패 뒤에는 Build를 다시 호출하지 않는다"
    assert not env["prod_site"].exists()


def test_other_build_exceptions_are_not_swallowed(env, monkeypatch):
    _freeze(env, monkeypatch, on=False)

    def _boom(slug):
        raise ValueError("unexpected")
    monkeypatch.setattr(svc, "build_calculator", _boom)
    job = _run_job()
    assert job["status"] == "failed" and "unexpected" in job["error"]
