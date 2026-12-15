# -*- coding: utf-8 -*-
"""tests/test_content_sync_blog_articles_migration.py
CALCMATE-CONTENT-SYNC-BLOG-ARTICLES-MIGRATION-IMPLEMENT-01

content_sync가 레거시(마스터_DB → salarymate.test) 대신
blog_articles → CalcMate production WordPress를 대상으로 동작하는지 검증한다.
실제 WP/DB/Sheets/Telegram 호출 없음 — requests/telegram은 monkeypatch, DB는 tmp_path SQLite.
"""
import copy
import hashlib
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import modules.content_sync as CS
from modules import publisher, telegram_ops

PROD_URL = "https://blog.genon.app"
LOCAL_URL = "http://salarymate.test"


def _cfg(tmp_path=None, with_production=True):
    cfg = {
        "WORDPRESS_URL": LOCAL_URL, "WORDPRESS_USERNAME": "local-user",
        "WORDPRESS_APP_PASSWORD": "local-pass",
        "CONTENT_SYNC": {"recent_days": 30},
        "DB_ADAPTER": "sqlite", "SQLITE_PATH": "t.db",
        "_root": str(tmp_path) if tmp_path else ".",
    }
    if with_production:
        cfg["wordpress"] = {"url": PROD_URL, "username": "prod-user", "app_password": "prod-pass"}
    return cfg


def _row(pid, slug, *, status="publish", published_at=None, permalink=None, **extra):
    # 기본 발행일은 실행일 기준 1일 전 — recent 모드(최근 30일) 대상에 항상 들도록 상대 날짜로 둔다
    # (고정값 2026-09-20은 30일이 지나면서 recent 범위를 벗어나 test_recent_mode가 실패했음).
    if published_at is None:
        published_at = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%S")
    r = {"article_id": f"blog_{pid or slug}", "slug": slug, "title": f"제목 {slug}",
         "content": f"<p>본문 {slug}</p>", "wp_post_id": str(pid) if pid else "",
         "status": status, "wp_status": "publish",
         "wp_permalink": permalink if permalink is not None else f"{PROD_URL}/{slug}/",
         "published_at": published_at, "canonical_url": f"https://calcmate.kr/blog/{slug}/"}
    r.update(extra)
    return r


class ReadOnlyRepo:
    """blog_articles Repository 대역 — 쓰기 메서드가 호출되면 즉시 실패."""
    def __init__(self, rows):
        self.rows = rows
    def list_all(self):
        return [dict(r) for r in self.rows]
    def insert(self, *a, **k):
        raise AssertionError("content_sync는 blog_articles에 INSERT하면 안 된다")
    def update_sync_metadata(self, *a, **k):
        raise AssertionError("content_sync는 blog_articles를 UPDATE하면 안 된다")
    def update_content_fields(self, *a, **k):
        raise AssertionError("content_sync는 blog_articles 본문을 UPDATE하면 안 된다")


class FakeAdapter(CS.OutputAdapter):
    name = "fake-wp"
    def __init__(self, posts: dict, listing=None, errors=None):
        self.posts = posts                  # post_id -> {"status","link"}
        self.listing = listing if listing is not None else [
            {"post_id": pid, "status": p["status"], "link": p["link"]}
            for pid, p in posts.items() if p["status"] == "publish"]
        self.errors = errors or {}
        self.fetched = []
    def is_ready(self):
        return True
    def fetch_one(self, post_id):
        self.fetched.append(post_id)
        if post_id in self.errors:
            return {"exists": None, "status": "", "link": "", "error": self.errors[post_id]}
        p = self.posts.get(post_id)
        if p is None:
            return {"exists": False, "status": "", "link": "", "error": "not_found"}
        return {"exists": True, "status": p["status"], "link": p["link"], "error": ""}
    def fetch_all(self, since=None):
        return list(self.listing)


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(CS, "_schedule_dir", lambda cfg: tmp_path)
    sent = []
    monkeypatch.setattr(telegram_ops, "notify", lambda cfg, msg: sent.append(msg))
    monkeypatch.setattr(telegram_ops, "notify_level", lambda *a, **k: sent.append(a))
    return sent


# ── 1·2. endpoint: production 사용, salarymate.test 사용 0 ─────────────────

def test_get_adapter_uses_production_wordpress_set():
    ad = CS.get_adapter(_cfg())
    assert ad._cfg["WORDPRESS_URL"] == PROD_URL
    assert ad._cfg["WORDPRESS_USERNAME"] == "prod-user"
    assert ad._cfg["WORDPRESS_APP_PASSWORD"] == "prod-pass"
    assert ad.is_ready()


def test_get_adapter_does_not_mutate_caller_cfg():
    cfg = _cfg()
    CS.get_adapter(cfg)
    assert cfg["WORDPRESS_URL"] == LOCAL_URL


