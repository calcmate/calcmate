"""api/services/calculator_service.py — Calculator 조회 서비스 (STEP 18-F).

기존 CalculatorRepository / modules.registry_loader / modules.site_snapshot를 그대로
호출한다. 이번 STEP은 조회 전용이며 생성/삭제/배포 로직은 이 파일에 존재하지 않는다.

dashboard.py의 "🧮 계산기 관리" 탭(dashboard.py:1457-1948)과 동일한 필터를 사용한다:
Registry v3(docs/registry/*.yaml)에 등록된 slug만 노출한다(Golden10 documents/howto처럼
calculators 테이블에는 있지만 Registry v3에는 없는 행은 목록에서 제외 — 기존 화면과 동일 동작).
"""
import json
import threading

from modules.config_loader import load_config
from adapters.db.factory import get_calculator_storage_adapter
# D3 P0-1: 저장소 조회 실패는 빈 목록·NOT_FOUND·일반 실패로 바꾸지 않고 그대로 올린다
# (라우터/전역 처리기가 HTTP 503 STORAGE_UNAVAILABLE로 매핑). 넓은 except 앞에서는 재전파한다.
from adapters.db.policy import StorageUnavailableError
from repositories.calculator_repository import CalculatorRepository
from modules.registry_loader import load_registry_v3
from modules.site_snapshot import read_site_snapshot

_ARTICLE_PREVIEW_MAX_LEN = 2000


class CalculatorNotFound(Exception):
    """요청한 slug가 Registry v3 또는 DB에 없는 경우."""


class CalculatorFormulaValidationError(Exception):
    """modules.formula_engine.validate_formula()가 실패한 경우. 메시지를 그대로 전달한다."""


class CalculatorPromoteError(Exception):
    """modules.app_factory.promote_to_ready()가 (False, msg)를 반환한 경우.
    체크리스트 미완료 / App Factory 계산기가 아님 / Registry 파일 읽기 실패 등을
    전부 이 예외 하나로 통일해 라우터에서 400으로 매핑한다."""


class CalculatorChecklistError(Exception):
    """알 수 없는 체크리스트 항목 id / App Factory 계산기가 아님 / Registry 파일
    읽기 실패 등 modules.app_factory.save_af_checklist()가 raise하는 ValueError·
    RuntimeError를 이 예외 하나로 통일해 라우터에서 400으로 매핑한다."""


def _repo_and_cfg():
    cfg = load_config()
    return CalculatorRepository(get_calculator_storage_adapter(cfg)), cfg


def _registry() -> dict:
    return load_registry_v3(force=True)


def _load_skip_policy(slug):
    """W6: slug에 적용 가능한 활성 skip_policy를 읽는다. 없거나 오류면 None."""
    if not slug:
        return None
    try:
        from modules.content_gate import store as CGS
        import sqlite3
        from pathlib import Path
        cfg = load_config()
        db_path = (cfg or {}).get("db_path") or "data/blog_auto.db"
        p = Path(db_path)
        if not p.exists():
            return None
        # 읽기 전용 연결(운영 DB 쓰기 방지)
        conn = sqlite3.connect("file:" + p.resolve().as_posix() + "?mode=ro", uri=True)
        try:
            return CGS.get_skip_policy(conn, slug)
        finally:
            conn.close()
    except Exception:
        return None


def _summarize(calc: dict, v3_reg: dict) -> dict:
    slug = calc.get("slug", "")
    v3e = v3_reg.get(slug) or {}
    is_hold = v3e.get("source") == "app_factory" and v3e.get("status") == "HOLD"
    return {
        "id": calc.get("id", ""),
        "slug": slug,
        "name": calc.get("name", ""),
        "db_status": calc.get("status", ""),
        "updated_at": calc.get("updated_at", ""),
        "published_url": calc.get("published_url", ""),
        "is_deployed": bool(calc.get("published_url")),
        "registry_status": v3e.get("status"),
        "is_legal_hold": is_hold,
        "tier": v3e.get("tier"),
    }


def _get_calc_or_raise(slug: str):
    repo, cfg = _repo_and_cfg()
    v3_reg = _registry()
    if slug not in v3_reg:
        raise CalculatorNotFound(slug)
    calc = repo.get_by_slug(slug)
    if not calc:
        raise CalculatorNotFound(slug)
    return calc, v3_reg, cfg


def _storage_unavailable_build() -> dict:
    """저장 완료 후 Build 단계에서 저장소 조회가 실패했을 때의 build 결과(D3 P0).
    저장 결과(saved=True)와 분리해 기록하며, 재생성·재저장이 아니라 새로고침 후 상태 확인을 안내한다."""
    return {"ok": False, "stage": "storage_unavailable",
            "message": ("계산기는 저장되었지만 Build 대상을 저장소에서 확인하지 못했습니다. "
                        "다시 생성하거나 저장하지 말고, 새로고침해 상태를 확인한 뒤 Build를 다시 실행하세요."),
            "snapshot_dir": None}


def list_calculators() -> list:
    repo, _cfg = _repo_and_cfg()
    v3_reg = _registry()
    calcs = [c for c in repo.get_all() if c.get("slug") in v3_reg]
    return [_summarize(c, v3_reg) for c in calcs]


def get_calculator(slug: str) -> dict:
    calc, v3_reg, _cfg = _get_calc_or_raise(slug)
    return _summarize(calc, v3_reg)


def get_calculator_content(slug: str) -> dict:
    """콘텐츠는 원문 그대로 반환한다(서버에서 HTML을 해석/삽입하지 않음).
    프런트엔드가 텍스트로만 렌더링해 XSS를 방지하는 것을 전제로 한다."""
    calc, _v3_reg, _cfg = _get_calc_or_raise(slug)

    faq = calc.get("faq")
    if isinstance(faq, str):
        try:
            faq = json.loads(faq)
        except (ValueError, TypeError):
            faq = None

    article = calc.get("article_content") or ""
    truncated = len(article) > _ARTICLE_PREVIEW_MAX_LEN

    return {
        "seo_title": calc.get("seo_title", ""),
        "seo_description": calc.get("seo_description") or calc.get("seo_desc", ""),
        "faq": faq,
        "article_content": article[:_ARTICLE_PREVIEW_MAX_LEN],
        "article_length": len(article),
        "article_truncated": truncated,
    }


def _parse_json_field(value, default):
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value) if value else default
    except (ValueError, TypeError):
        return default


def get_calculator_formula(slug: str) -> dict:
    """STEP 4-G: 수식 편집 화면 전용 조회. 내부 filesystem 경로/Registry 전체/
    secret은 포함하지 않는다(§5) — dashboard.py:1606-1607과 동일한 필드만 노출."""
    calc, _v3_reg, _cfg = _get_calc_or_raise(slug)
    return {
        "slug": slug,
        "name": calc.get("name", ""),
        "formula": calc.get("formula", ""),
        "input_schema": _parse_json_field(calc.get("input_schema"), {}),
        "updated_at": calc.get("updated_at", ""),
    }


def update_calculator_formula(slug: str, formula: str) -> dict:
    """dashboard.py:1614-1619와 동일한 순서(검증 → 성공 시에만 저장)를 그대로
    재사용한다. 실제 검증/저장은 modules.formula_engine.validate_formula()/
    save_formula()가 전담하며, 이 함수는 새 검증/저장 로직을 만들지 않는다.
    검증 실패 시 save_formula()가 호출되지 않으므로 기존 formula 값은
    손상되지 않는다(§9 원자성 원칙 — validate 실패 경로에 write가 없다)."""
    from modules import formula_engine
    from modules import app_factory

    # CQ05-B2: formula가 바뀌면 기존 Mode A 확정 이력을 먼저 무효화하고, 무효화가 실패하면
    # formula를 저장하지 않는다(확정 이력과 formula가 어긋난 채 남지 않게). 같은 잠금으로 promote와 직렬화.
    with app_factory._SAVE_APP_LOCK:
        calc, _v3_reg, cfg = _get_calc_or_raise(slug)
        input_schema = _parse_json_field(calc.get("input_schema"), {})
        ok, msg = formula_engine.validate_formula(formula, input_schema, slug=slug)
        if not ok:
            raise CalculatorFormulaValidationError(msg)
        try:
            app_factory.invalidate_formula_confirmation(slug, formula, reason="formula_patch")
        except (ValueError, RuntimeError, OSError) as e:
            raise CalculatorFormulaValidationError(
                f"기존 formula 확정 이력을 무효화하지 못해 formula를 저장하지 않았습니다: {e}")
        formula_engine.save_formula(cfg, calc.get("id", ""), formula)
    return get_calculator_formula(slug)


def promote_calculator_to_ready(slug: str) -> dict:
    """dashboard.py의 '✅ READY 전환' 버튼(dashboard.py:1598-1604)과 동일하게
    modules.app_factory.promote_to_ready()를 그대로 재사용한다. 새 Registry 저장
    로직을 만들지 않는다 — Registry 조작(파일 읽기/쓰기/invalidate)은 전부
    promote_to_ready() 내부에 위임한다. 이 함수는 DB를 전혀 읽거나 쓰지 않는다
    (promote_to_ready() 자체가 v3 Registry만 다루고 calculators DB는 건드리지 않음)."""
    from modules import app_factory

    # slug 존재 확인은 기존 헬퍼를 그대로 재사용(다른 조회 endpoint와 동일한 404 규약).
    # CQ05-B2: DB의 현재 formula를 넘겨 Mode A 확정 해시를 검사한다. formula 조회와 승격을
    # 같은 잠금 안에서 해 formula PATCH와 엇갈리지 않게 한다(RLock — promote_to_ready도 같은 잠금).
    with app_factory._SAVE_APP_LOCK:
        calc, _v3_reg, _cfg = _get_calc_or_raise(slug)
        ok, msg = app_factory.promote_to_ready(
            slug, current_formula=calc.get("formula"),
            current_fp_hash=_compute_current_fp_hash(calc, _cfg))
    if not ok:
        raise CalculatorPromoteError(msg)
    return {"slug": slug, "status": "READY", "message": msg}


def _compute_current_fp_hash(calc: dict, cfg: dict | None = None) -> str | None:
    """현재 저장된 본문·FAQ·예시로부터 content gate 입력 지문 해시를 계산한다(읽기 전용, best-effort).
    계산 실패·예시 없음·provenance 없음이면 None을 반환해 기존 verdict-only 경로로 폴백한다."""
    try:
        article = calc.get("article_content") or ""
        faq = calc.get("faq")
        if isinstance(faq, str):
            try:
                faq = json.loads(faq)
            except (ValueError, TypeError):
                faq = []
        if not isinstance(faq, list):
            faq = []
        from content.calculator.example_builder import build_example_context
        try:
            example_context = build_example_context(calc)
        except Exception:
            example_context = None
        from content.calculator.writer import build_content_observation
        obs = build_content_observation(calc, article, faq, example_context)
        if not isinstance(obs, dict):
            return None
        fp = obs.get("input_fingerprint")
        if not isinstance(fp, dict):
            return None
        from modules.content_gate import fingerprint as FP
        h = FP.input_fp_hash(fp)
        return h if isinstance(h, str) else None
    except Exception:
        return None


def _persist_content_gate_run(slug: str, content_verdict, cfg: dict | None = None) -> None:
    """관찰 결과를 content_gate_runs에 append-only로 저장한다(W5 wiring, best-effort).
    writer는 호출하지 않는다. DB가 없거나 저장 실패해도 생성·저장 흐름을 막지 않는다."""
    # Config-gated: 운영 DB 쓰기는 설정에서 명시적으로 켠 경우에만 수행한다.
    # (테스트/기본 환경에서는 꺼져 있어 conftest 운영 DB 가드를 회피한다.)
    persist_enabled = False
    try:
        if isinstance(cfg, dict):
            persist_enabled = bool(cfg.get("content_gate_persist_runs", False))
        else:
            from modules.config_loader import load_config
            persist_enabled = bool(load_config().get("content_gate_persist_runs", False))
    except Exception:
        persist_enabled = False
    if not persist_enabled:
        return
    try:
        if not isinstance(content_verdict, dict) or content_verdict.get("mode") != "observe":
            return
        from pathlib import Path
        db_path = None
        if isinstance(cfg, dict):
            db_path = cfg.get("db_path")
        if not db_path:
            db_path = "data/blog_auto.db"
        if not Path(db_path).exists():
            return
        from modules.content_gate import storage as CGS
        run_row = CGS.run_from_observation(content_verdict, slug=slug)
        CGS.write_run(db_path, run_row)
    except Exception:
        pass


def seed_content_gate_initial_runs(cfg: dict | None = None, *, force: bool = False) -> int:
    """기존 계산기들의 초기 content_gate_runs 행을 1회 시드한다(append-only, 멱등).
    이미 해당 slug의 run이 존재하면 건너뛴다. 운영자 명시 호출 전용이며,
    force=True이면 config flag와 무관하게 저장한다. 반환: 새로 시드된 run 수."""
    if cfg is None:
        from modules.config_loader import load_config
        cfg = load_config()
    # force flag actually gates writes: unless force, respect content_gate_persist_runs (default False).
    if not force:
        _persist_enabled = False
        try:
            if isinstance(cfg, dict):
                _persist_enabled = bool(cfg.get("content_gate_persist_runs", False))
            else:
                from modules.config_loader import load_config as _lc
                _persist_enabled = bool(_lc().get("content_gate_persist_runs", False))
        except Exception:
            _persist_enabled = False
        if not _persist_enabled:
            return 0
    try:
        from adapters.db.factory import get_db_adapter
        from repositories.calculator_repository import CalculatorRepository
        from modules.content_gate import storage as CGS
        db = get_db_adapter(cfg)
        repo = CalculatorRepository(db)
        calcs = repo.get_all()
        # resolve db path once from the adapter
        db_path = getattr(db, "_path", None)
        if db_path is None and isinstance(cfg, dict):
            db_path = cfg.get("db_path") or cfg.get("SQLITE_PATH")
        if not db_path:
            db_path = "data/blog_auto.db"
        db_path = str(db_path)
    except Exception:
        return 0
    count = 0
    for calc in calcs:
        slug = calc.get("slug")
        if not slug:
            continue
        try:
            existing = CGS.get_runs(db_path, slug)
        except Exception:
            existing = []
        if existing:
            continue
        # compute observation (read-only)
        try:
            article = calc.get("article_content") or ""
            faq = calc.get("faq")
            if isinstance(faq, str):
                try:
                    faq = json.loads(faq)
                except (ValueError, TypeError):
                    faq = []
            if not isinstance(faq, list):
                faq = []
            from content.calculator.example_builder import build_example_context
            try:
                example_context = build_example_context(calc)
            except Exception:
                example_context = None
            from content.calculator.writer import build_content_observation
            obs = build_content_observation(calc, article, faq, example_context)
            if not isinstance(obs, dict):
                continue
        except Exception:
            continue
        # persist
        try:
            run_row = CGS.run_from_observation(obs, slug=slug)
            CGS.write_run(db_path, run_row)
            count += 1
        except Exception:
            continue
    return count


