# -*- coding: utf-8 -*-
"""scripts/run_external_integrity_tests.py — external 무결성 모드 테스트 실행 래퍼(운영자 전용).

CALCMATE-CALCULATOR-QUALITY-R49. docs/testing/external_integrity_runbook.md의 2단계(테스트 실행)를
고정된 명령으로만 수행한다. 1단계(pre)·3단계(post)·4단계(verify)는 운영자가
scripts/test_integrity_snapshot.py로 직접 실행한다 — 이 래퍼는 스냅샷을 만들거나 고치지 않는다.

계약:
  - external 모드만 지원한다(CALCMATE_TEST_INTEGRITY_MODE가 정확히 "external"이어야 함).
  - 테스트 인자를 받지 않는다. 실행 대상은 tests/test_integrity_snapshot_tool.py 하나로 고정이다.
  - 실행 전 검사(하나라도 실패하면 pytest를 실행하지 않고 종료 코드 3):
      * 필수 환경변수: CALCMATE_TEST_RUN_ID, CALCMATE_TEST_INTEGRITY_DIR(저장소 밖 절대경로·존재),
        CALCMATE_TEST_PRE_MAX_AGE_MIN(양의 정수)
      * <결과 디렉터리>/<run_id>/pre.json이 도구의 load_and_validate()로 유효(만료 포함)하고,
        post.json·verdict.json은 아직 없어야 함(이미 끝난 실행의 재사용 금지)
      * 추가 인자·플러그인 주입 경로: PYTEST_ADDOPTS, PYTEST_PLUGINS 설정 금지,
        저장소 pytest.ini의 addopts 금지, pytest.ini 외의 pytest 설정 파일(pyproject.toml의
        [tool.pytest*], tox.ini, setup.cfg) 존재 금지
      * 가드 파일 존재: 저장소 루트 conftest.py와 tests/conftest.py
  - 실행 명령(고정): <python> -m pytest tests/test_integrity_snapshot_tool.py -p no:cacheprovider
    (cwd=저장소 루트, PYTEST_DISABLE_PLUGIN_AUTOLOAD=1, PYTHONDONTWRITEBYTECODE=1 — 자동 로드 플러그인 차단)
    --noconftest·--confcutdir·-c·--rootdir·-o·--pyargs·다른 -p는 명령에 넣지 않는다.
  - --check-only: 검사만 하고 실행할 명령을 출력한 뒤 종료한다(pytest 미실행).

한계(숨기지 않는다): 이 래퍼를 쓰지 않고 pytest를 직접 실행하면 위 검사는 적용되지 않는다. 그 경우
external 모드의 무결성은 운영자 post/verify의 변경 탐지로만 보장되며, "운영 파일을 읽지 않는다"는
원칙은 강제되지 않는다.
"""
import argparse
import configparser
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ALLOWED_TEST_REL = "tests/test_integrity_snapshot_tool.py"
EXIT_REFUSED = 3


def _load_snapshot_tool():
    spec = importlib.util.spec_from_file_location(
        "_calcmate_integrity_tool", REPO_ROOT / "scripts" / "test_integrity_snapshot.py")
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)   # 모듈 수준에는 상수·경로 계산만 있다(파일 읽기 없음)
    return tool


def _pytest_config_errors() -> list:
    errors = []
    ini = REPO_ROOT / "pytest.ini"
    if not ini.is_file():
        errors.append("저장소 pytest.ini가 없음")
    else:
        parser = configparser.ConfigParser()
        parser.read(ini, encoding="utf-8")
        if parser.has_section("pytest") and parser.get("pytest", "addopts", fallback="").strip():
            errors.append("pytest.ini에 addopts가 있음")
    pyproject = REPO_ROOT / "pyproject.toml"
    if pyproject.is_file() and "[tool.pytest" in pyproject.read_text(encoding="utf-8", errors="replace"):
        errors.append("pyproject.toml에 pytest 설정이 있음")
    for name in ("tox.ini", "setup.cfg"):
        p = REPO_ROOT / name
        if p.is_file():
            text = p.read_text(encoding="utf-8", errors="replace")
            if "[pytest]" in text or "[tool:pytest]" in text:
                errors.append(f"{name}에 pytest 설정이 있음")
    for guard in (REPO_ROOT / "conftest.py", REPO_ROOT / "tests" / "conftest.py"):
        if not guard.is_file():
            errors.append(f"가드 conftest 없음: {guard.relative_to(REPO_ROOT)}")
    if not (REPO_ROOT / ALLOWED_TEST_REL).is_file():
        errors.append(f"허용 테스트 파일 없음: {ALLOWED_TEST_REL}")
    return errors


