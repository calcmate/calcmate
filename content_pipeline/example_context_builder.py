# -*- coding: utf-8 -*-
"""example_context_builder.py — 계산기 결과를 콘텐츠 생성용 데이터로 변환

S6-1: 스키마를 content/calculator/example_builder.py와 같은
{"verified_examples": [...], "facts": [...]} 구조로 맞춘다.
"""


class ExampleContextBuilder:
    def build(self, calculator_id: str, inputs: dict | None = None, result: dict | None = None) -> dict:
        """계산기 결과를 콘텐츠 생성용 JSON 구조로 빌드합니다.

        inputs/result를 주지 않으면 운영 example_builder(content.calculator.example_builder)로
        계산 예시를 만든다. provider가 없는 계산기면 빈 dict를 반환한다.
        """
        if inputs is None and result is None:
            from content.calculator.example_builder import build_example_context
            return build_example_context({"slug": calculator_id}) or {}
        return {
            "verified_examples": [{"inputs": inputs, "result": result}],
            "facts": [],
        }
