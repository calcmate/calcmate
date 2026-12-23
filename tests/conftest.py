"""tests/conftest.py — pytest 설정 및 캐시 정리"""
import logging
import os
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# R42: 운영 무결성 검증 모드.
#   internal(기본) — 세션 fingerprint(B1: 운영 DB·config·secrets는 stat 메타데이터, budget.json은
#                    SHA-256, fingerprint 오류는 fail-closed)와 테스트별 운영 파일 해시 비교(SHA-256).
#   external       — 테스트 프로세스는 운영 파일 내용을 읽지 않는다. 운영자가 직접 실행하는
#                    scripts/test_integrity_snapshot.py의 pre/post/verify 결과가 무결성 판정을
#                    맡는다(docs/testing/external_integrity_runbook.md). 필수 조건이 하나라도
#                    빠지면 세션 시작을 거부한다(fail-closed). 그 외 값은 오류로 세션을 거부한다.
# R47(G-A): 모드 값은 프로젝트 모듈 import·운영 config 읽기보다 먼저, 정확히 "internal" 또는
# "external"인지 확인한다. 변수 미설정만 기존 기본값(internal)이고, 빈 값·공백·대소문자 차이·
# 오타·알 수 없는 값은 보정하거나 다른 모드로 대체하지 않고 conftest 로드 단계에서 거부한다
# (pytest는 conftest 로드 오류로 테스트 수집 전에 종료한다).
_RAW_INTEGRITY_MODE = os.environ.get("CALCMATE_TEST_INTEGRITY_MODE")
if _RAW_INTEGRITY_MODE is None:
    INTEGRITY_MODE = "internal"
elif _RAW_INTEGRITY_MODE in ("internal", "external"):
    INTEGRITY_MODE = _RAW_INTEGRITY_MODE
else:
    raise pytest.UsageError(
        f"CALCMATE: CALCMATE_TEST_INTEGRITY_MODE={_RAW_INTEGRITY_MODE!r}는 허용되지 않음 — "
        f"정확히 'internal' 또는 'external'만 허용(미설정 시 internal). 운영 파일을 읽기 전에 중단합니다.")
_EXTERNAL = INTEGRITY_MODE == "external"

# D3 P0-2(G-1): CALCMATE_TEST_DB_POLICY는 보호용 표시다 — 외부에 설정돼 있으면(값 무관) 프로젝트 모듈
# import·test mode 활성화보다 먼저, conftest 로드 단계에서 테스트 실행을 거부한다. test mode는 이
# 환경변수로 켜지지 않으며 아래 pytest_configure의 in-process 호출(policy.enable_test_mode)로만 켜진다
# (enable_test_mode도 같은 환경변수가 있으면 스스로 거부한다 — 이중 방어).
if "CALCMATE_TEST_DB_POLICY" in os.environ:
    raise pytest.UsageError(
        "CALCMATE: CALCMATE_TEST_DB_POLICY 환경변수가 설정되어 있어 테스트 실행을 거부합니다 "
        "(test mode는 환경변수로 활성화하지 않습니다). 변수를 제거한 뒤 다시 실행하세요.")

# 테스트 로그가 운영 로그(data/logs/pipeline.log)에 섞이지 않도록, 테스트 프로세스에서만
# modules.logger.get_logger()가 붙이는 운영 FileHandler를 떼어낸다(콘솔/caplog 출력은
# pytest가 그대로 캡처). 다른 모듈이 get_logger를 import하기 전에 적용되어야 하므로
# conftest import 시점에 설치하고, pytest_unconfigure에서 원래 함수로 되돌린다.
import modules.logger as _modules_logger

_PROD_LOG_FILE = (_modules_logger.BASE / "logs" / "pipeline.log").resolve()
_original_get_logger = _modules_logger.get_logger


def _detach_prod_log_handlers(logger):
    for handler in list(logger.handlers):
        if (isinstance(handler, logging.FileHandler)
                and Path(handler.baseFilename).resolve() == _PROD_LOG_FILE):
            logger.removeHandler(handler)
            handler.close()


def _test_isolated_get_logger(name: str = "pipeline"):
    if _EXTERNAL:
        # R42: 원본 get_logger()는 FileHandler 생성 시 운영 pipeline.log를 추가 쓰기 모드로 연다.
        # external 모드에서는 그 경로의 FileHandler만 NullHandler로 대체해 운영 로그를 열지 않는다.
        real_file_handler = logging.FileHandler

        def _no_prod_log_file_handler(filename, *args, **kwargs):
            if Path(filename).resolve() == _PROD_LOG_FILE:
                return logging.NullHandler()
            return real_file_handler(filename, *args, **kwargs)

        logging.FileHandler = _no_prod_log_file_handler
        try:
            logger = _original_get_logger(name)
        finally:
            logging.FileHandler = real_file_handler
    else:
        logger = _original_get_logger(name)
    _detach_prod_log_handlers(logger)
    return logger


for _existing in list(logging.Logger.manager.loggerDict.values()):
    if isinstance(_existing, logging.Logger):
        _detach_prod_log_handlers(_existing)
_modules_logger.get_logger = _test_isolated_get_logger


def _clear_law_ssot():
    """law_ssot 캐시 초기화."""
    try:
        from modules.law_ssot import clear_ssot_cache
        clear_ssot_cache()
    except Exception:
        pass


# conftest import 시점 (테스트 수집 이전)
_clear_law_ssot()


def pytest_runtest_setup(item):
    """각 테스트 실행 전 law_ssot 캐시 초기화 (collection 이후, 테스트 실행 직전)."""
    _clear_law_ssot()


