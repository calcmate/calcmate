# -*- coding: utf-8 -*-
"""modules/calc_webapp_pipeline.py — 계산기 웹앱(Phase A~E) 자동 스케줄러 wrapper.

기존 Calculator Scheduler(main.py resolve_publish_fn → modules/calculator_pipeline.py
run_calculator_once, SEO 아티클을 WordPress에 발행하는 파이프라인)와는 완전히 별개다.
이 모듈은 그 함수를 호출하지 않는다.

여기서 자동화하는 대상은 정적 계산기 웹앱이다:
  AG.generate_calculator() → pre_build_qa(Phase E) → [모든 단계 명시적 PASS인 경우에만]
  _site/{slug}/ 스냅샷 저장(Phase B). 자동 경로는 배포하지 않는다 — mode=qa_deploy 는
  함수 안에서 fail-closed 로 거부한다(M4-c). 배포는 사람 검수 승인을 확인하는
  api/services/calculator_service.deploy_calculator() 에서만 한다.

modules/scheduler.py의 슬롯 스케줄러(run_scheduler_loop)는 artifact-agnostic한 엔진이므로
그대로 재사용하고, run_once_fn 자리에 이 모듈의 run_calc_webapp_once()를 연결한다.

config.yaml 설정(CALC_WEBAPP_SCHEDULE, 선택 — 미설정 시 비활성):
  CALC_WEBAPP_SCHEDULE:
    enabled: true
    mode: qa_only    # qa_only(①생성+검증만) | qa_deploy(M4-c 이후 거부됨 — 실행하지 않음)
    targets: [calculator_id, ...]   # 라운드로빈으로 1건씩 처리
"""
from .logger import get_logger

LOG = get_logger()

# 프로세스 내 라운드로빈 커서. 재시작 시 0으로 복귀 — targets 내 대상을 결국 모두
# 순회하게 되므로(스케줄러가 poll마다 재호출) 정확도에 영향 없음.
_cursor = {"i": 0}


def _pick_target_id(cfg: dict):
    sched_cfg = cfg.get("CALC_WEBAPP_SCHEDULE", {}) or {}
    targets = [str(t).strip() for t in (sched_cfg.get("targets") or []) if str(t).strip()]
    if not targets:
        return None
    i = _cursor["i"] % len(targets)
    _cursor["i"] = (i + 1) % len(targets)
    return targets[i]


def _qa_strict_pass(qa_results) -> bool:
    """pre_build_qa 결과가 비어 있지 않고, 모든 단계가 명시적 PASS(passed is True, skipped is False)일
    때만 True. SKIPPED·FAIL·결과 누락·형식 불명확은 모두 False(M4-c)."""
    if not isinstance(qa_results, list) or not qa_results:
        return False
    for r in qa_results:
        if not isinstance(r, dict):
            return False
        if r.get("passed") is not True or r.get("skipped") is not False:
            return False
    return True


