# -*- coding: utf-8 -*-
"""CALCMATE-CQ05-D4-RMS-SAFE-PATCH-IMPLEMENTATION-01 — RMS master/draft 쓰기 안전.

모든 RMS 경로(master/draft/AUDIT/archive/backup/lock)를 tmp_path로 돌리고, 회귀 테스트(run_regression)와
Telegram 알림은 대역으로 바꾼다(실제 pytest 재귀 실행·전송 없음). 각 테스트 종료 시 운영 RMS 파일의
해시와 백업 디렉터리·잠금 파일 부재가 테스트 전과 같은지 읽기만으로 확인한다.
"""
import copy
import hashlib
import os
from pathlib import Path

import pytest
import yaml

import modules.rms as rms

SLUG = "unemployment-benefit"
OTHER = "weekly-holiday-allowance"

_REAL = {
    "master": rms._MASTER, "draft": rms._DRAFT, "audit": rms._AUDIT,
    "archive": rms._ARCHIVE_DIR / "2026.yaml",
}
_REAL_ABSENT = {"backup_dir": rms._BACKUP_DIR, "lock": rms._LOCK_PATH}

MASTER_TEXT = """\
# legal_basis.master.yaml — 테스트용 헤더
#
schema_version: 2   # 인라인 주석
{other}:
  name: 주휴수당 계산기
  min_wage_hourly: 10320
  last_verified: 2026-01-01
  nested:
    a: 1
    b: [1, 2]
{slug}:
  name: 구직급여 계산기
  law: 고용보험법
  benefit_amounts:
    min_wage_hourly: 10320
    daily_max: 66000
  related_articles:
  - 제45조
  - 제46조
  # 본문 주석
  notes: 테스트
""".format(slug=SLUG, other=OTHER)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _real_state() -> dict:
    st = {k: (_sha(p) if p.exists() else "absent") for k, p in _REAL.items()}
    st.update({k: p.exists() for k, p in _REAL_ABSENT.items()})
    return st


def _master_entry() -> dict:
    return copy.deepcopy(yaml.safe_load(MASTER_TEXT)[SLUG])


def _full_draft(status="APPROVED", **changes) -> dict:
    entry = _master_entry()
    entry["benefit_amounts"]["min_wage_hourly"] = 10500
    entry.update(changes)
    entry.update({"rms_status": status, "rms_detected": "2026-10-18", "rms_source": "test",
                  "rms_changes": {"benefit_amounts.min_wage_hourly": 10500},
                  "rms_approved_by": "운영자", "rms_approved_at": "2026-10-18"})
    return {SLUG: entry}


def _write(p: Path, text: str) -> None:
    p.write_bytes(text.encode("utf-8"))


@pytest.fixture
def env(tmp_path, monkeypatch):
    before = _real_state()
    docs = tmp_path / "docs"
    docs.mkdir()
    paths = {"master": docs / "legal_basis.master.yaml", "draft": docs / "legal_basis.draft.yaml",
             "audit": docs / "LEGAL_BASIS_AUDIT.md", "archive_dir": docs / "legal_basis.archive",
             "backup_dir": docs / "legal_basis.backup", "lock": docs / ".rms_write.lock"}
    monkeypatch.setattr(rms, "_BASE", tmp_path)
    monkeypatch.setattr(rms, "_MASTER", paths["master"])
    monkeypatch.setattr(rms, "_DRAFT", paths["draft"])
    monkeypatch.setattr(rms, "_AUDIT", paths["audit"])
    monkeypatch.setattr(rms, "_ARCHIVE_DIR", paths["archive_dir"])
    monkeypatch.setattr(rms, "_BACKUP_DIR", paths["backup_dir"])
    monkeypatch.setattr(rms, "_LOCK_PATH", paths["lock"])
    _write(paths["master"], MASTER_TEXT)
    _write(paths["draft"], yaml.safe_dump(_full_draft(), allow_unicode=True, sort_keys=False))

    calls = {"regression": 0, "notify": [], "on_regression": None}

    def _fake_regression():
        calls["regression"] += 1
        assert not paths["lock"].exists(), "회귀 테스트는 잠금 밖에서 실행되어야 한다"
        if calls["on_regression"]:
            calls["on_regression"]()
        return True, "stub"

    monkeypatch.setattr(rms, "run_regression", _fake_regression)
    monkeypatch.setattr(rms, "_notify_rms", lambda *a, **k: calls["notify"].append(a))
    yield {"tmp": tmp_path, "calls": calls, **paths}
    assert _real_state() == before, "운영 RMS 파일/백업/잠금 상태가 바뀜(격리 실패)"


def _snap(env) -> dict:
    return {k: (_sha(env[k]) if env[k].exists() else "absent") for k in ("master", "draft", "audit")}


def _tmp_leftovers(env) -> list:
    return [p.name for p in env["tmp"].rglob(".*.tmp")]


# ── 1. fail-closed 파싱: master ──────────────────────────────────────────────
@pytest.mark.parametrize("content", ["key: [unclosed\n  - x: : :\n", "", "# only comment\n", "- a\n- b\n", None])
def test_promote_rejects_bad_master_without_writing(env, content):
    if content is None:
        env["master"].unlink()
    else:
        _write(env["master"], content)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "ERROR" and r["stage"] == "precheck", r
    assert _snap(env) == before
    assert env["calls"]["regression"] == 0
    assert not env["backup_dir"].exists() and not env["lock"].exists()


@pytest.mark.parametrize("content", ["a: [x\n", "", "- 1\n"])
def test_bad_draft_rejected_by_all_writers(env, content):
    _write(env["draft"], content)
    before = _snap(env)
    assert rms.promote(SLUG, skip_regression=True)["status"] == "ERROR"
    assert rms.approve_draft(SLUG)["status"] == "ERROR"
    assert rms.create_draft(SLUG, {"benefit_amounts.daily_max": 70000})["status"] == "ERROR"
    assert _snap(env) == before                       # 손상된 draft를 빈 데이터로 덮어쓰지 않음
    assert not env["lock"].exists()


@pytest.mark.parametrize("content", ["a: [x\n", "", "- 1\n", None])
def test_create_draft_rejects_bad_master(env, content):
    env["draft"].unlink()
    if content is None:
        env["master"].unlink()
    else:
        _write(env["master"], content)
    r = rms.create_draft(SLUG, {"benefit_amounts.daily_max": 70000})
    assert r["status"] == "ERROR"
    assert not env["draft"].exists()


