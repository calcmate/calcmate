# -*- coding: utf-8 -*-
import sys, io, re, base64, os
import requests


def _load_app_password() -> str:
    """secrets에서 WordPress 앱 비밀번호를 읽는다. 로딩 실패·dict 아님·키 누락·None·빈 값·공백뿐이면
    즉시 중단한다(fail-closed). 예외 내용은 secrets 일부를 담을 수 있으므로 예외 종류만 알린다."""
    _root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if _root not in sys.path:
        sys.path.insert(0, _root)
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


def main():
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.path.insert(0, r"C:\Users\연수\Desktop\블로그자동_v12")
    from modules.config_loader import load_config

    cfg = load_config()
    wp_url = cfg.get("WORDPRESS_URL","").rstrip("/")
    user = cfg.get("WORDPRESS_USERNAME","")
    pw = _load_app_password()
    token = base64.b64encode(f"{user}:{pw}".encode()).decode()
    headers = {"Authorization": f"Basic {token}"}

    resp = requests.get(f"{wp_url}/wp-json/wp/v2/posts/118", headers=headers, timeout=15)
    data = resp.json()
    raw_html = data.get("content", {}).get("rendered", "")

    h1s = re.findall(r"<h1[^>]*>(.*?)</h1>", raw_html, re.I|re.S)
    h2s = re.findall(r"<h2[^>]*>(.*?)</h2>", raw_html, re.I|re.S)
    imgs = re.findall(r"<img[^>]*/?>", raw_html, re.I)

    print("=== H1 목록 ===")
    for h in h1s:
        print("  H1:", h.strip())
    print()
    print("=== H2 목록 ===")
    for i, h in enumerate(h2s, 1):
        print(f"  {i}. {h.strip()}")
    print()
    print(f"=== IMG 태그 수: {len(imgs)}")
    for idx, img in enumerate(imgs):
        m = re.search(r'alt="([^"]*)"', img) or re.search(r"alt='([^']*)'", img)
        val = m.group(1) if m else "NO_ALT"
        src = re.search(r'src="([^"]*)"', img)
        src_val = src.group(1)[:60] if src else "?"
        print(f"  img{idx+1}: alt='{val}' src={src_val}")
    print()
    print("=== 제목:", data.get("title",{}).get("rendered",""))
    print("=== status:", data.get("status",""))


if __name__ == "__main__":
    main()