def get_calculator_checklist(slug: str) -> dict:
    """dashboard.py:1532의 AF_CM.get_af_checklist() 호출과 동일하다. 새 계산/
    집계 로직을 만들지 않는다 — critical/advisory 분류나 완료 개수 집계는
    프런트엔드가 items를 그대로 받아 계산한다(dashboard.py:1536-1538과 동일한
    책임 분리)."""
    from modules import app_factory

    _get_calc_or_raise(slug)
    return {"slug": slug, "items": app_factory.get_af_checklist(slug)}


def update_calculator_checklist(slug: str, items: list, actor_id: str) -> dict:
    """dashboard.py:1543-1591 체크박스 토글 로직과 동일한 갱신 규칙을 그대로
    재현한다: checked 값이 실제로 바뀐 항목만 checked_by/checked_at을 갱신하고
    (dashboard.py:1554-1562), label/severity/display_value/auto_source 등
    나머지 필드는 절대 건드리지 않는다. 실제 파일 읽기/쓰기/invalidate는 전부
    modules.app_factory.save_af_checklist()에 위임 — 여기서 Registry를 직접
    읽거나 쓰지 않는다."""
    from datetime import datetime, timezone
    from modules import app_factory

    # CQ05-E1: 읽기(get_af_checklist)→수정→쓰기를 한 잠금 구간으로 묶어 다른 _af.yaml 쓰기와 엇갈리지 않게 한다.
    with app_factory._SAVE_APP_LOCK:
        _get_calc_or_raise(slug)
        current = app_factory.get_af_checklist(slug)
        by_id = {i.get("id"): i for i in current}

        unknown = [i["id"] for i in items if i.get("id") not in by_id]
        if unknown:
            raise CalculatorChecklistError(f"알 수 없는 체크리스트 항목 id: {unknown}")

        for patch_item in items:
            target = by_id[patch_item["id"]]
            new_checked = bool(patch_item["checked"])
            if bool(target.get("checked")) != new_checked:
                target["checked"] = new_checked
                target["checked_by"] = actor_id if new_checked else None
                target["checked_at"] = (
                    datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if new_checked else None
                )

        try:
            app_factory.save_af_checklist(slug, current)
        except (ValueError, RuntimeError, OSError) as e:
            raise CalculatorChecklistError(str(e))

    return {"slug": slug, "items": current}