def _utc_now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def pytest_sessionstart(session):
    """테스트 세션 시작 시 추가 캐시 초기화 + 운영 상태 fingerprint 기록."""
    _clear_law_ssot()
    if INTEGRITY_MODE not in ("internal", "external"):
        pytest.exit(f"CALCMATE: 알 수 없는 CALCMATE_TEST_INTEGRITY_MODE={INTEGRITY_MODE!r} "
                    f"(internal|external만 허용)", returncode=3)
    if _EXTERNAL and _EXTERNAL_PRE_ERRORS:
        pytest.exit("CALCMATE external 모드 시작 거부 — 사전 무결성 스냅샷(pre) 검증 실패:\n- "
                    + "\n- ".join(_EXTERNAL_PRE_ERRORS), returncode=3)
    _assert_test_root_isolation()
    if _EXTERNAL:
        # R42: 운영 파일 내용을 읽는 세션 fingerprint를 계산하지 않는다. 무결성 판정은
        # 운영자가 실행하는 post/verify가 맡고, 여기서는 연결에 필요한 시각만 기록한다.
        session.config._calcmate_external = {"run_id": _EXTERNAL_RUN_ID,
                                             "session_start": _utc_now_iso()}
        return
    session.config._calcmate_prod_fingerprint = _production_fingerprint()


def _assert_test_root_isolation():
    """CALCMATE-TEST-ISOLATION-FIX-01: 운영 config를 거친 _root가 이 테스트 프로젝트 root인지
    세션 시작 시 확인한다. 아니면(복사본/worktree에서 실제 저장소를 가리키는 상태) 즉시 중단."""
    if _config_loader.merge_secrets is not _test_root_merge_secrets:
        pytest.exit("CALCMATE: _root 격리(merge_secrets wrapper)가 설치되지 않았습니다.", returncode=3)
    if _CONFIGURED_ROOT is None:
        return
    # R34: merge_secrets()를 호출하면 운영 secrets.yaml을 로드하므로, wrapper 설치 여부(위)와
    # wrapper가 쓰는 _root 재작성 규칙(_rewrite_root)을 분리해 검사한다 — secrets 미접촉.
    effective = _resolve(_rewrite_root({"_root": str(_CONFIGURED_ROOT)},
                                       _PROD_CONFIG_FILE).get("_root"))
    if effective != _REPO_ROOT:
        pytest.exit(f"CALCMATE: 테스트 cfg의 _root가 테스트 프로젝트 root가 아닙니다 "
                    f"({effective} != {_REPO_ROOT}) — 실제 저장소 접근 위험으로 중단합니다.", returncode=3)


def pytest_sessionfinish(session, exitstatus):
    """세션 종료 시 운영 상태 fingerprint를 다시 계산해, 달라졌으면 세션을 실패로
    만든다(누수를 숨기지 않고 즉시 드러낸다). 테스트와 동시에 돌고 있는 운영
    프로세스(FastAPI worker, 블로그배포 등)가 같은 파일을 바꿨을 수도 있으므로
    변경 항목을 그대로 출력한다."""
    external = getattr(session.config, "_calcmate_external", None)
    if external is not None:
        external["session_end"] = _utc_now_iso()
        external["exitstatus"] = int(exitstatus)
        return
    before = getattr(session.config, "_calcmate_prod_fingerprint", None)
    if before is None:
        return
    after = _production_fingerprint()
    # B1-Q2(fail-closed): 시작 또는 종료 fingerprint에 "error:" 표식이 있으면 값이 같아도
    # 변경 항목과 같이 세션을 실패로 만든다(종료 코드 경로는 기존 TESTS_FAILED 그대로).
    changed = sorted(k for k in set(before) | set(after)
                     if before.get(k) != after.get(k)
                     or _is_fingerprint_error(before.get(k)) or _is_fingerprint_error(after.get(k)))
    if changed:
        session.config._calcmate_prod_changed = [_describe_fingerprint_change(k, before, after)
                                                 for k in changed]
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter):
    changed = getattr(terminalreporter.config, "_calcmate_prod_changed", None)
    if changed:
        terminalreporter.section("CALCMATE PRODUCTION STATE CHANGED", sep="!", red=True, bold=True)
        for key in changed:
            terminalreporter.write_line(f"changed: {key}")
    external = getattr(terminalreporter.config, "_calcmate_external", None)
    if external is not None:
        # R42: verify 단계에 넘길 연결 정보. 이 출력만으로는 PASS가 아니다 — 운영자가 실행한
        # post/verify가 NO_CHANGE여야 무결성이 성립한다(runbook 참조).
        terminalreporter.section("CALCMATE EXTERNAL INTEGRITY (verdict deferred)", sep="=", bold=True)
        terminalreporter.write_line(f"run_id: {external.get('run_id')}")
        terminalreporter.write_line(f"session_start: {external.get('session_start')}")
        terminalreporter.write_line(f"session_end: {external.get('session_end')}")
        terminalreporter.write_line(f"pytest_exitstatus: {external.get('exitstatus')}")
        for path in sorted(set(DEFERRED_INTEGRITY_CHECKS)):
            terminalreporter.write_line(f"deferred_check: {path}")
        terminalreporter.write_line("integrity: NOT VERIFIED until operator post+verify returns NO_CHANGE")


