# -*- coding: utf-8 -*-
import json
"""modules/registry_loader.py — calculator_registry 통합 로더 (RMS G-1)

두 소스를 merge해서 slug→entry dict 반환:
  - docs/legal_basis.master.yaml : RMS 승인 완료(계산기가 실제로 읽는 파일). **우선**.
  - docs/registry_auto.yaml       : App Factory(save_app)가 자동생성. 사람이 직접 편집하지 않음.

동일 slug가 양쪽에 있으면 **master(legal_basis.master.yaml)가 항상 우선**.
→ 법령 변경은 반드시 rms_promote.py 워크플로(DETECTED→DRAFT→APPROVED→PROMOTED)를 통해서만
  master.yaml에 반영됨. draft.yaml을 직접 수정해도 계산기에 반영되지 않음.

app_generator / calculator_pipeline / publish_quality 세 로더가 이 함수에 위임(단일 소스).
"""
from pathlib import Path
from datetime import date
import copy

_BASE = Path(__file__).resolve().parent.parent
_CURATED_PATH = _BASE / "docs" / "legal_basis.master.yaml"
_AUTO_PATH = _BASE / "docs" / "registry_auto.yaml"

_cache = None
_cache_fp = None
_resolved = None
_resolved_key = None


def _fingerprint(paths) -> tuple:
    """P0-3(2026-12-14): 소스 파일 stat 지문(경로, mtime_ns, size). 없는 파일은 (경로, None, None).
    RMS 승격(scripts/rms_promote.py)은 별도 프로세스에서 master.yaml을 바꾸므로 프로세스 안의
    invalidate() 호출만으로는 FastAPI 캐시가 갱신되지 않았다 — 매 조회 시 지문을 비교해
    파일이 바뀌었으면 다시 읽는다(modules/law_ssot.py의 mtime 캐시와 같은 방식)."""
    out = []
    for p in paths:
        try:
            st = p.stat()
            out.append((str(p), st.st_mtime_ns, st.st_size))
        except FileNotFoundError:
            out.append((str(p), None, None))
    return tuple(out)


def _dir_files(d: Path) -> list:
    return sorted(d.glob("*.yaml")) if d.exists() else []


class RegistryTypeError(ValueError):
    """레지스트리 YAML의 최상위 값이 dict가 아님(빈 문서만 {}로 허용) — CQ-06."""


def _read_yaml(path: Path) -> dict:
    """YAML 파일 → dict(schema_version 제거). 파일이 없거나 빈 문서(None)면 {}.
    파싱·권한·인코딩 오류는 예외 전파, 최상위 값이 dict가 아니면 RegistryTypeError
    (빈 레지스트리로 조용히 바꾸면 게이트 우회·쓰기 경로의 원본 덮어쓰기가 생긴다)."""
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    # 다른 모든 예외(파싱 오류, 권한 오류 등)는 전파 — 빈 dict 반환으로 게이트 우회 방지
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise RegistryTypeError(
            f"레지스트리 YAML 최상위 값은 dict여야 합니다: {path} (실제 타입: {type(data).__name__})")
    data.pop("schema_version", None)
    return data


# ── 연도별 요율 전환(2027 요율, D57-A) ──────────────────────────────
# entry["rate_schedule"] = [{"effective_from": "YYYY-MM-DD", "overrides": {section: {key: value}}}, ...]
# 기준일(as_of)이 effective_from 이상인 항목을 날짜 순으로 덮어쓴다. section 값이 dict면 키 단위로 병합,
# 아니면 통째로 바꾼다. 기준일 = 환경변수 CALCMATE_RATE_AS_OF(YYYY-MM-DD, 테스트·재현용) 또는 오늘(KST).
# 정적 사이트라 실제 반영 시점은 '그 날짜 이후의 빌드'다.
RATE_AS_OF_ENV = "CALCMATE_RATE_AS_OF"


def rate_as_of(as_of=None):
    import os
    from datetime import date, datetime, timedelta, timezone
    if as_of is not None:
        return as_of if isinstance(as_of, date) else date.fromisoformat(str(as_of))
    env = os.environ.get(RATE_AS_OF_ENV, "").strip()
    if env:
        return date.fromisoformat(env)
    return datetime.now(timezone(timedelta(hours=9))).date()