# ── 2. 정상 승격: 메타데이터·다른 slug·rms_* 제거·백업·draft 전이 ─────────────────
def test_promote_success_preserves_metadata_and_other_entries(env):
    master_before_raw = env["master"].read_bytes()
    master_before = yaml.safe_load(master_before_raw)
    r = rms.promote(SLUG, source="src", skip_regression=False)
    assert r["status"] == "PROMOTED", r
    assert r["completed"] == ["backup", "audit_backup", "master", "draft", "audit", "archive"]
    assert env["calls"]["regression"] == 1

    after = yaml.safe_load(env["master"].read_bytes())
    assert list(after)[0] == "schema_version" and after["schema_version"] == 2
    assert after[OTHER] == master_before[OTHER]                         # 대상 외 slug semantic diff 없음
    assert {k: v for k, v in after.items() if k != SLUG} == {k: v for k, v in master_before.items() if k != SLUG}
    assert not [k for k in after[SLUG] if str(k).startswith("rms_")]
    assert after[SLUG]["benefit_amounts"]["min_wage_hourly"] == 10500

    backups = list(env["backup_dir"].iterdir())
    assert len(backups) == 1 and backups[0].read_bytes() == master_before_raw
    assert r["backup"]["sha256"] == hashlib.sha256(master_before_raw).hexdigest()
    audit = env["audit"].read_text(encoding="utf-8")
    assert r["backup"]["path"] in audit and r["backup"]["sha256"] in audit
    assert "PROMOTED" in audit

    assert yaml.safe_load(env["draft"].read_bytes())[SLUG]["rms_status"] == "PROMOTED"
    assert (env["archive_dir"]).is_dir() and any(env["archive_dir"].iterdir())
    assert not env["lock"].exists() and _tmp_leftovers(env) == []


def test_repeated_promote_is_rejected(env):
    assert rms.promote(SLUG, skip_regression=True)["status"] == "PROMOTED"
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "REJECTED" and "PROMOTED" in r["message"]
    assert _snap(env) == before and len(list(env["backup_dir"].iterdir())) == 1


def test_promote_rejected_when_master_already_identical(env):
    draft = _full_draft()
    draft[SLUG]["benefit_amounts"]["min_wage_hourly"] = 10320          # master와 같은 내용
    _write(env["draft"], yaml.safe_dump(draft, allow_unicode=True))
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "REJECTED" and "이미 같음" in r["message"]
    assert _snap(env) == before


# ── 3. 부분 draft 승격 거부 ─────────────────────────────────────────────────
@pytest.mark.parametrize("partial", [
    {"benefit_amounts": {"min_wage_hourly": 10500}},                     # 현재 운영 draft와 같은 모양
    {"name": "x", "law": "y", "benefit_amounts": {"min_wage_hourly": 1}, "notes": "n"},   # 중첩 키 누락
    {"name": "x", "law": "y", "benefit_amounts": 5, "notes": "n"},                         # dict → 스칼라
])
def test_partial_draft_is_rejected(env, partial):
    _write(env["draft"], yaml.safe_dump({SLUG: {**partial, "rms_status": "APPROVED"}}, allow_unicode=True))
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "REJECTED" and "부분 draft" in r["message"], r
    assert _snap(env) == before and not env["backup_dir"].exists()
    assert env["calls"]["regression"] == 0


# ── 4. 원자적 쓰기 실패 주입 ────────────────────────────────────────────────
class _Boom(OSError):
    pass


