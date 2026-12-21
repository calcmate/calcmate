# -*- coding: utf-8 -*-
"""modules/revision_detector.py — 법령 변경 감지기 (Sprint B-2, Detect Only)

정부 공식 원본을 조회해 이전 조회본과 hash를 비교하고, 변경 시 Telegram으로 '감지'만 알린다.
자동 수정은 하지 않는다: legal_master / registry / Writer / WordPress 를 절대 건드리지 않는다.
감지 상태(hash/etag/change_type)는 legal_master가 아니라 별도 파일에 둔다(SSOT 불변 원칙).

흐름:  fetch_official → source_hash → 이전 hash 비교 → 변경 여부 → (변경 시) Telegram + 상태 갱신
정지(비용 0): ETag 304 또는 hash 동일이면 재판독/알림 없이 PASS.

상태 파일: data/legal/revision_state.json
  { entity_id: {source_hash, etag, number_fingerprint, last_checked, last_changed, change_type} }
"""
import json
import re
import hashlib
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

import requests

from . import telegram_ops
from .logger import get_logger

LOG = get_logger()

# change_type 분류(사용자 지시): 이후 자동수정 로직 단순화를 위한 태그.
CHANGE_TYPES = ("rate_changed", "article_changed", "wording_changed", "abolished", "new_article")

# Sprint B-3: change_type → 영향도(Impact Level). HIGH일수록 재평가 우선.
_CHANGE_SEVERITY = {
    "rate_changed": "HIGH", "formula_changed": "HIGH", "abolished": "HIGH",
    "article_changed": "MEDIUM", "new_article": "MEDIUM",
    "wording_changed": "LOW",
}
_SEVERITY_RANK = {"NONE": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}
_RANK_SEVERITY = {v: k for k, v in _SEVERITY_RANK.items()}


def impact_level(change_types: list) -> str:
    """change_type 목록 → 최고 영향도(HIGH/MEDIUM/LOW/NONE)."""
    if not change_types:
        return "NONE"
    top = max(_SEVERITY_RANK[_CHANGE_SEVERITY.get(c, "LOW")] for c in change_types)
    return _RANK_SEVERITY[top]


def analyze_impact(entity_id: str, change_types: list) -> dict:
    """법령 변경 → 영향 분석(Detect→Analyze, 자동수정 없음).
    반환: {legal_id, change_type, affected:[{slug,name}], severity}."""
    from .registry_loader import find_impacted, calculator_name
    slugs = find_impacted(entity_id)
    return {
        "legal_id": entity_id,
        "change_type": change_types,
        "affected": [{"slug": s, "name": calculator_name(s)} for s in slugs],
        "severity": impact_level(change_types),
    }


def _entity_source_url(entity: dict):
    """legal_master 엔티티의 공식 출처 URL(최상위 source_url 또는 verification.source_url)."""
    if not isinstance(entity, dict):
        return None
    return entity.get("source_url") or ((entity.get("verification") or {}).get("source_url"))


def _analyze_source(src: dict, change_types: list) -> dict:
    """감지 소스 → 영향 분석. legal_master 소스는 법령 엔티티 역인덱스,
    rate_schedule/announced 소스는 해당 계산기 slug를 영향 대상으로 본다."""
    entity_id = src.get("entity_id")
    if src.get("origin") == "legal_master" and entity_id:
        return analyze_impact(entity_id, change_types)
    from .registry_loader import calculator_name
    affected = [{"slug": entity_id, "name": calculator_name(entity_id)}] if entity_id else []
    return {
        "legal_id": entity_id or src.get("id"),
        "change_type": change_types,
        "affected": affected,
        "severity": impact_level(change_types),
    }


def _state_path(cfg: dict) -> Path:
    root = Path(cfg.get("_root", "."))
    d = root / "data" / "legal"
    d.mkdir(parents=True, exist_ok=True)
    return d / "revision_state.json"


