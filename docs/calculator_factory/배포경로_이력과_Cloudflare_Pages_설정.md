# 계산기 사이트 배포 경로 — 이력과 Cloudflare Pages 설정

작성: 2026-12-15 · 근거: GitHub 배포·체크 기록, 공개 응답 대조, Cloudflare 설정 스냅샷(2026-09-08, `evidence_cf_config_snapshot_2026-09-08.md`), Cloudflare 대시보드 작업 보고(2026-12-15, D89)
관련: `운영재개_런북.md`, `공개안전_배포동결_기록_2026-10-12.md`

## 1. 결론

**calcmate.kr(계산기)의 실배포 경로는 Cloudflare Pages 프로젝트 `calcmate`다.**
GitHub Actions `deploy.yml`(GitHub Pages)은 `www.calcmate.kr`·`calcmate.github.io` 쪽만 갱신하는 보조 경로다.

| 도메인 | DNS | 서비스 |
|---|---|---|
| `calcmate.kr` | CNAME → `calcmate.pages.dev` (Proxied) | Cloudflare Pages `calcmate` (master 운영 배포) |
| `calcmate.kr/blog/*` | Worker Route → `calcmate-blog-redirect-test` | WordPress origin `blog.genon.app` 프록시 (2026-12-15 응답 200·`wp-content` 확인 — **연결 유지 중**) |
| `www.calcmate.kr` | CNAME → `calcmate.github.io` (DNS only) | GitHub Pages (`deploy.yml`) |

## 2. 이력

| 시점 | 사실 | 근거 |
|---|---|---|
| 2026-08-07 | GitHub Actions 자동 배포(`deploy.yml`) 도입. 계산기는 GitHub Pages로 공개 | `5eea11b`, `DEPLOY_DIAGNOSIS.md`(08-09) |
| 08-25~26 | 배포 코드를 GitHub Pages(`build_type=workflow`) 구조에 맞춤 | `0a698c0`, `fb23aec` |
| 08말~09초 (추정) | 블로그 `/blog/*` Worker 연동 중 apex가 Cloudflare Pages로 전환된 것으로 보임. **전환 기록은 저장소에 없음** | 사용자 기억(계산기 배포 때는 Cloudflare 설정 없음), 09-08 스냅샷 |
| 09-08 | 스냅샷: apex CNAME → `calcmate.pages.dev`, Pages가 master 자동 배포, 운영 배포 `301c801` | 스냅샷 §4·§17 |
| 10-04 | GitHub 커밋에 Cloudflare Pages 체크 표시 시작(`8b92b33`) → 이후 알림 메일이 Cloudflare에서 옴 | GitHub check-runs |
| 10-12 | 배포 동결. 가드는 `deploy.yml`에만 추가. Cloudflare Pages 운영 자동 배포는 **일시정지**(Deployments 화면 "Automatic deployments paused") — 마지막 운영 배포 `f5ae296` | 동결 기록, D89 보고 |
| 10-15~12-14 | master 18건 모두 Cloudflare 운영 배포 스킵. PR 미리보기 빌드는 계속 동작 | GitHub check-runs, D89 보고 |
| 12-14 23:42 | PR #20 병합 `ec23827`. `deploy.yml` 성공(가드 OK)했으나 calcmate.kr 변화 없음 → 원인이 위 일시정지임을 확인 | 공개 응답 폴링 |
| 12-15 | D89: Cloudflare Pages에 가드·감시 경로 설정, 운영 자동 배포 재개, `ec23827` 운영 배포(Retry) 성공 | D89 보고, §4 |
| 12-18 | CQ-17·D74 `_site` 변경으로 `abf7389` 동결 가드 실패 → `deploy_freeze_guard.py update`로 기준선 44개 갱신(`4d46d1c`), `deploy.yml` 경로에 기준선 추가(`35b4eb6`), GitHub Pages·Cloudflare Pages 배포 성공 | §4.1 |

**교훈:** 동결 기록은 실경로를 GitHub Pages로 잘못 알고 가드를 `deploy.yml`에만 달았다. 동결이 실제로 지켜진 것은 Cloudflare 운영 자동 배포를 따로 일시정지했기 때문이다.

## 3. Cloudflare Pages `calcmate` 빌드 설정 (2026-12-15 D89 이후)

