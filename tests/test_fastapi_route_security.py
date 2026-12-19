# -*- coding: utf-8 -*-
"""tests/test_fastapi_route_security.py — 전체 API 권한 표면 검증 (STEP 18-N).

STEP 18-M에서 발견된 문제(app.routes를 얕게 순회해 nested router 내부의 실제
endpoint를 하나도 검사하지 못한 채 vacuously PASS하던 기존 security 테스트들)를
바로잡기 위해, tests/_route_utils.py의 collect_routes()로 실제 등록된 모든
route를 재귀적으로 수집해 검사한다. 실제 endpoint를 호출하지 않는다 — route
"존재 여부"만 확인한다(§11).
"""
import sys
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from _route_utils import collect_routes, write_routes

# STEP 18-N 시점엔 2개였다. STEP 18-R에서 Publish Edit/Trash/Restore 3개가
# require_admin() 뒤에서 정당하게 추가되어 5개, STEP 4-F에서 Settings General
# PATCH가 동일하게 require_admin() 뒤에서 추가되어 6개, STEP 4-H-2에서
# Calculator checklist PATCH가 추가되어 9개, STEP 4-H-5에서 Calculator 생성
# (Mode A) POST가 추가되어 10개, P0-2에서 Calculator build/deploy POST 2개가
# require_admin() 뒤에서 정당하게 추가되어 12개, P0-4에서 Calculator 콘텐츠 생성
# (SEO/FAQ/본문/이미지/전체) POST 5개가 require_admin() 뒤에서 정당하게 추가되어 17개,
# P0-5에서 Mode B(Contract 기반 생성) POST 4개가 require_admin() 뒤에서 정당하게
# 추가되어 21개, STEP S1에서 Human Review Approval POST 2개가 추가되어 23개,
# STEP S3에서 실질 헬스체크 재실행 POST 1개가 require_admin() 뒤에서 정당하게
# 추가되어 24개, STEP S5에서 Cost Manager 수동 재개/Retry Queue 수동 재시도 POST
# 2개가 추가되어 26개, STEP S6에서 Retry Queue 수동 제거 POST가 추가되어 27개,
# STEP S8에서 Strategy Room 실행 POST가 추가되어 28개, STEP S10에서 Content Sync
# 수동 실행 POST가 추가되어 29개, STEP S11에서 계산기 생성 Quick Action 수동
# 실행 POST가 추가되어 30개, STEP S12에서 파이프라인 실행(전량) Quick Action
# 수동 실행 POST가 추가되어 31개, STEP S13에서 통합 실행(▶ 실행) Quick Action
# 수동 실행 POST가 추가되어 32개, STEP P2-06에서 Site Management 생성/Import
# POST 2개가 추가되어 34개, STEP P2-07에서 사이트 기본 정보 수정(PUT) 1개와
# Override 저장/초기화 POST 2개가 require_admin() 뒤에서 정당하게 추가되어 37개,
# STEP P2-08에서 Activate/Deactivate/Archive/Restore POST 4개가 require_admin()
# 뒤에서 정당하게 추가되어 41개, STEP P2-09에서 Hard Delete(DELETE) 1개와
# Clone(POST) 1개가 require_admin() 뒤에서 정당하게 추가되어 43개, STEP
# P2-14에서 Settings Image-gen/Google 연동 PATCH 1개가 require_admin() 뒤에서
# 정당하게 추가되어 이제 44개가 맞다(§14).
EXPECTED_WRITE_ROUTES = frozenset({
    ("/api/scheduler/blog/config", "PATCH"),
    ("/api/scheduler/blog/run-once", "POST"),
    ("/api/publish/{article_id}/edit", "POST"),
    ("/api/trash/{article_id}", "POST"),
    ("/api/trash/{article_id}/restore", "POST"),
    ("/api/settings/general", "PATCH"),
    ("/api/settings/image-google", "PATCH"),
    # STEP 4-G: Calculator Formula PATCH가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/formula", "PATCH"),
    # STEP 4-H-1: Calculator promote POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/promote", "POST"),
    # STEP 4-H-2: Calculator checklist PATCH가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/checklist", "PATCH"),
    # STEP 4-H-5: Calculator 생성(Mode A) POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/generate", "POST"),
    # P0-2: Calculator build/deploy POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/build", "POST"),
    ("/api/calculators/{slug}/deploy", "POST"),
    # P0-4: Calculator 콘텐츠 생성(SEO/FAQ/본문/이미지/전체) POST 5개가 require_admin()
    # 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/content/seo", "POST"),
    ("/api/calculators/{slug}/content/faq", "POST"),
    ("/api/calculators/{slug}/content/body", "POST"),
    ("/api/calculators/{slug}/content/image", "POST"),
    ("/api/calculators/{slug}/content/generate", "POST"),
    # P0-5: Mode B(Contract 기반 생성) POST 4개가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/generate/contract", "POST"),
    ("/api/calculators/generate/contract/slug-check", "POST"),
    ("/api/calculators/generate/contract/validate", "POST"),
    ("/api/calculators/generate/contract/{job_id}/save", "POST"),
    # STEP S1: Human Review Approval POST 2개가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/calculators/{slug}/review/approve", "POST"),
    ("/api/calculators/{slug}/review/unapprove", "POST"),
    # STEP S3: 실질 헬스체크(외부 서비스) 재실행 POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/health/external/run", "POST"),
    # STEP S5: Cost Manager 수동 재개 / Retry Queue 수동 재시도 POST 2개가
    # require_admin() 뒤에서 정당하게 추가됨.
    ("/api/costs/resume", "POST"),
    ("/api/costs/retry", "POST"),
    # STEP S6: Retry Queue 수동 제거 POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/costs/remove", "POST"),
    # STEP S8: Strategy Room 실행 POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/strategy-room/run", "POST"),
    # STEP S10: Content Sync 수동 실행 POST가 require_admin() 뒤에서 정당하게 추가됨.
    ("/api/scheduler/content-sync/run-once", "POST"),
    # STEP S11: Dashboard Quick Action 「계산기 생성」 수동 실행 POST가 require_admin()
    # 뒤에서 정당하게 추가됨(/api/scheduler/calculator/status의 GET과는 별개).
    ("/api/scheduler/calculator/run-once", "POST"),
    # STEP S12: Dashboard Quick Action 「파이프라인 실행(전량)」 수동 실행 POST가
    # require_admin() 뒤에서 정당하게 추가됨(/api/scheduler/blog/run-once와는 다른 함수).
    ("/api/scheduler/pipeline/run-once", "POST"),
    # STEP S13: Dashboard Quick Action 「▶ 실행」(통합 실행) 수동 실행 POST가
    # require_admin() 뒤에서 정당하게 추가됨(새 pipeline이 아니라 S11/S12 서비스를 재사용하는 dispatcher).
    ("/api/scheduler/integrated/run-once", "POST"),
    # STEP P2-06: Site Management 생성/Import POST 2개가 require_admin() 뒤에서
    # 정당하게 추가됨(P2-04의 GET /api/sites 조회와는 별개 endpoint).
    ("/api/sites", "POST"),
    ("/api/sites/import", "POST"),
    # STEP P2-07: 사이트 기본 정보 수정(PUT)/Override 저장·초기화(POST)가
    # require_admin() 뒤에서 정당하게 추가됨.
    ("/api/sites/{site_id}", "PUT"),
    ("/api/sites/{site_id}/override", "POST"),
    ("/api/sites/{site_id}/override/reset", "POST"),
    # STEP P2-08: Activate/Deactivate/Archive/Restore POST 4개가
    # require_admin() 뒤에서 정당하게 추가됨.
    ("/api/sites/{site_id}/activate", "POST"),
    ("/api/sites/{site_id}/deactivate", "POST"),
    ("/api/sites/{site_id}/archive", "POST"),
    ("/api/sites/{site_id}/restore", "POST"),
    # STEP P2-09: Hard Delete(DELETE)/Clone(POST)가 require_admin() 뒤에서
    # 정당하게 추가됨(이 프로젝트 전체에서 처음 등록되는 DELETE).
    ("/api/sites/{site_id}", "DELETE"),
    ("/api/sites/{site_id}/clone", "POST"),
    # CALCMATE-BLOG-PUBLISHING-POLICY-FASTAPI-REACT-CONNECTION-IMPLEMENT-01:
    # Publishing Policy/Auto Publishing PATCH 2개가 require_admin() 뒤에서
    # 정당하게 추가되어 이제 46개다(§WRITE-SURFACE-FIX-01).
    ("/api/scheduler/publishing-policy", "PATCH"),
    ("/api/scheduler/auto-publishing", "PATCH"),
    # CALCMATE-MIGRATION-C-TEST-CONTRACT-FIX-02: Streamlit→FastAPI 이관(A 커밋 9b9f979)으로
    # 추가된 write route 46개 — 전부 require_admin() 뒤에 있음을 확인한 뒤 등록(이제 92개).
    # AI Assistant / AI Workspace
    ("/api/assistant/chat", "POST"),
    ("/api/assistant/files/create", "POST"),
    ("/api/assistant/files/list", "POST"),
    ("/api/assistant/files/preview", "POST"),
    ("/api/assistant/files/read", "POST"),
    ("/api/assistant/files/write", "POST"),
    ("/api/assistant/memory", "POST"),
    ("/api/assistant/tasks", "POST"),
    ("/api/assistant/tasks/{task_id}", "PATCH"),
    ("/api/workspace/chat", "POST"),
    ("/api/workspace/files/create", "POST"),
    ("/api/workspace/files/preview", "POST"),
    ("/api/workspace/files/sandbox", "POST"),
    ("/api/workspace/files/write", "POST"),
    # App Factory AI 추천 / Contract / Mode A preview / GAP-01·02
    ("/api/calculators/ai/suggest-formula", "POST"),
    ("/api/calculators/ai/suggest-idea", "POST"),
    ("/api/calculators/ai/suggest-mode", "POST"),
    ("/api/calculators/ai/suggest-spec", "POST"),
    ("/api/calculators/ai/suggest-tier", "POST"),
    ("/api/calculators/ai/tier2b-keywords", "POST"),
    ("/api/calculators/generate/contract/slug-suggest", "POST"),
    ("/api/calculators/generate/contract/{job_id}/confirm-formula", "POST"),
    ("/api/calculators/generate/preview", "POST"),
    ("/api/calculators/generate/preview/{job_id}/discard", "POST"),
    ("/api/calculators/generate/preview/{job_id}/save", "POST"),
    ("/api/calculators/{slug}/delete/confirm", "POST"),
    ("/api/calculators/{slug}/delete/prepare", "POST"),
    ("/api/calculators/{slug}/status", "POST"),
    # CALCMATE-CQ05(2026-10-17 사용자 승인): 계산기 품질강화 쓰기 route 5개 — 전부 require_admin()
    # 뒤에 있고 HARDEN-01(localhost Host/Origin guard)을 거친다(이제 97개). 관리자 권한은 이 파일이 아니라
    # 각 기능 테스트(401/403)가 검증한다.
    # - Mode A 미리보기 formula 확정: body 없음, 서버가 Job의 formula를 재검증해 in-memory Job 결과에만
    #   확정 이력을 남긴다(DB·Registry 쓰기 없음, 저장된 Job 거부). tests/test_mode_a_formula_confirm.py
    ("/api/calculators/generate/preview/{job_id}/confirm-formula", "POST"),
    # - 고아 복구 prepare: 쓰기 없는 진단, 판정을 모두 통과할 때만 1회용 토큰(120초). tests/test_orphan_recovery.py
    ("/api/calculators/orphan-recovery/prepare/{slug}", "POST"),
    # - 고아 복구 confirm: 토큰·confirm_slug·관리자 지정 tier 확인 → 잠금 안 재진단·fingerprint 비교 →
    #   v3에 HOLD 엔트리 1개만 기록(DB·템플릿·registry_auto 무변경). tests/test_orphan_recovery.py
    ("/api/calculators/orphan-recovery/confirm/{slug}", "POST"),
    # - 저장된 Mode A formula 재확정: body formula_sha256이 현재 formula 해시와 일치해야 하고 HOLD 엔트리에만
    #   확정 이력을 기록(status 무변경). 해시 일치는 사람 검토의 증명이 아니다. tests/test_cq05_safe_batch.py
    ("/api/calculators/{slug}/formula/confirm", "POST"),
    # - 빈 체크리스트 재생성: 체크리스트가 빈 HOLD 엔트리에만 미체크 항목을 생성, 기존 항목은 덮어쓰지
    #   않고 거부. tests/test_cq05_safe_batch.py
    ("/api/calculators/{slug}/checklist/regenerate", "POST"),
    # Scheduler (oneoff / webapp / content-sync 복구 / run-one / planner / topic reconciliation)
    ("/api/scheduler/blog/oneoff", "POST"),
    ("/api/scheduler/blog/run-once/oneoff", "POST"),
    ("/api/scheduler/calculator-webapp/run-once", "POST"),
    ("/api/scheduler/calculator/config", "PATCH"),
    ("/api/scheduler/content-sync/resume", "POST"),
    ("/api/scheduler/content-sync/retry", "POST"),
    ("/api/scheduler/pipeline/run-one", "POST"),
    ("/api/scheduler/planner/run-once", "POST"),
    ("/api/scheduler/topics/{topic_id}/revert-candidate", "POST"),
    ("/api/scheduler/topics/{topic_id}/wp-check", "POST"),
    # Settings (계산기 노출 / 운영 설정 / 연결 테스트)
    ("/api/settings/calculator-display", "PATCH"),
    ("/api/settings/operations", "PATCH"),
    ("/api/settings/telegram/test", "POST"),
    ("/api/settings/wordpress/test", "POST"),
    # Sites (사이트 공통 페이지 / GAP-03 전체 재빌드)
    ("/api/sites/pages/deploy", "POST"),
    ("/api/sites/pages/preview", "POST"),
    ("/api/sites/pages/save", "POST"),
    ("/api/sites/rebuild", "POST"),
    # CQ-16: 사람 검토·승인 큐 결정 기록 POST(require_admin)
    ("/api/review-queue/{item_id}/decision", "POST"),
})

