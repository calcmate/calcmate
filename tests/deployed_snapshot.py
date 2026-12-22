"""배포 스냅샷(_site)을 만든 요율 기준일. 배포본을 검사하는 테스트가 함께 쓴다.

_site를 다른 기준일로 다시 빌드하는 PR에서 이 값도 같이 바꾼다(AP-7.3).
_site는 그대로 두고 이 값만 바꾸면 안 된다.
2026-12-14: 동결 해제 후 전체 재빌드(_site 커밋 2ee916c).
"""
DEPLOYED_RATE_DATE = "2026-12-14"

# 2027년 전환에서 계산값이나 안내가 바뀌는 계산기(AP-7.2). 나머지는 연도와 무관하게 배포본을 그대로 실행한다.
TRANSITION_SLUGS = frozenset({
    "weekly-holiday-allowance", "freelancer-tax-3p3", "four-insurances", "unemployment-benefit",
    "자동차_취등록세_계산기"})


def deployed_in(year: int) -> bool:
    return DEPLOYED_RATE_DATE.startswith(f"{year}-")


def use_build(monkeypatch, tmp_path, as_of: str) -> None:
    """as_of 기준일의 계산기로 검사한다. 기대값은 기준 연도에 묶여 있어서 배포본이 바뀌어도 고치지 않는다.

    배포본이 as_of와 같은 해의 것이면 배포본을, 아니면 그 날짜로 새로 생성한 JS를 js_node_runner가 실행한다.
    배포본과 생성기 출력이 같은지는 별도 검사가 확인한다.
    """
    from modules import js_node_runner
    from modules.app_generator import generate_js
    from modules.registry_loader import invalidate, load_registry
    monkeypatch.setenv("CALCMATE_RATE_AS_OF", as_of)
    invalidate()
    if deployed_in(int(as_of[:4])):
        return
    original = js_node_runner._script_path

    def script_path(slug):
        if slug not in TRANSITION_SLUGS:
            return original(slug)
        path = tmp_path / f"{as_of}-{slug}.js"
        if not path.exists():
            path.write_text(generate_js(load_registry()[slug], {}), encoding="utf-8")
        return path

    monkeypatch.setattr(js_node_runner, "_script_path", script_path)
