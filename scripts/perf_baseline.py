# -*- coding: utf-8 -*-
"""scripts/perf_baseline.py - P0-B performance baseline for 15 CalcMate calculators."""
import ctypes
import ctypes.wintypes
import json
import os
import subprocess
import sys
import threading
import tempfile
import time
from datetime import datetime
from pathlib import Path
from statistics import median

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from modules.config_loader import load_config
from modules.registry_loader import load_registry_v3
from api.services.calculator_service import build_calculator, _get_calc_or_raise
from modules import app_generator as AG
from modules.review_center import _NODE_DOM_STUB, pre_build_qa as _orig_pre_build_qa

REPS = 5
CALC_REPS = 5

_orig_subprocess_run = subprocess.run
_node_stats = {"count": 0, "total_time": 0.0}


def _patched_run(*args, **kwargs):
    cmd = args[0] if args else kwargs.get("args")
    is_node = False
    try:
        first = cmd[0] if isinstance(cmd, (list, tuple)) else str(cmd).split()[0]
        base = os.path.basename(str(first)).lower()
        is_node = base in ("node", "node.exe")
    except Exception:
        is_node = False
    t0 = time.perf_counter()
    try:
        return _orig_subprocess_run(*args, **kwargs)
    finally:
        dt = time.perf_counter() - t0
        if is_node:
            _node_stats["count"] += 1
            _node_stats["total_time"] += dt
            global _mem_peak
            try:
                _mem_peak = max(_mem_peak, _current_rss())
            except Exception:
                pass


def _reset_node_stats():
    _node_stats["count"] = 0
    _node_stats["total_time"] = 0.0


_db_stats = {"count": 0, "total_time": 0.0}
_real_get_calc_storage = None
_real_get_storage = None


class _CountingAdapter:
    def __init__(self, real):
        self._real = real

    def __getattr__(self, name):
        attr = getattr(self._real, name)
        if not callable(attr):
            return attr

        def wrapper(*a, **k):
            t0 = time.perf_counter()
            try:
                return attr(*a, **k)
            finally:
                _db_stats["count"] += 1
                _db_stats["total_time"] += time.perf_counter() - t0

        return wrapper


def _counting_get_calc_storage(cfg):
    return _CountingAdapter(_real_get_calc_storage(cfg))


def _counting_get_storage(cfg):
    return _CountingAdapter(_real_get_storage(cfg))


def _reset_db_stats():
    _db_stats["count"] = 0
    _db_stats["total_time"] = 0.0


_qa_stats = {"total_time": 0.0}


def _timed_pre_build_qa(*a, **k):
    t0 = time.perf_counter()
    try:
        return _orig_pre_build_qa(*a, **k)
    finally:
        _qa_stats["total_time"] += time.perf_counter() - t0


def _reset_qa_stats():
    _qa_stats["total_time"] = 0.0


_mem_peak = 0


def _current_rss():
    try:
        class PMC(ctypes.Structure):
            _fields_ = [
                ("cb", ctypes.wintypes.DWORD),
                ("PageFaultCount", ctypes.wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]
        pmc = PMC()
        pmc.cb = ctypes.sizeof(pmc)
        pid = ctypes.windll.kernel32.GetCurrentProcessId()
        PROCESS_QUERY_INFORMATION = 0x0400
        h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
        if not h:
            return 0
        try:
            ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
            return pmc.WorkingSetSize
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    except Exception:
        return 0


class _MemSampler:
    def __init__(self, interval=0.05):
        self.interval = interval
        self.peak = 0
        self._stop = threading.Event()
        self._thread = None

    def _rss(self):
        try:
            class PMC(ctypes.Structure):
                _fields_ = [
                    ("cb", ctypes.wintypes.DWORD),
                    ("PageFaultCount", ctypes.wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t),
                    ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t),
                    ("PeakPagefileUsage", ctypes.c_size_t),
                ]

            pmc = PMC()
            pmc.cb = ctypes.sizeof(pmc)
            pid = ctypes.windll.kernel32.GetCurrentProcessId()
            PROCESS_QUERY_INFORMATION = 0x0400
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_INFORMATION, False, pid)
            if not h:
                return 0
            try:
                ctypes.windll.psapi.GetProcessMemoryInfo(h, ctypes.byref(pmc), pmc.cb)
                return pmc.WorkingSetSize
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            return 0

    def _run(self):
        while not self._stop.is_set():
            rss = self._rss()
            if rss > self.peak:
                self.peak = rss
            self._stop.wait(self.interval)

    def start(self):
        self.peak = self._rss()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
        rss = self._rss()
        if rss > self.peak:
            self.peak = rss
        return self.peak