# 참고용 read endpoint(§4의 명시 금지 목록에 대응하는 실제 존재 경로들).
CORE_GET_ROUTES = frozenset({
    "/api/settings",
    "/api/settings/general",
    "/api/settings/{section}",
    "/api/calculators/{slug}/formula",
    "/api/health",
    "/api/health/details",
    "/api/health/external",
    "/api/calculators",
    "/api/calculators/{slug}",
    "/api/logs/errors",
    "/api/logs/recent",
    "/api/logs/live",
    "/api/costs",
    "/api/workboard",
    "/api/pipeline/status",
    "/api/scheduler/blog/status",
    "/api/scheduler/blog/config",
    "/api/scheduler/blog/today",
    "/api/scheduler/blog/history",
    "/api/scheduler/calculator/status",
    "/api/scheduler/content-sync/status",
})


def _app():
    from api.main import app
    return app


# ── §9: collector가 실제로 route를 검사하는지 증명 ──────────────────────────

def test_collector_finds_a_nonzero_number_of_routes():
    routes = collect_routes(_app())
    assert len(routes) > 0


def test_collector_finds_all_known_core_get_routes():
    routes = collect_routes(_app())
    found_paths = {r.path for r in routes}
    missing = CORE_GET_ROUTES - found_paths
    assert missing == set(), f"collector가 실제 존재하는 route를 놓쳤다: {missing}"


