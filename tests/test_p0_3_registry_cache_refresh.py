# -*- coding: utf-8 -*-
"""P0-3(2026-12-14): registry_loader 캐시는 소스 파일이 바뀌면 다시 읽는다.

RMS 승격(scripts/rms_promote.py)은 별도 프로세스에서 legal_basis.master.yaml을 바꾼다.
같은 프로세스의 invalidate() 없이도 FastAPI(장기 실행 프로세스)가 새 값을 읽어야 한다.
모든 경로는 tmp_path로 바꾼다(운영 docs/ 미접근).
"""
import subprocess
import sys

import pytest

import modules.registry_loader as RL


@pytest.fixture
def reg(tmp_path, monkeypatch):
    auto, cur = tmp_path / "auto.yaml", tmp_path / "master.yaml"
    lm, rg = tmp_path / "legal_master", tmp_path / "registry"
    lm.mkdir()
    rg.mkdir()
    monkeypatch.setattr(RL, "_AUTO_PATH", auto)
    monkeypatch.setattr(RL, "_CURATED_PATH", cur)
    monkeypatch.setattr(RL, "_LM_DIR", lm)
    monkeypatch.setattr(RL, "_REG_DIR", rg)
    RL.invalidate()
    yield {"auto": auto, "cur": cur, "lm": lm, "rg": rg}
    RL.invalidate()   # tmp 데이터가 다른 테스트 캐시로 새지 않게


def _w(path, text):
    path.write_text(text, encoding="utf-8")


def test_master_change_is_picked_up_without_invalidate(reg):
    _w(reg["cur"], "calc-a:\n  rate: 0.045\n")
    assert RL.load_registry()["calc-a"]["rate"] == 0.045
    _w(reg["cur"], "calc-a:\n  rate: 0.0475\n")
    assert RL.load_registry()["calc-a"]["rate"] == 0.0475


def test_unchanged_files_reuse_cache(reg):
    _w(reg["cur"], "calc-a:\n  rate: 1\n")
    first = RL.load_registry()
    assert RL.load_registry() is first


def test_change_made_by_another_process_is_picked_up(reg):
    """rms_promote.py 처럼 다른 프로세스가 파일을 바꾼 경우."""
    _w(reg["cur"], "calc-a:\n  rate: 0.09\n")
    assert RL.load_registry()["calc-a"]["rate"] == 0.09
    code = ("import sys, pathlib; pathlib.Path(sys.argv[1]).write_text("
            "'calc-a:\\n  rate: 0.095\\n  promoted: true\\n', encoding='utf-8')")
    subprocess.run([sys.executable, "-c", code, str(reg["cur"])], check=True)
    got = RL.load_registry()["calc-a"]
    assert got["rate"] == 0.095 and got["promoted"] is True


def test_auto_and_master_precedence_kept(reg):
    _w(reg["auto"], "calc-a:\n  v: auto\ncalc-b:\n  v: auto\n")
    _w(reg["cur"], "calc-a:\n  v: master\n")
    r = RL.load_registry()
    assert r["calc-a"]["v"] == "master" and r["calc-b"]["v"] == "auto"
    reg["auto"].unlink()
    assert "calc-b" not in RL.load_registry()


def test_registry_v3_dir_file_added_changed_removed(reg):
    _w(reg["rg"] / "a.yaml", "slug-a:\n  status: HOLD\n")
    assert RL.load_registry_v3()["slug-a"]["status"] == "HOLD"
    _w(reg["rg"] / "a.yaml", "slug-a:\n  status: READY\n")
    assert RL.load_registry_v3()["slug-a"]["status"] == "READY"
    _w(reg["rg"] / "b.yaml", "slug-b:\n  status: READY\n")
    assert set(RL.load_registry_v3()) == {"slug-a", "slug-b"}
    (reg["rg"] / "b.yaml").unlink()
    assert set(RL.load_registry_v3()) == {"slug-a"}


def test_legal_master_dir_change_is_picked_up(reg):
    _w(reg["lm"] / "labor.yaml", "act_1:\n  forbidden_phrases: []\n")
    assert RL.load_legal_master()["act_1"]["forbidden_phrases"] == []
    _w(reg["lm"] / "labor.yaml", "act_1:\n  forbidden_phrases: [금지]\n")
    assert RL.load_legal_master()["act_1"]["forbidden_phrases"] == ["금지"]


def test_broken_yaml_after_change_still_raises(reg):
    """재로딩이 파싱 오류를 빈 레지스트리로 숨기지 않는다(CQ-06 유지)."""
    _w(reg["cur"], "calc-a:\n  rate: 1\n")
    RL.load_registry()
    _w(reg["cur"], "calc-a: [unclosed\n")
    with pytest.raises(Exception):
        RL.load_registry()


def test_force_still_reloads(reg):
    _w(reg["cur"], "calc-a:\n  rate: 1\n")
    first = RL.load_registry()
    assert RL.load_registry(force=True) is not first
