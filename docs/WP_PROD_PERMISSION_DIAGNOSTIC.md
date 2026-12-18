# WP_PROD_PERMISSION_DIAGNOSTIC — 실서버 WordPress(blog.genon.app) Application Password 권한 진단

**조사 대상:** `https://blog.genon.app/`
**조사 시각:** 2026-08-24 (KST) — 1차 진단(인증 실패) 이후, 사용자가 Application Password를 재발급하여 `config/secrets.yaml`을 갱신한 뒤 2차 진단(인증 성공)까지 같은 날 진행
**성격:** DIAGNOSTIC ONLY / READ-ONLY — 읽기 전용 REST 엔드포인트만 호출. 테마/플러그인 설치·활성화, 설정 변경(PATCH), 게시물 생성/수정/삭제, 사용자 계정 생성/수정 전부 0건.
**주의:** 대상은 blog.genon.app 서버의 WordPress 계정 진단만이며, calcmate.kr 관련 작업은 이번 범위에서 전혀 다루지 않았다.

---

## 0. 요약

1차 진단에서는 당시 `config/secrets.yaml`에 저장돼 있던 Application Password로 `401 rest_not_logged_in`(인증 자체 실패)이 확인됐다. 사용자가 WordPress 관리자 화면에서 Application Password를 **재발급**하여 `config/secrets.yaml`의 `wordpress.app_password`를 새 값으로 갱신했고, 그 값으로 재진단한 결과 **인증 성공 + role: administrator**가 확인됐다. 최종 판정은 **시나리오 A**.

## 1. 인증 방식 및 결과

- 인증 방식: HTTP Basic Auth (username + Application Password, `config/secrets.yaml`의 `wordpress.username` / `wordpress.app_password` 값을 그대로 사용)
- Application Password 값 자체는 이 문서를 포함한 어떤 로그/보고서에도 평문으로 기록하지 않았다.
- 요청 방식: `GET /wp-json/wp/v2/users/me` (읽기 전용)

### 1차 시도 (구 Application Password) — 실패

```json
{
  "code": "rest_not_logged_in",
  "message": "(로그인 상태 아님)",
  "data": { "status": 401 }
}
```

`rest_not_logged_in`은 WordPress REST API가 요청을 아예 인증된 사용자로 인식하지 못했을 때 반환하는 표준 코드다. role/capabilities 부족(`rest_forbidden`, 403 계열)이 아니라 Basic Auth 헤더 자체가 유효한 사용자로 매칭되지 않았다는 의미였다.

### 2차 시도 (재발급된 Application Password) — 성공

- `GET /wp-json/wp/v2/users/me` → **200 OK**
- `GET /wp-json/wp/v2/users/me?context=edit` → **200 OK**, `roles: ["administrator"]`, `capabilities.administrator: true`, true로 설정된 capability 총 62개

## 2. 계정 role 및 capabilities

- **name / slug:** `geminia`
- **user id:** `1` (해당 사이트 최초 생성 계정 — 통상 최초 설치 시 자동 생성되는 관리자 계정)
- **roles:** `["administrator"]`
- **capabilities:** 62개 capability가 `true`로 설정되어 있으며, `administrator` capability 포함

## 3. 각 엔드포인트별 접근 가능 여부 (2차 시도, 재발급된 Application Password 기준)

| 엔드포인트 | 상태 코드 | 비고 |
|---|---|---|
| `GET /wp-json/wp/v2/users/me` | **200** | `roles: ["administrator"]` 확인 (context=edit) |
| `GET /wp-json/wp/v2/themes` | **200** | 테마 3개 조회됨: `twentytwentyfive`(active), `twentytwentyfour`(inactive), `twentytwentythree`(inactive) |
| `GET /wp-json/wp/v2/plugins` | **200** | 플러그인 2개 조회됨: `two-factor/two-factor`(active), `two-factor-provider-webauthn/index`(active) — 둘 다 P7-0 진단에서 간접 추정했던 Two-Factor 인증 기능과 일치 |
| `GET /wp-json/wp/v2/posts` | **200** | 게시물 1건("Hello world!" 기본 샘플, 1차 진단과 동일 — 공개 엔드포인트라 인증 여부와 무관하게 항상 성공) |
| `GET /wp-json/wp/v2/settings` | **200** | 사이트 설정 필드(title, url, timezone 등) 정상 조회됨 — administrator만 가능한 엔드포인트 |

