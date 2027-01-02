# -*- coding: utf-8 -*-
"""modules/rms.py — Regulation Management System 핵심 모듈 (Phase G)

워크플로: DETECTED → DRAFT → UNDER_REVIEW → APPROVED → PROMOTED / REJECTED

설계 원칙:
- master.yaml 에는 APPROVED+회귀통과 항목만 승격
- 사람이 최종 게이트(자동 승격 없음)
- 모든 상태 전이 → LEGAL_BASIS_AUDIT.md + archive/ 스냅샷 기록

CQ05-D4 RMS 쓰기 안전(CALCMATE-CQ05-D4-RMS-SAFE-PATCH-IMPLEMENTATION-01):
- 쓰기 경로는 _read_yaml_for_write()로 읽는다 — 손상·빈 문서·dict 아님·(master) 파일 없음이면
  빈 데이터로 바꾸지 않고 쓰기를 거부한다(fail-closed). 읽기 전용 표시용 _read_yaml()은 그대로다.
- 파일 쓰기는 같은 디렉터리 임시 파일 → flush·fsync → os.replace. 교체 전 실패면 원본 바이트 유지.
- schema_version 등 최상위 메타데이터는 읽은 그대로 다시 쓴다. master에는 rms_* 내부 필드를 쓰지 않는다.
- 승격 전 master 원본 바이트를 legal_basis.backup/에 백업하고 경로·해시를 AUDIT에 남긴다.
- promote/create_draft/approve_draft는 프로세스 간 잠금 파일 하나로 직렬화한다. 충돌은 즉시 실패,
  남은 잠금은 자동 해제하지 않는다. 회귀 테스트는 잠금 밖에서 돌리고 잠금 안에서 해시(CAS)·전제조건을
  다시 확인한다.
- 단계별 실패는 status ERROR(운영 파일 변경 전) / PARTIAL(master 교체 후 후속 단계 실패)로 구분한다.
- 쓰기용 YAML 파싱은 최상위·중첩 mapping의 중복 키를 거부한다(PyYAML 기본은 마지막 값으로 덮어씀).
- master 승격은 대상 slug의 최상위 블록만 텍스트로 교체한다(방식 ③, CALCMATE-CQ05-D4-RMS-GAP-FIX-01).
  비대상 구간(헤더·다른 slug·주석·공백·줄바꿈)은 원문 바이트 그대로이고, 대상 블록 안의 주석·서식만
  사라진다. 경계가 모호하거나 검증에 실패하면 쓰기를 거부하며 전체 덤프로 넘어가지 않는다.
  draft는 기존처럼 전체를 다시 쓴다(주석 보존 대상 아님).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml

_BASE = Path(__file__).resolve().parent.parent
_MASTER = _BASE / "docs" / "legal_basis.master.yaml"
_DRAFT  = _BASE / "docs" / "legal_basis.draft.yaml"
_ARCHIVE_DIR = _BASE / "docs" / "legal_basis.archive"
_AUDIT  = _BASE / "docs" / "LEGAL_BASIS_AUDIT.md"
_BACKUP_DIR = _BASE / "docs" / "legal_basis.backup"      # 승격 직전 master 원본 바이트(삭제·정리하지 않음)
_LOCK_PATH = _BASE / "docs" / ".rms_write.lock"          # RMS 쓰기 프로세스 간 잠금(O_CREAT|O_EXCL)
_WORKFLOW_STATES = ("DETECTED", "DRAFT", "UNDER_REVIEW", "APPROVED", "PROMOTED", "REJECTED")
_META_KEYS = ("schema_version",)                         # slug가 아닌 최상위 메타데이터 키

_DRAFT_HEADER = (
    "# legal_basis.draft.yaml -- 법령 변경 검토 워크스페이스 (RMS G-2)\n"
    "# 이 파일은 법령 변경 감지 시 자동 생성되는 DRAFT 항목을 담습니다.\n"
    "# 직접 편집해도 계산기에 반영되지 않습니다 -- rms_promote.py 워크플로 필요.\n"
    "#\n"
)


class RmsIntegrityError(RuntimeError):
    """쓰기 전에 읽은 RMS YAML이 손상·빈 문서·형식 오류이거나 전제조건이 깨짐 — 쓰기 거부."""


class RmsLockError(RuntimeError):
    """다른 RMS 쓰기 작업의 잠금 파일이 있음 — 즉시 실패(자동 해제 없음)."""


# ── 유틸 ──────────────────────────────────────────────────────────────────────

def _read_yaml(path: Path) -> dict:
    """읽기 전용 표시용(관대함): 오류·빈 문서면 {}. 쓰기 경로에서는 쓰지 않는다 — _read_yaml_for_write()."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict):
            data.pop("schema_version", None)
            return data
    except FileNotFoundError:
        pass
    except Exception:
        pass
    return {}


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _read_yaml_for_write(path: Path, *, allow_missing: bool = False) -> tuple[dict, Optional[bytes]]:
    """쓰기 경로용 fail-closed 읽기 → (data, 원본 바이트). 파일이 없을 때 allow_missing이면 ({}, None).
    손상(파싱·인코딩 오류)·빈 문서·최상위 dict 아님·(allow_missing=False) 파일 없음은 RmsIntegrityError.
    schema_version 등 메타데이터는 제거하지 않는다(다시 쓸 때 그대로 보존)."""
    try:
        raw = path.read_bytes()
    except FileNotFoundError:
        if allow_missing:
            return {}, None
        raise RmsIntegrityError(f"{path.name} 없음 — 쓰기 거부")
    except OSError as e:     # 권한·잠김·장치 오류 — 빈 데이터로 위장하지 않는다
        raise RmsIntegrityError(
            f"{path.name} 읽기 실패({type(e).__name__}: {e}) — 원본 보존, 쓰기 거부") from e
    try:
        data = _strict_load(raw.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError, RecursionError) as e:
        raise RmsIntegrityError(
            f"{path.name} 파싱 실패({type(e).__name__}: {e}) — 원본 보존, 쓰기 거부") from e
    if data is None:
        raise RmsIntegrityError(f"{path.name}이 빈 문서 — 원본 보존, 쓰기 거부")
    if not isinstance(data, dict):
        raise RmsIntegrityError(
            f"{path.name} 최상위 값이 dict가 아님({type(data).__name__}) — 원본 보존, 쓰기 거부")
    return data, raw


