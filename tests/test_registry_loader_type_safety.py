# -*- coding: utf-8 -*-
"""CALCMATE-CQ06-REGISTRY-TYPE-SAFETY-IMPLEMENTATION-01 — 레지스트리 YAML 최상위 타입 안전성.

정책(사용자 승인 결정안 1~4):
- 파일 누락, 빈 문서(None), 빈 dict {} 만 {}로 허용한다.
- 그 외 최상위 값이 dict가 아니면 경로와 실제 타입을 담은 명시적 오류로 거부한다.
- 잘못된 YAML·권한·인코딩 오류는 빈 dict로 바꾸지 않는다.
- 읽기·타입 검증에 실패하면 어떤 쓰기 경로도 원본을 덮어쓰지 않는다.

격리: registry_loader의 _AUTO_PATH/_CURATED_PATH/_REG_DIR/_LM_DIR와 app_factory._REG_DIR을
전부 tmp_path로 바꾼다(픽스처가 tmp 하위인지 단언). conftest fingerprint는
docs/registry_auto.yaml·docs/legal_basis.*.yaml을 감시하지 않으므로 운영 레지스트리 11개의
sha256을 매 테스트 전후로 직접 비교한다.
"""
import hashlib
from pathlib import Path

import pytest
import yaml

import modules.app_factory as af
import modules.registry_loader as rl

ROOT = Path(__file__).resolve().parent.parent
_PROD_REGISTRY = sorted(
    [ROOT / "docs" / "registry_auto.yaml", ROOT / "docs" / "legal_basis.master.yaml",
     ROOT / "docs" / "legal_basis.draft.yaml"] + list((ROOT / "docs" / "registry").glob("*.yaml")))


def _digest(paths):
    return {str(p): (hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None) for p in paths}


_PROD_BEFORE = _digest(_PROD_REGISTRY)


@pytest.fixture(autouse=True)
def iso(tmp_path, monkeypatch):
    root = tmp_path / "reg"
    regdir, lmdir = root / "registry", root / "legal_master"
    regdir.mkdir(parents=True)
    lmdir.mkdir()
    paths = {"auto": root / "registry_auto.yaml", "curated": root / "legal_basis.master.yaml",
             "regdir": regdir, "lmdir": lmdir}
    monkeypatch.setattr(rl, "_AUTO_PATH", paths["auto"])
    monkeypatch.setattr(rl, "_CURATED_PATH", paths["curated"])
    monkeypatch.setattr(rl, "_REG_DIR", regdir)
    monkeypatch.setattr(rl, "_LM_DIR", lmdir)
    monkeypatch.setattr(af, "_REG_DIR", regdir)
    rl.invalidate()
    for p in (rl._AUTO_PATH, rl._CURATED_PATH, rl._REG_DIR, rl._LM_DIR, af._REG_DIR):
        assert tmp_path in Path(p).parents, f"격리되지 않은 경로: {p}"
    yield paths
    rl.invalidate()
    assert _digest(_PROD_REGISTRY) == _PROD_BEFORE, "운영 레지스트리 파일이 바뀌었다"


def _expect_type_error(call, path, type_name):
    """명시적 RegistryTypeError(경로·타입 포함)를 기대한다. 조용히 값을 돌려주면 실패."""
    try:
        result = call()
    except Exception as e:  # noqa: BLE001 — 타입·메시지를 아래에서 검사
        assert type(e).__name__ == "RegistryTypeError", f"{type(e).__name__}: {e}"
        assert str(path) in str(e) and type_name in str(e), str(e)
        return e
    pytest.fail(f"오류 없이 반환됨: {result!r}")


# ── 1. 허용 입력 ─────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text", ["", "# comment only\n", "null\n", "~\n", "{}\n"])
def test_empty_documents_and_empty_dict_are_allowed(iso, text):
    iso["auto"].write_text(text, encoding="utf-8")
    assert rl._read_yaml(iso["auto"]) == {}


