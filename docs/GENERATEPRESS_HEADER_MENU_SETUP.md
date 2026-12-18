# 로컬 WordPress 헤더/메뉴 구성 (GeneratePress 기준)

**작업일시:** 2026-08-22
**대상:** `http://salarymate.test` (로컬 테스트, `blog.genon.app` 접근 0건)

---

## STEP 0 — 작업 전 상태

```
git status --short: 225개 항목(작업 전, 무변경 유지 확인)
활성 테마: GeneratePress (기존 채택 상태 그대로)
Menus: 없음(0개, /wp-json/wp/v2/menus → [])
Menu locations: primary(주 메뉴) 1개 등록, 배정된 메뉴 없음(menu:0)
Site Identity: title="SALARYMATE", tagline="급여·퇴직금·근로계약 계산 플랫폼" (이미 설정된 상태로 발견됨)
WordPress categories: 1개(미분류, count=10)
WordPress pages: 0개
Golden 10: post ID 397~406, 10건, 전부 status=publish
```
Golden 10 post ID/URL/content hash 기준값 → [docs/_golden10_menu_pre_snapshot.json](_golden10_menu_pre_snapshot.json)

## STEP 1 — 안전 확인

```
cfg["WORDPRESS_URL"] = http://salarymate.test  ✅
blog.genon.app 요청 0건(전체 작업)
```

---

## 1. 확정된 메뉴 구조

Repository/WordPress 실데이터를 먼저 조사한 결과, 다음 제약이 확인됐다:

- WordPress Pages = **0개** (About/문의 등 실제 페이지 없음)
- WordPress Categories = **"미분류" 1개뿐** (Golden 10 발행 시 Blog Line이 카테고리를 지정하지 않는 설계라 세부 카테고리가 존재하지 않음)
- Calculator Web App은 `data/workspace/_site/`의 로컬 정적 파일일 뿐, 실제 도달 가능한 공개 URL이 현재 없음(`CNAME` 파일에 `calcmate.kr` 기재돼 있으나 실배포 여부 미확인 — 외부 도메인 접근 금지 원칙에 따라 확인하지 않음)

"존재하지 않는 카테고리나 빈 페이지로 연결되는 메뉴는 만들지 않는다"는 원칙에 따라, **실제로 존재하고 실제 콘텐츠가 있는 대상 2건만** 메뉴에 포함했다:

| # | 메뉴 항목 | 연결 대상 | 종류 |
|---|---|---|---|
| 1 | 홈 | `http://salarymate.test/` | 프런트 페이지(실제 존재, 항상 유효) |
| 2 | 콘텐츠 모음 | `http://salarymate.test/category/%eb%af%b8%eb%b6%84%eb%a5%98/` | 기존 "미분류" 카테고리 아카이브(실제 존재, Golden 10 10건 전부 포함) — 메뉴 표시명만 사용자 친화적으로 "콘텐츠 모음"으로 라벨링(실제 카테고리 slug/구조는 변경하지 않음) |

메뉴 항목 수: **2개**(과제에서 허용한 상한 5~6개보다 적음 — 이유는 아래 §2 참조). `#`/빈 링크/미완성 링크 **0건**.

생성 방식: WordPress REST API(`POST /wp-json/wp/v2/menus`, `POST /wp-json/wp/v2/menu-items`)를 사용해 메뉴(ID=25, "주 메뉴")를 만들고 `primary` 위치에 직접 배정. 관리자 GUI 클릭 대신 REST API를 사용했으나 결과는 "외모 → 메뉴"에서 수행하는 것과 동일한 DB 반영(`wp_terms`/`nav_menu_item` 포스트 타입)이다.

## 2. 연결할 페이지가 아직 없어서 보류한 항목

| 보류 항목 | 이유 | 필요한 선행 작업 |
|---|---|---|
| 계산기 모음 | Calculator Web App(`data/workspace/_site/`)이 아직 실제 공개 URL로 배포되지 않음. `CNAME`이 `calcmate.kr`을 가리키나 실제 서비스 여부 미확인(외부 도메인 접근 금지 원칙 준수를 위해 이번 작업에서 확인하지 않음) | Calculator Web App을 실제 접근 가능한 URL로 배포 확인 후 Custom Link 추가 |
| 카테고리별 메뉴(4대보험/연차·휴가/급여·수당/퇴직 등) | WordPress 카테고리가 "미분류" 1개뿐 — Golden 10 게시 시 카테고리를 지정하지 않는 현재 Blog 발행 설계 때문에 세부 카테고리 자체가 존재하지 않음 | Golden 10(또는 향후 게시물)에 실제 WordPress 카테고리를 부여하는 별도 작업(이번 "헤더/메뉴" 범위 밖 — Golden 10 콘텐츠/메타데이터 변경은 이번 작업에서 금지됨) 필요 |
| 소개 | About 성격의 WordPress Page가 존재하지 않음 | Page 생성 작업(이번 범위 밖) |
| 문의 | Contact 성격의 WordPress Page가 존재하지 않음 | Page 생성 작업(이번 범위 밖) |

## 3. Site Identity 설정값