| 항목 | 변경 전 | 변경 후 |
|---|---|---|
| 저장소 / 운영 브랜치 | calcmate/calcmate / master | 동일 |
| Framework preset | None | 동일 |
| Build command | (비어 있음) | `python3 scripts/deploy_freeze_guard.py check --baseline .github/deploy_freeze_baseline.json` |
| Build output directory | `data/workspace/_site` | 동일 |
| Root directory | (비어 있음) | 동일 |
| Build watch paths — Include | `*` | `data/workspace/_site/*`, `.github/deploy_freeze_baseline.json` (GitHub `deploy.yml` push 경로는 `data/workspace/_site/**`, `.github/deploy_freeze_baseline.json`, `.github/workflows/deploy.yml` — 2026-12-18 추가) |
| Build watch paths — Exclude | (비어 있음) | 동일 |
| Production 자동 배포 | 일시정지 | Enabled |
| Preview | All non-Production branches | 동일 |
| Build system / cache | Version 3 / Disabled | 동일 |

- 가드는 `git ls-tree`로 커밋된 `_site` 계산기 파일을 기준선과 비교한다(2026-12-18 현재 44개). 다르면 빌드가 실패해 배포되지 않는다(fail-closed).
- 감시 경로 때문에 `_site`나 기준선이 바뀌지 않는 커밋은 운영 빌드를 만들지 않는다(알림 메일도 이때만 온다).

## 4. 첫 배포 확인 (2026-12-15)

- Cloudflare 운영 배포: `ec23827`, success, 1분 19초, 가드 로그 `FREEZE_GUARD_OK 43 calculator files identical to baseline 2ee916c…`.
- calcmate.kr 공개 응답과 `ec23827`의 `_site` 대조: 52개 중 50개 바이트 일치, 나머지 2개는 Cloudflare 처리분이다.
  - `robots.txt`: Cloudflare 관리형 Content-Signal 문구가 앞에 붙음
  - `contact/`: 이메일 난독화(`/cdn-cgi/l/email-protection`)
  - `*/index.html` 직접 경로는 `/`로 308 리다이렉트(디렉터리 경로로 받으면 일치), 404 페이지는 없는 경로에서 일치
- 퇴직금 `script.js` 공개본 = `727c4ad9622b` = 저장소. 법정 GT 퇴직금 계열 28 passed(SP-06·SP-08 포함).

## 4.1 기준선 갱신과 12-18 배포 확인

- 2026-12-18: CQ-17·D74에서 `_site` 계산기 파일 17개가 바뀌어 기존 기준선(`aec1ffc`, 43개)과 달라졌다. `abf7389`의 동결 가드가 실패했다(GitHub Pages `50353206843` 실패, Cloudflare Pages 빌드 실패).
- `python scripts/deploy_freeze_guard.py update --baseline .github/deploy_freeze_baseline.json`로 기준선을 `abf7389` 기준 44개로 갱신했다(`4d46d1c`). 변경은 추가 1개(`military-discharge-date/script.js`), 변경 16개, 삭제 0개이며 모두 그 전 커밋의 `_site` 변경이다. `check` 결과 `FREEZE_GUARD_OK 44 calculator files identical`.
- `deploy.yml` push 경로에 `.github/deploy_freeze_baseline.json`을 추가했다(`35b4eb6`). 기준선만 바뀌는 커밋도 GitHub Pages 배포와 가드가 실행된다.
- 결과: GitHub Pages `50400405452` success(2026-12-18 22:19~22:20 UTC), Cloudflare Pages `4d46d1c` 배포 success(2026-12-18 22:18 UTC, “Deploy successful!”).
- 공개 `calcmate.kr` 응답 해시가 `HEAD`의 `_site`와 일치 확인(`unemployment-benefit/script.js`, `four-insurances/script.js`, `military-discharge-date/script.js`, `weekly-holiday-allowance/index.html`).

## 5. 운영 규칙

1. **계산기 배포 = master에 `_site` 변경 병합.** 병합 즉시 Cloudflare Pages가 calcmate.kr에 배포한다. `deploy.yml`은 www용 보조로 함께 돈다.
2. `_site` 계산기 파일을 바꿀 때는 `_site` 변경을 먼저 커밋하고 `python scripts/deploy_freeze_guard.py update --baseline .github/deploy_freeze_baseline.json`로 기준선을 갱신한다. 안 하면 두 경로 모두 가드에서 막힌다.
3. **동결은 두 겹으로 건다:** 로컬 표식 `data/workspace/DEPLOY_FREEZE` + Cloudflare Pages 운영 자동 배포 일시정지(대시보드, 사용자).
4. 블로그 연결은 Worker Route만 사용한다. Pages 프로젝트의 도메인·DNS를 블로그 작업 때 바꾸지 않는다.
5. 배포 확인은 calcmate.kr 공개 응답 해시를 커밋된 `_site`와 대조한다.
6. Cloudflare 설정 변경은 사용자 승인 후 사용자 또는 사용자가 지시한 브라우저 에이전트가 한다.