@pytest.mark.parametrize("where", ["write", "flush", "fsync", "replace"])
def test_atomic_write_failure_keeps_original_and_cleans_tmp(env, monkeypatch, where):
    target = env["master"]
    original = target.read_bytes()
    real_fdopen, real_fsync, real_replace = os.fdopen, os.fsync, os.replace

    class _F:
        def __init__(self, f):
            self._f = f

        def __enter__(self):
            return self

        def __exit__(self, *a):
            self._f.close()

        def write(self, b):
            if where == "write":
                self._f.write(b[: len(b) // 2])
                raise _Boom("write")
            return self._f.write(b)

        def flush(self):
            if where == "flush":
                raise _Boom("flush")
            return self._f.flush()

        def fileno(self):
            return self._f.fileno()

    monkeypatch.setattr(rms.os, "fdopen", lambda fd, mode: _F(real_fdopen(fd, mode)))
    if where == "fsync":
        monkeypatch.setattr(rms.os, "fsync", lambda fd: (_ for _ in ()).throw(_Boom("fsync")))
    if where == "replace":
        monkeypatch.setattr(rms.os, "replace", lambda s, d: (_ for _ in ()).throw(PermissionError("replace")))
    with pytest.raises(OSError):
        rms._atomic_write_bytes(target, b"new content")
    monkeypatch.setattr(rms.os, "fdopen", real_fdopen)
    monkeypatch.setattr(rms.os, "fsync", real_fsync)
    monkeypatch.setattr(rms.os, "replace", real_replace)
    assert target.read_bytes() == original
    assert _tmp_leftovers(env) == []


def test_master_replace_failure_returns_error_and_keeps_master(env, monkeypatch):
    real_replace = os.replace
    master_raw = env["master"].read_bytes()

    def _replace(src, dst):
        if Path(dst) == env["master"]:
            raise PermissionError("locked by another handle")
        return real_replace(src, dst)

    monkeypatch.setattr(rms.os, "replace", _replace)
    r = rms.promote(SLUG, skip_regression=True)
    monkeypatch.setattr(rms.os, "replace", real_replace)
    assert r["status"] == "ERROR" and r["stage"] == "master", r
    assert r["completed"] == ["backup", "audit_backup"]
    assert env["master"].read_bytes() == master_raw
    assert yaml.safe_load(env["draft"].read_bytes())[SLUG]["rms_status"] == "APPROVED"
    assert not env["lock"].exists() and _tmp_leftovers(env) == []


# ── 5. 후속 단계 실패 식별 ──────────────────────────────────────────────────
def test_backup_audit_failure_stops_before_master(env, monkeypatch):
    real = rms._audit_append
    master_raw = env["master"].read_bytes()

    def _audit(slug, action, *a, **k):
        if action == "BACKUP":
            raise OSError("audit disk full")
        return real(slug, action, *a, **k)

    monkeypatch.setattr(rms, "_audit_append", _audit)
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "ERROR" and r["stage"] == "audit_backup" and r["completed"] == ["backup"]
    assert env["master"].read_bytes() == master_raw


@pytest.mark.parametrize("stage", ["draft", "audit", "archive"])
def test_post_master_failures_are_partial_not_success(env, monkeypatch, stage):
    if stage == "draft":
        real = rms._write_yaml

        def _wy(path, data, header=""):
            if Path(path) == env["draft"]:
                raise OSError("draft write failed")
            return real(path, data, header)
        monkeypatch.setattr(rms, "_write_yaml", _wy)
    elif stage == "audit":
        real_a = rms._audit_append

        def _audit(slug, action, *a, **k):
            if action == "PROMOTED":
                raise OSError("audit failed")
            return real_a(slug, action, *a, **k)
        monkeypatch.setattr(rms, "_audit_append", _audit)
    else:
        monkeypatch.setattr(rms, "_archive_snapshot", lambda: (_ for _ in ()).throw(OSError("archive failed")))
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "PARTIAL" and r["stage"] == stage, r
    assert "master" in r["completed"] and stage not in r["completed"]
    assert "성공 아님" in r["message"]
    assert yaml.safe_load(env["master"].read_bytes())[SLUG]["benefit_amounts"]["min_wage_hourly"] == 10500
    assert env["calls"]["notify"] == []                                   # 성공 알림 없음
    assert not env["lock"].exists()


def test_partial_draft_failure_then_retry_is_rejected_not_reapplied(env, monkeypatch):
    real = rms._write_yaml

    def _wy(path, data, header=""):
        if Path(path) == env["draft"]:
            raise OSError("draft write failed")
        return real(path, data, header)
    monkeypatch.setattr(rms, "_write_yaml", _wy)
    assert rms.promote(SLUG, skip_regression=True)["status"] == "PARTIAL"
    monkeypatch.setattr(rms, "_write_yaml", real)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=True)                         # draft는 아직 APPROVED
    assert r["status"] == "REJECTED" and "이미 같음" in r["message"]
    assert _snap(env) == before


# ── 6. CAS / 잠금 ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("which", ["master", "draft"])
def test_cas_mismatch_after_regression_rejects(env, which):
    def _concurrent_change():
        data = yaml.safe_load(env[which].read_bytes())
        if which == "master":
            data["new-slug"] = {"name": "다른 프로세스 승격"}
        else:
            data[SLUG]["rms_source"] = "other-process"
        _write(env[which], yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
    env["calls"]["on_regression"] = _concurrent_change
    r = rms.promote(SLUG, skip_regression=False)
    after = _snap(env)
    assert r["status"] == "REJECTED" and "CAS" in r["message"], r
    assert not env["backup_dir"].exists() and not env["lock"].exists()
    if which == "master":
        assert "new-slug" in yaml.safe_load(env["master"].read_bytes())      # 다른 프로세스 변경 보존
    assert _snap(env) == after


def test_lock_conflict_fails_immediately_and_is_not_released(env):
    env["lock"].write_text('{"uuid": "someone-else"}', encoding="utf-8")
    lock_raw = env["lock"].read_bytes()
    before = _snap(env)
    assert rms.promote(SLUG, skip_regression=True)["status"] == "LOCKED"
    assert rms.create_draft(SLUG, {"benefit_amounts.daily_max": 1})["status"] == "LOCKED"
    assert rms.approve_draft(SLUG)["status"] == "LOCKED"
    assert _snap(env) == before and not env["backup_dir"].exists()
    assert env["lock"].read_bytes() == lock_raw                          # stale lock 자동 해제 없음


def test_lock_release_does_not_remove_foreign_lock(env):
    with rms._rms_write_lock():
        env["lock"].write_text('{"uuid": "replaced"}', encoding="utf-8")
    assert env["lock"].exists()


# ── 7. create_draft / approve_draft 흐름 ─────────────────────────────────────
def test_full_workflow_create_approve_promote(env):
    env["draft"].unlink()
    master_raw = env["master"].read_bytes()
    r = rms.create_draft(SLUG, {"benefit_amounts.daily_max": 70000}, source="고시")
    assert r["status"] == "DRAFT"
    assert env["master"].read_bytes() == master_raw                     # create_draft는 master를 쓰지 않음
    assert rms.promote(SLUG, skip_regression=True)["status"] == "REJECTED"   # DRAFT는 승격 불가
    assert rms.approve_draft(SLUG)["status"] == "APPROVED"
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "PROMOTED", r
    after = yaml.safe_load(env["master"].read_bytes())
    before = yaml.safe_load(master_raw)
    assert after[SLUG]["benefit_amounts"]["daily_max"] == 70000
    expected = copy.deepcopy(before[SLUG])
    expected["benefit_amounts"]["daily_max"] = 70000
    assert after[SLUG] == expected
    assert after[OTHER] == before[OTHER] and after["schema_version"] == 2


def test_create_draft_bad_path_type_writes_nothing(env):
    before = _snap(env)
    r = rms.create_draft(SLUG, {"name.sub": 1})                          # name은 문자열
    assert r["status"] == "ERROR" and _snap(env) == before


def test_meta_key_is_not_a_slug(env):
    before = _snap(env)
    assert rms.promote("schema_version", skip_regression=True)["status"] == "REJECTED"
    assert rms.create_draft("schema_version", {"x": 1})["status"] == "ERROR"
    assert rms.approve_draft("schema_version")["status"] == "ERROR"
    assert _snap(env) == before


# ── 8. 바이트 호환: 기존 Path.write_text와 같은 출력 ─────────────────────────────
def test_render_matches_previous_write_text_bytes(env):
    data = yaml.safe_load(MASTER_TEXT)
    ref = env["tmp"] / "ref.yaml"
    body = yaml.dump(data, allow_unicode=True, sort_keys=False, default_flow_style=False)
    ref.write_text(rms._DRAFT_HEADER + "\n" + body, encoding="utf-8")
    assert rms._render_yaml(data, rms._DRAFT_HEADER) == ref.read_bytes()


def test_lenient_read_yaml_for_display_is_unchanged(env):
    _write(env["master"], "a: [x\n")
    assert rms._read_yaml(env["master"]) == {}
    _write(env["master"], MASTER_TEXT)
    assert "schema_version" not in rms._read_yaml(env["master"])


# ═══════════════════════════════════════════════════════════════════════════
# CALCMATE-CQ05-D4-RMS-GAP-FIX-01
# ═══════════════════════════════════════════════════════════════════════════

# ── GAP 1: 중복 키 / 읽기 오류 ──────────────────────────────────────────────
@pytest.mark.parametrize("text", [
    MASTER_TEXT + f"{OTHER}:\n  name: 중복\n",                                  # 최상위 중복
    MASTER_TEXT.replace("    a: 1\n", "    a: 1\n    a: 2\n"),                   # 중첩 중복
])
def test_master_duplicate_keys_are_rejected(env, text):
    _write(env["master"], text)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "ERROR" and r["stage"] == "precheck" and "중복 키" in r["message"], r
    assert _snap(env) == before and not env["backup_dir"].exists()
    assert env["calls"]["regression"] == 0


def test_draft_duplicate_key_is_rejected(env):
    text = env["draft"].read_text(encoding="utf-8") + "  rms_status: DRAFT\n"   # 같은 엔트리 안 중복
    _write(env["draft"], text)
    before = _snap(env)
    assert rms.approve_draft(SLUG)["status"] == "ERROR"
    assert rms.create_draft(SLUG, {"benefit_amounts.daily_max": 1})["status"] == "ERROR"
    assert _snap(env) == before


def test_normal_yaml_still_accepted_by_strict_reader(env):
    data, raw = rms._read_yaml_for_write(env["master"])
    assert data["schema_version"] == 2 and raw == env["master"].read_bytes()


def test_read_oserror_is_classified_and_master_unchanged(env, monkeypatch):
    real = Path.read_bytes
    target = env["master"]

    def _rb(self):
        if Path(self) == target:
            raise PermissionError(13, "access denied (test)")
        return real(self)

    monkeypatch.setattr(Path, "read_bytes", _rb)
    r = rms.promote(SLUG, skip_regression=True)
    monkeypatch.setattr(Path, "read_bytes", real)
    assert r["status"] == "ERROR" and r["stage"] == "precheck", r
    assert "읽기 실패" in r["message"] and "PermissionError" in r["message"]
    assert target.read_bytes() == MASTER_TEXT.encode("utf-8") and not env["backup_dir"].exists()


# ── GAP 2: 부분 draft 판정 보완 ──────────────────────────────────────────────
def _entry_with(mutate):
    e = _master_entry()
    mutate(e)
    return e


@pytest.mark.parametrize("mutate,needle", [
    (lambda e: e["benefit_amounts"].pop("daily_max"), "benefit_amounts.daily_max"),
    (lambda e: e.__setitem__("benefit_amounts", 1), "dict→int"),
    (lambda e: e.__setitem__("related_articles", ["제45조"]), "list 길이 2→1"),
    (lambda e: e.__setitem__("related_articles", "제45조"), "list→str"),
    (lambda e: e.__setitem__("related_articles", {"a": 1}), "list→dict"),
])
def test_missing_paths_detects_structural_loss(mutate, needle):
    missing = rms._missing_paths(_master_entry(), _entry_with(mutate))
    assert any(needle in m for m in missing), missing


@pytest.mark.parametrize("mutate", [
    lambda e: e.__setitem__("law", "고용보험법 시행령"),                          # 값 변경
    lambda e: e["related_articles"].append("제47조"),                           # list 길이 증가
    lambda e: e.__setitem__("new_field", 1),                                    # 키 추가
])
def test_missing_paths_allows_value_change_and_growth(mutate):
    assert rms._missing_paths(_master_entry(), _entry_with(mutate)) == []


@pytest.mark.parametrize("mutate,expect", [
    (lambda e: e.__setitem__("related_articles", ["제45조"]), "REJECTED"),
    (lambda e: e.__setitem__("related_articles", "제45조"), "REJECTED"),
    (lambda e: e["related_articles"].append("제47조"), "PROMOTED"),
    (lambda e: e.__setitem__("law", "고용보험법 시행령"), "PROMOTED"),
])
def test_promote_list_rules_end_to_end(env, mutate, expect):
    entry = _entry_with(mutate)
    entry.update({"rms_status": "APPROVED"})
    _write(env["draft"], yaml.safe_dump({SLUG: entry}, allow_unicode=True, sort_keys=False))
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == expect, r
    if expect == "REJECTED":
        assert "부분 draft" in r["message"] and _snap(env) == before


# ── GAP 3: 잠금 해제 오류가 결과를 가리지 않음 ─────────────────────────────────
def _fail_unlink_for(monkeypatch, target: Path):
    real = os.unlink

    def _unlink(p, *a, **k):
        if Path(p) == target:
            raise PermissionError(13, "lock busy (test)")
        return real(p, *a, **k)
    monkeypatch.setattr(rms.os, "unlink", _unlink)
    return real


def test_normal_lock_release_has_no_diagnostic(env):
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "PROMOTED" and "lock_release_error" not in r and not env["lock"].exists()


def test_lock_release_failure_keeps_promoted_result(env, monkeypatch):
    real = _fail_unlink_for(monkeypatch, env["lock"])
    r = rms.promote(SLUG, skip_regression=True)
    monkeypatch.setattr(rms.os, "unlink", real)
    assert r["status"] == "PROMOTED", r                                   # 결과를 실패로 바꾸지 않음
    assert "잠금 파일 삭제 실패" in r["lock_release_error"] and "PermissionError" in r["lock_release_error"]
    assert env["lock"].exists()                                           # 자동 삭제·탈취 없음
    assert len(list(env["backup_dir"].iterdir())) == 1                    # master 재작성·재승격 없음
    master_after = env["master"].read_bytes()
    assert rms.create_draft(SLUG, {"benefit_amounts.daily_max": 1})["status"] == "LOCKED"  # 남은 잠금이 다음 쓰기를 막음
    assert env["master"].read_bytes() == master_after


@pytest.mark.parametrize("call,expect", [
    (lambda: rms.approve_draft(SLUG), "ERROR"),             # 상태 APPROVED → 재승인 불가(쓰기 없음)
    (lambda: rms.create_draft(SLUG, {"benefit_amounts.daily_max": 1}), "DRAFT"),
])
def test_lock_release_failure_reported_by_other_writers(env, monkeypatch, call, expect):
    real = _fail_unlink_for(monkeypatch, env["lock"])
    r = call()
    monkeypatch.setattr(rms.os, "unlink", real)
    assert r["status"] == expect and "lock_release_error" in r, r
    assert env["lock"].exists()


def test_foreign_lock_token_is_reported_not_removed(env):
    with rms._rms_write_lock() as lock:
        env["lock"].write_text('{"uuid": "replaced"}', encoding="utf-8")
    assert "토큰 불일치" in lock["release_error"] and env["lock"].exists()


# ── GAP 4: mode 보존 / 정리 오류가 원래 예외를 가리지 않음 ─────────────────────
def test_atomic_write_preserves_existing_mode(env, monkeypatch):
    import stat
    target = env["master"]
    os.chmod(target, stat.S_IREAD | stat.S_IWRITE)
    want = stat.S_IMODE(os.stat(target).st_mode)
    calls = []
    real_chmod = os.chmod

    def _chmod(p, mode, *a, **k):
        calls.append((Path(p).name, mode))
        return real_chmod(p, mode, *a, **k)
    monkeypatch.setattr(rms.os, "chmod", _chmod)
    rms._atomic_write_bytes(target, b"a: 1\n")
    monkeypatch.setattr(rms.os, "chmod", real_chmod)
    assert target.read_bytes() == b"a: 1\n"
    assert calls and calls[0][0].startswith(f".{target.name}.") and calls[0][1] == want
    assert stat.S_IMODE(os.stat(target).st_mode) == want
    assert _tmp_leftovers(env) == []


def test_new_file_gets_no_chmod_copy(env, monkeypatch):
    calls = []
    monkeypatch.setattr(rms.os, "chmod", lambda *a, **k: calls.append(a))
    rms._atomic_write_bytes(env["tmp"] / "docs" / "new.yaml", b"x: 1\n")
    assert calls == [] and (env["tmp"] / "docs" / "new.yaml").read_bytes() == b"x: 1\n"


class _ReplaceBoom(OSError):
    pass


def test_cleanup_failure_does_not_mask_original_error(env, monkeypatch):
    target = env["master"]
    original = target.read_bytes()
    real_unlink, real_replace = os.unlink, os.replace
    monkeypatch.setattr(rms.os, "replace", lambda s, d: (_ for _ in ()).throw(_ReplaceBoom("replace failed")))

    def _unlink(p, *a, **k):
        if Path(p).name.endswith(".tmp"):
            raise PermissionError(13, "tmp busy (test)")
        return real_unlink(p, *a, **k)
    monkeypatch.setattr(rms.os, "unlink", _unlink)
    with pytest.raises(_ReplaceBoom) as ei:
        rms._atomic_write_bytes(target, b"new")
    monkeypatch.setattr(rms.os, "unlink", real_unlink)
    monkeypatch.setattr(rms.os, "replace", real_replace)
    notes = getattr(ei.value, "__notes__", [])
    assert any("임시 파일 정리 실패" in n and "PermissionError" in n for n in notes), notes
    assert target.read_bytes() == original
    leftovers = list(env["tmp"].rglob(".*.tmp"))
    assert len(leftovers) == 1
    leftovers[0].unlink()                                                 # tmp_path 안 정리


# ── GAP 5: 회귀 실패 시 AUDIT 기록 오류 ───────────────────────────────────────
def test_regression_failure_records_audit(env, monkeypatch):
    monkeypatch.setattr(rms, "run_regression", lambda: (False, "1 failed"))
    before_m, before_d = env["master"].read_bytes(), env["draft"].read_bytes()
    r = rms.promote(SLUG)
    assert r["status"] == "REJECTED" and "audit_error" not in r
    assert "회귀 실패" in env["audit"].read_text(encoding="utf-8")
    assert env["master"].read_bytes() == before_m and env["draft"].read_bytes() == before_d
    assert not env["backup_dir"].exists()


def test_regression_failure_with_audit_error_is_reported(env, monkeypatch):
    monkeypatch.setattr(rms, "run_regression", lambda: (False, "1 failed"))
    monkeypatch.setattr(rms, "_audit_append", lambda *a, **k: (_ for _ in ()).throw(OSError("audit disk full")))
    before = _snap(env)
    r = rms.promote(SLUG)
    assert r["status"] == "REJECTED", r                                   # 승인·승격으로 바뀌지 않음
    assert "audit_error" in r and "audit disk full" in r["audit_error"]
    assert _snap(env) == before and not env["backup_dir"].exists()


# ── 방식 ③: 대상 slug 최상위 블록만 교체 ─────────────────────────────────────
BLOCK_BASE = """\
# header
#
schema_version: 2   # inline meta
alpha:
  name: 알파  # inline a
  nested:
    x: 1
    y: [1, 2]
# col0 comment before beta
beta:
  name: 베타
  # indented comment in beta
  desc: |
    line1
    line2: not a key
  folded: >
    a
    b
"연말정산_환급액":
  name: 연말
'quoted-key':
  name: 큐
gamma:
  name: 감마
# trailing comment
"""


def _split_check(raw: bytes, out: bytes, slug: str, text: str):
    """비대상 원문 바이트 동일성을 테스트가 독립적으로 계산해 확인한다."""
    lines = text.splitlines(keepends=True)
    import re as _re
    keys = [(i, l) for i, l in enumerate(lines) if l[:1] not in ("", " ", "#", "\r", "\n")]
    idx = [n for n, (i, l) in enumerate(keys) if _re.match(r"""^["']?""" + _re.escape(slug) + r"""["']?\s*:""", l)]
    assert len(idx) == 1
    start = keys[idx[0]][0]
    end = keys[idx[0] + 1][0] if idx[0] + 1 < len(keys) else len(lines)
    while end > start + 1 and (lines[end - 1].strip() == "" or lines[end - 1].startswith("#")):
        end -= 1
    pre = "".join(lines[:start]).encode("utf-8")
    suf = "".join(lines[end:]).encode("utf-8")
    assert out.startswith(pre) and out.endswith(suf)
    return pre, suf


@pytest.mark.parametrize("slug", ["alpha", "beta", "연말정산_환급액", "quoted-key", "gamma"])
@pytest.mark.parametrize("nl", ["\n", "\r\n"])
def test_block_replace_success_cases(slug, nl):
    text = BLOCK_BASE.replace("\n", nl)
    raw = text.encode("utf-8")
    data = yaml.safe_load(text)
    entry = copy.deepcopy(data[slug])
    entry["name"] = entry["name"] + "-수정"
    out = rms._replace_top_level_block(raw, slug, entry)
    _split_check(raw, out, slug, text)
    new = yaml.safe_load(out.decode("utf-8"))
    assert new[slug] == entry
    assert {k: v for k, v in new.items() if k != slug} == {k: v for k, v in data.items() if k != slug}
    assert list(new) == list(data)
    out_t = out.decode("utf-8")
    assert ("\r\n" in out_t) == (nl == "\r\n") and out_t.replace("\r\n", "").count("\r") == 0
    if nl == "\r\n":
        assert out_t.count("\n") == out_t.count("\r\n")
    for c in ("# header", "# inline meta", "# col0 comment before beta", "# trailing comment"):
        assert c in out_t                                                  # 비대상·경계 주석 보존
    if slug != "beta":
        assert "# indented comment in beta" in out_t
    else:
        assert "# indented comment in beta" not in out_t                  # 대상 블록 안 주석은 손실(허용)


def test_block_replace_last_line_without_newline():
    text = BLOCK_BASE.replace("# trailing comment\n", "").rstrip("\n")
    raw = text.encode("utf-8")
    entry = {"name": "감마2"}
    out = rms._replace_top_level_block(raw, "gamma", entry)
    assert out.startswith(raw[: raw.index(b"gamma:")]) and out.endswith(b"\n")
    assert yaml.safe_load(out)["gamma"] == entry


@pytest.mark.parametrize("text,slug,needle", [
    (BLOCK_BASE + "beta:\n  name: dup\n", "beta", "중복 키"),
    (BLOCK_BASE.replace("    x: 1\n", "    x: 1\n    x: 2\n"), "beta", "중복 키"),
    ("---\n" + BLOCK_BASE, "beta", "문서 구분자"),
    (BLOCK_BASE + "---\nz: 1\n", "beta", "파싱 실패"),                              # 여러 문서
    (BLOCK_BASE.replace("    x: 1\n", "    x: &a 1\n    z: *a\n"), "beta", "anchor/alias"),
    (BLOCK_BASE.replace("  name: 감마", "\tname: 감마"), "gamma", "파싱 실패"),       # 탭(스캐너 오류)
    ("{a: 1, b: {c: 2}}\n", "a", "블록 키로 해석할 수 없음"),                          # flow mapping
    ("? alpha\n: 1\nbeta:\n  name: b\n", "beta", "블록 키로 해석할 수 없음"),          # explicit key
    (BLOCK_BASE + "bad: [x\n", "beta", "파싱 실패"),
    (BLOCK_BASE, "delta", "블록 없음"),
    (BLOCK_BASE.replace("gamma:\n", "gamma:\r\n"), "gamma", "줄바꿈 방식 혼합"),
    (BLOCK_BASE + '"esc\\u0041ped":\n  name: e\n', "beta", "이스케이프"),
    ("%YAML 1.1\n---\nbeta:\n  name: b\n", "beta", "블록 키로 해석할 수 없음"),
])
def test_block_replace_refusals(text, slug, needle):
    raw = text.encode("utf-8")
    with pytest.raises(rms.RmsIntegrityError) as ei:
        rms._replace_top_level_block(raw, slug, {"name": "new"})
    assert needle in str(ei.value), str(ei.value)


def test_block_replace_serialization_failures_refuse():
    raw = BLOCK_BASE.encode("utf-8")
    with pytest.raises(rms.RmsIntegrityError) as ei:                         # 안전 재파싱 불가 값
        rms._replace_top_level_block(raw, "beta", {"name": object()})
    assert "재파싱 실패" in str(ei.value)


def test_promote_refuses_when_block_replace_fails_and_writes_nothing(env, monkeypatch):
    def _boom(*a, **k):
        raise yaml.YAMLError("dump failed (test)")
    real_dump = rms.yaml.dump
    monkeypatch.setattr(rms.yaml, "dump", _boom)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    monkeypatch.setattr(rms.yaml, "dump", real_dump)
    assert r["status"] == "ERROR" and r["stage"] == "precheck" and "직렬화 실패" in r["message"], r
    assert _snap(env) == before and not env["backup_dir"].exists()
    assert env["calls"]["regression"] == 0                                    # 회귀 테스트 전에 거부


def test_promote_new_slug_is_refused_not_appended(env):
    draft = {"brand-new": {"name": "신규", "rms_status": "APPROVED"}}
    _write(env["draft"], yaml.safe_dump(draft, allow_unicode=True))
    before = _snap(env)
    r = rms.promote("brand-new", skip_regression=True)
    assert r["status"] == "ERROR" and "블록 없음" in r["message"]
    assert _snap(env) == before


def test_promote_preserves_non_target_bytes_and_comments(env):
    raw = env["master"].read_bytes()
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "PROMOTED", r
    out = env["master"].read_bytes()
    prefix = raw[: raw.index(f"{SLUG}:".encode("utf-8"))]
    assert out.startswith(prefix)                                             # 헤더·schema_version 주석·다른 slug
    for c in ("# legal_basis.master.yaml — 테스트용 헤더", "# 인라인 주석"):
        assert c in out.decode("utf-8")
    assert "# 본문 주석" not in out.decode("utf-8")                            # 대상 블록 주석은 손실(허용)


def test_block_replace_on_copy_of_real_master(tmp_path):
    """운영 master를 읽기만 해 tmp에 복사한 바이트로 실험한다(운영 파일 쓰기 없음)."""
    real = _REAL["master"]
    if not real.exists():
        pytest.skip("운영 master 없음")
    raw = real.read_bytes()
    before_hash = hashlib.sha256(raw).hexdigest()
    data = yaml.safe_load(raw.decode("utf-8"))
    entry = copy.deepcopy(data[SLUG])
    entry["benefit_amounts"]["min_wage_hourly"] = entry["benefit_amounts"]["min_wage_hourly"] + 1
    out = rms._replace_top_level_block(raw, SLUG, entry)
    (tmp_path / "copy.yaml").write_bytes(out)
    new = yaml.safe_load(out.decode("utf-8"))
    assert new[SLUG] == entry and new["schema_version"] == data["schema_version"]
    assert {k: v for k, v in new.items() if k != SLUG} == {k: v for k, v in data.items() if k != SLUG}
    assert out.startswith(raw[: raw.index(f"{SLUG}:".encode("utf-8"))])
    assert hashlib.sha256(real.read_bytes()).hexdigest() == before_hash


# ═══════════════════════════════════════════════════════════════════════════
# CALCMATE-CQ05-D4-RMS-PERMANENT-REGRESSION-TEST-01 — MINIMAL-ERROR-HARDENING-01 보강의 영구 회귀 테스트(A~F)
# 기존 env 고정 데이터(모든 RMS 경로 tmp_path, 회귀·알림 대역, 종료 시 운영 해시 확인)를 그대로 쓴다.
# 전역 대역은 테스트 안에서 바로 원래대로 되돌린다(monkeypatch.undo()는 conftest 보호 장치까지 풀므로 쓰지 않음).
# ═══════════════════════════════════════════════════════════════════════════
import subprocess  # noqa: E402 — 이 섹션(C. 회귀 실행 오류)에서만 사용


def _cyclic_list():
    a = []
    a.append(a)
    return a


def _cyclic_dict():
    d = {}
    d["self"] = d
    return d


def _shared_subtree():
    s = [1, 2]
    return {"a": s, "b": s, "c": {"d": s}}


# ── A. 재귀 YAML alias ───────────────────────────────────────────────────────
def test_recursive_alias_in_draft_is_rejected(env):
    _write(env["draft"], f"{SLUG}:\n  name: x\n  loop: &r [*r]\n  rms_status: APPROVED\n")
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "ERROR" and r["stage"] == "precheck" and "재귀 alias" in r["message"], r
    assert _snap(env) == before and env["calls"]["regression"] == 0
    assert not env["backup_dir"].exists() and not env["lock"].exists()


def test_recursive_alias_in_master_entry_is_rejected(env):
    _write(env["master"], MASTER_TEXT + "  loop: &m [*m]\n")              # 마지막 블록(SLUG) 안
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    assert r["status"] == "ERROR" and r["stage"] == "precheck" and "master.yaml" in r["message"] \
        and "재귀 alias" in r["message"], r
    assert _snap(env) == before and env["calls"]["regression"] == 0 and not env["backup_dir"].exists()


def test_merge_key_draft_still_promotes(env):
    base = _master_entry()
    base["benefit_amounts"]["min_wage_hourly"] = 10600
    body = yaml.safe_dump(base, allow_unicode=True, sort_keys=False)
    indented = "".join(f"  {line}\n" for line in body.splitlines())
    _write(env["draft"], f"base: &b\n{indented}{SLUG}:\n  <<: *b\n  rms_status: APPROVED\n")
    raw = env["master"].read_bytes()
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "PROMOTED", r
    out = env["master"].read_bytes()
    assert yaml.safe_load(out)[SLUG] == base                              # merge 결과 그대로 승격
    assert out.startswith(raw[: raw.index(f"{SLUG}:".encode("utf-8"))])   # 비대상 원문 바이트 보존


@pytest.mark.parametrize("make,expected", [
    (_cyclic_list, True),
    (_cyclic_dict, True),
    (lambda: rms._strict_load("a: &r [*r]\n")["a"], True),                 # YAML 재귀 alias
    (_shared_subtree, False),                                             # 순환 없는 공유 subtree
    (lambda: rms._strict_load("x: &s [1, 2]\ny: *s\n"), False),            # YAML 공유 alias
    (lambda: {"a": {"b": {"c": [1, {"d": 2}]}}}, False),
    (lambda: 1, False),
])
def test_has_cycle_contract(make, expected):
    assert rms._has_cycle(make()) is expected


def test_block_replace_rejects_cyclic_replacement_value():
    raw = MASTER_TEXT.encode("utf-8")
    with pytest.raises(rms.RmsIntegrityError) as ei:
        rms._replace_top_level_block(raw, SLUG, {"name": "x", "loop": _cyclic_list()})
    assert "재귀 alias" in str(ei.value)


# ── B. 직렬화·재파싱 오류 분류 ───────────────────────────────────────────────
@pytest.mark.parametrize("exc", [TypeError("dump type error (test)"), RecursionError("dump recursion (test)")])
def test_non_yaml_error_in_dump_is_classified(env, monkeypatch, exc):
    real_dump = rms.yaml.dump

    def _dump(*a, **k):
        raise exc
    monkeypatch.setattr(rms.yaml, "dump", _dump)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=False)
    monkeypatch.setattr(rms.yaml, "dump", real_dump)
    assert r["status"] == "ERROR" and r["stage"] == "precheck", r
    assert "직렬화 실패" in r["message"] and type(exc).__name__ in r["message"]
    assert _snap(env) == before and env["calls"]["regression"] == 0 and not env["backup_dir"].exists()


def test_keyboard_interrupt_in_dump_is_not_swallowed(env, monkeypatch):
    real_dump = rms.yaml.dump

    def _dump(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(rms.yaml, "dump", _dump)
    before = _snap(env)
    with pytest.raises(KeyboardInterrupt):
        rms.promote(SLUG, skip_regression=True)
    monkeypatch.setattr(rms.yaml, "dump", real_dump)
    assert _snap(env) == before and not env["lock"].exists() and not env["backup_dir"].exists()


def test_reparse_generic_error_is_classified(monkeypatch):
    real = rms._strict_load
    calls = {"n": 0}

    def _load(text):
        calls["n"] += 1
        if calls["n"] == 2:                      # 1회차: 원본 파싱, 2회차: 교체 결과 재파싱
            raise ValueError("reparse value error (test)")
        return real(text)
    monkeypatch.setattr(rms, "_strict_load", _load)
    with pytest.raises(rms.RmsIntegrityError) as ei:
        rms._replace_top_level_block(MASTER_TEXT.encode("utf-8"), SLUG, {"name": "x"})
    monkeypatch.setattr(rms, "_strict_load", real)
    assert "재파싱 실패" in str(ei.value) and "ValueError" in str(ei.value)


# ── C. 회귀 테스트 실행 오류 ─────────────────────────────────────────────────
@pytest.mark.parametrize("exc", [
    subprocess.TimeoutExpired(cmd="pytest", timeout=120),
    FileNotFoundError(2, "python not found (test)"),
])
def test_regression_exec_errors_are_rejected(env, monkeypatch, exc):
    def _raise():
        raise exc
    monkeypatch.setattr(rms, "run_regression", _raise)
    m_before, d_before = env["master"].read_bytes(), env["draft"].read_bytes()
    r = rms.promote(SLUG)
    assert r["status"] == "REJECTED", r
    assert type(exc).__name__ in r["regression_error"] and "audit_error" not in r
    assert "회귀 실패" in env["audit"].read_text(encoding="utf-8")
    assert [n[0] for n in env["calls"]["notify"]] == ["REJECTED"]
    assert env["master"].read_bytes() == m_before and env["draft"].read_bytes() == d_before
    assert not env["backup_dir"].exists() and not env["lock"].exists()


def test_regression_unclassified_error_propagates_current_behavior(env, monkeypatch):
    """현재 동작 기록: TimeoutExpired·OSError 외 예외는 분류하지 않고 전파한다(최종 예외 정책 결정 아님)."""
    def _raise():
        raise RuntimeError("unexpected (test)")
    monkeypatch.setattr(rms, "run_regression", _raise)
    before = _snap(env)
    with pytest.raises(RuntimeError):
        rms.promote(SLUG)
    assert _snap(env) == before and not env["backup_dir"].exists() and not env["lock"].exists()


# ── D. 잠금 토큰 기록·정리 실패 ──────────────────────────────────────────────
def test_lock_token_write_failure_keeps_original_error(env, monkeypatch):
    lock = env["lock"]
    real_write, real_unlink = os.write, os.unlink

    def _write_fail(fd, data):
        raise OSError(28, "no space (test)")

    def _unlink(p, *a, **k):
        if Path(p) == lock:
            raise PermissionError(13, "lock busy (test)")
        return real_unlink(p, *a, **k)
    monkeypatch.setattr(rms.os, "write", _write_fail)
    monkeypatch.setattr(rms.os, "unlink", _unlink)
    try:
        with pytest.raises(OSError) as ei:
            with rms._rms_write_lock():
                pass
    finally:
        monkeypatch.setattr(rms.os, "write", real_write)
        monkeypatch.setattr(rms.os, "unlink", real_unlink)
    assert ei.value.errno == 28                                           # 원래 예외가 주된 예외
    notes = getattr(ei.value, "__notes__", [])
    assert any(str(lock) in n and "PermissionError" in n and "잠금 파일 정리 실패" in n for n in notes), notes
    assert lock.exists()                                                  # 강제 삭제 없음
    lock.unlink()                                                         # tmp_path 안 정리


# ── E. 임시 파일·오류 진단이 결과 메시지에 남는지 ─────────────────────────────
def _fail_replace_and_tmp_cleanup(monkeypatch, target: Path):
    real_replace, real_unlink = os.replace, os.unlink

    def _replace(src, dst, *a, **k):
        if Path(dst) == target:
            raise PermissionError(13, f"{target.name} busy (test)")
        return real_replace(src, dst, *a, **k)

    def _unlink(p, *a, **k):
        if Path(p).name.startswith(f".{target.name}.") and str(p).endswith(".tmp"):
            raise PermissionError(13, "tmp busy (test)")
        return real_unlink(p, *a, **k)
    monkeypatch.setattr(rms.os, "replace", _replace)
    monkeypatch.setattr(rms.os, "unlink", _unlink)
    return real_replace, real_unlink


def _restore_os(monkeypatch, real_replace, real_unlink):
    monkeypatch.setattr(rms.os, "replace", real_replace)
    monkeypatch.setattr(rms.os, "unlink", real_unlink)


def _take_single_leftover(env, target: Path) -> Path:
    leftovers = list(target.parent.glob(f".{target.name}.*.tmp"))
    assert len(leftovers) == 1, leftovers
    assert _tmp_leftovers(env) == [leftovers[0].name]                     # 이 테스트가 만든 것 외 잔여물 없음
    return leftovers[0]


def test_promote_error_message_includes_original_error_and_cleanup_note(env, monkeypatch):
    master_raw = env["master"].read_bytes()
    reals = _fail_replace_and_tmp_cleanup(monkeypatch, env["master"])
    r = rms.promote(SLUG, skip_regression=True)
    _restore_os(monkeypatch, *reals)
    assert r["status"] == "ERROR" and r["stage"] == "master", r
    left = _take_single_leftover(env, env["master"])
    assert "busy (test)" in r["message"] and "임시 파일 정리 실패" in r["message"] and left.name in r["message"]
    assert env["master"].read_bytes() == master_raw and not env["lock"].exists()
    left.unlink()
    assert _tmp_leftovers(env) == []


def test_draft_write_error_message_includes_cleanup_note(env, monkeypatch):
    draft = _full_draft(status="DRAFT")
    _write(env["draft"], yaml.safe_dump(draft, allow_unicode=True, sort_keys=False))
    draft_raw = env["draft"].read_bytes()
    reals = _fail_replace_and_tmp_cleanup(monkeypatch, env["draft"])
    r = rms.approve_draft(SLUG)
    _restore_os(monkeypatch, *reals)
    assert r["status"] == "ERROR" and r["stage"] == "draft", r
    left = _take_single_leftover(env, env["draft"])
    assert "busy (test)" in r["message"] and "임시 파일 정리 실패" in r["message"] and left.name in r["message"]
    assert env["draft"].read_bytes() == draft_raw and not env["lock"].exists()
    left.unlink()
    assert _tmp_leftovers(env) == []


# ── F. 경로 해석·백업 정보 오류 ──────────────────────────────────────────────
@pytest.mark.parametrize("exc", [OSError(5, "resolve failed (test)"), RuntimeError("symlink loop (test)")])
def test_rel_resolve_failure_falls_back_to_raw_path(env, monkeypatch, exc):
    real_resolve = Path.resolve
    backup_dir = env["backup_dir"]

    def _resolve(self, *a, **k):
        # 백업 파일이 만들어진 뒤 _rel()이 부를 때만 실패(conftest 보호 장치가 교체 전에 부르는 resolve는 통과)
        if self.parent == backup_dir and self.name.startswith("legal_basis.master.") and self.exists():
            raise exc
        return real_resolve(self, *a, **k)
    monkeypatch.setattr(Path, "resolve", _resolve)
    r = rms.promote(SLUG, skip_regression=True)
    monkeypatch.setattr(Path, "resolve", real_resolve)
    assert r["status"] == "PROMOTED", r
    backups = list(backup_dir.iterdir())
    assert len(backups) == 1 and r["backup"]["path"] == str(backups[0])  # 표시용 경로만 원래 문자열로
    assert r["backup"]["sha256"] == hashlib.sha256(backups[0].read_bytes()).hexdigest()


def test_backup_info_error_is_error_stage_backup_not_promoted(env, monkeypatch):
    def _rel_fail(path):
        raise RuntimeError("rel failed (test)")
    monkeypatch.setattr(rms, "_rel", _rel_fail)
    before = _snap(env)
    r = rms.promote(SLUG, skip_regression=True)
    assert r["status"] == "ERROR" and r["stage"] == "backup" and r["completed"] == ["backup"], r
    assert "RuntimeError" in r["message"]
    assert len(list(env["backup_dir"].iterdir())) == 1                    # 만들어진 백업은 지우지 않음
    assert _snap(env) == before and not env["lock"].exists()              # master·draft·AUDIT 불변
    assert env["calls"]["notify"] == []
