# -*- coding: utf-8 -*-
"""tests/test_integrity_snapshot_tool.py — scripts/test_integrity_snapshot.py 단위 테스트.

CALCMATE-CALCULATOR-QUALITY-R45. R44의 D1(targets 구조·타입 검증, 검증 중 예외의 명시적 실패 처리)과
D2(pre_ref 구조 검증, verify 비교 예외의 INVALID 처리) 및 정상 경로 계약을 검증한다.

격리 원칙:
  - 도구 모듈은 파일 경로로 직접 로드한다(모듈 수준에는 상수·경로 계산만 있고 파일 읽기는 없다).
  - 모든 테스트는 도구의 REPO_ROOT를 tmp_path 아래 가짜 저장소 루트로 바꾼 뒤에만 도구 함수를 호출한다.
    바뀌지 않았으면 fixture가 즉시 실패해 실제 저장소의 운영 파일을 읽지 않는다.
  - 결과 디렉터리도 tmp_path 아래(가짜 저장소 밖)에 둔다. 운영 결과 디렉터리·운영 파일·네트워크 미접촉.
  - 도구가 읽는 실제 파일은 도구 자신의 소스(도구 소스 해시 계산용)뿐이다.
"""
import argparse
import importlib.util
import json
from pathlib import Path

import pytest

_REAL_REPO_ROOT = Path(__file__).resolve().parent.parent
_TOOL_PATH = _REAL_REPO_ROOT / "scripts" / "test_integrity_snapshot.py"


