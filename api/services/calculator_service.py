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

    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    input_schema = _parse_json_field(calc.get("input_schema"), {})
    ok, msg = formula_engine.validate_formula(formula, input_schema, slug=slug)
    if not ok:
        raise CalculatorFormulaValidationError(msg)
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
    _get_calc_or_raise(slug)

    ok, msg = app_factory.promote_to_ready(slug)
    if not ok:
        raise CalculatorPromoteError(msg)
    return {"slug": slug, "status": "READY", "message": msg}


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
    except (ValueError, RuntimeError) as e:
        raise CalculatorChecklistError(str(e))

    return {"slug": slug, "items": current}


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
        try:
            b = build_calculator(resolved_slug)
            build = {"ok": bool(b.get("ok")), "stage": b.get("stage"),
                     "message": b.get("message"), "snapshot_dir": b.get("snapshot_dir")}
        except CalculatorNotFound as e:
            build = {"ok": False, "stage": "registry",
                     "message": f"Build 대상 조회 실패(v3 Registry/DB): {e}", "snapshot_dir": None}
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


# ══════════════════════════════════════════════════════════════════════════
# P0-2: Build/Deploy — dashboard.py "🧮 계산기 관리" 탭의 "🧮 생성"→QA→"🚀 배포"
# 흐름과 동일한 함수를 재사용한다(modules/app_generator.py, modules/review_center.py,
# modules/github_deployer.py, modules/site_snapshot.py — 전부 기존 코드, 새 생성/QA/
# 배포 로직을 만들지 않음). Streamlit과 달리 여기서는 사람이 화면 사이를 오가며
# 상태를 유지할 수 없으므로(무상태 API), build_calculator()가 매 호출마다
# generate→HTML완결성(P0-1)→Formula→pre_build_qa를 전부 새로 실행해 항상 "지금
# DB 상태 기준" 결과를 반환한다 — 이전 호출의 스냅샷을 신뢰하지 않는다.
# ══════════════════════════════════════════════════════════════════════════

