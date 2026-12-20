#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""전체 tests/ 스위트를 실행하고 요약·종료 코드를 파일에 남긴다.

문제: 일부 테스트가 stdout을 덮어써서 터미널 로그에 pytest 요약 줄이 남지 않는다.
해결: pytest가 직접 파일에 쓰는 JUnit XML(--junitxml)을 사용해 결과 집계를 얻고,
      종료 코드와 함께 logs/full_tests_report.txt에 기록한다.

사용법:
    PYTHONPATH=. python scripts/run_full_tests.py            # tests/ 전체 실행
    python scripts/run_full_tests.py tests/test_x.py         # 일부 경로만 실행(검증용)

결과 파일:
    logs/full_tests_report.txt   요약 + 종료 코드 + 실패 테스트 목록
    logs/full_tests.log          테스트 원본 출력
    logs/full_tests_junit.xml    pytest JUnit XML (집계 원본)
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = ROOT / "logs"
REPORT_PATH = LOG_DIR / "full_tests_report.txt"
LOG_PATH = LOG_DIR / "full_tests.log"
JUNIT_PATH = LOG_DIR / "full_tests_junit.xml"


def _parse_junit(path):
    """JUnit XML에서 집계와 실패/오류 테스트 목록을 읽는다. 파일이 없으면 None."""
    if not path.is_file():
        return None
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        return {"parse_error": str(exc)}
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "time": 0.0}
    bad = []
    for suite in suites:
        for key in ("tests", "failures", "errors", "skipped"):
            totals[key] += int(suite.get(key, 0) or 0)
        totals["time"] += float(suite.get("time", 0) or 0)
        for case in suite.iter("testcase"):
            kinds = [k for k in ("failure", "error") if case.find(k) is not None]
            if kinds:
                bad.append("{}::{} [{}]".format(
                    case.get("classname", ""), case.get("name", ""), ",".join(kinds)))
    return {"totals": totals, "bad": bad}


def _write_report(lines):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv=None):
    extra = list(sys.argv[1:] if argv is None else argv)
    targets = extra or ["tests/"]
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if JUNIT_PATH.exists():
        JUNIT_PATH.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider",
           "--junitxml=" + str(JUNIT_PATH)] + targets
    started = datetime.now()

    with open(LOG_PATH, "w", encoding="utf-8", errors="replace") as log:
        log.write("CMD: " + " ".join(cmd) + "\n")
        log.flush()
        proc = subprocess.run(cmd, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
                              stdout=log, stderr=subprocess.STDOUT)
    exit_code = proc.returncode
    finished = datetime.now()
    result = _parse_junit(JUNIT_PATH)

    lines = [
        "=== 전체 tests/ 스위트 결과 ===",
        "시작: " + started.isoformat(timespec="seconds"),
        "종료: " + finished.isoformat(timespec="seconds"),
        "소요: " + str(finished - started).split(".")[0],
        "대상: " + " ".join(targets),
        "종료 코드: " + str(exit_code),
        "판정: " + ("PASS" if exit_code == 0 else "FAIL"),
        "원본 로그: " + str(LOG_PATH),
        "JUnit XML: " + str(JUNIT_PATH),
    ]
    if result is None:
        lines.append("요약: JUnit XML이 생성되지 않음 (수집 단계 오류 가능)")
    elif "parse_error" in result:
        lines.append("요약: JUnit XML 파싱 실패 - " + result["parse_error"])
    else:
        t = result["totals"]
        lines.append("요약: {tests} tests, {failures} failures, {errors} errors, "
                     "{skipped} skipped ({time:.2f}s)".format(**t))
        if result["bad"]:
            lines.append("실패/오류 테스트:")
            lines.extend("  - " + item for item in result["bad"])
    _write_report(lines)
    print("\n".join(lines))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