@pytest.fixture
def tool(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("_calcmate_integrity_tool_under_test", _TOOL_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    fake_root = (tmp_path / "fake_repo").resolve()
    _populate_fake_repo(module, fake_root)
    monkeypatch.setattr(module, "REPO_ROOT", fake_root)
    # 안전장치: 가짜 루트로 바뀌지 않았거나 실제 저장소 안을 가리키면 어떤 도구 함수도 부르지 않는다.
    assert module.REPO_ROOT == fake_root
    assert module.REPO_ROOT != _REAL_REPO_ROOT and _REAL_REPO_ROOT not in module.REPO_ROOT.parents
    return module


def _populate_fake_repo(module, root: Path):
    for i, rel in enumerate(module.TARGET_FILES):
        if rel == "data/calcmate.db":
            continue                                   # 'absent' 상태도 정상 계약에 포함되는지 확인용
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(f"fake-content-{i}".encode("utf-8"))
    (root / "config" / "config.yaml").write_text(f"_root: {root.as_posix()}\n", encoding="utf-8")
    for rel in module.TARGET_DIRS:
        d = root / rel
        d.mkdir(parents=True, exist_ok=True)
        (d / "fake.txt").write_text("x", encoding="utf-8")


@pytest.fixture
def results_dir(tmp_path):
    d = (tmp_path / "integrity_results").resolve()
    d.mkdir()
    return d


def _valid_doc(tool, phase="pre", run_id="RUN-1"):
    doc = tool._snapshot(run_id, phase)
    if phase == "post":
        doc["pre_ref"] = {"sha256": "a" * 64}
    doc["self_sha256"] = tool.self_sha256(doc)
    return doc


def _resign(tool, doc):
    doc["self_sha256"] = tool.self_sha256(doc)
    return doc


def _errors_text(errors) -> str:
    return "\n".join(errors)


# ── 7. 정상 경로: 기존 검증 계약 유지 ─────────────────────────────────

def test_valid_pre_document_passes(tool):
    doc = _valid_doc(tool)
    assert doc["result"] == "complete"
    assert tool.validate(doc, phase="pre", run_id="RUN-1") == []
    statuses = {t["path"]: t["status"] for t in doc["targets"]}
    assert statuses["data/calcmate.db"] == "absent"


def test_tampered_field_after_signing_is_rejected(tool):
    doc = _valid_doc(tool)
    doc["host"] = "someone-else"
    assert "self_sha256 불일치" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_wrong_run_id_is_rejected(tool):
    doc = _valid_doc(tool)
    assert "run_id 불일치" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-2"))


def test_wrong_phase_is_rejected(tool):
    doc = _valid_doc(tool, phase="post")                # pre_ref가 있어 필수 필드 검사는 통과한다
    assert "phase 불일치" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_full_flow_no_change(tool, results_dir):
    run_id, pre, post = _run_pre_post(tool, results_dir)
    code, verdict = _run_verify(tool, results_dir, run_id, pre, post)
    assert code == 0
    assert verdict["verdict"] == "NO_CHANGE"
    assert verdict["changed_targets"] == [] and verdict["reasons"] == []


def test_full_flow_detects_changed_file(tool, results_dir):
    run_id = _run_pre(tool, results_dir)
    (tool.REPO_ROOT / "data" / "sync" / "pending_sync.json").write_bytes(b"changed")
    post = _run_post(tool, results_dir, run_id)
    pre = json.loads((results_dir / run_id / "pre.json").read_text(encoding="utf-8"))
    code, verdict = _run_verify(tool, results_dir, run_id, pre, post)
    assert code == 2
    assert verdict["verdict"] == "CHANGED"
    assert verdict["changed_targets"] == ["data/sync/pending_sync.json"]


# ── 1. targets가 목록이 아닌 경우 ────────────────────────────────────

@pytest.mark.parametrize("bad_targets", [None, "not-a-list", {"path": "x"}])
def test_targets_not_a_list_is_rejected(tool, bad_targets):
    doc = _resign(tool, {**_valid_doc(tool), "targets": bad_targets})
    errors = tool.validate(doc, phase="pre", run_id="RUN-1")
    assert "targets가 목록이 아님" in _errors_text(errors)


@pytest.mark.parametrize("bad_targets", [None, "not-a-list", {"path": "x"}])
def test_targets_not_a_list_is_rejected_via_file(tool, tmp_path, bad_targets):
    doc = _resign(tool, {**_valid_doc(tool), "targets": bad_targets})
    path = tmp_path / "pre.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    loaded, errors = tool.load_and_validate(path, phase="pre", run_id="RUN-1")
    assert loaded is None
    assert errors


# ── 2. targets 항목 타입·필드 오류 ────────────────────────────────────

def _with_target(tool, index, value):
    doc = _valid_doc(tool)
    doc["targets"][index] = value
    return _resign(tool, doc)


def test_target_item_not_an_object_is_rejected(tool):
    doc = _with_target(tool, 0, "data/blog_auto.db")
    assert "targets[0]가 객체가 아님" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_target_path_not_a_string_is_rejected(tool):
    doc = _valid_doc(tool)
    doc["targets"][0]["path"] = 123
    _resign(tool, doc)
    assert "targets[0].path가 문자열이 아님" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_target_kind_mismatch_is_rejected(tool):
    doc = _valid_doc(tool)
    doc["targets"][0]["kind"] = "dir"                  # data/blog_auto.db는 file이어야 한다
    _resign(tool, doc)
    assert "kind 불일치" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_target_unknown_status_is_rejected(tool):
    doc = _valid_doc(tool)
    doc["targets"][0]["status"] = "maybe"
    _resign(tool, doc)
    assert "status 값 오류" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_target_error_status_is_still_rejected(tool):
    doc = _valid_doc(tool)
    doc["targets"][0] = {"path": doc["targets"][0]["path"], "kind": "file", "algo": "sha256",
                         "status": "error", "error": "PermissionError"}
    _resign(tool, doc)
    assert "대상 읽기 실패" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


# ── 3. SHA-256 형식 오류 ─────────────────────────────────────────────

@pytest.mark.parametrize("bad_hash", ["abc", "A" * 64, "g" * 64, 12345, None])
def test_target_sha256_format_is_rejected(tool, bad_hash):
    doc = _valid_doc(tool)
    doc["targets"][0]["sha256"] = bad_hash
    _resign(tool, doc)
    assert "sha256 형식 오류" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_dir_digest_format_is_rejected(tool):
    doc = _valid_doc(tool)
    index = next(i for i, t in enumerate(doc["targets"]) if t["kind"] == "dir")
    doc["targets"][index]["digest"] = "short"
    _resign(tool, doc)
    assert "digest 형식 오류" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


def test_self_sha256_format_is_rejected(tool):
    doc = _valid_doc(tool)
    doc["self_sha256"] = "not-a-hash"
    assert "self_sha256 형식 오류" in _errors_text(tool.validate(doc, phase="pre", run_id="RUN-1"))


# ── 4. pre_ref 구조 오류(post) ────────────────────────────────────────

@pytest.mark.parametrize("bad_pre_ref", [None, "a" * 64, ["a" * 64], {"sha256": "short"}, {}])
def test_post_pre_ref_structure_is_rejected(tool, bad_pre_ref):
    doc = _valid_doc(tool, phase="post")
    doc["pre_ref"] = bad_pre_ref
    _resign(tool, doc)
    assert "pre_ref가" in _errors_text(tool.validate(doc, phase="post", run_id="RUN-1"))


def test_post_without_pre_ref_is_rejected(tool):
    doc = _valid_doc(tool, phase="post")
    del doc["pre_ref"]
    _resign(tool, doc)
    assert "pre_ref" in _errors_text(tool.validate(doc, phase="post", run_id="RUN-1"))


# ── 5. 검증 중 예외는 성공이 아니다 ───────────────────────────────────

def test_exception_during_validation_is_reported_not_success(tool, tmp_path, monkeypatch):
    path = tmp_path / "pre.json"
    path.write_text(json.dumps(_valid_doc(tool)), encoding="utf-8")

    def _boom(*args, **kwargs):
        raise RuntimeError("simulated validator crash")
    monkeypatch.setattr(tool, "validate", _boom)

    loaded, errors = tool.load_and_validate(path, phase="pre", run_id="RUN-1")
    assert loaded is None
    assert "검증 중 예외" in _errors_text(errors)


def test_unparseable_json_is_reported(tool, tmp_path):
    path = tmp_path / "pre.json"
    path.write_text("{not json", encoding="utf-8")
    loaded, errors = tool.load_and_validate(path, phase="pre", run_id="RUN-1")
    assert loaded is None and "읽기/파싱 실패" in _errors_text(errors)


def test_missing_file_is_reported(tool, tmp_path):
    loaded, errors = tool.load_and_validate(tmp_path / "absent.json", phase="pre", run_id="RUN-1")
    assert loaded is None and "없음" in _errors_text(errors)


# ── 6. verify 비교 오류 → INVALID ────────────────────────────────────

def test_verify_comparison_exception_yields_invalid(tool, results_dir, monkeypatch):
    run_id, pre, post = _run_pre_post(tool, results_dir)

    # verify의 pre/post 로드는 max_age_min 없이 validate()를 부르므로 timedelta를 쓰지 않는다 —
    # timedelta 실패는 비교 단계(세션 만료 계산)에서만 일어나, 바깥 except가 INVALID로 기록해야 한다.
    def _boom(*args, **kwargs):
        raise RuntimeError("simulated comparison crash")
    monkeypatch.setattr(tool, "timedelta", _boom)

    code, verdict = _run_verify(tool, results_dir, run_id, pre, post)
    assert code == 2
    assert verdict["verdict"] == "INVALID"
    assert "verify 비교 중 예외" in _errors_text(verdict["reasons"])


def test_verify_with_corrupted_pre_ref_yields_invalid(tool, results_dir):
    run_id, pre, post = _run_pre_post(tool, results_dir)
    post_path = results_dir / run_id / "post.json"
    doc = json.loads(post_path.read_text(encoding="utf-8"))
    doc["pre_ref"] = "not-an-object"
    post_path.write_text(json.dumps(_resign(tool, doc)), encoding="utf-8")

    code, verdict = _run_verify(tool, results_dir, run_id, pre, post)
    assert code == 2
    assert verdict["verdict"] == "INVALID"


def test_verify_refuses_to_overwrite_existing_verdict(tool, results_dir):
    run_id, pre, post = _run_pre_post(tool, results_dir)
    _run_verify(tool, results_dir, run_id, pre, post)
    with pytest.raises(SystemExit):
        _run_verify(tool, results_dir, run_id, pre, post)


# ── 도구 실행 helper(가짜 루트·tmp 결과 디렉터리 전용) ─────────────────

def _run_pre(tool, results_dir) -> str:
    assert tool.cmd_pre(argparse.Namespace(results_dir=str(results_dir))) == 0
    run_ids = [p.name for p in results_dir.iterdir() if p.is_dir()]
    assert len(run_ids) == 1
    return run_ids[0]


def _run_post(tool, results_dir, run_id) -> dict:
    assert tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id,
                                            max_age_min=60)) == 0
    return json.loads((results_dir / run_id / "post.json").read_text(encoding="utf-8"))


