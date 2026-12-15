# -*- coding: utf-8 -*-
"""tests/test_rebuild_site_published_url.py — STEP CALC-FIX-01 검증.

scripts/_rebuild_site.py가 사이트 전체 재빌드 성공 시 calculators.published_url을
기록하도록 한 보완을 검증한다. 실제 운영 DB/Registry/config/secrets는 이 파일의
어떤 테스트에서도 건드리지 않는다 — 전부 isolated tmp_path SQLite에서만 실행하고,
AG(app_generator)/SG(site_generator)는 fake로 주입해 실제 파일 생성·GitHub 배포·
git push가 절대 일어나지 않게 한다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from adapters.db.factory import get_db_adapter
from repositories.calculator_repository import CalculatorRepository
import scripts._rebuild_site as RS

SITE_URL = "https://calcmate.kr"

# CALC-DIAG-02에서 확정한 실제 Registry v3 non-HOLD 14개 slug와 (published_url 유무)
REAL_14 = {
    "severance-pay": True,
    "annual-leave-allowance": True,
    "four-insurances": True,
    "freelancer-tax-3p3": True,
    "weekly-holiday-allowance": True,
    "jeonse-vs-monthly": True,
    "annual-leave-remaining": True,
    "military-discharge-date": True,
    "real-estate-brokerage-fee": True,
    "자동차_취등록세_계산기": True,
    "unemployment-benefit": False,
    "bmi-calculator": False,
    "연말정산_환급액_계산기": False,
    "육아휴직_급여_계산기": False,
}


def _isolated_cfg(tmp_path):
    return {
        "_root": str(tmp_path),
        "DB_ADAPTER": "sqlite",
        "SQLITE_PATH": "data/blog_auto.db",
        "SITE_URL": SITE_URL,
    }


def _repo(cfg):
    return CalculatorRepository(get_db_adapter(cfg))


def _seed(cfg, slug, published_url=None, **overrides):
    calc = {
        "slug": slug,
        "name": overrides.pop("name", f"{slug} 계산기"),
        "status": overrides.pop("status", "active"),
        "published_url": published_url,
        **overrides,
    }
    return _repo(cfg).save(calc)


def _row(cfg, calc_id):
    return _repo(cfg).get_by_id(calc_id)


class _FakeAG:
    """app_generator.generate_calculator를 대체 — 실제 계산기 HTML 생성 없이
    성공/실패만 흉내낸다. fail_slugs에 있으면 예외를 던진다(재빌드 실패 시뮬레이션)."""

    def __init__(self, fail_slugs=()):
        self.fail_slugs = set(fail_slugs)
        self.called_slugs = []

    def generate_calculator(self, calc, cfg):
        slug = calc.get("slug", "")
        self.called_slugs.append(slug)
        if slug in self.fail_slugs:
            raise RuntimeError(f"강제 실패(테스트): {slug}")
        return {"index.html": "<html></html>", "style.css": "", "script.js": ""}


class _FakeSG:
    def generate_all(self, cfg):
        return {"index.html": "<html>site</html>"}


def _run(tmp_path, cfg, fail_slugs=()):
    ag = _FakeAG(fail_slugs=fail_slugs)
    sg = _FakeSG()
    repo = _repo(cfg)
    result = RS.main(cfg=cfg, repo=repo, site_dir=tmp_path / "_site", ag=ag, sg=sg)
    return result, ag


def test_no_real_deploy_import_in_rebuild_script():
    """_rebuild_site.py는 GitHub 배포 모듈을 임포트하지 않는다 — 전체 재빌드
    단계에서 실제 GitHub Pages 배포/git push가 절대 실행되지 않음을 정적으로 보장."""
    src = Path(RS.__file__).read_text(encoding="utf-8")
    assert "github_deployer" not in src
    assert "subprocess" not in src
    assert "GH.deploy_app" not in src


def test_rebuild_success_missing_url_gets_recorded(tmp_path):
    """Test 1 — 재빌드 성공 + published_url=None → https://calcmate.kr/{slug}/ 기록."""
    cfg = _isolated_cfg(tmp_path)
    calc_id = _seed(cfg, "unemployment-benefit", published_url=None)
    _run(tmp_path, cfg)
    row = _row(cfg, calc_id)
    assert row["published_url"] == f"{SITE_URL}/unemployment-benefit/"


