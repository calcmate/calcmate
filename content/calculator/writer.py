# -*- coding: utf-8 -*-
"""
modules/calculator_content_generator.py — 계산기 블로그 본문 생성 + 전체 자동생성 (SalaryMate)

generate_article(): 서론→설명→계산방법→예시→주의사항→FAQ→CTA 구조, 2000자+ HTML
auto_generate_all(): SEO→FAQ→본문→이미지프롬프트→DB저장(Repository) 일괄 실행

모델 규칙: 본문=MODEL_WRITER, (선택)검수=MODEL_EDITOR. 데이터 저장은 Repository 경유.
"""
import json
import re
from datetime import datetime, timezone

from modules.ai_provider import build_provider_for_role, retry_call
from modules.logger import get_logger, BudgetTracker
from . import prompt as PM
from modules import cleaner
from modules.calculator_seo_generator import _seo_pair
from modules.calculator_faq_generator import generate_faq
from modules.calculator_image_prompt_generator import _image_pair

LOG = get_logger()


def _load_valid_calculators_block(cfg: dict) -> str:
    """SQLite MAIN(calculators, status=active)에서 valid 계산기 목록 문자열을 만든다.

    STEP125: PM._VALID_CALCULATORS(하드코딩, 2026-08 기준 11개)가 stale해진 문제를
    calculators SQLite MAIN(STEP90~122에서 확정된 authoritative source, Sheets/
    Registry v3가 아님)에서 동적으로 조회해 해결한다. get_calculator_storage_adapter()
    (adapters/db/factory.py)를 그대로 재사용 — 신규 저장소 접근 경로를 만들지 않는다.
    조회 실패 시(테스트 등에서 cfg가 최소 구성일 때) 기존 정적 목록으로 안전하게 폴백한다.
    """
    try:
        from adapters.db.factory import get_calculator_storage_adapter
        from repositories.calculator_repository import CalculatorRepository
        active = CalculatorRepository(get_calculator_storage_adapter(cfg)).get_active()
        lines = [f"- {c.get('name', '')} ({c.get('slug', '')})"
                 for c in active if c.get("slug")]
        if lines:
            return "\n".join(sorted(lines)) + "\n"
    except Exception as e:
        LOG.warning("valid calculator 목록 SQLite MAIN 조회 실패 — 기존 정적 목록으로 폴백: %s", e)
    return PM._VALID_CALCULATORS