def _run_pre_post(tool, results_dir):
    run_id = _run_pre(tool, results_dir)
    post = _run_post(tool, results_dir, run_id)
    pre = json.loads((results_dir / run_id / "pre.json").read_text(encoding="utf-8"))
    return run_id, pre, post


def _run_verify(tool, results_dir, run_id, pre, post):
    # 세션 시각은 pre 완료 시각과 post 시작 시각 사이로 둔다(같은 초도 허용되는 ≤ 비교).
    code = tool.cmd_verify(argparse.Namespace(
        results_dir=str(results_dir), run_id=run_id, max_age_min=60,
        session_start=pre["completed_at"], session_end=post["started_at"], pytest_exitstatus=0))
    verdict = json.loads((results_dir / run_id / "verdict.json").read_text(encoding="utf-8"))
    return code, verdict


# ── R54: R51 run_id 경로 격리(containment) 거부 사례 ─────────────────────
# 모든 경로는 tmp_path 아래다. "외부" 목표도 tmp_path/outside이며 운영 저장소 경로를 쓰지 않는다.
# symlink를 만들 수 없는 환경(Windows 권한 등)에서는 해당 사례만 SKIP한다 — SKIP은 검증되지 않음이며 PASS가 아니다.

_VALID_RID = "20261011T000000Z-" + "0123456789abcdef" * 2