def test_collector_finds_the_two_known_write_routes():
    """이 테스트가 실패한다면 collector가 다시 얕은 순회로 퇴행한 것이다 —
    반드시 nested router까지 내려가서 PATCH/POST를 찾아내야 한다."""
    routes = collect_routes(_app())
    found = {(r.path, m) for r in routes for m in r.methods}
    assert ("/api/scheduler/blog/config", "PATCH") in found
    assert ("/api/scheduler/blog/run-once", "POST") in found


# ── §5: 정확한 write surface assertion (개수/집합 일치, "없다"가 아니라 "정확히 이것") ──

def test_actual_write_surface_matches_expected_exactly():
    actual = frozenset(write_routes(_app()))
    assert actual == EXPECTED_WRITE_ROUTES, (
        f"실제 write route 집합이 예상과 다르다.\n"
        f"actual={sorted(actual)}\nexpected={sorted(EXPECTED_WRITE_ROUTES)}"
    )


def test_exactly_ten_write_routes_exist():
    assert len(write_routes(_app())) == 98  # CQ05 5개 + CQ-16 review-queue 1개 추가(92 → 98)


# ── §4: PUT/DELETE는 전체 API에 단 하나도 없어야 한다 ───────────────────────

def test_no_put_routes_exist_anywhere():
    """STEP P2-07 이전에는 PUT이 전혀 없었다. PUT /api/sites/{site_id}(사이트
    기본 정보 수정)만 require_admin() 뒤에서 정당하게 추가되어, 이제 그 하나만
    허용된다 — 그 외 PUT은 여전히 없어야 한다."""
    routes = collect_routes(_app())
    put_routes = [(r.path, "PUT") for r in routes if "PUT" in r.methods]
    assert put_routes == [("/api/sites/{site_id}", "PUT")]


