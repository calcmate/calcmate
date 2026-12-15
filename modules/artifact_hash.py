# -*- coding: utf-8 -*-
"""modules/artifact_hash.py — "calcmate-artifact-v1" 산출물 해시 (M4-a, 순수 함수).

CALCMATE-FACTORY-M4A-CALCMATE-ARTIFACT-V1-HASH-IMPLEMENTATION-01

입력: 생성기(modules.app_generator.generate_calculator 등)가 반환한 메모리 dict.
출력: 64자리 소문자 SHA-256 hex.

계약 (사용자 승인):
  - 파일 키는 "index.html"(필수), "style.css"(선택), "script.js"(선택) 세 개뿐이다.
  - 메타데이터 키는 "_formula_valid"(bool), "_formula_msg"(str) 두 개만 인정하며 해시에 넣지 않는다.
  - 그 밖의 키(다른 "_" 접두어 포함)는 오류다.
  - 콘텐츠는 str 이어야 하며 content.encode("utf-8") 바이트를 그대로 쓴다
    (CRLF/LF·BOM·Unicode 정규화·공백 처리 없음).
  - 직렬화:
        b"calcmate-artifact-v1\\n"
        + 파일명 바이트 순서로 정렬한 세 파일 각각에 대해
          b"<name>\\n<present:0|1>\\n<byte_length>\\n<sha256(bytes)>\\n"
    누락 파일은 present=0, byte_length=0, sha256(b"").
    키가 있고 값이 "" 이면 present=1, byte_length=0.
  - 최종 직렬화 바이트 전체의 SHA-256.

이 모듈은 파일·환경 변수·현재 작업 디렉터리에 접근하지 않으며 입력 dict 를 바꾸지 않는다.
어떤 실행 경로(Factory 게이트, Build, Deploy)에도 연결되어 있지 않다.
"""
from __future__ import annotations

import hashlib
from typing import Any, Mapping

CONTRACT_ID = "calcmate-artifact-v1"

REQUIRED_FILE_KEYS = ("index.html",)
OPTIONAL_FILE_KEYS = ("style.css", "script.js")
FILE_KEYS = tuple(sorted(REQUIRED_FILE_KEYS + OPTIONAL_FILE_KEYS, key=lambda k: k.encode("utf-8")))

# 현재 생성기 반환 형식에서 확인된 메타데이터 키와 값 타입
# (app_generator.generate_calculator / _generate_tier2b: _formula_valid=bool, _formula_msg=str)
METADATA_KEY_TYPES = {
    "_formula_valid": bool,
    "_formula_msg": str,
}

_EMPTY_SHA256 = hashlib.sha256(b"").hexdigest()


class ArtifactHashError(ValueError):
    """계약 위반 입력. 조용히 무시하거나 기본값으로 대체하지 않는다."""


def _validate(files: Any) -> None:
    if not isinstance(files, dict):
        raise ArtifactHashError(
            f"{CONTRACT_ID}: input must be a dict of generated files, got {type(files).__name__}")
    for key in files:
        if not isinstance(key, str):
            raise ArtifactHashError(f"{CONTRACT_ID}: key must be str, got {type(key).__name__}: {key!r}")
        if key in FILE_KEYS:
            value = files[key]
            if not isinstance(value, str):
                raise ArtifactHashError(
                    f"{CONTRACT_ID}: content of {key!r} must be str, got {type(value).__name__}")
        elif key in METADATA_KEY_TYPES:
            value = files[key]
            expected = METADATA_KEY_TYPES[key]
            if type(value) is not expected:
                raise ArtifactHashError(
                    f"{CONTRACT_ID}: metadata {key!r} must be {expected.__name__}, "
                    f"got {type(value).__name__}")
        else:
            raise ArtifactHashError(f"{CONTRACT_ID}: unknown key {key!r} (not an allowed file or metadata key)")
    for key in REQUIRED_FILE_KEYS:
        if key not in files:
            raise ArtifactHashError(f"{CONTRACT_ID}: required file {key!r} is missing")


def _encode(name: str, content: str) -> bytes:
    try:
        return content.encode("utf-8")
    except UnicodeEncodeError as e:
        raise ArtifactHashError(f"{CONTRACT_ID}: content of {name!r} is not UTF-8 encodable: {e}") from e


def serialize_artifact(files: Mapping[str, Any]) -> bytes:
    """계약에 따른 직렬화 바이트 (해시 입력). 검증 실패 시 ArtifactHashError."""
    _validate(files)
    parts = [f"{CONTRACT_ID}\n".encode("utf-8")]
    for name in FILE_KEYS:
        if name in files:
            data = _encode(name, files[name])
            present, length, digest = 1, len(data), hashlib.sha256(data).hexdigest()
        else:
            present, length, digest = 0, 0, _EMPTY_SHA256
        parts.append(f"{name}\n{present}\n{length}\n{digest}\n".encode("utf-8"))
    return b"".join(parts)


def compute_artifact_hash(files: Mapping[str, Any]) -> str:
    """calcmate-artifact-v1 해시 (64자리 소문자 SHA-256 hex)."""
    return hashlib.sha256(serialize_artifact(files)).hexdigest()