# ══════════════════════════════════════════════════════════════════════════
# 운영 환경 격리 (CALCMATE-TELEGRAM-ISOLATION-FIX-01)
# ══════════════════════════════════════════════════════════════════════════
# 개발 PC에는 CALCMATE_DASHBOARD_LOCAL_MODE가 Windows 사용자 환경변수로 상시
# 설정되어 있어, 401/403을 기대하는 테스트가 인증을 건너뛰고 실제 서비스(운영
# SQLite/Google Sheets/WP/Telegram/AI)까지 도달할 수 있었다(2026-10-03 sites row
# 누수 사고). 아래 autouse fixture가 모든 테스트에서 운영 접근을 막는다. 막힌
# 접근은 조용히 우회시키지 않고 ProductionAccessBlocked로 실패시킨다.
import builtins
import hashlib
import io
import ipaddress
import os
import socket
import sqlite3
from urllib.parse import unquote, urlparse

_DATA_DIR = (_REPO_ROOT / "data").resolve()
# 운영 config 디렉터리 전체(config.yaml/secrets.yaml 및 그 .tmp 원자적 쓰기 파일 포함)를
# 쓰기 금지 대상으로 본다 — tmp_path 기반 테스트 config는 이 디렉터리 밖이다.
_PROD_CONFIG_DIR = (_REPO_ROOT / "config").resolve()
_FINGERPRINT_FILES = (
    "data/blog_auto.db", "data/cache/dashboard_cache.db", "data/workspace/calculators.db",
    "data/calcmate.db", "data/calculators.db", "config/config.yaml", "config/secrets.yaml",
    "data/logs/budget.json",          # CALCMATE-TEST-ISOLATION-FIX-01
)
_FINGERPRINT_DIRS = ("data/workspace/_site", "docs/registry",
                     "data/outputs")  # CALCMATE-TEST-ISOLATION-FIX-01
_LOOPBACK_NAMES = frozenset({"localhost", "localhost.localdomain", "ip6-localhost"})
_SQLITE_SUFFIXES = (".db", ".sqlite", ".sqlite3")

_real_sqlite_connect = sqlite3.connect
_real_socket_connect = socket.socket.connect
_real_socket_connect_ex = socket.socket.connect_ex
_real_create_connection = socket.create_connection
_real_getaddrinfo = socket.getaddrinfo
_real_open = builtins.open
_real_io_open = io.open
_real_os_replace = os.replace
_real_os_rename = os.rename

# 현재 테스트에서 차단된 운영 접근 기록. 앱 코드가 예외를 삼켜도(예: DualAdapter의
# SQLite fallback) teardown에서 테스트를 실패시켜 누수 시도를 드러낸다.
BLOCKED_ATTEMPTS: list = []


class ProductionAccessBlocked(RuntimeError):
    """테스트가 운영 리소스(운영 DB/Sheets/외부 네트워크/운영 config)에 접근하려 함."""

    def __init__(self, message: str):
        super().__init__(message)
        BLOCKED_ATTEMPTS.append(message)


def _file_digest(path: Path) -> str:
    """비운영 파일(B1-Q1: data/logs/budget.json) — 기존 SHA-256. 오류는 표식으로 남긴다(B1-Q2)."""
    try:
        if not path.exists():
            return "absent"
        h = hashlib.sha256()
        with _real_open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    except FileNotFoundError:
        return "absent"
    except OSError as e:
        return f"error:{type(e).__name__}"


# CALCMATE-TEST-ISOLATION-B1: 운영 DB·config·secrets는 내용을 열거나 읽지 않고 os.stat
# 메타데이터(st_size, st_mtime_ns, 파일 유형)만 비교한다. SHA-256을 유지하는 파일은 아래
# 목록뿐이며, _FINGERPRINT_FILES의 나머지(및 앞으로 추가되는 항목)는 기본적으로 stat 대상이다.
# 경로 해석(_REPO_ROOT / rel)과 링크·별칭 처리(E1-Q1 미결)는 기존 그대로다.
_FINGERPRINT_SHA256_FILES = frozenset({"data/logs/budget.json"})   # B1-Q1=A
_FINGERPRINT_ERROR_PREFIX = "error:"
_FINGERPRINT_CHANGE_CAUSE = "외부 프로세스 의심/미확정"            # B1-Q3=A (단정하지 않는다)


def _file_meta(path: Path) -> str:
    try:
        st = os.stat(path)
    except FileNotFoundError:
        return "absent"
    except OSError as e:
        return f"{_FINGERPRINT_ERROR_PREFIX}{type(e).__name__}"
    import stat as _stat
    return f"meta:{st.st_size}|{st.st_mtime_ns}|{_stat.S_IFMT(st.st_mode):o}"


def _dir_digest(path: Path) -> str:
    if not path.exists():
        return "absent"
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file():
            st = p.stat()
            h.update(f"{p.relative_to(path)}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8"))
    return h.hexdigest()


def _dir_digest_or_error(path: Path) -> str:
    """_dir_digest(변경 없음)가 OSError로 빠져나가 세션 시작/종료 hook이 깨지지 않게 표식으로 바꾼다.
    디렉터리 자체가 없으면 _dir_digest가 "absent"를 돌려주므로, 여기 오는 오류는 순회 중 오류다."""
    try:
        return _dir_digest(path)
    except OSError as e:
        return f"{_FINGERPRINT_ERROR_PREFIX}{type(e).__name__}"


def _is_fingerprint_error(value) -> bool:
    return isinstance(value, str) and value.startswith(_FINGERPRINT_ERROR_PREFIX)


def _describe_fingerprint_change(key: str, before: dict, after: dict) -> str:
    """터미널 요약의 "changed: ..." 한 줄. 항목 이름을 맨 앞에 두고 원인 분류를 붙인다."""
    errors = [v for v in (before.get(key), after.get(key)) if _is_fingerprint_error(v)]
    if errors:
        return (f"{key} — fingerprint 오류({', '.join(errors)}), fail-closed — "
                f"원인: {_FINGERPRINT_CHANGE_CAUSE}")
    return f"{key} — 원인: {_FINGERPRINT_CHANGE_CAUSE}"


