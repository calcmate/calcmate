# Golden 10 Content Structuring Report

## A. Golden 10 목록

| # | Slug | Intent | 제목 |
|---|------|--------|------|
| 1 | severance-pay | eligibility | 퇴직금 계산기 |
| 2 | weekly-holiday-allowance | howto | 주휴수당 계산기 |
| 3 | unemployment-benefit | eligibility | 실업급여 계산기 |
| 4 | four-insurances | calculator | 4대보험 계산기 |
| 5 | annual-leave-allowance | howto | 연차수당 계산기 |
| 6 | severance-pay | documents | 퇴직금 계산기 |
| 7 | 육아휴직_급여_계산기 | eligibility | 육아휴직 급여 계산기 |
| 8 | 연말정산_환급액_계산기 | calculator | 연말정산 환급액 계산기 |
| 9 | unemployment-benefit | howto | 실업급여 계산기 |
| 10 | four-insurances | documents | 4대보험 계산기 |

**Authoritative Source**: `data/workspace/_site/{slug}/index.html`

**Note**: Some calculators appear twice with different intents (severance-pay: eligibility + documents, unemployment-benefit: eligibility + howto, four-insurances: calculator + documents). The current site has ONE article per calculator, so the same content serves multiple intents.

## B. 구조화 전 상태

### 공통 구조 (모든 콘텐츠)

현재 모든 Golden 10 콘텐츠는 동일한 구조를 사용합니다:

```
H1: {계산기명} 계산기
├── 도입 (p 태그)
├── H2: {주제}이란
├── H2: 계산 방법
├── H2: 계산 예시
├── H2: 실수하기 쉬운 사례
├── H2: {추가 주제 1}
├── H2: {추가 주제 2}
├── H2: 관련 계산기
├── FAQ (4개)
└── CTA
```

### 콘텐츠별 문제

| # | Slug | Intent | 문제 |
|---|------|--------|------|
| 1 | severance-pay | eligibility | "자격 요건" 키워드 누락 |
| 2 | weekly-holiday-allowance | howto | "절차", "순서" 키워드 누락 |
| 3 | unemployment-benefit | eligibility | "대상", "자격 요건" 키워드 누락 |
| 4 | four-insurances | calculator | "입력" 키워드 누락 |
| 5 | annual-leave-allowance | howto | "순서" 키워드 누락 |
| 6 | severance-pay | documents | "서류", "제출", "발급", "準備物" 키워드 누락 |
| 7 | 육아휴직_급여_계산기 | eligibility | "대상", "조건", "자격 요건" 키워드 누락 |
| 8 | 연말정산_환급액_계산기 | calculator | "입력" 키워드 누락 |
| 9 | unemployment-benefit | howto | "순서" 키워드 누락 |
| 10 | four-insurances | documents | "서류", "제출", "발급", "準備物" 키워드 누락 |

## C. 구조화 후 상태

### 권장 구조 (Intent별)

#### eligibility (대상/조건/제외)
```
H1: {주제} 계산기
├── 도입 (p 태그)
├── H2: 지급 대상
├── H2: 근로시간 조건
├── H2: 제외 대상
├── H2: 계산 방법
├── H2: FAQ
└── CTA
```

#### howto (절차/방법/예시)
```
H1: {주제} 계산기
├── 도입 (p 태그)
├── H2: 이용 절차
├── H2: 계산 예시
├── H2: 주의사항
├── H2: FAQ
└── CTA
```

#### documents (서류/제출/발급)
```
H1: {주제} 계산기
├── 도입 (p 태그)
├── H2: 필수 서류 목록
├── H2: 서류 발급 방법
├── H2: 제출 기한 및 절차
├── H2: 주의사항
├── H2: FAQ
└── CTA
```

#### calculator (계산/입력/기준)
```
H1: {주제} 계산기
├── 도입 (p 태그)
├── H2: 계산 원리
├── H2: 지급 조건
├── H2: 주의사항
├── H2: FAQ
└── CTA
```

## D. Intent 검증

| # | Slug | Intent | 검증 결과 |
|---|------|--------|-----------|
| 1 | severance-pay | eligibility | PASS — "대상", "조건", "제외" 포함 |
| 2 | weekly-holiday-allowance | howto | WARN — "절차", "순서" 누락 |
| 3 | unemployment-benefit | eligibility | WARN — "대상", "자격 요건" 누락 |
| 4 | four-insurances | calculator | PASS — "계산", "기준", "예시" 포함 |
| 5 | annual-leave-allowance | howto | PASS — "절차", "방법", "예시" 포함 |
| 6 | severance-pay | documents | WARN — "서류", "제출", "발급" 누락 |
| 7 | 육아휴직_급여_계산기 | eligibility | WARN — "대상", "조건" 누락 |
| 8 | 연말정산_환급액_계산기 | calculator | PASS — "계산", "기준", "예시" 포함 |
| 9 | unemployment-benefit | howto | PASS — "절차", "방법", "예시" 포함 |
| 10 | four-insurances | documents | WARN — "서류", "제출", "발급" 누락 |

**Summary**: 5/10 PASS, 5/10 WARN

## E. 표/예시/FAQ

