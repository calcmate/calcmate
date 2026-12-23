# -*- coding: utf-8 -*-
"""modules/site_snapshot.py — 계산기 웹앱 생성 결과의 확정 스냅샷(data/workspace/_site/{slug}/) 읽기/쓰기.

Phase B에서 dashboard.py 지역 함수로 도입된 로직을 그대로 옮긴 것 — 동작 변경 없음.
dashboard.py(수동 🧮 생성 버튼)와 modules/calc_webapp_pipeline.py(자동 스케줄러)가
동일 함수를 공유한다.
"""
import hashlib
import os
import re
from pathlib import Path

_SNAPSHOT_FILES = ("index.html", "style.css", "script.js")

# 운영 _site(저장소 루트 기준). 배포 동결 중에는 이 디렉터리 아래 쓰기를 막는다.
PRODUCTION_SITE_DIR = Path(__file__).resolve().parent.parent / "data" / "workspace" / "_site"


class SiteWriteFrozenError(RuntimeError):
    """배포 동결(DEPLOY_FREEZE) 중 운영 _site 쓰기 시도. 아무 파일도 쓰지 않은 상태에서 던진다."""
    code = "DEPLOY_FROZEN"


def _is_production_site_path(path) -> bool:
    target = os.path.normcase(str(Path(path).resolve()))
    prod = os.path.normcase(str(PRODUCTION_SITE_DIR))
    return target == prod or target.startswith(prod + os.sep)


def assert_site_write_allowed(path) -> None:
    """배포 동결 중이고 path가 운영 _site(또는 그 하위)이면 SiteWriteFrozenError.
    동결 판정은 modules.deploy_freeze.is_frozen()(표식 파일, fail-closed)을 그대로 쓴다.
    tmp 경로 등 운영 _site 밖의 쓰기는 막지 않는다(격리 테스트·로컬 산출물 비교용)."""
    from .deploy_freeze import is_frozen, FROZEN_MESSAGE
    if _is_production_site_path(path) and is_frozen():
        raise SiteWriteFrozenError(FROZEN_MESSAGE)


def site_slug_dir(cfg: dict, calc: dict) -> Path:
    base = Path(cfg.get("_root", "."))
    slug = (str(calc.get("slug", calc.get("id", "")))
            .strip().replace("/", "_").replace("\\", "_").replace("..", "_")
            or calc.get("id", ""))
    return base / "data" / "workspace" / "_site" / slug


def _lf(text) -> str:
    return (text or "").replace("\r\n", "\n")


def script_version(js: str) -> str:
    """script.js 내용으로 정하는 버전. 줄바꿈 차이는 무시한다(Windows 쓰기와 git 변환)."""
    return hashlib.sha256(_lf(js).encode("utf-8")).hexdigest()[:10]


def with_script_version(files: dict, prev_files: dict) -> dict:
    """스크립트가 직전 페이지와 다르면 index.html의 script.js 주소에 ?v=<내용 해시>를 붙인다(AP-7.3).

    브라우저가 script.js를 최대 4시간 저장하므로, 주소가 그대로면 재방문자에게 새 안내문과 옛 계산이 함께 나온다.
    스크립트가 그대로인 페이지는 바꾸지 않고, 이미 버전이 붙은 페이지는 계속 붙인다. 처음 만드는 페이지는 그대로 둔다.
    """
    if not isinstance(files, dict) or not isinstance(prev_files, dict):
        return files
    html, js, prev_js = files.get("index.html"), files.get("script.js"), prev_files.get("script.js")
    if not (isinstance(html, str) and html and isinstance(js, str) and js and prev_js):
        return files
    from .app_generator import _SCRIPT_REF
    if _lf(js) == _lf(prev_js) and not re.search(r"script\.js\?v=", prev_files.get("index.html") or ""):
        return files
    return {**files, "index.html": re.sub(_SCRIPT_REF, f'src="script.js?v={script_version(js)}"', html)}


def write_site_snapshot(cfg: dict, calc: dict, files: dict) -> str:
    outdir = site_slug_dir(cfg, calc)
    # 배포 동결(DEPLOY-FREEZE B2): Build·생성 저장·미리보기 저장·검수 승인·calc_webapp이
    # 모두 이 함수로 _site를 쓰므로, 디렉터리 생성을 포함한 어떤 쓰기보다 먼저 차단한다.
    assert_site_write_allowed(outdir)
    os.makedirs(outdir, exist_ok=True)
    for fn in _SNAPSHOT_FILES:
        content = files.get(fn)
        if content:      # Tier2-B 등 일부 파일이 없는 산출물 대응(빈 파일 생성 방지)
            # Windows write_text의 CRLF 변환을 막고 UTF-8 바이트를 그대로 쓴다.
            (outdir / fn).write_bytes(content.encode("utf-8"))
    return str(outdir)


def read_site_snapshot(cfg: dict, calc: dict) -> dict:
    outdir = site_slug_dir(cfg, calc)
    out = {}
    for fn in _SNAPSHOT_FILES:
        p = outdir / fn
        if p.exists():
            out[fn] = p.read_text(encoding="utf-8")
    return out