def test_no_delete_routes_exist_anywhere():
    """STEP P2-09에서 DELETE /api/sites/{site_id}(Hard Delete)가 require_admin()
    뒤에서 정당하게 추가되었다 — 이 프로젝트 전체에서 처음 등록되는 DELETE다."""
    routes = collect_routes(_app())
    delete_routes = [(r.path, "DELETE") for r in routes if "DELETE" in r.methods]
    assert delete_routes == [("/api/sites/{site_id}", "DELETE")]


# ── §6: Settings write surface ───────────────────────────────────────────

def test_settings_get_routes_exist():
    routes = collect_routes(_app())
    paths = {r.path for r in routes if "GET" in r.methods}
    assert "/api/settings" in paths
    assert "/api/settings/{section}" in paths


def test_settings_has_only_the_general_write_route():
    """STEP 4-F: Settings General PATCH가, STEP P2-14: Image-Google PATCH가
    require_admin() 뒤에서 정당하게 추가되어 이제 2개다 — 그 외에는 여전히
    쓰기 route가 없어야 한다."""
    assert write_routes(_app(), prefix="/api/settings") == [
        ("/api/settings/calculator-display", "PATCH"),  # C-TEST-CONTRACT-FIX-02: 이관 추가분
        ("/api/settings/general", "PATCH"),
        ("/api/settings/image-google", "PATCH"),
        ("/api/settings/operations", "PATCH"),  # 이관 추가분
        ("/api/settings/telegram/test", "POST"),  # 이관 추가분
        ("/api/settings/wordpress/test", "POST"),  # 이관 추가분
    ]