_MALFORMED_RUN_IDS = [
    "",
    "20261011T000000Z-" + "a" * 31,                  # hex 31자리
    "20261011T000000Z-" + "a" * 33,                  # hex 33자리
    "20261011T000000Z-" + "A" * 32,                  # 대문자 hex
    "2026-10-11T000000Z-" + "a" * 32,                # 날짜 형식 오류
    "20261011T000000Z" + "a" * 32,                   # 구분 하이픈 없음
    "20261011T000000-" + "a" * 32,                   # Z 없음
    None,
    123,
]

_PATH_LIKE_RUN_IDS = [
    "C:\\outside",
    "/outside",
    "\\\\server\\share\\outside",
    "a/b",
    "a\\b",
    _VALID_RID + "/x",
    _VALID_RID + "\\x",
    "..",
    "../outside",
    "..\\..\\outside",
    _VALID_RID + "/..",
    "./" + _VALID_RID,
]


def _symlink_or_skip(link: Path, target: Path, is_dir: bool):
    import os
    try:
        os.symlink(target, link, target_is_directory=is_dir)
    except (OSError, NotImplementedError) as e:
        pytest.skip(f"symlink 생성 불가 — 이 사례는 검증되지 않음(PASS 아님): {type(e).__name__}: {e}")


@pytest.fixture
def outside_dir(tmp_path):
    d = (tmp_path / "outside").resolve()
    d.mkdir()
    return d


def test_valid_run_id_is_contained_without_creating_anything(tool, results_dir):
    assert tool.is_valid_run_id(_VALID_RID)
    run_dir = tool.contained_run_dir(results_dir, _VALID_RID)
    assert run_dir == (results_dir / _VALID_RID).resolve()
    assert tool.contained_result_file(results_dir, _VALID_RID, "pre.json") == run_dir / "pre.json"
    assert not run_dir.exists()                       # 경로 계산만 하고 만들지 않는다


@pytest.mark.parametrize("bad", _MALFORMED_RUN_IDS)
def test_malformed_run_id_is_rejected(tool, results_dir, bad):
    assert not tool.is_valid_run_id(bad)
    with pytest.raises(ValueError, match="run_id 형식 오류"):
        tool.contained_run_dir(results_dir, bad)
    with pytest.raises(ValueError, match="run_id 형식 오류"):
        tool.contained_result_file(results_dir, bad, "pre.json")
    assert list(results_dir.iterdir()) == []


@pytest.mark.parametrize("bad", _PATH_LIKE_RUN_IDS)
def test_path_like_run_id_is_rejected_before_join(tool, results_dir, outside_dir, bad):
    assert not tool.is_valid_run_id(bad)
    with pytest.raises(ValueError, match="run_id 형식 오류"):
        tool.contained_run_dir(results_dir, bad)
    with pytest.raises(ValueError, match="run_id 형식 오류"):
        tool.contained_result_file(results_dir, bad, "post.json")
    assert list(results_dir.iterdir()) == []
    assert list(outside_dir.iterdir()) == []


def test_absolute_outside_path_as_run_id_is_rejected(tool, results_dir, outside_dir):
    with pytest.raises(ValueError, match="run_id 형식 오류"):
        tool.contained_result_file(results_dir, str(outside_dir), "verdict.json")
    assert list(outside_dir.iterdir()) == []


@pytest.mark.parametrize("name", ["secrets.json", "../pre.json", "PRE.json", "pre.json/..", "", "verdict.json.bak"])
def test_disallowed_result_file_name_is_rejected(tool, results_dir, name):
    with pytest.raises(ValueError, match="허용되지 않은 결과 파일 이름"):
        tool.contained_result_file(results_dir, _VALID_RID, name)
    assert list(results_dir.iterdir()) == []


