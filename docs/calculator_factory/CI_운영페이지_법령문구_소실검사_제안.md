# CI 제안: 운영 페이지 법령 문구·title·description 소실 검사

- 상태: **제안만** (구현·CI 편집 없음)
- 목적: 재빌드·DB 반영·템플릿 변경 PR에서 운영 `_site` 페이지의 법령 문구·title·description이 조용히 사라지거나 바뀌는 회귀를 PR 단계에서 차단한다.
- 계기: 2026-12-21 운영 콘텐츠 퇴행 복원(AP-2.1/2.6)과 `_site` 재생성 비교.

## 1. 검사 대상

`data/workspace/_site/*/index.html` 중 계산기 15개와 공통 법령 페이지(terms, privacy)를 대상으로 한다.

| 항목 | 추출 방법 | 비교 기준 |
|---|---|---|
| title | `<title>`, `og:title`, `twitter:title` | 기준 스냅샷과 정규화 후 완전 일치 |
| description | `meta[name=description]`, `og:description`, `twitter:description` | 기준 스냅샷과 정규화 후 완전 일치 |
| JSON-LD FAQ | `FAQPage.mainEntity[].name/acceptedAnswer.text` | 질문·답변 개수와 각 텍스트 일치 |
| 가시 FAQ | `.sm-faq-q`, `.sm-faq-a` | JSON-LD와 동일하게 비교 |
| 본문(article) | `article_content` 렌더 영역 | 기준 스냅샷 대비 문장 누락·축약 검사 |
| 법령 notice | notice/법령 안내 영역 | 기준 스냅샷과 일치 |
| 필수 법령 표현 | 기준 스냅샷의 “법 제…조”, “시행령”, 요율·상한·하한 문장 | 삭제 시 실패 |

정규화: 공백·줄바꿈·HTML 엔티티 차이만 허용한다. 스크립트 위치(inline/외부), 생성 시각, sitemap 날짜, `SM_CONFIG` 직렬화 차이는 비교에서 제외한다.

## 2. 기준 스냅샷과 허용 목록

- 기준 스냅샷: 직전에 승인·병합된 운영 콘텐츠(예: `master`의 `_site` 또는 별도 읽기 전용 JSON). PR이 기준을 바꿀 때는 **같은 PR에서 스냅샷 변경 diff를 명시**한다.
- 허용 목록: PR에 `approval:content-change` 라벨 또는 `docs/content_change_allowlist_<PR>.md`가 있고, 변경된 slug·필드·사유·법령 근거가 적힌 경우에만 해당 차이를 통과시킨다. 라벨·파일이 없으면 실패한다.
- 소실(삭제·길이 감소·FAQ 개수 감소)은 허용 목록이 있어도 **실패**로 처리한다. 문구 변경·추가만 허용 목록으로 통과시킨다.

## 3. 실행 위치와 트리거

- PR 체크 이름(안): `operating-content-loss-check` — 읽기 전용, 네트워크 호출 없음, 자동 수정 없음.
- 트리거: PR이 `modules/app_generator.py`, `modules/app_factory.py`, `modules/contract_loader.py`, `scripts/_rebuild_site.py`, `data/workspace/_site/**`, 계약(`docs/contract_schema/**`), 운영 콘텐츠 DB·시드 파일을 변경할 때.
- 기존 `parity`/`_site` 동결 가드와 별도 job으로 두되, 결과 요약을 PR 코멘트로 남긴다.
- 실패 메시지에는 slug·필드·사라진 문장(최대 N자)·기준/현재 해시를 출력한다.
- 구현 시 기존 read-only 구조 검사(`scripts/_check_all_calculators_site_structure.py`)를 확장하거나 별도 `scripts/check_operating_content_loss.py`로 둔다. **어느 쪽이든 별도 승인(CODE·CI) 후 구현한다.**

## 4. 이번 PR에서 하지 않는 것

- 검사 스크립트 구현, GitHub Actions 수정, branch protection 변경, 기준 스냅샷 생성
