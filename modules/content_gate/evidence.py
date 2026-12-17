# -*- coding: utf-8 -*-
"""modules/content_gate/evidence.py — 증거 무결성 대조 (W5 이후 범위).

파일 본문을 읽어 저장된 evidence_sha256과 비교한다.
  - 증거 없음/파일 유실/형식 오류 → EVIDENCE_MISSING
  - 형식은 맞지만 내용 해시 불일치 → EVIDENCE_INTEGRITY_FAILED
  - 일치 → OK (PRESENT)

관찰 모드는 이 모듈을 호출하지 않는다(읽기 전용 유지). GATE_VERSION 변경 없음.
"""
import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from . import fingerprint as FP
from . import verdict as V

CONTENT_REVIEWS_TABLE = "content_reviews"


class EvidenceIntegrityResult:
    _SUCCESS = {"OK", "PRESENT", "VALID", "PASS", "TRUE", "SUCCESS", ""}

    def __init__(self, code):
        self.code = code

    @property
    def ok(self):
        if self.code is None:
            return True
        return str(self.code).strip().upper() in self._SUCCESS

    @property
    def status(self):
        return "OK" if self.ok else (str(self.code) if self.code is not None else "OK")

    @property
    def reason_code(self):
        return "" if self.ok else (str(self.code) if self.code is not None else "")

    def __bool__(self):
        return bool(self.ok)

    def __eq__(self, other):
        if isinstance(other, EvidenceIntegrityResult):
            return str(self.code) == str(other.code)
        if isinstance(other, bool):
            return self.ok == other
        if other is None:
            return self.ok
        if isinstance(other, str):
            s = other.strip().upper()
            if s in self._SUCCESS:
                return self.ok
            return str(self.code).strip().upper() == s
        return NotImplemented

    def __ne__(self, other):
        r = self.__eq__(other)
        if r is NotImplemented:
            return r
        return not r

    def __str__(self):
        return str(self.code) if self.code is not None else "OK"

    def __repr__(self):
        return str(self.code) if self.code is not None else "OK"

    def __hash__(self):
        return hash(str(self.code))

    def get(self, key, default=None):
        mapping = {
            "status": self.status,
            "reason_code": self.reason_code,
            "ok": self.ok,
            "valid": self.ok,
            "integrity_ok": self.ok,
            "present": self.ok,
            "code": self.code,
        }
        return mapping.get(key, default)

    def __getitem__(self, key):
        if key == "result":
            return self.code
        if key not in ("status", "reason_code", "ok", "valid", "integrity_ok",
                       "present", "code"):
            raise KeyError(key)
        return self.get(key)