def tax_year_rates_as_of(entry: dict):
    """D63-A: 귀속연도(tax_year)가 있는 계산기는 그 해 12-31 기준 요율을 쓴다.
    insurance_rates_as_of를 직접 적으면 그 값이 우선. 둘 다 없으면 None(=오늘 기준)."""
    entry = entry or {}
    if entry.get("insurance_rates_as_of"):
        return str(entry["insurance_rates_as_of"])
    ty = entry.get("tax_year")
    return f"{int(ty)}-12-31" if ty else None


def apply_rate_schedule(entry: dict, as_of) -> dict:
    """entry의 rate_schedule을 as_of 기준으로 적용한 새 dict(원본 불변). 스케줄이 없으면 그대로."""
    from datetime import date
    sched = entry.get("rate_schedule") if isinstance(entry, dict) else None
    if not sched:
        return entry
    if not isinstance(sched, list):
        raise RegistryTypeError(f"rate_schedule은 list여야 합니다 (실제 타입: {type(sched).__name__})")
    out = dict(entry)
    for item in sorted(sched, key=lambda i: str(i.get("effective_from", ""))):
        if date.fromisoformat(str(item["effective_from"])) > as_of:
            continue
        for section, val in (item.get("overrides") or {}).items():
            if isinstance(val, dict) and isinstance(out.get(section), dict):
                merged = dict(out[section])
                merged.update(val)
                out[section] = merged
            else:
                out[section] = val
    return out


def _share_values(entries: dict) -> dict:
    """shared_values: {이름: "다른 slug.경로"}에 적은 값을 그 계산기에서 가져온다(AP-4.1).
    같은 법정 값을 두 곳에 적지 않으려는 것이다. 기준일을 적용한 뒤에 가져오므로 요율 전환도 함께 따라간다.
    가리킨 값이 없으면 넣지 않는다 — 계산 코드가 누락으로 멈춘다."""
    out = dict(entries)
    for slug, entry in entries.items():
        refs = entry.get("shared_values") if isinstance(entry, dict) else None
        if not refs:
            continue
        filled = dict(entry)
        for name, ref in refs.items():
            if name in entry:
                raise ValueError(f"{slug}: shared_values의 이름 '{name}'이(가) 이미 있는 값과 겹칩니다")
            source, *path = str(ref).split(".")
            value = entries.get(source)
            for part in path:
                value = value.get(part) if isinstance(value, dict) else None
            if value is not None:
                filled[name] = copy.deepcopy(value)
        out[slug] = filled
    return out


def load_registry(force: bool = False, as_of=None) -> dict:
    """slug→entry. auto 위에 curated를 덮어써 curated 우선. 캐시(force=True 또는
    소스 파일 stat 지문이 바뀌면 재로딩 — P0-3). 반환값에는 기준일의 rate_schedule이 적용돼 있다."""
    global _cache, _cache_fp, _resolved, _resolved_key
    fp = _fingerprint((_AUTO_PATH, _CURATED_PATH))
    if _cache is None or force or fp != _cache_fp:
        merged = dict(_read_yaml(_AUTO_PATH))      # 자동 먼저
        merged.update(_read_yaml(_CURATED_PATH))   # 큐레이션이 덮어씀(동일 slug 우선)
        _cache = merged
        _cache_fp = fp
        _resolved = None
    day = rate_as_of(as_of)
    if _resolved is None or _resolved_key != day:
        _resolved = _share_values({k: apply_rate_schedule(v, day) for k, v in _cache.items()})
        _resolved_key = day
    return _resolved


def invalidate():
    """캐시 무효화(App Factory가 registry_auto.yaml에 쓴 직후 등)."""
    global _cache, _lm_cache, _reg_cache, _cache_fp, _lm_fp, _reg_fp, _resolved
    _cache = None
    _resolved = None
    _lm_cache = None
    _reg_cache = None
    _cache_fp = _lm_fp = _reg_fp = None


# ── Sprint B-1: legal_master/ + registry/ 병행 로더(SSOT 신구조) ──────────
# 기존 load_registry(slug 단위 legal_basis.draft.yaml)와 별개로 추가만 함(프로덕션 영향 0).
# resolve(slug) 가 기존 load_registry().get(slug) 와 동일 결과를 내도록 설계(검증됨).
_LM_DIR = _BASE / "docs" / "legal_master"
_REG_DIR = _BASE / "docs" / "registry"
_lm_cache = None
_reg_cache = None
_lm_fp = None
_reg_fp = None