def test_run_dir_symlink_escape_is_rejected(tool, results_dir, outside_dir):
    _symlink_or_skip(results_dir / _VALID_RID, outside_dir, is_dir=True)
    with pytest.raises(ValueError, match="벗어남"):
        tool.contained_run_dir(results_dir, _VALID_RID)
    with pytest.raises(SystemExit):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60))
    with pytest.raises(SystemExit):
        tool.cmd_verify(argparse.Namespace(
            results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60,
            session_start="2026-10-11T00:00:00+00:00", session_end="2026-10-11T00:00:00+00:00",
            pytest_exitstatus=0))
    assert list(outside_dir.iterdir()) == []          # 외부 목표에 post·verdict가 생기지 않는다


def test_run_dir_junction_escape_is_rejected(tool, results_dir, outside_dir):
    """R56: Windows junction(디렉터리 reparse point, 생성에 관리자 권한 불필요)으로 run 디렉터리가 결과
    디렉터리 밖을 가리키는 경우. 디렉터리 경계 이탈에 대해서만 symlink 사례와 같은 주장을 입증한다
    (파일 symlink 사례는 junction으로 대체할 수 없다)."""
    import os
    import sys
    if sys.platform != "win32":
        pytest.skip("junction은 Windows 전용 — 이 사례는 검증되지 않음(PASS 아님)")
    try:
        import _winapi
        create_junction = _winapi.CreateJunction
    except (ImportError, AttributeError) as e:
        pytest.skip(f"junction 생성 API 없음 — 검증되지 않음(PASS 아님): {e}")
    link = results_dir / _VALID_RID
    try:
        create_junction(str(outside_dir), str(link))
    except OSError as e:
        pytest.skip(f"junction 생성 불가 — 검증되지 않음(PASS 아님): {type(e).__name__}: {e}")
    try:
        assert link.resolve() == outside_dir          # 전제: junction이 실제로 외부 디렉터리로 해석된다
        with pytest.raises(ValueError, match="벗어남"):
            tool.contained_run_dir(results_dir, _VALID_RID)
        with pytest.raises(SystemExit):
            tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60))
        with pytest.raises(SystemExit):
            tool.cmd_verify(argparse.Namespace(
                results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60,
                session_start="2026-10-11T00:00:00+00:00", session_end="2026-10-11T00:00:00+00:00",
                pytest_exitstatus=0))
        assert list(outside_dir.iterdir()) == []
    finally:
        os.rmdir(link)                                # junction만 제거한다(목표 디렉터리는 남는다)
    assert not link.exists()
    assert outside_dir.is_dir()


@pytest.mark.parametrize("name", ["pre.json", "post.json", "verdict.json"])
def test_result_file_symlink_escape_is_rejected(tool, results_dir, outside_dir, name):
    target = outside_dir / "target.json"
    target.write_bytes(b"outside-original")
    run_dir = results_dir / _VALID_RID
    run_dir.mkdir()
    _symlink_or_skip(run_dir / name, target, is_dir=False)
    with pytest.raises(ValueError, match="run 디렉터리 밖"):
        tool.contained_result_file(results_dir, _VALID_RID, name)
    with pytest.raises(SystemExit):
        tool.cmd_verify(argparse.Namespace(
            results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60,
            session_start="2026-10-11T00:00:00+00:00", session_end="2026-10-11T00:00:00+00:00",
            pytest_exitstatus=0))
    assert target.read_bytes() == b"outside-original"
    assert sorted(p.name for p in outside_dir.iterdir()) == ["target.json"]


def test_existing_post_is_not_overwritten(tool, results_dir):
    run_id = _run_pre(tool, results_dir)
    post_path = results_dir / run_id / "post.json"
    post_path.write_bytes(b"pre-existing-post")
    with pytest.raises(SystemExit):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    assert post_path.read_bytes() == b"pre-existing-post"


# 래퍼·tests/conftest 진입점: 형식이 틀린 run_id는 결과 디렉터리와 결합되기 전에 오류로 거부되어야 한다.
_ENTRYPOINT_BAD_RUN_IDS = [
    "../escape",
    "..\\..\\escape",
    "C:\\escape",
    "/escape",
    _VALID_RID + "/x",
    "20261011T000000Z-" + "A" * 32,
]


def _set_external_env(monkeypatch, results_dir, run_id):
    monkeypatch.setenv("CALCMATE_TEST_INTEGRITY_MODE", "external")
    monkeypatch.setenv("CALCMATE_TEST_RUN_ID", run_id)
    monkeypatch.setenv("CALCMATE_TEST_INTEGRITY_DIR", str(results_dir))
    monkeypatch.setenv("CALCMATE_TEST_PRE_MAX_AGE_MIN", "60")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    monkeypatch.delenv("PYTEST_PLUGINS", raising=False)