def _environment_errors(tool):
    errors = []
    mode = os.environ.get("CALCMATE_TEST_INTEGRITY_MODE")
    if mode != "external":
        errors.append(f"CALCMATE_TEST_INTEGRITY_MODE가 정확히 'external'이 아님: {mode!r}")
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        if os.environ.get(name, "").strip():
            errors.append(f"{name}가 설정되어 있음(추가 인자·플러그인 주입 금지)")
    run_id = (os.environ.get("CALCMATE_TEST_RUN_ID") or "").strip()
    raw_dir = (os.environ.get("CALCMATE_TEST_INTEGRITY_DIR") or "").strip()
    raw_age = (os.environ.get("CALCMATE_TEST_PRE_MAX_AGE_MIN") or "").strip()
    if not run_id:
        errors.append("CALCMATE_TEST_RUN_ID 미지정")
    max_age = None
    try:
        max_age = int(raw_age)
        if max_age <= 0:
            raise ValueError
    except ValueError:
        errors.append("CALCMATE_TEST_PRE_MAX_AGE_MIN 미지정 또는 양의 정수 아님")
    results_dir = None
    if not raw_dir:
        errors.append("CALCMATE_TEST_INTEGRITY_DIR 미지정")
    elif not Path(raw_dir).is_absolute():
        errors.append(f"CALCMATE_TEST_INTEGRITY_DIR가 절대경로가 아님: {raw_dir}")
    else:
        results_dir = Path(raw_dir).resolve()
        if results_dir == REPO_ROOT or REPO_ROOT in results_dir.parents:
            errors.append(f"CALCMATE_TEST_INTEGRITY_DIR가 저장소 안에 있음: {results_dir}")
        elif not results_dir.is_dir():
            errors.append(f"CALCMATE_TEST_INTEGRITY_DIR가 존재하지 않음(운영자가 생성): {results_dir}")
    if errors:
        return errors
    # R51: run_id 형식과 결과 디렉터리 경계를 경로 결합 전에 검증한다(도구와 같은 함수, fail-closed).
    try:
        pre_path = tool.contained_result_file(results_dir, run_id, "pre.json")
        done_paths = [tool.contained_result_file(results_dir, run_id, name)
                      for name in ("post.json", "verdict.json")]
    except ValueError as e:
        return [str(e)]
    for done in done_paths:
        if done.exists():
            errors.append(f"{done.name}가 이미 있음 — 이미 끝난 run_id는 다시 쓰지 않는다: {done}")
    _, pre_errors = tool.load_and_validate(pre_path, phase="pre", run_id=run_id,
                                           max_age_min=max_age)
    errors.extend(f"pre 검증 실패: {e}" for e in pre_errors)
    return errors


def build_command() -> list:
    return [sys.executable, "-m", "pytest", ALLOWED_TEST_REL, "-p", "no:cacheprovider"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CalcMate external 무결성 모드 테스트 실행(운영자 전용)")
    ap.add_argument("--check-only", action="store_true", help="검사만 하고 pytest는 실행하지 않음")
    args = ap.parse_args(argv)   # 다른 인자(테스트 경로 등)는 argparse가 거부한다

    try:
        tool = _load_snapshot_tool()
    except Exception as e:
        print(f"거부: 무결성 도구 로드 실패: {type(e).__name__}: {e}")
        return EXIT_REFUSED
    errors = _pytest_config_errors() + _environment_errors(tool)
    if errors:
        print("거부: external 테스트 실행 전 검사 실패(pytest 미실행):")
        for e in errors:
            print(f"- {e}")
        return EXIT_REFUSED

    command = build_command()
    print("command: " + " ".join(command))
    if args.check_only:
        print("check-only: 검사 통과, pytest는 실행하지 않음")
        return 0
    env = dict(os.environ)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(command, cwd=str(REPO_ROOT), env=env)
    print(f"pytest_exitstatus: {completed.returncode}")
    print("integrity: NOT VERIFIED until operator post+verify returns NO_CHANGE")
    return completed.returncode


if __name__ == "__main__":
    sys.exit(main())
