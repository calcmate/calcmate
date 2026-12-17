# -*- coding: utf-8 -*-
"""modules/js_node_runner.py — D1-A 공통 Node 실행기 (운영 JS 단일 원천).

생성된 data/workspace/_site/{slug}/script.js 의 window.computeResult(inputs) 를
Node.js 로 실행해 결과를 반환한다. ProductionJSAdapter 와 engine_parity 의
검증된 harness/DOM 스텁 패턴을 재사용한다.

사용:
    from modules.js_node_runner import run_calculator
    results, meta = run_calculator("bmi-calculator", [{"height": 170, "weight": 70}])
    # results: list[dict | None] (입력 순서 보장)
    # meta: {"ok": bool, "process_calls": int, "elapsed_ms": float, "error": str|None,
    #        "engine_hash": str|None, "engine_block_reason": str|None}

금지:
- Node 실패 시 Python 계산으로 자동 대체하지 않는다. ok=False + error 를 반환한다.
- 입력 간 결과 캐시 공유 금지.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

from modules.content_gate.fingerprint import (
    NO_ENGINE_BLOCK,
    engine_hash,
    extract_engine_block,
)

_ROOT = Path(__file__).resolve().parent.parent

_DOM_STUB = (
    "globalThis.window = globalThis;\n"
    "globalThis.document = {\n"
    "  getElementById: function () { return null; },\n"
    "  querySelector: function () { return null; },\n"
    "  querySelectorAll: function () { return []; },\n"
    "  createElement: function () { return { classList: { add: function () {}, remove: function () {} }, style: {} }; },\n"
    "  addEventListener: function () {},\n"
    "  readyState: 'complete',\n"
    "};\n"
    "globalThis.addEventListener = function () {};\n"
    "globalThis.requestAnimationFrame = function () {};\n"
    "globalThis.localStorage = { getItem: function () { return null; }, setItem: function () {}, removeItem: function () {} };\n"
    "globalThis.navigator = { userAgent: 'node-test' };\n"
    "globalThis.location = { pathname: '/test', href: 'http://localhost/test' };\n"
)

_RUNNER_TEMPLATE = r"""
var __cases = %s;
function __enc(v) {
  if (typeof v === "number" && !isFinite(v)) { return {"__nonfinite__": String(v)}; }
  return v;
}
var __results = [];
for (var __i = 0; __i < __cases.length; __i++) {
  try {
    if (typeof window.computeResult !== "function") { throw new Error("window.computeResult is not a function"); }
    var __out = window.computeResult(__cases[__i]);
    if (__out === null || __out === undefined) {
      __results.push({"ok": true, "returned_null": true, "out": null});
    } else {
      var __clean = {};
      for (var __k in __out) {
        if (!Object.prototype.hasOwnProperty.call(__out, __k)) continue;
        if (__k.charAt(0) === "_") continue;
        __clean[__k] = __enc(__out[__k]);
      }
      // _detail / _formula / notices 등 underscore 키도 보존 (운영 계약)
      for (var __k in __out) {
        if (!Object.prototype.hasOwnProperty.call(__out, __k)) continue;
        if (__k.charAt(0) !== "_") continue;
        __clean[__k] = __enc(__out[__k]);
      }
      __results.push({"ok": true, "returned_null": false, "out": __clean});
    }
  } catch (e) {
    __results.push({"ok": false, "error": String(e && e.stack ? e.stack : e).slice(0, 400)});
  }
}
process.stdout.write("__D1_BEGIN__" + JSON.stringify(__results) + "__D1_END__");
"""

_DEFAULT_TIMEOUT = 30


def run_node_harness(harness: str, timeout: int = 10, check: bool = False):
    """임의의 JS 하네스를 Node.js에서 실행한다.

    review_center 등에서 DOM 스텁과 생성된 JS를 조합한 하네스를 실행할 때
    subprocess/tempfile 보일러플레이트를 중복하지 않도록 공통 실행 경로를 제공한다.
    check=True면 실행 대신 `node --check`로 문법만 검사한다.
    반환: (returncode_or_None, stdout, stderr, timed_out, node_missing).
    """
    fd, tmp_path = tempfile.mkstemp(suffix=".js", prefix="js_harness_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        node = shutil.which("node") or "node"
        cmd = [node, "--check", tmp_path] if check else [node, tmp_path]
        try:
            r = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except FileNotFoundError:
            return None, "", "", False, True
        except subprocess.TimeoutExpired:
            return None, "", "", True, False
        return r.returncode, r.stdout or "", r.stderr or "", False, False
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _script_path(slug: str) -> Path:
    return _ROOT / "data" / "workspace" / "_site" / slug / "script.js"


def run_calculator(slug: str, inputs_list: list[dict[str, Any]],
                   timeout: int = _DEFAULT_TIMEOUT) -> tuple[list[Any], dict[str, Any]]:
    """script.js 의 computeResult 를 Node 로 실행한다.

    Returns:
        (results, meta)
        results: 입력 순서와 같은 길이의 리스트. 각 항목은 computeResult 반환 dict
                 또는 None (returned_null) 또는 {"_error": msg} (개별 오류).
        meta: {"ok": bool, "process_calls": int, "elapsed_ms": float, "error": str|None,
               "engine_hash": str|None, "engine_block_reason": str|None}
    """
    t0 = time.perf_counter()
    meta = {"ok": False, "process_calls": 0, "elapsed_ms": 0.0, "error": None,
            "engine_hash": None, "engine_block_reason": None}

    if not isinstance(inputs_list, list) or not inputs_list:
        meta["error"] = "inputs_list must be a non-empty list"
        meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
        return [], meta

    path = _script_path(slug)
    if not path.is_file():
        meta["error"] = f"script.js not found: {path}"
        meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
        return [None] * len(inputs_list), meta

    try:
        script_content = path.read_text(encoding="utf-8")
    except OSError as e:
        meta["error"] = f"script.js read failed: {e}"
        meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
        return [None] * len(inputs_list), meta

    # S6-5a: 실행에 사용한 스크립트 문자열에서 엔진 블록 해시를 캡처한다.
    # 한 번 읽은 script_content만 사용한다 (TOCTOU 방지: Node 실행 전후로 파일을 다시 읽지 않음).
    _engine_block = extract_engine_block(script_content)
    meta["engine_hash"] = engine_hash(_engine_block)
    meta["engine_block_reason"] = None if _engine_block is not None else NO_ENGINE_BLOCK

    node = shutil.which("node")
    if not node:
        meta["error"] = "Node.js not found in PATH"
        meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
        return [None] * len(inputs_list), meta

    harness = _DOM_STUB + "\n" + script_content + "\n" + (_RUNNER_TEMPLATE % json.dumps(inputs_list, ensure_ascii=False))

    fd, tmp_path = tempfile.mkstemp(suffix=".js", prefix="d1_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(harness)
        try:
            r = subprocess.run(
                [node, tmp_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            meta["process_calls"] = 1
        except subprocess.TimeoutExpired:
            meta["error"] = f"Node timeout ({timeout}s)"
            meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
            return [None] * len(inputs_list), meta
        except OSError as e:
            meta["error"] = f"Node exec failed: {type(e).__name__}: {e}"
            meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0
            return [None] * len(inputs_list), meta
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    meta["elapsed_ms"] = (time.perf_counter() - t0) * 1000.0

    if r.returncode != 0:
        meta["error"] = f"Node nonzero exit {r.returncode}: {(r.stderr or '').strip()[:300]}"
        return [None] * len(inputs_list), meta

    out = r.stdout or ""
    start, end = out.find("__D1_BEGIN__"), out.find("__D1_END__")
    if start < 0 or end < 0:
        meta["error"] = f"result markers missing: {out.strip()[:200]}"
        return [None] * len(inputs_list), meta

    try:
        parsed = json.loads(out[start + len("__D1_BEGIN__"):end])
    except ValueError as e:
        meta["error"] = f"result parse error: {e}"
        return [None] * len(inputs_list), meta

    if not isinstance(parsed, list) or len(parsed) != len(inputs_list):
        got = len(parsed) if isinstance(parsed, list) else type(parsed).__name__
        meta["error"] = f"result count mismatch: {got} != {len(inputs_list)}"
        return [None] * len(inputs_list), meta

    results = []
    for item in parsed:
        if not isinstance(item, dict) or not item.get("ok"):
            err = item.get("error") if isinstance(item, dict) else "unknown"
            results.append({"_error": err})
            continue
        if item.get("returned_null"):
            results.append(None)
            continue
        outd = item.get("out")
        # __nonfinite__ 복원
        if isinstance(outd, dict):
            for k, v in list(outd.items()):
                if isinstance(v, dict) and "__nonfinite__" in v:
                    outd[k] = float("nan") if False else v  # keep marker as-is for safety
        results.append(outd)

    meta["ok"] = True
    return results, meta