# ── §7: Calculator write surface ─────────────────────────────────────────

def test_calculator_get_routes_exist():
    routes = collect_routes(_app())
    paths = {r.path for r in routes if "GET" in r.methods}
    assert "/api/calculators" in paths
    assert "/api/calculators/{slug}" in paths


def test_calculator_has_only_the_formula_promote_checklist_and_generate_write_routes():
    """STEP 4-G: Formula PATCH, STEP 4-H-1: promote POST, STEP 4-H-2: checklist
    PATCH, STEP 4-H-5: generate POST, P0-2: build/deploy POST, P0-4: 콘텐츠 생성 5개,
    P0-5: Mode B(Contract 기반 생성) 4개, STEP S1: Human Review Approval 2개가
    각각 require_admin() 뒤에서 정당하게 추가되어 이제 17개다 — 그 외에는 여전히
    쓰기 route가 없어야 한다."""
    assert sorted(write_routes(_app(), prefix="/api/calculators")) == [
        # APP-FACTORY-02: App Factory AI 추천 6종(require_admin)
        ("/api/calculators/ai/suggest-formula", "POST"),
        ("/api/calculators/ai/suggest-idea", "POST"),
        ("/api/calculators/ai/suggest-mode", "POST"),
        ("/api/calculators/ai/suggest-spec", "POST"),
        ("/api/calculators/ai/suggest-tier", "POST"),
        ("/api/calculators/ai/tier2b-keywords", "POST"),
        ("/api/calculators/generate", "POST"),
        ("/api/calculators/generate/contract", "POST"),
        ("/api/calculators/generate/contract/slug-check", "POST"),
        ("/api/calculators/generate/contract/slug-suggest", "POST"),  # APP-FACTORY-02
        ("/api/calculators/generate/contract/validate", "POST"),
        ("/api/calculators/generate/contract/{job_id}/confirm-formula", "POST"),  # APP-FACTORY-02
        ("/api/calculators/generate/contract/{job_id}/save", "POST"),
        # SMALL-GAPS-02: Mode A 생성 → 검토 → 저장/폐기(require_admin)
        ("/api/calculators/generate/preview", "POST"),
        ("/api/calculators/generate/preview/{job_id}/confirm-formula", "POST"),  # CQ05
        ("/api/calculators/generate/preview/{job_id}/discard", "POST"),
        ("/api/calculators/generate/preview/{job_id}/save", "POST"),
        ("/api/calculators/orphan-recovery/confirm/{slug}", "POST"),  # CQ05
        ("/api/calculators/orphan-recovery/prepare/{slug}", "POST"),  # CQ05
        ("/api/calculators/{slug}/build", "POST"),
        ("/api/calculators/{slug}/checklist", "PATCH"),
        ("/api/calculators/{slug}/checklist/regenerate", "POST"),  # CQ05
        ("/api/calculators/{slug}/content/body", "POST"),
        ("/api/calculators/{slug}/content/faq", "POST"),
        ("/api/calculators/{slug}/content/generate", "POST"),
        ("/api/calculators/{slug}/content/image", "POST"),
        ("/api/calculators/{slug}/content/seo", "POST"),
        ("/api/calculators/{slug}/delete/confirm", "POST"),  # GAP-02
        ("/api/calculators/{slug}/delete/prepare", "POST"),  # GAP-02
        ("/api/calculators/{slug}/deploy", "POST"),
        ("/api/calculators/{slug}/formula", "PATCH"),
        ("/api/calculators/{slug}/formula/confirm", "POST"),  # CQ05
        ("/api/calculators/{slug}/promote", "POST"),
        ("/api/calculators/{slug}/review/approve", "POST"),
        ("/api/calculators/{slug}/review/unapprove", "POST"),
        ("/api/calculators/{slug}/status", "POST"),  # GAP-01
    ]


