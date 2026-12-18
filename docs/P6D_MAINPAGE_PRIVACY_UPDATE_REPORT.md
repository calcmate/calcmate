# P6D — calcmate.kr 메인페이지 / 개인정보처리방침 실제 수정 보고서

**작업일시:** 2026-08-23
**대상:** `https://calcmate.kr/`, `https://calcmate.kr/privacy/` (실제 라이브 프로덕션 사이트)
**선행 진단:** [docs/P6D_PRIVACY_MAINPAGE_FACT_DIAGNOSTIC.md](P6D_PRIVACY_MAINPAGE_FACT_DIAGNOSTIC.md)

---

## FINAL VERDICT: **PASS**

---

## 1. 수정 전/후 문구 최종본(4개 항목)

진단보고서 STEP3 초안을 그대로 최종안으로 사용했으며, 별도 창작/재작성은 하지 않았다.

### 1-1. 메인페이지 "이용 전 꼭 확인하세요"

| | 문구 |
|---|---|
| 변경 전 | 입력하신 정보는 저장되지 않으며, 서버로 전송되지 않습니다. |
| 변경 후 | 입력하신 계산값은 저장되지 않으며, CalcMate 서버로 전송되지 않습니다. 다만 계산 결과 중 일부 값은 서비스 개선을 위한 통계 분석 목적으로 Google Analytics에 전송될 수 있습니다. |

### 1-2. privacy 1항(수집하는 정보)

변경 전:
> 다만 서비스 이용 과정에서 아래 정보가 자동으로 수집될 수 있습니다.
> - 접속 로그, IP 주소, 쿠키
> - 이용 기기 정보, 방문 페이지 기록

변경 후:
> 다만 서비스 이용 과정에서 Google Analytics(GA4)를 통해 아래 정보가 자동으로 수집될 수 있습니다.
> - 접속 로그, IP 주소, 쿠키
> - 이용 기기 정보, 방문 페이지 기록
> - 계산 결과 중 일부 값(예: 계산된 대표 항목의 수치) 및 이용 행태(계산 실행, 버튼 클릭 등) — 이용자가 직접 입력한 값 자체는 포함되지 않습니다.

### 1-3. privacy 3항(쿠키 사용)

| | 문구 |
|---|---|
| 변경 전 | CalcMate는 이용자 맞춤 서비스 제공 및 광고 게재를 위해 쿠키를 사용할 수 있습니다. 이용자는 브라우저 설정을 통해 쿠키 저장을 거부할 수 있습니다. |
| 변경 후 | CalcMate는 Google Analytics(GA4)를 통해 서비스 이용 통계를 분석하며, 이 과정에서 쿠키가 사용될 수 있습니다. 또한 사이트 소유 확인을 위해 네이버 서치어드바이저 인증 코드가 설치되어 있습니다. 향후 Google AdSense 등 광고 서비스를 도입할 경우 해당 서비스도 쿠키를 사용할 수 있습니다. 이용자는 브라우저 설정을 통해 쿠키 저장을 거부할 수 있습니다. |

네이버 서치어드바이저는 진단에서 확인된 범위("사이트 소유 확인 코드 설치")까지만 서술했고, 쿠키 사용 여부는 단정하지 않았다(미확인 사실 미포함 원칙 준수).

### 1-4. privacy 4항(제3자 제공)

| | 문구 |
|---|---|
| 변경 전 | 원칙적으로 개인정보를 외부에 제공하지 않습니다. 단, Google AdSense 등 광고 서비스 이용 시 해당 서비스의 자체 정책에 따라 정보가 처리될 수 있습니다. |
| 변경 후 | 원칙적으로 개인정보를 외부에 제공하지 않습니다. 다만 서비스 이용 통계 분석을 위해 Google Analytics(GA4)를 사용하고 있으며, 관련 정보는 Google의 자체 정책에 따라 처리됩니다. 향후 Google AdSense 등 광고 서비스를 도입할 경우 해당 서비스의 자체 정책에 따라 정보가 추가로 처리될 수 있습니다. |

AdSense는 현재도 미설치 상태이므로 기존 조건부("도입할 경우") 표현을 그대로 유지했다.

---

## 2. 수정 파일 경로

| 페이지 | 파일 경로 |
|---|---|
| 메인페이지 | `data/workspace/_site/index.html` (62~67번째 줄 영역) |
| 개인정보처리방침 | `data/workspace/_site/privacy/index.html` (28~48번째 줄 영역) |

두 파일 모두 Calculator Web App(정적 사이트) 소스이며, Calculator 계산 로직(`script.js`)이나 WordPress Blog 관련 파일과 물리적으로 완전히 분리되어 있다. 이번 수정이 그쪽에 영향을 줄 수 있는 구조 자체가 아니다.

### 배포 안전성 관련 사전 조치(중요)

작업 전 상태 확인 과정에서, `data/workspace/_site/` 폴더에 **이번 작업과 무관한 미커밋 변경사항 15건**(기존 계산기 6개 페이지 수정 + 신규 계산기 3개 페이지 전체, 이전 세션에서 준비된 것으로 추정)이 이미 쌓여 있음을 발견했다. 이 저장소의 GitHub Actions 배포 워크플로(`.github/workflows/deploy.yml`)는 `master` 브랜치에 `data/workspace/_site/**` 변경이 push되면 **그 폴더 전체를** GitHub Pages(calcmate.kr)에 업로드하는 구조라, 그대로 커밋했다면 승인되지 않은 다른 변경사항까지 함께 라이브에 배포될 위험이 있었다.

