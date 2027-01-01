# ArXiv Research Desk 프로젝트 연혁 · 변경 로그 · 교훈 기록

> 최초 커밋 2026-07-20 · 최신 기록 2027-01-01 · 아래 초기 연혁은 당시 상태를 보존한다.

## 2027-01-01 · 해설 품질 및 측정 개선

검색·효율화 비교 해설 공개용 페이지, 2,000편 출처·구조 진단, 형식 점수 명칭 통일, GA4 전체 집계 분리, 비용·지연 감시, 발행 전 테스트를 추가했다. 후속 검증은 [공동 작업 기록](HANDOFF.md)에 남긴다.
> 이 문서는 프로젝트 탄생부터 웹 자동화, 4개월 무인 운용, 안정화·인사이트·GA4/GSC 피드백 루프, Apple App Store 정식 출시, Google Play 비공개 테스트 제출, 그리고 **v1.1 플래그십 업그레이드(AI 논문 VS 비교전 · 3분 모닝 브리핑 · 직군별 관점 렌즈 · TF-IDF 계보 · HDC Company 플랫폼 허브)**까지의 전체 여정을 기록합니다.

---

## 최근 변경

- 2026-12-21~29 · 58e87687, cce771d8, f7909029, c8af7a8f. 앱 메뉴바 형태 복구, macOS 추가, Figure·Top 20·호수 전환 반영. 소스 버전 Apple 1.2.0(9), Android 1.2.0(4).
- 2026-12-31 · 8d1e6afd. 모닝 브리핑 제거, 주간 브리핑 유지. 스토어 제출과 출시의 구분은 [결정 기록](PROJECT_MEMORY.md) 참조.
- 2027-01-01 · 2b7414a3. 태그 전수 재분류, 연구실 성과 가점 복구, 재시도와 최신 논문 배정 변경, Android 토큰 보호. 실제 배포 범위와 잔여 검증은 [공동 기록](HANDOFF.md)에 남겼다.

## 1. 초기 타임라인

| Era | 기간 | 핵심 테마 | 대표 결과물 |
| --- | --- | --- | --- |
| **Era 1** | `2026-07-20 ~ 07-21` | **탄생 & 자동화 MVP** | Vite+React + Python + Gemini + GitHub Actions 자동 파이프라인 최초 가동 |
| **Era 2** | `2026-07-22 ~ 07-27` | **내구성 큐 · SEO · 관찰성** | 영속 원장(`pipeline-state.json`), 정적 SEO/Sitemap, GA4, Giscus+AI 패널 토론, HF 트렌딩 티커 |
| **Era 3** | `2026-08-07 ~ 08-16` | **리서치 데스크 리디자인 & 품질 게이트** | 13개 연구 축 분류, 데스크/아카이브 듀얼 뷰, 결정론적 품질 감사 v1, 신뢰/정책 페이지 4종 |
| **Era 4** | `2026-08-17 ~ 12-06` | **4개월 무인 자동 운용 실증** | 사람 개입 없이 1,763+편 누적 발행, 누적 추정 비용 약 `\$6.01` ("무한동력" 검증) |
| **Era 5** | `2026-12-07` | **대규모 안정화 · 인사이트 · GA4/GSC · 알림** | 6시간 주기 전환, `402` 조기중단+Issue/Telegram 알림, 부제 백필(품질 79.9→89.8), 주간 브리핑, GA4+GSC 일일 수집기 |
| **Era 6** | `2026-12-07 ~ 12-14` | **네이티브 iOS/iPadOS 앱 & App Store 정식 출시** | SwiftUI `ArXiv Desk` Build 1→4, 실기기 데모+영문 소명 통과, **Apple App Store 정식 LIVE (`id6843999290`)** |
| **Era 7** | `2026-12-15 ~ 12-19` | **Android 네이티브 앱 · AdSense SEO · v1.1 플래그십 업그레이드** | Jetpack Compose Android 앱(`targetSdk 36`, Play Console 검토 제출), AdSense 정적 에디토리얼 HTML 전면 개편, **v1.1 AI 논문 VS 비교전 · 3분 모닝 브리핑 · 직군별 렌즈 · TF-IDF 계보 · HDC Company 플랫폼 허브** 전 플랫폼(Web·iOS·Android) 동기화 |

---

## 2. 시대별 상세 개발 연혁