# ── §8: Logs / Cost / Pipeline / Health write surface ────────────────────

def test_logs_cost_pipeline_health_get_routes_exist():
    routes = collect_routes(_app())
    paths = {r.path for r in routes if "GET" in r.methods}
    for expected in (
        "/api/logs/errors", "/api/logs/recent", "/api/logs/live",
        "/api/costs", "/api/pipeline/status",
        "/api/health", "/api/health/details",
    ):
        assert expected in paths, f"{expected} 가 사라졌다"


def test_logs_pipeline_have_zero_write_routes():
    for prefix in ("/api/logs", "/api/pipeline"):
        assert write_routes(_app(), prefix=prefix) == [], f"{prefix} 하위에 쓰기 endpoint가 있으면 안 됨"


def test_health_has_only_the_external_run_write_route():
    """STEP S3: /api/health/external/run(POST)이 require_admin() 뒤에서 정당하게
    추가되어 더 이상 0개가 아니다 — 그 하나 외에는 여전히 쓰기 route가 없어야 한다."""
    assert write_routes(_app(), prefix="/api/health") == [("/api/health/external/run", "POST")]


def test_costs_has_only_the_resume_retry_and_remove_write_routes():
    """STEP S5: /api/costs/resume, /api/costs/retry, STEP S6: /api/costs/remove
    (전부 POST, require_admin)가 정당하게 추가되어 더 이상 0개가 아니다 — 그
    셋 외에는 여전히 쓰기 route가 없어야 한다."""
    assert sorted(write_routes(_app(), prefix="/api/costs")) == [
        ("/api/costs/remove", "POST"),
        ("/api/costs/resume", "POST"),
        ("/api/costs/retry", "POST"),
    ]


# ── §4 명시 금지 목록: 존재해서는 안 되는 구체적 write 조합들 ──────────────────

