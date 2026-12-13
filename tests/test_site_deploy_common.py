# -*- coding: utf-8 -*-
"""tests/test_site_deploy_common.py

modules/site_deploy_common.py 검증. 정적 블로그 배포(modules/wp_blog_deploy.py) 폐기
(CALCMATE-STATIC-BLOG-RETIREMENT-IMPLEMENT-01) 때 tests/test_wp_blog_deploy.py에서
공통 기능(검증 함수·lock) 테스트만 옮겨 왔다. 배포 오케스트레이션·loop·CLI 테스트는
기능과 함께 제거했다. 파일 I/O는 tmp_path 안에서만 한다.
"""
import importlib.util
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from modules.site_deploy_common import (  # noqa: E402
    validate_index_html,
    validate_sitemap_xml,
    _acquire_lock,
    _release_lock,
    _lock_path,
)

_ROOT = Path(__file__).resolve().parent.parent

# golden10_slugs를 인자로 직접 넘기므로 실제 GOLDEN_10과 무관하게 축소해서 쓴다.
GOLDEN10_SLUGS = {"severance-pay", "weekly-holiday-allowance"}

BASE_INDEX = (
    '<section class="cm-section" id="calculators">GRID</section>'
    '<!-- 서비스 소개 -->'
    '<a href="https://calcmate.kr/blog/severance-pay/">A</a>'
    '<a href="https://calcmate.kr/blog/weekly-holiday-allowance/">B</a>'
)
BASE_SITEMAP = (
    '<urlset>'
    '<url><loc>https://calcmate.kr/blog/severance-pay/</loc></url>'
    '<url><loc>https://calcmate.kr/blog/weekly-holiday-allowance/</loc></url>'
    '</urlset>'
)


# ── 검증 함수(기존 계약 그대로) ──────────────────────────────────────────
def test_validate_index_html_rejects_grid_change():
    changed = BASE_INDEX.replace(">GRID<", ">CHANGED<")
    ok, reason = validate_index_html(BASE_INDEX, changed, GOLDEN10_SLUGS)
    assert ok is False
    assert reason == "calculator_grid_changed"


def test_validate_index_html_rejects_missing_golden10():
    truncated = '<section class="cm-section" id="calculators">GRID</section><!-- 서비스 소개 -->'
    ok, reason = validate_index_html(BASE_INDEX, truncated, GOLDEN10_SLUGS)
    assert ok is False
    assert "golden10_missing" in reason


def test_validate_index_html_rejects_shrink_and_empty():
    assert validate_index_html(BASE_INDEX, "", GOLDEN10_SLUGS) == (False, "empty_new_index")
    shrunk = BASE_INDEX.replace(">A<", "><")
    ok, reason = validate_index_html(BASE_INDEX, shrunk, GOLDEN10_SLUGS)
    assert ok is False and reason == "index_shrunk"


def test_validate_index_html_accepts_added_card():
    added = BASE_INDEX + '<a href="https://calcmate.kr/blog/new-post/">N</a>'
    assert validate_index_html(BASE_INDEX, added, GOLDEN10_SLUGS) == (True, None)


def test_validate_sitemap_xml_rejects_removed_url():
    truncated = '<urlset><url><loc>https://calcmate.kr/blog/severance-pay/</loc></url></urlset>'
    ok, reason = validate_sitemap_xml(BASE_SITEMAP, truncated, GOLDEN10_SLUGS)
    assert ok is False
    assert "urls_removed" in reason


def test_validate_sitemap_xml_rejects_duplicate():
    dup = BASE_SITEMAP.replace(
        "</urlset>",
        '<url><loc>https://calcmate.kr/blog/severance-pay/</loc></url></urlset>')
    ok, reason = validate_sitemap_xml(BASE_SITEMAP, dup, GOLDEN10_SLUGS)
    assert ok is False
    assert reason == "duplicate_urls"


def test_validate_sitemap_xml_accepts_valid_addition():
    added = BASE_SITEMAP.replace(
        "</urlset>",
        '<url><loc>https://calcmate.kr/blog/bmi-calculator/</loc></url></urlset>')
    ok, reason = validate_sitemap_xml(BASE_SITEMAP, added, GOLDEN10_SLUGS)
    assert ok is True
    assert reason is None


def test_validate_sitemap_xml_rejects_empty_and_missing_golden10():
    assert validate_sitemap_xml(BASE_SITEMAP, "", GOLDEN10_SLUGS) == (False, "empty_new_sitemap")
    ok, reason = validate_sitemap_xml("", '<urlset><url><loc>https://calcmate.kr/x/</loc></url></urlset>',
                                      GOLDEN10_SLUGS)
    assert ok is False and reason.startswith("golden10_url_missing:")


# ── lock(파일명·상호 배제 의미 유지) ─────────────────────────────────────
def test_lock_filename_and_location_unchanged(tmp_path):
    cfg = {"_root": str(tmp_path)}
    assert _lock_path(cfg) == tmp_path / "data" / "schedule" / "wp_blog_deploy.lock"


def test_lock_mutual_exclusion_and_release(tmp_path):
    cfg = {"_root": str(tmp_path)}
    assert _acquire_lock(cfg) is True
    try:
        assert _lock_path(cfg).exists()
        assert _acquire_lock(cfg) is False          # 보유 중이면 두 번째 획득 실패
    finally:
        _release_lock(cfg)
    assert not _lock_path(cfg).exists()
    assert _acquire_lock(cfg) is True              # 해제 후 재획득 가능
    _release_lock(cfg)
    _release_lock(cfg)                             # 이미 없는 lock 해제도 예외 없음


def test_stale_lock_is_reclaimed(tmp_path):
    cfg = {"_root": str(tmp_path)}
    p = _lock_path(cfg)
    p.write_text("old", encoding="utf-8")
    old = time.time() - 1801
    os.utime(p, (old, old))
    assert _acquire_lock(cfg) is True
    assert p.read_text(encoding="utf-8") != "old"
    _release_lock(cfg)


# ── 호출부 연결·폐기 확인 ────────────────────────────────────────────────
def test_services_use_common_module():
    import modules.site_deploy_common as C
    for rel in ("api/services/site_pages_service.py", "api/services/site_rebuild_service.py"):
        src = (_ROOT / rel).read_text(encoding="utf-8")
        assert "from modules import site_deploy_common as WBD" in src, rel
        assert "wp_blog_deploy import" not in src and "import wp_blog_deploy" not in src, rel
    assert callable(C._acquire_lock) and callable(C._release_lock)


def test_static_blog_deploy_entrypoints_removed():
    assert importlib.util.find_spec("modules.wp_blog_deploy") is None
    assert not (_ROOT / "run_wp_blog_deploy_live.bat").exists()