class _DuplicateKeyError(yaml.YAMLError):
    """mapping 안의 중복 키(PyYAML 기본 동작은 마지막 값으로 조용히 덮어씀)."""


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader + 모든 mapping(최상위·중첩)의 중복 키 거부."""

    def construct_mapping(self, node, deep=False):
        if isinstance(node, yaml.MappingNode):
            seen = set()
            for key_node, _ in node.value:
                if key_node.tag == "tag:yaml.org,2002:merge":
                    continue
                key = self.construct_object(key_node, deep=True)
                try:
                    duplicate = key in seen
                except TypeError:          # 해시 불가 키는 SafeConstructor가 자체 오류로 거부한다
                    continue
                if duplicate:
                    raise _DuplicateKeyError(
                        f"중복 키 {key!r} (line {key_node.start_mark.line + 1})")
                seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _strict_load(text: str):
    """단일 문서만 허용(여러 문서면 ComposerError), 중복 키 거부."""
    return yaml.load(text, Loader=_StrictLoader)


_CONTAINERS = (dict, list, tuple, set)


def _has_cycle(root) -> bool:
    """자기 자신을 다시 가리키는 컨테이너(재귀 alias, 예: `a: &r [*r]`)가 있는지 반복(비재귀) 탐색으로
    확인한다. 재귀가 아닌 공유 alias·merge key 결과는 순환이 아니므로 허용한다. 이미 끝까지 확인한
    노드는 다시 보지 않는다."""
    if not isinstance(root, _CONTAINERS):
        return False

    def _children(o):
        if isinstance(o, dict):
            return [*o.keys(), *o.values()]
        return list(o)

    done: set[int] = set()
    on_path = {id(root)}
    stack = [(root, iter(_children(root)))]
    while stack:
        node, it = stack[-1]
        child = next(it, _SENTINEL)
        if child is _SENTINEL:
            on_path.discard(id(node))
            done.add(id(node))
            stack.pop()
            continue
        if isinstance(child, _CONTAINERS) and id(child) not in done:
            if id(child) in on_path:
                return True
            on_path.add(id(child))
            stack.append((child, iter(_children(child))))
    return False


_SENTINEL = object()


def _err_text(e: BaseException) -> str:
    """예외 종류·메시지 + add_note로 붙은 진단(임시 파일·잠금 정리 실패 등)."""
    notes = getattr(e, "__notes__", None) or []
    return f"{type(e).__name__}: {e}" + "".join(f" [{n}]" for n in notes)


def _atomic_write_bytes(path: Path, raw: bytes) -> None:
    """같은 디렉터리 임시 파일에 쓰고 flush·fsync 후 os.replace로 교체한다. 어느 단계에서 실패해도
    원본 바이트는 그대로이고 이 함수가 만든 임시 파일만 지운다. 교체 실패(Windows에서 다른 핸들이
    대상 파일을 연 경우 등)는 재시도하지 않고 올린다. 정전 시 rename 영속성은 보장하지 않는다.
    대상 파일이 이미 있으면 그 mode를 임시 파일에 복사한다(Windows에서는 읽기 전용 비트만 의미가
    있다). 새 파일은 mkstemp 기본 권한(소유자 전용)을 그대로 둔다 — 권한을 넓히지 않는다.
    임시 파일 정리 실패는 원래 예외를 바꾸지 않고 그 예외의 note로만 덧붙인다."""
    path = Path(path)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            os.chmod(tmp, stat.S_IMODE(os.stat(path).st_mode))
        os.replace(tmp, path)
    except BaseException as err:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass
        except OSError as cleanup_err:
            err.add_note(f"RMS 임시 파일 정리 실패(수동 삭제 필요): {tmp} "
                         f"({type(cleanup_err).__name__}: {cleanup_err})")
        raise


def _render_yaml(data: dict, header: str = "") -> bytes:
    """기존 Path.write_text(encoding="utf-8")와 같은 바이트(텍스트 모드 줄바꿈 변환 포함)."""
    body = yaml.dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)
    return (header + "\n" + body).replace("\n", os.linesep).encode("utf-8")


def _write_yaml(path: Path, data: dict, header: str = "") -> None:
    _atomic_write_bytes(path, _render_yaml(data, header))


# ── master 주석 보존(방식 ③): 대상 slug의 최상위 블록만 텍스트 교체 ─────────────
# 전체 파일을 다시 덤프하지 않는다. 비대상 구간(헤더·다른 slug·그 주석·공백·줄바꿈)은 원문 바이트 그대로,
# 대상 블록 안의 주석·서식만 사라진다. 경계를 확정할 수 없는 입력은 거부하고 전체 덤프로 넘어가지 않는다.

class _NoAliasDumper(yaml.Dumper):
    def ignore_aliases(self, data):
        return True


_TOP_KEY_RE = re.compile(
    r"""^(?:"((?:[^"\\]|\\.)*)"|'((?:[^']|'')*)'|([^\s#'"{\[&*!|>?%@`,\]}-][^:#]*?))\s*:(?:\s|$)""")


def _yaml_newline(text: str) -> str:
    crlf = text.count("\r\n")
    if crlf and (text.count("\n") != crlf or text.count("\r") != crlf):
        raise RmsIntegrityError("줄바꿈 방식 혼합 — 바이트 보존을 보장할 수 없어 거부")
    if not crlf and "\r" in text:
        raise RmsIntegrityError("CR 단독 줄바꿈 — 지원하지 않아 거부")
    return "\r\n" if crlf else "\n"


def _has_anchor_or_alias(text: str) -> bool:
    for ev in yaml.parse(text, Loader=yaml.SafeLoader):
        if isinstance(ev, yaml.AliasEvent) or getattr(ev, "anchor", None) is not None:
            return True
    return False


def _top_level_keys(lines: list[str]) -> list[tuple[int, str]]:
    """열 0에서 시작하는 최상위 키 줄 → [(줄 번호, 키 텍스트)]. 열 0의 주석·빈 줄 외에 키로 해석할 수
    없는 줄(문서 구분자·지시자·flow·explicit key 등)이 있으면 거부."""
    out = []
    for i, line in enumerate(lines):
        s = line.rstrip("\r\n")
        if s.startswith("\t"):
            raise RmsIntegrityError(f"탭 들여쓰기(line {i + 1}) — 지원하지 않아 거부")
        if not s or s[0] == " " or s.startswith("#"):
            continue
        if s.startswith(("---", "...")):
            raise RmsIntegrityError(f"문서 구분자(line {i + 1}) — 지원하지 않아 거부")
        m = _TOP_KEY_RE.match(s)
        if not m:
            raise RmsIntegrityError(f"최상위 줄을 블록 키로 해석할 수 없음(line {i + 1}) — 거부")
        if m.group(1) is not None:
            if "\\" in m.group(1):
                raise RmsIntegrityError(f"이스케이프가 있는 따옴표 키(line {i + 1}) — 경계 확정 불가, 거부")
            key = m.group(1)
        elif m.group(2) is not None:
            key = m.group(2).replace("''", "'")
        else:
            key = m.group(3).strip()
        out.append((i, key))
    return out


def _replace_top_level_block(raw: bytes, slug: str, new_entry: dict) -> bytes:
    """raw(master 원문)에서 slug의 최상위 블록만 new_entry로 바꾼 바이트를 돌려준다. 원문과 결과를 모두
    엄격 파싱(중복 키 거부)하고, 비대상 원문 바이트·비대상 의미 데이터·키 순서·대상 값이 맞을 때만
    성공한다. 하나라도 어긋나면 RmsIntegrityError — 호출자는 아무것도 쓰지 않는다.
    한계: 값 비교는 파이썬 ==이라 NaN(.nan)은 자기 자신과 같지 않다. NaN이 대상·비대상 어디에 있든
    "값이 다름"으로 거부된다(안전한 쪽의 거부이며 별도 수치 정책은 두지 않는다)."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise RmsIntegrityError(f"master 인코딩 오류({e}) — 거부") from e
    nl = _yaml_newline(text)
    try:
        data = _strict_load(text)
        has_alias = _has_anchor_or_alias(text)
    except (yaml.YAMLError, RecursionError) as e:
        raise RmsIntegrityError(f"master 파싱 실패({type(e).__name__}: {e}) — 거부") from e
    if not isinstance(data, dict):
        raise RmsIntegrityError("master 최상위가 dict가 아님 — 거부")
    if has_alias:
        raise RmsIntegrityError("anchor/alias 사용 — 블록 독립성을 보장할 수 없어 거부")
    if slug not in data:
        raise RmsIntegrityError(f"master에 대상 slug '{slug}' 블록 없음 — 블록 교체 거부(신규 slug 추가는 별도 정책)")

    lines = text.splitlines(keepends=True)
    tops = _top_level_keys(lines)
    if [k for _, k in tops] != [str(k) for k in data]:
        raise RmsIntegrityError("텍스트의 최상위 키 줄과 파싱 결과가 다름 — 블록 경계 모호, 거부")
    hits = [j for j, (_, k) in enumerate(tops) if k == str(slug)]
    if len(hits) != 1:
        raise RmsIntegrityError(f"대상 slug 블록이 {len(hits)}개 — 거부")
    j = hits[0]
    start = tops[j][0]
    end = tops[j + 1][0] if j + 1 < len(tops) else len(lines)
    # 다음 키(또는 파일 끝) 바로 앞의 열 0 주석·빈 줄은 대상 블록에 넣지 않는다(원문 그대로 남김)
    while end > start + 1 and (lines[end - 1].strip() == "" or lines[end - 1].startswith("#")):
        end -= 1

    if _has_cycle(new_entry):
        raise RmsIntegrityError(f"대상 slug '{slug}' 값에 재귀 alias 구조 — 지원하지 않아 거부")
    # 직렬화·재파싱의 일반 예외(RecursionError·RepresenterError·TypeError 등)는 RMS 오류로 분류한다.
    # KeyboardInterrupt·SystemExit 같은 BaseException 계열은 잡지 않는다.
    try:
        block = yaml.dump({slug: new_entry}, Dumper=_NoAliasDumper, allow_unicode=True,
                          sort_keys=False, default_flow_style=False)
    except Exception as e:
        raise RmsIntegrityError(f"대상 블록 직렬화 실패({type(e).__name__}: {e}) — 거부") from e
    prefix, suffix = "".join(lines[:start]), "".join(lines[end:])
    new_raw = (prefix + block.replace("\n", nl) + suffix).encode("utf-8")

    try:
        new_data = _strict_load(new_raw.decode("utf-8"))
    except Exception as e:
        raise RmsIntegrityError(f"교체 결과 재파싱 실패({type(e).__name__}: {e}) — 거부") from e
    expected = dict(data)
    expected[slug] = new_entry
    if not isinstance(new_data, dict) or list(new_data) != list(data):
        raise RmsIntegrityError("교체 결과의 최상위 키·순서가 원본과 다름 — 거부")
    if any(new_data[k] != data[k] for k in data if k != slug):
        raise RmsIntegrityError("교체 결과에서 비대상 slug 데이터가 바뀜 — 거부")
    if new_data[slug] != new_entry or new_data != expected:
        raise RmsIntegrityError("교체 결과의 대상 slug 값이 기대값과 다름 — 거부")
    pb, sb = prefix.encode("utf-8"), suffix.encode("utf-8")
    if not (raw.startswith(pb) and raw.endswith(sb) and new_raw.startswith(pb) and new_raw.endswith(sb)):
        raise RmsIntegrityError("비대상 원문 바이트 보존 확인 실패 — 거부")
    return new_raw


@contextmanager
def _rms_write_lock():
    """RMS 쓰기 프로세스 간 잠금. 이미 있으면 RmsLockError(대기·자동 해제 없음).
    해제는 자기 토큰이 기록된 잠금 파일만 지운다. 해제 단계의 문제(토큰 확인 실패·불일치·삭제 실패)는
    예외로 올리지 않고 yield한 token의 "release_error"에 남긴다 — 이미 끝난 쓰기 결과를 가리지 않게
    하기 위해서다. 그 경우 잠금 파일은 지우지 않으며 운영자가 확인 후 직접 정리한다."""
    token = {"pid": os.getpid(), "uuid": uuid.uuid4().hex,
             "acquired_at": datetime.now().isoformat(timespec="seconds")}
    try:
        fd = os.open(str(_LOCK_PATH), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RmsLockError(
            f"RMS 쓰기 잠금이 이미 있습니다: {_LOCK_PATH} — 다른 RMS 작업이 진행 중이거나 이전 작업이 "
            "비정상 종료되었습니다. 자동 해제하지 않습니다. 실행 중인 RMS 프로세스가 없음을 확인한 뒤 "
            "운영자가 직접 삭제하세요.") from None
    try:
        try:
            os.write(fd, json.dumps(token).encode("utf-8"))
        finally:
            os.close(fd)
    except BaseException as err:
        try:
            os.unlink(str(_LOCK_PATH))   # 방금 O_EXCL로 만든 자기 잠금만 정리
        except OSError as cleanup_err:   # 원래 오류를 가리지 않고 진단만 덧붙인다(잠금은 남을 수 있음)
            err.add_note(f"RMS 잠금 파일 정리 실패 — 잠금이 남아 있을 수 있음(수동 확인): {_LOCK_PATH} "
                         f"({type(cleanup_err).__name__}: {cleanup_err})")
        raise
    try:
        yield token
    finally:
        try:
            owner = json.loads(_LOCK_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            owner = None
            token["release_error"] = (f"잠금 파일 확인 실패({type(e).__name__}: {e}) — "
                                      f"삭제하지 않음: {_LOCK_PATH}")
        if owner is not None:
            if isinstance(owner, dict) and owner.get("uuid") == token["uuid"]:
                try:
                    os.unlink(str(_LOCK_PATH))
                except OSError as e:
                    token["release_error"] = (f"잠금 파일 삭제 실패({type(e).__name__}: {e}) — "
                                              f"수동 확인 필요: {_LOCK_PATH}")
            else:
                token["release_error"] = f"잠금 토큰 불일치 — 다른 소유자의 잠금으로 보고 삭제하지 않음: {_LOCK_PATH}"


def _with_lock_diagnostics(result: dict, lock: Optional[dict]) -> dict:
    """잠금 해제 문제를 결과에 별도 키로 싣는다(status·쓰기 결과는 그대로)."""
    if lock and lock.get("release_error"):
        result = {**result, "lock_release_error": lock["release_error"]}
    return result


def _strip_rms_fields(entry: dict) -> dict:
    return {k: v for k, v in entry.items() if not str(k).startswith("rms_")}


def _missing_paths(base: dict, candidate: dict, prefix: str = "") -> list[str]:
    """부분 draft 승격 거부 판정: base(기존 master 엔트리)에 있던 구조가 candidate(draft)에서 사라진 경로.
    누락으로 보는 것 — 키 삭제(중첩 포함), dict가 다른 자료형으로 바뀜, list가 다른 자료형으로 바뀜,
    list 길이 감소. 허용 — 스칼라 값 변경, list 길이 증가, 새 키 추가.
    한계: list 요소는 길이·자료형만 보고 요소별 의미(순서·내용·요소 안의 dict 키)는 비교하지 않는다."""
    missing = []
    for k, v in base.items():
        path = f"{prefix}.{k}" if prefix else str(k)
        if k not in candidate:
            missing.append(path)
            continue
        c = candidate[k]
        if isinstance(v, dict):
            if isinstance(c, dict):
                missing.extend(_missing_paths(v, c, path))
            else:
                missing.append(f"{path}(dict→{type(c).__name__})")
        elif isinstance(v, list):
            if not isinstance(c, list):
                missing.append(f"{path}(list→{type(c).__name__})")
            elif len(c) < len(v):
                missing.append(f"{path}(list 길이 {len(v)}→{len(c)})")
    return missing


def _result(status: str, message: str, **extra) -> dict:
    return {"status": status, "message": message, **extra}


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _year() -> str:
    return datetime.now().strftime("%Y")


# ── G-3: 영향 계산기 분석 ────────────────────────────────────────────────────

# 법령 엔티티 → 영향 받는 계산기 slug 매핑
# 새 계산기가 추가되거나 요율 구조 변경 시 이 테이블도 갱신 필요
IMPACT_MAP: dict[str, list[str]] = {
    # 최저임금 — weekly-holiday-allowance(주휴수당 최저임금 경고) + unemployment-benefit(하한 = min_wage×8×0.8)
    "min_wage_hourly": ["weekly-holiday-allowance", "hourly-monthly-wage", "unemployment-benefit"],
    # 국민연금 요율/상하한 — four-insurances + 연말정산(4대보험 자동계산)
    "np_rate":   ["four-insurances", "연말정산_환급액_계산기"],
    "np_min":    ["four-insurances", "연말정산_환급액_계산기"],
    "np_max":    ["four-insurances", "연말정산_환급액_계산기"],
    # 건강보험 요율 — four-insurances + 연말정산
    "hi_rate":   ["four-insurances", "연말정산_환급액_계산기"],
    # 장기요양 요율 — four-insurances + 연말정산
    "ltc_rate":  ["four-insurances", "연말정산_환급액_계산기"],
    # 고용보험 요율 — four-insurances + 연말정산
    "ei_rate":   ["four-insurances", "연말정산_환급액_계산기"],
    # 구직급여 상한
    "daily_max": ["unemployment-benefit"],
    # 소득세 구간
    "income_tax_brackets": ["연말정산_환급액_계산기"],
    # 근로소득공제 구간
    "labor_deduction_table": ["연말정산_환급액_계산기"],
    # 세액공제 한도
    "tax_credit_limits": ["연말정산_환급액_계산기"],
    # 인적공제 1인당 금액
    "per_person": ["연말정산_환급액_계산기"],
    # 육아휴직 급여 상/하한
    "parental_leave_benefit": ["육아휴직_급여_계산기"],
    # 소득세법 제127조 원천징수세율(3.3%) — 세율 변경 시 freelancer-tax-3p3 영향
    "income_tax_act_127": ["freelancer-tax-3p3"],
}


def find_impacted(field_key: str) -> list[str]:
    """법령 필드명 → 영향받는 계산기 slug 목록."""
    return IMPACT_MAP.get(str(field_key), [])


def impact_report(field_keys: list[str]) -> str:
    """여러 필드에 대한 영향 리포트 문자열 반환."""
    seen: dict[str, set] = {}
    for fk in field_keys:
        for slug in find_impacted(fk):
            seen.setdefault(slug, set()).add(fk)
    if not seen:
        return "영향받는 계산기 없음"
    lines = []
    for slug, fields in sorted(seen.items()):
        lines.append(f"  - {slug} (필드: {', '.join(sorted(fields))})")
    return "\n".join(lines)


# ── G-5: 자동 회귀 테스트 ────────────────────────────────────────────────────

def run_regression() -> tuple[bool, str]:
    """pytest tests/ 실행 → (passed: bool, summary: str)."""
    python = sys.executable
    r = subprocess.run(
        [python, "-m", "pytest", "tests/", "-q", "--tb=short"],
        cwd=str(_BASE),
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = (r.stdout + r.stderr).strip()
    passed = r.returncode == 0
    last_lines = "\n".join(output.splitlines()[-5:])
    return passed, last_lines


# ── G-7: Changelog/Audit 기록 ────────────────────────────────────────────────

def _audit_append(slug: str, action: str, detail: str,
                   source: str = "", impacted: list[str] | None = None,
                   detail_limit: Optional[int] = 120) -> None:
    """LEGAL_BASIS_AUDIT.md 에 한 줄 추가. detail_limit=None이면 상세를 자르지 않는다(백업 경로·해시)."""
    _AUDIT.parent.mkdir(parents=True, exist_ok=True)
    if not _AUDIT.exists():
        _AUDIT.write_text(
            "# LEGAL_BASIS_AUDIT.md — 법령 변경 이력 (RMS G-7)\n\n"
            "| 날짜 | slug | 액션 | 출처 | 영향 계산기 | 상세 |\n"
            "|------|------|------|------|------------|------|\n",
            encoding="utf-8",
        )
    imp_str = ", ".join(impacted) if impacted else "-"
    row = (f"| {_now()} | {slug} | {action} | {source or '-'} "
           f"| {imp_str} | {detail if detail_limit is None else detail[:detail_limit]} |\n")
    with _AUDIT.open("a", encoding="utf-8") as f:
        f.write(row)


def _archive_snapshot() -> None:
    """현재 master.yaml을 archive/{year}.yaml 에 덮어쓰기(연간 최신 스냅샷)."""
    _ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    arch = _ARCHIVE_DIR / f"{_year()}.yaml"
    content = _MASTER.read_text(encoding="utf-8")
    header = (f"# legal_basis.archive/{_year()}.yaml -- {_year()}년 법령 요율 스냅샷\n"
              f"# 갱신일: {_now()}  출처: legal_basis.master.yaml\n#\n")
    # 기존 헤더 제거 후 새 헤더 붙이기
    lines = content.split("\n")
    body_start = next((i for i, l in enumerate(lines) if not l.startswith("#") and l.strip()), 0)
    body = "\n".join(lines[body_start:])
    _atomic_write_bytes(arch, (header + body).replace("\n", os.linesep).encode("utf-8"))


def _backup_master(raw: bytes) -> tuple[Path, str]:
    """승격 직전 master 원본 바이트를 새 파일로 백업하고 다시 읽어 해시를 확인한다 → (경로, sha256).
    기존 백업은 덮어쓰거나 지우지 않는다."""
    _BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S%f")
    path = _BACKUP_DIR / f"legal_basis.master.{stamp}.yaml"
    if path.exists():
        raise RmsIntegrityError(f"백업 파일 이름 충돌: {path.name}")
    _atomic_write_bytes(path, raw)
    digest = _sha256(raw)
    if _sha256(path.read_bytes()) != digest:
        raise RmsIntegrityError(f"백업 해시 불일치: {path.name}")
    return path, digest


def _rel(path: Path) -> str:
    """저장소 기준 상대 경로(표시용). resolve 실패(OSError·심볼릭 링크 순환 RuntimeError)나 저장소 밖
    경로면 원래 경로 문자열 — 표시용 변환 실패가 승격 흐름을 깨지 않게 한다."""
    try:
        return Path(path).resolve().relative_to(_BASE).as_posix()
    except (ValueError, OSError, RuntimeError):
        return str(path)


# ── G-4: 워크플로 핵심 — PROMOTE ─────────────────────────────────────────────

def _promote_precheck(slug: str) -> dict:
    """승격 전제조건을 fail-closed로 읽고 검증한다. 거부 사유는 ("REJECTED", msg)로, 파일 손상은
    RmsIntegrityError로 올린다. 반환 dict의 해시는 잠금 안 재확인(CAS)에 쓴다."""
    draft, draft_raw = _read_yaml_for_write(_DRAFT)
    master, master_raw = _read_yaml_for_write(_MASTER)
    if slug not in draft:
        return {"reject": f"draft.yaml에 '{slug}' 없음"}
    entry = draft[slug]
    if not isinstance(entry, dict):
        raise RmsIntegrityError(f"draft.yaml의 '{slug}' 항목이 dict가 아님({type(entry).__name__})")
    # 재귀 alias는 이후 비교(_missing_paths·==)·직렬화에서 RecursionError가 되므로 먼저 거부한다
    if _has_cycle(entry):
        raise RmsIntegrityError(f"draft.yaml의 '{slug}' 항목에 재귀 alias 구조 — 지원하지 않아 거부")
    if _has_cycle(master.get(slug)):
        raise RmsIntegrityError(f"master.yaml의 '{slug}' 항목에 재귀 alias 구조 — 지원하지 않아 거부")
    rms_status = entry.get("rms_status", "DRAFT")
    if rms_status == "PROMOTED":
        return {"reject": f"'{slug}'은 이미 PROMOTED — 반복 승격 거부(새 변경은 create_draft로 다시 시작)"}
    if rms_status not in ("APPROVED", "UNDER_REVIEW"):
        return {"reject": (f"'{slug}' 의 rms_status={rms_status}. "
                           "APPROVED 또는 UNDER_REVIEW 상태만 승격 가능")}
    clean_entry = _strip_rms_fields(entry)
    if not clean_entry:
        return {"reject": f"'{slug}' draft에 승격할 필드가 없음"}
    old_entry = master.get(slug)
    if old_entry is not None:
        if not isinstance(old_entry, dict):
            raise RmsIntegrityError(f"master.yaml의 '{slug}' 항목이 dict가 아님({type(old_entry).__name__})")
        missing = _missing_paths(_strip_rms_fields(old_entry), clean_entry)
        if missing:
            shown = ", ".join(missing[:10]) + (f" 외 {len(missing) - 10}개" if len(missing) > 10 else "")
            return {"reject": (f"'{slug}' draft가 master 항목보다 필드가 적음(부분 draft) — 승격 거부. "
                               f"누락 {len(missing)}개: {shown}")}
        if old_entry == clean_entry:
            return {"reject": f"'{slug}' draft 내용이 master와 이미 같음 — 반복 승격 거부"}
        # U-2c: content_ssot 변경 시 version bump 필수 (값을 지어내지 않음; 변경 없으면 통과)
        old_cs = _strip_rms_fields(old_entry).get("content_ssot") if isinstance(old_entry, dict) else None
        new_cs = clean_entry.get("content_ssot") if isinstance(clean_entry, dict) else None
        if isinstance(new_cs, dict):
            def _cs_without_version(d):
                return {k: v for k, v in d.items() if k != "version"}
            content_changed = (not isinstance(old_cs, dict)) or (_cs_without_version(old_cs) != _cs_without_version(new_cs))
            if content_changed:
                old_ver = old_cs.get("version") if isinstance(old_cs, dict) else None
                new_ver = new_cs.get("version")
                if not (isinstance(new_ver, str) and new_ver.strip() and new_ver != old_ver):
                    return {"reject": (f"'{slug}' content_ssot 변경이 감지되었으나 version bump가 없음 — "
                                       "U-2c 거부 (content_ssot.version을 증가시켜 다시 시도)")}
    # 방식 ③: 대상 slug 블록만 교체한 master 바이트(검증 실패면 RmsIntegrityError → 쓰기 전 ERROR)
    new_master_raw = _replace_top_level_block(master_raw, slug, clean_entry)
    return {"draft": draft, "master": master, "draft_hash": _sha256(draft_raw),
            "master_hash": _sha256(master_raw), "master_raw": master_raw,
            "new_master_raw": new_master_raw,
            "entry": entry, "clean_entry": clean_entry, "rms_status": rms_status}


def promote(slug: str, source: str = "", skip_regression: bool = False) -> dict:
    """draft.yaml 의 slug 항목을 master.yaml 로 승격.

    단계:
      1. draft/master를 fail-closed로 읽고 전제조건 검증(부분 draft·반복 승격 거부)
      2. (skip_regression=False) 회귀 테스트 실행(잠금 밖) → 실패 시 REJECTED
      3. 잠금 획득 → draft/master 해시(CAS)·전제조건 재확인
      4. master 원본 백업 + AUDIT에 백업 경로·해시 기록
      5. master.yaml 의 해당 slug 블록만 교체(원자적 교체, rms_* 제외, 비대상 원문 바이트·메타데이터 보존)
      6. draft 상태 PROMOTED 전이 → Audit 기록 → Archive 스냅샷 갱신
      7. Telegram 알림(선택)

    반환: {"status": "PROMOTED"|"REJECTED"|"ERROR"|"PARTIAL"|"LOCKED", "message": str, ...}
      ERROR   — 운영 master를 바꾸기 전에 멈춤(stage, completed 포함)
      PARTIAL — master는 교체됐지만 후속 단계(draft/audit/archive) 실패 — 성공 아님, 수동 확인 필요
      LOCKED  — 다른 RMS 쓰기 잠금이 있음(아무것도 쓰지 않음)
    추가 진단 키: audit_error(회귀 실패 AUDIT 기록 실패), lock_release_error(잠금 해제 문제 — status는 그대로),
      regression_error(회귀 테스트 실행 자체가 시간 초과·실행 불가로 끝남 — 회귀 통과가 아니므로 REJECTED)
    """
    if slug in _META_KEYS:
        return _result("REJECTED", f"'{slug}'은 메타데이터 키 — slug로 승격할 수 없음")
    try:
        pre = _promote_precheck(slug)
    except RmsIntegrityError as e:
        return _result("ERROR", str(e), stage="precheck", completed=[])
    if "reject" in pre:
        return _result("REJECTED", pre["reject"])

    # G-5: 회귀 테스트(잠금 밖 — 최대 120초 동안 다른 RMS 작업을 막지 않는다)
    if not skip_regression:
        regression_error = None
        try:
            passed, summary = run_regression()
        except (subprocess.TimeoutExpired, OSError) as e:   # 시간 초과·실행 파일 없음 등 = 회귀 미통과
            regression_error = f"회귀 테스트 실행 오류({type(e).__name__}: {e})"
            passed, summary = False, regression_error
        if not passed:
            result = {"status": "REJECTED", "message": f"회귀 테스트 실패:\n{summary}"}
            if regression_error:
                result["regression_error"] = regression_error
            try:
                _audit_append(slug, "REJECTED", f"회귀 실패: {summary}", source)
            except Exception as e:      # 기록 실패도 REJECTED는 그대로 — 감추지 않고 별도 키로 보고
                result["audit_error"] = f"REJECTED AUDIT 기록 실패({type(e).__name__}: {e})"
            _notify_rms("REJECTED", slug, f"회귀 테스트 실패\n{summary}")
            return result

    lock = None
    try:
        with _rms_write_lock() as lock:
            result = _promote_under_lock(slug, pre, source)
    except RmsLockError as e:
        return _result("LOCKED", str(e))
    return _with_lock_diagnostics(result, lock)


def _promote_under_lock(slug: str, pre: dict, source: str) -> dict:
    try:
        cur = _promote_precheck(slug)
    except RmsIntegrityError as e:
        return _result("ERROR", str(e), stage="recheck", completed=[])
    if "reject" in cur:
        return _result("REJECTED", cur["reject"])
    if (cur["draft_hash"], cur["master_hash"]) != (pre["draft_hash"], pre["master_hash"]):
        return _result("REJECTED", "회귀 테스트 중 draft/master가 바뀜(CAS 불일치) — 승격 거부, "
                                   "변경 내용을 확인한 뒤 다시 실행")
    return _promote_locked(slug, cur, source)


def _promote_locked(slug: str, cur: dict, source: str) -> dict:
    completed: list[str] = []

    def _fail(status: str, stage: str, err: BaseException, **extra) -> dict:
        prefix = ("운영 master 변경 전 실패 — master 원본 유지" if status == "ERROR"
                  else "master는 교체됐지만 후속 단계 실패 — 성공 아님, 수동 확인 필요")
        return _result(status, f"{prefix}: {stage} 단계 {_err_text(err)}",
                       stage=stage, completed=list(completed), **extra)

    # 4. 백업 + AUDIT(백업 경로·해시) — 둘 다 성공해야 master를 바꾼다
    try:
        backup_path, backup_hash = _backup_master(cur["master_raw"])
        completed.append("backup")
        backup = {"path": _rel(backup_path), "sha256": backup_hash}
    except Exception as e:      # 백업 파일이 이미 만들어졌으면 completed에 "backup"이 남는다(삭제하지 않음)
        return _fail("ERROR", "backup", e)
    try:
        _audit_append(slug, "BACKUP", f"master 승격 전 백업 {backup['path']} sha256={backup_hash}",
                      source, detail_limit=None)
        completed.append("audit_backup")
    except Exception as e:
        return _fail("ERROR", "audit_backup", e, backup=backup)

    # 5. master 교체(원자적) — 대상 slug 블록만 바뀐 바이트(precheck에서 검증 완료), 나머지는 원문 그대로
    try:
        _atomic_write_bytes(_MASTER, cur["new_master_raw"])
        completed.append("master")
    except Exception as e:
        return _fail("ERROR", "master", e, backup=backup)

    # 6. draft 상태 전이 → Audit → Archive
    draft = dict(cur["draft"])
    entry = dict(cur["entry"])
    entry["rms_status"] = "PROMOTED"
    entry["rms_promoted_at"] = _now()
    draft[slug] = entry
    try:
        _write_yaml(_DRAFT, draft, _DRAFT_HEADER)
        completed.append("draft")
    except Exception as e:
        return _fail("PARTIAL", "draft", e, backup=backup)

    impacted = find_impacted(slug)
    try:
        _audit_append(slug, "PROMOTED", f"rms_status={cur['rms_status']}→PROMOTED", source, impacted)
        completed.append("audit")
    except Exception as e:
        return _fail("PARTIAL", "audit", e, backup=backup)
    try:
        _archive_snapshot()
        completed.append("archive")
    except Exception as e:
        return _fail("PARTIAL", "archive", e, backup=backup)

    # G-6: Telegram 알림(보조 수단 — 실패 무시)
    _notify_rms("PROMOTED", slug, f"출처: {source or '-'}\n영향 계산기: {', '.join(impacted) or '없음'}")

    return _result("PROMOTED", f"'{slug}' → master.yaml 승격 완료", completed=completed, backup=backup)


# ── G-2: 법령 변경 감지 — 수동 체크 후 DRAFT 생성 ──────────────────────────

def create_draft(slug: str, changes: dict, source: str = "") -> dict:
    """법령 변경 감지 시 draft.yaml 에 DRAFT 상태 항목 생성.

    changes: 변경할 필드 dict (예: {"benefit_amounts.daily_max": 70000})
    draft는 없어도 되지만(신규), 있는데 손상됐으면 기존 항목을 지우지 않도록 쓰기를 거부한다.
    """
    if slug in _META_KEYS:
        return _result("ERROR", f"'{slug}'은 메타데이터 키 — draft를 만들 수 없음")
    if not isinstance(changes, dict) or not changes:
        return _result("ERROR", "changes는 비어 있지 않은 dict여야 함")
    lock = None
    try:
        with _rms_write_lock() as lock:
            result = _create_draft_under_lock(slug, changes, source)
    except RmsLockError as e:
        return _result("LOCKED", str(e))
    if result["status"] == "DRAFT":
        _notify_rms("DRAFT", slug, f"감지된 변경: {list(changes.keys())}\n출처: {source or '-'}")
    return _with_lock_diagnostics(result, lock)


def _create_draft_under_lock(slug: str, changes: dict, source: str) -> dict:
    try:
        draft, _ = _read_yaml_for_write(_DRAFT, allow_missing=True)
        master, _ = _read_yaml_for_write(_MASTER)
    except RmsIntegrityError as e:
        return _result("ERROR", str(e), stage="precheck", completed=[])

    master_entry = master.get(slug)
    if not isinstance(master_entry, dict) or not master_entry:
        return {"status": "ERROR", "message": f"master.yaml에 '{slug}' 없음 — 신규 계산기는 별도 절차 필요"}
    base_entry = _strip_rms_fields(copy.deepcopy(master_entry))

    # 필드 업데이트 (dot-notation 지원)
    try:
        for field, value in changes.items():
            parts = str(field).split(".")
            target = base_entry
            for p in parts[:-1]:
                target = target.setdefault(p, {})
            target[parts[-1]] = value
    except (TypeError, AttributeError) as e:
        return _result("ERROR", f"changes 경로가 기존 값 형식과 맞지 않음({e}) — 쓰기 없음")

    base_entry["rms_status"] = "DRAFT"
    base_entry["rms_detected"] = _now()
    base_entry["rms_source"] = source or ""
    base_entry["rms_changes"] = changes

    draft[slug] = base_entry
    try:
        _write_yaml(_DRAFT, draft, _DRAFT_HEADER)
    except Exception as e:
        return _result("ERROR", f"draft 쓰기 실패({_err_text(e)}) — draft 원본 유지",
                       stage="draft", completed=[])

    impacted = find_impacted(slug)
    try:
        _audit_append(slug, "DRAFT 생성", f"변경 감지: {list(changes.keys())}", source, impacted)
    except Exception as e:
        return _result("PARTIAL", f"draft는 기록됐지만 AUDIT 실패({_err_text(e)}) — 수동 확인 필요",
                       stage="audit", completed=["draft"])
    return {"status": "DRAFT", "message": f"'{slug}' DRAFT 생성 완료. rms_promote.py로 승격하세요."}


def approve_draft(slug: str, approver: str = "운영자") -> dict:
    """draft.yaml 의 slug 항목을 UNDER_REVIEW → APPROVED 전환."""
    lock = None
    try:
        with _rms_write_lock() as lock:
            result = _approve_draft_under_lock(slug, approver)
    except RmsLockError as e:
        return _result("LOCKED", str(e))
    return _with_lock_diagnostics(result, lock)


def _approve_draft_under_lock(slug: str, approver: str) -> dict:
    try:
        draft, _ = _read_yaml_for_write(_DRAFT)
    except RmsIntegrityError as e:
        return _result("ERROR", str(e), stage="precheck", completed=[])
    if slug in _META_KEYS or slug not in draft:
        return {"status": "ERROR", "message": f"draft.yaml에 '{slug}' 없음"}
    entry = draft[slug]
    if not isinstance(entry, dict):
        return _result("ERROR", f"draft.yaml의 '{slug}' 항목이 dict가 아님 — 쓰기 없음")
    current = entry.get("rms_status", "DRAFT")
    if current not in ("DRAFT", "UNDER_REVIEW"):
        return {"status": "ERROR", "message": f"현재 상태 {current} — DRAFT/UNDER_REVIEW만 APPROVED 가능"}
    entry = dict(entry)
    entry["rms_status"] = "APPROVED"
    entry["rms_approved_by"] = approver
    entry["rms_approved_at"] = _now()
    draft[slug] = entry
    try:
        _write_yaml(_DRAFT, draft)
    except Exception as e:
        return _result("ERROR", f"draft 쓰기 실패({_err_text(e)}) — draft 원본 유지",
                       stage="draft", completed=[])
    try:
        _audit_append(slug, "APPROVED", f"승인자: {approver}", impacted=find_impacted(slug))
    except Exception as e:
        return _result("PARTIAL", f"draft는 APPROVED로 기록됐지만 AUDIT 실패({_err_text(e)}) "
                                  "— 수동 확인 필요", stage="audit", completed=["draft"])
    return {"status": "APPROVED", "message": f"'{slug}' APPROVED. promote 명령으로 master 승격 가능"}


# ── G-6: Telegram 알림 ───────────────────────────────────────────────────────

def _notify_rms(event: str, slug: str, detail: str = "") -> None:
    """RMS 이벤트 Telegram 알림. 실패해도 무시(알림은 보조 수단)."""
    try:
        from .telegram_notifier import notify as _tg_notify
        msg = f"[RMS {event}] {slug}\n{detail}"
        _tg_notify(msg)
    except Exception:
        pass