def test_explicitly_forbidden_write_combinations_absent():
    routes = collect_routes(_app())
    all_pairs = {(r.path, m) for r in routes for m in r.methods}
    forbidden_prefixes_methods = [
        ("/api/settings", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/calculators", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/logs", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/costs", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/health", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/registry", {"POST", "PATCH", "PUT", "DELETE"}),
        # STEP P2-06/P2-07: POST /(생성), POST /import, PUT /{site_id}(수정),
        # POST /{site_id}/override(및 /reset)만 정당한 예외 — EXPECTED_WRITE_
        # ROUTES에 개별 등록되어 있으므로 아래 PATCH/PUT/DELETE 차단은 그 외의
        # 경우만 잡는다(예: PATCH /{site_id}, DELETE /{site_id} 등은 여전히 금지).
        ("/api/sites", {"PATCH", "PUT", "DELETE"}),
        ("/api/pipeline", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/strategy-room", {"POST", "PATCH", "PUT", "DELETE"}),
        ("/api/scheduler/content-sync", {"PATCH", "PUT", "DELETE"}),
        # STEP S11: /calculator/status(GET)는 그대로 두고, 그 하위에 PATCH/PUT/DELETE만 금지
        # (POST run-once는 EXPECTED_WRITE_ROUTES의 정당한 예외).
        ("/api/scheduler/calculator", {"PATCH", "PUT", "DELETE"}),
        # STEP S12: /pipeline/run-once(POST)만 정당한 예외, 그 외 PATCH/PUT/DELETE 금지.
        ("/api/scheduler/pipeline", {"PATCH", "PUT", "DELETE"}),
        # STEP S13: /integrated/run-once(POST)만 정당한 예외, 그 외 PATCH/PUT/DELETE 금지.
        ("/api/scheduler/integrated", {"PATCH", "PUT", "DELETE"}),
    ]
    violations = []
    for path, method in all_pairs:
        for prefix, methods in forbidden_prefixes_methods:
            if path.startswith(prefix) and method in methods and (path, method) not in EXPECTED_WRITE_ROUTES:
                violations.append((path, method))
    assert violations == [], f"금지된 write endpoint 발견: {violations}"


# ── §12: 외부 서비스 호출 차단(이 파일의 검증 과정 자체가 route 존재 확인뿐이므로
#         호출될 이유가 없지만, 회귀 방지 차원에서 명시적으로 monkeypatch해 확인) ──

def test_route_inspection_makes_no_external_http_calls(monkeypatch):
    import requests

    def _boom(*a, **kw):
        raise AssertionError("route 검사 과정에서 외부 HTTP 호출이 발생했다")

    for m in ("get", "post", "put", "patch", "delete"):
        monkeypatch.setattr(requests, m, _boom)

    app = _app()
    routes = collect_routes(app)
    assert len(routes) > 0
    assert write_routes(app) == sorted(EXPECTED_WRITE_ROUTES)


# ── HARDEN-01: localhost Host/Origin guard ──────────────────────────────────
# 운영 FastAPI에는 요청을 보내지 않는다. 상태 변경 검증은 guard만 씌운 테스트 전용
# ASGI app에서 하고(handler 도달 여부를 직접 기록), 실제 api.main.app에는 GET
# /api/health만 보낸다.

_LOCAL = "http://127.0.0.1:8000"
_REACT_ORIGINS = ("http://127.0.0.1:5173", "http://localhost:5173")


def _guarded_test_app():
    from api.main import LocalhostGuardMiddleware
    from api.auth.dependencies import require_admin

    calls = []
    test_app = FastAPI()
    test_app.add_middleware(LocalhostGuardMiddleware)

    @test_app.get("/ping")
    def ping():
        calls.append("GET /ping")
        return {"ok": True}

    @test_app.api_route("/mutate", methods=["POST", "PUT", "PATCH", "DELETE"])
    def mutate():
        calls.append("mutate")
        return {"ok": True}

    @test_app.post("/admin-mutate")
    def admin_mutate(user=Depends(require_admin)):
        calls.append("admin-mutate")
        return {"user": user.id}

    return test_app, calls


def test_guard_allowlists_are_exactly_localhost():
    import api.main as main
    assert main._ALLOWED_HOSTS == frozenset({("127.0.0.1", 8000), ("localhost", 8000)})
    assert main._ALLOWED_ORIGINS == frozenset(_REACT_ORIGINS)
    assert main._ORIGIN_CHECKED_METHODS == frozenset({"POST", "PUT", "PATCH", "DELETE"})


def test_guard_is_installed_on_the_real_app():
    from api.main import LocalhostGuardMiddleware
    assert any(m.cls is LocalhostGuardMiddleware for m in _app().user_middleware)


@pytest.mark.parametrize("host", ["127.0.0.1:8000", "localhost:8000", "LOCALHOST:8000"])
def test_real_app_health_allows_localhost_hosts(host):
    client = TestClient(_app(), base_url=_LOCAL)
    res = client.get("/api/health", headers={"host": host})
    assert res.status_code == 200
    assert res.json()["data"]["status"] == "ok"


@pytest.mark.parametrize("host", [
    "evil.example", "127.0.0.1:8001", "localhost:8001", "127.0.0.1", "localhost",
    "[::1]:8000", "127.0.0.1:8000.evil.example", "127.0.0.1:08000", "",
])
def test_real_app_health_blocks_other_hosts(host):
    client = TestClient(_app(), base_url=_LOCAL)
    res = client.get("/api/health", headers={"host": host})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_HOST"


def test_real_app_get_with_foreign_origin_is_not_blocked():
    client = TestClient(_app(), base_url=_LOCAL)
    res = client.get("/api/health", headers={"origin": "https://evil.example"})
    assert res.status_code == 200


@pytest.mark.parametrize("origin", _REACT_ORIGINS)
def test_state_change_from_react_origin_reaches_handler(origin):
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).post("/mutate", headers={"origin": origin})
    assert res.status_code == 200
    assert calls == ["mutate"]


def test_state_change_without_origin_reaches_handler():
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).post("/mutate")
    assert res.status_code == 200
    assert calls == ["mutate"]


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize("origin", [
    "https://evil.example", "http://evil.example", "http://127.0.0.1:3000",
    "http://localhost:8000", "null", "HTTP://LOCALHOST:5173",
])
def test_state_change_from_foreign_origin_is_blocked_before_handler(method, origin):
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).request(method, "/mutate", headers={"origin": origin})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "FORBIDDEN_ORIGIN"
    assert calls == []