def _load_external_runner():
    path = _REAL_REPO_ROOT / "scripts" / "run_external_integrity_tests.py"
    spec = importlib.util.spec_from_file_location("_calcmate_external_runner_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)                   # 모듈 수준에는 상수 정의만 있다(실행 부수효과 없음)
    return module


@pytest.mark.parametrize("bad", _ENTRYPOINT_BAD_RUN_IDS)
def test_external_runner_rejects_malformed_run_id(tool, results_dir, outside_dir, monkeypatch, bad):
    runner = _load_external_runner()
    _set_external_env(monkeypatch, results_dir, bad)
    errors = runner._environment_errors(tool)
    assert any("run_id 형식 오류" in e for e in errors), errors
    assert list(results_dir.iterdir()) == []
    assert list(outside_dir.iterdir()) == []


def _isolated_load_external_pre():
    """R56: tests/conftest.py를 import하지 않고 _load_external_pre()를 검증하기 위한 로더.

    conftest를 import하면 모듈 수준 코드(운영 config.yaml의 _root 읽기, 운영 로그 FileHandler 생성)가
    실행되므로, 소스를 AST로 읽어 _load_external_pre와 그 의존 정의(_resolve, _FINGERPRINT_FILES,
    _FINGERPRINT_DIRS — 상수 튜플)만 꺼내 격리된 네임스페이스에서 실행한다. 함수 본문은 conftest 소스
    그대로이며, 모듈 수준 전역(os, Path, _REPO_ROOT)은 conftest와 같은 값으로 주입한다."""
    import ast
    import os
    src_path = (_REAL_REPO_ROOT / "tests" / "conftest.py").resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"), str(src_path))
    wanted_funcs = {"_resolve", "_load_external_pre"}
    wanted_assigns = {"_FINGERPRINT_FILES", "_FINGERPRINT_DIRS"}
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted_funcs:
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in wanted_assigns for t in node.targets):
            assert all(isinstance(e, ast.Constant) for e in node.value.elts)   # 상수 튜플만 실행한다
            nodes.append(node)
    found = ({n.name for n in nodes if isinstance(n, ast.FunctionDef)}
             | {t.id for n in nodes if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)})
    assert found == wanted_funcs | wanted_assigns, found
    namespace = {"__name__": "_isolated_tests_conftest_subset", "os": os, "Path": Path,
                 "_REPO_ROOT": _REAL_REPO_ROOT.resolve()}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(src_path), "exec"), namespace)
    return namespace["_load_external_pre"]


@pytest.mark.parametrize("bad", _ENTRYPOINT_BAD_RUN_IDS)
def test_conftest_load_external_pre_rejects_malformed_run_id(results_dir, outside_dir, monkeypatch, bad):
    load_external_pre = _isolated_load_external_pre()
    _set_external_env(monkeypatch, results_dir, bad)
    pre, run_id, integrity_dir, errors = load_external_pre()
    assert pre is None
    assert any("run_id 형식 오류" in e for e in errors), errors
    assert list(results_dir.iterdir()) == []
    assert list(outside_dir.iterdir()) == []


# ── R57: hardlink / TOCTOU / OSError fail-closed ─────────────────────────
# 모든 경로는 tmp_path 아래다. 경합·실패는 도구의 모듈 별칭(_lstat, _resolve_path)을 monkeypatch해 주입한다.

def _hardlink_or_skip(link: Path, target: Path):
    import os
    try:
        os.link(target, link)
    except (OSError, NotImplementedError, AttributeError) as e:
        pytest.skip(f"hardlink 생성 불가 — 이 사례는 검증되지 않음(PASS 아님): {type(e).__name__}: {e}")


def test_hardlinked_valid_pre_is_rejected_on_read(tool, results_dir, outside_dir):
    # 외부 파일이 내용상으로는 유효한 pre여도, run 디렉터리의 하드링크로 읽히면 거부되어야 한다.
    outside_pre = outside_dir / "foreign_pre.json"
    outside_pre.write_text(json.dumps(_valid_doc(tool, run_id=_VALID_RID)), encoding="utf-8")
    original = outside_pre.read_bytes()
    run_dir = results_dir / _VALID_RID
    run_dir.mkdir()
    _hardlink_or_skip(run_dir / "pre.json", outside_pre)

    loaded, errors = tool.load_and_validate(run_dir / "pre.json", phase="pre", run_id=_VALID_RID)
    assert loaded is None
    assert "하드링크 수가 1이 아님" in _errors_text(errors)

    assert tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60)) == 2
    assert not (run_dir / "post.json").exists()
    assert outside_pre.read_bytes() == original