def test_missing_file_is_allowed(iso):
    assert not iso["auto"].exists()
    assert rl._read_yaml(iso["auto"]) == {}


def test_dict_is_returned_without_schema_version(iso):
    iso["auto"].write_text("schema_version: 3\ncalc-a:\n  name: A\n", encoding="utf-8")
    assert rl._read_yaml(iso["auto"]) == {"calc-a": {"name": "A"}}


# ── 2. non-dict 최상위 값 → 명시적 오류 ──────────────────────────────────────

NON_DICT = [("- a\n- b\n", "list"), ("hello\n", "str"), ("5\n", "int"), ("1.5\n", "float"),
            ("true\n", "bool"), ("0\n", "int"), ("false\n", "bool"), ("[]\n", "list"), ('""\n', "str")]


@pytest.mark.parametrize("text,type_name", NON_DICT)
def test_non_dict_top_level_is_rejected_with_path_and_type(iso, text, type_name):
    iso["auto"].write_text(text, encoding="utf-8")
    _expect_type_error(lambda: rl._read_yaml(iso["auto"]), iso["auto"], type_name)


# ── 3. 파싱·권한·인코딩 오류는 빈 dict가 아니다 ─────────────────────────────

def test_malformed_yaml_raises(iso):
    iso["auto"].write_text("a: [1, 2\n", encoding="utf-8")
    with pytest.raises(yaml.YAMLError):
        rl._read_yaml(iso["auto"])


def test_permission_error_raises(iso, monkeypatch):
    iso["auto"].write_text("a: 1\n", encoding="utf-8")
    real = Path.read_text

    def _deny(self, *a, **k):
        if self == iso["auto"]:
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", _deny)
    with pytest.raises(PermissionError):
        rl._read_yaml(iso["auto"])


def test_encoding_error_raises(iso):
    iso["auto"].write_bytes(b"a: \xff\xfe\xfa\n")
    with pytest.raises(UnicodeDecodeError):
        rl._read_yaml(iso["auto"])


# ── 4·5. auto 엔트리 쓰기 경로는 원본을 덮어쓰지 않는다 ──────────────────────

@pytest.mark.parametrize("text", ["- keep-me\n- keep-me-too\n", "a: [1, 2\n"])
def test_add_auto_entry_preserves_original_on_bad_file(iso, text):
    iso["auto"].write_text(text, encoding="utf-8")
    before = iso["auto"].read_bytes()
    with pytest.raises(Exception):
        rl.add_auto_entry("new-slug", {"name": "새 계산기"})
    assert iso["auto"].read_bytes() == before


@pytest.mark.parametrize("text", ["- keep-me\n", "a: [1, 2\n"])
def test_remove_auto_entry_preserves_original_on_bad_file(iso, text):
    iso["auto"].write_text(text, encoding="utf-8")
    before = iso["auto"].read_bytes()
    with pytest.raises(Exception):
        rl.remove_auto_entry("keep-me")
    assert iso["auto"].read_bytes() == before


def test_add_and_remove_auto_entry_still_work_on_valid_file(iso):
    iso["auto"].write_text("old-slug:\n  name: Old\n", encoding="utf-8")
    rl.add_auto_entry("new-slug", {"name": "New"})
    data = yaml.safe_load(iso["auto"].read_text(encoding="utf-8"))
    assert data == {"old-slug": {"name": "Old"}, "new-slug": {"name": "New"}}
    assert rl.remove_auto_entry("old-slug") is True
    assert yaml.safe_load(iso["auto"].read_text(encoding="utf-8")) == {"new-slug": {"name": "New"}}


# ── 6. _read_dir는 non-dict 파일을 조용히 건너뛰지 않는다 ────────────────────

def test_read_dir_does_not_skip_non_dict_file(iso):
    (iso["regdir"] / "a.yaml").write_text("calc-a:\n  name: A\n", encoding="utf-8")
    bad = iso["regdir"] / "b_af.yaml"
    bad.write_text("- calc-b\n", encoding="utf-8")
    _expect_type_error(lambda: rl.load_registry_v3(force=True), bad, "list")


