# -*- coding: utf-8 -*-
"""WP 기존 게시물 현황 조회"""
import sys, re
sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
import requests as req

WP_BASE = "http://127.0.0.1"
WP_HOST = "salarymate.test"
WP_USER = "geminia"
# 앱 비밀번호는 코드에 두지 않는다 — 첫 요청 시점에 config/secrets.yaml의 WORDPRESS_APP_PASSWORD를
# modules.config_loader.load_secrets()로 읽는다(값·길이 비출력).
from requests.auth import AuthBase, HTTPBasicAuth  # noqa: E402

def _load_app_password() -> str:
    """secrets에서 WordPress 앱 비밀번호를 읽는다. 로딩 실패·dict 아님·키 누락·None·빈 값·공백뿐이면
    즉시 중단한다(fail-closed). 예외 내용은 secrets 일부를 담을 수 있으므로 예외 종류만 알린다."""
    import os as _os
    import sys as _sys
    _root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
    if _root not in _sys.path:
        _sys.path.insert(0, _root)
    try:
        from modules.config_loader import load_secrets
        secrets = load_secrets()
    except Exception as e:  # noqa: BLE001
        raise SystemExit(f"[중단] secrets를 불러오지 못했습니다({type(e).__name__}). 요청을 보내지 않습니다.")
    if not isinstance(secrets, dict):
        raise SystemExit("[중단] secrets 형식이 올바르지 않습니다. 요청을 보내지 않습니다.")
    password = secrets.get("WORDPRESS_APP_PASSWORD")
    if not isinstance(password, str) or not password.strip():
        raise SystemExit("[중단] WORDPRESS_APP_PASSWORD가 설정되지 않았습니다. 요청을 보내지 않습니다.")
    return password


class _SecretsBasicAuth(AuthBase):
    """첫 요청 시점에만 secrets를 읽어 Basic 인증을 붙인다(import 시 secrets 미접근).
    성공한 값은 이 객체(=프로세스) 안에서만 재사용하며 출력하지 않는다."""

    def __init__(self, username: str):
        self._username = username
        self._basic = None

    def __call__(self, r):
        if self._basic is None:
            self._basic = HTTPBasicAuth(self._username, _load_app_password())
        return self._basic(r)

    def __repr__(self) -> str:
        return "<SecretsBasicAuth>"

WP_AUTH = _SecretsBasicAuth(WP_USER)

ARTICLES = [
    ("01", "퇴직금 받는 조건"),
    ("02", "주휴수당 계산법"),
    ("03", "실업급여 조건"),
    ("04", "4대보험 계산"),
    ("05", "연차수당 계산방법"),
    ("06", "퇴직금 신청서류"),
    ("07", "육아휴직 급여 조건"),
    ("08", "연말정산 환급액"),
    ("09", "실업급여 신청방법"),
    ("10", "4대보험 취득신고 서류"),
]


def make_slug(keyword: str) -> str:
    s = keyword.strip().lower()
    s = re.sub(r"[^\w\s가-힣]", "", s)
    s = re.sub(r"\s+", "-", s)
    return s


def main():
    session = req.Session()
    session.auth = WP_AUTH
    session.headers["Host"] = WP_HOST

    # 연결 테스트
    try:
        r = session.get(f"{WP_BASE}/wp-json/wp/v2/posts", params={"per_page": 1}, timeout=5)
        r.raise_for_status()
        print(f"WP 연결 OK (HTTP {r.status_code})")
    except Exception as e:
        print(f"WP 연결 실패: {e}")
        return

    print(f"\n{'번':>3} {'ID':>6} {'status':<10} {'cats':>6} {'slug'}")
    print("-" * 70)
    results = {}
    for no, kw in ARTICLES:
        wp_slug = make_slug(kw)
        try:
            r = session.get(
                f"{WP_BASE}/wp-json/wp/v2/posts",
                params={"slug": wp_slug, "status": "any", "per_page": 3},
                timeout=10,
            )
            posts = r.json()
        except Exception as e:
            print(f"[{no}] 조회 실패: {e}")
            continue

        if posts:
            p = posts[0]
            pid = p["id"]
            status = p["status"]
            cats = p.get("categories", [])
            tags = p.get("tags", [])
            # 본문에 CTA 있는지 확인
            content_rendered = p.get("content", {}).get("rendered", "")
            has_cta = "<h2>계산기 사용하기</h2>" in content_rendered
            has_calcmate = "calcmate.kr" in content_rendered
            has_internal = 'class="internal-links"' in content_rendered
            print(
                f"[{no}] ID={pid:>5} {status:<10} cats={cats} tags={tags[:3]}"
            )
            print(
                f"     CTA={'✅' if has_cta else '❌'}  calcmate={'✅' if has_calcmate else '❌'}  "
                f"내부링크={'✅' if has_internal else '❌'}  slug={wp_slug}"
            )
            results[no] = {
                "id": pid, "status": status, "cats": cats, "tags": tags,
                "has_cta": has_cta, "has_calcmate": has_calcmate,
                "has_internal": has_internal, "slug": wp_slug,
            }
        else:
            print(f"[{no}] NOT FOUND — {wp_slug}")
            results[no] = {"id": None, "slug": wp_slug}

    return results


if __name__ == "__main__":
    main()
