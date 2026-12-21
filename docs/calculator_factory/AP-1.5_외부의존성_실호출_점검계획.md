# AP-1.5 외부 의존성 실호출 점검 계획

- 작업 ID: AP-1.5
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 승인 구분: RO + DOC (READ_ONLY 조사, 문서 작성)
- 실호출 없음. 본 문서는 호출 목록·비용·데이터 노출 범위만 정의한다. 실제 호출은 AP-3.6 (EXT)에서 별도 승인 후 수행.
- 키 값은 출력하지 않는다 (공개 저장소).

## 1. 점검 대상과 현재 설정 상태

| # | 서비스 | 코드 위치 | 설정 상태 | 비고 |
|---|---|---|---|---|
| 1 | OpenAI | `modules/ai_provider.py` (GPTProvider) | KEY SET | gpt-4o, gpt-4o-mini 사용 |
| 2 | Anthropic Claude | `modules/ai_provider.py` (ClaudeProvider) | KEY SET | claude-sonnet-4-6 등 |
| 3 | Google Gemini | `modules/ai_provider.py` (GeminiProvider) | KEY SET | google-genai SDK |
| 4 | OpenRouter | `modules/ai_provider.py` (OpenRouterProvider) | KEY SET | openai SDK 재사용 |
| 5 | 법령 Open API (LAW_OC) | 미구현 (코드에 env 참조 없음) | NOT SET | revision_detector는 generic URL fetch만 수행 |
| 6 | Google Sheets | `adapters/db/sheets_adapter.py` | creds.json 존재, SHEET_ID 설정 | DB_ADAPTER=dual (SQLite 주, Sheets 백업) |
| 7 | Google Drive | `adapters/storage/drive_adapter.py` | creds.json 존재, ROOT_ID 설정 | STORAGE_ADAPTER=drive |
| 8 | GitHub | `modules/github_deployer.py` | TOKEN SET, REPO=calcmate | PAT (repo 권한) |
| 9 | Telegram | `modules/telegram_ops` (추정) | TOKEN+CHAT_ID SET | 알림용 |
| 10 | WordPress | `modules/publisher.py` 등 | APP_PASSWORD SET | 읽기/쓰기 가능 (쓰기는 금지) |
| 11 | Cloudflare | 미확인 | NOT SET (이전 점검 기준) | 배포 시 필요 |

## 2. 최소 호출 목록 (스모크, EXT 승인 후 실행)

각 서비스당 1회 호출. 비용 최소화를 위해 가장 작은 모델/엔드포인트를 사용한다.

### 2-1. AI providers (4개)

| 서비스 | 엔드포인트 | 모델 | 입력 | 예상 토큰 | 예상 비용 |
|---|---|---|---|---|---|
| OpenAI | chat.completions.create | gpt-4o-mini | system "ping", user "reply OK" | ~20 | ~$0.00001 |
| Claude | messages.create | claude-haiku-4-5-20251001 | 동일 | ~20 | ~$0.00001 |
| Gemini | models.generate_content | gemini-2.0-flash-exp | 동일 | ~20 | 무료 쿼터 |
| OpenRouter | chat.completions.create (base_url 교체) | deepseek/deepseek-r1:free | 동일 | ~20 | 무료 |

- 호출 방식: `build_provider(name, cfg).chat(system, user, model, max_tokens=16)`.
- json_mode=False (구조화 출력 불필요).
- 실패 시 대체 provider 전환 확인 (retry_call + fallback).

데이터 노출: 프롬프트에 실제 계산기 데이터를 넣지 않는다. "ping/OK" 수준으로 제한. 실제 콘텐츠 생성 시에는 article_content/FAQ가 전송됨 (PII 없음, 공개 정보).

### 2-2. 법령 Open API (LAW_OC)

- 현재 미구현. `revision_detector.fetch_official`은 `legal_master`의 `source_url` (korea.kr, law.go.kr 등)을 generic GET으로 조회한다.
- LAW_OC 신청 상태: 미신청 (이전 기록). 신청 후 구현 (AP-3.1).
- 최소 호출 계획 (신청 후): `GET https://www.law.go.kr/DRF/lawService.do?OC={LAW_OC}&target=law&type=JSON&ID={법령ID}` 1회.
- 비용: 무료 (공공 API).
- 데이터 노출: 법령 ID/조문 번호만. 개인정보 없음.

### 2-3. Google Sheets

- 엔드포인트: `gspread` → Sheets API v4.
- 최소 호출: `SheetsAdapter(cfg).get_all("calculators")` 1회 (1행 이상 반환 확인).
- 비용: 무료 (일일 쿼터 내).
- 데이터 노출: calculators 탭 전체 (slug, name, seo_title 등). 개인정보 없음.
- 실패 모드: 401/403 (권한), 429 (쿼터). backoff 재시도 3회.