def _production_fingerprint() -> dict:
    fp = {rel: (_file_digest if rel in _FINGERPRINT_SHA256_FILES else _file_meta)(_REPO_ROOT / rel)
          for rel in _FINGERPRINT_FILES}
    fp.update({rel + "/": _dir_digest_or_error(_REPO_ROOT / rel) for rel in _FINGERPRINT_DIRS})
    return fp


# R42: 테스트가 "운영 파일이 바뀌지 않았다"를 직접 확인할 때 쓰는 공용 helper.
# internal 모드는 기존과 같은 SHA-256(파일 없으면 "absent")을 돌려준다. external 모드는
# 운영 파일을 읽지 않고 고정 표식을 돌려주며, 그 경로를 외부 무결성 판정 대상으로 기록한다
# (터미널 요약의 deferred_check). external에서 이 비교가 같다고 해서 무결성이 확인된 것은
# 아니다 — 운영자의 post/verify가 NO_CHANGE여야 한다.
DEFERRED_TO_EXTERNAL_INTEGRITY = "DEFERRED_TO_EXTERNAL_INTEGRITY"
DEFERRED_INTEGRITY_CHECKS: list = []


def prod_file_digest_or_deferred(path) -> str:
    p = Path(path)
    if _EXTERNAL:
        DEFERRED_INTEGRITY_CHECKS.append(str(p))
        return DEFERRED_TO_EXTERNAL_INTEGRITY
    if not p.exists():
        return "absent"
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _resolve(path_like) -> Path | None:
    try:
        return Path(os.fspath(path_like)).resolve()
    except (TypeError, ValueError, OSError):
        return None


# ── CALCMATE-TEST-ISOLATION-FIX-01 (TEST-FIX-02): config의 절대 _root 격리 ─────────────
# config/config.yaml의 _root는 실제 저장소 절대경로다. 복사본/worktree에서 테스트하면
# load_config()가 그 값을 그대로 돌려줘 dashboard_cache·SQLiteAdapter·Sheets adapter 등
# _root 기반 경로가 전부 실제 저장소를 가리켰다. load_config()는 여러 모듈이 이름으로
# import하므로 함수 자체 대신, load_config()가 호출 시점에 전역으로 찾는 merge_secrets()를
# 감싼다 — 운영 config 파일(이 테스트 프로젝트의 config/config.yaml)에서 읽은 _root만
# 테스트 프로젝트 root로 바꾸고, 다른 경로의 config나 직접 만든 cfg dict는 건드리지 않는다.
import modules.config_loader as _config_loader

_PROD_CONFIG_FILE = (_PROD_CONFIG_DIR / "config.yaml").resolve()
_original_merge_secrets = _config_loader.merge_secrets