class CalculatorReviewActionError(Exception):
    """CQ05-B3 formula 재확정·체크리스트 재생성 거부. code는 라우터가 fail(code)로 그대로 쓴다."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _require_af_hold_entry(slug: str, v3_reg: dict) -> dict:
    entry = v3_reg.get(slug) or {}
    if entry.get("source") != "app_factory":
        raise CalculatorReviewActionError("NOT_APP_FACTORY", "App Factory 계산기만 대상입니다.")
    if entry.get("status") != "HOLD":
        raise CalculatorReviewActionError("NOT_HOLD", "HOLD 상태 계산기만 대상입니다(READY 엔트리는 변경하지 않음).")
    return entry


def confirm_calculator_formula(slug: str, formula_sha256: str, actor_id: str, auth_mode: str) -> dict:
    """CQ05-B3: 저장된 Mode A 계산기의 현재 formula를 운영자가 다시 확정한다.
    요청자는 자신이 확인한 formula의 sha256을 보내고, 서버가 DB의 현재 formula 해시·재검증과 대조한다.
    확정은 사람이 formula를 확인했다는 기록일 뿐 계산 정확성 검증(GT·parity)이 아니다."""
    from datetime import datetime, timezone
    from modules import app_factory, formula_engine

    if not isinstance(formula_sha256, str) or not _re.fullmatch(r"[0-9a-f]{64}", formula_sha256):
        raise CalculatorReviewActionError("CONFIRMATION_INVALID", "formula_sha256 형식이 올바르지 않습니다.")
    with app_factory._SAVE_APP_LOCK:
        calc, v3_reg, _cfg = _get_calc_or_raise(slug)
        entry = _require_af_hold_entry(slug, v3_reg)
        formula = calc.get("formula")
        if not app_factory.formula_confirmation_required(slug, entry, formula):
            raise CalculatorReviewActionError(
                "NOT_APPLICABLE", "formula가 있는 Mode A 계산기만 재확정 대상입니다(Mode B·날짜형·코드형 제외).")
        current_sha = app_factory.formula_sha256(formula)
        if formula_sha256 != current_sha:
            raise CalculatorReviewActionError(
                "FORMULA_MISMATCH", "확인한 formula가 현재 저장된 formula와 다릅니다. 다시 조회한 뒤 확정하세요.")
        if app_factory.formula_confirmation_valid(entry.get("formula_confirmation"), formula):
            return {"ok": True, "slug": slug, "changed": False, "confirmation": entry["formula_confirmation"],
                    "message": "✅ 이미 현재 formula로 확정되어 있습니다(변경 없음)."}
        input_schema = _parse_json_field(calc.get("input_schema"), {})
        valid, vmsg = formula_engine.validate_formula(formula, input_schema, slug=slug)
        if not valid:
            raise CalculatorReviewActionError("FORMULA_INVALID", f"서버 formula 재검증 실패: {vmsg}")
        confirmation = {
            "status": "operator_confirmed",
            "method": "saved_formula_confirm",
            "formula_sha256": current_sha,
            "confirmed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "confirmed_by": str(actor_id),
            "auth_mode": str(auth_mode),
        }
        try:
            app_factory.set_formula_confirmation(slug, confirmation)
        except (ValueError, RuntimeError, OSError) as e:
            raise CalculatorReviewActionError("WRITE_FAILED", f"확정 이력을 기록하지 못했습니다: {e}")
    return {"ok": True, "slug": slug, "changed": True, "confirmation": confirmation,
            "message": "✅ formula 운영자 재확정 완료(계산 정확성 검증은 별도 Gate)."}


def regenerate_calculator_checklist(slug: str, actor_id: str) -> dict:
    """CQ05-B3: 체크리스트가 비어 있는 HOLD 엔트리에만 저장 경로와 같은 규칙(extract_checklist)으로
    검토 체크리스트를 만든다. 기존 항목이 하나라도 있으면 덮어쓰지 않고 거부한다."""
    from modules import app_factory
    from modules.review_center import extract_checklist

    with app_factory._SAVE_APP_LOCK:
        calc, v3_reg, _cfg = _get_calc_or_raise(slug)
        entry = _require_af_hold_entry(slug, v3_reg)
        if entry.get("review_checklist"):
            raise CalculatorReviewActionError(
                "CHECKLIST_EXISTS", "기존 체크리스트가 있어 재생성하지 않습니다(기존 항목 보존).")
        app = {
            "slug": slug, "name": calc.get("name", ""), "category": calc.get("category", ""),
            "formula": calc.get("formula"), "input_schema": _parse_json_field(calc.get("input_schema"), {}),
            "output_schema": _parse_json_field(calc.get("output_schema"), {}),
            "labels": _parse_json_field(calc.get("labels"), {}), "seo_desc": calc.get("seo_desc", ""),
            "compute_type": entry.get("compute_type"), "legal_refs": list(entry.get("legal_refs") or []),
            "compute_rules": entry.get("compute_rules") or {},
        }
        tier = entry.get("tier")
        tier_str = f"Tier{tier}-A" if tier == 2 else "Tier1"          # 저장 경로(_save_app_locked)와 같은 규칙
        checklist = extract_checklist(app, tier=tier_str, category=app["category"])
        if not checklist:
            raise CalculatorReviewActionError("CHECKLIST_EMPTY", "생성된 체크리스트 항목이 없어 기록하지 않았습니다.")
        try:
            app_factory.save_af_checklist(slug, checklist)
        except (ValueError, RuntimeError, OSError) as e:
            raise CalculatorReviewActionError("WRITE_FAILED", f"체크리스트를 기록하지 못했습니다: {e}")
    return {"ok": True, "slug": slug, "items": checklist, "generated_by": str(actor_id),
            "message": f"✅ 검토 체크리스트 {len(checklist)}개 항목 생성(모두 미체크)."}


def get_calculator_status(slug: str) -> dict:
    calc, v3_reg, cfg = _get_calc_or_raise(slug)
    v3e = v3_reg.get(slug) or {}
    is_hold = v3e.get("source") == "app_factory" and v3e.get("status") == "HOLD"
    snapshot = read_site_snapshot(cfg, calc)

    return {
        "db_status": calc.get("status", ""),
        "registry_status": v3e.get("status"),
        "is_legal_hold": is_hold,
        "tier": v3e.get("tier"),
        "has_content": bool(calc.get("article_content")),
        "has_static_site": bool(snapshot),
        "static_files": sorted(snapshot.keys()),
        "published_url": calc.get("published_url", ""),
        "is_deployed": bool(calc.get("published_url")),
    }


class CalculatorGenerateBusyError(Exception):
    """GenerationJobStore가 이미 다른 생성 작업을 실행 중이라 이번 요청을
    거부한 경우(STEP 4-H-4에서 확정한 max_concurrent=1 정책 — 큐잉하지 않고
    즉시 거부). 라우터에서 409로 매핑한다."""


def submit_calculator_generation(
    name: str, category: str, description: str, tier: int, slug: str | None,
) -> dict:
    """dashboard.py '🏭 자동 생성'(Mode A) 버튼과 동일하게 modules.app_factory의
    generate_app()/save_app()을 순서대로, 변경 없이 그대로 호출하는 target을
    api.services.generation_job_store.GenerationJobStore에 제출한다(STEP 4-H-4에서
    확정한 Job 구조/동시성 정책을 그대로 재사용 — 새로 설계하지 않음).

    실제 생성/저장은 백그라운드 스레드에서 실행된다. cfg(비밀 정보 포함)는 이
    함수의 클로저(target) 안에서만 존재하며 Job 객체·API 응답 어디에도 저장되지
    않는다 — Job.result에는 slug/name/message만 담는다(§4/§6).

    ── STEP 4-H-7: Formula Hard Gate ────────────────────────────────────
    generate_app()은 내부적으로 이미 modules.formula_engine.validate_formula()를
    호출해(_suggest_spec()) 결과를 app["_formula_valid"]/app["_formula_msg"]에
    담아 반환한다. dashboard.py의 Mode A 수동 저장 경로는 이 값을 화면에 경고로만
    보여주고 사람이 판단해 저장 버튼을 누르지만(운영자 검토 존재), 이 자동 API
    경로에는 사람이 없어 그 경고가 아무 효과도 없었다 — 검증되지 않은 formula가
    그대로 save_app()까지 통과할 수 있었다(STEP 4-H-7에서 발견). 새 validator를
    만들지 않고, 이미 계산된 이 플래그를 여기서 그대로 확인해 실패 시 저장 자체를
    막는다. save_app()이 (False, msg)를 반환하면(실패) target이 RuntimeError(msg)를
    던져 GenerationJobStore가 이를 status=failed로 기록하게 한다 — save_app() 자체의
    로직(락, 고아 자동정리 등)은 전혀 건드리지 않는다.

    ── P0-1: HTML/JS 생성 완결성 검증 게이트 ────────────────────────────
    generate_app()의 "code"(HTML) 단계가 AI 응답 토큰 한도 부근에서 잘려도
    Formula Hard Gate는 formula만 검사하므로 통과할 수 있었다 — 실측(React
    수동 생성 E2E)으로 이 상태의 HTML이 save_app()까지 도달함을 확인했다.
    modules.review_center.validate_html_js_completeness()(신규, pre_build_qa()와
    동일한 step/label/passed/skipped/detail 리스트 반환)를 Formula Hard Gate
    바로 뒤·save_app() 호출 직전에 추가해 동일한 방식(RuntimeError→Job
    status=failed)으로 차단한다. 이 함수가 검사하는 대상은 generate_app()이
    만든 raw AI HTML(app["html"])이며, app_generator.generate_calculator()가
    배포용으로 별도로 만드는 템플릿 HTML과는 다른 대상이다 — 혼동하지 않는다.
    """
    from modules.config_loader import load_config
    from modules import app_factory
    from modules.review_center import validate_html_js_completeness
    from api.services.generation_job_store import get_job_store

    def _target() -> dict:
        cfg = load_config()
        app = app_factory.generate_app(cfg, name, category=category, desc=description, tier=tier)
        if not app.get("_formula_valid", True):
            raise RuntimeError(f"formula 검증 실패: {app.get('_formula_msg', '')}")
        _html_ok, _html_msg, _html_steps = validate_html_js_completeness(app.get("html", ""))
        if not _html_ok:
            raise RuntimeError(_html_msg)
        ok, msg = app_factory.save_app(cfg, app, slug=slug)
        if not ok:
            raise RuntimeError(msg)
        resolved_slug = (slug or "").strip().lower() or app_factory._slug(name)

        # 저장 직후 기존 build_calculator()로 _site/{slug}/ 스냅샷까지 자동 생성한다.
        # 계산기는 이미 DB/Registry에 저장됐으므로 Build 결과와 무관하게 Job은
        # succeeded로 두고 result["build"]에만 기록한다(실패를 Job failed로 올리면
        # 재생성 시도 → 중복 slug 차단). 재시도/rollback/정리는 하지 않는다.
        # Human Approval과 Deploy는 여기서 호출하지 않는다(사람이 별도로 수행).
        from modules.site_snapshot import SiteWriteFrozenError
        try:
            b = build_calculator(resolved_slug)
            build = {"ok": bool(b.get("ok")), "stage": b.get("stage"),
                     "message": b.get("message"), "snapshot_dir": b.get("snapshot_dir")}
        except CalculatorNotFound as e:
            build = {"ok": False, "stage": "registry",
                     "message": f"Build 대상 조회 실패(v3 Registry/DB): {e}", "snapshot_dir": None}
        except SiteWriteFrozenError as e:
            # 배포 동결로 _site 스냅샷 쓰기만 차단됨 — 저장은 끝났으므로 다른 Build 차단과
            # 같이 Job은 succeeded, 차단 사유는 build(stage="freeze")에만 기록한다.
            build = {"ok": False, "stage": "freeze", "message": str(e), "snapshot_dir": None}
        except StorageUnavailableError:
            # D3 P0: 저장은 끝났고 Build 대상 조회만 저장소 장애로 실패 — Job 상태 계약
            # (queued/running/succeeded/failed)은 늘리지 않고 저장 결과와 Build 결과를 분리한다.
            build = _storage_unavailable_build()
        build_note = "🧮 Build 완료" if build["ok"] else f"🧮 Build 미완료({build['stage']})"
        return {"slug": resolved_slug, "name": name, "message": f"{msg} | {build_note}",
                "build": build, "saved": True}

    store = get_job_store()
    accepted, message, job_id = store.submit(name, _target)
    if not accepted:
        raise CalculatorGenerateBusyError(message)
    job = store.get(job_id)
    return job.to_public_dict()


def get_calculator_generation_job(job_id: str) -> dict:
    """POST /api/calculators/generate가 만든 Job의 현재 상태를 조회한다.
    존재하지 않는 job_id는 CalculatorNotFound로 통일해 라우터가 404로 매핑하게 한다."""
    from api.services.generation_job_store import get_job_store

    job = get_job_store().get(job_id)
    if job is None:
        raise CalculatorNotFound(job_id)
    return job.to_public_dict()


# ── CALCMATE-REMAINING-MIGRATION-SMALL-GAPS-02: Mode A 생성 → 검토 → 저장/폐기 ──
# dashboard.py "🏭 자동 생성"은 generate_app() 결과를 session_state에 두고 운영자가
# 검토한 뒤 "💾 calculators + app_templates 저장"(save_app) 또는 "🗑️ 생성 결과
# 폐기 & 초기화"를 눌렀다. 위 submit_calculator_generation()(생성+저장 일괄, 기존
# /generate 계약)은 그대로 두고, Mode B(submit_contract_generation/save)와 같은
# Job 분리 패턴으로 이 2단계 흐름을 별도로 제공한다. preview Job은
# slug_or_name이 "preview:"로 시작하는 것으로 구분한다.
#
# 원본과의 차이(의도적): 원본은 formula 검증 실패 시 경고만 하고 저장을 허용했지만,
# 저장 단계에서 기존 FastAPI 안전장치(STEP 4-H-7 Formula Hard Gate, P0-1 HTML
# 완결성 검사)를 그대로 적용해 차단한다.

_PREVIEW_PREFIX = "preview:"
_SLUG_RE = r"^[a-z0-9][a-z0-9-]*$"


class CalculatorPreviewError(Exception):
    """preview Job이 저장/폐기 가능한 상태가 아님(실행 중, preview 아님, 이미 저장됨)."""


def _preview_job(job_id: str):
    from api.services.generation_job_store import get_job_store
    job = get_job_store().get(job_id)
    if job is None:
        raise CalculatorNotFound(job_id)
    if not str(job.slug_or_name).startswith(_PREVIEW_PREFIX):
        raise CalculatorPreviewError("Mode A preview 작업이 아닙니다.")
    return job


def submit_calculator_preview_generation(name: str, category: str, description: str, tier: int) -> dict:
    """generate_app()만 백그라운드 Job으로 실행한다. 저장/Build/Deploy/DB·Registry
    쓰기는 하지 않는다 — 결과는 in-memory Job result에만 남는다."""
    from modules import app_factory
    from modules.review_center import validate_html_js_completeness
    from modules.slug_generator import generate_slug
    from api.services.generation_job_store import get_job_store

    def _target() -> dict:
        cfg = load_config()
        app = app_factory.generate_app(cfg, name, category=category, desc=description, tier=tier)
        html_ok, html_msg, _ = validate_html_js_completeness(app.get("html", ""))
        return {
            "mode": "A_preview",
            "saved": False,
            "name": name,
            "category": category,
            "tier": app.get("tier", tier),
            "suggested_slug": generate_slug(app.get("name") or name),
            "formula_valid": app.get("_formula_valid", True),
            "formula_msg": app.get("_formula_msg", ""),
            "html_complete": html_ok,
            "html_msg": html_msg,
            "tokens": app.get("_tokens"),
            "steps": app.get("_steps", []),
            "calculator_type": app.get("calculator_type"),
            "formula": app.get("formula"),
            "seo_title": app.get("seo_title", ""),
            "input_schema": app.get("input_schema", {}),
            "output_schema": app.get("output_schema", {}),
            "faq": app.get("faq", []),
            "blog_draft": app.get("blog_draft", ""),
            "html": app.get("html", ""),
            "html_length": len(app.get("html", "") or ""),
            "app": app,   # 저장 단계(save_calculator_preview)에서만 사용
        }

    store = get_job_store()
    accepted, message, job_id = store.submit(f"{_PREVIEW_PREFIX}{name}", _target)
    if not accepted:
        raise CalculatorGenerateBusyError(message)
    return store.get(job_id).to_public_dict()


_PREVIEW_SAVE_LOCK = threading.Lock()


def save_calculator_preview(job_id: str, slug: str) -> dict:
    """preview Job의 생성물을 저장한다. 저장 직전에 Formula Hard Gate, HTML 완결성,
    slug 형식, slug 중복을 다시 확인한 뒤 기존 save_app()을 그대로 호출하고,
    기존 Mode A(submit_calculator_generation)와 같이 build_calculator()까지 수행한다.
    저장에 성공하면 Job result에서 생성물을 제거하고 saved=True로 표시한다(재저장 방지)."""
    import re
    from modules import app_factory
    from modules.review_center import validate_html_js_completeness
    from api.services.generation_job_store import get_job_store

    clean_slug = str(slug or "").strip().lower()

    def _blocked(reason: str) -> dict:
        return {"ok": False, "slug": clean_slug, "message": None, "build": None, "blocked_reason": reason}

    with _PREVIEW_SAVE_LOCK:
        job = _preview_job(job_id)
        if job.status != "succeeded" or not job.result:
            return _blocked(f"생성 작업이 완료되지 않았습니다(상태: {job.status}).")
        if job.result.get("saved"):
            raise CalculatorPreviewError("이미 저장된 생성 결과입니다.")
        app = job.result.get("app")
        if not app:
            return _blocked("생성 결과를 찾을 수 없습니다.")
        if not re.match(_SLUG_RE, clean_slug):
            return _blocked("영문 slug를 입력하세요 — 소문자·숫자·하이픈만.")
        if not app.get("_formula_valid", True):
            return _blocked(f"formula 검증 실패: {app.get('_formula_msg', '')}")
        html_ok, html_msg, _ = validate_html_js_completeness(app.get("html", ""))
        if not html_ok:
            return _blocked(html_msg)
        conflict = check_contract_slug_conflict(clean_slug)
        if conflict["conflict"]:
            return _blocked(f"슬러그 중복: {conflict['message']}")

        cfg = load_config()
        ok_, msg = app_factory.save_app(cfg, app, slug=clean_slug)
        if not ok_:
            return _blocked(msg)

        public = {k: v for k, v in job.result.items() if k not in ("app", "html")}
        get_job_store().replace_result(job_id, {**public, "saved": True, "saved_slug": clean_slug})

    try:
        b = build_calculator(clean_slug)
        build = {"ok": bool(b.get("ok")), "stage": b.get("stage"),
                 "message": b.get("message"), "snapshot_dir": b.get("snapshot_dir")}
    except CalculatorNotFound as e:
        build = {"ok": False, "stage": "registry",
                 "message": f"Build 대상 조회 실패(v3 Registry/DB): {e}", "snapshot_dir": None}
    except StorageUnavailableError:
        # D3 P0: 저장은 이미 완료 — "변경 없음/재시도"로 안내하지 않는다.
        build = _storage_unavailable_build()
    build_note = "🧮 Build 완료" if build["ok"] else f"🧮 Build 미완료({build['stage']})"
    return {"ok": True, "slug": clean_slug, "message": f"{msg} | {build_note}",
            "build": build, "blocked_reason": None, "saved": True}


def discard_calculator_preview(job_id: str) -> dict:
    """preview Job만 in-memory store에서 제거한다(운영 데이터 무관). 실행 중/
    preview 아님/이미 저장됨/없음은 거부한다."""
    from api.services.generation_job_store import get_job_store

    job = _preview_job(job_id)
    if job.status in ("queued", "running"):
        raise CalculatorPreviewError(f"생성 작업이 아직 실행 중입니다(상태: {job.status}).")
    if job.result and job.result.get("saved"):
        raise CalculatorPreviewError("이미 저장된 생성 결과는 폐기할 수 없습니다.")
    if get_job_store().remove(job_id) is None:
        raise CalculatorPreviewError("폐기할 수 없는 상태입니다.")
    return {"discarded": True, "job_id": job_id}


def confirm_preview_formula(job_id: str, actor_id: str, auth_mode: str) -> dict:
    """CQ-05 Mode A: 미리보기 Job의 formula를 사람이 명시적으로 확정한다(A안).

    서버가 Job에 보관된 formula/input_schema로 validate_formula()를 다시 실행하고
    (generate_app()과 같은 인자, slug 미전달), 통과할 때만 Job result의 app에
    formula_status="operator_confirmed"와 확정 이력(formula_confirmation)을 기록한다.
    요청 body는 받지 않는다 — 클라이언트가 확정 상태를 주입할 수 없다. 저장 자체는
    기존 save_calculator_preview()→save_app() 게이트가 그대로 판정한다.
    확정은 사람이 formula를 확인했다는 기록일 뿐 계산 결과의 정확성 검증이 아니다(CQ-08)."""
    from datetime import datetime, timezone
    from modules import app_factory
    from modules.formula_engine import validate_formula
    from api.services.generation_job_store import get_job_store

    with _PREVIEW_SAVE_LOCK:   # 저장과 같은 잠금 — 확정·저장 경합 방지(확정은 save를 호출하지 않음)
        job = _preview_job(job_id)
        if job.status != "succeeded" or not job.result:
            raise CalculatorPreviewError(f"생성 작업이 완료되지 않았습니다(상태: {job.status}).")
        if job.result.get("saved"):
            raise CalculatorPreviewError("이미 저장된 생성 결과는 확정할 수 없습니다.")
        app = job.result.get("app")
        if not app:
            raise CalculatorPreviewError("생성 결과를 찾을 수 없습니다.")

        formula = app.get("formula")
        if formula is None or formula == "" or formula == {}:
            return {"ok": False, "formula_status": app.get("formula_status"), "validation": None,
                    "message": "formula가 비어 있어 확정할 대상이 없습니다."}

        digest = app_factory.formula_sha256(formula)
        current = app.get("formula_confirmation")
        if app.get("formula_status") == "operator_confirmed" and app_factory.formula_confirmation_valid(current, formula):
            return {"ok": True, "formula_status": "operator_confirmed", "confirmation": current,
                    "validation": {"valid": True, "message": "이미 확정됨"},
                    "message": "✅ 이미 확정된 formula입니다(변경 없음)."}

        if not app.get("_formula_valid", True):
            return {"ok": False, "formula_status": app.get("formula_status"),
                    "validation": {"valid": False, "message": app.get("_formula_msg", "")},
                    "message": "formula Hard Gate를 통과하지 못해 확정할 수 없습니다."}
        valid, vmsg = validate_formula(formula, app.get("input_schema", {}))
        if not valid:
            return {"ok": False, "formula_status": app.get("formula_status"),
                    "validation": {"valid": False, "message": vmsg},
                    "message": "서버 formula 재검증에 실패해 확정할 수 없습니다."}

        confirmation = {
            "status": "operator_confirmed",
            "method": "preview_confirm",
            "formula_sha256": digest,
            "confirmed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "confirmed_by": str(actor_id),
            "auth_mode": str(auth_mode),
        }
        new_app = {**app, "formula_status": "operator_confirmed", "formula_confirmation": confirmation}
        get_job_store().replace_result(job_id, {**job.result, "app": new_app,
                                                "formula_status": "operator_confirmed",
                                                "formula_confirmation": confirmation})
    return {"ok": True, "formula_status": "operator_confirmed", "confirmation": confirmation,
            "validation": {"valid": True, "message": vmsg},
            "message": "✅ Formula 운영자 확정 완료 — 저장할 수 있습니다(계산 결과 검증은 아님)."}


# ══════════════════════════════════════════════════════════════════════════
# P0-2: Build/Deploy — dashboard.py "🧮 계산기 관리" 탭의 "🧮 생성"→QA→"🚀 배포"
# 흐름과 동일한 함수를 재사용한다(modules/app_generator.py, modules/review_center.py,
# modules/github_deployer.py, modules/site_snapshot.py — 전부 기존 코드, 새 생성/QA/
# 배포 로직을 만들지 않음). Streamlit과 달리 여기서는 사람이 화면 사이를 오가며
# 상태를 유지할 수 없으므로(무상태 API), build_calculator()가 매 호출마다
# generate→HTML완결성(P0-1)→Formula→pre_build_qa를 전부 새로 실행해 항상 "지금
# DB 상태 기준" 결과를 반환한다 — 이전 호출의 스냅샷을 신뢰하지 않는다.
# ══════════════════════════════════════════════════════════════════════════

# CQ05 BUILD-GATE-SKIPPED-POLICY-01: SKIPPED는 PASS가 아니다(qa_steps의 passed=False는 그대로 보고).
# Build를 막지 않는 skip은 여기 등록된 (step, skip_reason)뿐이고, 그것도 아래 조건을 모두 만족할 때만이다.
# 그 외 FAILED·SKIPPED·사유 불명 결과는 전부 Build를 차단한다.
_NON_BLOCKING_SKIP_REASONS = frozenset({(8, "no_prior_snapshot")})


def _is_non_blocking_skip(step: dict, snapshot_dir_absent: bool) -> bool:
    """Step 8(직전 스냅샷 대비 요율 변경 감지)은 비교 대상이 없는 진짜 최초 Build에서만 비차단.
    스냅샷 디렉터리가 Build 시작 시점에 이미 있었다면(파일이 없거나 비어 있어도) 최초 Build가 아니다."""
    return (step.get("step") == 8 and step.get("skipped") is True and step.get("passed") is False
            and (step.get("step"), step.get("skip_reason")) in _NON_BLOCKING_SKIP_REASONS
            and snapshot_dir_absent is True)


def evaluate_build_qa_gate(qa_steps, snapshot_dir_absent: bool) -> tuple[bool, list]:
    """CQ-05 공통 Build QA 게이트 — 단일 Build(build_calculator)와 전체 재빌드(rebuild_site)가 같이 쓴다.
    통과는 ① 검증을 수행해 통과(passed is True, skipped is False) 또는 ② 사전 등록된 비차단 SKIPPED뿐.
    빈 목록·list 아님·dict 아닌 항목·미분류 SKIPPED·truthy 값은 차단(fail-closed).
    반환: (qa_ok, non_blocking_skips)"""
    qa_list = qa_steps if isinstance(qa_steps, list) else []
    non_blocking = [s for s in qa_list if isinstance(s, dict) and _is_non_blocking_skip(s, snapshot_dir_absent)]
    qa_ok = bool(qa_list) and all(
        isinstance(s, dict) and ((s.get("passed") is True and s.get("skipped") is False)
                                 or _is_non_blocking_skip(s, snapshot_dir_absent))
        for s in qa_list)
    return qa_ok, non_blocking


def build_calculator(slug: str) -> dict:
    """계산기 1건의 정적 웹앱(index.html/style.css/script.js)을 재생성하고,
    Formula Hard Gate + HTML/JS 완결성(P0-1) + 기존 pre_build_qa(10단계)를
    전부 통과한 경우에만 data/workspace/_site/{slug}/에 스냅샷을 쓴다.

    반환 dict의 "ok"가 False면 스냅샷은 쓰지 않는다(호출측은 성공으로
    간주하거나 DB/Registry를 변경하면 안 된다)."""
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    from modules import app_generator as AG
    from modules.review_center import validate_html_js_completeness, pre_build_qa
    from modules.site_snapshot import write_site_snapshot, site_slug_dir, with_script_version

    # 최초 Build 여부는 어떤 생성·쓰기보다 먼저, 디렉터리 존재로만 판정한다(경로 생성 없음).
    snapshot_dir_absent = not site_slug_dir(cfg, calc).exists()
    prev_files = read_site_snapshot(cfg, calc)
    try:
        files = with_script_version(AG.generate_calculator(calc, cfg), prev_files)
    except Exception as e:
        return {
            "ok": False, "slug": slug, "stage": "generate",
            "message": f"HTML/CSS/JS 생성 실패: {e}",
            "formula_valid": None, "formula_message": None,
            "html_completeness": None, "qa_steps": [], "non_blocking_skips": [], "snapshot_dir": None,
            "engine_parity": None,
        }

    formula_ok = bool(files.get("_formula_valid", True))
    formula_msg = files.get("_formula_msg", "")

    html_ok, html_msg, html_steps = validate_html_js_completeness(files.get("index.html", ""))

    qa_steps = pre_build_qa(calc, cfg, prev_files=prev_files, files=files)  # M4-c A: 스냅샷에 쓸 G1 을 그대로 QA
    # CQ05 D5 정합(M4C): 통과는 ① 검증을 수행해 통과(passed is True, skipped is False) 또는
    # ② 사전 등록된 비차단 SKIPPED(_NON_BLOCKING_SKIP_REASONS + 조건 일치)뿐. truthy·passed=True&skipped=True·
    # 미분류/사유 불명 SKIPPED·자료형 오류·결과 누락(빈 목록/list 아님/dict 아닌 항목)은 차단.
    qa_ok, non_blocking_skips = evaluate_build_qa_gate(qa_steps, snapshot_dir_absent)

    # CQ-07 ENFORCED: 방금 생성한 script.js를 등록된 GT와 비교한다. MISMATCH(등록된 GT가 있는 계산기)는
    # Build를 차단한다. UNDETERMINED(GT 미등록·환경 문제 등)는 차단하지 않는다(신규 계산기 우선 적용).
    try:
        from modules.engine_parity import run_engine_parity_advisory
        engine_parity = run_engine_parity_advisory(slug, files.get("script.js", ""))
    except Exception as e:  # noqa: BLE001
        engine_parity = {"mode": "ENFORCED", "blocking": False, "slug": slug, "status": "UNDETERMINED",
                         "reason": "PARITY_INTERNAL_ERROR", "detail": type(e).__name__}

    parity_blocks = (isinstance(engine_parity, dict) and engine_parity.get("status") == "MISMATCH"
                     and engine_parity.get("blocking") is True)
    all_ok = formula_ok and html_ok and qa_ok and not parity_blocks
    snapshot_dir = None
    template_sync_error = None
    snapshot_write_error = None
    if all_ok:
        from modules.app_factory import get_tier2b_spec, sync_tier2b_template_for_calc
        spec = get_tier2b_spec(slug)
        if spec and calc.get("template_id"):
            # 명시적 Build 경로에서만 DB 템플릿을 스펙의 원천 파일과 동기화한다.
            try:
                sync_tier2b_template_for_calc(spec, cfg, calc["template_id"])
            except Exception as e:
                all_ok = False
                template_sync_error = str(e)
        if all_ok:
            from modules.site_snapshot import SiteWriteFrozenError
            try:
                snapshot_dir = write_site_snapshot(cfg, calc, files)
            except SiteWriteFrozenError:
                raise
            except Exception as e:
                all_ok = False
                snapshot_write_error = str(e)

    if template_sync_error:
        _build_msg = f"❌ Build 차단 — DB 템플릿 동기화 실패: {template_sync_error}"
    elif snapshot_write_error:
        _build_msg = f"❌ Build 차단 — 사이트 스냅샷 쓰기 실패: {snapshot_write_error}"
    else:
        _build_msg = "✅ Build 완료" if all_ok else "❌ Build 차단 — 아래 검사 결과를 확인하세요"

    return {
        "ok": all_ok,
        "slug": slug,
        "stage": "build",
        "message": _build_msg,
        "formula_valid": formula_ok,
        "formula_message": formula_msg,
        "html_completeness": {"ok": html_ok, "message": html_msg, "steps": html_steps},
        "qa_ok": qa_ok,
        "qa_steps": qa_steps,
        "non_blocking_skips": non_blocking_skips,   # 감사용: 비차단 처리된 skip(여전히 passed=False)
        "snapshot_dir": snapshot_dir,
        "engine_parity": engine_parity,             # CQ-07 정답 비교. MISMATCH면 위에서 Build를 막는다
    }


def _snapshot_hash(files: dict) -> str:
    """스냅샷(index.html+style.css+script.js) 내용의 SHA-256 해시. Human Review
    Approval을 "지금 이 순간의 정확한 빌드 결과"에 귀속시키기 위한 식별자로 사용한다
    (신규 build_id/버전 스키마를 만들지 않고 기존 스냅샷 파일 내용만으로 계산)."""
    import hashlib
    combined = (files.get("index.html", "") or "") + (files.get("style.css", "") or "") + (files.get("script.js", "") or "")
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def get_calculator_review_status(slug: str) -> dict:
    """Human Review Approval 현재 상태를 조회한다. 승인은 "현재 스냅샷 해시"와
    정확히 일치할 때만 유효하다 — Build가 다시 실행되어 스냅샷 내용이 바뀌면
    (해시 불일치) 자동으로 무효화된다(재검수 필요)."""
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    files = read_site_snapshot(cfg, calc)
    has_snapshot = bool(files.get("index.html"))
    current_hash = _snapshot_hash(files) if has_snapshot else None

    from api.services.review_approval_store import get_review_approval_store
    appr = get_review_approval_store().get(slug)
    approved_for_current = bool(has_snapshot and appr and appr.snapshot_hash == current_hash)
    return {
        "slug": slug,
        "has_snapshot": has_snapshot,
        "approved": approved_for_current,
        "approved_by": appr.approved_by if (appr and approved_for_current) else None,
        "approved_at": appr.approved_at if (appr and approved_for_current) else None,
        # stale: 예전에 승인은 했었지만 이후 Build 결과가 달라져(재빌드) 그 승인이
        # 더 이상 현재 스냅샷에 대해 유효하지 않은 상태 — React가 "재검수 필요"로 구분 표시.
        "stale": bool(appr and not approved_for_current),
    }


def approve_calculator_review(slug: str, actor_id: str) -> dict:
    """dashboard.py "✅ 검수 승인" 버튼과 동일한 안전 의미: QA PASS 상태에서만
    승인 가능하다(QA 실패 시 검수 단계로 진행 불가 — dashboard.py:1772-1773).
    build_calculator()를 그대로 재사용해 승인 시점의 최신 스냅샷을 확정하고,
    그 스냅샷 내용의 해시를 승인에 귀속시킨다."""
    _get_calc_or_raise(slug)
    build_result = build_calculator(slug)
    if not build_result["ok"]:
        return {
            "ok": False, "slug": slug,
            "blocked_reason": "🔒 QA 실패 — 사람 검수 단계로 진행할 수 없습니다. Build 결과를 확인하세요.",
            "build_result": build_result,
        }

    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    files = read_site_snapshot(cfg, calc)
    snapshot_hash = _snapshot_hash(files)

    from api.services.review_approval_store import get_review_approval_store
    appr = get_review_approval_store().approve(slug, snapshot_hash, actor_id)
    return {
        "ok": True, "slug": slug, "approved_by": appr.approved_by, "approved_at": appr.approved_at,
        "build_result": build_result,
    }


def unapprove_calculator_review(slug: str) -> dict:
    """dashboard.py "↩️ 승인 취소" 버튼과 동일."""
    _get_calc_or_raise(slug)
    from api.services.review_approval_store import get_review_approval_store
    get_review_approval_store().unapprove(slug)
    return {"ok": True, "slug": slug}


def deploy_calculator(slug: str) -> dict:
    """빌드 게이트를 전부 통과한 경우에만 modules.github_deployer.deploy_app()을
    호출해 GitHub Pages에 배포한다. HOLD 상태 또는 needs_human_legal=true인
    계산기는 build_calculator()조차 호출하지 않고 즉시 차단한다(법적 미검증
    콘텐츠가 실수로도 배포되지 않도록 가장 먼저 확인).

    STEP S1: dashboard.py의 "👤 사람 검수" 단계(QA PASS 후 운영자가 명시적으로
    승인해야 배포 가능 — dashboard.py:1753-1796)가 React/FastAPI 경로에는 없어서
    Build 성공만으로 즉시 배포가 가능했던 안전 게이트 약화를 여기서 복원한다.
    HOLD/needs_human_legal 체크 및 build_calculator() 재사용 순서는 무변경."""
    # 배포 동결(DEPLOY-FREEZE B2): 어떤 조회·빌드보다 먼저 차단한다.
    from modules.deploy_freeze import is_frozen, FROZEN_MESSAGE
    if is_frozen():
        return {
            "ok": False, "slug": slug, "stage": "freeze",
            "blocked_reason": FROZEN_MESSAGE,
            "build_result": None, "published_url": None,
        }

    calc, v3_reg, cfg = _get_calc_or_raise(slug)

    # AP-3.9-B: master 직접 push 금지 — 빌드(_site 쓰기)보다 먼저 멈춘다.
    from modules import github_deployer as GH
    if not GH.DIRECT_PUSH_ALLOWED:
        return {
            "ok": False, "slug": slug, "stage": "policy",
            "blocked_reason": GH.DIRECT_PUSH_BLOCKED_MESSAGE,
            "build_result": None, "published_url": None,
        }

    v3e = v3_reg.get(slug) or {}

    is_hold = v3e.get("source") == "app_factory" and v3e.get("status") == "HOLD"
    if is_hold:
        return {
            "ok": False, "slug": slug, "stage": "gate",
            "blocked_reason": "🔒 HOLD 상태 — Legal Hold 검토 완료(READY 전환) 전에는 배포할 수 없습니다.",
            "build_result": None, "published_url": None,
        }

    # 법률 게이트: v3 legal_requirement가 명시돼 있으면 그 분류로, 없으면 기존 needs_human_legal 규칙.
    from modules.registry_loader import legal_gate
    legal_ok, legal_reason, legal_explicit = legal_gate(slug, gate="deploy", force=True)
    if not legal_ok:
        return {
            "ok": False, "slug": slug, "stage": "gate",
            "blocked_reason": (f"🔒 {legal_reason}" if legal_explicit
                               else "🔒 needs_human_legal=true — 법적 근거 검토가 아직 완료되지 않았습니다."),
            "build_result": None, "published_url": None,
        }

    # CQ-09: 성공한 Build 스냅샷이 없으면 배포 차단 (Build 먼저).
    from modules.app_factory import _has_successful_build
    if not _has_successful_build(slug):
        return {
            "ok": False, "slug": slug, "stage": "gate",
            "blocked_reason": "🔒 CQ-09: 성공한 Build 스냅샷이 없습니다 — Build를 먼저 실행하세요.",
            "build_result": None, "published_url": None,
        }

    build_result = build_calculator(slug)
    if not build_result["ok"]:
        return {
            "ok": False, "slug": slug, "stage": "build",
            "blocked_reason": "🔒 Build 실패 — 배포 전 검증(Formula/HTML완결성/QA)을 통과하지 못했습니다.",
            "build_result": build_result, "published_url": None,
        }

    # AP-2.5: UNDETERMINED 엔진 패리티(GT 미등록 또는 환경 문제)는 배포를 차단한다.
    _parity = build_result.get("engine_parity") if isinstance(build_result, dict) else None
    if isinstance(_parity, dict) and _parity.get("status") == "UNDETERMINED":
        _reason = _parity.get("reason") or ""
        _env_reasons = {"NODE_UNAVAILABLE", "NODE_TIMEOUT", "NODE_NONZERO_EXIT",
                        "RESULT_MARKER_MISSING", "RESULT_PARSE_ERROR",
                        "RESULT_COUNT_MISMATCH", "PARITY_INTERNAL_ERROR"}
        if _reason in _env_reasons:
            _blocked = (f"🔒 HOLD 유지 — 환경 문제로 엔진 패리티를 검증할 수 없습니다 ({_reason}).")
        else:
            _blocked = (f"🔒 엔진 패리티 UNDETERMINED — GT/검증이 완료되지 않아 배포할 수 없습니다 ({_reason}).")
        return {
            "ok": False, "slug": slug, "stage": "parity",
            "blocked_reason": _blocked,
            "build_result": build_result, "published_url": None,
        }

    # Human Review Approval — 클라이언트가 보내는 값을 신뢰하지 않고, 서버가 기억하는
    # 승인이 "방금 확정한 이 스냅샷"과 정확히 일치하는지 재확인한다.
    files_for_review = read_site_snapshot(cfg, calc)
    current_hash = _snapshot_hash(files_for_review)
    from api.services.review_approval_store import get_review_approval_store
    if not get_review_approval_store().is_approved_for(slug, current_hash):
        return {
            "ok": False, "slug": slug, "stage": "review",
            "blocked_reason": "🔒 사람 검수 승인이 필요합니다 — 검수 승인 후 다시 시도하세요"
                               "(직전 승인 이후 Build 결과가 변경되었다면 재승인이 필요합니다).",
            "build_result": build_result, "published_url": None,
        }

    files = read_site_snapshot(cfg, calc)
    deploy_ok, deploy_result = GH.deploy_app(
        cfg, files, repo=cfg.get("GITHUB_REPO", "salarymate-calculators"), subdir=slug,
    )
    if deploy_ok:
        repo, _cfg2 = _repo_and_cfg()
        repo.publish(calc.get("id"), deploy_result)
        return {
            "ok": True, "slug": slug, "stage": "deploy",
            "message": f"✅ 배포 완료: {deploy_result}",
            "build_result": build_result, "published_url": deploy_result,
        }
    return {
        "ok": False, "slug": slug, "stage": "deploy",
        "blocked_reason": f"❌ 배포 실패: {deploy_result}",
        "build_result": build_result, "published_url": None,
    }


def preview_calculator(slug: str) -> dict:
    """data/workspace/_site/{slug}/에 build_calculator()가 실제로 쓴 확정 스냅샷을
    dashboard.py "🔎 앱 미리보기"와 동일한 modules.app_generator.render_inline_calculator()
    로 자체완결 HTML(CSS/JS 인라인)로 변환한다.

    write_site_snapshot()은 build_calculator()의 all_ok=True 분기에서만 호출되므로,
    스냅샷 파일 존재 자체가 "마지막으로 성공한 Build 결과"를 의미한다 — Streamlit
    미리보기(session_state의 QA-미검증 결과도 그대로 보여줌)보다 엄격하게, 실제
    QA를 통과한 산출물만 미리보기 가능으로 표시한다. Preview는 재생성을 수행하지
    않는다(그건 Build 버튼의 역할) — 순수 조회."""
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    files = read_site_snapshot(cfg, calc)

    if not files.get("index.html"):
        return {
            "slug": slug, "previewable": False, "build_status": "not_built",
            "message": "빌드 결과가 없습니다 — 먼저 🧮 Build를 실행하세요.",
            "html": None,
        }

    from modules.app_generator import render_inline_calculator
    try:
        fragment = render_inline_calculator(files)
    except Exception as e:
        return {
            "slug": slug, "previewable": False, "build_status": "render_error",
            "message": f"미리보기 렌더링 실패: {e}",
            "html": None,
        }

    html = (
        '<!doctype html><html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"</head><body>{fragment}</body></html>"
    )
    return {
        "slug": slug, "previewable": True, "build_status": "built",
        "message": "✅ 미리보기 가능",
        "html": html,
    }


# ═══════════════════════════════════════════════════════════════════════════
# P0-4: 콘텐츠 생성(SEO/FAQ/본문/이미지/전체) — React/FastAPI 이관
#
# dashboard.py "🤖 AI 자동 생성" 4개 개별 버튼 + "⚡ 전체 자동생성" 버튼과 동일한
# 생성기(modules.calculator_seo_generator/calculator_faq_generator/
# content.calculator.writer/modules.calculator_image_prompt_generator)를 재사용한다.
#
# 레거시(dashboard.py)와의 의도적 차이(운영 안전성 우선, 기존 동작을 그대로 복사하지
# 않음):
#   1) 개별 4개 버튼은 QA 없이 곧바로 repo.update_generated()를 호출했다 — 여기서는
#      modules.content_qa.run_generation_qa()(빈 콘텐츠/mock 시그니처/cross-calculator
#      contamination)를 모든 endpoint에서 저장 전 게이트로 강제한다.
#   2) "⚡ 전체 자동생성"(auto_generate_all)은 AI Review가 NEEDS_REVIEW여도 항상
#      저장했다 — 여기서는 review_status가 AUTO_APPROVED/AUTO_REWRITTEN일 때만 저장한다.
#   3) 본문(article)의 G-LEGAL-CURRENT는 레거시에서 비차단 warning이었다 — 본문의
#      법적 민감도를 고려해 여기서는 저장 차단 조건으로 승격한다.
#   4) Golden10 보호는 레거시에서 4개 개별 버튼에만 적용되고 있었다(STEP 28-222 주석
#      참고) — 여기서는 5개 endpoint(SEO/FAQ/본문/이미지/전체) 전부에 동일하게 적용한다.
# ═══════════════════════════════════════════════════════════════════════════

def _content_generation_blocked_reason(slug: str) -> str | None:
    """Golden10 보호 콘텐츠는 생성 자체를 시작하지 않는다(레거시 dashboard.py와 동일 정책)."""
    from content.blog import is_golden10
    if is_golden10(slug):
        return "🔒 Golden10 보호 콘텐츠 — 콘텐츠 자동 생성/저장이 차단되었습니다."
    return None


def _other_calculator_names(exclude_slug: str) -> list:
    """cross-calculator contamination 검사용 — Registry v3에 등록된 다른 계산기 이름 목록."""
    repo, _cfg = _repo_and_cfg()
    v3_reg = _registry()
    return [
        c.get("name", "") for c in repo.get_all()
        if c.get("slug") in v3_reg and c.get("slug") != exclude_slug and c.get("name")
    ]


def generate_calculator_content_seo(slug: str) -> dict:
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules import calculator_seo_generator as SEOG
    try:
        seo = {"seo_title": SEOG.generate_seo_title(cfg, calc),
               "seo_description": SEOG.generate_meta_description(cfg, calc)}
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"SEO 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(calc, seo=seo, other_calc_names=_other_calculator_names(slug))
    result = {
        "ok": True, "slug": slug, "saved": False,
        "blocked_reason": None if qa_ok else "QA 실패 — 저장하지 않음(아래 실패 목록 확인)",
        "qa": {"ok": qa_ok, "failed": qa_fails},
        "content": seo,
    }
    if qa_ok:
        repo, _cfg2 = _repo_and_cfg()
        repo.update_generated(calc["id"], seo)
        result["saved"] = True
    return result


def generate_calculator_content_faq(slug: str) -> dict:
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "content": None}

    # S6-4: FAQ 단독 생성에도 검증 예시를 전달한다. 예시 생성 실패는 생성 실패로 처리한다.
    from content.calculator.example_builder import build_example_context
    try:
        example_context = build_example_context(calc)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"예시 데이터 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.calculator_faq_generator import generate_faq
    # provider 미등록 slug(None)는 기존 호출과 똑같이 인자를 넘기지 않는다(기본값도 None).
    context_kw = {"example_context": example_context} if example_context is not None else {}
    try:
        faq = generate_faq(cfg, calc, **context_kw)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"FAQ 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(calc, faq=faq, other_calc_names=_other_calculator_names(slug))
    example_fails = _example_fails(calc, calc.get("article_content") or "", faq, cfg)
    qa_ok, qa_fails = qa_ok and not example_fails, qa_fails + example_fails
    result = {
        "ok": True, "slug": slug, "saved": False,
        "blocked_reason": None if qa_ok else "QA 실패 — 저장하지 않음(아래 실패 목록 확인)",
        "qa": {"ok": qa_ok, "failed": qa_fails},
        "content": {"faq": faq},
    }
    if qa_ok:
        repo, _cfg2 = _repo_and_cfg()
        repo.update_generated(calc["id"], {"faq": json.dumps(faq, ensure_ascii=False)})
        result["saved"] = True
    return result


def _example_fails(calc, article, faq, cfg) -> list:
    """AP-8.3(CQ-20): 예시 파일이 있는 계산기는 본문 예시가 계산 결과와 같아야 저장한다."""
    from modules.content_examples import save_problem
    problem = save_problem(calc, article, faq, cfg)
    return [{"gate": "CONTENT-EXAMPLES", "grade": "error", "detail": problem}] if problem else []


def generate_calculator_content_body(slug: str) -> dict:
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "content": None}

    from content.calculator.writer import generate_article, build_content_observation
    # CQ24-D3 W3: 검증 예시를 본문 생성에 전달한다. 예시 생성 실패(예: 기준값 누락)는 생성 실패로 처리한다.
    from content.calculator.example_builder import build_example_context
    try:
        example_context = build_example_context(calc)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"예시 데이터 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}
    try:
        from modules.law_ssot import get_ssot_prompt_block
        law_block = get_ssot_prompt_block(slug)
    except Exception:
        law_block = ""
    try:
        article = generate_article(cfg, calc, law_ssot_block=law_block, example_context=example_context)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"본문 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(
        calc, article=article, other_calc_names=_other_calculator_names(slug), require_article=True)

    from modules.content_integrity import check_g_legal_current
    try:
        legal_fails = check_g_legal_current(article, slug)
    except Exception as e:
        legal_fails = [{"gate": "G-LEGAL-CURRENT", "grade": "error", "detail": f"게이트 실행 오류: {e}"}]

    all_fails = qa_fails + legal_fails + _example_fails(calc, article, calc.get("faq"), cfg)
    ok = len(all_fails) == 0
    result = {
        "ok": True, "slug": slug, "saved": False,
        "blocked_reason": None if ok else "QA/법정수치 검증 실패 — 저장하지 않음(아래 실패 목록 확인)",
        "qa": {"ok": ok, "failed": all_fails},
        "content": {"article_content": article},
        # CQ24-D3 W3 관찰 모드: 저장 판단(ok)에 쓰지 않는다. FAQ는 이 경로에서 새로 만들지 않으므로 기존 값을 쓴다.
        "content_verdict": build_content_observation(
            calc, article, calc.get("faq"), example_context,
            skip_policy=_load_skip_policy(calc.get("slug") or calc.get("id")),
        ),
    }
    _persist_content_gate_run(slug, result.get("content_verdict"), cfg)
    if ok:
        from modules.content_integrity import build_content_tracking_fields
        try:
            tracking = build_content_tracking_fields(article, slug, "api_body_generate")
        except Exception:
            tracking = {}
        repo, _cfg2 = _repo_and_cfg()
        repo.update_generated(calc["id"], {"article_content": article, **tracking})
        result["saved"] = True
    return result


def generate_calculator_content_image(slug: str) -> dict:
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules import calculator_image_prompt_generator as IMGG
    try:
        img = {"thumbnail": IMGG.generate_thumbnail_prompt(cfg, calc),
               "body": IMGG.generate_body_prompt(cfg, calc)}
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"이미지 프롬프트 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.content_qa import run_generation_qa
    img_text = f"{img['thumbnail']} {img['body']}"
    qa_ok, qa_fails = run_generation_qa(
        calc, article=img_text, img=img, other_calc_names=_other_calculator_names(slug),
        require_identity=False)
    result = {
        "ok": True, "slug": slug, "saved": False,
        "blocked_reason": None if qa_ok else "QA 실패 — 저장하지 않음(아래 실패 목록 확인)",
        "qa": {"ok": qa_ok, "failed": qa_fails},
        "content": {"image_prompt_thumbnail": img["thumbnail"], "image_prompt_body": img["body"]},
    }
    if qa_ok:
        repo, _cfg2 = _repo_and_cfg()
        repo.update_generated(calc["id"], {"image_prompt_thumbnail": img["thumbnail"],
                                            "image_prompt_body": img["body"]})
        result["saved"] = True
    return result


def generate_calculator_content_full(slug: str) -> dict:
    """SEO→FAQ→본문→이미지→(AI Reviewer 자동검수/재작성)까지 기존 auto_generate_all()을
    save=False로 재사용한 뒤, 결정적 QA + review_status가 AUTO_APPROVED/AUTO_REWRITTEN인
    경우에만 이 함수에서 직접 저장한다(레거시는 NEEDS_REVIEW여도 항상 저장했다 — 강화)."""
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "review": None, "content": None}

    from content.calculator.writer import auto_generate_all
    # CQ24-D3 W3: 검증 예시를 생성·리뷰어 재작성에 전달한다. 예시 생성 실패는 생성 실패로 처리한다.
    from content.calculator.example_builder import build_example_context
    try:
        example_context = build_example_context(calc)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"예시 데이터 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "review": None, "content": None}
    # provider 미등록 slug(None)는 기존 호출과 똑같이 인자를 넘기지 않는다(기본값도 None).
    context_kw = {"example_context": example_context} if example_context is not None else {}
    try:
        gen = auto_generate_all(cfg, calc, save=False, auto_review=True, **context_kw)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "review": None, "content": None}

    faq = gen.get("faq")
    if isinstance(faq, str):
        try:
            faq = json.loads(faq)
        except (ValueError, TypeError):
            faq = []
    seo = {"seo_title": gen.get("seo_title", ""), "seo_description": gen.get("seo_description", "")}
    article = gen.get("article_content", "")
    img = {"thumbnail": gen.get("image_prompt_thumbnail", ""), "body": gen.get("image_prompt_body", "")}
    content = {
        "seo_title": seo["seo_title"], "seo_description": seo["seo_description"],
        "faq": faq, "article_content": article,
        "image_prompt_thumbnail": img["thumbnail"], "image_prompt_body": img["body"],
    }
    review = {k: gen[k] for k in
              ("review_status", "review_score", "review_reason", "review_attempts", "reviewed_at")
              if k in gen}
    content_verdict = gen.get("_content_verdict")   # CQ24-D3 W3 관찰 모드 — 저장 판단에 쓰지 않음
    _persist_content_gate_run(slug, content_verdict, cfg)

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(
        calc, seo=seo, faq=faq, article=article, img=img,
        other_calc_names=_other_calculator_names(slug), require_article=True)
    example_fails = _example_fails(calc, article, faq, cfg)
    qa_ok, qa_fails = qa_ok and not example_fails, qa_fails + example_fails
    if not qa_ok:
        return {"ok": True, "slug": slug, "saved": False,
                "blocked_reason": "결정적 QA 실패 — 저장하지 않음(아래 실패 목록 확인)",
                "qa": {"ok": False, "failed": qa_fails}, "review": review, "content": content,
                "content_verdict": content_verdict}

    review_status = gen.get("review_status")
    if review_status not in ("AUTO_APPROVED", "AUTO_REWRITTEN"):
        return {"ok": True, "slug": slug, "saved": False,
                "blocked_reason": f"AI Review 상태 '{review_status}' — 저장 조건(AUTO_APPROVED/"
                                   f"AUTO_REWRITTEN) 미충족으로 저장하지 않음",
                "qa": {"ok": True, "failed": []}, "review": review, "content": content,
                "content_verdict": content_verdict}

    from modules.content_integrity import build_content_tracking_fields
    try:
        tracking = build_content_tracking_fields(article, slug, "api_full_generate")
    except Exception:
        tracking = {}
    save_payload = dict(content)
    save_payload["faq"] = json.dumps(faq, ensure_ascii=False)
    save_payload.update(tracking)
    save_payload.update(review)

    repo, _cfg2 = _repo_and_cfg()
    repo.update_generated(calc["id"], save_payload)
    return {"ok": True, "slug": slug, "saved": True, "blocked_reason": None,
            "qa": {"ok": True, "failed": []}, "review": review, "content": content,
            "content_verdict": content_verdict}


# ═══════════════════════════════════════════════════════════════════════════
# P0-5: Mode B(Contract 기반 생성) + 실제 샘플 기대값 검증 — React/FastAPI 이관
#
# dashboard.py "📋 Contract 기반 생성" 버튼(dashboard.py:2513 부근)과 동일한 backend
# 함수(modules.app_factory.build_contract/check_hold_rules/generate_app_with_contract/
# save_app, modules.formula_engine.validate_formula_with_samples,
# modules.review_center.check_slug_conflict)를 전부 변경 없이 재사용한다.
# generate_app()/Formula Hard Gate/저장 순서는 이 STEP에서 건드리지 않는다.
#
# 레거시(Streamlit)와의 의도적 차이(계산기 생성 파이프라인 자체는 무변경, "저장 차단"의
# 강제 방식만 안전하게 재구성):
#   1) Streamlit의 "Formula 검증"→"Formula 확정" 2단계는 세션 상태(operator가 수동으로
#      누른 버튼)에 의존했다 — 브라우저에서 disabled 속성은 실제 API 호출을 막지 않으므로,
#      여기서는 생성 요청마다 서버가 validate_formula_with_samples()를 직접 재실행해
#      formula_status를 계산한다(클라이언트가 "확정했다"고 주장하는 값을 신뢰하지 않음).
#      최종 저장 차단 자체는 modules.app_factory.save_app()에 이미 있는 operator_confirmed
#      Hard-Gate(CA-1B-4 P1-C)를 그대로 사용한다 — 이 게이트를 만들거나 바꾸지 않았다.
#   2) Contract 불일치(_contract_validation.valid=False)는 Streamlit에서 저장 버튼을
#      disabled로만 만들었다(save_app() 자체는 이 값을 검사하지 않음) — 실제 API에서는
#      브라우저 밖에서 직접 호출 가능하므로, 저장 endpoint에서 이 값을 명시적으로 재확인해
#      차단한다(validate_against_contract()는 변경하지 않고 그 반환값만 확인).
# ═══════════════════════════════════════════════════════════════════════════

class ContractGenerateBusyError(Exception):
    """Mode A와 GenerationJobStore를 공유하므로(신규 Job 인프라 없음) 동일 사유로 거부됨."""


def check_contract_slug_conflict(slug: str) -> dict:
    """dashboard.py의 실시간 슬러그 중복 확인과 동일 — modules.review_center.
    check_slug_conflict()를 그대로 호출한다(읽기 전용)."""
    from modules.review_center import check_slug_conflict
    cfg = load_config()
    clean_slug = str(slug or "").strip().lower()
    _, conflict, message = check_slug_conflict(clean_slug, cfg)
    return {"slug": clean_slug, "conflict": conflict, "message": message}


def get_contract_prefill(slug: str) -> dict:
    """dashboard.py의 Registry prefill과 동일 — modules.app_factory.
    prefill_contract_from_registry()를 그대로 호출한다(읽기 전용)."""
    from modules import app_factory
    return app_factory.prefill_contract_from_registry(str(slug or "").strip().lower())


def get_contract_instance(slug: str) -> dict:
    """dashboard.py의 "Contract Instance 불러오기"와 동일 — modules.app_factory.
    contract_instance_restore()를 그대로 호출한다(읽기 전용)."""
    from modules import app_factory
    return app_factory.contract_instance_restore(str(slug or "").strip().lower())


def _run_sample_validation(formula, input_fields: list, test_cases: list) -> dict:
    """modules.formula_engine.validate_formula_with_samples()를 그대로 호출하고,
    dashboard.py와 동일한 규칙으로 formula_status를 도출한다:
    valid + 모든 샘플 match + test_cases 존재 → operator_confirmed
    valid(AST/schema)만 통과 → pending_validation
    invalid(Formula Hard Gate 수준에서부터 실패) → formula_invalid"""
    from modules.formula_engine import validate_formula_with_samples
    schema = {f: "number" for f in (input_fields or [])}
    result = validate_formula_with_samples(formula, schema, test_cases or None)
    samples = result.get("sample_results", [])
    failed = [s for s in samples if s.get("match") is False]
    all_samples_pass = bool(result.get("valid")) and len(failed) == 0 and bool(test_cases)
    if all_samples_pass:
        formula_status = "operator_confirmed"
    elif result.get("valid"):
        formula_status = "pending_validation"
    else:
        formula_status = "formula_invalid"
    return {
        "valid": result.get("valid", False),
        "message": result.get("message", ""),
        "sample_results": samples,
        "all_samples_pass": all_samples_pass,
        "formula_status": formula_status,
    }


def validate_contract_formula(formula, input_fields: list, test_cases: list) -> dict:
    """dashboard.py "🔍 Formula 검증" 버튼과 동일한 사전 검증(생성 전, AI 호출 없음,
    순수 계산). React가 샘플별 PASS/FAIL을 생성 전에 미리 보여주기 위한 조회 endpoint."""
    return _run_sample_validation(formula, input_fields, test_cases)


def submit_contract_generation(*, name: str, category: str, description: str, tier: str,
                                slug: str, input_fields: list, output_fields: list,
                                formula, test_cases: list, scope_exclusions: list,
                                legal_refs: list) -> dict:
    """Mode B(Contract 기반) 생성. dashboard.py "📋 Contract 기반 생성" 버튼과 동일하게
    modules.app_factory.build_contract()/check_hold_rules()/generate_app_with_contract()를
    변경 없이 그대로 호출한다. Mode A(submit_calculator_generation)와 동일한
    GenerationJobStore를 재사용한다(신규 Job 인프라 없음). 자동 저장 없음 — save는
    별도 submit_contract_save()에서 사람이 결과를 검토한 뒤 수행한다(Streamlit의
    "생성 → 결과 검토 → 저장" 2단계 흐름과 동일)."""
    from modules import app_factory
    from api.services.generation_job_store import get_job_store

    def _target() -> dict:
        cfg = load_config()

        pre_gen_validation = None
        formula_status = "not_generated"
        if formula is not None and formula != "":
            if slug != "real-estate-brokerage-fee":
                pre_gen_validation = _run_sample_validation(formula, input_fields, test_cases)
                formula_status = pre_gen_validation["formula_status"]
            else:
                pre_gen_validation = {"valid": None, "message": "Formula 검증 대상에서 제외됨 (부동산 중개보수 계약)", "sample_results": [], "all_samples_pass": None}
                formula_status = "pending_validation"
        # APP-FACTORY-02: dashboard.py와 동일하게 Tier2-B(날짜형, AI 없이 결정적 생성)는
        # 날짜 계산 방법이 확정돼 있으므로 서버가 operator_confirmed로 결정한다
        # (dashboard.py L2536-2541 "Tier2-B는 ... formula_status=operator_confirmed").
        if tier == "Tier2-B":
            formula_status = "operator_confirmed"

        contract = app_factory.build_contract(
            slug=slug, name=name, category=category, tier=tier,
            input_fields=input_fields, output_fields=output_fields,
            formula=formula, formula_status=formula_status,
            scope_exclusions=scope_exclusions, test_cases=test_cases,
            desc=description, legal_refs=legal_refs,
        )
        hold = app_factory.check_hold_rules(contract)
        app = app_factory.generate_app_with_contract(cfg, contract)

        # Contract 검증 결과 패널과 동일 — AI가 실제로 반환한 formula/input_schema
        # 기준으로 샘플 검증을 재실행한다(사전 검증은 Contract 원본 formula 기준).
        post_gen_validation = None
        if contract.get("test_cases") and app.get("formula"):
            if slug != "real-estate-brokerage-fee":
                post_gen_validation = _run_sample_validation(
                    app.get("formula"), list(app.get("input_schema", {}).keys()) or input_fields,
                    contract["test_cases"])
            else:
                post_gen_validation = {"valid": None, "message": "Formula 검증 대상에서 제외됨 (부동산 중개보수 계약)", "sample_results": [], "all_samples_pass": None}

        return {
            "slug": contract["slug"],
            "name": name,
            "tier": app.get("tier", 2),
            "formula_valid": app.get("_formula_valid", True),
            "formula_msg": app.get("_formula_msg", ""),
            "hold_messages": hold.get("messages", []),
            "contract": contract,
            "contract_validation": app.get("_contract_validation"),
            "pre_generation_sample_validation": pre_gen_validation,
            "post_generation_sample_validation": post_gen_validation,
            "html_length": len(app.get("html", "") or ""),
            "seo_title": app.get("seo_title", ""),
            "input_schema": app.get("input_schema", {}),
            "output_schema": app.get("output_schema", {}),
            "faq": app.get("faq", []),
            "steps": app.get("_steps", []),
            "app": app,   # 저장 단계(submit_contract_save)에서만 사용
        }

    store = get_job_store()
    accepted, message, job_id = store.submit(f"contract:{slug}", _target)
    if not accepted:
        raise ContractGenerateBusyError(message)
    job = store.get(job_id)
    return job.to_public_dict()


def get_contract_generation_job(job_id: str) -> dict:
    """POST /api/calculators/generate/contract가 만든 Job의 현재 상태를 조회한다.
    Mode A의 get_calculator_generation_job()과 동일한 조회 로직(같은 Job store)."""
    from api.services.generation_job_store import get_job_store

    job = get_job_store().get(job_id)
    if job is None:
        raise CalculatorNotFound(job_id)
    return job.to_public_dict()


def submit_contract_save(job_id: str, slug: str) -> dict:
    """Mode B 생성 Job의 결과를 실제로 저장한다. dashboard.py "💾 calculators +
    app_templates 저장" 버튼과 동일하게 modules.app_factory.save_app()을 그대로
    호출한다 — 새로운 저장 방식을 만들지 않는다.

    save_app()은 이미 contract.formula_status != "operator_confirmed"이면 저장을
    거부하는 Hard-Gate를 갖고 있다(CA-1B-4 P1-C, 변경하지 않음). 여기서는 그에 더해
    Streamlit에서는 저장 버튼의 disabled 속성으로만 막던 Contract 불일치
    (_contract_validation.valid=False, slug/schema/formula drift)도 서버에서 명시적으로
    재확인해 차단한다 — 실제 API는 브라우저 밖에서 직접 호출 가능하므로 disabled
    속성만으로는 안전하지 않기 때문이다(validate_against_contract() 자체는 무변경)."""
    from modules import app_factory
    from api.services.generation_job_store import get_job_store

    job = get_job_store().get(job_id)
    if job is None:
        raise CalculatorNotFound(job_id)
    if job.status != "succeeded" or not job.result:
        return {"ok": False, "slug": slug,
                "blocked_reason": f"생성 작업이 완료되지 않았습니다(상태: {job.status})."}

    app = job.result.get("app")
    if not app:
        return {"ok": False, "slug": slug, "blocked_reason": "생성 결과를 찾을 수 없습니다."}

    contract_validation = app.get("_contract_validation") or {}
    if not contract_validation.get("valid", True):
        return {"ok": False, "slug": slug,
                "blocked_reason": "⛔ Contract 불일치로 저장이 차단됩니다 — "
                                   "slug/schema/formula를 확인하고 Contract를 다시 생성하세요."}

    cfg = load_config()
    ok_, msg = app_factory.save_app(cfg, app, slug=slug)
    return {"ok": ok_, "slug": slug, "message": msg if ok_ else None,
            "blocked_reason": None if ok_ else msg}


# ── APP-FACTORY-02: Mode B Formula 운영자 확정 ────────────────────────────────
# dashboard.py "🔍 Formula 검증" → "✅ Formula 확정"(L2423-2476): Level 1/2(+test_cases
# 있으면 Level 3) 검증을 통과한 formula만 운영자가 operator_confirmed로 확정한다.
# test_cases가 없어도 확정할 수 있다(원본과 동일). 클라이언트는 확정 요청만 보내고,
# 서버가 job에 저장된 Contract의 formula/input_fields/test_cases로 다시 검증한 뒤
# 상태를 결정한다 — 클라이언트 플래그나 formula 전문을 신뢰하지 않는다.
# formula_status는 생성 프롬프트에 영향을 주지 않으므로(HOLD 경고·저장 Hard-Gate·
# Registry 메타에만 사용) 생성 후 확정해도 원본(생성 전 확정)과 저장 결과가 같다.

class ContractFormulaConfirmError(Exception):
    """확정할 수 없는 Contract job(실행 중, Contract job 아님, 결과 없음)."""


_CONTRACT_CONFIRM_LOCK = threading.Lock()


def confirm_contract_formula(job_id: str) -> dict:
    from modules import app_factory
    from api.services.generation_job_store import get_job_store

    store = get_job_store()
    with _CONTRACT_CONFIRM_LOCK:
        job = store.get(job_id)
        if job is None:
            raise CalculatorNotFound(job_id)
        if not str(job.slug_or_name).startswith("contract:"):
            raise ContractFormulaConfirmError("Contract(Mode B) 생성 작업이 아닙니다.")
        if job.status != "succeeded" or not job.result:
            raise ContractFormulaConfirmError(f"생성 작업이 완료되지 않았습니다(상태: {job.status}).")
        contract = job.result.get("contract") or {}
        app = job.result.get("app") or {}
        if not contract:
            raise ContractFormulaConfirmError("생성 결과에 Contract가 없습니다.")

        if contract.get("tier") == "Tier2-B":
            new_status, validation = "operator_confirmed", None
        else:
            formula = contract.get("formula")
            if formula is None or formula == "" or formula == {}:
                return {"ok": False, "formula_status": contract.get("formula_status"),
                        "validation": None, "message": "Formula를 입력한 Contract만 확정할 수 있습니다."}
            if contract.get("slug") != "real-estate-brokerage-fee":
                validation = _run_sample_validation(formula, contract.get("input_fields") or [],
                                                    contract.get("test_cases") or [])
                if not validation["all_samples_pass"]:
                    return {"ok": False, "formula_status": contract.get("formula_status"),
                            "validation": validation,
                            "message": "Formula 검증을 통과해야 확정할 수 있습니다."}
                new_status = "operator_confirmed"
            else:
                validation = {"valid": None, "message": "Formula 검증 대상에서 제외됨 (부동산 중개보수 계약)", "sample_results": [], "all_samples_pass": None}
                new_status = "pending_validation"

        confirmed = {**contract, "formula_status": new_status}
        new_app = {**app, "_contract": confirmed} if app else app
        hold = app_factory.check_hold_rules(confirmed)
        store.replace_result(job_id, {**job.result, "contract": confirmed, "app": new_app,
                                      "hold_messages": hold.get("messages", [])})
    return {"ok": True, "formula_status": new_status, "validation": validation,
            "message": "✅ Formula 운영자 확정 완료 — operator_confirmed"}


# ── APP-FACTORY-02: App Factory AI 추천(dashboard.py L1940-2376) ─────────────
# 기존 modules.app_factory / modules.review_center 함수를 그대로 호출한다. 추천은
# 표시용이며 생성/저장/배포를 일으키지 않는다. AI 호출 비용은 기존대로
# BudgetTracker(data/logs/budget.json)에 기록된다. 예외 원문(키/헤더가 섞일 수 있음)은
# 응답에 넣지 않는다 — 모듈이 reason/warnings에 원문을 넣는 실패 경로는 고정 문구로 바꾼다.

class CalculatorAiSuggestError(Exception):
    """AI 추천 실패(응답에는 고정 문구만 노출)."""


_TIER_STR_TO_INT = {"Tier2-A": 2, "Tier2-B": 2, "Tier1": 1}   # dashboard.py L2014


def _ai_log_failure(what: str, e: Exception) -> None:
    import logging
    logging.getLogger(__name__).warning("App Factory AI %s 실패: %s", what, type(e).__name__)


def ai_suggest_idea(keyword: str = "") -> dict:
    from modules import app_factory
    try:
        idea = app_factory.suggest_idea(load_config(), keyword=(keyword or "").strip())
    except StorageUnavailableError:
        raise
    except Exception as e:
        _ai_log_failure("아이디어 제안", e)
        raise CalculatorAiSuggestError("AI 제안 실패(직접 입력해주세요).") from None
    return {"name": idea.get("name", ""), "category": idea.get("category", ""), "desc": idea.get("desc", "")}


def ai_suggest_mode(name: str, category: str = "", description: str = "") -> dict:
    from modules import review_center
    r = review_center.suggest_mode(load_config(), name, category or "", description or "")
    reason = r.get("reason", "")
    if str(reason).startswith("추천 실패"):   # 모듈 실패 경로: 원문 예외 포함 → 고정 문구
        reason = "추천 실패(안전 기본값 B로 보수적 대체)"
    return {"mode": r.get("mode", "B"), "reason": reason, "confidence": r.get("confidence", "medium")}


def ai_suggest_tier(name: str, description: str = "") -> dict:
    from modules import review_center
    r = review_center.suggest_tier(load_config(), name, description or "")
    reason = r.get("reason", "")
    if str(reason).startswith("추천 실패"):
        reason = "추천 실패(기본값 Tier2-A)"
    tier = r.get("tier", "Tier2-A")
    return {"tier": tier, "reason": reason, "confidence": r.get("confidence", "medium"),
            "tier_int": _TIER_STR_TO_INT.get(tier, 2), "tier2b_suggested": tier == "Tier2-B"}


def detect_tier2b(name: str, description: str = "") -> dict:
    from modules import review_center
    return {"detected": bool(review_center.detect_tier2b_keywords(name or "", description or ""))}


def ai_suggest_spec(name: str, category: str = "", description: str = "", tier: str = "Tier2-A") -> dict:
    """dashboard.py _af_suggest_fields_with_ai()(L2219-2262)와 동일: 기존 계산기 목록(읽기)
    + _suggest_spec(). 빈 제안이면 빈 목록을 돌려준다(덮어쓰기 여부는 화면이 결정)."""
    from modules import app_factory
    cfg = load_config()
    try:
        existing = CalculatorRepository(get_calculator_storage_adapter(cfg)).get_all()
    except StorageUnavailableError:
        raise
    except Exception:
        existing = []
    try:
        spec, _ = app_factory._suggest_spec(cfg, name, category or "", description or "",
                                            _TIER_STR_TO_INT.get(tier, 2), existing, _contract=None)
    except Exception as e:
        _ai_log_failure("필드 제안", e)
        raise CalculatorAiSuggestError("필드 자동 제안에 실패했습니다. 기존 입력값은 유지됩니다.") from None
    formula = spec.get("formula")
    has_formula = formula not in (None, "", {})
    formula_text = ""
    if has_formula:
        formula_text = json.dumps(formula, ensure_ascii=False) if isinstance(formula, dict) else str(formula)
    return {
        "input_fields": list((spec.get("input_schema") or {}).keys()),
        "output_fields": list((spec.get("output_schema") or {}).keys()),
        "formula": formula_text,
        "labels": spec.get("labels") or {},
    }


def ai_suggest_formula(name: str, category: str = "", description: str = "", input_fields: list = None,
                       output_fields: list = None, legal_refs: list = None, slug: str = None) -> dict:
    """AF.suggest_formula() 결과를 그대로 반환한다. success=True는 확정이 아니다
    (확정은 confirm_contract_formula()에서 서버 검증 후에만)."""
    from modules import app_factory
    r = app_factory.suggest_formula(
        cfg=load_config(), name=name or "", category=category or "", desc=description or "",
        input_fields=list(input_fields or []), output_fields=list(output_fields or []),
        legal_refs=list(legal_refs or []), slug=(slug or "").strip() or None,
    )
    reason, warnings = r.get("reason", ""), list(r.get("warnings") or [])
    if not r.get("success") and str(reason).startswith("AI 호출 실패"):
        reason, warnings = "AI 호출 실패", []   # 모듈이 원문 예외를 reason/warnings에 담는 경로
    formula = r.get("formula")
    formula_text = ""
    if formula not in (None, "", {}):
        formula_text = json.dumps(formula, ensure_ascii=False) if isinstance(formula, dict) else str(formula)
    return {"success": bool(r.get("success")), "formula": formula_text, "reason": reason,
            "assumptions": list(r.get("assumptions") or []), "warnings": warnings,
            "status": r.get("status", "not_generated")}


def suggest_contract_slug(name: str) -> dict:
    from modules.slug_generator import generate_slug
    return {"slug": generate_slug((name or "").strip()) if (name or "").strip() else ""}


# ── CALCMATE-STREAMLIT-REMAINING-MIGRATION-GAP-01-03-IMPLEMENT-01 ─────────────
# GAP-01 상태토글(dashboard.py "⏸ 상태토글" L1783) / GAP-02 삭제(dashboard.py "🗑 삭제"
# L1798). 목록/상세와 같은 대상(Registry v3에 등록된 slug)만 다룬다.
import re as _re
import secrets as _secrets
import time as _time

_SLUG_RE = _re.compile(r"^[a-z0-9][a-z0-9-]{0,99}$")
CALCULATOR_STATUSES = ("active", "inactive")


class CalculatorValidationError(Exception):
    """slug 형식 오류 / 허용되지 않은 status 값."""


class CalculatorDeleteError(Exception):
    """삭제 거부·확인 실패·삭제 실패. code는 라우터가 그대로 fail(code)로 쓴다."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _validate_slug(slug: str) -> None:
    if not isinstance(slug, str) or not _SLUG_RE.match(slug):
        raise CalculatorValidationError("잘못된 slug 형식입니다.")