def test_duplicate_origin_headers_are_blocked():
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).post(
        "/mutate", headers=[("origin", "http://127.0.0.1:5173"), ("origin", "https://evil.example")])
    assert res.status_code == 403
    assert calls == []


def test_get_with_foreign_origin_reaches_handler():
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).get("/ping", headers={"origin": "https://evil.example"})
    assert res.status_code == 200
    assert calls == ["GET /ping"]


def test_invalid_host_is_blocked_before_origin_check_and_handler():
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).post(
        "/mutate", headers={"host": "evil.example", "origin": "http://127.0.0.1:5173"})
    assert res.status_code == 400
    assert res.json()["error"]["code"] == "INVALID_HOST"
    assert calls == []


def test_options_does_not_bypass_origin_guard():
    test_app, calls = _guarded_test_app()
    res = TestClient(test_app, base_url=_LOCAL).options(
        "/mutate", headers={"origin": "https://evil.example", "access-control-request-method": "POST"})
    assert res.status_code == 405
    assert calls == []


def test_local_mode_admin_still_works_but_not_from_foreign_origin(monkeypatch):
    monkeypatch.setenv("CALCMATE_DASHBOARD_LOCAL_MODE", "1")
    test_app, calls = _guarded_test_app()
    client = TestClient(test_app, base_url=_LOCAL)

    ok_res = client.post("/admin-mutate", headers={"origin": "http://localhost:5173"})
    assert ok_res.status_code == 200 and ok_res.json() == {"user": "local-admin"}
    no_origin = client.post("/admin-mutate")
    assert no_origin.status_code == 200 and no_origin.json() == {"user": "local-admin"}
    blocked = client.post("/admin-mutate", headers={"origin": "https://evil.example"})
    assert blocked.status_code == 403
    assert calls == ["admin-mutate", "admin-mutate"]


def test_default_testclient_uses_an_allowed_host():
    """conftest가 TestClient 기본 base_url을 127.0.0.1:8000으로 바꿔 기존 API 테스트가
    실제 allowlist를 통과한다(allowlist에 testserver를 넣지 않는다)."""
    res = TestClient(_app()).get("/api/health")
    assert res.status_code == 200