사용자 확인을 거쳐 `git stash push -u`로 무관한 15건을 임시 격리한 뒤, `index.html`/`privacy/index.html` 두 파일만 정확히 수정·커밋·push했고, 배포 완료 후 `git stash pop`으로 격리했던 15건을 원래 상태 그대로 복원했다.

---

## 3. 시행일 처리 방식 및 근거

사용자 확인 결과: **"시행일 그대로 유지"**로 결정됨에 따라 `시행일: 2026년 8월 6일` 문구는 변경하지 않았다(내용 보완 수준으로 판단, 옵션 a 채택). "최종 수정일" 별도 추가나 시행일 자체 갱신은 수행하지 않았다.

---

## 4. 배포 방식 및 결과

| 단계 | 내용 |
|---|---|
| 배포 방식 | GitHub Actions(`Deploy CalcMate to GitHub Pages`) — `data/workspace/_site/**` 변경을 `master`에 push하면 자동 트리거 |
| 커밋 | `ef8aa81` — `fix(privacy): GA4/네이버 서치어드바이저 실사용 사실 반영`, 정확히 2개 파일만 포함(`+5 -4`) |
| Push | `git push origin master` → `27afbe2..ef8aa81 master -> master` 성공 |
| 배포 반영 확인 | push 후 라이브 페이지를 폴링하여 신규 문구("CalcMate 서버로 전송되지 않습니다")가 실제로 반영될 때까지 대기 → 반영 확인 |

---

## 5. 라이브 재검증 결과

### 5-1. 문구 반영 확인(실제 라이브 페이지에서 캡처)

**메인페이지**(`https://calcmate.kr/`):
> 입력하신 계산값은 저장되지 않으며, CalcMate 서버로 전송되지 않습니다. 다만 계산 결과 중 일부 값은 서비스 개선을 위한 통계 분석 목적으로 Google Analytics에 전송될 수 있습니다.

**privacy 페이지**(`https://calcmate.kr/privacy/`) 1/3/4항 및 시행일 — §1의 "변경 후" 문구와 완전히 일치, 시행일도 "2026년 8월 6일" 그대로 확인됨.

### 5-2. About / Terms / Contact 무변경 확인

라이브 페이지(`/about/`, `/terms/`, `/contact/`)를 재요청해 로컬 저장소의 (이번에 손대지 않은) 원본 파일과 바이트 단위로 비교한 결과 **완전히 동일**함을 확인했다(수정 0건).

### 5-3. 렌더링/콘솔 확인

| 항목 | PC | 모바일(375px) |
|---|---|---|
| privacy 페이지 overflow | - | `scrollWidth(375) === innerWidth(375)`, 0건 |
| 콘솔 에러 | 0건 | 0건 |
| 문단 구조/마크업 | 정상(리스트 항목 추가만, 태그 깨짐 없음) | 정상 |

---

## 6. Repository 변경 범위

```
git log -1 --stat (커밋 ef8aa81):
  data/workspace/_site/index.html         | 2 +-
  data/workspace/_site/privacy/index.html | 7 ++++---
  2 files changed, 5 insertions(+), 4 deletions(-)
```

- 변경 파일이 메인페이지/privacy 콘텐츠 파일 정확히 2개로 한정됨 — **PASS**
- Calculator 계산 로직(`script.js` 등) 변경 없음 — **PASS**
- GA4/네이버 서치어드바이저 설정 파일(코드) 변경 없음(문구에 "실제 사용 중"이라고 서술만 했을 뿐, `gtag`/네이버 메타태그 삽입 코드 자체는 건드리지 않음) — **PASS**
- Blog 관련 파일(WordPress, `modules/blog_scheduler_adapter.py` 등) 변경 없음 — **PASS**
- 사전에 격리했던 무관한 15건은 `git stash pop`으로 원상 복원(이번 커밋에 포함되지 않음) — **PASS**

---

## 7. 결과표(STEP8)

| 항목 | 결과 |
|---|---|
| 메인페이지 문구 수정 | PASS |
| privacy 1항 수정 | PASS |
| privacy 3항 수정 | PASS |
| privacy 4항 수정 | PASS |
| About/Terms/Contact 무변경 | PASS |
| 시행일 처리 | 유지(사용자 확인, "시행일 그대로 유지") |
| Calculator 로직 무영향 | PASS |
| 라이브 페이지 재검증 | PASS |
| Repository 변경 범위 | 예상 범위 내(2개 파일) |

---

## 최종 판정

```
문구 수정 4건               PASS
About/Terms/Contact          무변경 확인
면책조항 페이지 신설          0(하지 않음)
시행일                       유지(사용자 확인)
배포                         GitHub Actions 정상 완료, 라이브 반영 확인
무관 변경사항 15건            배포에서 제외(stash 격리 → 복원)
Calculator 로직/Blog/GA4·네이버 설정 코드  무변경
```

**FINAL VERDICT: PASS**
