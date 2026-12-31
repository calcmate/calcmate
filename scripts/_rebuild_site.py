# -*- coding: utf-8 -*-
"""CalcMate 계산기 + 사이트 페이지 _site 재생성.
status=HOLD 계산기(App Factory 생성 후 legal 미검증)는 빌드 제외.

main()으로 감싸 격리 테스트(tmp_path DB/mock AG·SG)에서 안전하게 호출할 수
있게 한다 — CLI 실행(`python scripts/_rebuild_site.py`)은 기존과 동일하게
동작한다(모듈 임포트만으로는 아무 것도 실행되지 않음)."""
import os, sys
sys.path.insert(0, ".")


def _record_published_url_if_missing(repo, cfg, c: dict) -> None:
    """전체 재빌드 성공 후 published_url이 비어있는 계산기에만 실제 공개 URL을 기록한다.
    이미 값이 있으면 건드리지 않는다(개별 배포 경로가 기록한 URL 보존).
    GitHub 배포/git push는 절대 실행하지 않으며, 기존 CalculatorRepository.update()로
    published_url 필드만 갱신한다(status 등 다른 필드는 변경하지 않음)."""
    if (c.get("published_url") or "").strip():
        return
    slug = c.get("slug", "")
    site_url = str(cfg.get("SITE_URL", "https://calcmate.kr")).rstrip("/")
    url = f"{site_url}/{slug}/"
    repo.update(c.get("id", ""), {"published_url": url})
    print(f"  [PUBLISHED_URL] {slug} -> {url}")


def _read_prev_snapshot(slug_dir) -> dict:
    """slug 디렉터리의 직전 산출물(있는 파일만). 디렉터리가 없으면 {}."""
    prev = {}
    if slug_dir.is_dir():
        for fn in ("index.html", "style.css", "script.js"):
            fp = slug_dir / fn
            if fp.is_file():
                prev[fn] = fp.read_text(encoding="utf-8")
    return prev


def _default_gate(c: dict, cfg: dict, files: dict, slug_dir) -> tuple:
    """P0-1(2026-12-14): 계산기별 CQ-05 Build QA 게이트 — 단일 Build와 같은
    pre_build_qa + evaluate_build_qa_gate. 직전 스냅샷은 쓰기 대상 디렉터리에서 읽는다.
    반환: (통과 여부, 통과하지 못한 step 번호 목록)."""
    from modules.review_center import pre_build_qa
    from api.services.calculator_service import evaluate_build_qa_gate
    snapshot_dir_absent = not slug_dir.is_dir()
    qa = pre_build_qa(c, cfg, prev_files=_read_prev_snapshot(slug_dir), files=files)
    ok, non_blocking = evaluate_build_qa_gate(qa, snapshot_dir_absent)
    bad = [] if ok else [
        r.get("step") if isinstance(r, dict) else None for r in (qa if isinstance(qa, list) else [])
        if not (isinstance(r, dict) and r.get("passed") is True and r.get("skipped") is False)
        and r not in non_blocking]
    # AP-8.8: 단일 Build와 같은 정답 비교. 틀린 결과(MISMATCH)만 막고 판정 불가는 알리기만 한다.
    from modules.engine_parity import run_engine_parity_advisory
    parity = run_engine_parity_advisory(c.get("slug", ""), files.get("script.js", ""))
    if parity["blocking"]:
        ok, bad = False, bad + ["정답 비교"]
    elif parity["status"] != "MATCH":
        print(f"  [WARN] {c.get('slug', '')} — 정답 비교 판정 불가: {parity['reason']}")
    _report_content_examples(c.get("slug", ""), files)
    return ok, bad


def _report_content_examples(slug: str, files: dict) -> None:
    """AP-8.8(CQ-20 1단계): 본문 예시가 계산기 결과와 맞는지 알린다. 빌드를 막지 않는다(차단은 AP-8.3)."""
    try:
        from modules.content_examples import NO_SPEC, check_calculator, format_report
        report = check_calculator(slug, files.get("index.html", ""), files.get("script.js", ""))
        if report["status"] != NO_SPEC:
            print("\n".join("  " + line for line in format_report(report)))
    except Exception as e:  # noqa: BLE001 — 보고 실패가 빌드 결과를 바꾸면 안 된다
        print(f"  [WARN] {slug} — 본문 예시 검사 실패: {type(e).__name__}")


