# -*- coding: utf-8 -*-
"""modules/deploy_freeze.py — 계산기 배포 동결 플래그(CALCMATE-PUBLIC-SAFETY-DEPLOY-FREEZE, 안 B2).

계산기 산출물을 바꾸거나 공개할 수 있는 서버 경로(P1 계산기별 Deploy, P2 전체 사이트
재빌드, P7 calc_webapp 스케줄러)는 진입 직후 is_frozen()을 확인해 동결 중이면 아무 작업도
하지 않고 차단한다. 사이트 공통 페이지(P3)·블로그 경로는 대상이 아니다.

운영 _site 계산기 파일 쓰기도 쓰기 직전에 차단한다(2026-10-17): modules/site_snapshot.
write_site_snapshot()(Build·생성 저장 직후 Build·미리보기 저장·검수 승인이 공유)과
scripts/_rebuild_site.py 직접 실행. 운영 _site 밖(tmp 등) 쓰기와 읽기 전용 미리보기는 허용한다.

동결 상태는 저장소 루트의 표식 파일 data/workspace/DEPLOY_FREEZE 존재 여부로 정한다
(data/workspace/* 는 .gitignore 대상 — 로컬 운영 상태이며 커밋되지 않는다).
표식 파일 존재를 확인할 수 없으면(권한·I/O 오류) 동결로 간주한다(fail-closed).

CALCMATE_DEPLOY_FREEZE_MARKER 환경변수는 '추가' 동결 표식 경로만 지정한다(M4-c D.4·D.5).
저장소 기준 표식(DEFAULT_MARKER)은 환경변수와 무관하게 항상 검사하므로, 환경변수로
동결을 해제할 수 없다. 테스트의 동결 해제는 프로세스 안에서
monkeypatch.setattr(deploy_freeze, "DEFAULT_MARKER", 임시 경로)로 격리한다.
"""
import os
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MARKER = _REPO_ROOT / "data" / "workspace" / "DEPLOY_FREEZE"
MARKER_ENV = "CALCMATE_DEPLOY_FREEZE_MARKER"

FROZEN_MESSAGE = ("🔒 배포 동결 중 — 계산기 Deploy/전체 재빌드/자동 생성과 운영 _site 쓰기(Build)가 일시 중지되었습니다"
                  "(data/workspace/DEPLOY_FREEZE). 해제는 별도 승인 후 표식 파일을 제거하세요.")


def marker_path() -> Path:
    """저장소 기준 표식 경로. 환경변수로 바뀌지 않는다(M4-c D.4)."""
    return DEFAULT_MARKER


def extra_marker_path():
    """CALCMATE_DEPLOY_FREEZE_MARKER 로 지정한 추가 표식 경로(없으면 None). 동결을 더할 수만 있다."""
    override = os.environ.get(MARKER_ENV)
    return Path(override) if override else None


def _marker_present(p: Path) -> bool:
    # 깨진 심볼릭 링크도 표식이 있는 것으로 본다(판정 불명확 → 동결, M4-c).
    return p.exists() or p.is_symlink()


def is_frozen() -> bool:
    """동결이면 True. 저장소 기준 표식 또는 추가 표식 중 하나라도 있으면 동결.
    어느 쪽이든 확인 자체가 실패하면 True(fail-closed)."""
    try:
        if _marker_present(marker_path()):
            return True
    except Exception:
        return True
    try:
        extra = extra_marker_path()
        if extra is not None and _marker_present(extra):
            return True
    except Exception:
        return True
    return False
