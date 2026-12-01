# -*- coding: utf-8 -*-
"""conftest.py (저장소 루트) — external 무결성 모드 실행 범위 가드.

CALCMATE-CALCULATOR-QUALITY-R49. tests/ 밖의 경로를 지정해 tests/conftest.py가 로드되지 않는 실행에서도
external 모드의 실행 범위 검사가 적용되도록, 저장소 안의 모든 실행 경로의 상위 conftest로 둔다.

계약:
  - 표준 라이브러리와 pytest만 사용한다. 프로젝트 모듈을 import하지 않고 운영 파일(config·DB·큐·
    secrets·budget·로그)을 읽지 않는다. 읽는 값은 환경변수와 pytest가 파싱한 명령행 정보뿐이다.
  - CALCMATE_TEST_INTEGRITY_MODE 미설정 또는 "internal"이면 아무것도 하지 않는다(기존 동작·기존 루트
    테스트 실행 방식 불변). 정확히 "external"일 때만 검사한다. 그 외 값은 로드 단계에서 거부한다.
  - external 모드: pytest_configure(테스트 모듈 수집·import 전)에서 실행 범위가 정확히
    tests/test_integrity_snapshot_tool.py 하나인지 확인하고, 아니면 UsageError로 중단한다(fail-closed).
    pytest_collect_file은 허용 파일 외 .py 수집 요청을 Module 생성 전에 거부하는 보조 장치다.
  - tests/conftest.py에도 같은 범위 검사가 있다(이 파일이 먼저 로드·호출된다). 두 검사는 같은 규칙으로
    거부만 하므로 충돌하지 않는다.

이 conftest로 통제할 수 없는 것(숨기지 않는다):
  - --noconftest: 어떤 conftest도 로드되지 않는다(이 가드 포함).
  - --confcutdir / -c(다른 ini) / --rootdir로 저장소 루트가 conftest 탐색 범위에서 빠지는 경우.
  - -p 플러그인·PYTEST_PLUGINS·자동 로드(entry point) 플러그인: conftest보다 먼저 로드·실행된다.
    이 가드는 그런 실행을 "탐지되면 거부"할 수 있을 뿐 그 코드가 먼저 실행되는 것은 막지 못한다.
  - 위 경로는 scripts/run_external_integrity_tests.py(운영자 래퍼)가 실행 전에 차단한다. 래퍼를 쓰지 않고
    pytest를 직접 실행하면 우회될 수 있으며, external 모드의 무결성은 운영자 pre/post/verify 판정으로
    보장한다(변경 탐지). "운영 파일을 읽지 않는다"는 원칙은 이 경우 강제되지 않는다.
"""
import os
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent
_ALLOWED_TEST = (_ROOT / "tests" / "test_integrity_snapshot_tool.py").resolve()
_EXPECTED_INI = (_ROOT / "pytest.ini").resolve()
_ALLOWED_PLUGIN_ARGS = ("no:cacheprovider",)   # 운영자 래퍼가 쓰는 유일한 -p 값(캐시 쓰기 방지)

_RAW_MODE = os.environ.get("CALCMATE_TEST_INTEGRITY_MODE")
if _RAW_MODE is not None and _RAW_MODE not in ("internal", "external"):
    raise pytest.UsageError(
        f"CALCMATE: CALCMATE_TEST_INTEGRITY_MODE={_RAW_MODE!r}는 허용되지 않음 — "
        f"정확히 'internal' 또는 'external'만 허용(미설정 시 internal).")
_EXTERNAL = _RAW_MODE == "external"


def _resolve(path_like):
    try:
        return Path(os.fspath(path_like)).resolve()
    except (TypeError, ValueError, OSError):
        return None


def _plugin_arg_errors(raw_args) -> list:
    """-p NAME / -pNAME 형태를 모두 찾는다. 허용 값(no:cacheprovider) 외에는 거부한다."""
    errors = []
    args = list(raw_args)
    for i, a in enumerate(args):
        a = str(a)
        if a == "-p":
            value = str(args[i + 1]) if i + 1 < len(args) else ""
        elif a.startswith("-p") and not a.startswith("--"):
            value = a[2:]
        else:
            continue
        if value not in _ALLOWED_PLUGIN_ARGS:
            errors.append(f"-p {value!r} 플러그인 지정은 external 모드에서 허용되지 않음")
    return errors


def _external_scope_errors(config) -> list:
    errors = []
    # 추가 인자 주입 경로
    if os.environ.get("PYTEST_ADDOPTS", "").strip():
        errors.append("PYTEST_ADDOPTS가 설정되어 있음(추가 인자 주입 금지)")
    if os.environ.get("PYTEST_PLUGINS", "").strip():
        errors.append("PYTEST_PLUGINS가 설정되어 있음(플러그인 선행 로드 금지)")
    if config.getini("addopts"):
        errors.append("설정 파일의 addopts가 비어 있지 않음")
    if getattr(config.option, "override_ini", None):
        errors.append("-o/--override-ini는 external 모드에서 허용되지 않음")
    # 설정·탐색 범위 변경
    if config.inipath is None or _resolve(config.inipath) != _EXPECTED_INI:
        errors.append(f"설정 파일이 저장소 pytest.ini가 아님: {config.inipath}")
    if _resolve(config.rootpath) != _ROOT:
        errors.append(f"rootdir가 저장소 루트가 아님: {config.rootpath}")
    if getattr(config.option, "confcutdir", None) is not None:
        errors.append("--confcutdir는 external 모드에서 허용되지 않음")
    if getattr(config.option, "pyargs", False):
        errors.append("--pyargs는 external 모드에서 허용되지 않음")
    errors.extend(_plugin_arg_errors(config.invocation_params.args))
    # 실행 대상: 명시적 인자로, 모든 인자가 허용 파일 하나를 가리켜야 한다(디렉터리·다른 파일·추가 경로 거부).
    if config.args_source != pytest.Config.ArgsSource.ARGS:
        errors.append("실행할 테스트 파일을 명시해야 함(testpaths·현재 디렉터리 전체 수집 금지)")
    if not config.args:
        errors.append("실행 대상 인자 없음")
    base = Path(config.invocation_params.dir)
    for arg in config.args:
        resolved = _resolve(base / str(arg).split("::", 1)[0])
        if resolved != _ALLOWED_TEST:
            errors.append(f"external 모드 허용 대상이 아님: {arg} (허용: tests/test_integrity_snapshot_tool.py만)")
    return errors


def pytest_configure(config):
    if not _EXTERNAL:
        return
    errors = _external_scope_errors(config)
    if errors:
        raise pytest.UsageError("CALCMATE external 모드 실행 범위 거부(root conftest):\n- " + "\n- ".join(errors))


def pytest_collect_file(file_path, parent):
    if (_EXTERNAL and file_path.suffix == ".py" and file_path.name != "conftest.py"
            and _resolve(file_path) != _ALLOWED_TEST):
        raise pytest.UsageError(f"CALCMATE external 모드에서 허용되지 않은 테스트 파일 수집 시도: {file_path}")
    return None