def _load_state(cfg: dict) -> dict:
    p = _state_path(cfg)
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_state(cfg: dict, state: dict):
    _state_path(cfg).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def compute_hash(content: str) -> str:
    return "sha256:" + hashlib.sha256((content or "").encode("utf-8")).hexdigest()


def _extract_numbers(text: str) -> list:
    """요율/금액 등 수치 지문(rate_changed 판정용). 정렬된 유니크 리스트."""
    nums = re.findall(r"\d[\d,]*\s*%|\d[\d,]*\s*원|\d[\d,]{2,}", text or "")
    return sorted({re.sub(r"\s+", "", n) for n in nums})


def classify_change(old_nums: list, new_nums: list, old_content: str, new_content: str) -> list:
    """변경 종류 휴리스틱(Detect Only — 정밀 판정은 후속 AI 단계). 최소 1개 반환."""
    types = []
    if set(old_nums or []) != set(new_nums or []):
        types.append("rate_changed")                 # 수치(요율/금액) 변화
    nc = new_content or ""
    if re.search(r"삭제\s*<|삭제\s*>|폐지|삭제한다", nc) and "삭제" not in (old_content or ""):
        types.append("abolished")
    if re.search(r"신설|본조신설", nc) and "신설" not in (old_content or ""):
        types.append("new_article")
    if not types:
        types.append("wording_changed")
    return types


def fetch_official(url: str, etag: str = None, timeout: int = 15) -> dict:
    """공식 소스 조회. ETag 조건부 요청으로 재조회 비용 절감.
    반환: {status, requested_url, final_url, status_code, fetched_at, content?, content_hash?, etag?, error?, redirected?, cross_domain_redirect?}"""
    now = datetime.now().isoformat(timespec="seconds")
    if not url:
        return {"status": "error", "requested_url": url, "final_url": url,
                "status_code": None, "fetched_at": now, "error": "no_url"}
    headers = {}
    if etag:
        headers["If-None-Match"] = etag
    try:
        resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    except Exception as e:
        return {"status": "error", "requested_url": url, "final_url": url,
                "status_code": None, "fetched_at": now, "error": str(e)[:200]}
    final_url = getattr(resp, "url", url)
    redirected = (final_url != url)
    cross_domain = False
    if redirected:
        try:
            cross_domain = (urlparse(url).netloc != urlparse(final_url).netloc)
        except Exception:
            cross_domain = True
    base = {"requested_url": url, "final_url": final_url, "status_code": resp.status_code,
            "fetched_at": now, "redirected": redirected,
            "cross_domain_redirect": cross_domain}
    if resp.status_code == 304:
        return {"status": "not_modified", **base}
    if resp.status_code != 200:
        return {"status": "error", "error": f"HTTP {resp.status_code}", **base}
    content = resp.text
    return {"status": "ok", "content": content, "content_hash": compute_hash(content),
            "etag": resp.headers.get("ETag"), **base}