## 6. 남은 확인 항목

> **결정 (2026-12-15, D91=A):** 블로그 Worker, `deploy.yml`, 빌드 시간(pip 설치)은 당분간 그대로 두고 아래 표로 추적한다.

| 항목 | 내용 |
|---|---|
| 자동 배포 실제 동작 | 2026-12-18 `4d46d1c`(기준선 갱신) push에서 Cloudflare Pages 빌드가 자동으로 실행되어 success. 확인 완료 |
| 빌드 시간 | 저장소 루트 `requirements.txt` 때문에 빌드마다 pip 설치 약 60초. 정적 사이트에는 불필요 — 줄일지 결정(예: Pages 환경 변수로 Python 설치 생략 가능 여부 확인) |
| `deploy.yml` 역할 | www·github.io용으로 유지할지, 끌지 결정 |
| 블로그 Worker | `/blog/*`가 WordPress로 연결되어 운영 중(D91=A 유지). 점검 결과는 §7 — `bmi-calculator` canonical·og:url은 2026-12-15 수정 완료(§7) |
| 전환 경위 | 8말~9초 apex 전환을 누가 어떤 판단으로 했는지 기록 없음(미확인) |

## 7. 블로그 공개 페이지 점검 (2026-12-15, D92)

방법: `calcmate.kr/blog/` 목록에서 글 URL 10개를 뽑아 `calcmate.kr`로만 GET(WordPress 직접 요청 없음, 읽기 전용).

| 항목 | 결과 |
|---|---|
| 응답 | 10/10 200. 끝 슬래시 없는 주소 301 → 슬래시 주소(자기 도메인 유지), 없는 글 404 |
| 클릭 링크 노출 (`<a href="https://blog.genon.app…">`) | 목록 0, 글 10편 모두 0 |
| canonical·og:url = `https://calcmate.kr/blog/{slug}/` | 9/10 일치(한글 슬러그 2편은 퍼센트 인코딩 표기 차이만 있음). **`bmi-calculator` 1편은 둘 다 `https://blog.genon.app/bmi-calculator/`** |
| `<head>` 메타 링크의 origin 노출 | 모든 글에 `blog.genon.app`의 feed·wp-json·oembed·xmlrpc `<link>`와 wp-content 스크립트 1개(글당 10개, bmi는 11개). 클릭 링크는 아님 |

판단:
- 블로그는 재연결 없이 정상 운영 중이다.
- `bmi-calculator`는 검색엔진이 origin 주소를 대표 주소로 잡을 수 있다(다른 9편과 달리 Worker의 canonical 치환이 적용되지 않음, 원인 미확인). 수정은 별도 결정(WordPress 또는 Worker 쪽, 사용자 승인 필요).
- `<head>` 메타 링크 노출은 2026-09 스냅샷 이후 같은 성격(리소스·메타 URL)이며 기능 문제는 아니다.

### 7.1 `bmi-calculator` 원인과 조치 (2026-12-15, D94·D95)

- **원인:** Worker(`calcmate-blog-redirect-test`)는 canonical·og:url을 바꾸지 않는다. 공개 canonical은 WordPress Rank Math의 글별 **Canonical URL 칸**에 직접 입력된 값이다. 다른 9편은 `https://calcmate.kr/blog/{slug}/`가 입력되어 있었고, 전환(09-08) 뒤에 올린 post 585(`bmi-calculator`, 09-14 발행)는 칸이 비어 Rank Math 기본값 `blog.genon.app` 주소가 나갔다. og:url은 canonical을 따른다.
- **조치:** post 585 Canonical 칸에 `https://calcmate.kr/blog/bmi-calculator/` 입력·업데이트(Claude in Chrome, 사용자 승인, 다른 항목 변경 없음, 발행 상태 유지). 공개 페이지 canonical·og:url 모두 `https://calcmate.kr/blog/bmi-calculator/`로 확인(`CF-Cache-Status: DYNAMIC`, 즉시 반영).
- **새 글 규칙:** WordPress에 글을 발행하기 전에 Rank Math → Advanced → Canonical URL에 `https://calcmate.kr/blog/{slug}/`를 넣는다. 빠뜨리면 origin 주소가 대표 주소로 나간다. (자동화가 필요하면 Worker에서 canonical·og:url을 치환하는 방안을 별도 검토 — 운영 Worker 변경이라 범위가 큼.)