def _read_dir(d: Path) -> dict:
    """디렉토리 내 *.yaml 을 merge(키=entity_id 또는 slug). 없으면 {}."""
    merged = {}
    if d.exists():
        for f in sorted(d.glob("*.yaml")):
            part = _read_yaml(f)   # schema_version 제거 포함
            if isinstance(part, dict):
                merged.update(part)
    return merged


def load_legal_master(force: bool = False) -> dict:
    """entity_id → 법령필드 dict. legal_master/*.yaml merge. 캐시(파일 추가·삭제·변경 시 재로딩 — P0-3)."""
    global _lm_cache, _lm_fp
    fp = _fingerprint(_dir_files(_LM_DIR))
    if _lm_cache is None or force or fp != _lm_fp:
        _lm_cache = _read_dir(_LM_DIR)
        _lm_fp = fp
    return _lm_cache


def _as_date(value) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (ValueError, TypeError):
        return None


def legal_basis_effective(entity, as_of=None) -> tuple[bool, str]:
    """CQ-13: (effective, reason). expired / not_yet_effective / effective."""
    if not isinstance(entity, dict):
        return False, "not_a_dict"
    if as_of is None:
        as_of = date.today()
    elif not isinstance(as_of, date):
        as_of = _as_date(as_of)
        if as_of is None:
            raise ValueError(f"invalid as_of")
    eff_from = _as_date(entity.get("effective_from"))
    eff_to = _as_date(entity.get("effective_to"))
    if eff_from is not None and as_of < eff_from:
        return False, "not_yet_effective"
    if eff_to is not None and as_of > eff_to:
        return False, "expired"
    return True, "effective"


def validate_legal_master_schema(force: bool = False) -> list[str]:
    """CQ-13: legal_master 스키마 검증. 오류 메시지 목록 반환(비어 있으면 통과)."""
    errors = []
    master = load_legal_master(force=force)
    for eid, ent in (master or {}).items():
        if not isinstance(ent, dict):
            errors.append(f"{eid}: not a dict")
            continue
        # effective_from: ISO date or None
        ef = ent.get("effective_from")
        if ef is not None:
            if _as_date(ef) is None:
                errors.append(f"{eid}: invalid effective_from {ef!r}")
        # effective_to: ISO date or None
        et = ent.get("effective_to")
        if et is not None:
            if _as_date(et) is None:
                errors.append(f"{eid}: invalid effective_to {et!r}")
            elif _as_date(ef) is not None and _as_date(et) < _as_date(ef):
                errors.append(f"{eid}: effective_to before effective_from")
        # version: non-empty string
        v = ent.get("version")
        if not isinstance(v, str) or not v.strip():
            errors.append(f"{eid}: missing/invalid version")
        # required base fields: law is required; article may be null (composite refs)
        if not ent.get("law"):
            errors.append(f"{eid}: missing law")
    return errors


def validate_legal_master_schema(force: bool = False) -> list[str]:
    """CQ-13: legal_master 스키마 검증. 오류 메시지 목록 반환(비어 있으면 통과)."""
    errors = []
    master = load_legal_master(force=force)
    for eid, ent in (master or {}).items():
        if not isinstance(ent, dict):
            errors.append(f"{eid}: not a dict")
            continue
        # effective_from: ISO date or None
        ef = ent.get("effective_from")
        if ef is not None:
            if _as_date(ef) is None:
                errors.append(f"{eid}: invalid effective_from {ef!r}")
        # effective_to: ISO date or None
        et = ent.get("effective_to")
        if et is not None:
            if _as_date(et) is None:
                errors.append(f"{eid}: invalid effective_to {et!r}")
            elif _as_date(ef) is not None and _as_date(et) < _as_date(ef):
                errors.append(f"{eid}: effective_to before effective_from")
        # version: non-empty string
        v = ent.get("version")
        if not isinstance(v, str) or not v.strip():
            errors.append(f"{eid}: missing/invalid version")
        # required base fields: law is required; article may be null (composite refs)
        if not ent.get("law"):
            errors.append(f"{eid}: missing law")
    return errors


def expired_legal_bases(as_of=None, force: bool = False) -> list[tuple[str, str]]:
    """CQ-13: as_of 기준 만료된 legal_master 엔티티 (entity_id, reason) 목록."""
    if as_of is None:
        as_of = date.today()
    elif not isinstance(as_of, date):
        as_of = _as_date(as_of)
        if as_of is None:
            raise ValueError(f"invalid as_of")
    out = []
    for eid, ent in (load_legal_master(force=force) or {}).items():
        if not isinstance(ent, dict):
            continue
        ok, reason = legal_basis_effective(ent, as_of)
        if not ok and reason == "expired":
            out.append((eid, reason))
    return out