def test_missing_production_set_fails_closed_without_local_fallback():
    ad = CS.get_adapter(_cfg(with_production=False))
    assert "WORDPRESS_URL" not in ad._cfg
    assert ad.is_ready() is False
    summary = CS.run_sync_once(_cfg(with_production=False), mode="full", repo=ReadOnlyRepo([]))
    assert summary["ok"] is False and summary["reason"] == "adapter_not_ready"


def test_real_wordpress_adapter_requests_hit_production_only(monkeypatch):
    urls = []

    class Resp:
        def __init__(self, code, payload, headers=None):
            self.status_code, self._p, self.headers = code, payload, headers or {}
            self.text = ""
        def json(self):
            return self._p

    def fake_get(url, params=None, auth=None, timeout=None):
        urls.append(url)
        if url.endswith("/posts"):
            return Resp(200, [{"id": 502, "status": "publish", "link": f"{PROD_URL}/severance-pay/"}],
                        {"X-WP-TotalPages": "1"})
        return Resp(200, {"id": 502, "status": "publish", "title": {"raw": "t"},
                          "link": f"{PROD_URL}/severance-pay/", "modified": ""})

    monkeypatch.setattr(publisher.requests, "get", fake_get)
    monkeypatch.setattr(CS.requests, "get", fake_get)
    summary = CS.run_sync_once(_cfg(), mode="full", repo=ReadOnlyRepo([_row(502, "severance-pay")]))
    assert summary["ok"] and summary["matched_count"] == 1
    assert urls and all(u.startswith(PROD_URL + "/wp-json/wp/v2/posts") for u in urls)
    assert not any("salarymate" in u for u in urls)


# ── 3·4·5. blog_articles mapping / production wp_post_id 매칭 / publish 정상 ──

def test_publish_rows_match_by_wp_post_id_and_permalink():
    rows = [_row(502, "severance-pay"), _row(509, "%ec%9c%a1%ec%95%84")]
    posts = {"502": {"status": "publish", "link": f"{PROD_URL}/severance-pay/"},
             # WP는 디코딩된 한글 링크, DB는 퍼센트 인코딩 — 정규화 후 동일해야 한다
             "509": {"status": "publish", "link": f"{PROD_URL}/육아/"}}
    s = CS.run_sync_once(_cfg(), mode="full", adapter=FakeAdapter(posts), repo=ReadOnlyRepo(rows))
    assert s["matched_count"] == 2 and s["checked"] == 2
    assert all(not ids for ids in s["candidates"].values())
    assert s["anomaly_count"] == 0


def test_recent_mode_filters_by_published_at():
    rows = [_row(502, "old", published_at="2025-01-01T00:00:00"), _row(585, "new")]
    posts = {"502": {"status": "publish", "link": f"{PROD_URL}/old/"},
             "585": {"status": "publish", "link": f"{PROD_URL}/new/"}}
    ad = FakeAdapter(posts)
    s = CS.run_sync_once(_cfg(), mode="recent", adapter=ad, repo=ReadOnlyRepo(rows))
    assert ad.fetched == ["585"] and s["candidate_count"] == 1


# ── 6. draft/pending/private/future 오판 없음 ──────────────────────────────

@pytest.mark.parametrize("wp_status", ["draft", "pending", "private", "future"])
def test_non_publish_wp_status_is_not_deleted_or_orphan(wp_status, _isolate):
    rows = [_row(585, "bmi-calculator")]
    posts = {"585": {"status": wp_status, "link": f"{PROD_URL}/?p=585"},
             # WP에만 있는 draft는 ORPHAN_WP가 아니다(목록은 publish만)
             "604": {"status": "draft", "link": f"{PROD_URL}/?p=604"}}
    s = CS.run_sync_once(_cfg(), mode="full", adapter=FakeAdapter(posts), repo=ReadOnlyRepo(rows))
    assert s["candidates"]["WP_NOT_PUBLISHED"] == ["585"]
    assert s["candidates"]["WP_DELETED"] == [] and s["candidates"]["ORPHAN_WP"] == []
    assert _isolate == []  # 알림 대상 아님


# ── 7·8·9. WP_DELETED / ORPHAN_WP / URL_CHANGED ─────────────────────────────

def test_wp_deleted_orphan_and_url_changed(_isolate):
    rows = [_row(502, "a"), _row(504, "b"), _row(505, "c")]
    posts = {"502": {"status": "publish", "link": f"{PROD_URL}/a/"},
             "505": {"status": "publish", "link": f"{PROD_URL}/c-renamed/"},
             "700": {"status": "publish", "link": f"{PROD_URL}/new-post/"}}
    s = CS.run_sync_once(_cfg(), mode="full", adapter=FakeAdapter(posts), repo=ReadOnlyRepo(rows))
    assert s["candidates"]["WP_DELETED"] == ["504"]
    assert s["candidates"]["URL_CHANGED"] == ["505"]
    assert s["candidates"]["ORPHAN_WP"] == ["700"]
    assert s["matched_count"] == 1
    assert len(_isolate) == 1 and "WP_DELETED" in _isolate[0] and "ORPHAN_WP" in _isolate[0]