def test_rebuild_success_empty_string_url_gets_recorded(tmp_path):
    """Test 2 — published_url="" → 기록됨."""
    cfg = _isolated_cfg(tmp_path)
    calc_id = _seed(cfg, "bmi-calculator", published_url="")
    _run(tmp_path, cfg)
    row = _row(cfg, calc_id)
    assert row["published_url"] == f"{SITE_URL}/bmi-calculator/"


def test_existing_published_url_preserved(tmp_path):
    """Test 3 — 이미 published_url이 있으면 손상되지 않고 그대로 유지된다."""
    cfg = _isolated_cfg(tmp_path)
    existing = "https://calcmate.kr/severance-pay/"
    calc_id = _seed(cfg, "severance-pay", published_url=existing)
    _run(tmp_path, cfg)
    row = _row(cfg, calc_id)
    assert row["published_url"] == existing


def test_rebuild_failure_leaves_published_url_unchanged(tmp_path):
    """Test 4 — generate_calculator() 실패 시 published_url은 변경되지 않는다."""
    cfg = _isolated_cfg(tmp_path)
    calc_id = _seed(cfg, "four-insurances", published_url=None)
    _run(tmp_path, cfg, fail_slugs=["four-insurances"])
    row = _row(cfg, calc_id)
    assert (row.get("published_url") or "") == ""


def test_other_fields_unchanged_except_published_url(tmp_path):
    """Test 5 — published_url 외 다른 필드는 재빌드 전/후 동일해야 한다.
    updated_at은 기존 CalculatorRepository.update()가 모든 쓰기에서 항상 스탬프하는
    부기용 타임스탬프(개별 배포 publish()도 동일)이므로 비교 대상에서 제외한다."""
    cfg = _isolated_cfg(tmp_path)
    calc_id = _seed(
        cfg, "real-estate-brokerage-fee", published_url=None,
        category="부동산/임대", calculator_type="fee",
    )
    before = _row(cfg, calc_id)
    _run(tmp_path, cfg)
    after = _row(cfg, calc_id)

    assert after["published_url"] != before["published_url"]
    ignore = {"published_url", "updated_at"}
    for key in before:
        if key in ignore:
            continue
        assert after.get(key) == before.get(key), f"필드 변경됨: {key}"
    # 재빌드로 새 컬럼이 추가되지 않아야 한다(스키마 불변)
    assert set(after.keys()) == set(before.keys())


def test_all_14_registry_calculators_end_up_with_published_url(tmp_path):
    """Test 6 — Registry v3 non-HOLD 14개: 10개는 기존 URL 보유, 4개는 없음.
    재빌드 성공(mock) 후 14개 전부 published_url이 채워지고, 기존 10개의 URL은
    변경되지 않아야 한다."""
    cfg = _isolated_cfg(tmp_path)

    # military-discharge-date는 실제 Registry v3에서 tier_subtype=B(Tier2-B) —
    # DB의 template_id가 가리키는 app_templates 행이 있어야 재빌드가 성공한다.
    from repositories.template_repository import TemplateRepository
    tpl_id = TemplateRepository(get_db_adapter(cfg)).save(
        {"html_template": "<html>tier2b</html>", "template_type": "date"}
    )

    ids = {}
    before_urls = {}
    for slug, has_url in REAL_14.items():
        url = f"{SITE_URL}/{slug}/" if has_url else None
        extra = {"template_id": tpl_id} if slug == "military-discharge-date" else {}
        ids[slug] = _seed(cfg, slug, published_url=url, **extra)
        before_urls[slug] = url

    result, ag = _run(tmp_path, cfg)

    # military-discharge-date는 Tier2-B 템플릿 직접 복사 경로라 ag(mock AG)를 거치지 않는다.
    assert set(ag.called_slugs) >= (set(REAL_14.keys()) - {"military-discharge-date"})
    for slug, calc_id in ids.items():
        row = _row(cfg, calc_id)
        assert (row.get("published_url") or "").strip() != "", f"{slug} published_url 비어있음"
        assert row["published_url"] == f"{SITE_URL}/{slug}/"
        if before_urls[slug]:
            assert row["published_url"] == before_urls[slug], f"{slug} 기존 URL이 변경됨"