def set_calculator_status(slug: str, status: str) -> dict:
    """원본 repo.update(cid, {"status": ...})와 같은 경로(CalculatorRepository.update)로
    status 한 필드만 바꾼다(updated_at은 repository가 기존처럼 갱신). 최종 status는 저장
    후 다시 읽은 값으로 반환한다."""
    _validate_slug(slug)
    if status not in CALCULATOR_STATUSES:
        raise CalculatorValidationError("status는 active 또는 inactive만 허용됩니다.")
    repo, _cfg = _repo_and_cfg()
    if slug not in _registry():
        raise CalculatorNotFound(slug)
    calc = repo.get_by_slug(slug)
    if not calc:
        raise CalculatorNotFound(slug)
    previous = calc.get("status", "")
    repo.update(calc.get("id", ""), {"status": status})
    try:
        saved = repo.get_by_slug(slug) or {}
    except StorageUnavailableError as e:
        # 쓰기는 이미 실행됨 — 확인 조회만 실패. "변경 없음"으로 안내하지 않는다.
        raise e.as_after_write() from e
    return {"ok": True, "slug": slug, "status": saved.get("status", status), "previous": previous}


# GAP-02: 서버가 발급한 1회용 확인 토큰(TTL) — prepare에서 삭제 대상/범위를 보여주고,
# confirm에서 토큰·slug 재입력·발급자·calc id를 서버가 다시 확인한 뒤에만 삭제한다.
DELETE_TOKEN_TTL_SECONDS = 120
_delete_tokens: dict = {}
_delete_lock = threading.Lock()

