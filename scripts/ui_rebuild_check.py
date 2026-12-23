# -*- coding: utf-8 -*-
"""scripts/ui_rebuild_check.py — AP-8.3-U: 화면만 바꾼 PR인지 확인한다(읽기 전용).

기준 커밋의 _site와 지금 _site의 계산기를 모두 비교한다. 어떤 방법으로 다시 만들었든 쓸 수 있다.
    python scripts/ui_rebuild_check.py --base origin/master
종료 코드: 0 화면 외의 변경 없음, 1 차단, 2 비교하지 못함.
"""
import argparse
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.ui_rebuild_check import FILES, compare  # noqa: E402

SITE = "data/workspace/_site"


def _git(root, *args):
    r = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "replace").strip())
    return r.stdout


def _text(raw):
    return raw.decode("utf-8").replace("\r\n", "\n")


def base_pages(root, ref):
    pages = {}
    with tarfile.open(fileobj=io.BytesIO(_git(root, "archive", "--format=tar", ref, "--", SITE))) as tar:
        for m in tar:
            parts = m.name[len(SITE) + 1:].split("/")
            if m.isfile() and len(parts) == 2 and parts[1] in FILES:
                pages.setdefault(parts[0], {})[parts[1]] = _text(tar.extractfile(m).read())
    return {k: v for k, v in pages.items() if "script.js" in v}


def current_pages(root):
    pages = {}
    for d in (Path(root) / SITE).iterdir():
        if (d / "script.js").is_file():
            pages[d.name] = {n: _text((d / n).read_bytes()) for n in FILES if (d / n).is_file()}
    return pages


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True, help="비교할 커밋이나 브랜치")
    args = ap.parse_args(argv)
    try:
        old, new = base_pages(root, args.base), current_pages(root)
    except (RuntimeError, OSError, UnicodeDecodeError, tarfile.TarError) as e:
        print(f"[ERROR] 비교하지 못함: {e}")
        return 2
    if not old:
        print("[ERROR] 기준 커밋에 계산기 페이지가 없음")
        return 2
    failed = 0
    for slug in sorted(set(old) | set(new)):
        if slug not in old or slug not in new:
            print(f"[BLOCKED] {slug}: 계산기가 {'추가' if slug in new else '삭제'}됨")
            failed += 1
            continue
        r = compare(old[slug], new[slug])
        if not r["ok"]:
            print(f"[BLOCKED] {slug}: {r['error'] or ', '.join(r['blocked'])}")
            failed += 1
        elif r["review"]:
            print(f"[REVIEW] {slug}: 공통 동작이 바뀜 — {', '.join(r['review'])}")
        else:
            print(f"[OK] {slug}: {'변경 없음' if old[slug] == new[slug] else '화면만 바뀜'}")
    print(f"계산기 {len(set(old) | set(new))}개 중 차단 {failed}개")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