def main(cfg=None, repo=None, site_dir=None, ag=None, sg=None, gate=None, ui_only=False):
    """cfg/repo/site_dir/ag/sg를 주입하지 않으면 실제 설정/운영 DB/기본 경로를 사용한다
    (기존 CLI 동작과 동일). 테스트는 반드시 이 인자들로 격리된 값을 주입해야 한다.

    P0-1(2026-12-14): 각 계산기는 _site에 쓰기 직전 Build QA 게이트를 통과해야 한다.
    차단되면 그 계산기 디렉터리는 덮어쓰지 않고(직전 스냅샷 유지) published_url도 기록하지
    않는다 — "[BLOCKED] slug" 줄과 반환값 gate_blocked로 보고한다. 게이트 실행 예외는 [ERROR].
    gate 미지정 시: 실제 생성기(ag 미주입) 경로는 _default_gate를 쓴다. 가짜 생성기(ag)를 주입한
    격리 테스트는 gate도 명시적으로 주입하지 않으면 게이트를 적용하지 않는다(실제 산출물이 아님).

    ui_only=True(AP-8.3-U, `--ui-only`): 화면만 다시 만든다. 기존 게이트에 더해 직전 페이지와 비교하고,
    계산·숫자·글이 달라진 계산기는 쓰지 않는다. 공통 페이지는 만들지 않고 DB도 고치지 않는다.
    Tier2-B(군인 전역일)는 만드는 과정에서 DB 템플릿을 갱신하므로 제외한다."""
    from pathlib import Path
    from modules.site_snapshot import (PRODUCTION_SITE_DIR, assert_site_write_allowed, SiteWriteFrozenError,
                                       with_script_version)

    # 배포 동결(DEPLOY-FREEZE B2): 서비스 계층(rebuild_site)을 거치지 않는 직접 실행도
    # 운영 _site 대상이면 DB 조회·디렉터리 생성 전에 차단한다.
    try:
        assert_site_write_allowed(PRODUCTION_SITE_DIR if site_dir is None else site_dir)
    except SiteWriteFrozenError as e:
        print(f"[BLOCKED] {e}")
        return {"calcs": [], "site_pages": {}, "errors": [str(e)], "frozen": True}

    from modules.config_loader import load_config
    from adapters.db.factory import get_calculator_storage_adapter, get_template_storage_adapter
    from repositories.calculator_repository import CalculatorRepository
    from modules import app_generator as AG
    from modules.app_generator import references_script
    from modules import site_generator as SG
    from modules.registry_loader import load_registry_v3

    if cfg is None:
        cfg = load_config()
    calc_db = None
    if repo is None:
        # NEXT-STEP-42: calculators는 SQLite 원본(Sheets 백업)만 읽는다 — Sheets 우선 조회 없음.
        calc_db = get_calculator_storage_adapter(cfg)
        repo = CalculatorRepository(calc_db)
    if gate is None and ag is None:
        gate = _default_gate
    if ag is None:
        ag = AG
    if sg is None:
        sg = SG
    try:
        # strict 조회: SQLite 접근 실패를 "계산기 0건"으로 숨겨 빈 사이트를 만들지 않는다.
        if calc_db is not None and hasattr(calc_db, "get_all_strict"):
            calcs = calc_db.get_all_strict(CalculatorRepository.TABLE)
        else:
            calcs = repo.get_all()
    except Exception as e:
        print(f"[ERROR] calculators SQLite 조회 실패 — 재빌드 중단: {e}")
        return {"calcs": [], "site_pages": {}, "errors": [f"calculators_read_failed: {e}"],
                "storage_error": True}
    _v3 = load_registry_v3()

    if site_dir is None:
        base = Path(__file__).resolve().parent.parent
        site_dir = base / "data" / "workspace" / "_site"
    site_dir = Path(site_dir)
    site_dir.mkdir(parents=True, exist_ok=True)

    errors = []
    gate_blocked = []

    def _gate_ok(c, files, slug_dir) -> bool:
        """True면 써도 된다. 차단·예외는 False(쓰지 않음)."""
        slug = c.get("slug", "")
        if ui_only:
            from modules.ui_rebuild_check import compare
            result = compare(_read_prev_snapshot(slug_dir), files)
            if not result["ok"]:
                reason = result["error"] or ", ".join(result["blocked"])
                print(f"  [BLOCKED] {slug} — 화면 외의 변경: {reason}. 직전 스냅샷 유지")
                gate_blocked.append({"slug": slug, "steps": ["AP-8.3-U"], "reason": reason})
                return False
            if result["review"]:
                print(f"  [REVIEW] {slug} — 공통 동작이 바뀜: {', '.join(result['review'])}")
        if gate is None:
            return True
        try:
            ok, bad = gate(c, cfg, files, slug_dir)
        except Exception as e:
            print(f"  [ERROR] {slug}: Build QA 게이트 실행 실패 — 쓰지 않음: {e}")
            errors.append(f"{slug}: gate: {e}")
            return False
        if not ok:
            print(f"  [BLOCKED] {slug} — Build QA 게이트 차단(step {bad}), 직전 스냅샷 유지")
            gate_blocked.append({"slug": slug, "steps": bad})
            return False
        return True

    # ─── 1. 사이트 공통 페이지 재생성 ───────────────────────────────────────
    print("=== 사이트 공통 페이지 재생성 ===")
    site_pages = {}
    try:
        site_pages = {} if ui_only else sg.generate_all(cfg)
        for path, content in site_pages.items():
            fp = site_dir / path
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text(content, encoding="utf-8")
            print(f"  [OK] {path}")
    except Exception as e:
        print(f"  [ERROR] site pages: {e}")
        errors.append(f"site: {e}")

    # ─── 2. 계산기 재생성 (HOLD 제외) ────────────────────────────────────────────────
    print("\n=== 계산기 재생성 (status=HOLD 제외) ===")
    for c in calcs:
        slug = c.get("slug", "")
        v3_entry = _v3.get(slug) or {}
        # App Factory HOLD 계산기 — READY 전환 후에만 빌드
        if v3_entry.get("status") == "HOLD":
            print(f"  [SKIP] {slug} — HOLD 상태 (READY 전환 후 재빌드)")
            continue
        # Tier2-B: DB 템플릿 사용 (AI 재생성 없음 / 군인 전역일은 JS 원천 파일과 자동 동기화)
        if v3_entry.get("tier_subtype") == "B" and ui_only:
            print(f"  [SKIP] {slug} — Tier2-B는 --ui-only 대상이 아님")
            continue
        if v3_entry.get("tier_subtype") == "B":
            tpl_id = c.get("template_id")
            if not tpl_id:
                print(f"  [SKIP] {slug} — Tier2-B이나 template_id 없음")
                continue
            try:
                from repositories.template_repository import TemplateRepository
                from modules.app_factory import get_tier2b_spec
                tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
                tpl = tpl_repo.get_by_id(tpl_id)
                html = (tpl or {}).get("html_template", "")
                spec = get_tier2b_spec(slug)
                # 등록된 Tier2-B: DB 템플릿이 JS 원천 파일과 다르면 자동으로 맞춘다.
                if spec and tpl:
                    _sync = spec["sync_template"](tpl_repo, tpl_id)
                    html = _sync["html"]
                    if _sync["updated"]:
                        print(f"  [SYNC] {slug} — DB 템플릿을 JS 원천 파일로 갱신")
                if not html:
                    raise ValueError("html_template이 비어있음")
                slug_dir = site_dir / slug
                _js = ""
                if spec:
                    _js = spec["load_js"]()
                    # Guard: index.html은 script.js를 참조해야 한다.
                    if not references_script(html):
                        raise ValueError(
                            f"{slug}: index.html이 script.js를 참조하지 않습니다"
                        )
                _files = with_script_version({"index.html": html, "style.css": "", "script.js": _js},
                                             _read_prev_snapshot(slug_dir))
                html = _files["index.html"]
                if not _gate_ok(c, _files, slug_dir):
                    continue
                slug_dir.mkdir(parents=True, exist_ok=True)
                # Windows write_text의 CRLF 변환을 막고 UTF-8 바이트를 그대로 쓴다.
                (slug_dir / "index.html").write_bytes(html.encode("utf-8"))
                if spec:
                    (slug_dir / "script.js").write_bytes(_js.encode("utf-8"))
                print(f"  [OK] {slug} (Tier2-B 템플릿 직접 복사)")
                _record_published_url_if_missing(repo, cfg, c)
            except Exception as e:
                print(f"  [ERROR] {slug}: {e}")
                errors.append(f"{slug}: {e}")
            continue
        try:
            slug_dir = site_dir / slug
            files = with_script_version(ag.generate_calculator(c, cfg), _read_prev_snapshot(slug_dir))
            if not _gate_ok(c, files, slug_dir):
                continue
            slug_dir.mkdir(parents=True, exist_ok=True)
            for fname, content in files.items():
                if fname in ("index.html", "style.css", "script.js"):
                    (slug_dir / fname).write_text(content, encoding="utf-8")
            print(f"  [OK] {slug}")
            if not ui_only:
                _record_published_url_if_missing(repo, cfg, c)
        except Exception as e:
            print(f"  [ERROR] {slug}: {e}")
            errors.append(f"{slug}: {e}")

    # ─── 3. 요약 ─────────────────────────────────────────────────────────────
    _hold_count = sum(1 for c in calcs if (_v3.get(c.get("slug", "")) or {}).get("status") == "HOLD")
    print(f"\n=== 완료: {len(calcs)}종 DB / HOLD 제외 빌드 / {len(site_pages)}개 사이트 페이지 ===")
    if _hold_count:
        print(f"  [INFO] HOLD 상태로 빌드 제외: {_hold_count}종 (READY 전환 후 재빌드 필요)")
    if gate_blocked:
        print(f"  [INFO] Build QA 게이트 차단(직전 스냅샷 유지): {len(gate_blocked)}종 — "
              + ", ".join(b["slug"] for b in gate_blocked))
    if errors:
        print("에러:")
        for e in errors:
            print(f"  - {e}")
    else:
        print("에러 없음")
    return {"calcs": calcs, "site_pages": site_pages, "errors": errors, "gate_blocked": gate_blocked}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    _args = sys.argv[1:]
    if _args not in ([], ["--ui-only"]):
        sys.exit("사용법: python scripts/_rebuild_site.py [--ui-only]")
    _ui_only = _args == ["--ui-only"]
    _result = main(ui_only=_ui_only)
    _failed = _ui_only and (_result.get("gate_blocked") or _result.get("errors"))
    sys.exit(1 if (_result.get("frozen") or _result.get("storage_error") or _failed) else 0)