def generate_article(cfg: dict, calc: dict, seo: dict = None, faq: list = None,
                     review: bool = False, example_context: dict = None, intent: str = None,
                     law_ssot_block: str = "", *, _metadata_sink: dict = None) -> str:
    """블로그 본문 HTML 생성(2000자+). review=True면 Editor 검수 1회.
    law_ssot_block: modules.law_ssot.get_ssot_prompt_block(slug) 결과(SSOT 법정수치 지시문).
    빈 문자열이면 기존과 동일하게 동작(no-op).

    OPENAI_API_KEY 등 provider 자격 증명이 없으면 build_provider_for_role()이 자연스럽게
    KeyError를 던지고, retry_call()이 재시도 후 그대로 전파한다(운영 모드에서 mock 결과가
    정상 생성 결과처럼 보이면 안 되므로 — 계산기와 무관한 하드코딩된 mock 본문을 반환하던
    이전 동작(P0-4에서 제거됨)은 계산기 종류에 관계없이 동일한 mock이 저장되는 cross-
    calculator contamination 버그였다). SEO/FAQ/이미지 생성기와 달리 본문은 실패 시
    calc-특정적 안전 기본값이 없으므로, 여기서는 예외를 그대로 올려 호출측이 "생성 실패"로
    명확히 처리하도록 한다.

    _metadata_sink: CALCMATE-BLOG-GEN-METADATA-03 — 재현성 metadata 수집 전용 선택적
    keyword-only 인자. None이 아니면, 실제로 이 호출에서 LLM에 전달된 (system, user,
    provider, model)을 이 dict에 그대로 채운다(반환형은 여전히 str로 무변경). 호출마다
    새로 생성된 개별 dict만 전달되므로 모듈 전역 상태를 전혀 사용하지 않는다 — 동시
    호출 간 값이 섞일 수 없다."""
    valid_calculators = _load_valid_calculators_block(cfg)
    system, user = PM.get_article_prompt(calc, seo, faq, example_context, intent=intent,
                                          law_ssot_block=law_ssot_block,
                                          valid_calculators=valid_calculators)
    provider, model = build_provider_for_role("writing", cfg)   # MODEL_WRITER

    if _metadata_sink is not None:
        _metadata_sink["system"] = system
        _metadata_sink["user"] = user
        _metadata_sink["provider"] = type(provider).__name__
        _metadata_sink["model"] = model

    def _call():
        return provider.chat(system, user, model, max_tokens=4000)

    text, tokens = retry_call(_call, cfg.get("MAX_RETRY_COUNT", 3))
    try:
        BudgetTracker(cfg).record(model, tokens)
    except Exception as _e:
        LOG.warning("토큰 비용 기록 실패: %s", _e)
    html = cleaner.parse_html_body(text)
    html = cleaner.strip_prompt_artifacts(html)
    html = cleaner.normalize_html_output(html)

    if review:
        try:
            rprov, rmodel = build_provider_for_role("review", cfg)  # MODEL_EDITOR
            rtext, rtok = rprov.chat(
                "다음 HTML 글의 문법/가독성을 다듬되 구조와 분량을 유지하라. "
                "AI 티 표현 금지. [BODY_HTML_START]...[BODY_HTML_END]로 감싸 반환.",
                html, rmodel, max_tokens=4000)
            try:
                BudgetTracker(cfg).record(rmodel, rtok)
            except Exception:
                pass
            html = cleaner.parse_html_body(rtext) or html
            html = cleaner.normalize_html_output(html)
        except Exception as e:
            LOG.warning("본문 검수 실패(무시): %s", e)
    return html


# CQ24-D3 패키지 B: SSOT 값 중 G-NUMSCAN 근거로 인정하는 엄격한 형식(앞뒤 공백 제거만 허용).
_SSOT_MONEY_RE = re.compile(r"^(\d{1,3}(,\d{3})+|\d+)원$")
_SSOT_PERCENT_RE = re.compile(r"^\d+(\.\d+)?%$")
# 숫자·쉼표·소수점·부호·범위 기호와 단위만으로 된 값 — 형식만 틀린 경우(UNSUPPORTED_FORMAT)를 문맥 결합 값과 구분한다.
_SSOT_NUMERIC_LIKE_RE = re.compile(r"^[\d,.\s+\-~]+\s*(만\s*원|천\s*원|억\s*원|억|원|%|퍼센트)?$")


def _parse_ssot_number(s: str):
    """허용 문법에 맞으면 (kind, value), 아니면 None. money는 원 단위 int, percent는 float."""
    if _SSOT_MONEY_RE.match(s):
        return "money", int(s[:-1].replace(",", ""))
    if _SSOT_PERCENT_RE.match(s):
        return "percent", float(s[:-1])
    return None