def _collect_sources(cfg: dict) -> list:
    """공식 출처 목록(공통). legal_master 엔티티의 source_url + master.yaml의
    rate_schedule.sources / announced_not_applied.source_url을 하나의 목록으로 모은다.
    반환: [{id, url, law_ref, origin}, ...]. URL이 없는 항목은 포함하지 않는다(호출자가 no_url로 처리)."""
    from .registry_loader import load_legal_master, load_registry
    out = []

    def _norm_url(u):
        return str(u).strip()

    def _src_id(prefix, eid, kind, effective_from, url):
        h = hashlib.sha256(_norm_url(url).encode("utf-8")).hexdigest()[:12]
        ef = effective_from if effective_from is not None else "NA"
        return f"{prefix}:{eid}:{kind}:{ef}:{h}"

    try:
        lm = load_legal_master(force=True) or {}
    except Exception:
        lm = {}
    for eid, entity in (lm or {}).items():
        if not isinstance(entity, dict):
            continue
        url = _entity_source_url(entity)
        if not url:
            continue
        url = _norm_url(url)
        law_ref = f"{entity.get('law','')} {entity.get('article','')}".strip() or eid
        out.append({"id": _src_id("lm", eid, "source", None, url),
                   "entity_id": eid,
                   "url": url, "law_ref": law_ref, "origin": "legal_master",
                   "announcement_date": entity.get("announcement_date"),
                   "promulgation_date": entity.get("promulgation_date"),
                   "enforcement_date": entity.get("enforcement_date"),
                   "source_type": entity.get("source_type")})

    try:
        reg = load_registry(force=True) or {}
    except Exception:
        reg = {}
    for slug, entry in (reg or {}).items():
        if not isinstance(entry, dict):
            continue
        for item in (entry.get("rate_schedule") or []):
            if not isinstance(item, dict):
                continue
            ef = item.get("effective_from")
            for u in (item.get("sources") or []):
                if not u:
                    continue
                u = _norm_url(u)
                out.append({"id": _src_id("master", slug, "rate_schedule", ef, u),
                           "entity_id": slug,
                           "url": u, "law_ref": f"{slug} rate_schedule {ef}",
                           "origin": "master_yaml"})
        for ann in (entry.get("announced_not_applied") or []):
            if not isinstance(ann, dict):
                continue
            u = ann.get("source_url")
            if not u:
                continue
            u = _norm_url(u)
            out.append({"id": _src_id("master", slug, "announced", ann.get("key"), u),
                       "entity_id": slug,
                       "url": u, "law_ref": f"{slug} announced {ann.get('key')}",
                       "origin": "master_yaml"})

    seen = set()
    uniq = []
    for s in out:
        if s["url"] in seen:
            continue
        seen.add(s["url"])
        uniq.append(s)
    return uniq