# ── 7. legal_gate는 잘못된 v3 파일 때문에 legacy 규칙으로 우회하지 않는다 ────

def test_legal_gate_does_not_fall_back_to_legacy_on_bad_v3_file(iso):
    # legacy(legal_basis) 기준으로는 통과하는 slug — v3 파일이 손상되면 통과시키면 안 된다.
    iso["curated"].write_text("review-calc:\n  needs_human_legal: false\n", encoding="utf-8")
    bad = iso["regdir"] / "labor_af.yaml"
    bad.write_text("- review-calc\n", encoding="utf-8")
    _expect_type_error(lambda: rl.legal_gate("review-calc", "deploy", force=True), bad, "list")


def test_legal_gate_unchanged_for_valid_files(iso):
    iso["curated"].write_text("legacy-calc:\n  needs_human_legal: true\n", encoding="utf-8")
    (iso["regdir"] / "labor_af.yaml").write_text(
        "review-calc:\n  legal_requirement: REVIEW\n", encoding="utf-8")
    assert rl.legal_gate("review-calc", "deploy", force=True)[0] is False
    assert rl.legal_gate("legacy-calc", "deploy", force=True)[:2] == (False, "needs_human_legal")


# ── 8. app_factory._write_registry_v3는 non-dict _af.yaml을 덮어쓰지 않는다 ─

def _af_file(category):
    return af._REG_DIR / f"{af._category_to_af_yaml(category)}.yaml"


def test_write_registry_v3_preserves_non_dict_af_yaml(iso):
    target = _af_file("노무/급여")
    target.write_text("- existing-entry\n", encoding="utf-8")
    before = target.read_bytes()
    with pytest.raises(Exception):
        af._write_registry_v3("new-slug", {"name": "새 계산기"}, "노무/급여")
    assert target.read_bytes() == before


def test_write_registry_v3_own_guard_rejects_non_dict(iso, monkeypatch):
    """loader 검사를 우회해도(빈 v3로 대체) 함수 자체 분기가 non-dict 원본을 보존한다."""
    monkeypatch.setattr(rl, "load_registry_v3", lambda force=False: {})
    target = _af_file("노무/급여")
    target.write_text("- existing-entry\n", encoding="utf-8")
    before = target.read_bytes()
    _expect_type_error(lambda: af._write_registry_v3("new-slug", {"name": "새"}, "노무/급여"), target, "list")
    assert target.read_bytes() == before


def test_write_registry_v3_still_writes_valid_file(iso):
    target = _af_file("노무/급여")
    target.write_text("old-slug:\n  name: Old\n", encoding="utf-8")
    af._write_registry_v3("new-slug", {"name": "New"}, "노무/급여")
    assert yaml.safe_load(target.read_text(encoding="utf-8")) == {
        "old-slug": {"name": "Old"}, "new-slug": {"name": "New"}}


# ── 9. 실패 후 캐시 오염 없음 ─────────────────────────────────────────────────

def test_cache_not_poisoned_after_failure(iso):
    iso["auto"].write_text("- broken\n", encoding="utf-8")
    with pytest.raises(Exception):
        rl.load_registry(force=True)
    iso["auto"].write_text("calc-a:\n  name: A\n", encoding="utf-8")
    assert rl.load_registry() == {"calc-a": {"name": "A"}}

    bad = iso["regdir"] / "x.yaml"
    bad.write_text("7\n", encoding="utf-8")
    with pytest.raises(Exception):
        rl.load_registry_v3(force=True)
    bad.write_text("calc-x:\n  name: X\n", encoding="utf-8")
    assert rl.load_registry_v3() == {"calc-x": {"name": "X"}}


# ── 10. 운영 레지스트리 무변경 ───────────────────────────────────────────────

def test_production_registry_files_unchanged():
    assert len(_PROD_REGISTRY) == 11
    assert _digest(_PROD_REGISTRY) == _PROD_BEFORE