### Era 1 — 탄생 & 첫 자동화 파이프라인 (`2026-07-20 ~ 2026-07-21`)
- **`043bf67` · `f92f585` (`07-20`)**: `ArXiv AI Blog` 초기 아키텍처 커밋. arXiv 최신 AI 논문을 수집해 PDF 텍스트를 추출하고 Gemini로 한국어 해설 Markdown을 생성한 뒤 GitHub Actions로 자동 커밋, Vercel이 정적 빌드·배포하는 무서버(Serverless/Git-backed) 구조 확립.
- **`85b4d49` (`07-20`)**: API 비용 절감을 위해 초기 Twitter(Tweepy) 자동 게시 연동 제거.
- **`40de22a` · `0865862` (`07-20 ~ 07-21`)**: 논문 삭제 없이 누적 보관(최신순 정렬)하도록 변경하고, 순위 변동에 흔들리지 않는 영구 파일명 규칙(`post_{arxiv_id}.md`) 도입.
- **`d3b111e` · `98e59cc` · `fc9dad0` (`07-21`)**: Python executor 교착(deadlock) 버그 해결, 긴 PDF 타임아웃 180초 확장, 저지연 Gemini 모델 전환 및 컴팩트 폴백 도입.
- **`cae7a9a` · `bf16aef` (`07-21`)**: API 키 하드코딩 원천 차단, `.env` 및 GitHub Actions Secrets 표준 확립.

### Era 2 — 영속 큐 · SEO · 관찰성 · 커뮤니티 (`2026-07-22 ~ 2026-07-27`)
- **`d07e3bb` · `bfc7b16` (`07-22`)**: 단순 스크립트를 **영속 상태 머신(`pending → retry → review → published`)** 기반 `backend/pipeline.py`로 리팩터링. 실패 논문을 버리지 않고 지수 백오프로 재시도하며, 일일 예산 가드(`DAILY_BUDGET_USD`) 도입.
- **`ad5ccb8` · `c106b29` · `b3b5dee` (`07-22`)**: Google 검색 색인을 위해 논문별 정적 HTML(`/papers/{id}/index.html`), `sitemap.xml`, `sitemap-index.xml`, `robots.txt` 자동 생성.
- **`dee0e3d` · `2091a9d` · `8112dbb` (`07-22 ~ 07-23`)**: GA4(`G-V4G2FBSDMG`) 커스텀 이벤트(`page_view`, `paper_open`, `paper_view`) 및 Vercel Web Analytics 연동.
- **`318695a` · `829e2f5` (`07-23`)**: PDF 전체가 아닌 방법론/실험 섹션 중심의 스마트 발췌(Smart Section Extraction)와 원문 메타데이터 블록 자동 주입 도입.
- **`c483af6` · `0f15799` (`07-23`)**: 해설 본문에 **AI 패널 토론** 섹션 도입 + 공식 `@giscus/react` 기반 독자 댓글 연동.
- **`79f8475` · `e69cfd1` · `d79aecb` (`07-24`)**: Hugging Face Daily Papers API 기반 **Zero-token 글로벌 트렌딩 논문 티커** 구현.
- **`bc3cd9f` · `b0e5eb8` (`07-24`)**: `ddgs` 패키지 기반 Zero-token 관련 읽을거리 탐색 추가.
- **`9ec51e4` · `8e98fbb` (`07-27`)**: arXiv HTTP `429` 방어용 커스텀 `User-Agent`와 전역 크래시 핸들러/타임아웃 보강.

### Era 3 — Research Desk 리디자인 & 품질 기반 (`2026-08-07 ~ 2026-08-16`)
- **`149fd88` (`08-12`)**: 가짜 방문자 시뮬레이터를 과감히 제거 — *"추정/가짜 수치를 사실처럼 보여주지 않는다"*는 핵심 신뢰 원칙 확립.
- **`3c177c4` · `34ee9b6` (`08-16`)**: 전체 아카이브를 **13개 AI 연구 축(Topic Taxonomy)**으로 자동 분류.
- **`16cc079` · `432e2a6` · `5e23925` (`08-16`)**: 단순 블로그에서 **ArXiv Research Desk**(에디토리얼 데스크 + 카드 아카이브 듀얼 뷰 + 영속 라이트/다크 테마)로 전면 리디자인.
- **`dd9a3bb` · `1ca9385` (`08-16`)**: API 호출 0회의 **결정론적 품질 감사 v1(`quality-report.json`)**, 편집 후보(`editorial-candidates.json`), 신뢰/정책 페이지 4종(`/about/`, `/ai-policy/`, `/privacy/`, `/contact/`) 및 초기 `docs/` 마스터플랜·아키텍처·런북 작성.

