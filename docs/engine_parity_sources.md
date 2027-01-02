# Engine Parity — Independent Source Verification

Date: 2026-12-19

This document records official sources used to independently verify the constants
and formulas behind the 13 engine-parity calculator targets. Statute citation alone
does not confer VERIFIED status; these notes are the provenance record.

## Labor / leave

- annual-leave-allowance, annual-leave-remaining:
  근로기준법 제60조 (연차 유급휴가), MOEL 1350 guidance.
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1025589733
  https://1350.moel.go.kr/rtmview.do?id=1000064320
  AP-9.1 (2027-01-02): 근로기준법 제18조·제49조·제60조·제61조, 시행령 제6조와 별표 2 제4호,
  대법원 2021다227100, 대법원 2022다245419.
- weekly-holiday-allowance:
  근로기준법 제55조, 시행령 제30조, MOEL calculation guidance.
  https://law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1025589731
  https://www.moel.go.kr/minwon/fastcounsel/fastcounselView.do?inetDcssMngId=202401081620124231000
- severance-pay:
  근로자퇴직급여 보장법 제8조, MOEL FAQ, 고용노동부 퇴직금 계산기.
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1023689759
  https://www.moel.go.kr/faq/faqView.do?seqRepeat=89
  AP-9.1 (2027-01-01): 근로기준법 제2조, 시행령 제6조, 고용노동부 퇴직금 계산기의 계산 코드(끝수, 3개월 시작일).
  https://www.moel.go.kr/retirementpayCal.do
- unemployment-benefit:
  고용보험법 제40조·제45조·제46조·제50조, 시행령 제68조, 고용24 모의계산.
  https://www.law.go.kr/LSW/lsInfoR.do?ancYnChk=0&chrClsCd=010202&efYd=20260820&lsiSeq=283373
  https://www.work24.go.kr/cm/c/f/1100/selecSimulate.do?systId=SI00000002

## Tax / insurance

- freelancer-tax-3p3:
  소득세법 제127조·제129조, 지방세법 제103조의13, 시행령 제184조.
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1032884447
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029626627
- 연말정산_환급액_계산기:
  소득세법 제137조, NTS 연말정산 세액계산, 지방세법 제103조의15.
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029626681
  https://www.nts.go.kr/nts/cm/cntnts/cntntsView.do?cntntsId=7870
- 육아휴직_급여_계산기:
  고용보험법 시행령 제95조.
  https://www.law.go.kr/lsLinkProc.do?joNo=009500000&lsNm=%EA%B3%A0%EC%9A%A9%EB%B3%B4%ED%97%98%EB%B2%95%20%EC%8B%9C%ED%96%89%EB%A0%B9&mode=10
  AP-9.1 (2027-01-02): 고용보험법 제70조, 시행령 제95조의3, 남녀고용평등법 제19조,
  MOEL 1350 https://1350.moel.go.kr/rtmview.do?id=1000325316
- four-insurances:
  국민연금 (NPS), 건강보험 (NHIS), 고용보험 (MOEL), 산재보험 (MOEL).
  https://www.nps.or.kr/pnsinfo/ntpsklg/getOHAF0038M0.do
  https://www.nhis.or.kr/nhis/together/wbhaea01000m01.do?articleNo=11008009&mode=view
  https://www.moel.go.kr/common/downloadFile.do?bbs_id=23&bbs_seq=20250201336&file_ext=pdf&file_seq=20250202041
  https://www.moel.go.kr/info/lawinfo/instruction/view.do?bbs_seq=20241201937

## Other

- loan-repayment-calculator:
  원리금균등 상환 표준 공식 (P i / (1-(1+i)^-n)). Not a Korean statute.
  https://extension.colostate.edu/resource/long-term-loan-repayment-methods
- real-estate-brokerage-fee:
  공인중개사법 시행규칙 제20조 별표 1 (주택 중개보수 상한요율).
  https://www.law.go.kr/LSW/flDownload.do?bylClsCd=110201&flSeq=168170267&gubun=
  https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo=0020&lsiSeq=288753&urlMode=lsScJoRltInfoR
- 자동차_취등록세_계산기:
  지방세법 제12조 (취득세), 제28조 (등록면허세).
  https://www.law.go.kr/LSW//lsLawLinkInfo.do?chrClsCd=010202&lsId=001649&lsJoLnkSeq=1000683639&print=print
  https://www.law.go.kr/LSW/lsLinkCommonInfo.do?lsJoLnkSeq=1026456303
  AP-9.1 (2027-01-02): 지방세법 제10조의5·제17조, 시행령 제18조·제23조, 지방세특례제한법 제22조의2·제66조·제67조·
  제177조의2·제180조, 산업통상부고시 제2026-160호(친환경차 요건).
- bmi-calculator:
  CDC BMI formula.
  https://www.cdc.gov/bmi/faq
- four-insurances note: rates vary by year; 2025/2026 differences recorded above.

## AP-9.1 5묶음 (2027-01-02)
- real-estate-brokerage-fee: 공인중개사법 시행규칙 제20조, 별표 1·2 (국토교통부령 제1611호, 2026-08-28 시행)
- jeonse-vs-monthly: 비교 방법은 계산기가 정한 규칙. 전환율 상한은 주택임대차보호법 제7조의2, 시행령 제9조. 기준금리 연 3.25%(2026-11-26부터)는 한국은행 기준금리 추이
  https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643
- loan-repayment-calculator: 남은 원금을 회차마다 줄여 가며 구한 값. 최고이자율 안내는 이자제한법 제2조

## AP-9.1 6묶음 (2027-01-02)
- military-discharge-date: 병역법 제18조·제19조·제30조·제42조, 시행령 제27조·제56조, 민법 제160조, 사회복무요원 소집업무 규정
  별표 5의 2차 단축 계획(병무청훈령 제2237호, 2026-10-30 시행)
- bmi-calculator: 대한비만학회 2022 비만 진료지침, 질병관리청 국가건강정보포털 "비만"(25 이상, 허리둘레 남 90cm·여 85cm)
  https://www.jomes.org/journal/view.html?doi=10.7570%2Fjomes23031

## AP-4.1 (2027-01-02)
- hourly-monthly-wage: 최저임금법 제5조·제6조와 부칙(법률 제15666호) 제2조, 시행령 제3조·제5조·제5조의2, 시행규칙 제2조, 고용노동부 고시 제2026-60호.
  월 209시간과 2,236,300원은 최저임금위원회의 연도별 최저임금 결정현황
  https://www.minimumwage.go.kr/minWage/policy/decisionMain.do

## AP-9.3 부가세 (2027-01-02)
- vat-calculator: 부가가치세법 제29조제3항·제7항, 제30조. 1원 미만 반올림은 법에서 정한 것이 아니라 CalcMate의 표시 기준이다
