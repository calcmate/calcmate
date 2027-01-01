# -*- coding: utf-8 -*-
"""모든 계산기(15개)의 운영 _site 페이지가 생성 3파일 계약의 구조 검사를 통과하는지
읽기 전용으로 확인한다.

- SQLite/DB/운영 파일을 쓰지 않는다.
- 생성기는 읽기만 사용한다(app_generator.generate_calculator).
- 종료 코드: 0=전체 PASS, 1=FAIL, 2=검사 오류.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, ".")

from modules.config_loader import load_config
from adapters.db.factory import get_db_adapter
from repositories.calculator_repository import CalculatorRepository
from modules import app_generator as ag
from modules.review_center import pre_build_qa


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def check(cfg=None, site_root=None) -> dict:
    if cfg is None:
        cfg = load_config()
    root = Path(cfg.get("_root", "."))
    if site_root is None:
        site_root = root / "data" / "workspace" / "_site"
    else:
        site_root = Path(site_root)

    try:
        calcs = CalculatorRepository(get_db_adapter(cfg)).get_all()
    except Exception as e:  # pragma: no cover - 환경 오류
        return {"status": "ERROR", "results": [], "message": f"DB 읽기 실패: {e}"}

    results = []
    for calc in sorted(calcs, key=lambda c: str(c.get("slug", ""))):
        slug = str(calc.get("slug", ""))
        site_dir = site_root / slug
        op_files = {
            "index.html": _read(site_dir / "index.html"),
            "script.js": _read(site_dir / "script.js"),
            "style.css": _read(site_dir / "style.css"),
        }
        try:
            gen = ag.generate_calculator(calc, cfg)
        except Exception as e:
            results.append({"slug": slug, "status": "ERROR", "detail": f"생성 실패: {e}"})
            continue
        gen_files = {
            "index.html": gen.get("index.html", "") or "",
            "script.js": gen.get("script.js", "") or "",
            "style.css": gen.get("style.css", "") or "",
        }

        op_steps = pre_build_qa(calc, {}, files=op_files)
        gen_steps = pre_build_qa(calc, {}, files=gen_files)
        if not (calc.get("article_content") or "").strip():
            # CI용 DB에는 본문이 없다. 본문을 보는 페이지 품질 검사(AP-8.3)는 공개 파일에만 적용한다.
            from modules.page_quality import STEP
            gen_steps = [r for r in gen_steps if r.get("step") != STEP]
        op_fail = [r for r in op_steps if not r.get("passed") and not r.get("skipped")]
        gen_fail = [r for r in gen_steps if not r.get("passed") and not r.get("skipped")]

        if op_fail or gen_fail:
            results.append({
                "slug": slug,
                "status": "FAIL",
                "operating_fail": [(r.get("step"), r.get("detail", "")[:80]) for r in op_fail],
                "generated_fail": [(r.get("step"), r.get("detail", "")[:80]) for r in gen_fail],
            })
        else:
            results.append({"slug": slug, "status": "PASS"})

    failed = [r for r in results if r.get("status") != "PASS"]
    if failed:
        return {"status": "FAIL", "results": results,
                "message": f"{len(failed)}/{len(results)}개 계산기 구조 검사 실패"}
    return {"status": "PASS", "results": results,
            "message": f"{len(results)}개 계산기 모두 구조 검사 통과"}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="15개 계산기 운영 _site 구조 검사(읽기 전용)."
    )
    parser.add_argument("--site-root", default=None, help="운영 _site 루트 경로")
    args = parser.parse_args(argv)

    result = check(site_root=args.site_root)
    print(f"[{result['status']}] {result['message']}")
    for r in result.get("results", []):
        if r.get("status") != "PASS":
            print(f"  - {r['slug']}: {r['status']}")
            if r.get("operating_fail"):
                print(f"      운영: {r['operating_fail']}")
            if r.get("generated_fail"):
                print(f"      생성: {r['generated_fail']}")
            if r.get("detail"):
                print(f"      {r['detail']}")
    return {"PASS": 0, "FAIL": 1}.get(result["status"], 2)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