이미 올바르게 설정된 상태로 발견되어 **변경하지 않고 값만 확인**했다:

```
사이트 제목: SALARYMATE
태그라인: 급여·퇴직금·근로계약 계산 플랫폼
로고: 없음(텍스트 로고만 사용 중 — 이미지 로고 미제작, 원칙 그대로 준수)
```

**참고(수정하지 않음, 발견만 기록)**: 태그라인 값은 WordPress 코어 설정(`blogdescription`)에 올바르게 저장되어 있으나, 브라우저에서 실제 헤더 영역에는 시각적으로 표시되지 않는 것을 확인했다(`<h1 class="main-title">`만 렌더링되고 태그라인 `<p>` 요소는 헤더 마크업에 없음). 이는 GeneratePress Customizer의 "Display Site Tagline" 유형 토글이 꺼져 있을 가능성이 높다. 이 토글 조정은 Customizer 디스플레이 세부 설정이라 "헤더/메뉴 부분만" 범위를 벗어날 수 있어 이번 작업에서는 건드리지 않고 발견 사실만 기록한다.

## 4. PC/모바일 헤더 검수 결과

### PC (1440×900)
- 헤더 높이 100px, 메뉴 링크 2개 정상 렌더링("홈", "콘텐츠 모음"), `#`/빈 링크 없음.
- 헤더 `position: relative`(sticky 미적용 — 기본값 유지, 임의 활성화 안 함).
- Golden 10 중 3개(post 397/400/406) 표본 확인 — 헤더 높이(100px)·메뉴 링크 수(2개)·position 전부 일관됨.
- Console 오류 3개 페이지 전부 **0건**.

### 모바일 (375×812, 390×844)
- 두 폭 모두 `document.documentElement.scrollWidth === window.innerWidth` — **가로 스크롤 0건**.
- 햄버거 메뉴 토글 클릭(JS 이벤트) → `nav display:block`으로 정상 전환, 메뉴 항목 2개 모두 표시, 터치 영역 각 60px 높이(권장 44px 이상 충족).
- 375px/390px 모두 사이트 제목 "SALARYMATE" 잘림 없음(`scrollWidth <= clientWidth`로 확인).
- Console 오류 두 폭 모두 **0건**.

## 5. Golden 10 영향 확인

```
Golden 10 post 수: 10 → 10 (무변경)
Golden 10 content hash: 10/10 전부 동일(작업 전 스냅샷과 재조회 비교, 전수 일치)
Golden 10 status: 전부 publish 유지
```
메뉴/헤더 변경은 표시 레이어(테마 렌더링)에만 영향을 주었고, 게시물 자체는 전혀 건드리지 않았다.

## 6. Repository/DB 영향 확인

```
git status --short: 225(작업 전) → 226(작업 후, docs/_golden10_menu_pre_snapshot.json 1건 추가 — 스냅샷 파일)
calculators 테이블: 14 → 14 (무변경)
```
메뉴/Customizer 설정은 WordPress DB(`wp_terms`/`wp_posts`(nav_menu_item)/`wp_options`)에만 반영되며, Repository와 Calculator DB에는 영향이 없음을 확인했다.

---

## STEP 10 — 결과표

| 항목 | 결과 |
|---|---|
| 메뉴 항목 수 | 2개 |
| 메뉴 위치(Primary) 할당 | PASS |
| 빈 링크/# 링크 존재 | 0 |
| 모바일 메뉴 정상 | PASS (375px, 390px 둘 다) |
| Site Identity 설정 | PASS (기존에 이미 올바르게 설정됨, 태그라인 시각적 미표시는 별도 기록) |
| Golden 10 hash 변경 | 0/PASS |
| Console Error | 0/PASS |
| Repository 변경 | 0(스냅샷 파일 제외)/PASS |

---

## STEP 11 — 다음 단계(사이드바 구성)로 넘어가기 위해 필요한 선행 작업

1. **카테고리 부여**: Golden 10(및 향후 게시물)에 실제 WordPress 카테고리를 지정하는 작업 — 현재는 "미분류" 하나뿐이라 사이드바의 카테고리 위젯도 의미 있는 목록을 보여줄 수 없음. 이 작업은 Blog 발행 로직(또는 게시 후 수동 분류) 변경이 필요해 별도 승인 과제로 분리 권장.
2. **Calculator Web App 배포 확인**: `CNAME`(`calcmate.kr`)이 실제로 라이브 상태인지 확인 후 "계산기 모음" 메뉴 항목 추가.
3. **Page 생성**: 소개/문의 등 Page가 필요하면 별도 작업으로 생성.
4. **태그라인 표시 여부 결정**: GeneratePress Customizer의 태그라인 표시 토글을 켤지 여부는 다음 디자인 단계에서 사람이 결정.

이번 단계(헤더/메뉴)의 목표 — "실제 사이트처럼 보이는 헤더/메뉴 구조" — 는 **현재 존재하는 실제 데이터 범위 내에서 달성**했다. 항목 수가 적은 것은 부족해서가 아니라, 가짜/빈 링크를 만들지 않는다는 원칙을 지킨 결과다.
