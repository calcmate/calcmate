#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""전체 tests/ 스위트를 실행하고 요약·종료 코드를 파일에 남긴다.

일부 테스트가 stdout을 덮어써 터미널 로그에 pytest 요약이 남지 않으므로,
pytest가 직접 파일에 쓰는 JUnit XML로 집계한다.

사용법:
    PYTHONPATH=. python scripts/run_full_tests.py            # tests/ 전체
    python scripts/run_full_tests.py tests/test_x.py         # 일부 경로(검증용)

결과 파일:
    logs/full_tests_report.txt   요약 + 종료 코드 + 실패 테스트
    logs/full_tests.log          테스트 원본 출력
    logs/full_tests_junit.xml    pytest JUnit XML(집계 원본)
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
    """JUnit XML에서 (집계 dict, 실패 테스트 목록)을 읽는다. 읽지 못하면 None."""
    if not path.is_file():
        return None
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError):
        return None
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "time": 0.0}
    bad = []
    for suite in root.iter("testsuite"):
        for key in ("tests", "failures", "errors", "skipped"):
            totals[key] += int(suite.get(key, 0) or 0)
        totals["time"] += float(suite.get("time", 0) or 0)
        for case in suite.iter("testcase"):
            kinds = [k for k in ("failure", "error") if case.find(k) is not None]
            if kinds:
                bad.append(f"{case.get('classname', '')}::{case.get('name', '')} [{','.join(kinds)}]")
    return totals, bad


def main():
    targets = sys.argv[1:] or ["tests/"]
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    if JUNIT_PATH.exists():
        JUNIT_PATH.unlink()

    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", "-q", "-s", "-p", "no:cacheprovider",
           f"--junitxml={JUNIT_PATH}", *targets]
    started = datetime.now()

    with open(LOG_PATH, "w", encoding="utf-8", errors="replace") as log:
        log.write("CMD: " + " ".join(cmd) + "\n")
        log.flush()
        exit_code = subprocess.run(
            cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT,
        ).returncode

    finished = datetime.now()
    parsed = _parse_junit(JUNIT_PATH)

    lines = [
        "=== 전체 tests/ 스위트 결과 ===",
        f"시작: {started.isoformat(timespec='seconds')}",
        f"종료: {finished.isoformat(timespec='seconds')}",
        f"소요: {str(finished - started).split('.')[0]}",
        f"대상: {' '.join(targets)}",
        f"종료 코드: {exit_code}",
        f"판정: {'PASS' if exit_code == 0 else 'FAIL'}",
        f"원본 로그: {LOG_PATH}",
        f"JUnit XML: {JUNIT_PATH}",
    ]
    if parsed is None:
        lines.append("요약: JUnit XML을 읽을 수 없음 (수집 단계 오류 가능)")
    else:
        totals, bad = parsed
        lines.append(
            f"요약: {totals['tests']} tests, {totals['failures']} failures, "
            f"{totals['errors']} errors, {totals['skipped']} skipped ({totals['time']:.2f}s)"
        )
        if bad:
            lines.append("실패/오류 테스트:")
            lines.extend(f"  - {item}" for item in bad)

    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