def load_registry_v3(force: bool = False) -> dict:
    """slug → 계산기필드(+legal_refs) dict. registry/*.yaml merge. 캐시(파일 추가·삭제·변경 시 재로딩 — P0-3)."""
    global _reg_cache, _reg_fp
    fp = _fingerprint(_dir_files(_REG_DIR))
    if _reg_cache is None or force or fp != _reg_fp:
        _reg_cache = _read_dir(_REG_DIR)
        _reg_fp = fp
    return _reg_cache


def _is_empty_value(value) -> bool:
    """읽기 호환 계층의 '비어 있음' 판정. False/0/빈 문자열은 값이 있는 것으로 본다."""
    if value is None:
        return True
    if isinstance(value, str):
        return value.strip() == ""
    if isinstance(value, (list, tuple, set)):
        return len(value) == 0
    if isinstance(value, dict):
        return all(_is_empty_value(v) for v in value.values())
    return False


def resolve(slug: str, force: bool = False) -> dict | None:
    """slug → v2 운영 엔트리에 v3 상태·표시 메타데이터와 법령 참조를 덧붙인 읽기 호환 뷰.

    - v2(`load_registry`)가 운영 소스다: 요율·`rate_schedule`·법령 텍스트·운영 필드는 v2 값을 우선한다.
    - v3(`load_registry_v3`)와 법령 마스터(`load_legal_master`)는 v2에 없는 상태·표시·법령 참조 필드를
      채우는 데만 사용한다. v2에 이미 값이 있는 필드는 덮어쓰지 않는다.
    - 원본 캐시를 변경하지 않도록 복사본을 반환한다. 신구조와 구구조 모두에 slug가 없으면 None.
    """
    v2_entry = load_registry(force=force).get(slug)
    v3_entry = load_registry_v3(force=force).get(slug)
    if v2_entry is None and v3_entry is None:
        return None

    out: dict = copy.deepcopy(v2_entry) if isinstance(v2_entry, dict) else {}

    # 법령 마스터 필드는 v2에 비어 있는 항목만 채운다(v2 우선).
    if isinstance(v3_entry, dict):
        for ref in v3_entry.get("legal_refs", []) or []:
            lm_entry = load_legal_master(force=force).get(ref)
            if isinstance(lm_entry, dict):
                for key, value in lm_entry.items():
                    if key not in out or _is_empty_value(out.get(key)):
                        out[key] = copy.deepcopy(value)

    # v3 상태·표시 메타데이터는 v2에 없는 항목, 또는 v2에서 비어 있는 항목만 채운다.
    if isinstance(v3_entry, dict):
        for key, value in v3_entry.items():
            if key not in out or _is_empty_value(out.get(key)):
                out[key] = copy.deepcopy(value)

    return out


def find_impacted(entity_id: str, force: bool = False) -> list[str]:
    """법령 엔티티 ID를 참조하는 계산기 slug 목록(legal_refs 역인덱스 = 조회 View).
    설계 §6/§9: 저장하지 않고 registry에서 매번 도출(SSOT). '법령 변경 → 영향 계산기'의 기반.
    v2와 v3 레지스트리 모두를 검사한다(CQ-14)."""
    eid = str(entity_id)
    slugs = set()
    for reg in (load_registry(force=force), load_registry_v3(force=force)):
        for slug, r in (reg or {}).items():
            if eid in ((r or {}).get("legal_refs") or []):
                slugs.add(slug)
    return sorted(slugs)


def detect_legal_changes(old_master: dict, new_master: dict) -> list[tuple[str, str]]:
    """CQ-14: old/new legal_master 비교 → 변경된 엔티티 (id, change_type) 목록.
    change_type: added / removed / modified (effective_from/to/version/law 등)."""
    old = old_master or {}
    new = new_master or {}
    changes = []
    for eid in sorted(set(old) | set(new)):
        if eid not in old:
            changes.append((eid, "added"))
        elif eid not in new:
            changes.append((eid, "removed"))
        elif old.get(eid) != new.get(eid):
            changes.append((eid, "modified"))
    return changes


def impacted_by_legal_change(old_master: dict, new_master: dict,
                            force: bool = False) -> list[str]:
    """CQ-14: 변경된 법령 엔티티를 참조하는 계산기 slug 목록."""
    slugs = set()
    for eid, _ in detect_legal_changes(old_master, new_master):
        slugs.update(find_impacted(eid, force=force))
    return sorted(slugs)