### Era 4 — 4개월 무인 자동 운용 실증 (`2026-08-17 ~ 2026-12-06`)
- 약 4개월 동안 단 한 번의 수동 코드 개입 없이 GitHub Actions 스케줄러가 수백 회 연속 실행되며 **누적 1,763편**의 한국어 AI 논문 해설 아카이브를 자동 축적.
- 누적 Gemini API 사용량: **3,461회 호출 · 1,129만 토큰 · 추정 `\$6.01`** (실제 AI Studio 선불 크레딧 `₩16,000`으로 약 3개월 이상 운용).
- 12월 초 선불 크레딧 소진으로 `HTTP 402`가 발생하면서 Era 5의 운영 안전망 고도화 계기가 됨.

### Era 5 — 안정화 · 인사이트 엔진 · 주간 브리핑 · GA4/GSC 피드백 (`2026-12-07`)
- **크레딧 충전 & 주기 최적화 (`8390556`)**: AI Studio `₩16,000` 충전 후 발행 주기를 3시간 → **6시간(`0 */6 * * *`, 배치 4편, 최대 16편/일)**으로 절반 조정해 동일 예산으로 **약 6개월 지속 운용** 구조 확립.
- **장애 자동 감지 & 2중 알림 (`b438d66`)**:
  - `HTTP 402`(결제/크레딧 소진) 감지 시 불필요한 재시도 루프를 즉시 중단(Early Abort).
  - 장애 시 GitHub Issue(`[Pipeline Alert] 자동 발행 장애 확인 필요`) 자동 생성, 정상 복구 시 자동 종료.
  - Telegram 봇(`@arxivdeskbot`, Secrets `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID`) 실시간 발행·장애 알림 연동.
- **무료 품질 대폭 향상 (`b438d66`)**: 기존 1,763편 전체의 `3줄 핵심 요약` 첫 문장에서 한국어 부제를 결정론적으로 백필(API 호출 0회)하여 **평균 품질 점수 `79.9점 → 89.8점`** 달성.
- **Vercel 배포 경량화 (`b438d66`)**: 내부 운영 원장(`pipeline-state.json`, `quality-report.json`)을 `frontend/public/`에서 `backend/state/`로 격리해 **매 배포당 8.56 MB 절감**.
- **하이브리드 인사이트 & 주간 AI 브리핑 (`b438d66`, `8201da6`)**:
  - `insights.json` (API 호출 0회): 주제 모멘텀, 월별 발행 추이, 급상승 키워드, 에디토리얼 후보, 큐 건강도.
  - `weekly-briefing.yml` (매주 월요일 00:00 UTC · 1회 호출 ~`\$0.005`): 주간 AI 연구 브리핑(`2026-W50` 첫 발행 완료).
  - 프런트엔드 24편 페이지네이션, `SystemStatus` 복구, Giscus 다크/라이트 테마 동기화, `InsightsSection.jsx` 신설.
- **GA4 & Search Console 일일 자동 수집 (`623d7ae`, `ea187e7`)**:
  - Google Cloud 서비스 계정(`arxiv-reporting-bot@gen-lang-client-0210931874.iam.gserviceaccount.com`) 생성 및 GA4 속성(`546691773` Viewer) + GSC(`https://arxiv-ai-blog.vercel.app/` Full user) 권한 부여.
  - `backend/fetch_reporting.py` + `reporting-metrics.yml` 매일 01:00 UTC(10:00 KST) 자동 수집, 양쪽 API `status: ok` 실전 검증 완료. 성과 가중치는 상한 `+12점`으로 제한해 편집 균형 유지.