`themes`, `plugins`, `settings` 모두 200으로 조회됐다는 것은 기본적으로 administrator 권한이 아니면 불가능한 엔드포인트들이므로, §2의 명시적 `roles` 확인과 별개로도 administrator임을 뒷받침한다.

## 4. 판정 시나리오

**시나리오 A — administrator 권한 확인됨**

재발급된 Application Password로 `roles: ["administrator"]`가 명시적으로 확인됐고, `themes`/`plugins`/`settings` 등 administrator 전용 REST 엔드포인트가 모두 200으로 응답했다. 테마/플러그인 설치가 REST API로 가능할 가능성이 높다.

## 5. 1차 인증 실패의 원인 (참고, 실증하지 않음)

1차 시도 시점에 `config/secrets.yaml`에 저장돼 있던 값이 실제로는 이미 폐기됐거나 최신이 아닌 Application Password였던 것으로 보인다(사용자가 재발급 후 값을 교체하자 즉시 인증이 성공했다). 서버 측 헤더 스트리핑 등 다른 원인 가능성은 이번 결과로 배제됐다.

**참고 (정정됨):** `config/secrets.yaml`의 최상위 키 `WORDPRESS_APP_PASSWORD`와 중첩 필드 `wordpress.app_password`는 서로 다른 대상을 가리키는 별개 설정이다 — `config/config.yaml`의 `WORDPRESS_URL`이 `http://salarymate.test`(로컬)로 설정되어 있어, 최상위 `WORDPRESS_APP_PASSWORD`는 **로컬 salarymate.test용**이고, 이번에 재발급한 `wordpress.app_password`(중첩)는 **운영 blog.genon.app 전용**이다. 두 값이 다른 것은 정상이며, 동기화가 필요한 불일치가 아니다(최초 보고서 초안에서 "동기화 필요"로 잘못 서술했던 부분을 정정한다).

`modules/publisher.py`의 `_app_password()`는 최상위 `WORDPRESS_APP_PASSWORD`를 우선 사용하므로, 현재 발행 파이프라인이 실제로 `blog.genon.app`을 대상으로 동작하려면 `config/config.yaml`의 `WORDPRESS_URL`을 `blog.genon.app`으로 전환하는 시점에 맞춰 인증 정보 참조 방식도 함께 정리해야 한다 — 이는 이번 진단 범위 밖이며, calcmate.kr 관련 작업과도 무관하게 별도로 다룰 사안이다.

## 6. 결과표

| 항목 | 결과 |
|---|---|
| REST API 인증 | **성공** (재발급된 Application Password 기준) |
| 계정 role | **administrator** |
| themes 엔드포인트 접근 | 200 |
| plugins 엔드포인트 접근 | 200 |
| settings 조회 | 200 |
| posts 조회 | 200 |
| **판정 시나리오** | **A — administrator 권한 확인됨** |

## 7. 다음 단계 제안

시나리오 A에 해당하므로:

1. GeneratePress/Rank Math/UpdraftPlus 설치를 REST API로 시도하는 것은 **별도의 지시서**로 진행한다(이번 문서는 진단 전용이며 어떠한 설치/설정 변경도 수행하지 않았다).
2. `config/secrets.yaml`의 최상위 `WORDPRESS_APP_PASSWORD`(로컬용)와 `wordpress.app_password`(운영 blog.genon.app용)는 의도적으로 분리된 값이므로 수정하지 않는다. 다만 향후 발행 파이프라인이 로컬(salarymate.test)에서 운영(blog.genon.app)으로 전환될 때는 `modules/publisher.py`의 `_app_password()`가 최상위 키를 우선 참조한다는 점을 감안해, `config/config.yaml`의 `WORDPRESS_URL` 전환과 인증 정보 참조 방식을 함께 정리해야 한다(이번 범위 밖).