DELETE_SCOPE = [
    "calculators DB 행",
    "app_templates 행(template_id)",
    "docs/registry_auto.yaml 엔트리",
    "Registry v3(_af.yaml) 엔트리",
    "Contract Instance",
    "docs/calculator_index.json 재생성",
]
DELETE_NOT_TOUCHED = ["data/workspace/_site", "data/workspace", "logs", "WordPress", "Git/GitHub"]


def _purge_expired_delete_tokens(now: float) -> None:
    for t in [t for t, rec in _delete_tokens.items() if rec["expires"] <= now]:
        _delete_tokens.pop(t, None)


def _require_app_factory(slug: str, v3_reg: dict) -> dict:
    """modules.app_factory.delete_app()의 보호 규칙(source != app_factory면 삭제 거부)을
    삭제 시도 전에 서버에서 먼저 적용한다."""
    entry = v3_reg.get(slug) or {}
    if entry.get("source") != "app_factory":
        raise CalculatorDeleteError("DELETE_FORBIDDEN", "App Factory 계산기만 삭제할 수 있습니다.")
    return entry


def prepare_calculator_delete(slug: str, actor_id: str) -> dict:
    _validate_slug(slug)
    calc, v3_reg, _cfg = _get_calc_or_raise(slug)
    entry = _require_app_factory(slug, v3_reg)
    token = _secrets.token_urlsafe(32)
    now = _time.monotonic()
    with _delete_lock:
        _purge_expired_delete_tokens(now)
        _delete_tokens[token] = {"slug": slug, "actor_id": actor_id, "calc_id": calc.get("id", ""),
                                 "expires": now + DELETE_TOKEN_TTL_SECONDS}
    return {
        "slug": slug,
        "name": calc.get("name", ""),
        "calc_id": calc.get("id", ""),
        "source": entry.get("source"),
        "registry_status": entry.get("status"),
        "token": token,
        "expires_in": DELETE_TOKEN_TTL_SECONDS,
        "scope": list(DELETE_SCOPE),
        "not_touched": list(DELETE_NOT_TOUCHED),
    }


