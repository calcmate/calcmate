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

## Integrated Automation Plan (통합 자동생산 계획)

기존 계산기 정상화, 신규 계산기 자동생산, 파이프라인 단순화, 유지관리 자동화 작업은
다음 계획서를 기준으로 한다.

- `docs/calculator_factory/CALCMATE-INTEGRATED-AUTOMATION-EXECUTION-PLAN-01.md`

규칙:

1. 작업을 시작하기 전에 계획서와 그 안의 **작업 상태표(12절)**를 읽고, 해당 작업 ID(`AP-x.y`)와
   선행 조건, 승인 구분을 확인한다. 다른 세션이 IN_PROGRESS로 잡은 작업은 시작하지 않는다.
2. 계획서에 없는 작업은 착수하지 않는다. 필요하면 먼저 계획서 개정을 제안한다.
3. 승인 구분(RO / DOC / CODE / DATA / ENV / EXT / GIT / MERGE·DEPLOY)을 지킨다.
   RO(READ_ONLY 조사)와 DOC(문서 작성) 외에는 사용자 승인 없이 진행하지 않는다.
4. 사람 개입은 계획서 2-2절(H1~H4)만 허용한다. 그 외의 수동 단계를 새로 만들지 않는다.
5. 커밋 메시지와 PR 제목에 작업 ID를 붙인다 (예: `AP-2.3: ...`).
6. 작업을 시작하거나 끝내면 작업 상태표를 갱신한다. DONE은 테스트 결과·커밋·PR 같은
   증거와 함께만 기록한다.
7. 상태 관리 분담: `CQ-xx`는 `계산기_품질강화_TODO.md`, `AP-x.y`는 이 계획서가 기준 문서다.
   한 작업이 둘 다에 걸리면 양쪽에 서로의 ID를 적는다.