def _ssot_number_pool(items) -> dict:
    """SSOT content_ssot.items → 단위별 G-NUMSCAN 근거 풀(순수 함수, 패키지 B).

    반환 {"values": {"money": [int], "percent": [float]}, "excluded": [{..., "reason"}], "evidence": [...]}.
    - 예시 입출력 숫자는 넣지 않는다(단위 정보 없음). numscan의 "any" 풀은 쓰지 않는다 — money는 money끼리,
      percent는 percent끼리만 비교된다.
    - 적용 순서: 금지값 충돌(FORBIDDEN_CONFLICT, 같은 slug의 모든 forbidden_in_content 대상) →
      금액 금지(AMOUNT_BAN, forbid_amounts 항목이 하나라도 있으면 slug 전체 금액) → 허용 문법.
    - 허용 문법 밖: 숫자형 값 UNITLESS, 비문자열 NOT_STRING, 형식 오류 UNSUPPORTED_FORMAT,
      문맥 결합("건보료의 13.14%", "취득일로부터 14일 이내", 조문 등) CONTEXTUAL, 숫자 없는 서술 NON_NUMERIC.
    - effective_period는 evidence/excluded에 그대로 기록만 한다(날짜 비교·만료 판정 없음, P-2).
    """
    values = {"money": [], "percent": []}
    excluded, evidence = [], []
    items = items if isinstance(items, list) else []
    dict_items = [it for it in items if isinstance(it, dict)]
    forbidden_raw = set()
    for it in dict_items:
        forb = it.get("forbidden_in_content")
        for f in (forb if isinstance(forb, list) else []):
            if isinstance(f, str) and f.strip():
                forbidden_raw.add(f.strip())
    forbidden_parsed = {p for p in (_parse_ssot_number(f) for f in forbidden_raw) if p}
    amount_ban = any(it.get("forbid_amounts") for it in dict_items)

    for idx, it in enumerate(items):
        if not isinstance(it, dict):
            excluded.append({"index": idx, "item": None, "value": None, "reason": "NOT_MAPPING"})
            continue
        raw = it.get("value")
        rec = {"index": idx, "item": it.get("item"), "value": raw}
        if it.get("effective_period"):
            rec["effective_period"] = it.get("effective_period")
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            excluded.append({**rec, "reason": "UNITLESS"})
            continue
        if not isinstance(raw, str):
            excluded.append({**rec, "reason": "NOT_STRING"})
            continue
        s = raw.strip()
        parsed = _parse_ssot_number(s)
        if s in forbidden_raw or (parsed is not None and parsed in forbidden_parsed):
            excluded.append({**rec, "reason": "FORBIDDEN_CONFLICT"})
            continue
        if amount_ban and (s.endswith("원") or (parsed is not None and parsed[0] == "money")):
            excluded.append({**rec, "reason": "AMOUNT_BAN"})
            continue
        if parsed is None:
            if not re.search(r"\d", s):
                reason = "NON_NUMERIC"
            elif _SSOT_NUMERIC_LIKE_RE.match(s):
                reason = "UNSUPPORTED_FORMAT"
            else:
                reason = "CONTEXTUAL"
            excluded.append({**rec, "reason": reason})
            continue
        kind, value = parsed
        if value not in values[kind]:
            values[kind].append(value)
        evidence.append({**rec, "kind": kind, "parsed": value})
    return {"values": values, "excluded": excluded, "evidence": evidence}