### Era 6 — 네이티브 SwiftUI iOS/iPadOS 앱 `ArXiv Desk` & App Store 출시 준비 (`2026-12-07 ~ 2026-12-08`)
- **Build 1 (`9b53f1d`)**: 순수 SwiftUI(외부 의존성 0개, iOS 17.0+, iPhone+iPad Universal) `ArXiv Desk` 앱 구축. 홈페이지의 모든 정적 JSON/Markdown을 100% 그대로 소비하며 4탭(데스크 · 인사이트 · 오프라인 서재 · 아카이브 현황)과 오프라인 북마크 캐시, Swift Charts 시각화 구현.
- **Build 2 (`0bd16a8`)**: 토스/X 스타일 스프링 물리 모션, 홈페이지 시그니처 노란 `A` 씰 헤더, 반투명 플로팅 글래스 필 독 도입.
- **Build 3 (`62b59d9`)**: Build 2 실기기 테스트에서 발견된 스크롤 떨림·지멋대로 움직임 원인을 전수 분석해 6대 SwiftUI 성능 원칙으로 완전 해결 (120Hz 무지터 달성).
- **Build 4 (`bc2c00e`)**:
  - 커스텀 백버튼으로 사라졌던 iOS 네이티브 좌측 스와이프-뒤로 제스처 복구(`UINavigationController` interactive pop delegate).
  - 하단 플로팅 독 현재 탭 재탭 시 최상단 부드러운 스크롤(`scrollToTop`).
  - Markdown 리더에 H3 소제목, 번호 목록, 인라인 LaTeX 수식(`$...$`) 정제 렌더링 보강.
  - App Store 심사 대응용 4대 공개 정책 링크 노출 + **오너 컨트롤룸을 하단 버전 라벨 5회 연속 탭 뒤로 은닉** + 백그라운드 복귀 시 Face ID 자동 재잠금.
  - App Store Connect 아이콘 미노출 해결(불투명 1024×1024 RGB 앱 아이콘 적용 + Build 4 버전 연결).
- **App Store 출시 패키지 완성 (`2026-12-08`)**:
  - iPhone 16 Pro Max(`1320×2868` RGB) 5장 + iPad Pro 13"(`2064×2752` RGB) 5장 에디토리얼 스튜디오 스크린샷 제작 및 업로드 완료.
  - 한국어 소개·부제·키워드·URL·저작권·카테고리(참고/교육)·연령등급(`4+`)·개인정보(데이터 미수집 게시)·가격(무료, 전 세계 175개국) 저장 완료.
- **App Store 정식 출시 완료 (`2026-12-14`)**: Apple Guideline 2.1 추가 정보 요청에 실기기 녹화 데모(`16MB` 압축) 및 1~7번 영문 소명서 회신 완료 → **App Store 전 세계 175개국 정식 출시 (`https://apps.apple.com/app/id6843999290`)**.

### Era 7 — Android 네이티브 앱 · AdSense SEO · v1.1 플래그십 업그레이드 (`2026-12-15 ~ 2026-12-19`)
- **AdSense 최대 SEO 개편 (`343a321`)**: 전 논문 정적 HTML을 시맨틱 에디토리얼 마크업 + AI 패널 + 관련 논문 + AdSense 태그로 전환하고 `/briefing/index.html` 및 신뢰 페이지 4종 보강 후 검토 요청 완료.
- **네이티브 Android 앱 구축 (`09d70531`, `871b2f2d`)**: Kotlin + Jetpack Compose (`com.hundeok.arxivdesk`, `targetSdk 36`, R8 축소 `3.8MB` AAB) 구현 및 에뮬레이터 검증 완료, Google Play Console 비공개 테스트(`versionCode 2`, 178개국, 테스터 31명) 심사 제출 완료. (병행해 HDC Company 조직 계정용 D-U-N-S 신규 신청 `#35108504` 접수)
- **v1.1 플래그십 업그레이드 (`2026-12-19`)**:
  - **API 호출 0회 전수 보강 (`1,847편`)**: `🐙 GitHub 코드` 251편, `🏛 연구 기관` 76편, `🎯 직군별 렌즈(엔지니어/PM)` 1,847편, 순수 Python `TF-IDF 관련 논문 계보(related_ids)` 1,847편 자동 생성.
  - **⚔️ AI 논문 VS 비교전 (`paper-showdown.yml`)**: TF-IDF 유사도 게이트로 최적 라이벌 논문 2편을 자동 페어링해 매주 화/금 자동 발행 (1호 비교전 `GameStation vs Coding4Games`, 비용 `$0.00205` 실전 검증).
  - **웹 UX & HDC Company 생태계 허브**: `☀️ 오늘의 3분 모닝 브리핑` 스와이프 덱 + 로컬 연속 출석, `/abs/{id}` alphaXiv 단축 경로, Web Speech API `🎧 음성으로 듣기`, **HDC Company Platform Hub**(`App Store LIVE` / `Google Play CLOSED BETA`) 및 자동 연도 갱신 저작권 푸터 적용.
  - **iOS & Android 네이티브 v1.1 100% 동기화**: 양쪽 앱 모두 논문 대조 분석, 3분 모닝 브리핑, 직군별 관점 렌즈, 코드/기관 배지, 네이티브 한국어 TTS(`AVSpeechSynthesizer` / `TextToSpeech`), TF-IDF 연결 연구, 동적 연도 HDC Company 푸터 반영 및 빌드 검증 통과.
  - **4-in-1 `리서치 랩 (Research Lab)` 스튜디오 신설**: 웹 상단 메뉴 + iOS/Android 하단 플로팅 독 5번째 중앙 탭(`랩`)에 **① 오픈소스 코드 랩(251편+, 0토큰) · ② 기술 계보/연구소 트래커(8축/11기관, 0토큰) · ③ 살아있는 AI 개념 도감(36개 핵심 개념, 0토큰) · ④ 에디토리얼 특집 리포트(Deep Dossier, 격주 자동 발행)** 4대 스튜디오를 통합 구축하고 1호 특집호 라이브 발행 완료.