def build_calculator(slug: str) -> dict:
    """계산기 1건의 정적 웹앱(index.html/style.css/script.js)을 재생성하고,
    Formula Hard Gate + HTML/JS 완결성(P0-1) + 기존 pre_build_qa(10단계)를
    전부 통과한 경우에만 data/workspace/_site/{slug}/에 스냅샷을 쓴다.

    반환 dict의 "ok"가 False면 스냅샷은 쓰지 않는다(호출측은 성공으로
    간주하거나 DB/Registry를 변경하면 안 된다)."""
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    from modules import app_generator as AG
    from modules.review_center import validate_html_js_completeness, pre_build_qa
    from modules.site_snapshot import write_site_snapshot

    prev_files = read_site_snapshot(cfg, calc)
    try:
        files = AG.generate_calculator(calc, cfg)
    except Exception as e:
        return {
            "ok": False, "slug": slug, "stage": "generate",
            "message": f"HTML/CSS/JS 생성 실패: {e}",
            "formula_valid": None, "formula_message": None,
            "html_completeness": None, "qa_steps": [], "snapshot_dir": None,
        }

    formula_ok = bool(files.get("_formula_valid", True))
    formula_msg = files.get("_formula_msg", "")

    html_ok, html_msg, html_steps = validate_html_js_completeness(files.get("index.html", ""))

    qa_steps = pre_build_qa(calc, cfg, prev_files=prev_files)
    qa_ok = all(s["passed"] or s["skipped"] for s in qa_steps)

    all_ok = formula_ok and html_ok and qa_ok
    snapshot_dir = None
    if all_ok:
        snapshot_dir = write_site_snapshot(cfg, calc, files)

    return {
        "ok": all_ok,
        "slug": slug,
        "stage": "build",
        "message": "✅ Build 완료" if all_ok else "❌ Build 차단 — 아래 검사 결과를 확인하세요",
        "formula_valid": formula_ok,
        "formula_message": formula_msg,
        "html_completeness": {"ok": html_ok, "message": html_msg, "steps": html_steps},
        "qa_ok": qa_ok,
        "qa_steps": qa_steps,
        "snapshot_dir": snapshot_dir,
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

    build_result = build_calculator(slug)
    if not build_result["ok"]:
        return {
            "ok": False, "slug": slug, "stage": "build",
            "blocked_reason": "🔒 Build 실패 — 배포 전 검증(Formula/HTML완결성/QA)을 통과하지 못했습니다.",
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

    from modules import github_deployer as GH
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

    from modules.calculator_faq_generator import generate_faq
    try:
        faq = generate_faq(cfg, calc)
    except Exception as e:
        return {"ok": False, "slug": slug, "saved": False,
                "blocked_reason": f"FAQ 생성 실패: {e}",
                "qa": {"ok": False, "failed": []}, "content": None}

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(calc, faq=faq, other_calc_names=_other_calculator_names(slug))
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


def generate_calculator_content_body(slug: str) -> dict:
    calc, _v3_reg, cfg = _get_calc_or_raise(slug)
    blocked = _content_generation_blocked_reason(slug)
    if blocked:
        return {"ok": False, "slug": slug, "saved": False, "blocked_reason": blocked,
                "qa": {"ok": False, "failed": []}, "content": None}

    from content.calculator.writer import generate_article
    try:
        from modules.law_ssot import get_ssot_prompt_block
        law_block = get_ssot_prompt_block(slug)
    except Exception:
        law_block = ""
    try:
        article = generate_article(cfg, calc, law_ssot_block=law_block)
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

    all_fails = qa_fails + legal_fails
    ok = len(all_fails) == 0
    result = {
        "ok": True, "slug": slug, "saved": False,
        "blocked_reason": None if ok else "QA/법정수치 검증 실패 — 저장하지 않음(아래 실패 목록 확인)",
        "qa": {"ok": ok, "failed": all_fails},
        "content": {"article_content": article},
    }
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
    try:
        gen = auto_generate_all(cfg, calc, save=False, auto_review=True)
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

    from modules.content_qa import run_generation_qa
    qa_ok, qa_fails = run_generation_qa(
        calc, seo=seo, faq=faq, article=article, img=img,
        other_calc_names=_other_calculator_names(slug), require_article=True)
    if not qa_ok:
        return {"ok": True, "slug": slug, "saved": False,
                "blocked_reason": "결정적 QA 실패 — 저장하지 않음(아래 실패 목록 확인)",
                "qa": {"ok": False, "failed": qa_fails}, "review": review, "content": content}

    review_status = gen.get("review_status")
    if review_status not in ("AUTO_APPROVED", "AUTO_REWRITTEN"):
        return {"ok": True, "slug": slug, "saved": False,
                "blocked_reason": f"AI Review 상태 '{review_status}' — 저장 조건(AUTO_APPROVED/"
                                   f"AUTO_REWRITTEN) 미충족으로 저장하지 않음",
                "qa": {"ok": True, "failed": []}, "review": review, "content": content}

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
            "qa": {"ok": True, "failed": []}, "review": review, "content": content}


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
    all_samples_pass = bool(result.get("valid")) and len(failed) == 0
    if all_samples_pass and test_cases:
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
            pre_gen_validation = _run_sample_validation(formula, input_fields, test_cases)
            formula_status = pre_gen_validation["formula_status"]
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
            post_gen_validation = _run_sample_validation(
                app.get("formula"), list(app.get("input_schema", {}).keys()) or input_fields,
                contract["test_cases"])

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
            validation = _run_sample_validation(formula, contract.get("input_fields") or [],
                                                contract.get("test_cases") or [])
            if not validation["all_samples_pass"]:
                return {"ok": False, "formula_status": contract.get("formula_status"),
                        "validation": validation,
                        "message": "Formula 검증을 통과해야 확정할 수 있습니다."}
            new_status = "operator_confirmed"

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