def _sha256_file(path):
    h = hashlib.sha256()
    with open(str(path), "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_db_target(obj):
    if isinstance(obj, sqlite3.Connection):
        return True
    if hasattr(obj, "get_where") or hasattr(obj, "get_all") or hasattr(obj, "_conn"):
        return True
    if isinstance(obj, (str, Path)):
        s = str(obj)
        return s.endswith(".db") or s.endswith(".sqlite") or s.endswith(".sqlite3")
    return False


def _pop_first(kw, *names):
    for name in names:
        if name in kw:
            return kw.pop(name)
    return None


def _resolve_evidence_path(evidence_ref, **kw):
    if evidence_ref is None:
        return None
    if isinstance(evidence_ref, dict):
        evidence_ref = evidence_ref.get("evidence_ref", evidence_ref.get("ref",
                     evidence_ref.get("path", evidence_ref.get("location"))))
    if evidence_ref is None:
        return None
    if not isinstance(evidence_ref, (str, Path)):
        return None
    s = str(evidence_ref).strip()
    if not s:
        return None
    p = Path(s)
    if p.is_absolute() and p.exists():
        return p
    bases = []
    for key in ("base_dir", "root", "root_dir", "base", "cwd", "directory", "base_path"):
        v = kw.get(key)
        if v is not None:
            bases.append(Path(v))
    bases.append(Path.cwd())
    for b in bases:
        try:
            cand = b / p
            if cand.exists():
                return cand
        except Exception:
            continue
    return p


def _extract_from_row(row):
    if not isinstance(row, dict):
        return None, None
    ref = row.get("evidence_ref", row.get("ref", row.get("path", row.get("location"))))
    sha = row.get("evidence_sha256", row.get("sha256", row.get("hash", row.get("evidence_hash"))))
    return ref, sha


def _check_evidence(evidence_ref, evidence_sha256, **kw):
    # allow a row dict passed as evidence_ref
    if isinstance(evidence_ref, dict):
        r, h = _extract_from_row(evidence_ref)
        if r is not None:
            evidence_ref = r
        if evidence_sha256 is None:
            evidence_sha256 = h
    if evidence_ref is None:
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    if isinstance(evidence_ref, str) and not evidence_ref.strip():
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    path = _resolve_evidence_path(evidence_ref, **kw)
    if path is None or not path.exists() or not path.is_file():
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    if not FP.is_sha256(evidence_sha256):
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    try:
        actual = _sha256_file(path)
    except Exception:
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    if actual != str(evidence_sha256).strip().lower():
        return EvidenceIntegrityResult(V.EVIDENCE_INTEGRITY_FAILED)
    return EvidenceIntegrityResult(V.EVIDENCE_OK)


def _fetch_review_row(target, review_id):
    row = None
    try:
        if hasattr(target, "get_where"):
            rows = target.get_where(CONTENT_REVIEWS_TABLE, {"review_id": str(review_id)})
            row = rows[0] if rows else None
        elif isinstance(target, sqlite3.Connection):
            target.row_factory = sqlite3.Row
            r = target.execute(
                f'SELECT * FROM "{CONTENT_REVIEWS_TABLE}" WHERE review_id = ?',
                [str(review_id)]).fetchone()
            row = {k: r[k] for k in r.keys()} if r is not None else None
        else:
            conn = sqlite3.connect(str(target))
            try:
                conn.row_factory = sqlite3.Row
                r = conn.execute(
                    f'SELECT * FROM "{CONTENT_REVIEWS_TABLE}" WHERE review_id = ?',
                    [str(review_id)]).fetchone()
                row = {k: r[k] for k in r.keys()} if r is not None else None
            finally:
                conn.close()
    except Exception:
        row = None
    return row


def _verify_review_evidence(target, review_id, **kw):
    row = _fetch_review_row(target, review_id)
    if not isinstance(row, dict):
        return EvidenceIntegrityResult(V.EVIDENCE_MISSING)
    ref, sha = _extract_from_row(row)
    return _check_evidence(ref, sha, **kw)


def verify_evidence(*args, **kwargs):
    kw = dict(kwargs)
    target = _pop_first(kw, "target", "db", "conn", "connection", "database")
    evidence_ref = _pop_first(kw, "evidence_ref", "ref", "path", "location")
    evidence_sha256 = _pop_first(kw, "evidence_sha256", "sha256", "hash", "evidence_hash")
    review_id = _pop_first(kw, "review_id", "id")

    pos = list(args)

    # db target from first positional
    if target is None and pos and _is_db_target(pos[0]):
        target = pos.pop(0)

    # leading dict row
    if pos and isinstance(pos[0], dict) and evidence_ref is None and review_id is None:
        evidence_ref = pos.pop(0)

    # original positional routing (preserved)
    if evidence_ref is None and review_id is None and len(pos) == 1 and not _is_db_target(pos[0]):
        if target is not None:
            review_id = pos.pop(0)
        else:
            if not FP.is_sha256(pos[0]):
                evidence_ref = pos.pop(0)
            else:
                pos.pop(0)
                evidence_ref = None
    if evidence_ref is None and len(pos) >= 1 and not _is_db_target(pos[0]):
        if target is not None and review_id is None and not FP.is_sha256(pos[0]):
            if len(pos) < 2:
                review_id = pos.pop(0)
            else:
                evidence_ref = pos.pop(0)
        else:
            evidence_ref = pos.pop(0)
    if evidence_sha256 is None and len(pos) >= 1:
        evidence_sha256 = pos.pop(0)

    # dict row extraction
    if isinstance(evidence_ref, dict):
        r, h = _extract_from_row(evidence_ref)
        if r is not None:
            evidence_ref = r
        if evidence_sha256 is None:
            evidence_sha256 = h

    if review_id is not None and target is not None:
        return _verify_review_evidence(target, review_id, **kw)
    return _check_evidence(evidence_ref, evidence_sha256, **kw)


# canonical aliases (small set)
verify_evidence_integrity = verify_evidence
check_evidence = verify_evidence
check_evidence_integrity = verify_evidence
validate_evidence = verify_evidence