def confirm_calculator_delete(slug: str, token: str, confirm_slug: str, actor_id: str) -> dict:
    """토큰은 성공/실패와 무관하게 1회 사용 후 폐기한다. 직렬화(_delete_lock)로 중복 삭제를
    막고, 삭제는 원본과 같은 modules.app_factory.delete_app(cfg, slug)만 호출한다."""
    _validate_slug(slug)
    with _delete_lock:
        rec = _delete_tokens.pop(token, None) if isinstance(token, str) else None
        if (rec is None or rec["expires"] <= _time.monotonic() or rec["slug"] != slug
                or rec["actor_id"] != actor_id or confirm_slug != slug):
            raise CalculatorDeleteError("CONFIRMATION_INVALID",
                                        "삭제 확인이 유효하지 않습니다. 삭제 준비부터 다시 진행하세요.")
        calc, v3_reg, cfg = _get_calc_or_raise(slug)
        if calc.get("id", "") != rec["calc_id"]:
            raise CalculatorDeleteError("CONFIRMATION_INVALID",
                                        "삭제 준비 이후 대상이 바뀌었습니다. 삭제 준비부터 다시 진행하세요.")
        _require_app_factory(slug, v3_reg)

        from modules import app_factory as AF
        try:
            deleted, _msg = AF.delete_app(cfg, slug)
        except StorageUnavailableError:
            # delete_app은 calculators 대상 조회(삭제 작업 전)에서 실패한 것 — 아무것도 지우지 않았다.
            raise
        except Exception:
            deleted = False
        if not deleted:
            raise CalculatorDeleteError("DELETE_FAILED", "계산기 삭제에 실패했습니다. 서버 로그를 확인하세요.")

        repo, _cfg2 = _repo_and_cfg()
        try:
            # 삭제 성공은 조회가 성공하고 실제로 EMPTY일 때만 인정한다.
            db_removed = repo.get_by_slug(slug) is None
        except StorageUnavailableError as e:
            raise e.as_after_write() from e
        registry_removed = slug not in _registry()
        if not (db_removed and registry_removed):
            raise CalculatorDeleteError(
                "DELETE_VERIFY_FAILED",
                f"삭제 후 검증 실패 — DB 제거 {db_removed} / Registry 제거 {registry_removed}")
        return {"ok": True, "slug": slug, "calc_id": rec["calc_id"], "deleted": True,
                "db_removed": db_removed, "registry_removed": registry_removed}


