# 숨은돈레이더 (refund-radar)

놓친 환급금·숨은 돈을 **공식 창구 30곳**으로 안내하는 PWA. 1분 진단(상황 체크 → 우선순위), 전체 레이더(30개 공식 항목·6개 분야), 소멸시효 캘린더, 스미싱·사기 방지, 계산·팁의 5개 탭으로 구성합니다.

- 라이브: https://kiyoung762-design.github.io/refund-radar/
- 기준일: 2026-12-30
- 운영: 다온소프트 (DAONSOFT)

> 본 앱은 국세청·국민건강보험공단·금융결제원·여신금융협회 등 공개 자료를 바탕으로 만든 개인 참고용 안내 앱이며, 공식 공공기관이나 금융기관이 아닙니다. 실제 조회·신청은 각 공식 사이트에서 직접 진행하세요.

## 구성
- `index.html` — 단일 페이지 앱 (5개 탭: 1분 진단 · 전체 레이더 · 소멸시효 · 사기 방지 · 계산·팁)
- `css/app.css` — 딥 네이비(#0D1B2A) + 로열 골드(#C9A227) + 에메랄드 포인트 + 아이보리 문서 카드 톤
- `js/data.js` — 검증한 공식 항목 30개·분야 6개·상황 15개·스미싱 체크·팁 데이터
- `js/app.js` — 진단 매칭·검색·필터·펼침·localStorage 체크·타이머 정렬·계산기·모달
- `manifest.json`, `sw.js`, `icons/` — PWA (앱 껍데기만 캐시)
- `privacy.html` — 개인정보처리방침
- `tools/make_icons.py`, `tools/verify.py` — 아이콘 생성, Playwright QA(390×844 · 1280×720)

## 개인정보
- 주민등록번호·계좌번호·비밀번호·인증서를 **입력받지 않습니다.**
- 진단 상황 선택·확인 완료 체크·안전 점검 체크만 브라우저 `localStorage`(`refundRadar.v1`)에 저장합니다.
- 계산 탭 입력값은 저장하지 않습니다. 광고·분석·쿠키 없음.

## 수록 항목 30개 (분야별)

### 세금·연말정산·국세 (4)
1. 국세 미수령 환급금 — `hometax.go.kr` (+ 오픈서비스 `openservice.go.kr/refundInquiry`) · 시효 5년
2. 종합소득세·연말정산 경정청구 — `hometax.go.kr` · 5년(후발적 3개월, 국세기본법 제45조의2)
3. 근로·자녀장려금 — `nts.go.kr` · 정기 5.1~6.1, 기한 후 6.2~12.1(95% 지급)
4. 지방세 미환급금 — `wetax.go.kr` 환급금 빠른조회 (+ 서울시 `etax.seoul.go.kr`) · 5년

### 건보·국민연금·사회보험 (6)
5. 건강보험 본인부담상한액 초과금 — `nhis.or.kr` · 3년 (2026년 최고상한액 843만 원, 요양병원 120일 초과 등 1,096만 원)
6. 건강보험료 과오납 환급금 — `nhis.or.kr` · 3년
7. 국민연금 과오납금·반환일시금 — `nps.or.kr` · 5년(지급연령도달 10년)
8. 실업급여(구직급여) — `work24.go.kr` · 이직 다음날부터 12개월
9. 조기재취업수당 — `work24.go.kr` · 재취업 12개월 후 청구
10. 산재보험 급여(휴업급여·장해급여) — `comwel.or.kr` · 3년(장해·유족 5년)

### 금융·휴면계좌·카드 (6)
11. 어카운트인포(계좌정보통합관리) — `payinfo.or.kr` · 휴면예금 시효 5년
12. 카드포인트 통합조회·계좌입금 — `cardpoint.or.kr` · 보통 5년
13. 휴면예금 찾아줌 — `kinfa.or.kr` · 예금 5년·보험금 3년 후 출연
14. 내보험찾아줌(숨은 보험금) — `cont.insure.or.kr` · 청구권 3년(이전 계약 2년)
15. 미수령 주식·배당금 — `ta.ksd.or.kr` · 소액(주식 500만·대금 100만 원 이하) 모바일 신청
16. 금융소비자포털 파인(숨은 금융자산) — `fine.fss.or.kr`

### 통신·공공요금 (6)
17. 통신 미환급금 — `smartchoice.or.kr/smc/service/refundKait.do`
18. 통신요금 감면(취약계층) — `bokjiro.go.kr` (ARS 1523)
19. 전기요금 복지할인 — `cyber.kepco.co.kr` (한전 복지할인 통합)
20. 에너지바우처 — `energyv.or.kr` · 2026년 신청 6.15~12.31
21. 문화누리카드 잔액 — `mnuri.kr` · 2026년 사용 12.31 마감, 15만 원(청소년·준고령 16만 원)
22. 주택용 에너지캐시백 — `en-ter.co.kr` · 3% 이상 절감 시 30~100원/kWh (2026.11.23부터 일부 서비스 점검 안내)

### 자동차·교통·주거 (3)
23. 자동차세 연납 환급 — `wetax.go.kr` / 서울 `etax.seoul.go.kr` · 5년
24. K-패스(모두의카드) 교통비 환급 — `korea-pass.kr` · 월 15회 이상, 20~53%
25. 전세보증금반환보증 보증료 지원 — `khug.or.kr/jeonse/...` · 최대 40만 원

### 법원·공탁·기타 (5)
26. 숨은 공탁금 찾기 — `ekt.scourt.go.kr` · 10년
27. 송달료 잔액 환급 — `ecfs.scourt.go.kr` · 10년 국고귀속
28. 유실물 찾기 — `minwon24.police.go.kr` (LOST112 통합) · 공고 6개월
29. 과태료·범칙금 과오납 환급 — `efine.go.kr` · 5년
30. 정부24 혜택알리미(보조금24) — `plus.gov.kr`

## URL 검증 (2026-12-30)
- curl(브라우저 UA, 리다이렉트 추적)로 HTTP 200 확인: hometax, nts, wetax(빠른조회), nhis, nps(반환일시금), work24, payinfo, cont.insure.or.kr, ta.ksd.or.kr, smartchoice(미환급 조회), bokjiro, cyber.kepco 복지할인, energyv, mnuri, khug(안세전세 보증료), ekt.scourt, ecfs.scourt, minwon24, openservice, plus.gov.kr, gov.kr
- curl 연결 거부 → 원격 브라우저(Chrome)로 실제 접속 확인: `cardpoint.or.kr`(→ /main), `kinfa.or.kr`(서비스 점검 배너), `korea-pass.kr`(모두의카드), `en-ter.co.kr`(→ /main.do), `efine.go.kr`(→ /main/main.do), `etax.seoul.go.kr`, `fine.fss.or.kr`, `comwel.or.kr`(→ landing.jsp)

## 검증
```
LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 refund-radar/tools/verify.py
LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 refund-radar/tools/verify.py https://kiyoung762-design.github.io/refund-radar/
```
로컬 121개 체크 통과. 라이브 실행 시 스크린샷 3장을 `/workspace/downloads/`에 저장합니다.
