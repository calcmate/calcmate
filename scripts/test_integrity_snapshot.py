# -*- coding: utf-8 -*-
"""scripts/test_integrity_snapshot.py — 운영 파일 외부 무결성 스냅샷(운영자 전용 도구).

CALCMATE-CALCULATOR-QUALITY-R42. 절차·판정 규칙은 docs/testing/external_integrity_runbook.md.

⚠️ 이 도구는 운영 파일(DB·config·secrets·budget·큐)의 바이트를 읽어 SHA-256을 계산하는
   유일한 주체다. 운영자가 직접 실행한다 — AI 에이전트·테스트 프로세스는 실행하지 않는다.
   결과 파일에는 해시·크기·mtime만 기록하고 내용은 기록하지 않는다.

하위 명령(대상 경로를 인자로 받지 않는다 — 대상은 아래 TARGET_FILES/TARGET_DIRS 상수뿐):
  pre    --results-dir DIR                     → DIR/<run_id>/pre.json 생성, run_id 출력
  post   --results-dir DIR --run-id ID --max-age-min N
                                               → pre 검증 후 DIR/<run_id>/post.json 생성
  verify --results-dir DIR --run-id ID --max-age-min N
         --session-start ISO --session-end ISO --pytest-exitstatus CODE
                                               → DIR/<run_id>/verdict.json 생성, verdict 출력

공통 거부 규칙: 결과 디렉터리는 이미 존재하는 저장소 밖 절대경로여야 한다(도구가 만들지 않음).
기존 결과 파일은 덮어쓰지 않는다. 형식 오류·불일치·만료·누락·읽기 실패는 모두 거부/INVALID.

한계(1단계, HMAC 미도입): self_sha256·pre_ref는 우발적 손상·순서 뒤바뀜·재사용을 막지만,
같은 OS 사용자 권한이면 결과 파일을 위조할 수 있다. 위조 방지 수단이 아니다.
"""
import argparse
import getpass
import hashlib
import json
import os
import re
import socket
import stat
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = "calcmate.integrity_snapshot"
SCHEMA_VERSION = 1
TOOL_NAME = "test_integrity_snapshot"
TOOL_VERSION = "1.0.0"
TARGET_LIST_VERSION = "TL-1"

REPO_ROOT = Path(__file__).resolve().parent.parent
# TL-1: tests/conftest.py internal fingerprint 대상(_FINGERPRINT_FILES/_FINGERPRINT_DIRS) + 운영 큐.
# conftest(external 모드)는 이 목록이 internal 대상을 모두 포함하는지 시작 시 확인한다.
TARGET_FILES = (
    "data/blog_auto.db", "data/cache/dashboard_cache.db", "data/workspace/calculators.db",
    "data/calcmate.db", "data/calculators.db", "config/config.yaml", "config/secrets.yaml",
    "data/logs/budget.json", "data/sync/pending_sync.json",
)
TARGET_DIRS = ("data/workspace/_site", "docs/registry", "data/outputs")

# R51: run_id 형식(cmd_pre가 만드는 형식과 동일) — UTC 시각 "YYYYMMDDTHHMMSSZ" + "-" + uuid4().hex(소문자 32자리).
# 경로 구분자·".."·드라이브·절대경로가 들어갈 수 없으므로, 결과 디렉터리와 결합하기 전에 이 형식으로 거부한다.
RUN_ID_PATTERN = re.compile(r"\d{8}T\d{6}Z-[0-9a-f]{32}")
RESULT_FILES = ("pre.json", "post.json", "verdict.json")


def is_valid_run_id(run_id) -> bool:
    return isinstance(run_id, str) and RUN_ID_PATTERN.fullmatch(run_id) is not None


# R57: 경로 해석·파일 상태 조회는 이 별칭을 거친다(테스트에서 실패·경합을 주입하기 위함).
def _resolve_path(path) -> Path:
    return Path(path).resolve()


_lstat = os.lstat