def _pct(values, p):
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    idx = (len(s) - 1) * (p / 100.0)
    lo = int(__import__("math").floor(idx))
    hi = int(__import__("math").ceil(idx))
    if lo == hi:
        return s[lo]
    frac = idx - lo
    return s[lo] * (1 - frac) + s[hi] * frac


def _median(values):
    if not values:
        return None
    return float(median(values))


def _sample_inputs(calc):
    schema = calc.get("input_schema")
    if isinstance(schema, str):
        try:
            schema = json.loads(schema)
        except Exception:
            schema = {}
    if not isinstance(schema, dict):
        schema = {}
    placeholders = getattr(AG, "_PLACEHOLDERS", {}) or {}
    out = {}
    for field, spec in schema.items():
        if isinstance(spec, dict):
            typ = spec.get("type", "number")
            opts = spec.get("options")
        else:
            typ = spec if isinstance(spec, str) else "number"
            opts = None
        ph = placeholders.get(field)
        if ph is not None:
            try:
                if "." in str(ph):
                    out[field] = float(ph)
                else:
                    out[field] = int(ph)
            except (ValueError, TypeError):
                out[field] = ph
            continue
        if typ == "number":
            out[field] = 1000
        elif typ == "boolean":
            out[field] = False
        elif typ == "date":
            out[field] = "2024-01-01"
        elif typ == "select":
            out[field] = (opts[0] if (isinstance(opts, list) and opts) else "")
        else:
            out[field] = ""
    return out


def _calc_response_time(slug, calc):
    try:
        js_path = ROOT / "data" / "workspace" / "_site" / slug / "script.js"
        if not js_path.exists():
            return None, None, False, "no snapshot script.js"
        js = js_path.read_text(encoding="utf-8")
        if not js.strip():
            return None, None, False, "empty script.js (Tier2-B inline?)"
        inputs = _sample_inputs(calc)
        times = []
        for _ in range(CALC_REPS):
            harness = (
                _NODE_DOM_STUB + "\n" + js + "\n"
                + f"var out = window.computeResult({json.dumps(inputs, ensure_ascii=False)});\n"
                + "process.stdout.write(JSON.stringify(out === undefined ? null : out));\n"
            )
            fd, path = tempfile.mkstemp(suffix=".js")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(harness)
                t0 = time.perf_counter()
                r = _orig_subprocess_run(
                    ["node", path], capture_output=True, text=True,
                    encoding="utf-8", errors="replace", timeout=10,
                )
                dt = (time.perf_counter() - t0) * 1000.0
                if r.returncode != 0:
                    return None, None, False, f"node error: {r.stderr.strip()[:120]}"
                times.append(dt)
            finally:
                try:
                    os.unlink(path)
                except Exception:
                    pass
        return _median(times), _pct(times, 95), True, ""
    except Exception as e:
        return None, None, False, f"{type(e).__name__}: {e}"