---

## 3. 핵심 장애 교훈 & 재발 방지 기록 (Post-Mortem Log)

새로 합류한 개발자나 에이전트가 같은 함정을 다시 밟지 않도록, 실제 겪었던 결정적 버그와 영구 해법을 기록합니다.

| # | 영역 | 증상 | 근본 원인 | 영구 해법 |
| --- | --- | --- | --- | --- |
| 1 | **Python 파이프라인** | 크레딧 소진(`402`) 시 20분 넘게 매 논문 재시도 후 침묵 실패 | 결제/권한 오류를 일시적 네트워크 오류와 동일 처리 | `402` 등 치명적 결제/인증 오류 감지 즉시 배치 중단 + GitHub Issue 자동 개설/종료 + Telegram 알림 |
| 2 | **Vercel 배포** | 정적 배포 번들이 점점 비대해짐 (+8.56 MB) | 내부 운영 원장(`pipeline-state.json`, `quality-report.json`)이 `frontend/public/` 아래 존재 | 내부 상태 파일 전체를 `backend/state/`로 격리 (`frontend/public/content/`엔 공개 읽기용 최소 JSON만 유지) |
| 3 | **SwiftUI (Build 2→3)** | 스크롤 중 카드·화면이 지멋대로 떨리거나 탭이 씹힘 | ① `LivePulseDot`의 `withAnimation(.repeatForever)`가 상위 `ScrollView` 트랜잭션에 누수 ② 전역 `withAnimation`으로 `LazyVStack` 1,760개 카드 전체 보간 ③ `ScrollView` 내 `NavigationLink`에 커스텀 `ButtonStyle` + 중첩 `Button` ④ 프레임당 `PreferenceKey` 스크롤 추적 루프 ⑤ 매 렌더마다 1,763편 재필터링 | ① 반복 애니메이션은 `.animation(..., value:)`로 국소 격리 ② `LazyVStack` 데이터 변경엔 전역 `withAnimation` 금지 ③ `NavigationLink` 내부 중첩 버튼 제거 & 표준 탭 제스처 사용 ④ per-frame `PreferenceKey` 제거 ⑤ `DeskStore`에서 필터 결과 캐싱 |
| 4 | **SwiftUI 네비게이션** | 커스텀 `< 목록` 버튼 적용 후 iOS 좌측 스와이프-뒤로 먹통 | `.navigationBarBackButtonHidden(true)` 사용 시 UIKit `interactivePopGestureRecognizer`가 비활성화됨 | `PaperDetailView`에 UIKit 브리지로 `interactivePopGestureRecognizer?.isEnabled = true` 및 delegate 복구 |
| 5 | **AppIcon 생성 (macOS)** | Swift 스크립트로 불투명 PNG 생성 시 크래시 | `NSBitmapImageRep(samplesPerPixel: 3, hasAlpha: false)`는 `NSGraphicsContext` 생성 불가 | Python Pillow(`PIL`)로 2×(`2048×2048`) 렌더링 후 `LANCZOS` 다운샘플링 → `.convert("RGB")` 저장 |
| 6 | **App Store Connect 아이콘** | TestFlight엔 아이콘이 뜨는데 App Store Connect 앱 목록은 빈 아이콘 | 앱 목록 아이콘은 iOS 버전(예: `1.0`)에 빌드가 **연결(Attach) 및 저장**되기 전까지 비어 있음 | TestFlight 빌드 처리 완료 후 버전 `1.0` 페이지에서 빌드 선택 및 `저장` 실행 |
| 7 | **시뮬레이터 스크린샷** | 첫 촬영 화면 좌상단에 `◀ Trade Sniper` 브레드크럼 노출 | 직전에 다른 앱을 띄웠던 시뮬레이터 상태에서 앱 실행 시 iOS가 이전 앱 복귀 링크 표시 | 상태바 오버라이드 후 앱을 한 번 더 재실행하거나 2번째 실행 화면을 캡처, 촬영 후 반드시 육안 검수 |