class PathIntegrityError(ValueError):
    """결과 파일을 연 뒤의 동일성·링크 검사 실패(경합·하드링크·symlink 의심). fail-closed."""


def _opened_file_problems(path: Path, fh) -> list:
    """R57: 이미 연 핸들과 현재 경로가 같은 일반 파일이고, 하드링크가 하나뿐이며, 경로 해석이
    검사 때와 같은지 확인한다(검사→열기 사이 교체·하드링크·symlink 대체 탐지). 문제 목록을 반환."""
    problems = []
    opened = os.fstat(fh.fileno())
    try:
        current = _lstat(path)
        resolved_now = _resolve_path(path)
    except OSError as e:
        return [f"열린 뒤 경로 상태 확인 실패: {type(e).__name__}"]
    if not stat.S_ISREG(opened.st_mode):
        problems.append("일반 파일이 아님")
    if stat.S_ISLNK(current.st_mode):
        problems.append("경로가 symlink임")
    if not opened.st_ino or not current.st_ino:
        # R58: 파일 번호를 제공하지 않는 파일시스템에서는 아래 동일성 비교가 항상 같아져 무의미하다 — 거부.
        problems.append("파일 번호(st_ino)를 확인할 수 없어 동일성을 검증할 수 없음")
    elif (opened.st_dev, opened.st_ino) != (current.st_dev, current.st_ino):
        problems.append("열린 파일과 현재 경로의 파일이 다름(교체 의심)")
    if opened.st_nlink != 1:
        problems.append(f"하드링크 수가 1이 아님({opened.st_nlink})")
    if resolved_now != Path(path):
        problems.append(f"경로 해석 결과가 바뀜: {resolved_now}")
    return problems


def _read_result_bytes(path) -> bytes:
    """결과 파일을 열고, 같은 핸들에서 동일성·링크 검사를 통과한 경우에만 그 핸들로 읽는다."""
    p = Path(path)
    with open(p, "rb") as fh:
        problems = _opened_file_problems(p, fh)
        if problems:
            raise PathIntegrityError(f"결과 파일 무결성 검사 실패({p.name}): " + "; ".join(problems))
        return fh.read()


def contained_run_dir(results_dir, run_id) -> Path:
    """검증된 결과 디렉터리 바로 아래의 run 디렉터리. run_id 형식이 틀리거나, 결합·정규화(symlink 해석)
    결과가 결과 디렉터리의 직속 하위가 아니면 ValueError(fail-closed). 경로 해석 중 OSError도
    ValueError로 바꿔 같은 거부 경로로 보낸다(R57)."""
    if not is_valid_run_id(run_id):
        raise ValueError(f"run_id 형식 오류(YYYYMMDDTHHMMSSZ-<32자리 소문자 hex>만 허용): {run_id!r}")
    try:
        root = _resolve_path(results_dir)
        run_dir = _resolve_path(root / run_id)
    except OSError as e:
        raise ValueError(f"경로 해석 실패(fail-closed): {type(e).__name__}: {e}") from None
    if run_dir.parent != root or run_dir.name != run_id:
        raise ValueError(f"run 디렉터리가 결과 디렉터리 밖으로 벗어남: {run_dir}")
    return run_dir


def contained_result_file(results_dir, run_id, name: str) -> Path:
    """pre/post/verdict 결과 파일 경로. 이름은 RESULT_FILES만 허용하고, symlink를 해석한 실제 경로가
    run 디렉터리의 직속 파일이 아니면 ValueError(fail-closed)."""
    if name not in RESULT_FILES:
        raise ValueError(f"허용되지 않은 결과 파일 이름: {name!r}")
    run_dir = contained_run_dir(results_dir, run_id)
    try:
        path = _resolve_path(run_dir / name)
    except OSError as e:
        raise ValueError(f"경로 해석 실패(fail-closed): {type(e).__name__}: {e}") from None
    if path.parent != run_dir or path.name != name:
        raise ValueError(f"결과 파일이 run 디렉터리 밖을 가리킴: {path}")
    return path