def test_hardlinked_existing_post_is_not_overwritten(tool, results_dir, outside_dir):
    run_id = _run_pre(tool, results_dir)
    outside_target = outside_dir / "foreign.json"
    outside_target.write_bytes(b"outside-original")
    _hardlink_or_skip(results_dir / run_id / "post.json", outside_target)
    with pytest.raises(SystemExit):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    assert outside_target.read_bytes() == b"outside-original"


def test_swapped_file_identity_is_rejected_on_read(tool, results_dir, tmp_path, monkeypatch):
    run_id = _run_pre(tool, results_dir)
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    real_lstat = tool._lstat
    monkeypatch.setattr(tool, "_lstat", lambda p: real_lstat(other))   # 검사 뒤 경로가 다른 파일로 바뀐 상황
    loaded, errors = tool.load_and_validate(results_dir / run_id / "pre.json", phase="pre", run_id=run_id)
    assert loaded is None
    assert "열린 파일과 현재 경로의 파일이 다름" in _errors_text(errors)


def test_changed_path_resolution_after_open_is_rejected(tool, results_dir, tmp_path, monkeypatch):
    run_id = _run_pre(tool, results_dir)
    pre_path = results_dir / run_id / "pre.json"
    real_resolve = tool._resolve_path
    elsewhere = tmp_path / "elsewhere" / "pre.json"
    monkeypatch.setattr(tool, "_resolve_path",
                        lambda p: elsewhere if Path(p) == pre_path else real_resolve(p))
    loaded, errors = tool.load_and_validate(pre_path, phase="pre", run_id=run_id)
    assert loaded is None
    assert "경로 해석 결과가 바뀜" in _errors_text(errors)


def test_write_is_refused_without_content_when_identity_changes(tool, results_dir, tmp_path, monkeypatch):
    run_id = _run_pre(tool, results_dir)
    other = tmp_path / "other.json"
    other.write_text("{}", encoding="utf-8")
    real_lstat = tool._lstat
    post_path = results_dir / run_id / "post.json"
    monkeypatch.setattr(tool, "_lstat", lambda p: real_lstat(other) if Path(p) == post_path else real_lstat(p))
    with pytest.raises(SystemExit):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    assert post_path.read_text(encoding="utf-8") == ""   # 내용은 기록되지 않는다(빈 파일만 남을 수 있음)


def test_oserror_during_path_resolution_is_fail_closed(tool, results_dir, outside_dir, monkeypatch):
    def _boom(p):
        raise OSError("simulated resolve failure")
    monkeypatch.setattr(tool, "_resolve_path", _boom)
    with pytest.raises(ValueError, match="경로 해석 실패"):
        tool.contained_run_dir(results_dir, _VALID_RID)
    with pytest.raises(ValueError, match="경로 해석 실패"):
        tool.contained_result_file(results_dir, _VALID_RID, "pre.json")
    with pytest.raises(SystemExit):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=_VALID_RID, max_age_min=60))
    with pytest.raises(SystemExit):
        tool.cmd_pre(argparse.Namespace(results_dir=str(results_dir)))
    assert list(results_dir.iterdir()) == []
    assert list(outside_dir.iterdir()) == []


def test_external_runner_reports_oserror_as_refusal(tool, results_dir, monkeypatch):
    def _boom(p):
        raise OSError("simulated resolve failure")
    monkeypatch.setattr(tool, "_resolve_path", _boom)
    runner = _load_external_runner()
    _set_external_env(monkeypatch, results_dir, _VALID_RID)
    errors = runner._environment_errors(tool)
    assert any("경로 해석 실패" in e for e in errors), errors
    assert list(results_dir.iterdir()) == []


# ── R58: 검증한 바이트로 pre_ref 계산 / 파일 번호 0 거부 ──────────────────

def _count_pre_reads(tool, monkeypatch, pre_path: Path) -> list:
    calls = []
    real = tool._read_result_bytes

    def counting(p):
        if Path(p) == pre_path:
            calls.append(1)
        return real(p)
    monkeypatch.setattr(tool, "_read_result_bytes", counting)
    return calls


def test_post_pre_ref_hashes_the_validated_bytes_with_a_single_read(tool, results_dir, monkeypatch):
    import hashlib
    run_id = _run_pre(tool, results_dir)
    pre_path = results_dir / run_id / "pre.json"
    calls = _count_pre_reads(tool, monkeypatch, pre_path)
    post = _run_post(tool, results_dir, run_id)
    assert len(calls) == 1                               # 검증과 해시가 같은 한 번의 읽기에서 나온다
    assert post["pre_ref"]["sha256"] == hashlib.sha256(pre_path.read_bytes()).hexdigest()