def run_calc_webapp_once(cfg: dict, max_count: int = 1) -> dict:
    """계산기 웹앱 1건 생성→QA→[QA 전 단계 PASS 시] 스냅샷. 배포하지 않는다(M4-c).
    modules/scheduler.py 호환 시그니처(execute_due_post/immediate_publish가 기대하는 (cfg, max_count=1)->dict)."""
    # 배포 동결(DEPLOY-FREEZE B2): _site 스냅샷을 쓸 수 있으므로 동결 중에는 아무것도 하지 않는다.
    from .deploy_freeze import is_frozen
    if is_frozen():
        LOG.warning("계산기 웹앱 자동 실행 건너뜀 — 배포 동결 중(data/workspace/DEPLOY_FREEZE)")
        return {"produced": 0, "reason": "deploy_freeze"}

    sched_cfg = cfg.get("CALC_WEBAPP_SCHEDULE", {}) or {}
    mode = str(sched_cfg.get("mode", "qa_only")).strip().lower()
    if mode not in ("qa_only", "qa_deploy"):
        LOG.warning("알 수 없는 CALC_WEBAPP_SCHEDULE.mode=%r → qa_only로 처리", mode)
        mode = "qa_only"
    # M4-c: 자동 경로는 배포하지 않는다. qa_deploy 는 호출부의 qa_only 강제와 무관하게 이 함수 안에서
    # fail-closed 로 거부한다(생성·스냅샷·배포 모두 하지 않음). 계산기 배포는 사람 검수 승인을
    # 확인하는 deploy_calculator() 경로에서만 한다.
    if mode == "qa_deploy":
        LOG.warning("계산기 웹앱 자동 실행 거부 — CALC_WEBAPP_SCHEDULE.mode=qa_deploy 는 차단됨"
                    "(자동 배포 금지, 배포는 사람 검수 승인 경로에서만)")
        return {"produced": 0, "reason": "qa_deploy_blocked"}

    calc_id = _pick_target_id(cfg)
    if not calc_id:
        return {"produced": 0, "reason": "no_calculators"}

    try:
        from adapters.db.factory import get_calculator_storage_adapter
        from repositories.calculator_repository import CalculatorRepository
        from modules import app_generator as AG
        from modules.review_center import pre_build_qa
        from modules.site_snapshot import write_site_snapshot, read_site_snapshot, with_script_version

        repo = CalculatorRepository(get_calculator_storage_adapter(cfg))
        calc = repo.get_by_id(calc_id)
        if not calc:
            LOG.warning("계산기 웹앱 스케줄 대상 없음(id=%s)", calc_id)
            return {"produced": 0, "reason": "no_calculators"}

        prev_files = read_site_snapshot(cfg, calc)
        files = AG.generate_calculator(calc, cfg)  # Tier2-B 라우팅은 내부에서 자동 처리(Phase D)
        files = with_script_version(files, prev_files)
        # M4-c: QA 를 먼저 하고, 모든 단계가 명시적 PASS 일 때만 스냅샷을 쓴다
        # (실패 산출물이 기존 성공 스냅샷을 덮어쓰지 않도록). SKIPPED 는 PASS 가 아니다.
        qa_results = pre_build_qa(calc, cfg, prev_files=prev_files, files=files)  # M4-c A: 기록할 G1 을 그대로 QA
        qa_pass = _qa_strict_pass(qa_results)
        # AP-8.8: 단일 Build와 같은 정답 비교. 틀린 결과는 스냅샷으로 쓰지 않는다.
        from modules.engine_parity import run_engine_parity_advisory
        parity_blocked = run_engine_parity_advisory(calc.get("slug", ""), files.get("script.js", ""))["blocking"]
        qa_pass = qa_pass and not parity_blocked

        fail_reason = None
        snapshot_written = False
        if qa_pass:
            try:
                write_site_snapshot(cfg, calc, files)
                snapshot_written = True
            except Exception as e:  # 동결(SiteWriteFrozenError) 포함 — 성공으로 보고하지 않는다
                fail_reason = f"snapshot_write_failed:{type(e).__name__}"
                LOG.error("계산기 웹앱 스냅샷 기록 실패(id=%s): %s", calc_id, e)
        else:
            fail_reason = "engine_parity_mismatch" if parity_blocked else "qa_not_passed"
            LOG.warning("계산기 웹앱 QA 미통과 — 스냅샷 미기록(id=%s)", calc_id)

        deployed = False   # 자동 경로는 배포하지 않는다(M4-c)
        deploy_url = ""

        LOG.info("계산기 웹앱 자동 실행 완료(id=%s, mode=%s, qa_pass=%s, snapshot_written=%s, deployed=%s)",
                 calc_id, mode, qa_pass, snapshot_written, deployed)

        # STEP76: 3-Way(SQLite/Sheets/_site) 이상감지 — observability 계층이라
        # 이 호출이 실패해도 위 결과(생성/QA/배포)에는 절대 영향을 주지 않는다.
        # run_three_way_anomaly_check_safely()는 내부적으로 모든 예외를 이미
        # 흡수하지만, 이 운영 경로 자체를 절대 깨뜨리지 않는다는 원칙을 이중으로
        # 보장하기 위해 호출부에서도 한 번 더 방어한다.
        try:
            from datetime import datetime as _dt
            from modules.calculator_3way_sync import run_three_way_anomaly_check_safely
            run_three_way_anomaly_check_safely(
                cfg, run_id=f"calc_webapp_{_dt.now().strftime('%Y%m%d%H%M%S')}")
        except Exception as _e3way:
            LOG.warning("[3way] 이상감지 호출 자체 실패(운영 작업에는 영향 없음): %s", _e3way)

        if fail_reason:
            return {"produced": 0, "reason": fail_reason}
        return {
            "produced": 1,
            "published": {
                "keyword": calc.get("slug", calc_id),
                "title": calc.get("name", ""),
                "wp_post_id": "",
                "wp_url": deploy_url,
            },
        }
    except Exception as e:
        LOG.error("계산기 웹앱 자동 실행 오류(id=%s): %s", calc_id, e, exc_info=True)
        return {"produced": 0, "reason": f"오류:{str(e)[:80]}"}
