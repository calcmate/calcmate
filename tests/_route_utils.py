# -*- coding: utf-8 -*-
"""tests/_route_utils.py — FastAPI 실제 등록 route 재귀 수집 helper (STEP 18-N).

배경: 이 프로젝트가 사용하는 FastAPI 0.141.1 / Starlette 1.3.1에서는
`app.include_router()`로 등록한 라우트가 `app.routes`에 바로 펼쳐지지 않고,
`_IncludedRouter` 래퍼 객체(`.original_router.routes`에 실제 라우트를 담고 있음)로만
노출된다. STEP 18-C/18-G/18-I-A에서 작성된 기존 "쓰기 endpoint가 없는지" 검사
테스트들은 `app.routes`를 얕게(non-recursive) 순회했기 때문에, 이 래퍼 계층을
뚫고 들어가지 못해 실제로는 어떤 개별 endpoint도 검사하지 못한 채
공허하게(vacuously) 통과해왔다(STEP 18-M에서 발견).

collect_routes(app)는 `original_router.routes`가 있는 모든 노드를 재귀적으로
내려가 실제 (path, methods) 조합을 전부 모은다. 향후 FastAPI/Starlette가 다시
구조를 바꾸더라도 이 helper 하나만 고치면 되도록, 라우트 순회 로직을 이 파일에만
둔다(각 테스트 파일에 중복 구현하지 않는다).
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class RouteInfo:
    path: str
    methods: frozenset
    name: str | None = None
    endpoint: object = field(default=None, compare=False, hash=False)


def collect_routes(app) -> list[RouteInfo]:
    """app에 실제 등록된 모든 route를 재귀적으로 수집한다(중복 제거).

    `original_router`(또는 동등하게 `.routes`를 가진 하위 라우터) 속성을 가진
    노드는 얼마든지 깊이 내려가며 펼친다 — include_router가 여러 단계로
    중첩되어도 안전하다.
    """
    seen: set[tuple[str, frozenset]] = set()
    out: list[RouteInfo] = []

    def _walk(routes):
        for r in routes or []:
            path = getattr(r, "path", None)
            methods = getattr(r, "methods", None)
            if path is not None and methods:
                key = (path, frozenset(methods))
                if key not in seen:
                    seen.add(key)
                    out.append(RouteInfo(
                        path=path,
                        methods=frozenset(methods),
                        name=getattr(r, "name", None),
                        endpoint=getattr(r, "endpoint", None),
                    ))
            # 중첩 라우터(_IncludedRouter 등) — original_router.routes로 재귀
            inner_router = getattr(r, "original_router", None)
            if inner_router is not None:
                _walk(getattr(inner_router, "routes", None))
            # 혹시 다른 버전에서 라우트 자체가 .routes를 갖는 Mount류일 경우도 대비
            elif hasattr(r, "routes") and getattr(r, "routes", None) is not routes:
                _walk(getattr(r, "routes", None))

    _walk(app.routes)
    return out


def write_routes(app, prefix: str = "") -> list[tuple[str, str]]:
    """(path, method) 쌍으로 된 쓰기(POST/PATCH/PUT/DELETE) route 목록.
    prefix가 주어지면 그 경로로 시작하는 route만 대상으로 한다."""
    WRITE_METHODS = {"POST", "PATCH", "PUT", "DELETE"}
    out = []
    for r in collect_routes(app):
        if prefix and not r.path.startswith(prefix):
            continue
        for m in r.methods & WRITE_METHODS:
            out.append((r.path, m))
    return sorted(out)

# Canonical write-route inventory shared by the route-surface tests.
EXPECTED_WRITE_ROUTES = frozenset({
    ("/api/assistant/chat", "POST"),
    ("/api/assistant/files/create", "POST"),
    ("/api/assistant/files/list", "POST"),
    ("/api/assistant/files/preview", "POST"),
    ("/api/assistant/files/read", "POST"),
    ("/api/assistant/files/write", "POST"),
    ("/api/assistant/memory", "POST"),
    ("/api/assistant/tasks", "POST"),
    ("/api/assistant/tasks/{task_id}", "PATCH"),
    ("/api/calculators/ai/suggest-formula", "POST"),
    ("/api/calculators/ai/suggest-idea", "POST"),
    ("/api/calculators/ai/suggest-mode", "POST"),
    ("/api/calculators/ai/suggest-spec", "POST"),
    ("/api/calculators/ai/suggest-tier", "POST"),
    ("/api/calculators/ai/tier2b-keywords", "POST"),
    ("/api/calculators/generate", "POST"),
    ("/api/calculators/generate/contract", "POST"),
    ("/api/calculators/generate/contract/slug-check", "POST"),
    ("/api/calculators/generate/contract/slug-suggest", "POST"),
    ("/api/calculators/generate/contract/validate", "POST"),
    ("/api/calculators/generate/contract/{job_id}/confirm-formula", "POST"),
    ("/api/calculators/generate/contract/{job_id}/save", "POST"),
    ("/api/calculators/generate/preview", "POST"),
    ("/api/calculators/generate/preview/{job_id}/confirm-formula", "POST"),
    ("/api/calculators/generate/preview/{job_id}/discard", "POST"),
    ("/api/calculators/generate/preview/{job_id}/save", "POST"),
    ("/api/calculators/orphan-recovery/confirm/{slug}", "POST"),
    ("/api/calculators/orphan-recovery/prepare/{slug}", "POST"),
    ("/api/calculators/{slug}/build", "POST"),
    ("/api/calculators/{slug}/checklist", "PATCH"),
    ("/api/calculators/{slug}/checklist/regenerate", "POST"),
    ("/api/calculators/{slug}/content/body", "POST"),
    ("/api/calculators/{slug}/content/faq", "POST"),
    ("/api/calculators/{slug}/content/generate", "POST"),
    ("/api/calculators/{slug}/content/image", "POST"),
    ("/api/calculators/{slug}/content/seo", "POST"),
    ("/api/calculators/{slug}/delete/confirm", "POST"),
    ("/api/calculators/{slug}/delete/prepare", "POST"),
    ("/api/calculators/{slug}/deploy", "POST"),
    ("/api/calculators/{slug}/formula", "PATCH"),
    ("/api/calculators/{slug}/formula/confirm", "POST"),
    ("/api/calculators/{slug}/promote", "POST"),
    ("/api/calculators/{slug}/review/approve", "POST"),
    ("/api/calculators/{slug}/review/unapprove", "POST"),
    ("/api/calculators/{slug}/status", "POST"),
    ("/api/costs/remove", "POST"),
    ("/api/costs/resume", "POST"),
    ("/api/costs/retry", "POST"),
    ("/api/health/external/run", "POST"),
    ("/api/publish/{article_id}/edit", "POST"),
    ("/api/review-queue/{item_id}/decision", "POST"),
    ("/api/scheduler/auto-publishing", "PATCH"),
    ("/api/scheduler/blog/config", "PATCH"),
    ("/api/scheduler/blog/oneoff", "POST"),
    ("/api/scheduler/blog/run-once", "POST"),
    ("/api/scheduler/blog/run-once/oneoff", "POST"),
    ("/api/scheduler/calculator-webapp/run-once", "POST"),
    ("/api/scheduler/calculator/config", "PATCH"),
    ("/api/scheduler/calculator/run-once", "POST"),
    ("/api/scheduler/content-sync/resume", "POST"),
    ("/api/scheduler/content-sync/retry", "POST"),
    ("/api/scheduler/content-sync/run-once", "POST"),
    ("/api/scheduler/integrated/run-once", "POST"),
    ("/api/scheduler/pipeline/run-once", "POST"),
    ("/api/scheduler/pipeline/run-one", "POST"),
    ("/api/scheduler/planner/run-once", "POST"),
    ("/api/scheduler/publishing-policy", "PATCH"),
    ("/api/scheduler/topics/{topic_id}/revert-candidate", "POST"),
    ("/api/scheduler/topics/{topic_id}/wp-check", "POST"),
    ("/api/settings/calculator-display", "PATCH"),
    ("/api/settings/general", "PATCH"),
    ("/api/settings/image-google", "PATCH"),
    ("/api/settings/operations", "PATCH"),
    ("/api/settings/telegram/test", "POST"),
    ("/api/settings/wordpress/test", "POST"),
    ("/api/sites", "POST"),
    ("/api/sites/import", "POST"),
    ("/api/sites/pages/deploy", "POST"),
    ("/api/sites/pages/preview", "POST"),
    ("/api/sites/pages/save", "POST"),
    ("/api/sites/rebuild", "POST"),
    ("/api/sites/{site_id}", "DELETE"),
    ("/api/sites/{site_id}", "PUT"),
    ("/api/sites/{site_id}/activate", "POST"),
    ("/api/sites/{site_id}/archive", "POST"),
    ("/api/sites/{site_id}/clone", "POST"),
    ("/api/sites/{site_id}/deactivate", "POST"),
    ("/api/sites/{site_id}/override", "POST"),
    ("/api/sites/{site_id}/override/reset", "POST"),
    ("/api/sites/{site_id}/restore", "POST"),
    ("/api/strategy-room/run", "POST"),
    ("/api/trash/{article_id}", "POST"),
    ("/api/trash/{article_id}/restore", "POST"),
    ("/api/workspace/chat", "POST"),
    ("/api/workspace/files/create", "POST"),
    ("/api/workspace/files/preview", "POST"),
    ("/api/workspace/files/sandbox", "POST"),
    ("/api/workspace/files/write", "POST"),
})
