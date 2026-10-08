# -*- coding: utf-8 -*-
"""
Ground Truth JSON Schema (Draft 7)
"""

CASE_SCHEMA = {
    "type": "object",
    "required": ["case_id", "calculator_id", "inputs", "expected_outputs", "source", "tolerance", "effective_from"],
    "properties": {
        "case_id": {"type": "string", "minLength": 1},
        "calculator_id": {"type": "string", "minLength": 1},
        "inputs": {"type": "object", "minProperties": 1},
        "expected_outputs": {"type": "object", "minProperties": 1},
        "source": {"type": "string", "enum": ["OFFICIAL_EXAMPLE", "OFFICIAL_TABLE", "VERIFIED_CALCULATOR", "MATHEMATICAL_KNOWN_VALUE", "BENCHMARK"]},
        "source_reference": {"type": "string"},
        "evidence_ref": {"type": ["string", "null"]},
        "tolerance": {"type": "number", "minimum": 0},
        "effective_from": {"type": "string", "format": "date"},
        "effective_to": {"type": ["string", "null"], "format": "date"},
        "semantic_class": {"type": ["string", "null"]},
        "tolerance_interest": {"type": ["number", "null"]},
        "tolerance_total_payment": {"type": ["number", "null"]},
    },
    "additionalProperties": True
}

SUITE_SCHEMA = {
    "type": "object",
    "required": ["suite_id", "calculator_id", "version", "status", "created_at", "updated_at", "cases"],
    "properties": {
        "suite_id": {"type": "string", "minLength": 1},
        "calculator_id": {"type": "string", "minLength": 1},
        "version": {"type": "string", "pattern": "^v\\d+(\\.\\d+)?$"},
        "spec_version": {"type": "string"},
        "status": {"type": "string", "enum": ["DRAFT", "RELEASED", "DEPRECATED"]},
        "created_at": {"type": "string", "format": "date-time"},
        "updated_at": {"type": "string", "format": "date-time"},
        "cases": {
            "type": "array",
            "items": CASE_SCHEMA
        }
    },
    "additionalProperties": True
}

SUITE_FILENAME_PATTERN = r"^v\d+(\.\d+)?\.json$"

VALID_STATUSES = ["DRAFT", "RELEASED", "DEPRECATED"]

VALID_SOURCES = ["OFFICIAL_EXAMPLE", "OFFICIAL_TABLE", "VERIFIED_CALCULATOR", "MATHEMATICAL_KNOWN_VALUE", "BENCHMARK"]