# ══════════════════════════════════════════════════════════════════════════
# CQ-05 D+B: 관리자 전용 고아(orphan) 복구 — 사용자 결정 2026-10-17(C안 + D+B)
# v3 Registry 기록 실패로 DB(calculators)·app_templates·registry_auto에만 남은 계산기를
# **삭제하지 않고** v3 Registry에 status: HOLD로 재등록한다. 일반 저장·조회·삭제 경로와 분리한다.
#   - prepare: 쓰기 없는 진단(dry-run) + 1회용 토큰(대상 fingerprint 결속)
#   - confirm: 토큰·slug 재입력·발급자 확인 → _SAVE_APP_LOCK 안에서 진단 재실행 → fingerprint 일치
#              → 관리자가 명시 지정한 tier로 v3 엔트리 1개만 기록
# tier는 DB·registry_auto 어디에도 없어 복원할 수 없으므로 시스템이 추정·기본값을 쓰지 않는다
# (compute_type·date_fields는 참고 근거로만 표시). formula_confirmation은 만들지 않는다(재확정 필요).
# 티어 지정은 READY·배포·동결 해제를 의미하지 않는다 — 기존 Gate와 승인 절차는 그대로다.
# 로컬 모드의 "local-admin"은 개인 식별·개인별 책임의 근거가 아니다(auth_mode로 기록).
# ══════════════════════════════════════════════════════════════════════════
ORPHAN_RECOVERY_TOKEN_TTL_SECONDS = 120              # CQ05-A: 삭제 토큰(DELETE_TOKEN_TTL_SECONDS)과 동일
ORPHAN_RECOVERY_LOCK_TIMEOUT_SECONDS = 5
_orphan_recovery_tokens: dict = {}
_orphan_recovery_lock = threading.Lock()
ORPHAN_RECOVERY_ALLOWED_TIERS = ((1, None), (2, None), (2, "B"))
ORPHAN_RECOVERY_UNRECOVERABLE = [
    "tier (DB·registry_auto에 없음 — 관리자가 직접 지정)",
    "description 원문 (DB에는 seo_desc만 있음 — 카드 설명은 seo_desc 기준으로 생성됨)",
    "review_checklist (v3 기록 실패로 생성되지 않음 — READY 승격은 별도 Gate)",
    "formula_confirmation (생성하지 않음 — formula 재확정 필요)",
    "display_order 원래 값 (기록된 적 없음 — 복구 시점에 새로 부여)",
]
ORPHAN_RECOVERY_NOT_TOUCHED = ["calculators DB 행", "app_templates 행", "docs/registry_auto.yaml",
                               "docs/legal_basis.master.yaml", "data/workspace/_site", "Sheets 백업"]


