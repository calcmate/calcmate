# AP-7.6 BMI·퇴직금 본문 수정 기록

- 작업 ID: AP-7.6 (DATA·GIT) · 작업일: 2026-12-22 · 기준 커밋: `f95ae88`
- 승인: 사용자 2026-12-22 (운영 DB 본문 수정과 PR 생성). 병합은 별도 승인
- 계산 코드: 바꾸지 않음. 두 계산기의 `script.js`는 이전과 같다.

## 1. 바꾼 내용

| 계산기 | 위치 | 변경 전 | 변경 후 | 이유 |
|---|---|---|---|---|
| BMI | 본문 "판정 기준" | 18.5~24.9 정상체중, 25~29.9 과체중, 30 이상 비만 | 18.5 이상 23 미만 정상체중, 23 이상 25 미만 비만전단계, 25 이상 30 미만 1단계 비만, 30 이상 35 미만 2단계 비만, 35 이상 3단계 비만 | 계산기는 대한비만학회 기준으로 판정하는데 설명은 다른 기준을 씀 |
| BMI | 본문 예시 | BMI 26은 과체중 | BMI 26은 1단계 비만. WHO 기준과 이름이 다를 수 있다는 안내 추가 | 같음 |
| BMI | FAQ "BMI의 판정 기준은 무엇인가요?" | 위와 같은 옛 기준 | 계산기와 같은 6단계 | 같음 |
| 퇴직금 | 본문 "주의사항" 5개 항목 | `1. **계속근로 요건**: …` | 번호 목록과 굵은 글씨 (문장은 그대로) | 별표가 화면에 그대로 보임 |

## 2. 공식 근거

| 내용 | 근거 | 확인일 |
|---|---|---|
| 18.5 / 23 / 25 / 30 / 35 구분과 이름 | 대한비만학회 분류. [Archives of Obesity and Metabolism 1(1), 2022](https://koreascience.kr/article/JAKO202221649021694.pdf) 본문에서 확인. 학회 진료지침 원문은 직접 열어 보지 못함 | 2026-12-22 |
| WHO: 25 이상 과체중, 30 이상 비만 | [WHO Obesity and overweight](https://www.who.int/news-room/fact-sheets/detail/obesity-and-overweight) | 2026-12-22 |

**계산 확인:** 배포된 `script.js`의 판정 코드를 읽어 본문·FAQ의 기준과 이름이 모두 같은지 `tests/test_ap76_bmi_severance_content.py`가 비교한다.

## 3. 운영 DB 변경 기록

대상은 `data/blog_auto.db`의 `calculators` 표 2행이다. DB는 Git에 없으므로 여기에 남긴다. 값은 sha256 앞 12자리다.

| slug | 열 | 변경 전 | 변경 후 |
|---|---|---|---|
| `bmi-calculator` | `article_content` | `8d79aac06b0a` | `7ec2a5bba797` |
| `bmi-calculator` | `faq` | `34aa877cafd6` | `50755e01e74a` |
| `severance-pay` | `article_content` | `773fb046a847` | `7f383ca8790c` |

- 두 행의 `updated_at`도 바뀌었다. 백업과 모든 표를 비교해 다른 변경이 없음을 확인했다.
- 백업: `data/backups/blog_auto_ap76_20261222_171955.db`
- 도구: `scripts/fix_bmi_severance_content.py` (미리보기 기본, 검토한 내용과 다르면 중단)
- 검증 시점을 뜻하는 `content_hash` 등은 고치지 않았다.

## 4. 되돌리는 방법

PR을 되돌리고, 백업에서 두 행의 `article_content`와 `faq`를 복원한다. 백업 파일 전체로 덮어쓰면 그 뒤의 다른 변경까지 사라지므로 두 행만 복원한다.

BMI 본문의 다른 오류(제안자 이름 등)는 이번 범위가 아니며 AP-8.5 사실 점검 문서에 기록한다.