def test_verify_pre_ref_check_uses_the_validated_bytes_with_a_single_read(tool, results_dir, monkeypatch):
    run_id, pre, post = _run_pre_post(tool, results_dir)
    calls = _count_pre_reads(tool, monkeypatch, (results_dir / run_id / "pre.json"))
    code, verdict = _run_verify(tool, results_dir, run_id, pre, post)
    assert len(calls) == 1
    assert code == 0 and verdict["verdict"] == "NO_CHANGE"


def test_zero_file_number_is_rejected(tool, results_dir, monkeypatch):
    import os
    run_id = _run_pre(tool, results_dir)
    real_lstat = tool._lstat

    def zero_ino(p):
        st = real_lstat(p)
        return os.stat_result((st.st_mode, 0, st.st_dev, st.st_nlink, st.st_uid, st.st_gid, st.st_size,
                               int(st.st_atime), int(st.st_mtime), int(st.st_ctime)))
    monkeypatch.setattr(tool, "_lstat", zero_ino)   # 파일 번호를 제공하지 않는 파일시스템 흉내
    loaded, errors = tool.load_and_validate(results_dir / run_id / "pre.json", phase="pre", run_id=run_id)
    assert loaded is None
    assert "파일 번호(st_ino)를 확인할 수 없어" in _errors_text(errors)


# ── R59: 예상 가능한 I/O 오류의 명확한 거부(fail-closed, 종료 코드 계약 유지) ─────────

def test_run_dir_mkdir_oserror_is_refused(tool, results_dir, monkeypatch):
    real_mkdir = Path.mkdir

    def failing_mkdir(self, *args, **kwargs):
        if self.parent == results_dir:
            raise PermissionError("simulated mkdir failure")
        return real_mkdir(self, *args, **kwargs)
    monkeypatch.setattr(Path, "mkdir", failing_mkdir)
    with pytest.raises(SystemExit, match="run 디렉터리를 만들 수 없음"):
        tool.cmd_pre(argparse.Namespace(results_dir=str(results_dir)))
    assert list(results_dir.iterdir()) == []


def _fail_exclusive_open(monkeypatch, tool, exc):
    import builtins
    real_open = builtins.open

    def patched_open(file, mode="r", *args, **kwargs):
        if "x" in mode:
            raise exc
        return real_open(file, mode, *args, **kwargs)
    monkeypatch.setattr(tool, "open", patched_open, raising=False)   # 도구 모듈의 open만 대체


def test_exclusive_create_race_is_refused_as_existing(tool, results_dir, monkeypatch):
    run_id = _run_pre(tool, results_dir)
    _fail_exclusive_open(monkeypatch, tool, FileExistsError("simulated race"))
    with pytest.raises(SystemExit, match="생성 직전에 생김"):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    assert not (results_dir / run_id / "post.json").exists()


def test_exclusive_create_oserror_is_refused(tool, results_dir, monkeypatch):
    run_id = _run_pre(tool, results_dir)
    _fail_exclusive_open(monkeypatch, tool, PermissionError("simulated permission failure"))
    with pytest.raises(SystemExit, match="결과 파일을 만들 수 없음"):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    assert not (results_dir / run_id / "post.json").exists()


def test_write_oserror_is_refused_and_run_is_not_reusable(tool, results_dir, monkeypatch):
    import types
    run_id = _run_pre(tool, results_dir)

    def failing_dump(*args, **kwargs):
        raise OSError("simulated disk full")
    fake_json = types.SimpleNamespace(dump=failing_dump, dumps=json.dumps, loads=json.loads, load=json.load)
    monkeypatch.setattr(tool, "json", fake_json)                     # 도구 모듈의 json만 대체
    with pytest.raises(SystemExit, match="기록 중 오류"):
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
    # json만 원래대로 되돌린다(monkeypatch.undo()는 tool fixture의 REPO_ROOT 가짜 루트까지 되돌리므로 쓰지 않는다).
    monkeypatch.setattr(tool, "json", json)
    assert tool.REPO_ROOT != _REAL_REPO_ROOT                         # 가짜 루트가 유지되는지 재확인
    post_path = results_dir / run_id / "post.json"
    assert post_path.exists()                                        # 불완전한 파일이 남는다
    with pytest.raises(SystemExit, match="기존 결과를 덮어쓰지 않음"):   # 같은 run_id는 다시 쓸 수 없다
        tool.cmd_post(argparse.Namespace(results_dir=str(results_dir), run_id=run_id, max_age_min=60))