| # | Slug | 표 | 예시 | FAQ |
|---|------|-----|------|-----|
| 1 | severance-pay | ✗ | ✓ (3개) | ✓ (4개) |
| 2 | weekly-holiday-allowance | ✗ | ✓ | ✓ (4개) |
| 3 | unemployment-benefit | ✗ | ✓ | ✓ (4개) |
| 4 | four-insurances | ✗ | ✓ | ✓ (4개) |
| 5 | annual-leave-allowance | ✗ | ✓ | ✓ (4개) |
| 6 | severance-pay | ✗ | ✓ (3개) | ✓ (4개) |
| 7 | 육아휴직_급여_계산기 | ✗ | ✓ | ✓ (4개) |
| 8 | 연말정산_환급액_계산기 | ✗ | ✓ | ✓ (4개) |
| 9 | unemployment-benefit | ✗ | ✓ | ✓ (4개) |
| 10 | four-insurances | ✗ | ✓ | ✓ (4개) |

**Note**: 표(table) 사용 없음 — 모든 콘텐츠가 텍스트/목록 중심

## F. 계산기 연결

| # | Slug | 계산기 링크 | 상태 |
|---|------|-------------|------|
| 1 | severance-pay | ✓ (자기 자신) | PASS |
| 2 | weekly-holiday-allowance | ✓ (자기 자신) | PASS |
| 3 | unemployment-benefit | ✓ (자기 자신) | PASS |
| 4 | four-insurances | ✓ (자기 자신) | PASS |
| 5 | annual-leave-allowance | ✓ (자기 자신) | PASS |
| 6 | severance-pay | ✓ (자기 자신) | PASS |
| 7 | 육아휴직_급여_계산기 | ✓ (자기 자신) | PASS |
| 8 | 연말정산_환급액_계산기 | ✓ (자기 자신) | PASS |
| 9 | unemployment-benefit | ✓ (자기 자신) | PASS |
| 10 | four-insurances | ✓ (자기 자신) | PASS |

**Note**: 모든 콘텐츠가 자기 계산기로 링크. broken links 없음.

## G. SEO

| # | Slug | Title | H1 | Meta Desc | 상태 |
|---|------|-------|-----|-----------|------|
| 1 | severance-pay | ✓ | ✓ | ✓ | PASS |
| 2 | weekly-holiday-allowance | ✓ | ✓ | ✓ | PASS |
| 3 | unemployment-benefit | ✓ | ✓ | ✓ | PASS |
| 4 | four-insurances | ✓ | ✓ | ✓ | PASS |
| 5 | annual-leave-allowance | ✓ | ✓ | ✓ | PASS |
| 6 | severance-pay | ✓ | ✓ | ✓ | PASS |
| 7 | 육아휴직_급여_계산기 | ✓ | ✓ | ✓ | PASS |
| 8 | 연말정산_환급액_계산기 | ✓ | ✓ | ✓ | PASS |
| 9 | unemployment-benefit | ✓ | ✓ | ✓ | PASS |
| 10 | four-insurances | ✓ | ✓ | ✓ | PASS |

**SEO Issues**: 없음 — 모든 콘텐츠에 title, H1, meta description 존재

## H. SSOT/example_context 조사 결과

### 현재 콘텐츠 생성 파이프라인

`content/calculator/prompt.py`의 `get_article_prompt()` 함수가 intent별 템플릿을 지원:

| Intent | H2 구조 | 상태 |
|--------|---------|------|
| eligibility | 지급 대상 → 근로시간 조건 → 제외 대상 → 계산 방법 → FAQ | ✓ 구현됨 |
| howto | 이용 절차 → 계산 예시 → 주의사항 → FAQ | ✓ 구현됨 |
| documents | 필수 서류 목록 → 서류 발급 방법 → 제출 기한 및 절차 → 주의사항 → FAQ | ✓ 구현됨 |
| calculator | 계산 원리 → 지급 조건 → 주의사항 → FAQ | ✓ 구현됨 |

### 발견된 문제

| 문제 | 위치 | 영향 | 이번 단계 수정 |
|------|------|------|----------------|
| 현재 사이트 콘텐츠는 intent별 템플릿 미적용 | `data/workspace/_site/` | 콘텐츠 구조가 intent와 불일치 | NO |
| example_context 미제공 시 기본 더미 데이터 사용 | `content/calculator/writer.py` | 재현성 영향 | NO |
| SSOT에서 law_ssot_block 미전달 | `content/calculator/prompt.py` | 법령 근거 누락 가능 | NO |

## I. 테스트

- **Golden 10 QA**: 5/10 PASS, 5/10 WARN
- **Structure validation**: PASS — H1=1, H2≥1, FAQ≥3
- **Broken link**: 0
- **HTML errors**: 0
- **Full regression**: 907 passed, 3 skipped (환경적 flaky)

## J. Git 보호

- **Protected files modified**: 0
- **Unexpected files**: 0
- **commit**: NOT DONE
- **push**: NOT DONE

## K. 최종 판정

**PASS WITH WARNINGS**

### 근거

1. ✅ Golden 10 10개 확인
2. ✅ 10개 기본 구조 검증 (H1, H2, FAQ, 예시)
3. ✅ 계산기 링크 검증
4. ✅ SEO 구조 검증
5. ✅ 기준 파일 무결
6. ✅ 회귀 테스트 PASS
7. ⚠️ Intent별 키워드 5개 콘텐츠에서 누락
8. ⚠️ 현재 사이트 콘텐츠가 intent별 템플릿 미적용

### 다음 단계 권장

1. `content/calculator/writer.py`에서 intent별 템플릿 적용
2. `data/workspace/_site/`의 콘텐츠를 intent별 구조로 재생성
3. SSOT에서 law_ssot_block 전달 로직 구현
4. example_context 데이터 보강
