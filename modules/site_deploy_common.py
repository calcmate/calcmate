# -*- coding: utf-8 -*-
"""
modules/site_deploy_common.py — 사이트 작업 공통 lock·index/sitemap 검증

정적 블로그 배포(modules/wp_blog_deploy.py) 폐기(CALCMATE-STATIC-BLOG-RETIREMENT-IMPLEMENT-01)
때 그 모듈에서 다른 기능이 함께 쓰던 부분만 이 중립 모듈로 옮겼다. 동작은 바꾸지 않았다.

- lock: data/schedule/wp_blog_deploy.lock
  사이트 공통 페이지 배포(api/services/site_pages_service.py)와 전체 사이트 재빌드
  (api/services/site_rebuild_service.py)가 _site와 git 작업을 동시에 하지 않도록 잡는
  상호 배제 lock이다. 파일명은 기존 실행·잔존 lock과의 호환을 위해 그대로 유지한다.
- 검증: validate_index_html / validate_sitemap_xml
  계산기 그리드 불변, GOLDEN_10 링크·URL 유지, index 축소·sitemap URL 삭제·중복 금지.
"""
import re
import time
from datetime import datetime
from pathlib import Path

LOCK_FILENAME = "wp_blog_deploy.lock"


# ── lock ─────────────────────────────────────────────────────────────────
def _schedule_dir(cfg: dict) -> Path:
    root = Path(cfg.get("_root", "."))
    d = root / "data" / "schedule"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _lock_path(cfg: dict) -> Path:
    return _schedule_dir(cfg) / LOCK_FILENAME


def _acquire_lock(cfg: dict, stale_seconds: int = 1800) -> bool:
    p = _lock_path(cfg)
    if p.exists():
        try:
            if time.time() - p.stat().st_mtime > stale_seconds:
                p.unlink(missing_ok=True)
            else:
                return False
        except Exception:
            return False
    try:
        p.write_text(datetime.now().isoformat(), encoding="utf-8")
        return True
    except Exception:
        return False


def _release_lock(cfg: dict) -> None:
    _lock_path(cfg).unlink(missing_ok=True)


# ── 순수 검증 함수(파일 I/O 없음) ────────────────────────────────────────
def _extract_calc_grid(html: str) -> str | None:
    try:
        s = html.index('<section class="cm-section" id="calculators"')
        e = html.index("<!-- 서비스 소개 -->", s)
        return html[s:e]
    except ValueError:
        return None


def validate_index_html(old_html: str, new_html: str, golden10_slugs: set) -> tuple[bool, str | None]:
    """계산기 그리드 불변 + GOLDEN_10 링크 전부 유지 + 내용이 줄어들지 않았는지만 확인한다.
    (신규 카드 "추가"만 허용, 기존 내용 손실/치환은 전부 실패로 판정)"""
    if not new_html:
        return False, "empty_new_index"
    for slug in golden10_slugs:
        if f"/blog/{slug}/" not in new_html:
            return False, f"golden10_missing:{slug}"
    if old_html:
        old_grid = _extract_calc_grid(old_html)
        new_grid = _extract_calc_grid(new_html)
        if old_grid is not None and new_grid != old_grid:
            return False, "calculator_grid_changed"
        if len(new_html) < len(old_html):
            return False, "index_shrunk"
    return True, None


def validate_sitemap_xml(old_xml: str, new_xml: str, golden10_slugs: set) -> tuple[bool, str | None]:
    """중복 URL 없음 + 기존 URL이 하나도 사라지지 않음 + GOLDEN_10 URL 전부 유지."""
    if not new_xml:
        return False, "empty_new_sitemap"
    new_urls = re.findall(r"<loc>(.*?)</loc>", new_xml)
    if len(new_urls) != len(set(new_urls)):
        return False, "duplicate_urls"
    if old_xml:
        old_urls = set(re.findall(r"<loc>(.*?)</loc>", old_xml))
        missing = old_urls - set(new_urls)
        if missing:
            return False, f"urls_removed:{sorted(missing)}"
    for slug in golden10_slugs:
        if not any(u.endswith(f"/blog/{slug}/") for u in new_urls):
            return False, f"golden10_url_missing:{slug}"
    return True, None
