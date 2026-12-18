# CalcMate Development Rules

## Dashboard Architecture

CalcMate의 공식 Dashboard 아키텍처는:

React frontend
    ↓
FastAPI backend
    ↓
CalcMate services/modules

이다.

### New Dashboard Features

새로운 Dashboard 기능은 반드시:

- React frontend에 UI 구현
- FastAPI backend에 API 구현
- FastAPI service에 비즈니스 로직 구현

방식으로 추가한다.

새로운 Dashboard 기능을 Streamlit에 구현하지 않는다.

### Streamlit Legacy Rule

다음은 legacy migration source로 취급한다.

- `dashboard.py`
- `modules/setup_wizard.py`

(2026-12-16 확인: 두 파일은 커밋 `6c9f78c`에서 이미 삭제되었다. 참고가 필요하면 git 이력에서 본다.
Streamlit에 새 기능을 추가하지 않는다는 규칙은 계속 유효하다.)

기존 기능을 React/FastAPI로 이관할 때
해당 파일을 참고할 수 있다.

그러나 이 파일들에 새로운 기능을 추가하지 않는다.

특히 새로운:

- `st.*`
- `streamlit.*`
- `st.session_state`
- Streamlit page/tab
- Streamlit widget
- `streamlit run`

을 신규 Dashboard 기능에 추가하지 않는다.

### New Feature Path

새 Dashboard 기능이 필요하면 먼저:

1. `api/routers/`
2. `api/services/`
3. `frontend/src/api/client.js`
4. `frontend/src/pages/`
5. `frontend/src/components/`

구조를 확인한다.

기능의 backend/API가 먼저 필요하면 FastAPI에서 구현한다.
UI가 필요하면 React에서 구현한다.

### Migration Rule

Streamlit 기능을 React/FastAPI로 이관하는 작업은 허용한다.

단, 이관 목적이 아닌 새로운 기능을
Streamlit에 추가하는 것은 금지한다.

### Execution Rule

새로운 실행 스크립트나 BAT 파일에
`streamlit run`을 추가하지 않는다.

현재 Streamlit 실행 스크립트는
완전 이관 전까지 legacy 실행 경로로 유지할 수 있다.

### Decision Rule

새 작업이 Streamlit과 FastAPI/React 중 어디에 구현되어야 할지
불명확하면 Streamlit에 추가하지 말고 작업을 HOLD하여
아키텍처를 먼저 확인한다.

## Calculator Quality Program (계산기 품질강화)

계산기 품질강화(Calculator Factory 통합, Ground Truth, 실제 JS 결과 검증,
품질 게이트, 콘텐츠 일치 검사 등) 작업을 시작하기 전에 다음 세 문서를 읽는다.

1. `docs/calculator_factory/계산기_품질강화_로드맵.md`
2. `docs/calculator_factory/계산기_품질강화_TODO.md` — 실행 상태의 기준 문서
3. `docs/calculator_factory/계산기_품질강화_에이전트_규칙.md`

작업은 TODO의 승인 범위 안에서만 수행하고, 실제 검증 증거 없이 PASS로 기록하지 않는다.