def _utcnow() -> str:
    """관찰 시각(UTC, ISO-8601 "Z"). 기록 계층에서만 부여하며 어떤 지문에도 넣지 않는다(테스트에서 고정 가능)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_content_observation(calc: dict, article_html: str, faq, example_context: dict = None,
                             *, scope: str = "legacy", skip_policy: dict | None = None,
                             now_iso: str | None = None) -> dict:
    """CQ24-D3 W3 관찰 모드 판정(modules.content_gate W2 순수 함수 사용). 반환값에 첨부만 하고 저장·차단하지 않는다.

    scope: 신규 대상 판별 기준이 미결이므로 기본은 "legacy"(G-LEGAL 본문만). G-CALC는 엔진 실행·본문 대응
    블록 확인을 아직 하지 않으므로 NOT_CHECKED가 된다. 관찰 계산 중 예외는 결과의 error로만 남긴다.

    패키지 E 증거 메타데이터: gate_version·numscan_version·calc_id·observed_at(오류 경로에도 기록),
    policy_fingerprint(필수 게이트 G-LEGAL-CURRENT·G-CALC·G-NUMSCAN), ssot_items_hash.
    입력 지문·엔진 해시는 콘텐츠 생성 단계에서 확보할 수 없으므로 값을 만들지 않고 null+사유로 남긴다(W5)."""
    from modules.content_gate import fingerprint as FP, numscan as NS, verdict as V
    slug = str(calc.get("slug", "") or "")
    meta = {"gate_version": V.GATE_VERSION, "numscan_version": NS.NUMSCAN_VERSION,
            "calc_id": None, "observed_at": None}
    try:
        cid = calc.get("id")
        meta["calc_id"] = cid if cid not in (None, "") else None
        meta["observed_at"] = _utcnow()
    except Exception as e:  # noqa: BLE001 — 메타데이터 실패가 관찰·저장을 막지 않게 한다(값은 null 유지)
        LOG.warning("[auto-gen] 관찰 메타데이터 일부 확보 실패: %s", e)
    try:
        if isinstance(faq, str):
            try:
                faq = json.loads(faq)
            except (ValueError, TypeError):
                pass   # 형식 오류는 G-NUMSCAN ERROR로 드러난다
        ssot_version = None
        try:
            from modules.law_ssot import get_slug_entry, get_ssot_version as _get_ssot_version
            entry = get_slug_entry(slug) if slug else {}
            ssot_status, items = V.determine_ssot_status({slug: entry} if entry else {}, slug)
            ssot_version = _get_ssot_version(slug) if slug else None
        except Exception:
            ssot_status, items = V.determine_ssot_status(None, slug, load_error=True)
            ssot_version = None
        from modules.content_integrity import check_g_legal_current
        if now_iso is None:
            from datetime import datetime, timezone
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        g_legal = V.evaluate_g_legal(ssot_status=ssot_status, slug=slug, article_html=article_html or "",
                                      faq=faq if isinstance(faq, list) else [], scope=scope,
                                      legal_checker=check_g_legal_current,
                                      skip_policy=skip_policy, now_iso=now_iso)
        examples = (example_context or {}).get("verified_examples") if example_context else None
        g_calc = V.evaluate_g_calc(examples=examples)
        # S6-5c defaults; final values are filled after policy_fp is computed.
        _engine = {"basis": None, "hash": None, "reason": "NOT_AVAILABLE_AT_CONTENT_STAGE"}
        _input_fingerprint = None
        _input_fp_reason = "DEFERRED_W5"
        # 패키지 B: 근거는 같은 slug SSOT의 단위별 값만(예시 숫자·"any" 풀 미사용 — B-02 교차 오검증 방지).
        ssot_pool = _ssot_number_pool(items)
        num = NS.scan(article_html or "", faq, ssot_pool["values"])
        decision = V.final_verdict(gates=[g_legal, g_calc], required_gate_ids=(V.G_LEGAL, V.G_CALC), numscan=num)
        policy_fp = V.current_policy_fingerprint(
            numscan_version=meta["numscan_version"], tolerance_policy_ref=None, skip_policy_refs=[],
            required_gates_set=[V.G_LEGAL, V.G_CALC, V.G_NUMSCAN])   # E-1 승인 집합
        # S6-5c (D-3 A): policy_fp 확보 후 engine·input_fingerprint를 채운다.
        _has_examples = isinstance(examples, list) and len(examples) > 0
        _provenance = (example_context or {}).get("engine_provenance") if isinstance(example_context, dict) else None
        if not _has_examples:
            _engine = {"basis": None, "hash": None, "reason": "EXAMPLES_MISSING"}
            _input_fp_reason = "EXAMPLES_MISSING"
        elif not isinstance(_provenance, dict):
            _engine = {"basis": None, "hash": None, "reason": "PROVENANCE_MISSING"}
            _input_fp_reason = "PROVENANCE_MISSING"
        else:
            _hash = _provenance.get("hash")
            _reason = _provenance.get("reason")
            if FP.is_sha256(_hash):
                _engine = {"basis": "deployed", "hash": _hash, "reason": None}
                try:
                    _fp = FP.build_input_fingerprint(
                        target_slug=slug,
                        calc_id=meta["calc_id"],
                        content_hash=FP.content_hash(article_html or ""),
                        ssot_status=ssot_status,
                        ssot_version=ssot_version,
                        ssot_items_hash=FP.ssot_items_hash(ssot_status, items),
                        examples_hash=FP.examples_hash(examples),
                        engine_basis="deployed",
                        engine_hash=_hash,
                        gate_version=V.GATE_VERSION,
                        policy_fingerprint=policy_fp,
                    )
                    FP.validate_fingerprint_hashes(_fp)
                    _input_fingerprint = _fp
                    _input_fp_reason = None
                except Exception:  # noqa: BLE001 — 형식 오류를 사유로 남긴다
                    _engine = {"basis": None, "hash": None, "reason": "ENGINE_HASH_INVALID"}
                    _input_fp_reason = "ENGINE_HASH_INVALID"
            else:
                if isinstance(_reason, str) and _reason.strip():
                    _engine_reason = _reason.strip()
                elif _hash is None:
                    _engine_reason = "ENGINE_HASH_UNAVAILABLE"
                else:
                    _engine_reason = "ENGINE_HASH_INVALID"
                _engine = {"basis": None, "hash": None, "reason": _engine_reason}
                if _hash is None:
                    _input_fp_reason = "ENGINE_HASH_UNAVAILABLE"
                else:
                    _input_fp_reason = "ENGINE_HASH_INVALID"
        return {
            "mode": "observe", "scope": scope, "slug": slug, **meta,
            "policy_fingerprint": policy_fp,
            "ssot_status": ssot_status,
            "ssot_version": ssot_version,
            "ssot_items_hash": FP.ssot_items_hash(ssot_status, items),
            "content_hash": FP.content_hash(article_html or ""),
            "examples_hash": FP.examples_hash(examples) if isinstance(examples, list) else None,
            "input_fingerprint": _input_fingerprint,
            "input_fingerprint_reason": _input_fp_reason,
            "engine": _engine,
            "gates": [g_legal, g_calc],
            "numscan": {"status": num["status"], "unverified": num["unverified"],
                        "legal_claims": num["legal_claims"]},
            "review_items_hash": NS.review_items_hash(num),
            # 근거 풀 기록(P-2 적용 기간 보존, P-3 FORBIDDEN_CONFLICT 등 제외 사유) — 관찰 반환 전용, 저장하지 않음
            "ssot_evidence": {"values": ssot_pool["values"], "excluded": ssot_pool["excluded"],
                              "evidence": ssot_pool["evidence"]},
            "verdict": decision,
        }
    except Exception as e:  # noqa: BLE001 — 관찰 실패가 생성·저장을 바꾸지 않게 한다
        LOG.warning("[auto-gen] 콘텐츠 판정 관찰 실패(생성은 계속): %s", e)
        return {"mode": "observe", "slug": slug, **meta, "error": f"{type(e).__name__}: {e}", "verdict": None}


def auto_generate_all(cfg: dict, calc: dict, save: bool = True, review: bool = False,
                      auto_review: bool = True, example_context: dict = None,
                      protect_existing: bool = False) -> dict:
    """전체 자동 생성: SEO→FAQ→본문→이미지프롬프트→(AI Reviewer 검수/자동수정)→DB저장.
    calc는 calculators 행(dict, 'id' 포함). 반환: 생성 결과 dict(review_* 포함).
    auto_review=True면 calculator_reviewer로 검수 후 REWRITE 시 자동 재생성.
    protect_existing=True면 기존 article_content가 존재하면 DB 저장을 건너뜀 (Golden 10 보호)."""
    name = calc.get("name", "")
    slug = calc.get("slug", "")
    LOG.info("[auto-gen] 시작: %s (slug=%s)", name, slug)

    # ── Golden 10 보호장치 ──
    # protect_existing=True이거나 slug가 Golden 10인 경우,
    # 기존 article_content가 있으면 덮어쓰지 않는다.
    _is_protected = False
    if protect_existing and calc.get("article_content"):
        _is_protected = True
        LOG.info("[auto-gen] 기존 콘텐츠 보호: %s — article_content 존재, DB 저장 건너뜀", slug)
    else:
        try:
            from content.blog import is_golden10
            if is_golden10(slug) and calc.get("article_content"):
                _is_protected = True
                LOG.info("[auto-gen] Golden 10 보호: %s — article_content 존재, DB 저장 건너뜀", slug)
        except Exception:
            pass

    # 1) SEO
    try:
        seo = _seo_pair(cfg, calc)
    except Exception as e:
        LOG.warning("[auto-gen] SEO 실패→기본값: %s", e)
        seo = {"seo_title": f"{datetime.now().year} {name} | 자동 계산",
               "seo_description": f"{name} 계산 방법과 기준을 확인하세요."}

    # 2) FAQ — CALCMATE-BLOG-QUALITY-STEP135: 본문과 동일한 example_context를 그대로 전달
    faq = generate_faq(cfg, calc, example_context=example_context)

    # 3) 본문 — SSOT 법정수치 지시문 주입(content_ssot 없는 slug는 빈 문자열 → 기존 동작 유지)
    from modules.law_ssot import get_ssot_prompt_block
    law_ssot_block = get_ssot_prompt_block(slug)
    article = generate_article(cfg, calc, seo, faq, review=review, example_context=example_context,
                               law_ssot_block=law_ssot_block)

    # 4) 이미지 프롬프트
    img = _image_pair(cfg, calc)

    # 5) AI Reviewer 자동 검수/수정 (REWRITE 시 SEO/FAQ/본문 재생성)
    review_fields = {}
    if auto_review:
        try:
            from modules.calculator_reviewer import auto_review_and_fix
            gen = {
                "id": calc.get("id", ""), "name": name, "category": calc.get("category", ""),
                "slug": slug,
                "formula": calc.get("formula", ""),
                "input_schema": calc.get("input_schema", ""),
                "output_schema": calc.get("output_schema", ""),
                "seo_title": seo["seo_title"], "seo_description": seo["seo_description"],
                "faq": faq, "article_content": article,
            }
            gen = auto_review_and_fix(cfg, gen, example_context=example_context)
            # 검수/수정 결과 반영
            seo = {"seo_title": gen["seo_title"], "seo_description": gen["seo_description"]}
            faq = gen["faq"]; article = gen["article_content"]
            review_fields = {k: gen[k] for k in
                             ("review_status", "review_score", "review_reason",
                              "review_attempts", "reviewed_at") if k in gen}
        except Exception as e:
            LOG.warning("[auto-gen] 리뷰어 연결 실패(생성물은 유지): %s", e)

    # STEP 28-26: DB 저장 직전 SSOT 법정수치 검증(논블로킹 warning — 실패해도 저장은 계속 진행).
    # STEP 28-20에서 generate_calculator()에 연결한 기존 게이트를 그대로 재사용(신규 파서 없음).
    try:
        from modules.content_integrity import check_g_legal_current
        _legal_fails = check_g_legal_current(article, slug)
    except Exception as _e:
        _legal_fails = [{"gate": "G-LEGAL-CURRENT", "grade": "error", "detail": f"게이트 실행 오류: {_e}"}]
    if _legal_fails:
        LOG.warning("[auto-gen] G-LEGAL-CURRENT 불일치 감지(저장은 계속 진행): %s -> %s",
                    slug, [f.get("detail") for f in _legal_fails])

    # STEP140: example_context(STEP132 builder의 verified_examples)의 검증된 금액이
    # 본문에 실제로 등장하는지 확인(논블로킹 warning — check_g_legal_current와 동일한
    # 성격, 실패해도 저장은 계속 진행). intent는 새 mapping을 만들지 않고 기존
    # get_article_prompt()/get_faq_prompt()가 쓰는 것과 동일한 helper를 재사용한다.
    try:
        from modules.content_integrity import check_g_calc
        _g_calc_intent = PM._get_intent_from_category(calc)
        _g_calc_fails = check_g_calc(article, example_context=example_context, intent=_g_calc_intent)
    except Exception as _ge:
        _g_calc_fails = [{"gate": "G-CALC", "grade": "error", "detail": f"게이트 실행 오류: {_ge}"}]
    if _g_calc_fails:
        LOG.warning("[auto-gen] G-CALC 불일치 감지(저장은 계속 진행): %s -> %s",
                    slug, [f.get("detail") for f in _g_calc_fails])

    # CQ-11: content 본문 숫자 ↔ verified_examples 엔진 결과 불일치 검사.
    # 불일치 시 DB 저장을 차단한다(observe-only 게이트가 아닌 blocking).
    _content_parity_passed = True
    try:
        from modules.content_examples import check_article, load_spec
        if load_spec(slug) is not None:
            # AP-8.3(CQ-20 3단계): 예시 파일이 있으면 문장 단위로 비교한다.
            _content_parity_passed, _content_parity_detail = check_article(calc, article, faq, cfg)
        else:
            from modules.review_center import _content_example_engine_parity_check
            _content_parity_passed, _content_parity_detail = _content_example_engine_parity_check(calc, article)
    except Exception as _pe:
        _content_parity_passed = False
        _content_parity_detail = f"❌ parity check 오류: {_pe}"
    if not _content_parity_passed:
        LOG.warning("[auto-gen] CQ-11 content↔engine 불일치 — 저장 차단: %s -> %s", slug, _content_parity_detail)

    # STEP 28-52: 콘텐츠 SSOT 추적 필드(content_hash/content_ssot_hash/content_source/
    # legal_validated_*) 계산. 기존 게이트(check_g_legal_current)를 내부에서 재사용하는
    # 공통 helper이며, 실패 상세 리스트는 DB에 저장하지 않는다(status 문자열만).
    try:
        from modules.content_integrity import build_content_tracking_fields
        _tracking_fields = build_content_tracking_fields(article, slug, "writer_auto")
    except Exception as _te:
        LOG.warning("[auto-gen] 콘텐츠 추적 필드 계산 실패(저장은 계속 진행): %s", _te)
        _tracking_fields = {}

    result = {
        "seo_title": seo["seo_title"],
        "seo_description": seo["seo_description"],
        "seo_desc": seo["seo_description"],   # 기존 컬럼 호환
        "faq": json.dumps(faq, ensure_ascii=False),
        "article_content": article,
        "image_prompt_thumbnail": img["thumbnail"],
        "image_prompt_body": img["body"],
    }
    result.update(review_fields)   # review_status/score/reason/attempts/reviewed_at
    # DB payload는 위 result 스냅샷 + STEP 28-52 추적 필드만 사용(update_generated에
    # 그대로 전달되므로 _legal_current_* 같은 내부 메타는 DB 저장 뒤에 result에
    # 추가한다 — 아래 _saved와 동일 패턴).
    _db_payload = dict(result)
    _db_payload.update(_tracking_fields)
    result["_legal_current_passed"] = not _legal_fails
    result["_legal_current_failures"] = _legal_fails
    result["_g_calc_passed"] = not _g_calc_fails
    result["_g_calc_failures"] = _g_calc_fails
    result["_content_parity_passed"] = _content_parity_passed
    result["_content_parity_detail"] = _content_parity_detail
    # CQ24-D3 W3 관찰 모드: 리뷰어 이후 최종 본문·FAQ의 구조화 판정. _db_payload 이후에 붙여 DB에는
    # 저장하지 않으며, 위 저장 조건·기존 경고 게이트에는 영향을 주지 않는다.
    result["_content_verdict"] = build_content_observation(calc, article, faq, example_context)

    # 6) DB 저장 (Repository 경유)
    if save and calc.get("id") and not _is_protected and _content_parity_passed:
        try:
            from adapters.db.factory import get_db_adapter
            from repositories.calculator_repository import CalculatorRepository
            CalculatorRepository(get_db_adapter(cfg)).update_generated(calc["id"], _db_payload)
            LOG.info("[auto-gen] 저장 완료: %s", name)
            result["_saved"] = True
        except Exception as e:
            LOG.error("[auto-gen] 저장 실패(시트 권한 확인): %s", e)
            result["_saved"] = False
            result["_save_error"] = str(e)
    elif _is_protected:
        LOG.info("[auto-gen] 보호 모드: DB 저장 건너뜀 — %s", name)
        result["_saved"] = False
        result["_protection"] = "existing_content_protected"
    elif not _content_parity_passed:
        LOG.info("[auto-gen] CQ-11 불일치: DB 저장 차단 — %s", name)
        result["_saved"] = False
        result["_save_blocked"] = "content_parity_mismatch"
    return result
