# -*- coding: utf-8 -*-
"""
modules.factory.engine.adapters.production_js_adapter — Production JS Engine Adapter

실제 배포된 script.js(window.computeResult)를 Node.js로 실행하는 Production Engine Adapter.
기존 review_center._js_smoke_test와 tests/test_js_engine_expected_parity.py의 검증된 패턴을 재사용.
"""

from __future__ import annotations
import json
import subprocess
import tempfile
import os
import shutil
from pathlib import Path
from typing import Any

from modules.factory.engine import (
    CalculationEngine,
    CalculationContext,
    CalculationResult,
    CalculationStatus,
    FailureCode,
    CalculationError,
)
from modules.factory.semantics import CalculationSemantics


# DOM 스텁 — review_center._js_smoke_test와 tests/test_js_engine_expected_parity.py에서 검증된 것 재사용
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

# 비유한 숫자를 JSON 직렬화 전에 마킹해 null과 구분 — test_js_engine_expected_parity.py 패턴 재사용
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
      __results.push({"ok": true, "returned_null": false, "out": __clean});
    }
  } catch (e) {
    __results.push({"ok": false, "error": String(e && e.stack ? e.stack : e).slice(0, 400)});
  }
}
process.stdout.write("__CQ02_BEGIN__" + JSON.stringify(__results) + "__CQ02_END__");
"""


class ProductionJSAdapter(CalculationEngine):
    """실제 배포된 script.js를 Node.js에서 실행하는 Production Engine Adapter."""

    def __init__(self, script_path: str | None = None):
        """
        Args:
            script_path: script.js 파일 경로. None이면 calculator_id로 기본 경로 추론.
        """
        self._script_path = script_path
        self._script_content: str | None = None

    @property
    def engine_name(self) -> str:
        return "production-js"

    @property
    def engine_version(self) -> str:
        return "deployed-snapshot"

    def get_supported_features(self) -> list[str]:
        return ["amortization", "variable_rate", "computeResult"]

    def _load_script(self, calculator_id: str) -> str:
        """script.js 로드 및 캐시."""
        if self._script_content is not None:
            return self._script_content

        if self._script_path:
            path = Path(self._script_path)
        else:
            # 기본 경로: data/workspace/_site/{calculator_id}/script.js (프로젝트 루트 기준)
            root = Path(__file__).resolve().parent.parent.parent.parent.parent
            path = root / "data" / "workspace" / "_site" / calculator_id / "script.js"

        if not path.is_file():
            raise FileNotFoundError(f"Production script.js not found: {path}")

        self._script_content = path.read_text(encoding="utf-8")
        return self._script_content

    def _run_node(self, harness: str) -> str:
        """Node.js로 하네스 실행하고 stdout 반환."""
        node = shutil.which("node")
        if not node:
            raise RuntimeError("Node.js not found in PATH")

        fd, tmp_path = tempfile.mkstemp(suffix=".js", prefix="prod_js_")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(harness)
            r = subprocess.run(
                [node, tmp_path],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
        except subprocess.TimeoutExpired as e:
            raise RuntimeError(f"Node.js execution timeout: {e}")
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

        if r.returncode != 0:
            raise RuntimeError(f"Node.js exited with code {r.returncode}: {r.stderr.strip()[:500]}")

        return r.stdout

    def _parse_results(self, stdout: str, expected_count: int) -> list[dict]:
        """실행 결과 파싱."""
        start = stdout.find("__CQ02_BEGIN__")
        end = stdout.find("__CQ02_END__")
        if start < 0 or end < 0:
            raise ValueError(f"Result markers not found in stdout: {stdout.strip()[:300]}")

        try:
            results = json.loads(stdout[start + len("__CQ02_BEGIN__"):end])
        except json.JSONDecodeError as e:
            raise ValueError(f"Result JSON parse failed: {e}")

        if len(results) != expected_count:
            raise ValueError(f"Result count mismatch: got {len(results)}, expected {expected_count}")

        return results

    def _convert_to_calculation_result(self, result: dict, case_inputs: dict) -> CalculationResult:
        """단일 케이스 실행 결과를 CalculationResult로 변환."""
        import time
        start_time = time.perf_counter()

        if not result.get("ok"):
            error_msg = result.get("error", "Unknown JS error")
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                outputs={},
                schedule=[],
                diagnostics=[f"JS exception: {error_msg}"],
                parameters_used={k: str(v) for k, v in case_inputs.items()},
                evidence_used=[],
                engine_version=self.engine_version,
                semantics_version="1.0.0",
                execution_time_ms=(time.perf_counter() - start_time) * 1000,
                errors=[CalculationError(
                    code=FailureCode.CALCULATION_ERROR,
                    user_message="JavaScript 실행 중 오류 발생",
                    diagnostic=error_msg,
                )],
            )

        if result.get("returned_null"):
            return CalculationResult(
                status=CalculationStatus.FAILURE,
                outputs={},
                schedule=[],
                diagnostics=["window.computeResult returned null"],
                parameters_used={k: str(v) for k, v in case_inputs.items()},
                evidence_used=[],
                engine_version=self.engine_version,
                semantics_version="1.0.0",
                execution_time_ms=(time.perf_counter() - start_time) * 1000,
                errors=[CalculationError(
                    code=FailureCode.CALCULATION_ERROR,
                    user_message="계산 결과가 null입니다",
                    diagnostic="window.computeResult returned null",
                )],
            )

        out = result.get("out") or {}
        outputs = {}
        errors = []

        # 필수 필드 검증 (monthly_payment, total_payment, total_interest)
        required_fields = ["monthly_payment", "total_payment", "total_interest"]
        for field in required_fields:
            if field not in out:
                errors.append(CalculationError(
                    code=FailureCode.MISSING_PARAMETER,
                    user_message=f"필수 출력 필드 누락: {field}",
                    diagnostic=f"Required output field '{field}' missing from JS result",
                    field_name=field,
                ))
                continue

            v = out[field]
            if isinstance(v, dict) and "__nonfinite__" in v:
                errors.append(CalculationError(
                    code=FailureCode.OVERFLOW,
                    user_message=f"출력 값이 유한하지 않음: {field} = {v['__nonfinite__']}",
                    diagnostic=f"Non-finite value for '{field}': {v['__nonfinite__']}",
                    field_name=field,
                ))
                continue

            if v is None:
                errors.append(CalculationError(
                    code=FailureCode.MISSING_PARAMETER,
                    user_message=f"출력 값이 null: {field}",
                    diagnostic=f"Null value for '{field}'",
                    field_name=field,
                ))
                continue

            if isinstance(v, bool) or not isinstance(v, (int, float)):
                errors.append(CalculationError(
                    code=FailureCode.INVALID_INPUT,
                    user_message=f"출력 값이 숫자가 아님: {field} = {v!r}",
                    diagnostic=f"Non-numeric value for '{field}': {type(v).__name__}",
                    field_name=field,
                ))
                continue

            outputs[field] = float(v)

        status = CalculationStatus.SUCCESS if not errors else CalculationStatus.FAILURE

        return CalculationResult(
            status=status,
            outputs=outputs,
            schedule=[],
            diagnostics=["Production JS (window.computeResult) executed via Node.js"],
            parameters_used={k: str(v) for k, v in case_inputs.items()},
            evidence_used=[],
            engine_version=self.engine_version,
            semantics_version="1.0.0",
            execution_time_ms=(time.perf_counter() - start_time) * 1000,
            errors=errors,
        )

    def validate_inputs(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
    ) -> tuple[bool, list[CalculationError]]:
        """입력값 사전 검증 — Production JS는 런타임에서 검증하므로 기본 필수 필드만 확인."""
        errors = []
        required = ["principal", "annual_rate"]
        has_term = "term_months" in inputs or "term_years" in inputs

        for field in required:
            if field not in inputs:
                errors.append(CalculationError(
                    code=FailureCode.MISSING_PARAMETER,
                    user_message=f"필수 입력값 누락: {field}",
                    diagnostic=f"Missing required input: {field}",
                    field_name=field,
                ))

        if not has_term:
            errors.append(CalculationError(
                code=FailureCode.MISSING_PARAMETER,
                user_message="대출 기간 필수 (term_months 또는 term_years)",
                diagnostic="Missing term_months or term_years",
                field_name="term_months",
            ))

        return len(errors) == 0, errors

    def calculate(
        self,
        semantics: CalculationSemantics,
        inputs: dict[str, Any],
        context: CalculationContext,
        parameters: dict[str, Any],
        evidence: dict[str, Any],
    ) -> CalculationResult:
        """단일 케이스 계산 실행 — parity 테스트용으로는 배치 실행을 권장하지만 인터페이스 준수를 위해 단일 실행 지원."""
        return self.calculate_batch(semantics, [inputs], context, parameters, evidence)[0]

    def calculate_batch(
        self,
        semantics: CalculationSemantics,
        inputs_list: list[dict[str, Any]],
        context: CalculationContext,
        parameters: dict[str, Any],
        evidence: dict[str, Any],
    ) -> list[CalculationResult]:
        """여러 케이스를 한 번의 Node.js 실행으로 처리 (권장 방식)."""
        calculator_id = getattr(semantics, "calculator_id", "loan-repayment-calculator")
        script_content = self._load_script(calculator_id)

        # 하네스 구성
        harness = _DOM_STUB + "\n" + script_content + "\n" + (_RUNNER_TEMPLATE % json.dumps(inputs_list, ensure_ascii=False))

        # Node.js 실행
        stdout = self._run_node(harness)

        # 결과 파싱
        results = self._parse_results(stdout, len(inputs_list))

        # 각 결과를 CalculationResult로 변환
        return [self._convert_to_calculation_result(res, inp) for res, inp in zip(results, inputs_list)]


def register_production_js_adapter():
    """EngineFactory에 ProductionJSAdapter 등록."""
    from modules.factory.engine import EngineFactory
    EngineFactory.register_adapter("production-js", ProductionJSAdapter)


if __name__ == "__main__":
    # 간단 테스트
    adapter = ProductionJSAdapter()
    print(f"Engine: {adapter.engine_name} v{adapter.engine_version}")
    print(f"Features: {adapter.get_supported_features()}")

    from modules.factory.semantics import CalculationSemantics
    from modules.factory.engine import CalculationContext

    sem = CalculationSemantics(calculator_id="loan-repayment-calculator", version="1.0.0")
    ctx = CalculationContext()

    # GT7 입력
    inputs = {
        "principal": 100000000,
        "annual_rate": 1000.0,
        "term_years": 30,
    }

    valid, errors = adapter.validate_inputs(sem, inputs)
    print(f"Validation: {valid}, errors: {errors}")

    if valid:
        result = adapter.calculate(sem, inputs, ctx, {}, {})
        print(f"Status: {result.status}")
        print(f"Outputs: {result.outputs}")
        print(f"Errors: {result.errors}")
        print(f"Diagnostics: {result.diagnostics}")