def test_trash_and_orphan_db_row():
    rows = [_row(502, "a"), _row(None, "no-id")]
    posts = {"502": {"status": "trash", "link": f"{PROD_URL}/?p=502"}}
    s = CS.run_sync_once(_cfg(), mode="full", adapter=FakeAdapter(posts, listing=[]), repo=ReadOnlyRepo(rows))
    assert s["candidates"]["WP_TRASH"] == ["502"]
    assert s["candidates"]["ORPHAN_SHEET"] == ["blog_no-id"]


def test_transient_error_is_skipped_not_deleted():
    rows = [_row(502, "a")]
    ad = FakeAdapter({}, listing=[], errors={"502": "HTTP 500"})
    s = CS.run_sync_once(_cfg(), mode="full", adapter=ad, repo=ReadOnlyRepo(rows))
    assert s["skipped"] == 1 and s["candidates"]["WP_DELETED"] == []
    assert s["errors"] == [{"post_id": "502", "error": "HTTP 500"}]


# ── 10. Telegram: 변화가 있을 때만, 같은 상태 반복 시 재알림 없음 ──────────────

def test_state_dedup_suppresses_repeat_alerts(_isolate, tmp_path):
    rows = [_row(504, "b")]
    ad = FakeAdapter({}, listing=[])
    CS.run_sync_once(_cfg(tmp_path), mode="full", adapter=ad, repo=ReadOnlyRepo(rows))
    CS.run_sync_once(_cfg(tmp_path), mode="full", adapter=ad, repo=ReadOnlyRepo(rows))
    assert len(_isolate) == 1
    state = json.loads((tmp_path / "content_sync_state.json").read_text(encoding="utf-8"))
    assert state["504"]["sync_flag"] == "WP_DELETED"


# ── dry-run: state/이력/텔레그램 쓰기 0 ─────────────────────────────────────

def test_dry_run_writes_nothing(_isolate, tmp_path):
    rows = [_row(502, "a"), _row(504, "b")]
    posts = {"502": {"status": "publish", "link": f"{PROD_URL}/a/"},
             "700": {"status": "publish", "link": f"{PROD_URL}/x/"}}
    s = CS.run_sync_once(_cfg(tmp_path), mode="full", adapter=FakeAdapter(posts),
                         repo=ReadOnlyRepo(rows), dry_run=True)
    assert s["dry_run"] is True
    assert s["candidate_count"] == 2 and s["matched_count"] == 1
    assert s["candidates"]["WP_DELETED"] == ["504"] and s["candidates"]["ORPHAN_WP"] == ["700"]
    assert _isolate == []
    assert list(tmp_path.iterdir()) == []   # state/sync_history 파일 생성 없음


# ── 11·12·13. Sheets write 0 / blog_articles 불변 / Golden10 불변 ──────────────

def test_real_blog_articles_sqlite_unchanged_and_no_sheets_write(tmp_path, monkeypatch):
    from adapters.db.sqlite_adapter import SQLiteAdapter
    from adapters.db import sheets_adapter
    for m in ("insert", "update", "delete"):
        monkeypatch.setattr(sheets_adapter.SheetsAdapter, m,
                            lambda *a, **k: (_ for _ in ()).throw(AssertionError("Sheets write")))
    cfg = _cfg(tmp_path)
    db = SQLiteAdapter(cfg)
    golden = _row(502, "severance-pay", published_at="2026-08-01T00:00:00")
    golden_before = copy.deepcopy(golden)
    db.insert("blog_articles", golden)
    db.insert("blog_articles", _row(585, "bmi-calculator"))
    db_file = tmp_path / "t.db"
    before = hashlib.sha256(db_file.read_bytes()).hexdigest()
    posts = {"502": {"status": "publish", "link": f"{PROD_URL}/severance-pay/"}}   # 585는 404
    s = CS.run_sync_once(cfg, mode="full", adapter=FakeAdapter(posts))       # 실제 Repository 경로
    assert s["candidates"]["WP_DELETED"] == ["585"]
    assert hashlib.sha256(db_file.read_bytes()).hexdigest() == before
    stored = [r for r in db.get_all("blog_articles") if r["wp_post_id"] == "502"][0]
    assert {k: stored[k] for k in golden_before} == {k: str(v) for k, v in golden_before.items()}


def test_run_sync_once_never_uses_legacy_articles_source(monkeypatch):
    import adapters.db.factory as F
    monkeypatch.setattr(F, "get_db_adapter", lambda cfg: (_ for _ in ()).throw(
        AssertionError("레거시 articles/마스터_DB 경로 호출")))
    s = CS.run_sync_once(_cfg(), mode="full", adapter=FakeAdapter({}, listing=[]), repo=ReadOnlyRepo([]))
    assert s["ok"] is True