class CalculatorOrphanRecoveryError(Exception):
    """고아 복구 거부·확인 실패·기록 실패. code는 라우터가 그대로 fail(code)로 쓴다."""

    def __init__(self, code: str, message: str, details: dict | None = None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


def _purge_expired_orphan_tokens(now: float) -> None:
    for t in [t for t, rec in _orphan_recovery_tokens.items() if rec["expires"] <= now]:
        _orphan_recovery_tokens.pop(t, None)


def _orphan_json(value, default):
    if isinstance(value, str):
        try:
            return json.loads(value) if value.strip() else default
        except (json.JSONDecodeError, ValueError):
            return value
    return value if value is not None else default


def _diagnose_orphan(slug: str) -> dict:
    """쓰기 없는 고아 판정. 모든 check가 ok여야 recoverable=True. 실패 사유는 그대로 돌려준다."""
    import hashlib
    from pathlib import Path
    from modules import app_factory as AF
    from modules import registry_loader as RL
    from modules.site_snapshot import site_slug_dir
    from adapters.db.factory import get_template_storage_adapter
    from repositories.template_repository import TemplateRepository

    cfg = load_config()
    checks: list[dict] = []

    def _check(cid: str, ok_: bool, detail: str) -> bool:
        checks.append({"id": cid, "ok": bool(ok_), "detail": detail})
        return bool(ok_)

    try:
        v3 = RL.load_registry_v3(force=True)
        v3_ok = _check("v3_parse", True, "모든 v3 Registry 파일 파싱 성공")
    except Exception as e:  # noqa: BLE001 — 파싱·타입 오류는 판정 불가 사유로 그대로 보고
        v3, v3_ok = {}, _check("v3_parse", False, f"v3 Registry 파싱 실패: {type(e).__name__}: {e}")
    if v3_ok:
        _check("not_in_v3", slug not in v3,
               "v3 Registry에 없음" if slug not in v3 else "v3 Registry에 이미 있음(고아 아님)")

    rows = get_calculator_storage_adapter(cfg).get_where("calculators", {"slug": slug}) or []
    _check("db_single_row", len(rows) == 1, f"calculators 행 {len(rows)}개")
    row = rows[0] if len(rows) == 1 else {}
    category = str(row.get("category", "") or "")
    name = str(row.get("name", "") or "")

    mapped = AF._CATEGORY_AF_YAML_MAP.get(category.strip())
    af_file = (AF._REG_DIR / f"{mapped}.yaml") if mapped else None
    af_exists = bool(af_file and Path(af_file).exists())
    _check("category_af_yaml", af_exists,
           f"대상 파일 {af_file.name if af_file else '(미매핑 카테고리)'} {'존재' if af_exists else '없음'}")

    auto_entry = None
    try:
        auto = RL._read_yaml(RL._AUTO_PATH)
        auto_entry = auto.get(slug)
        _check("registry_auto_match",
               isinstance(auto_entry, dict) and auto_entry.get("slug", slug) == slug and bool(row)
               and auto_entry.get("name") == name and auto_entry.get("category") == category,
               "registry_auto의 slug·name·category가 DB와 일치" if isinstance(auto_entry, dict)
               else "registry_auto에 엔트리 없음")
    except Exception as e:  # noqa: BLE001
        _check("registry_auto_match", False, f"registry_auto 파싱 실패: {type(e).__name__}")

    tid = str(row.get("template_id", "") or "")
    tpl = TemplateRepository(get_template_storage_adapter(cfg)).get_by_id(tid) if tid else None
    _check("template_row", bool(tid) and tpl is not None,
           f"app_templates 행 {'존재' if tpl is not None else '없음'} (template_id {'있음' if tid else '없음'})")

    try:
        curated = RL._read_yaml(RL._CURATED_PATH)
        _check("not_in_master", slug not in curated,
               "legal_basis.master에 없음" if slug not in curated else "legal_basis.master에 이미 등록됨")
    except Exception as e:  # noqa: BLE001
        _check("not_in_master", False, f"legal_basis.master 파싱 실패: {type(e).__name__}")

    site_dir = site_slug_dir(cfg, {"slug": slug})
    published = str(row.get("published_url", "") or "").strip()
    site_exists = Path(site_dir).exists()
    _check("not_public", not site_exists and not published,
           f"_site/{slug} {'존재' if site_exists else '없음'}, published_url {'있음' if published else '없음'}")

    auto_entry = auto_entry if isinstance(auto_entry, dict) else {}
    tier_evidence = {
        "compute_type": auto_entry.get("compute_type"),
        "date_fields": auto_entry.get("date_fields") or [],
        "hint": ("date_based_custom/date_fields가 있어 Tier2-B 후보일 수 있음(참고 근거 — 확정 아님)"
                 if auto_entry.get("compute_type") == "date_based_custom" or auto_entry.get("date_fields")
                 else "티어를 제안할 근거 없음 — 관리자가 직접 판단"),
    }
    fp_src = {k: row.get(k) for k in ("id", "slug", "name", "category", "template_id", "formula",
                                     "input_schema", "output_schema", "labels", "seo_desc", "published_url")}
    fingerprint = hashlib.sha256(json.dumps({"row": fp_src, "auto": auto_entry, "tpl": tpl is not None},
                                            ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()
    schema = _orphan_json(row.get("input_schema"), {})
    return {
        "slug": slug, "recoverable": all(c["ok"] for c in checks), "checks": checks,
        "fingerprint": fingerprint, "row": row, "auto_entry": auto_entry, "category": category,
        "confirmed_data": {"name": name, "category": category, "template_id": tid or None,
                           "has_formula": bool(row.get("formula")),
                           "input_fields": sorted(schema.keys()) if isinstance(schema, dict) else [],
                           "registry_auto_present": bool(auto_entry)},
        "missing_data": [c["detail"] for c in checks if not c["ok"]],
        "unrecoverable_fields": list(ORPHAN_RECOVERY_UNRECOVERABLE),
        "tier_evidence": tier_evidence,
    }


def _public_diagnosis(d: dict) -> dict:
    return {k: d[k] for k in ("slug", "recoverable", "checks", "confirmed_data", "missing_data",
                              "unrecoverable_fields", "tier_evidence")}


def prepare_orphan_recovery(slug: str, actor_id: str) -> dict:
    """쓰기 없는 복구 미리보기. 판정을 모두 통과할 때만 1회용 토큰을 발급한다."""
    _validate_slug(slug)
    d = _diagnose_orphan(slug)
    out = {**_public_diagnosis(d), "token": None, "expires_in": None,
           "allowed_tiers": [{"tier": t, "tier_subtype": s} for t, s in ORPHAN_RECOVERY_ALLOWED_TIERS],
           "writes_on_confirm": ["docs/registry/<category>_af.yaml 엔트리 1개 추가(status: HOLD)"],
           "not_touched": list(ORPHAN_RECOVERY_NOT_TOUCHED)}
    if not d["recoverable"]:
        return out
    token = _secrets.token_urlsafe(32)
    now = _time.monotonic()
    with _orphan_recovery_lock:
        _purge_expired_orphan_tokens(now)
        _orphan_recovery_tokens[token] = {"slug": slug, "actor_id": actor_id, "fingerprint": d["fingerprint"],
                                          "expires": now + ORPHAN_RECOVERY_TOKEN_TTL_SECONDS}
    return {**out, "token": token, "expires_in": ORPHAN_RECOVERY_TOKEN_TTL_SECONDS}


def confirm_orphan_recovery(slug: str, token: str, confirm_slug: str, tier, tier_subtype,
                            actor_id: str, auth_mode: str) -> dict:
    """토큰은 성공/실패와 무관하게 1회 사용 후 폐기한다. 검증이 하나라도 실패하면 아무것도 쓰지 않는다."""
    from datetime import datetime, timezone
    from modules import app_factory as AF
    from modules import registry_loader as RL

    _validate_slug(slug)
    with _orphan_recovery_lock:
        rec = _orphan_recovery_tokens.pop(token, None) if isinstance(token, str) else None
    if (rec is None or rec["expires"] <= _time.monotonic() or rec["slug"] != slug
            or rec["actor_id"] != actor_id or confirm_slug != slug):
        raise CalculatorOrphanRecoveryError("CONFIRMATION_INVALID",
                                            "복구 확인이 유효하지 않습니다. 복구 미리보기부터 다시 진행하세요.")
    if isinstance(tier, bool) or (tier, tier_subtype) not in ORPHAN_RECOVERY_ALLOWED_TIERS:
        raise CalculatorOrphanRecoveryError(
            "TIER_REQUIRED", "관리자가 tier(1 또는 2)와 필요한 subtype(Tier2-B는 'B')을 명시해야 합니다.")

    if not AF._SAVE_APP_LOCK.acquire(timeout=ORPHAN_RECOVERY_LOCK_TIMEOUT_SECONDS):
        raise CalculatorOrphanRecoveryError("LOCK_FAILED", "저장 잠금을 얻지 못했습니다. 미리보기부터 다시 진행하세요.")
    try:
        d = _diagnose_orphan(slug)
        if not d["recoverable"]:
            raise CalculatorOrphanRecoveryError("NOT_RECOVERABLE", "재검증에 실패했습니다 — 수동 검토 대상입니다.",
                                                _public_diagnosis(d))
        if d["fingerprint"] != rec["fingerprint"]:
            raise CalculatorOrphanRecoveryError("TARGET_CHANGED",
                                                "미리보기 이후 대상 데이터가 바뀌었습니다. 미리보기부터 다시 진행하세요.")
        is_date_custom = d["auto_entry"].get("compute_type") == "date_based_custom"
        if is_date_custom != (tier_subtype == "B"):
            raise CalculatorOrphanRecoveryError(
                "TIER_CONFLICT", "지정한 subtype과 registry_auto의 compute_type 근거가 충돌합니다 — 수동 검토 대상입니다.")

        row = d["row"]
        app = {
            "name": row.get("name", ""), "category": row.get("category", ""),
            "formula": _orphan_json(row.get("formula"), ""),
            "input_schema": _orphan_json(row.get("input_schema"), {}),
            "output_schema": _orphan_json(row.get("output_schema"), {}),
            "labels": _orphan_json(row.get("labels"), {}),
            "seo_desc": row.get("seo_desc", "") or "",
        }
        if d["auto_entry"].get("compute_rules"):
            app["compute_rules"] = d["auto_entry"]["compute_rules"]
        entry = AF._build_v3_entry(app, slug, tier=tier, contract=None)
        entry["status"] = "HOLD"
        if tier_subtype == "B":
            entry.update({"tier_subtype": "B", "html_source": "template_db", "compute_type": "date_based_custom"})
        entry.pop("formula_confirmation", None)
        entry["recovered_from_orphan"] = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "by": str(actor_id), "auth_mode": str(auth_mode),
            "tier_set_by_admin": True, "tier": tier, "tier_subtype": tier_subtype,
            "tier_evidence": d["tier_evidence"], "unrecoverable_fields": list(ORPHAN_RECOVERY_UNRECOVERABLE),
            "fingerprint": d["fingerprint"],
        }
        try:
            AF._write_registry_v3(slug, entry, d["category"])
        except Exception as e:  # noqa: BLE001
            raise CalculatorOrphanRecoveryError(
                "RECOVERY_WRITE_FAILED",
                f"v3 Registry 재등록에 실패했습니다({type(e).__name__}) — DB·템플릿은 변경되지 않았습니다.")
        restored = RL.load_registry_v3(force=True).get(slug) or {}
        if restored.get("status") != "HOLD" or restored.get("source") != "app_factory":
            raise CalculatorOrphanRecoveryError("RECOVERY_VERIFY_FAILED", "재등록 후 검증에 실패했습니다 — 수동 확인 필요.")
    finally:
        AF._SAVE_APP_LOCK.release()
    return {"ok": True, "slug": slug, "status": "HOLD", "tier": tier, "tier_subtype": tier_subtype,
            "registry_file": f"{AF._category_to_af_yaml(d['category'])}.yaml",
            "recovered_from_orphan": entry["recovered_from_orphan"],
            "message": "✅ v3 Registry에 HOLD로 재등록했습니다. formula 재확정·체크리스트·법률 검토 등 기존 Gate는 별도입니다."}