def _read_configured_root() -> Path | None:
    """운영 config.yaml에 적힌 _root 원본값(읽기 전용)."""
    try:
        import yaml
        with _real_open(_PROD_CONFIG_FILE, "r", encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        return _resolve(raw["_root"]) if raw.get("_root") else None
    except Exception:
        return None


def _load_external_pre():
    """R42: external 모드의 사전 스냅샷(pre.json)을 검증한다. 운영 파일은 읽지 않고, 운영자가
    지정한 저장소 밖 결과 디렉터리의 pre.json만 읽는다. (pre, run_id, integrity_dir, errors) 반환.
    검증 규칙은 운영자 도구(scripts/test_integrity_snapshot.py)와 같은 함수를 그대로 쓴다."""
    errors = []
    run_id = (os.environ.get("CALCMATE_TEST_RUN_ID") or "").strip()
    raw_dir = (os.environ.get("CALCMATE_TEST_INTEGRITY_DIR") or "").strip()
    raw_age = (os.environ.get("CALCMATE_TEST_PRE_MAX_AGE_MIN") or "").strip()
    if not run_id:
        errors.append("CALCMATE_TEST_RUN_ID 미지정")
    if not raw_dir:
        errors.append("CALCMATE_TEST_INTEGRITY_DIR 미지정(운영자가 정한 저장소 밖 결과 디렉터리)")
    max_age_min = None
    try:
        max_age_min = int(raw_age)
        if max_age_min <= 0:
            raise ValueError
    except ValueError:
        errors.append("CALCMATE_TEST_PRE_MAX_AGE_MIN 미지정 또는 양의 정수 아님(만료 정책은 운영자가 정한다)")
    integrity_dir = _resolve(raw_dir) if raw_dir else None
    if raw_dir and (integrity_dir is None or not Path(raw_dir).is_absolute()):
        errors.append(f"CALCMATE_TEST_INTEGRITY_DIR는 절대경로여야 함: {raw_dir}")
    elif integrity_dir is not None and (integrity_dir == _REPO_ROOT or _REPO_ROOT in integrity_dir.parents):
        errors.append(f"CALCMATE_TEST_INTEGRITY_DIR가 저장소 안에 있음: {integrity_dir}")
    if errors:
        return None, run_id or None, integrity_dir, errors
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "_calcmate_integrity_tool", _REPO_ROOT / "scripts" / "test_integrity_snapshot.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
    except Exception as e:
        return None, run_id, integrity_dir, [f"무결성 도구 로드 실패: {e}"]
    # conftest의 internal fingerprint 대상이 외부 스냅샷 대상(TL)에 모두 포함되는지 확인(누락 방지).
    missing = sorted(set(_FINGERPRINT_FILES) - set(tool.TARGET_FILES)) + \
        sorted(set(_FINGERPRINT_DIRS) - set(tool.TARGET_DIRS))
    if missing:
        errors.append(f"외부 스냅샷 대상 목록에 internal fingerprint 대상이 빠짐: {missing}")
    # R51: run_id 형식과 결과 디렉터리 경계를 경로 결합 전에 검증한다(도구와 같은 함수, fail-closed).
    try:
        pre_path = tool.contained_result_file(integrity_dir, run_id, "pre.json")
    except ValueError as e:
        errors.append(str(e))
        return None, run_id, integrity_dir, errors
    pre, pre_errors = tool.load_and_validate(pre_path, phase="pre", run_id=run_id,
                                             max_age_min=max_age_min)
    errors.extend(pre_errors)
    return (None if errors else pre), run_id, integrity_dir, errors


if _EXTERNAL:
    _EXTERNAL_PRE, _EXTERNAL_RUN_ID, _EXTERNAL_INTEGRITY_DIR, _EXTERNAL_PRE_ERRORS = _load_external_pre()
    # external 모드는 운영 config.yaml을 읽지 않고, 운영자 도구가 기록한 configured_root를 쓴다.
    _CONFIGURED_ROOT = (_resolve(_EXTERNAL_PRE["configured_root"])
                        if _EXTERNAL_PRE and _EXTERNAL_PRE.get("configured_root") else None)
else:
    _EXTERNAL_PRE, _EXTERNAL_RUN_ID, _EXTERNAL_INTEGRITY_DIR, _EXTERNAL_PRE_ERRORS = None, None, None, []
    _CONFIGURED_ROOT = _read_configured_root()
# 복사본 실행이면 config가 가리키는 다른 저장소의 data/도 운영 데이터로 보고 SQLite 쓰기를 막는다.
_PROD_DATA_DIRS = tuple({_DATA_DIR} | ({(_CONFIGURED_ROOT / "data").resolve()} if _CONFIGURED_ROOT else set()))


def _rewrite_root(merged, target):
    """R34: _root 재작성 규칙만 담은 순수 함수(파일 I/O 없음). 운영 config 파일에서 온
    cfg의 _root가 테스트 프로젝트 root가 아니면 테스트 프로젝트 root로 바꾼다."""
    if target == _PROD_CONFIG_FILE and isinstance(merged, dict) and merged.get("_root"):
        if _resolve(merged["_root"]) != _REPO_ROOT:
            merged["_root"] = str(_REPO_ROOT)
    return merged


def _test_root_merge_secrets(cfg, config_path=None):
    merged = _original_merge_secrets(cfg, config_path)
    target = _resolve(config_path) if config_path else _PROD_CONFIG_FILE
    return _rewrite_root(merged, target)


_config_loader.merge_secrets = _test_root_merge_secrets


def _is_production_sqlite(path: Path) -> bool:
    return path.suffix.lower() in _SQLITE_SUFFIXES and any(
        path == d or d in path.parents for d in _PROD_DATA_DIRS)


# ── CALCMATE-TEST-ISOLATION-FIX-01 (TEST-FIX-01): BudgetTracker 저장 위치 격리 ──────────
# BudgetTracker는 modules.logger.BASE/logs/budget.json에 고정 저장한다. logger.BASE 전체를
# 바꾸면 pipeline.log 등 다른 경로까지 바뀌므로, 운영 budget.json을 가리키는 인스턴스의
# _save()만 테스트별 임시 파일로 돌린다. record()의 계산/집계/반환과 _save() 자체는 그대로
# 실행된다. 같은 테스트 안에서 기록 후 다시 읽는 경우를 위해, 임시 파일이 생긴 뒤의
# _load()는 임시 파일을 읽는다(그 전에는 운영 파일을 읽기만 한다).
_PROD_BUDGET_FILE = (_modules_logger.BASE / "logs" / "budget.json").resolve()
_real_budget_save = _modules_logger.BudgetTracker._save
_real_budget_load = _modules_logger.BudgetTracker._load
_ISOLATED = {"budget": None, "outputs": None}


def _isolated_budget_save(self):
    iso = _ISOLATED["budget"]
    if iso is not None and _resolve(self.path) == _PROD_BUDGET_FILE:
        original = self.path
        iso.parent.mkdir(parents=True, exist_ok=True)
        self.path = iso
        try:
            return _real_budget_save(self)
        finally:
            self.path = original
    return _real_budget_save(self)


def _isolated_budget_load(self):
    iso = _ISOLATED["budget"]
    if (_EXTERNAL and iso is not None and not iso.exists()
            and _resolve(self.path) == _PROD_BUDGET_FILE):
        # R42: external 모드는 운영 budget.json을 읽지 않는다. 아직 없는 임시 경로로 원래 _load()를
        # 실행해, 파일이 없을 때의 기본 구조(daily/monthly/by_provider/by_model/tokens)로 시작한다.
        original = self.path
        self.path = iso
        try:
            return _real_budget_load(self)
        finally:
            self.path = original
    if iso is not None and iso.exists() and _resolve(self.path) == _PROD_BUDGET_FILE:
        original = self.path
        self.path = iso
        try:
            return _real_budget_load(self)
        finally:
            self.path = original
    return _real_budget_load(self)


def _guarded_sqlite_connect(database, *args, **kwargs):
    uri = kwargs.get("uri", False)
    target, read_only = database, False
    if isinstance(database, str) and uri and database.startswith("file:"):
        parsed = urlparse(database)
        target = unquote(parsed.path or database[len("file:"):].split("?", 1)[0])
        read_only = "mode=ro" in (parsed.query or "")
    if isinstance(target, (str, os.PathLike)) and str(target) not in ("", ":memory:"):
        resolved = _resolve(target)
        if resolved is not None and _is_production_sqlite(resolved) and not read_only:
            raise ProductionAccessBlocked(
                f"운영 SQLite 쓰기 연결 차단: {resolved} (테스트는 tmp_path 또는 mode=ro만 허용)")
    return _real_sqlite_connect(database, *args, **kwargs)


def _host_is_loopback(host) -> bool:
    if host is None or host == "":
        return True
    if isinstance(host, bytes):
        host = host.decode("ascii", "ignore")
    host = str(host).strip("[]").lower()
    if host in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(host.split("%", 1)[0]).is_loopback
    except ValueError:
        return False


def _check_address(address):
    if isinstance(address, (str, bytes)):  # AF_UNIX
        return
    if isinstance(address, tuple) and address and not _host_is_loopback(address[0]):
        raise ProductionAccessBlocked(f"외부 네트워크 연결 차단: {address[0]}:{address[1] if len(address) > 1 else ''}")


def _guarded_socket_connect(self, address):
    _check_address(address)
    return _real_socket_connect(self, address)


def _guarded_socket_connect_ex(self, address):
    _check_address(address)
    return _real_socket_connect_ex(self, address)


def _guarded_create_connection(address, *args, **kwargs):
    _check_address(address)
    return _real_create_connection(address, *args, **kwargs)


def _guarded_getaddrinfo(host, *args, **kwargs):
    if not _host_is_loopback(host):
        raise ProductionAccessBlocked(f"외부 호스트 이름 조회 차단: {host}")
    return _real_getaddrinfo(host, *args, **kwargs)


def _is_production_config(path_like) -> bool:
    resolved = _resolve(path_like)
    return resolved is not None and _PROD_CONFIG_DIR in resolved.parents


# R34: 운영 동기화 재시도 큐(<data>/sync/pending_sync.json). 기존 큐 테스트가 실행 전후
# 해시 비교를 위해 읽는 것은 허용하고, 쓰기·교체만 차단한다(복사본 실행 시 config가
# 가리키는 다른 저장소의 data/ 큐도 같은 대상으로 본다 — _PROD_DATA_DIRS 재사용).
_SYNC_QUEUE_REL = Path("sync") / "pending_sync.json"


def _is_production_queue(path_like) -> bool:
    resolved = _resolve(path_like)
    return resolved is not None and any(resolved == d / _SYNC_QUEUE_REL for d in _PROD_DATA_DIRS)


def _is_integrity_result(path_like) -> bool:
    """R42: external 모드에서 운영자 소유 무결성 결과 디렉터리(pre/post/verdict). 테스트
    프로세스는 읽기만 하고 쓰지 못한다(테스트가 결과를 만들거나 고칠 수 없게)."""
    if _EXTERNAL_INTEGRITY_DIR is None:
        return False
    resolved = _resolve(path_like)
    return resolved is not None and (resolved == _EXTERNAL_INTEGRITY_DIR
                                     or _EXTERNAL_INTEGRITY_DIR in resolved.parents)


def _guarded_open(file, mode="r", *args, **kwargs):
    if isinstance(file, (str, bytes, os.PathLike)) and any(c in str(mode) for c in "wax+"):
        if _is_production_config(file):
            raise ProductionAccessBlocked(f"운영 config 쓰기 차단: {file}")
        if _is_production_queue(file):
            raise ProductionAccessBlocked(f"운영 동기화 큐 쓰기 차단: {file}")
        if _is_integrity_result(file):
            raise ProductionAccessBlocked(f"외부 무결성 결과 쓰기 차단: {file}")
    return _real_io_open(file, mode, *args, **kwargs)


def _guarded_os_replace(src, dst, *args, **kwargs):
    if _is_production_config(dst):
        raise ProductionAccessBlocked(f"운영 config 교체 차단: {dst}")
    if _is_production_queue(dst):
        raise ProductionAccessBlocked(f"운영 동기화 큐 교체 차단: {dst}")
    if _is_integrity_result(dst):
        raise ProductionAccessBlocked(f"외부 무결성 결과 교체 차단: {dst}")
    return _real_os_replace(src, dst, *args, **kwargs)


def _guarded_os_rename(src, dst, *args, **kwargs):
    if _is_production_config(dst):
        raise ProductionAccessBlocked(f"운영 config 교체 차단: {dst}")
    if _is_production_queue(dst):
        raise ProductionAccessBlocked(f"운영 동기화 큐 교체 차단: {dst}")
    if _is_integrity_result(dst):
        raise ProductionAccessBlocked(f"외부 무결성 결과 교체 차단: {dst}")
    return _real_os_rename(src, dst, *args, **kwargs)


def _blocked(what):
    def _raise(*_a, **_k):
        raise ProductionAccessBlocked(f"{what} 차단(테스트에서 실제 Google Sheets 사용 금지)")
    return _raise


# 테스트 중 시도된 Telegram 전송 기록(실제 전송 없음). 토큰/Chat ID 값은 저장하지 않는다.
TELEGRAM_ATTEMPTS: list = []


def _recording_send_telegram(cfg, message):
    TELEGRAM_ATTEMPTS.append({"message": message,
                              "has_token": bool((cfg or {}).get("TELEGRAM_BOT_TOKEN")),
                              "has_chat_id": bool((cfg or {}).get("TELEGRAM_CHAT_ID"))})


# HARDEN-01: api.main의 Host guard는 127.0.0.1:8000 / localhost:8000만 허용한다.
# TestClient 기본 base_url(http://testserver)을 운영과 같은 http://127.0.0.1:8000으로
# 바꿔 기존 API 테스트가 실제 allowlist를 그대로 통과하게 한다(allowlist에 테스트용
# Host를 추가하지 않는다). base_url을 명시한 테스트는 그 값을 그대로 쓴다.
_TESTCLIENT_ORIG_INIT = None


def _local_testclient_init(self, app, base_url="http://127.0.0.1:8000", *args, **kwargs):
    _TESTCLIENT_ORIG_INIT(self, app, base_url, *args, **kwargs)


@pytest.fixture(autouse=True)
def _block_production_access(monkeypatch, tmp_path_factory):
    """모든 테스트에 적용되는 운영 접근 차단. LOCAL_MODE를 검증하는 테스트는 테스트
    안에서 monkeypatch.setenv로 다시 켤 수 있다(이 fixture가 먼저 실행된다)."""
    # 0. CALCMATE-TEST-ISOLATION-FIX-01: 테스트별 임시 디렉터리(테스트 자신의 tmp_path와 분리).
    #    budget.json 기록과 발행 미리보기(publisher.OUTPUT_DIR)를 이 아래로 돌린다.
    iso_dir = tmp_path_factory.mktemp("calcmate_isolation")
    _ISOLATED["budget"] = iso_dir / "budget.json"
    _ISOLATED["outputs"] = iso_dir / "outputs"
    monkeypatch.setattr(_modules_logger.BudgetTracker, "_save", _isolated_budget_save)
    monkeypatch.setattr(_modules_logger.BudgetTracker, "_load", _isolated_budget_load)
    import modules.publisher as publisher
    monkeypatch.setattr(publisher, "OUTPUT_DIR", _ISOLATED["outputs"])
    # A. 로컬 무인증 모드 해제 — get_current_user()가 요청마다 읽으므로 즉시 적용된다.
    monkeypatch.delenv("CALCMATE_DASHBOARD_LOCAL_MODE", raising=False)
    # B. 운영 SQLite 쓰기 연결 차단
    monkeypatch.setattr(sqlite3, "connect", _guarded_sqlite_connect)
    # C. Google Sheets 연결 차단
    import gspread
    import adapters.db.sheets_adapter as sheets_adapter
    monkeypatch.setattr(sheets_adapter.SheetsAdapter, "_connect", _blocked("SheetsAdapter._connect"))
    for name in ("authorize", "service_account", "service_account_from_dict", "oauth"):
        if hasattr(gspread, name):
            monkeypatch.setattr(gspread, name, _blocked(f"gspread.{name}"))
    # D. 외부 네트워크 차단(loopback만 허용 — TestClient는 소켓을 쓰지 않는다)
    monkeypatch.setattr(socket.socket, "connect", _guarded_socket_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guarded_socket_connect_ex)
    monkeypatch.setattr(socket, "create_connection", _guarded_create_connection)
    monkeypatch.setattr(socket, "getaddrinfo", _guarded_getaddrinfo)
    # D2. R34: 동기화 재시도 큐를 테스트별 임시 파일로 돌린다(_load_queue/_save_queue는 호출
    #     시점에 모듈 전역을 다시 읽으므로 즉시 적용). 테스트 파일이 자체 autouse fixture로
    #     다른 임시 경로를 지정하면 그 fixture가 이 conftest fixture 다음에 실행되어 그 값이
    #     최종값이 된다. monkeypatch가 teardown에서 원래 경로로 되돌려 다음 테스트로 새지 않는다.
    #     실제 큐 파일 쓰기는 아래 F의 _guarded_open/os.replace/os.rename이 별도로 차단한다.
    import adapters.db.dual_adapter as dual_adapter
    monkeypatch.setattr(dual_adapter, "_SYNC_QUEUE_PATH", iso_dir / "pending_sync.json")
    # E. Telegram — 실제 전송 대신 기록만(모든 telegram_notifier.send* 가 이 함수를 거친다)
    import modules.telegram_notifier as telegram_notifier
    TELEGRAM_ATTEMPTS.clear()
    monkeypatch.setattr(telegram_notifier, "_send_telegram", _recording_send_telegram)
    # F. 운영 config.yaml / secrets.yaml 및 운영 동기화 큐(R34) 쓰기 차단(tmp_path config는 허용).
    #    pathlib.Path.open/write_text는 io.open을 쓰므로 둘 다 막는다.
    monkeypatch.setattr(builtins, "open", _guarded_open)
    monkeypatch.setattr(io, "open", _guarded_open)
    monkeypatch.setattr(os, "replace", _guarded_os_replace)
    monkeypatch.setattr(os, "rename", _guarded_os_rename)
    # G. HARDEN-01: TestClient 기본 Host를 127.0.0.1:8000으로(위 _local_testclient_init 참고)
    global _TESTCLIENT_ORIG_INIT
    from starlette.testclient import TestClient as _StarletteTestClient
    if _TESTCLIENT_ORIG_INIT is None:
        _TESTCLIENT_ORIG_INIT = _StarletteTestClient.__init__
    monkeypatch.setattr(_StarletteTestClient, "__init__", _local_testclient_init)
    BLOCKED_ATTEMPTS.clear()
    yield
    _ISOLATED["budget"] = None
    _ISOLATED["outputs"] = None
    attempts = list(BLOCKED_ATTEMPTS)
    BLOCKED_ATTEMPTS.clear()
    if attempts:
        pytest.fail("운영 접근 시도가 차단되었습니다(테스트 격리 누락):\n- " + "\n- ".join(attempts[:10]),
                    pytrace=False)


# R47(G-B): external 모드에서 실행을 허용하는 유일한 테스트 파일. 다른 테스트 모듈(특히 import 시점에
# 운영 큐를 직접 해시하는 기존 untracked 테스트)이 수집·import되기 전에 실행 범위를 거부한다.
_EXTERNAL_ALLOWED_TEST = (_REPO_ROOT / "tests" / "test_integrity_snapshot_tool.py").resolve()


def _external_scope_errors(config) -> list:
    """pytest_configure 시점(수집·테스트 모듈 import 전)에 실행 범위를 검사한다. config.args와
    args_source는 명령행 파싱 직후 확정된다(_pytest/config/__init__.py: _decide_args)."""
    errors = []
    if getattr(config.option, "pyargs", False):
        errors.append("--pyargs는 external 모드에서 허용되지 않음")
    if config.args_source != pytest.Config.ArgsSource.ARGS:
        errors.append("실행할 테스트 파일을 명시해야 함(testpaths·현재 디렉터리 전체 수집 금지)")
    if not config.args:
        errors.append("실행 대상 인자 없음")
    base = Path(config.invocation_params.dir)
    for arg in config.args:
        resolved = _resolve(base / str(arg).split("::", 1)[0])
        if resolved != _EXTERNAL_ALLOWED_TEST:
            errors.append(f"external 모드 허용 대상이 아님: {arg} "
                          f"(허용: tests/test_integrity_snapshot_tool.py만)")
    return errors


_DB_POLICY_ROOT = None   # D3 P0-2: 이 conftest가 만든 test mode 격리 root(세션 소유)


def _enable_db_test_mode():
    """D3 P0-2: 세션 단위로 test mode를 한 번 켠다(테스트별로 켜고 끄지 않는다 — 앞 테스트가 남긴
    스레드가 production 모드로 바뀌는 경쟁을 피한다). 격리 root는 저장소 밖 임시 디렉터리."""
    global _DB_POLICY_ROOT
    import tempfile
    from adapters.db import policy as _db_policy
    if _DB_POLICY_ROOT is None:
        _DB_POLICY_ROOT = Path(tempfile.mkdtemp(prefix="calcmate_db_policy_"))
    _db_policy.enable_test_mode(isolated_root=_DB_POLICY_ROOT)


def _disable_db_test_mode():
    """test mode를 끄고, 이 conftest가 mkdtemp로 만든 디렉터리만 지운다."""
    global _DB_POLICY_ROOT
    import shutil
    import tempfile
    from adapters.db import policy as _db_policy
    _db_policy.disable_test_mode()
    root, _DB_POLICY_ROOT = _DB_POLICY_ROOT, None
    if root is None:
        return
    tmp = Path(tempfile.gettempdir()).resolve()
    try:
        resolved = root.resolve()
    except OSError:
        return
    if (tmp in resolved.parents and resolved.name.startswith("calcmate_db_policy_")
            and _REPO_ROOT not in resolved.parents):
        shutil.rmtree(resolved, ignore_errors=True)


def pytest_configure(config):
    """테스트 설정 단계에서 캐시 초기화 (fallback)."""
    if _EXTERNAL:
        scope_errors = _external_scope_errors(config)
        if scope_errors:
            raise pytest.UsageError("CALCMATE external 모드 실행 범위 거부:\n- " + "\n- ".join(scope_errors))
    _clear_law_ssot()
    _enable_db_test_mode()


def pytest_collect_file(file_path, parent):
    """R47(G-B) 추가 방어: external 모드에서 허용 파일 외의 .py 수집 요청은 모듈 객체를 만들기 전에
    거부한다(테스트 모듈 import는 Module.collect() 단계에서 일어난다). 이 conftest가 적용되는
    tests/ 아래 파일에만 호출된다. 정상 범위에서는 pytest_configure가 이미 거부하므로 보조 장치다."""
    if (_EXTERNAL and file_path.suffix == ".py" and file_path.name != "conftest.py"
            and _resolve(file_path) != _EXTERNAL_ALLOWED_TEST):
        raise pytest.UsageError(f"CALCMATE external 모드에서 허용되지 않은 테스트 파일 수집 시도: {file_path}")
    return None


def pytest_collect_file(file_path, parent):
    """R47(G-B) 추가 방어: external 모드에서 허용 파일 외의 .py 수집 요청은 모듈 객체를 만들기 전에
    거부한다(테스트 모듈 import는 Module.collect() 단계에서 일어난다). 이 conftest가 적용되는
    tests/ 아래 파일에만 호출된다. 정상 범위에서는 pytest_configure가 이미 거부하므로 보조 장치다."""
    if (_EXTERNAL and file_path.suffix == ".py" and file_path.name != "conftest.py"
            and _resolve(file_path) != _EXTERNAL_ALLOWED_TEST):
        raise pytest.UsageError(f"CALCMATE external 모드에서 허용되지 않은 테스트 파일 수집 시도: {file_path}")
    return None


def pytest_unconfigure(config):
    """테스트 종료 시 운영 로그 격리용 get_logger 대체와 _root 격리용 merge_secrets 대체를
    원래 함수로 되돌린다."""
    _modules_logger.get_logger = _original_get_logger
    _config_loader.merge_secrets = _original_merge_secrets
    _disable_db_test_mode()


@pytest.fixture(scope="session", autouse=True)
def _clear_law_ssot_cache_session():
    """세션 종료 시 캐시 정리."""
    yield
    try:
        from modules.law_ssot import clear_ssot_cache
        clear_ssot_cache()
    except Exception:
        pass


@pytest.fixture
def direct_push_allowed(monkeypatch):
    """AP-3.9-B로 막힌 직접 push 뒤쪽의 배포 전 검사(HOLD·빌드·승인·원격 비교)를 시험할 때만 쓴다.
    운영 기본값이 차단인지는 tests/test_ap39b_no_direct_push.py가 확인한다."""
    monkeypatch.setattr("modules.github_deployer.DIRECT_PUSH_ALLOWED", True)
