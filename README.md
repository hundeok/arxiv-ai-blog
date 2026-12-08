# ArXiv Research Desk (`ArXiv Desk`)

> **오늘의 AI 논문을 맥락까지 읽습니다.**  
> 최신 arXiv AI·ML·LLM 연구 논문을 6시간마다 자동 수집·구조화해 한국어 해설로 발행하는 **자가운영 리서치 아카이브**입니다.  
> **단일 정적 백본(`GitHub Actions → Git main → Vercel CDN`)** 위에서 **웹(Vite + React)**과 **네이티브 iOS/iPadOS 앱(SwiftUI `ArXiv Desk`)**이 100% 실시간 동기화로 구동됩니다.

- **라이브 웹:** https://arxiv-ai-blog.vercel.app
- **네이티브 iOS/iPadOS 앱:** `ArXiv Desk` (`com.hundeok.arxivdesk` · App ID `6843999290` · iOS 17.0+)
- **공개 정책 페이지:** [소개](https://arxiv-ai-blog.vercel.app/about/) · [AI/저작권 정책](https://arxiv-ai-blog.vercel.app/ai-policy/) · [개인정보처리방침](https://arxiv-ai-blog.vercel.app/privacy/) · [문의](https://arxiv-ai-blog.vercel.app/contact/)

---

## 마스터 문서 지도 (인수인계 필수 읽기)

누가 언제 합류해도 즉시 맥락을 파악하고 이어서 개발·운영할 수 있도록 모든 설계·연혁·런북을 `docs/`에 정리해 두었습니다.

| 문서 | 내용 |
| --- | --- |
| [마스터플랜 · 비전 · 인수인계 기준서](docs/MASTER_PLAN.md) | 제품 비전, 6대 고정 원칙, 현재 기준선, Step 1~6 로드맵, 인수인계 5단계 시작 프로토콜 |
| [풀스택 아키텍처 · 데이터 계약](docs/ARCHITECTURE.md) | 전체 시스템 흐름도, 9대 JSON 스키마, 품질·성과 가중치 공식, 비밀값/보안 경계 |
| [프로젝트 연혁 · 변경 로그 · 교훈 기록](docs/HISTORY_AND_CHANGELOG.md) | `2026-07-20` ~ `2026-12-08` 6개 시대(Era) 전 연혁과 7대 핵심 장애 Post-mortem |
| [네이티브 iOS/iPadOS 앱 개발·배포 가이드](docs/IOS_APP_GUIDE.md) | SwiftUI 파일 구조, 120Hz 성능 6대 수칙, 5탭 Face ID 오너 컨트롤룸, TestFlight/App Store 배포 절차 |
| [운영 런북 (Operations Runbook)](docs/OPERATIONS_RUNBOOK.md) | 주간 5분 점검, 장애 복구 매트릭스(`402` 등), 수동 워크플로우 실행, AdSense/App Store 체크리스트 |

---

## 3대 구성 요소 한눈에 보기

1. **자동 발행 & 인사이트 백엔드 (`backend/`, `.github/workflows/`)**
   - `update-papers.yml`: 6시간마다(`0 */6 * * *`) 최신 논문 4편 발행 + 정적 SEO/Sitemap 재빌드 + `402` 조기 중단 + GitHub Issue / Telegram(`@arxivdeskbot`) 자동 알림.
   - `weekly-briefing.yml`: 매주 월요일 00:00 UTC 주간 AI 에디토리얼 브리핑 자동 생성.
   - `reporting-metrics.yml`: 매일 01:00 UTC GA4(`546691773`) + Search Console 읽기 전용 집계 수집 및 `insights.json` 갱신.
2. **웹 리서치 데스크 (`frontend/`)**
   - Vite + React 정적 사이트 (Vercel 자동 배포, Root Directory: `frontend`).
   - 13개 연구 축 필터, 24편 페이지네이션, 에디토리얼 데스크/아카이브 듀얼 뷰, 주간 브리핑·인사이트 대시보드, 수식 렌더링, Giscus 댓글, GA4(`G-V4G2FBSDMG`) + Vercel Analytics.
3. **네이티브 iOS/iPadOS 앱 (`ios/ArXivDesk.xcodeproj`)**
   - 순수 SwiftUI(외부 SDK 0개, 데이터 수집 안 함), 120Hz OLED 다크/웜 페이퍼 라이트, 6단계 구조화 리더, Swift Charts, 오프라인 북마크 서재, 하단 버전 5탭 + Face ID 숨김 오너 컨트롤룸.

---

## 로컬 개발 & 검증

### 1) 웹 프런트엔드
```bash
cd frontend
npm ci
npm run dev        # 로컬 개발 서버
npm run build      # 프로덕션 번들 검증
```

### 2) 파이프라인 백엔드
절대 코드에 API 키를 넣지 마세요. `.env.example`을 `.env`로 복사해 `GEMINI_API_KEY`를 설정한 뒤 실행합니다.
```bash
python3 -m pip install -r backend/requirements.txt
python3 -m unittest backend/test_pipeline.py
cd backend && python3 process_content.py --rebuild-only
```

### 3) 네이티브 iOS/iPadOS 앱
```bash
xcodebuild -project ios/ArXivDesk.xcodeproj \
  -scheme ArXivDesk \
  -sdk iphonesimulator \
  -destination 'platform=iOS Simulator,name=iPhone 16 Pro Max' \
  CODE_SIGNING_ALLOWED=NO build
```

---

## 외부 서비스 & 관찰성 인덱스

- **GA4:** 측정 ID `G-V4G2FBSDMG` · 속성 ID `546691773` (이벤트: `page_view`, `paper_open`, `paper_view`)
- **Search Console:** `https://arxiv-ai-blog.vercel.app/` (`/sitemap-index.xml` 제출)
- **Telegram 알림 봇:** `@arxivdeskbot`
- **App Store Connect:** App ID `6843999290` · Bundle ID `com.hundeok.arxivdesk` · Team `S4P788X68K`
