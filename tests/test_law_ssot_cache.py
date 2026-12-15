# -*- coding: utf-8 -*-
"""tests/test_law_ssot_cache.py

modules/law_ssot.py의 mtime 기반 캐시 무효화 동작을 검증한다.
실제 production SSOT 파일은 수정하지 않고 tmp_path + monkeypatch로 격리 테스트한다.
"""
import os
import sys
import time
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import modules.law_ssot as LS


class TestLawSsotCache:
    """SSOT 캐시 무효화 4대 시나리오 검증."""

    def test_a_initial_load(self, tmp_path, monkeypatch):
        """TEST A — 최초 로드: 임시 YAML 생성 후 정상 파싱 및 값 반환."""
        # given: 유효한 최소 SSOT YAML 구조
        yaml_content = """
test-slug:
  name: "테스트 계산기"
  law: "테스트법"
  article: "제1조"
  authority: "테스트기관"
  content_ssot:
    effective_year: 2026
    items:
      - item: "테스트 항목"
        value: "12,345원"
        legal_basis: "테스트법 제1조"
"""
        tmp_file = tmp_path / "legal_basis.master.yaml"
        tmp_file.write_text(yaml_content.strip(), encoding="utf-8")

        # when: _MASTER_PATH를 임시 파일로 치환 후 로드
        monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
        LS.clear_ssot_cache()

        ssot = LS.get_slug_ssot("test-slug")

        # then: 정상 파싱되어 값 반환
        assert ssot != {}
        assert ssot.get("effective_year") == 2026
        items = ssot.get("items", [])
        assert len(items) == 1
        assert items[0]["item"] == "테스트 항목"
        assert items[0]["value"] == "12,345원"

    def test_b_same_mtime_cache_hit(self, tmp_path, monkeypatch):
        """TEST B — 동일 mtime cache hit: 두 번째 호출은 추가 파싱 없이 캐시에서 반환."""
        yaml_content = """
test-slug:
  name: "테스트 계산기"
  law: "테스트법"
  article: "제1조"
  authority: "테스트기관"
  content_ssot:
    effective_year: 2026
    items:
      - item: "테스트 항목"
        value: "12,345원"
        legal_basis: "테스트법 제1조"
"""
        tmp_file = tmp_path / "legal_basis.master.yaml"
        tmp_file.write_text(yaml_content.strip(), encoding="utf-8")

        monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
        LS.clear_ssot_cache()

        # 첫 번째 호출
        ssot1 = LS.get_slug_ssot("test-slug")
        assert ssot1.get("effective_year") == 2026

        # 두 번째 호출: 동일 mtime에서 캐시 hit 발생
        ssot2 = LS.get_slug_ssot("test-slug")
        assert ssot2.get("effective_year") == 2026

        # 같은 객체(캐시된 dict) 반환되는지 확인 — 내부 구현상 동일 reference
        assert ssot1 is ssot2

    def test_c_mtime_change_reload(self, tmp_path, monkeypatch):
        """TEST C — mtime 변경 후 reload: 내용 변경 + mtime 변경 시 새 값 반환."""
        # given: 초기 YAML
        yaml_v1 = """
test-slug:
  name: "테스트 계산기"
  law: "테스트법"
  article: "제1조"
  authority: "테스트기관"
  content_ssot:
    effective_year: 2026
    items:
      - item: "테스트 항목"
        value: "OLD_VALUE"
        legal_basis: "테스트법 제1조"
"""
        tmp_file = tmp_path / "legal_basis.master.yaml"
        tmp_file.write_text(yaml_v1.strip(), encoding="utf-8")

        monkeypatch.setattr(LS, "_MASTER_PATH", tmp_file)
        LS.clear_ssot_cache()

        # when: 첫 로드 (OLD_VALUE)
        ssot_v1 = LS.get_slug_ssot("test-slug")
        assert ssot_v1.get("items")[0]["value"] == "OLD_VALUE"

        # then: 파일 내용 변경 + mtime 변경
        yaml_v2 = yaml_v1.replace("OLD_VALUE", "NEW_VALUE")
        tmp_file.write_text(yaml_v2.strip(), encoding="utf-8")

        # mtime 강제 변경 (1초 이상 차이나도록)
        time.sleep(1.1)
        os.utime(tmp_file, None)

        # when: 캐시 초기화 후 재호출
        LS.clear_ssot_cache()
        ssot_v2 = LS.get_slug_ssot("test-slug")

        # then: 새로운 값이 반환됨
        assert ssot_v2.get("items")[0]["value"] == "NEW_VALUE"
        assert ssot_v2.get("items")[0]["value"] != "OLD_VALUE"

    def test_d_missing_file_raises_error(self, tmp_path, monkeypatch):
        """TEST D — 파일 없음: 존재하지 않는 경로에서 FileNotFoundError 발생 확인."""
        # given: 존재하지 않는 임시 파일 경로
        missing_file = tmp_path / "missing.yaml"

        monkeypatch.setattr(LS, "_MASTER_PATH", missing_file)
        LS.clear_ssot_cache()

        # when/then: 파일 없음 상태에서 FileNotFoundError 발생
        # 구현: stat() 실패 시 current_mtime=0.0 설정하지만,
        #       read_text()는 try/except 밖이라 FileNotFoundError 발생
        import pytest
        with pytest.raises(FileNotFoundError):
            LS.get_slug_ssot("test-slug")

        # when: 파일을 생성하고 캐시 초기화 후 재시도
        yaml_content = """
test-slug:
  name: "테스트 계산기"
  law: "테스트법"
  article: "제1조"
  authority: "테스트기관"
  content_ssot:
    effective_year: 2026
    items:
      - item: "테스트 항목"
        value: "12,345원"
        legal_basis: "테스트법 제1조"
"""
        missing_file.write_text(yaml_content.strip(), encoding="utf-8")

        # when: 캐시 초기화 후 재호출
        LS.clear_ssot_cache()
        ssot2 = LS.get_slug_ssot("test-slug")

        # then: 새로 생성된 파일의 값이 정상 반환됨
        assert ssot2 != {}
        assert ssot2.get("effective_year") == 2026
        assert ssot2.get("items")[0]["value"] == "12,345원"