### 2-4. Google Drive

- 엔드포인트: Drive API v3.
- 최소 호출: `DriveAdapter(cfg).read_test()` 또는 `files().list(pageSize=1)`.
- 비용: 무료.
- 데이터 노출: 파일 메타데이터만 (내용 업로드 없음).

### 2-5. GitHub

- 엔드포인트: REST API.
- 최소 호출: `GET /user` (토큰 유효성) + `GET /repos/{owner}/calcmate` (repo 존재).
- 비용: 무료.
- 데이터 노출: 사용자 로그인명, repo 메타데이터. 파일 내용 업로드 없음.
- 권한 확인: PAT에 repo scope 필요 (배포 시).

### 2-6. Telegram

- 엔드포인트: Bot API.
- 최소 호출: `GET https://api.telegram.org/bot{TOKEN}/getMe`.
- 비용: 무료.
- 데이터 노출: 봇 메타데이터만.

### 2-7. WordPress (읽기 전용 스모크, 쓰기 금지)

- 엔드포인트: REST API.
- 최소 호출: `GET {wp_url}/wp-json/wp/v2/users/me` (인증 확인).
- 비용: 무료.
- 데이터 노출: 사용자 정보. 글/미디어 쓰기 없음 (운영 배포 금지).

### 2-8. Cloudflare

- 현재 미설정. 점검 대상에서 제외. 설정 후 AP-3.9에서 재검토.

## 3. 비용 요약

| 서비스 | 1회 스모크 비용 | 월 예상 (자동화 운영 시) |
|---|---|---|
| OpenAI (gpt-4o-mini) | ~$0.00001 | ~$1~5 (콘텐츠 생성 빈도에 따라) |
| Claude (haiku) | ~$0.00001 | ~$1~5 |
| Gemini (flash) | 무료 쿼터 | 무료 쿼터 |
| OpenRouter (free) | 무료 | 무료 (rate limit 있음) |
| Sheets/Drive/GitHub/Telegram/WP | 무료 | 무료 |
| 법령 Open API | 무료 | 무료 |
| Cloudflare | 미설정 | 미정 |

## 4. 데이터 노출 범위

- AI 프롬프트에는 계산기 메타데이터(slug, name, 법령 조문, 입력 스키마)와 생성 요청 텍스트가 전송된다. 개인정보(PII)는 포함되지 않는다.
- Sheets/Drive에는 계산기 행 데이터와 생성된 HTML/JS/CSS가 저장된다. 개인정보 없음.
- GitHub에는 빌드 산출물(_site)이 커밋된다. 공개 저장소이므로 비밀키 포함 금지 (secrets.yaml은 gitignore).
- Telegram 알림에는 에러 요약과 slug가 전송된다.

## 5. 선행 조건

| 항목 | 상태 | 비고 |
|---|---|---|
| AI 키 4개 | SET | 실호출 미검증 (AP-3.6) |
| Google 서비스 계정 | creds.json 존재 | Sheets/Drive 권한 확인 필요 |
| GitHub PAT | SET | repo scope 확인 필요 |
| Telegram | SET | 선택 (알림용) |
| WordPress | SET | 쓰기 금지 (운영 보호) |
| 법령 Open API (LAW_OC) | NOT SET | 신청 필요 (AP-3.1 선행) |
| Cloudflare | NOT SET | 배포 시 필요 |

## 6. 위험과 대체 경로

- AI 호출 실패 (429/5xx/네트워크): retry_call 3회 + 대체 provider 전환 (build_provider_for_role fallback).
- Sheets/Drive 쿼터 초과: backoff 3회, 실패 시 Telegram 알림.
- GitHub PAT 만료: is_configured False → graceful skip (크래시 없음).
- 법령 Open API 미신청: revision_detector는 generic URL fetch로 대체 (source_url이 있는 entity만).
- Cloudflare 미설정: 배포 차단 (운영 배포는 MERGE/DEPLOY 승인 필요).

## 7. 완료 기준 대조 (AP-1.5)

- 호출할 엔드포인트·비용·데이터 노출 범위 목록: 완료 (섹션 2~4).
- 실호출 없음: 준수 (READ_ONLY).
- 변경 범위: 문서 1개 (이 파일). DB/Registry/GT/코드 변경 없음.

## 8. 증거

- 코드: `modules/ai_provider.py`, `modules/ai_roles.py`, `modules/revision_detector.py`, `modules/github_deployer.py`, `adapters/db/sheets_adapter.py`, `adapters/storage/drive_adapter.py`.
- 설정: `config/config.yaml`, `config/secrets.yaml` (값 미출력), `config/secrets.example.yaml`.
- 본 문서는 READ_ONLY 조사 결과이며 실호출·DB/Registry/GT/코드 변경 없음.