def make_version_candidate(base_version: str) -> str:
    """CQ-15: 승인 버전을 덮어쓰지 않는 새 버전 후보 문자열 생성."""
    base = (base_version or "").strip()
    if not base:
        base = "0.0.0"
    return f"{base}-candidate"


def regression_candidates(impacted_slugs: list) -> list[dict]:
    """CQ-15: 영향 계산기별 회귀 테스트 후보 목록 생성 (덮어쓰기 없음)."""
    out = []
    for slug in (impacted_slugs or []):
        out.append({"slug": slug, "action": "regression", "overwrite_approved": False})
    return out


def run_regression_for_impacted(slugs, compare_fn, approved_versions=None) -> list[dict]:
    """CQ-15: 영향 계산기에 승인 비교를 실행하고 pass/fail을 기록하며,
    승인 버전을 덮어쓰지 않는 새 버전 후보를 만든다."""
    approved_versions = approved_versions or {}
    results = []
    for slug in (slugs or []):
        try:
            r = compare_fn(slug)
        except Exception as e:  # noqa: BLE001
            passed, detail = False, str(e)
        else:
            if isinstance(r, tuple):
                passed, detail = r[0], (r[1] if len(r) > 1 else "")
            else:
                passed, detail = bool(r), ""
        base = approved_versions.get(slug, "0.0.0")
        candidate = make_version_candidate(base)
        results.append({
            "slug": slug,
            "passed": bool(passed),
            "detail": detail,
            "approved_version": base,
            "candidate_version": candidate,
            "overwrite_approved": False,
        })
    return results