REQUIRED_FIELDS = ("schema", "schema_version", "tool", "run_id", "phase", "target_list_version",
                   "target_list_sha256", "repo_root", "configured_root", "host", "os_user",
                   "started_at", "completed_at", "targets", "result", "self_sha256")


# ── 공용 계산 ─────────────────────────────────────────────────────────

def _canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def target_list_sha256() -> str:
    return hashlib.sha256(_canonical({"version": TARGET_LIST_VERSION, "files": list(TARGET_FILES),
                                      "dirs": list(TARGET_DIRS)})).hexdigest()


def tool_source_sha256() -> str:
    return hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest()


def self_sha256(doc: dict) -> str:
    return hashlib.sha256(_canonical({k: v for k, v in doc.items() if k != "self_sha256"})).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_utc(value) -> datetime:
    dt = datetime.fromisoformat(str(value))
    if dt.tzinfo is None:
        raise ValueError(f"시간대 없는 시각: {value}")
    return dt.astimezone(timezone.utc)


def _file_entry(rel: str) -> dict:
    p = REPO_ROOT / rel
    entry = {"path": rel, "kind": "file", "algo": "sha256"}
    try:
        if not p.exists():
            return {**entry, "status": "absent"}
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        st = p.stat()
        return {**entry, "status": "ok", "sha256": h.hexdigest(), "size": st.st_size,
                "mtime_ns": st.st_mtime_ns}
    except OSError as e:
        return {**entry, "status": "error", "error": type(e).__name__}


def _dir_entry(rel: str) -> dict:
    # tests/conftest.py _dir_digest와 같은 규칙(meta-v1): 상대경로|크기|mtime_ns를 정렬해 SHA-256.
    p = REPO_ROOT / rel
    entry = {"path": rel, "kind": "dir", "algo": "meta-v1"}
    try:
        if not p.exists():
            return {**entry, "status": "absent"}
        h = hashlib.sha256()
        count = 0
        for f in sorted(p.rglob("*")):
            if f.is_file():
                st = f.stat()
                h.update(f"{f.relative_to(p)}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8"))
                count += 1
        return {**entry, "status": "ok", "digest": h.hexdigest(), "entries": count}
    except OSError as e:
        return {**entry, "status": "error", "error": type(e).__name__}


