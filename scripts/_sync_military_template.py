# -*- coding: utf-8 -*-
"""Tier2-B 계산기 DB 템플릿을 원천 파일에서 재생성한다.

- 스펙: modules.app_factory.get_tier2b_spec(slug)
- 결과: app_templates.html_template을 스펙의 build_html() 내용으로 갱신한다.

자동 동기화:
- 전체 재빌드(scripts/_rebuild_site.py)와 단일 Build(api/services/calculator_service.build_calculator)가
  같은 스펙의 sync_template을 호출하므로 템플릿이 오래된 상태로 빌드되지 않는다.
- 미리보기/QA 생성 경로(app_generator._generate_tier2b)는 DB를 읽거나 쓰지 않는다.
- 이 스크립트는 수동으로 즉시 맞출 때 쓴다.

이미 같은 내용이면 update()를 호출하지 않는다(불필요한 Sheets 백업 방지).
CLI: python scripts/_sync_military_template.py [--slug military-discharge-date]
"""
import argparse
import sys
sys.path.insert(0, ".")

from modules.app_factory import (  # noqa: E402
    MILITARY_DISCHARGE_SLUG as SLUG,
    get_tier2b_spec,
)


def main(cfg=None, tpl_repo=None, template_id: str = None, slug: str = SLUG) -> dict:
    spec = get_tier2b_spec(slug)
    if not spec:
        raise ValueError(f"등록된 Tier2-B 스펙이 없음: {slug}")
    if cfg is None:
        from modules.config_loader import load_config
        cfg = load_config()
    if tpl_repo is None:
        from adapters.db.factory import get_template_storage_adapter
        from repositories.template_repository import TemplateRepository
        tpl_repo = TemplateRepository(get_template_storage_adapter(cfg))
    if template_id is None:
        from adapters.db.factory import get_calculator_storage_adapter
        from repositories.calculator_repository import CalculatorRepository
        calc_repo = CalculatorRepository(get_calculator_storage_adapter(cfg))
        row = next((c for c in calc_repo.get_all() if c.get("slug") == slug), None)
        if not row or not row.get("template_id"):
            raise ValueError(f"{slug} 계산기 또는 template_id를 찾지 못함")
        template_id = row["template_id"]
    result = spec["sync_template"](tpl_repo, template_id)
    print(f"[{'UPDATED' if result['updated'] else 'IN_SYNC'}] {template_id} ({slug})")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Tier2-B DB 템플릿을 원천 파일과 동기화한다.")
    parser.add_argument("--slug", default=SLUG, help="Tier2-B 계산기 slug")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    main(slug=args.slug)
