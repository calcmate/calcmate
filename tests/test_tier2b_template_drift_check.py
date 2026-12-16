# -*- coding: utf-8 -*-
"""Tier2-B DB 템플릿 드리프트 검사(읽기 전용) 테스트."""
import importlib.util
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from modules.app_factory import MILITARY_DISCHARGE_SLUG, build_military_discharge_html


def _load_mod():
    spec = importlib.util.spec_from_file_location(
        "_check_tier2b_template_drift",
        ROOT / "scripts" / "_check_tier2b_template_drift.py",
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cfg(tmp_path):
    return {"_root": str(tmp_path), "SQLITE_PATH": "data/blog_auto.db"}


def _make_db(tmp_path, html):
    db = tmp_path / "data" / "blog_auto.db"
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE calculators (id TEXT, slug TEXT, template_id TEXT)")
    conn.execute("CREATE TABLE app_templates (template_id TEXT, html_template TEXT)")
    conn.execute("INSERT INTO calculators VALUES ('calc_1', ?, 'tpl_1')",
                 (MILITARY_DISCHARGE_SLUG,))
    conn.execute("INSERT INTO app_templates VALUES ('tpl_1', ?)", (html,))
    conn.commit()
    conn.close()
    return db


def test_check_in_sync_is_read_only(tmp_path):
    mod = _load_mod()
    expected = build_military_discharge_html()
    db = _make_db(tmp_path, expected)
    before = db.read_bytes()
    res = mod.check(cfg=_cfg(tmp_path))
    assert res["status"] == "IN_SYNC" and res["ok"] is True
    assert db.read_bytes() == before
    assert sorted(p.name for p in db.parent.iterdir()) == ["blog_auto.db"]


def test_check_uses_read_only_sqlite_uri(tmp_path, monkeypatch):
    mod = _load_mod()
    db = _make_db(tmp_path, build_military_discharge_html())
    before = db.read_bytes()
    seen = {}
    real_connect = sqlite3.connect

    def spy(database, *args, **kwargs):
        seen["database"] = database
        seen["uri"] = kwargs.get("uri")
        return real_connect(database, *args, **kwargs)

    monkeypatch.setattr(mod.sqlite3, "connect", spy)
    res = mod.check(cfg=_cfg(tmp_path))
    assert res["status"] == "IN_SYNC"
    assert seen["uri"] is True
    assert "mode=ro" in seen["database"]
    assert db.read_bytes() == before


def test_check_detects_drift_without_writing(tmp_path):
    mod = _load_mod()
    db = _make_db(tmp_path, "<html>stale</html>")
    before = db.read_bytes()
    res = mod.check(cfg=_cfg(tmp_path))
    assert res["status"] == "DRIFT" and res["ok"] is False
    assert db.read_bytes() == before


def test_check_crlf_template_is_drift(tmp_path):
    mod = _load_mod()
    expected = build_military_discharge_html()
    _make_db(tmp_path, expected.replace("\n", "\r\n"))
    res = mod.check(cfg=_cfg(tmp_path))
    assert res["status"] == "DRIFT"


def test_check_missing_db_does_not_create_file(tmp_path):
    mod = _load_mod()
    res = mod.check(cfg=_cfg(tmp_path))
    assert res["status"] == "ERROR"
    assert not (tmp_path / "data").exists()


def test_cli_exit_codes(tmp_path, capsys):
    mod = _load_mod()
    db = _make_db(tmp_path, build_military_discharge_html())
    assert mod.main(["--sqlite-path", str(db), "--slug", MILITARY_DISCHARGE_SLUG]) == 0
    assert "[IN_SYNC]" in capsys.readouterr().out

    drift_dir = tmp_path / "drift"
    db2 = _make_db(drift_dir, "<html>stale</html>")
    assert mod.main(["--sqlite-path", str(db2), "--slug", MILITARY_DISCHARGE_SLUG]) == 1
    assert "[DRIFT]" in capsys.readouterr().out
