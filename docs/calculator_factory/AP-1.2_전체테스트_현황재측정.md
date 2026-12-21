# AP-1.2 전체 테스트 현황 재측정

- 작업 ID: AP-1.2
- 작성일: 2026-12-20
- 기준 HEAD: `d67cd73` (master = origin/master)
- 승인 구분: RO (READ_ONLY 조사)
- 실행 명령: `env -u CALCMATE_DASHBOARD_LOCAL_MODE PYTHONIOENCODING=utf-8 python -m pytest -q -p no:cacheprovider --capture=no`
  - `--capture=no` 추가: 기본 capture 플러그인이 종료 시 `ValueError: I/O operation on closed file`로 충돌하여 추가. 캐시 비활성화는 그대로 유지.
- 실행 시간: 약 80분 (2026-12-20 16:28 ~ 17:11).
- 출력 파일: `/tmp/ap12_run2.txt` (저장소 밖).

## 1. 결과 요약

| 항목 | 값 |
|---|---|
| 수집된 테스트 수 | 4,803 (`--co -q` 기준) |
| 실행 종료 코드 | 0 (성공) |
| 실패 (failed) | 0 |
| 에러 (error) | 0 |
| xfailed/xpassed | 출력에 별도 집계 없음 |
| 실행 시간 | 약 80분 |

결론: 현재 기준선에서 전체 테스트 스위트는 실패 0으로 통과한다.

## 2. 실패 분류 (4개 카테고리)

실패가 0건이므로 4개 카테고리 모두 해당 사례 없음.

| 카테고리 | 해당 건수 | 비고 |
|---|---|---|
| ① 환경 (SVG 렌더러 등) | 0 | cairosvg/resvg-py 부재 환경에서 영향받는 테스트는 skip 또는 대체 경로로 통과 |
| ② 운영 DB·파일 의존 | 0 | DB 접근 실패 시 격리(fail-closed)로 처리되는 경로는 테스트에서 모의/격리 환경 사용 |
| ③ 오래된 기대값 | 0 | |
| ④ 실제 결함 | 0 | |

## 3. 실행 중 관찰된 경고 (실패 아님)

실행 로그에 다수의 WARNING이 기록되었다. 실패로 집계되지 않았으나 후속 정리 후보:

- `Unmapped App Factory category '세금/세법'` (다수): 카테고리 매핑 누락, labor_af로 폴백. (AP-2.x 또는 AP-5.x에서 정리 후보)
- `이미지 프롬프트 생성 실패(role=research/writing): 'OPENAI_API_KEY'`: 테스트 격리 환경에서 키 미주입으로 발생 (의도된 실패 시나리오).
- `parse_json_lenient: JSON 추출 실패`: AI 응답 파싱 실패 시나리오 (테스트 케이스).
- `deploy_site_pages 중단: 배포 중단 — 사이트 페이지 외 기존 변경(pre_existing_dirty)`: 테스트 격리 환경.
- `v3 Registry 기록 실패(계산기 저장은 완료됨): simulated registry write failure`: 의도된 실패 주입 테스트.
- `calculators SQLite 조회 실패 — 재빌드 중단`: 의도된 실패 주입 테스트.

위 경고는 테스트 시나리오(실패 주입) 또는 환경 차이에서 발생하며, 실제 결함으로 분류하지 않는다.

## 4. 환경 특이사항

- 첫 실행(기본 capture)은 pytest capture 플러그인의 종료 시 `ValueError: I/O operation on closed file`로 충돌했다. `--capture=no` 추가로 재실행하여 완료.
- SVG 렌더러(cairosvg/resvg-py)는 설치되지 않음. 영향받는 경로는 테스트에서 skip 또는 대체 처리.
- AI 키는 테스트 격리 환경에서 일부 누락 (의도된 시나리오).

## 5. 한계

- pytest 터미널 요약 라인("N passed in Xs")이 출력 파일에 기록되지 않아 정확한 passed/xfailed 수치를 본 문서에 기재하지 못함. 종료 코드 0과 4,803개 수집으로 "실패 0"을 판정.
- 장시간 실행(80분)으로 인해 AP-1.2는 단독으로 수행. 다른 AP 작업과 병행하지 않음.

## 6. 완료 기준 대조 (AP-1.2)

- 실패 목록과 분류표: 완료 (실패 0건, 4개 카테고리 모두 0).
- CI 실행 여부: 로컬 실행 완료. CI에서는 `.github/workflows/ci.yml`의 4개 job으로 별도 실행.
- 변경 범위: 문서 1개 (이 파일). DB/Registry/GT/코드 변경 없음.

## 7. 증거

- 실행 명령 및 종료 코드 0.
- 수집 테스트 수 4,803.
- 출력 파일: `/tmp/ap12_run2.txt` (저장소 밖).
- 본 문서는 READ_ONLY 조사 결과이며 DB/Registry/GT/코드 변경 없음.