def persist_regression_results(results, path) -> str:
    """CQ-15: 회귀 결과를 JSON 파일로 저장(승인 버전 덮어쓰기 없음)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    return str(path)


def run_regression_with_engine_parity(slugs, js_texts, approved_versions=None) -> list[dict]:
    """CQ-15: 엔진 패리티 어드바이저리를 승인 비교로 사용하는 통합 회귀 실행."""
    from modules.engine_parity import run_engine_parity_advisory, MATCH
    js_texts = js_texts or {}

    def _compare(slug):
        rep = run_engine_parity_advisory(slug, js_texts.get(slug, ""))
        status = rep.get("status") if isinstance(rep, dict) else None
        return (status == MATCH, status)

    return run_regression_for_impacted(slugs, _compare, approved_versions=approved_versions)


# ── 법률 분류(legal_requirement) — needs_human_legal 게이트와 분리 ──────────
# v3 App Factory 엔트리(docs/registry/*_af.yaml)에 명시적으로 기록된 경우에만 적용한다.
# 필드가 없는 기존 계산기는 게이트별 기존 규칙(legacy)을 그대로 따른다 — article과
# deploy는 기존 규칙이 서로 다르므로 하나의 공통 fallback으로 합치지 않는다.
LEGAL_REQUIREMENT_VALUES = ("REQUIRED", "NOT_REQUIRED", "REVIEW")
LEGAL_GATES = ("article", "deploy")


def evaluate_legal_requirement(entry: dict, force: bool = False) -> tuple[bool, str]:
    """명시적 legal_requirement 판정 → (cleared, reason).
    REQUIRED는 legal_refs가 1개 이상이고 모두 legal_master에서 해석될 때만 통과.
    REVIEW·허용되지 않은 값은 통과하지 않는다."""
    value = (entry or {}).get("legal_requirement")
    if value == "NOT_REQUIRED":
        return True, "legal_requirement=NOT_REQUIRED"
    if value == "REQUIRED":
        refs = (entry or {}).get("legal_refs") or []
        if not isinstance(refs, list) or not refs:
            return False, "legal_requirement=REQUIRED이나 legal_refs가 없습니다"
        master = load_legal_master(force=True) if force else load_legal_master()
        missing = [r for r in refs if not isinstance(r, str) or r not in master]
        if missing:
            return False, f"legal_requirement=REQUIRED이나 legal_master에 없는 legal_refs: {missing}"
        # CQ-13: 만료된 근거는 차단
        expired = []
        for r in refs:
            if not (isinstance(r, str) and r in master):
                continue
            _ok, _reason = legal_basis_effective(master.get(r))
            if (not _ok) and _reason == "expired":
                expired.append(r)
        if expired:
            return False, f"legal_requirement=REQUIRED이나 만료된 legal_refs: {expired}"
        return True, f"legal_requirement=REQUIRED (legal_refs {len(refs)}개 확인)"
    if value == "REVIEW":
        return False, "legal_requirement=REVIEW — 법률 분류 검토가 완료되지 않았습니다"
    return False, f"허용되지 않은 legal_requirement 값: {value!r}"


def legal_gate(slug: str, gate: str, force: bool = False) -> tuple[bool, str, bool]:
    """게이트별 법률 판정 → (cleared, reason, explicit).
    explicit=True: v3 엔트리에 legal_requirement가 있어 분류로 판정함.
    explicit=False: 기존 규칙 — article: needs_human_legal AND law/article/authority 전부 공백이면 차단,
                     deploy: needs_human_legal이면 차단."""
    if gate not in LEGAL_GATES:
        raise ValueError(f"알 수 없는 legal gate: {gate!r}")
    v3_entry = (load_registry_v3(force=True) if force else load_registry_v3()).get(slug) or {}
    if "legal_requirement" in v3_entry:
        cleared, reason = evaluate_legal_requirement(v3_entry, force)
        return cleared, reason, True
    lb = (load_registry(force=True) if force else load_registry()).get(slug) or {}
    if gate == "article":
        blocked = (isinstance(lb, dict) and bool(lb.get("needs_human_legal"))
                   and not (lb.get("law") or lb.get("article") or lb.get("authority")))
    else:
        blocked = bool(lb.get("needs_human_legal"))
    # CQ-13: legacy path도 만료된 근거 차단 (v2 + v3 refs)
    v3_entry = (load_registry_v3(force=True) if force else load_registry_v3()).get(slug) or {}
    master = load_legal_master(force=True) if force else load_legal_master()
    refs = []
    if isinstance(lb, dict):
        refs.extend(lb.get("legal_refs") or [])
    if isinstance(v3_entry, dict):
        refs.extend(v3_entry.get("legal_refs") or [])
    for ref in refs:
        ent = master.get(ref) if isinstance(master, dict) else None
        if isinstance(ent, dict):
            _ok, _reason = legal_basis_effective(ent)
            if (not _ok) and _reason == "expired":
                blocked = True
                break
    return (not blocked), ("needs_human_legal" if blocked else "legacy"), False


def legal_cleared(slug: str, gate: str, force: bool = False) -> bool:
    """legal_gate()의 통과 여부만 반환."""
    return legal_gate(slug, gate, force)[0]


def calculator_name(slug: str) -> str:
    """slug → 사람 가독 이름(registry.name). 없으면 slug 그대로(알림 표기용)."""
    r = load_registry_v3().get(slug) or {}
    return r.get("name") or slug


_AUTO_HEADER = (
    "# registry_auto.yaml — App Factory 자동생성 계산기 registry (RMS G-1)\n"
    "#\n"
    "# ⚠️ 이 파일은 App Factory(modules/app_factory.save_app)가 자동으로 씁니다. 사람이 직접 편집하지 마세요.\n"
    "# 자동생성 엔트리는 legal(law/article/authority 등) 전부 null + needs_human_legal: true 입니다.\n"
    "# 정식 legal 검증이 끝나면 rms_promote.py 워크플로를 통해 docs/legal_basis.master.yaml 에 승격하세요\n"
    "# (동일 slug는 master.yaml 이 우선하므로, 승격 후 이 파일의 항목은 자동으로 무시됩니다).\n"
)


def add_auto_entry(slug: str, entry: dict) -> None:
    """registry_auto.yaml에 엔트리 추가/갱신(PyYAML safe_dump — 자동생성 전용이라 포맷 보존 불필요).
    헤더 주석 재삽입, 캐시 무효화. slug가 이미 있으면 덮어씀(재생성 대응)."""
    import yaml
    data = _read_yaml(_AUTO_PATH)   # 기존 엔트리(없으면 {})
    data[str(slug)] = entry
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)
    _AUTO_PATH.write_text(_AUTO_HEADER + "\n" + body, encoding="utf-8")
    invalidate()


def remove_auto_entry(slug: str) -> bool:
    """registry_auto.yaml에서 slug 엔트리 제거. 존재하지 않으면 False 반환."""
    import yaml
    data = _read_yaml(_AUTO_PATH)
    if str(slug) not in data:
        return False
    del data[str(slug)]
    body = yaml.safe_dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)
    _AUTO_PATH.write_text(_AUTO_HEADER + "\n" + body, encoding="utf-8")
    invalidate()
    return True