def _snapshot_dir(cfg: dict) -> Path:
    root = Path(cfg.get("_root", "."))
    d = root / "data" / "legal" / "snapshots"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _safe_id(eid: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", eid)


def _existing_snapshot_with_hash(cfg: dict, eid: str, content_hash: str) -> str:
    """동일 내용 해시의 기존 스냅샷 경로 반환(중복 생성 방지)."""
    d = _snapshot_dir(cfg)
    safe = _safe_id(eid)
    for p in sorted(d.glob(safe + "__*.json")):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if data.get("hash") == content_hash:
                return str(p)
        except Exception:
            continue
    return ""


def _save_snapshot(cfg: dict, eid: str, url: str, content: str, etag, now: str,
                   requested_url=None, final_url=None, status_code=None) -> str:
    d = _snapshot_dir(cfg)
    safe = _safe_id(eid)
    h = compute_hash(content)
    hexh = h.split(":")[-1]
    existing = _existing_snapshot_with_hash(cfg, eid, h)
    if existing:
        return existing
    ts = now.replace(":", "").replace("-", "").replace("T", "_")
    fname = f"{safe}__{hexh[:12]}__{ts}.json"
    p = d / fname
    try:
        p.write_text(json.dumps({
            "entity_id": eid, "requested_url": requested_url or url, "final_url": final_url or url,
            "url": final_url or url, "status_code": status_code,
            "fetched_at": now, "hash": h, "etag": etag, "content": content,
        }, ensure_ascii=False), encoding="utf-8")
        return str(p)
    except Exception as e:
        LOG.warning("[revision] 스냅샷 저장 실패 %s: %s", eid, e)
        return ""


def _mark_check_required(st: dict, now: str, err: str, req_url, final_url, status_code) -> dict:
    st["last_checked"] = now
    st["status"] = "CHECK_REQUIRED"
    st["last_error"] = err
    st["requested_url"] = req_url
    st["final_url"] = final_url
    st["status_code"] = status_code
    return st


def detect_revisions(cfg: dict, only: list = None, fetch=fetch_official, retries: int = 1) -> dict:
    """공식 출처 목록을 조회해 변경 감지(Detect Only).
    fetch 주입 가능(테스트용). legal_master/registry 등은 절대 수정하지 않는다.
    반환: {checked, unchanged, changed:[...], baseline:[...], skipped:[...], errors:[...]}
    접속 실패·파싱 실패는 변경 없음으로 처리하지 않는다(CHECK_REQUIRED 상태로 기록).
    """
    sources = _collect_sources(cfg)
    state = _load_state(cfg)
    now = datetime.now().isoformat(timespec="seconds")
    rep = {"checked": 0, "unchanged": 0, "changed": [], "baseline": [], "skipped": [], "errors": []}

    try:
        from .registry_loader import load_legal_master
        lm = load_legal_master(force=True) or {}
    except Exception:
        lm = {}
    for eid, entity in (lm or {}).items():
        if only and eid not in only:
            continue
        if isinstance(entity, dict) and not _entity_source_url(entity):
            rep["skipped"].append({"entity": eid, "reason": "no_source_url"})
            st = state.get(eid, {}) or {}
            st["last_checked"] = now
            st["status"] = "UNKNOWN"
            st["last_error"] = "no_source_url"
            state[eid] = st

    for src in sources:
        eid = src["id"]
        entity_id = src.get("entity_id")
        url = src["url"]
        law_ref = src["law_ref"]
        if only and eid not in only and entity_id not in only:
            continue
        if not url:
            rep["skipped"].append({"entity": eid, "reason": "no_source_url"})
            continue
        rep["checked"] += 1
        st = state.get(eid, {}) or {}
        fetched = fetch(url, st.get("etag"))
        attempt = 0
        while fetched.get("status") == "error" and attempt < retries:
            attempt += 1
            fetched = fetch(url, st.get("etag"))
        req_url = fetched.get("requested_url", url)
        final_url = fetched.get("final_url", url)
        status_code = fetched.get("status_code")

        if fetched.get("cross_domain_redirect"):
            err = f"cross-domain redirect: {req_url} -> {final_url}"
            rep["errors"].append({"entity": eid, "error": err})
            state[eid] = _mark_check_required(st, now, err, req_url, final_url, status_code)
            continue
        if fetched["status"] == "not_modified":
            rep["unchanged"] += 1
            st["last_checked"] = now
            st["status"] = "VERIFIED"
            st["last_error"] = None
            st["requested_url"] = req_url
            st["final_url"] = final_url
            st["status_code"] = status_code
            state[eid] = st
            continue
        if fetched["status"] == "error":
            err = fetched.get("error")
            rep["errors"].append({"entity": eid, "error": err})
            state[eid] = _mark_check_required(st, now, err, req_url, final_url, status_code)
            continue

        content = fetched.get("content", "") or ""
        if not content.strip():
            err = "empty content"
            rep["errors"].append({"entity": eid, "error": err})
            state[eid] = _mark_check_required(st, now, err, req_url, final_url, status_code)
            continue

        try:
            new_nums = _extract_numbers(content)
        except Exception as e:
            err = f"parse_error: {str(e)[:200]}"
            rep["errors"].append({"entity": eid, "error": err})
            state[eid] = _mark_check_required(st, now, err, req_url, final_url, status_code)
            continue

        new_hash = fetched.get("content_hash") or compute_hash(content)
        snap = _save_snapshot(cfg, eid, url, content, fetched.get("etag"), now,
                             requested_url=req_url, final_url=final_url, status_code=status_code)

        history = list(st.get("snapshot_history") or [])
        if snap and snap not in history:
            history.append(snap)

        if not st:
            state[eid] = {"source_hash": new_hash, "etag": fetched.get("etag"),
                          "number_fingerprint": new_nums, "last_checked": now,
                          "last_changed": None, "change_type": [],
                          "status": "VERIFIED", "last_error": None,
                          "snapshot_path": snap, "snapshot_history": history,
                          "source_url": url, "requested_url": req_url,
                          "final_url": final_url, "status_code": status_code,
                          "announcement_date": src.get("announcement_date"),
                          "promulgation_date": src.get("promulgation_date"),
                          "enforcement_date": src.get("enforcement_date"),
                          "source_type": src.get("source_type")}
            rep["baseline"].append({"entity": eid, "law": law_ref})
            continue

        if new_hash == st.get("source_hash"):
            rep["unchanged"] += 1
            st["last_checked"] = now
            st["etag"] = fetched.get("etag") or st.get("etag")
            st["status"] = "VERIFIED"
            st["last_error"] = None
            st["snapshot_path"] = snap
            st["snapshot_history"] = history
            st["requested_url"] = req_url
            st["final_url"] = final_url
            st["status_code"] = status_code
            state[eid] = st
            continue

        try:
            change_type = classify_change(st.get("number_fingerprint", []), new_nums,
                                          st.get("_last_content", ""), content)
        except Exception as e:
            err = f"parse_error: {str(e)[:200]}"
            rep["errors"].append({"entity": eid, "error": err})
            state[eid] = _mark_check_required(st, now, err, req_url, final_url, status_code)
            continue
        state[eid] = {"source_hash": new_hash, "etag": fetched.get("etag"),
                      "number_fingerprint": new_nums, "last_checked": now,
                      "last_changed": now, "change_type": change_type,
                      "prev_hash": st.get("source_hash"),
                      "status": "CHANGE_DETECTED", "last_error": None,
                      "snapshot_path": snap, "snapshot_history": history,
                      "source_url": url, "requested_url": req_url,
                      "final_url": final_url, "status_code": status_code,
                      "announcement_date": src.get("announcement_date"),
                      "promulgation_date": src.get("promulgation_date"),
                      "enforcement_date": src.get("enforcement_date"),
                      "source_type": src.get("source_type")}
        analysis = _analyze_source(src, change_type)
        item = {"entity": eid, "law": law_ref, **analysis}
        rep["changed"].append(item)
        _notify_change(cfg, item)

    _save_state(cfg, state)
    rep["changed"].sort(key=lambda c: _SEVERITY_RANK.get(c.get("severity", "NONE"), 0), reverse=True)
    rep["reeval_candidates"] = [c["legal_id"] for c in rep["changed"]
                                if c.get("severity") in ("HIGH", "MEDIUM")]
    if rep["changed"]:
        _notify_summary(cfg, rep)
    LOG.info("[revision] 감지 완료: 검사 %d / 변경없음 %d / 변경 %d(HIGH=%d) / baseline %d / skip %d / err %d",
             rep["checked"], rep["unchanged"], len(rep["changed"]),
             sum(1 for c in rep["changed"] if c.get("severity") == "HIGH"),
             len(rep["baseline"]), len(rep["skipped"]), len(rep["errors"]))
    return rep


def _notify_change(cfg: dict, item: dict) -> None:
    """사람이 바로 이해하는 형태(법령 → 변경종류/영향도 → 영향 계산기 목록)."""
    try:
        names = [a["name"] for a in item.get("affected", [])]
        body = (f"변경: {', '.join(item['change_type'])} · 영향도 {item['severity']}\n"
                f"영향 계산기 {len(names)}개:\n" +
                ("\n".join(f" - {n}" for n in names[:10]) if names else " - (참조 계산기 없음)") +
                "\n(감지만 — 자동 수정 없음. 확인 후 조치)")
        telegram_ops.notify_level(cfg, "WARNING", f"법령 변경 감지: {item['law']}",
                                  body, event="legal_revision")
    except Exception as e:
        LOG.warning("[revision] 변경 알림 실패(무시): %s", e)


def _notify_summary(cfg: dict, rep: dict) -> None:
    try:
        lines = []
        for c in rep["changed"][:15]:
            n = len(c.get("affected", []))
            lines.append(f"• [{c['severity']}] {c['law']} ({', '.join(c['change_type'])}) → 계산기 {n}개")
        telegram_ops.notify_level(
            cfg, "WARNING", f"법령 변경 감지 요약 — {len(rep['changed'])}건 (재평가 대상 {len(rep['reeval_candidates'])})",
            "\n".join(lines), event="legal_revision")
    except Exception as e:
        LOG.warning("[revision] 요약 알림 실패(무시): %s", e)