def _configured_root():
    # 운영자 측에서만 config.yaml의 _root 값을 읽는다(tests/conftest.py external 모드는 이 값을 쓴다).
    try:
        import yaml
        with open(REPO_ROOT / "config" / "config.yaml", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        value = raw.get("_root")
        return str(Path(value).resolve()) if value else None
    except Exception:
        return None


# ── 검증(conftest external 모드와 공유) ───────────────────────────────

def _is_sha256_hex(value) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _structure_errors(doc: dict, phase: str) -> list:
    """R44(D1/D2): 필드 타입과 대상 항목 구조 검사. 잘못되면 명시적인 오류 목록을 반환한다."""
    errors = []
    if not isinstance(doc["tool"], dict):
        errors.append("tool이 객체가 아님")
    if not isinstance(doc["targets"], list):
        errors.append("targets가 목록이 아님")
    else:
        file_paths, dir_paths = set(TARGET_FILES), set(TARGET_DIRS)
        for i, t in enumerate(doc["targets"]):
            if not isinstance(t, dict):
                errors.append(f"targets[{i}]가 객체가 아님")
                continue
            path, kind, status = t.get("path"), t.get("kind"), t.get("status")
            if not isinstance(path, str):
                errors.append(f"targets[{i}].path가 문자열이 아님")
                continue
            expected_kind = "file" if path in file_paths else "dir" if path in dir_paths else None
            if kind != expected_kind:
                errors.append(f"targets[{i}]({path}) kind 불일치: {kind!r}")
            if status not in ("ok", "absent", "error"):
                errors.append(f"targets[{i}]({path}) status 값 오류: {status!r}")
            elif status == "ok":
                key = "sha256" if kind == "file" else "digest"
                if not _is_sha256_hex(t.get(key)):
                    errors.append(f"targets[{i}]({path}) {key} 형식 오류")
    for key in ("self_sha256", "target_list_sha256"):
        if not _is_sha256_hex(doc[key]):
            errors.append(f"{key} 형식 오류")
    if phase == "post":
        pre_ref = doc["pre_ref"]
        if not isinstance(pre_ref, dict) or not _is_sha256_hex(pre_ref.get("sha256")):
            errors.append("pre_ref가 {'sha256': <64자리 hex>} 형식이 아님")
    return errors


def validate(doc, *, phase: str, run_id: str, max_age_min=None, now=None) -> list:
    """스냅샷 문서 검증. 오류 메시지 목록을 반환(빈 목록이면 유효)."""
    errors = []
    if not isinstance(doc, dict):
        return ["JSON 최상위가 객체가 아님"]
    missing = [k for k in REQUIRED_FIELDS if k not in doc]
    if phase == "post" and "pre_ref" not in doc:
        missing.append("pre_ref")
    if missing:
        return [f"필수 필드 누락: {missing}"]
    # R44(D1): 구조·타입을 먼저 확인한다. 아래 비교·반복은 이 검사를 통과한 문서에만 수행한다.
    structure = _structure_errors(doc, phase)
    if structure:
        return structure
    if doc["schema"] != SCHEMA or doc["schema_version"] != SCHEMA_VERSION:
        errors.append("schema/schema_version 불일치")
    if doc["phase"] != phase:
        errors.append(f"phase 불일치: {doc['phase']!r} != {phase!r}")
    if doc["run_id"] != run_id:
        errors.append("run_id 불일치")
    if doc["self_sha256"] != self_sha256(doc):
        errors.append("self_sha256 불일치(손상 또는 수정됨)")
    if doc["target_list_version"] != TARGET_LIST_VERSION or doc["target_list_sha256"] != target_list_sha256():
        errors.append("대상 목록 버전/해시 불일치")
    tool = doc.get("tool") or {}
    if tool.get("name") != TOOL_NAME or tool.get("source_sha256") != tool_source_sha256():
        errors.append("도구 이름/소스 해시 불일치(다른 버전의 도구로 만든 결과)")
    if doc["result"] != "complete":
        errors.append(f"result가 complete가 아님: {doc['result']!r}")
    paths = [t.get("path") for t in doc["targets"] if isinstance(t, dict)]
    expected = list(TARGET_FILES) + list(TARGET_DIRS)
    if len(paths) != len(set(paths)):
        errors.append("대상 경로 중복")
    if sorted(paths) != sorted(expected):
        errors.append("대상 집합이 TL과 다름(누락 또는 예상 밖 경로)")
    bad = [t.get("path") for t in doc["targets"] if isinstance(t, dict) and t.get("status") not in ("ok", "absent")]
    if bad:
        errors.append(f"대상 읽기 실패: {bad}")
    try:
        completed = _parse_utc(doc["completed_at"])
        started = _parse_utc(doc["started_at"])
        now = now or _utc_now()
        if not (started <= completed <= now):
            errors.append("시각 순서 오류(started_at ≤ completed_at ≤ 현재)")
        if max_age_min is not None and now - completed > timedelta(minutes=int(max_age_min)):
            errors.append(f"만료됨(completed_at 이후 {max_age_min}분 초과)")
    except (ValueError, TypeError) as e:
        errors.append(f"시각 형식 오류: {e}")
    return errors


def load_and_validate(path, *, phase: str, run_id: str, max_age_min=None, now=None):
    """(doc 또는 None, 오류 목록). 파일이 없거나 JSON이 아니면 오류."""
    doc, errors, _raw = load_and_validate_with_raw(path, phase=phase, run_id=run_id,
                                                   max_age_min=max_age_min, now=now)
    return doc, errors


def load_and_validate_with_raw(path, *, phase: str, run_id: str, max_age_min=None, now=None):
    """R58: (doc 또는 None, 오류 목록, 검증한 원본 바이트 또는 None). pre_ref 해시를 다시 읽은 내용이
    아니라 검증에 쓴 바로 그 바이트로 계산하기 위함(검증 후 교체 경합 차단)."""
    p = Path(path)
    if not p.is_file():
        return None, [f"{phase}.json 없음: {p}"], None
    try:
        raw = _read_result_bytes(p)                # R57: 연 핸들에서 동일성·하드링크 검사 후 읽기
    except PathIntegrityError as e:
        return None, [f"{phase}.json {e}"], None
    except OSError as e:
        return None, [f"{phase}.json 읽기/파싱 실패: {type(e).__name__}"], None
    try:
        doc = json.loads(raw.decode("utf-8"))
    except ValueError as e:
        return None, [f"{phase}.json 읽기/파싱 실패: {type(e).__name__}"], None
    try:
        errors = validate(doc, phase=phase, run_id=run_id, max_age_min=max_age_min, now=now)
    except Exception as e:
        # R44(D1): 예상하지 못한 구조로 검증 중 예외가 나도 호출부(conftest external 모드, post/verify)가
        # 중단되지 않고 명시적인 검증 실패로 거부하도록 오류 목록으로 돌려준다(성공으로 바꾸지 않음).
        errors = [f"{phase}.json 검증 중 예외: {type(e).__name__}: {e}"]
    return (None if errors else doc), errors, (None if errors else raw)


# ── 하위 명령 ─────────────────────────────────────────────────────────

def _results_dir(raw: str) -> Path:
    p = Path(raw)
    if not p.is_absolute():
        raise SystemExit(f"거부: --results-dir는 절대경로여야 함: {raw}")
    try:
        p = _resolve_path(p)
    except OSError as e:
        raise SystemExit(f"거부: --results-dir 경로 해석 실패(fail-closed): {type(e).__name__}: {e}")
    if p == REPO_ROOT or REPO_ROOT in p.parents:
        raise SystemExit(f"거부: --results-dir가 저장소 안에 있음: {p}")
    if not p.is_dir():
        raise SystemExit(f"거부: --results-dir가 존재하지 않음(도구는 만들지 않는다 — 운영자가 생성·ACL 설정): {p}")
    return p


def _write_new(path: Path, doc: dict):
    if path.exists():
        raise SystemExit(f"거부: 기존 결과를 덮어쓰지 않음: {path}")
    # R59: 예상 가능한 I/O 오류는 traceback 대신 명확한 거부로 끝낸다(종료 코드는 기존과 같은 1).
    try:
        f = open(path, "x", encoding="utf-8")   # 'x' — 이미 있으면 실패(경합 방지)
    except FileExistsError:
        raise SystemExit(f"거부: 기존 결과를 덮어쓰지 않음(생성 직전에 생김): {path}") from None
    except OSError as e:
        raise SystemExit(f"거부: 결과 파일을 만들 수 없음({Path(path).name}): {type(e).__name__}: {e}") from None
    with f:
        # R57: 새로 만든 파일이 검사한 경로의 그 파일인지 다시 확인한 뒤에만 내용을 쓴다. 실패하면 내용 없이
        # 거부한다(빈 파일이 남을 수 있음 — 이후 같은 run_id의 post/verify는 기존 파일로 거부된다).
        problems = _opened_file_problems(Path(path), f)
        if problems:
            raise SystemExit(f"거부: 새 결과 파일 검사 실패 — 내용을 기록하지 않음({Path(path).name}): "
                             + "; ".join(problems))
        try:
            json.dump(doc, f, ensure_ascii=False, indent=2, sort_keys=True)
        except OSError as e:
            raise SystemExit(f"거부: 결과 파일 기록 중 오류({Path(path).name}) — 불완전한 파일이 남았을 수 있음. "
                             f"이 run_id는 쓰지 말고 새 pre부터 다시 시작: {type(e).__name__}: {e}") from None


def _snapshot(run_id: str, phase: str) -> dict:
    started = _utc_now()
    targets = [_file_entry(r) for r in TARGET_FILES] + [_dir_entry(r) for r in TARGET_DIRS]
    doc = {
        "schema": SCHEMA, "schema_version": SCHEMA_VERSION,
        "tool": {"name": TOOL_NAME, "version": TOOL_VERSION, "source_sha256": tool_source_sha256()},
        "run_id": run_id, "phase": phase,
        "target_list_version": TARGET_LIST_VERSION, "target_list_sha256": target_list_sha256(),
        "repo_root": str(REPO_ROOT), "configured_root": _configured_root(),
        "host": socket.gethostname(), "os_user": getpass.getuser(),
        "started_at": started.isoformat(timespec="seconds"),
        "targets": targets,
    }
    doc["result"] = "complete" if all(t["status"] in ("ok", "absent") for t in targets) else "failed"
    doc["completed_at"] = _utc_now().isoformat(timespec="seconds")
    return doc


def _contained_or_exit(fn):
    # R51: 결과 경로 경계 위반은 실행을 거부한다(fail-closed).
    try:
        return fn()
    except ValueError as e:
        raise SystemExit(f"거부: {e}")


def cmd_pre(args) -> int:
    root = _results_dir(args.results_dir)
    run_id = _utc_now().strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex
    run_dir = _contained_or_exit(lambda: contained_run_dir(root, run_id))
    try:
        run_dir.mkdir(exist_ok=False)             # 같은 run_id 디렉터리가 있으면 실패
    except FileExistsError:
        raise SystemExit(f"거부: 같은 run 디렉터리가 이미 있음: {run_dir}") from None
    except OSError as e:
        raise SystemExit(f"거부: run 디렉터리를 만들 수 없음: {type(e).__name__}: {e}") from None
    doc = _snapshot(run_id, "pre")
    doc["self_sha256"] = self_sha256(doc)
    _write_new(_contained_or_exit(lambda: contained_result_file(root, run_id, "pre.json")), doc)
    print(f"run_id={run_id}")
    print(f"result={doc['result']}")
    return 0 if doc["result"] == "complete" else 2


def cmd_post(args) -> int:
    root = _results_dir(args.results_dir)
    pre_path = _contained_or_exit(lambda: contained_result_file(root, args.run_id, "pre.json"))
    post_path = _contained_or_exit(lambda: contained_result_file(root, args.run_id, "post.json"))
    pre, errors, pre_bytes = load_and_validate_with_raw(pre_path, phase="pre", run_id=args.run_id,
                                    max_age_min=args.max_age_min)
    if errors:
        print("거부: pre 검증 실패:\n- " + "\n- ".join(errors))
        return 2
    doc = _snapshot(args.run_id, "post")
    doc["pre_ref"] = {"sha256": hashlib.sha256(pre_bytes).hexdigest()}   # R58: 검증한 바이트 그대로
    doc["self_sha256"] = self_sha256(doc)
    _write_new(post_path, doc)
    print(f"result={doc['result']}")
    return 0 if doc["result"] == "complete" else 2


def cmd_verify(args) -> int:
    root = _results_dir(args.results_dir)
    pre_path = _contained_or_exit(lambda: contained_result_file(root, args.run_id, "pre.json"))
    post_path = _contained_or_exit(lambda: contained_result_file(root, args.run_id, "post.json"))
    verdict_path = _contained_or_exit(lambda: contained_result_file(root, args.run_id, "verdict.json"))
    reasons = []
    pre, pre_errors, pre_bytes = load_and_validate_with_raw(pre_path, phase="pre", run_id=args.run_id)
    post, post_errors = load_and_validate(post_path, phase="post", run_id=args.run_id)
    reasons += [f"pre: {e}" for e in pre_errors] + [f"post: {e}" for e in post_errors]
    changed = []
    if pre and post:
        try:
            # R44(D2): pre_ref 구조는 validate()가 이미 확인했지만, 여기서도 타입을 다시 확인하고
            # 비교 중 예외가 나면 INVALID로 기록한다(예외로 중단되거나 NO_CHANGE가 되지 않게).
            pre_ref = post.get("pre_ref")
            pre_file_sha = hashlib.sha256(pre_bytes).hexdigest()   # R58: 검증한 바이트 그대로
            if not isinstance(pre_ref, dict) or pre_ref.get("sha256") != pre_file_sha:
                reasons.append("post.pre_ref가 현재 pre.json과 연결되지 않음")
            try:
                pre_done = _parse_utc(pre["completed_at"])
                s_start, s_end = _parse_utc(args.session_start), _parse_utc(args.session_end)
                post_start = _parse_utc(post["started_at"])
                if not (pre_done <= s_start <= s_end <= post_start):
                    reasons.append("시각 연결 오류(pre.completed_at ≤ session_start ≤ session_end ≤ post.started_at)")
                if s_start - pre_done > timedelta(minutes=int(args.max_age_min)):
                    reasons.append(f"pre가 세션 시작 시점에 이미 만료({args.max_age_min}분 초과)")
            except (ValueError, TypeError) as e:
                reasons.append(f"세션 시각 형식 오류: {e}")
            before = {t["path"]: t for t in pre["targets"]}
            for t in post["targets"]:
                b = before.get(t["path"], {})
                keys = ("status", "sha256") if t["kind"] == "file" else ("status", "digest")
                if any(b.get(k) != t.get(k) for k in keys):
                    changed.append(t["path"])
        except Exception as e:
            reasons.append(f"verify 비교 중 예외: {type(e).__name__}: {e}")
    if reasons:
        verdict = "INVALID"
    elif changed:
        verdict = "CHANGED"
    else:
        verdict = "NO_CHANGE"
    out = {"schema": SCHEMA + ".verdict", "schema_version": SCHEMA_VERSION, "run_id": args.run_id,
           "verdict": verdict, "changed_targets": changed, "reasons": reasons,
           "pytest_exitstatus": int(args.pytest_exitstatus),
           "session_start": args.session_start, "session_end": args.session_end,
           "verified_at": _utc_now().isoformat(timespec="seconds"),
           "tool_source_sha256": tool_source_sha256()}
    out["self_sha256"] = self_sha256(out)
    _write_new(verdict_path, out)
    print(f"verdict={verdict}")
    for p in changed:
        print(f"changed: {p}")
    for r in reasons:
        print(f"reason: {r}")
    # 무결성 PASS 조건: verdict == NO_CHANGE. 테스트 PASS는 pytest_exitstatus == 0을 별도로 본다.
    return 0 if verdict == "NO_CHANGE" else 2


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CalcMate 운영 파일 외부 무결성 스냅샷(운영자 전용)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pre")
    p.add_argument("--results-dir", required=True)
    p.set_defaults(func=cmd_pre)
    p = sub.add_parser("post")
    p.add_argument("--results-dir", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--max-age-min", required=True, type=int)
    p.set_defaults(func=cmd_post)
    p = sub.add_parser("verify")
    p.add_argument("--results-dir", required=True)
    p.add_argument("--run-id", required=True)
    p.add_argument("--max-age-min", required=True, type=int)
    p.add_argument("--session-start", required=True)
    p.add_argument("--session-end", required=True)
    p.add_argument("--pytest-exitstatus", required=True, type=int)
    p.set_defaults(func=cmd_verify)
    args = ap.parse_args(argv)
    if getattr(args, "max_age_min", 1) <= 0:
        raise SystemExit("거부: --max-age-min은 양의 정수")
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