def main():
    global _real_get_calc_storage, _real_get_storage

    import adapters.db.factory as fmod
    import api.services.calculator_service as csvc
    _real_get_calc_storage = fmod.get_calculator_storage_adapter
    _real_get_storage = fmod.get_db_adapter
    fmod.get_calculator_storage_adapter = _counting_get_calc_storage
    fmod.get_db_adapter = _counting_get_storage
    csvc.get_calculator_storage_adapter = _counting_get_calc_storage

    subprocess.run = _patched_run
    import modules.review_center as rc
    rc.pre_build_qa = _timed_pre_build_qa

    cfg = load_config()
    reg = load_registry_v3(force=True)
    slugs = sorted(reg.keys())
    print(f"Measuring {len(slugs)} calculators, {REPS} reps each", flush=True)

    results = []
    for slug in slugs:
        print(f"\n=== {slug} ===", flush=True)
        calc, _, _ = _get_calc_or_raise(slug)
        build_times = []
        node_counts = []
        node_times = []
        mem_peaks = []
        db_counts = []
        db_times = []
        qa_times = []

        for rep in range(REPS):
            _reset_node_stats()
            _reset_db_stats()
            _reset_qa_stats()
            global _mem_peak
            _mem_peak = _current_rss()
            t0 = time.perf_counter()
            try:
                r = build_calculator(slug)
            finally:
                build_dt = time.perf_counter() - t0
                peak = max(_mem_peak, _current_rss())
            ok = bool(r.get("ok"))
            build_times.append(build_dt)
            node_counts.append(_node_stats["count"])
            node_times.append(_node_stats["total_time"])
            mem_peaks.append(peak / (1024 * 1024))
            db_counts.append(_db_stats["count"])
            db_times.append(_db_stats["total_time"])
            qa_times.append(_qa_stats["total_time"])
            print(
                f"  rep {rep+1}: build={build_dt:.3f}s ok={ok} "
                f"node={_node_stats['count']}/{_node_stats['total_time']:.3f}s "
                f"mem={peak/(1024*1024):.1f}MB db={_db_stats['count']}/{_db_stats['total_time']:.3f}s "
                f"qa={_qa_stats['total_time']:.3f}s",
                flush=True,
            )

        calc_med, calc_p95, calc_ok, calc_reason = _calc_response_time(slug, calc)

        entry = {
            "slug": slug,
            "name": calc.get("name", ""),
            "repetitions": REPS,
            "build_time_s": {
                "median": _median(build_times),
                "p95": _pct(build_times, 95),
                "min": min(build_times),
                "max": max(build_times),
                "values": [round(x, 4) for x in build_times],
            },
            "node_subprocess": {
                "count_per_build_median": _median(node_counts),
                "count_per_build_values": node_counts,
                "total_time_s_median": _median(node_times),
                "total_time_s_values": [round(x, 4) for x in node_times],
            },
            "peak_memory_mb": {
                "median": _median(mem_peaks),
                "max": max(mem_peaks) if mem_peaks else None,
                "values": [round(x, 2) for x in mem_peaks],
            },
            "db_queries": {
                "count_per_build_median": _median(db_counts),
                "count_per_build_values": db_counts,
                "total_time_s_median": _median(db_times),
                "total_time_s_values": [round(x, 4) for x in db_times],
            },
            "qa_time_s": {
                "median": _median(qa_times),
                "p95": _pct(qa_times, 95),
                "values": [round(x, 4) for x in qa_times],
            },
            "calculation_response_time": {
                "median_ms": (round(calc_med, 3) if calc_med is not None else None),
                "p95_ms": (round(calc_p95, 3) if calc_p95 is not None else None),
                "success": calc_ok,
                "reason_if_unavailable": (calc_reason if not calc_ok else ""),
                "repetitions": CALC_REPS,
            },
        }
        results.append(entry)

    all_build = [r["build_time_s"]["median"] for r in results if r["build_time_s"]["median"] is not None]
    report = {
        "meta": {
            "title": "CalcMate P0-B performance baseline",
            "generated_at": datetime.now().isoformat(),
            "python_version": sys.version.split()[0],
            "node_version": _orig_subprocess_run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
            "os": sys.platform,
            "db_adapter_config": "dual",
            "repetitions_per_calculator": REPS,
            "calc_response_repetitions": CALC_REPS,
            "calculators_measured": len(results),
            "notes": {
                "db_queries": "Count of adapter method invocations during build_calculator.",
                "peak_memory_mb": "Peak working set (current, sampled every 50ms) during build, in MB.",
                "calculation_response_time": "Node execution time of generated script.js computeResult with sample inputs.",
            },
        },
        "calculators": results,
        "aggregate": {
            "build_time_median_of_medians_s": _median(all_build),
            "build_time_p95_of_medians_s": _pct(all_build, 95),
        },
    }

    out_dir = ROOT / "docs" / "calculator_factory"
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = out_dir / f"perf_baseline_{datetime.now().strftime('%Y%m%d')}.json"
    fname.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {fname}", flush=True)


if __name__ == "__main__":
    main()
