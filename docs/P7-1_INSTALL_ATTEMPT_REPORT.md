# P7-1 — GeneratePress + Rank Math + UpdraftPlus 실서버 설치 시도 결과

**대상:** `https://blog.genon.app/` (계정 `geminia`, role: administrator)
**조사 시각:** 2026-08-24 (KST)
**성격:** 설치 시도 전 실현 가능성 진단. 어떠한 설치/활성화/설정 변경도 실제로 수행하지 않았다(쓰기 요청 0건 — 아래 결과 자체가 쓰기를 시도하지 않고도 판명 가능했다).

---

## 1. 무엇을 확인했나

administrator 권한이 있다고 해서 REST API로 테마/플러그인 설치가 가능하다고 단정하지 않고, 실제로 쓰기(POST)를 시도하기 전에 **`OPTIONS` 요청으로 각 엔드포인트가 어떤 HTTP 메서드를 지원하는지**부터 확인했다. `OPTIONS`는 서버 상태를 변경하지 않는 순수 조회이므로 지시서의 "설치 시도 안 함" 원칙을 지키면서 확인할 수 있었다.

## 2. 결과

| 엔드포인트 | 지원 메서드 (`Allow` 헤더 / 스키마) |
|---|---|
| `/wp-json/wp/v2/themes` | **`GET`만** |
| `/wp-json/wp/v2/plugins` | **`GET`만** |

WordPress 코어는 5.5 버전부터 `wp/v2/plugins`에 `POST`(설치)와 `PATCH/PUT`(활성화 상태 변경)을 기본 지원한다. 이 서버에서는 그 `POST`가 노출되지 않고 `GET`만 허용되어 있다. `wp/v2/themes`는 코어 자체가 원래도 읽기 전용(GET-only) 컨트롤러라 이 결과가 예상대로다.

`/wp-json/` 루트에서 확인한 활성 네임스페이스는 `oembed/1.0`, `two-factor/1.0`, `wp/v2`, `wp-site-health/v1`, `wp-block-editor/v1`, `wp-abilities/v1`뿐이며, 플러그인/테마 설치를 대신 처리할 만한 커스텀 네임스페이스는 없다.

## 3. 판정

**administrator 권한과 무관하게, 이 서버는 REST API를 통한 테마/플러그인 설치 자체를 서버 레벨에서 차단하고 있다.**

일반적으로 이런 패턴은 관리형(managed) WordPress 호스팅에서 보안을 위해 `wp-config.php`에 `DISALLOW_FILE_MODS`(또는 `DISALLOW_FILE_EDIT`) 상수를 설정해, 대시보드의 파일 시스템 변경 기능(테마/플러그인 설치·수정·업데이트)을 원천적으로 막아둔 경우에 나타난다. 이 경우 관리자 role이어도 wp-admin 대시보드 UI 자체에서도 "설치" 버튼이 숨겨지거나 비활성화되어 있을 가능성이 높다(단, 이는 REST 조사만으로는 확정할 수 없음 — 실제 wp-admin 화면을 봐야 확인 가능).

## 4. 지시서 ①~⑤ 대비 현재 상태

| 단계 | 상태 |
|---|---|
| ① GeneratePress 설치·활성화 | **불가 — REST API 미지원 (Allow: GET만)** |
| ② Rank Math 설치·활성화·초기설정 | **불가 — 설치 단계(POST)부터 REST API 미지원** |
| ③ UpdraftPlus 설치·활성화 | **불가 — 동일 사유** |
| ④ Rank Math 재확인(canonical/noindex/sitemap) | 미착수(②가 선행되어야 하므로 보류) |
| ⑤ UpdraftPlus 백업 가능 여부(zip extension) | 미착수(③이 선행되어야 하므로 보류) |

우회(예: 커스텀 zip 업로드 엔드포인트를 찾거나, 다른 인증 방식을 시도하는 등)는 시도하지 않았다.

## 5. 다음 단계 제안 — 사용자 판단 필요

REST API만으로는 ①~③을 진행할 수 없다. 아래 중 실제로 사용 가능한 접근 경로가 있는지 확인이 필요하다.

1. **wp-admin 실제 로그인 비밀번호**(Application Password 아님 — Application Password는 REST/XML-RPC Basic Auth 전용이며 wp-admin 로그인 폼에는 사용할 수 없음)가 있다면, 브라우저로 직접 로그인해 대시보드에서 설치를 시도해볼 수 있다. 다만 `DISALLOW_FILE_MODS`가 걸려 있다면 대시보드에서도 동일하게 막혀 있을 가능성이 크다.
2. **호스팅 관리 패널(cPanel, Plesk, 또는 지인이 쓰는 호스팅사 자체 패널) 접근권한** — 대부분의 관리형 호스팅은 플러그인/테마를 자사 패널에서 별도로 설치하게 하는 경우가 많다.
3. **FTP/SFTP 접근권한** — 테마/플러그인 zip을 직접 `wp-content/themes/`, `wp-content/plugins/`에 업로드하는 방식.
4. 위 셋 다 없다면, **지인(서버 관리자)에게 GeneratePress·Rank Math·UpdraftPlus 3개 설치를 직접 요청**하는 것이 유일한 경로다.

어떤 접근 경로를 쓸 수 있는지 확인해 주시면, 그에 맞춰 다음 단계를 진행하겠습니다. 우회 시도는 하지 않았고, 그렇게 하지 않을 것이다.
