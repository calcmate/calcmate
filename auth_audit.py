import requests
from requests.auth import HTTPBasicAuth
from pathlib import Path
import sys

# 테스트 설정 (기존 publisher.py와 동일한 설정 활용)
url_posts = "http://salarymate.test/wp-json/wp/v2/posts"
url_media = "http://salarymate.test/wp-json/wp/v2/media"
username = "geminia"
# 앱 비밀번호는 코드에 두지 않는다 — 실행 시 config/secrets.yaml의 WORDPRESS_APP_PASSWORD를
# modules.config_loader.load_secrets()로 읽는다(값은 출력하지 않음).


def _load_app_password() -> str:
    """secrets에서 WordPress 앱 비밀번호를 읽는다. 로딩 실패·키 누락·빈 값이면 즉시 중단한다
    (fail-closed). 예외 내용은 secrets 일부를 담을 수 있으므로 예외 종류만 알린다."""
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


def run_auth_audit():
    app_password = _load_app_password()
    print(f"--- 인증 분기 테스트 시작 ---")

    # 1. Posts API 테스트
    print(f"\n[1] Posts API 테스트")
    payload = {"title": "Auth Test Post", "status": "draft", "content": "test content"}
    try:
        resp_posts = requests.post(
            url_posts, json=payload,
            auth=HTTPBasicAuth(username, app_password),
            timeout=30,
        )
        print(f"Status: {resp_posts.status_code}")
        print(f"Response: {resp_posts.text}")
    except Exception as e:
        print(f"Posts API 예외: {e}")

    # 2. Media API 테스트
    print(f"\n[2] Media API 테스트")
    # 파일 생성
    test_file = Path("test_upload.txt")
    test_file.write_text("test content", encoding="utf-8")

    headers = {
        "Content-Disposition": f"attachment; filename={test_file.name}",
        "Content-Type": "text/plain"
    }

    try:
        with open(test_file, "rb") as f:
            resp_media = requests.post(
                url_media, data=f, headers=headers,
                auth=HTTPBasicAuth(username, app_password),
                timeout=30,
            )
        print(f"Status: {resp_media.status_code}")
        print(f"Response: {resp_media.text}")
    except Exception as e:
        print(f"Media API 예외: {e}")
    finally:
        if test_file.exists(): test_file.unlink()

if __name__ == "__main__":
    run_auth_audit()
