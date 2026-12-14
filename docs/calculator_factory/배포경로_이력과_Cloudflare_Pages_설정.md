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

**교훈:** 동결 기록은 실경로를 GitHub Pages로 잘못 알고 가드를 `deploy.yml`에만 달았다. 동결이 실제로 지켜진 것은 Cloudflare 운영 자동 배포를 따로 일시정지했기 때문이다.

## 3. Cloudflare Pages `calcmate` 빌드 설정 (2026-12-15 D89 이후)

| 항목 | 변경 전 | 변경 후 |
|---|---|---|
| 저장소 / 운영 브랜치 | calcmate/calcmate / master | 동일 |
| Framework preset | None | 동일 |
| Build command | (비어 있음) | `python3 scripts/deploy_freeze_guard.py check --baseline .github/deploy_freeze_baseline.json` |
| Build output directory | `data/workspace/_site` | 동일 |
| Root directory | (비어 있음) | 동일 |
| Build watch paths — Include | `*` | `data/workspace/_site/*`, `.github/deploy_freeze_baseline.json` |
| Build watch paths — Exclude | (비어 있음) | 동일 |
| Production 자동 배포 | 일시정지 | Enabled |
| Preview | All non-Production branches | 동일 |
| Build system / cache | Version 3 / Disabled | 동일 |

- 가드는 `git ls-tree`로 커밋된 `_site` 계산기 파일 43개를 기준선과 비교한다. 다르면 빌드가 실패해 배포되지 않는다(fail-closed).
- 감시 경로 때문에 `_site`나 기준선이 바뀌지 않는 커밋은 운영 빌드를 만들지 않는다(알림 메일도 이때만 온다).

## 4. 첫 배포 확인 (2026-12-15)

- Cloudflare 운영 배포: `ec23827`, success, 1분 19초, 가드 로그 `FREEZE_GUARD_OK 43 calculator files identical to baseline 2ee916c…`.
- calcmate.kr 공개 응답과 `ec23827`의 `_site` 대조: 52개 중 50개 바이트 일치, 나머지 2개는 Cloudflare 처리분이다.
  - `robots.txt`: Cloudflare 관리형 Content-Signal 문구가 앞에 붙음
  - `contact/`: 이메일 난독화(`/cdn-cgi/l/email-protection`)
  - `*/index.html` 직접 경로는 `/`로 308 리다이렉트(디렉터리 경로로 받으면 일치), 404 페이지는 없는 경로에서 일치
- 퇴직금 `script.js` 공개본 = `727c4ad9622b` = 저장소. 법정 GT 퇴직금 계열 28 passed(SP-06·SP-08 포함).

## 5. 운영 규칙

1. **계산기 배포 = master에 `_site` 변경 병합.** 병합 즉시 Cloudflare Pages가 calcmate.kr에 배포한다. `deploy.yml`은 www용 보조로 함께 돈다.
2. `_site` 계산기 파일을 바꿀 때는 같은 변경에서 기준선을 다시 만든다(`deploy_freeze_guard.py export`). 안 하면 두 경로 모두 가드에서 막힌다.
3. **동결은 두 겹으로 건다:** 로컬 표식 `data/workspace/DEPLOY_FREEZE` + Cloudflare Pages 운영 자동 배포 일시정지(대시보드, 사용자).
4. 블로그 연결은 Worker Route만 사용한다. Pages 프로젝트의 도메인·DNS를 블로그 작업 때 바꾸지 않는다.
5. 배포 확인은 calcmate.kr 공개 응답 해시를 커밋된 `_site`와 대조한다.
6. Cloudflare 설정 변경은 사용자 승인 후 사용자 또는 사용자가 지시한 브라우저 에이전트가 한다.

## 6. 남은 확인 항목

> **결정 (2026-12-15, D91=A):** 블로그 Worker, `deploy.yml`, 빌드 시간(pip 설치)은 당분간 그대로 두고 아래 표로 추적한다.

| 항목 | 내용 |
|---|---|
| 자동 배포 실제 동작 | Retry 확인창에 "이후 커밋은 자동 배포되지 않는다"는 문구가 있었다. 설정은 Enabled이므로 다음 `_site` 커밋에서 운영 빌드가 자동으로 생기는지 확인한다 |
| 빌드 시간 | 저장소 루트 `requirements.txt` 때문에 빌드마다 pip 설치 약 60초. 정적 사이트에는 불필요 — 줄일지 결정(예: Pages 환경 변수로 Python 설치 생략 가능 여부 확인) |
| `deploy.yml` 역할 | www·github.io용으로 유지할지, 끌지 결정 |
| 블로그 Worker | `/blog/*`가 아직 WordPress로 연결되어 있음. 의도와 다르면 별도 결정 |
| 전환 경위 | 8말~9초 apex 전환을 누가 어떤 판단으로 했는지 기록 없음(미확인) |
