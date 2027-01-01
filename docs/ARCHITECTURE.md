# ArXiv Research Desk — 풀스택 아키텍처 · 데이터 계약 · 보안 경계

> **최종 갱신:** `2027-01-01`

### 2027-01-01 운영 변경

- 기본 4편 중 기한이 지난 재시도 1편을 우선 배정하고 최근 7일 기준일 이후의 신규 후보 2편을 우선 검토한다. 나머지는 점수순이며 유사 제목은 보류한다. 총 배치와 예산은 유지한다.
- 주제는 제목 8점, 초록·부제 4점, 본문 최대 3점으로 상위 3개를 선정한다. 링크·인용 블록·AI 댓글을 본문 신호에서 제외한다. 이 날짜 전후의 주제 통계에는 분류 변경 효과가 포함된다.
- 연구실 추천은 ga4.papers 및 gsc.papers의 ID별 조회와 클릭을 최대 8점까지 반영한다. 수집 오류인 공급자는 제외한다.
- Android 관리자 PAT는 AndroidKeyStore의 AES-GCM 키로 보호한다. 기존 값은 첫 읽기에 이전하며 해당 설정 파일은 백업·기기 이전 대상에서 제외한다. 기기 교체 시 다시 입력한다.
> 웹, 자동화 백엔드, 성과 수집 파이프라인, 네이티브 iOS/iPadOS 앱을 아우르는 시스템 구조와 모든 JSON 스키마·비밀값 경계를 정의합니다.

---

## 1. 시스템 전체 흐름도

```text
[외부 데이터 원천]
  ├─ arXiv API (최신 cs.AI / cs.CL / cs.LG / cs.CV 논문 발견 + PDF 발췌)
  ├─ Hugging Face Daily Papers API (Zero-token 글로벌 트렌딩)
  ├─ Google Gemini API (gemini-3.1-flash-lite — 논문 해설 & 주간 브리핑)
  └─ GA4 Data API + Google Search Console API (읽기 전용 28일 성과 집계)
              │
              ▼
[GitHub Actions — 3개 스케줄 워크플로우 (concurrency: arxiv-paper-update)]
  ├─ update-papers.yml      (매 6시간: 0 */6 * * *)     → 발행 + SEO + 메타 + 이슈/텔레그램 알림
  ├─ weekly-briefing.yml    (매주 월 00:00 UTC)         → 주간 에디토리얼 브리핑 1회 호출
  └─ reporting-metrics.yml  (매일 01:00 UTC / 10:00 KST)→ GA4/GSC 집계 → insights.json 재빌드
              │ (git-auto-commit-action → origin/main)
              ▼
[Git Repository (Single Source of Truth)]
  ├─ backend/state/                 (비공개 운영 원장 · Vercel 배포 제외)
  └─ frontend/public/content/       (공개 정적 JSON + Markdown + 정적 SEO HTML)
              │ (자동 빌드 & 글로벌 CDN 배포)
              ▼
[Vercel Static Hosting: https://arxiv-ai-blog.vercel.app]
  ├──► [Web SPA (Vite + React)]     데스크 · 아카이브 · 인사이트 · 주간 브리핑 · Giscus 댓글 · 정책 4종
  └──► [Native iOS/iPadOS App]      ArXiv Desk (SwiftUI, 외부 SDK 0개, 오프라인 북마크 캐시)
                                       └─ (숨김 5탭 + Face ID) → GitHub API workflow_dispatch 원격 제어
```

---

## 2. 계층별 책임 & 절대 금지 사항

| 계층 | 위치 | 핵심 책임 | 절대 금지 사항 |
| --- | --- | --- | --- |
| **발행 엔진** | `backend/pipeline.py`, `process_content.py`, `fetch_papers.py` | arXiv 발견, 영속 큐 관리, PDF 스마트 발췌, Gemini 해설 생성, 품질/SEO 산출물 재빌드 | API 키 하드코딩, 발행 완료 논문 삭제, `402` 시 무한 재시도 |
| **성과 수집기** | `backend/fetch_reporting.py` | GA4/GSC 읽기 전용 28일 집계 → `backend/state/reporting-metrics.json` 저장 → `insights.json` 재계산 | 검색 쿼리 원문·개인 식별 정보를 공개 JSON에 노출, API 장애로 발행 차단 |
| **비공개 원장** | `backend/state/` | `pipeline-state.json`, `quality-report.json`, `reporting-metrics.json` 보관 | `frontend/public/`로 이동(Vercel 번들 비대화), 수동 초기화/삭제 |
| **공개 정적 데이터** | `frontend/public/content/`, `frontend/public/papers/` | 웹과 iOS 앱이 공동 소비하는 JSON, Markdown, 정적 SEO HTML, Sitemap | API 키·서비스 계정·개인정보·내부 원장 포함 |
| **웹 프런트엔드** | `frontend/src/` | Research Desk, Archive Mode, InsightsSection, MarkdownViewer, Giscus, GA4/Vercel Analytics | 가짜/추정 방문자 수치 표시, Gemini 키 보유 |
| **네이티브 iOS 앱** | `ios/ArXivDesk/` | 초고속 SwiftUI 리더, Swift Charts 인사이트, 기기 오프라인 캐시, 5탭 Face ID 오너 컨트롤룸 | 외부 추적 SDK 추가, Keychain 외 위치에 PAT 저장, 120Hz 수칙 위반 |
| **GitHub Actions** | `.github/workflows/` | 3개 크론 및 `workflow_dispatch` 오케스트레이션, 자동 커밋, Issue/Telegram 알림 | 로그에 Secret 출력, 동시 실행으로 `main` push 충돌 유발 |
| **Vercel** | `vercel.json` (Root: `frontend`) | `npm run build` 정적 배포 및 CDN 서빙 | 백엔드 비밀값·Gemini 키 보관 |

---

## 3. 핵심 데이터 계약 (9대 파일)

### 3.1 비공개 운영 상태 (`backend/state/` — Vercel 미배포)

| 파일 | 용도 & 스키마 핵심 |
| --- | --- |
| `backend/state/pipeline-state.json` | 전체 논문 큐 원장(`papers.{id}`: `pending \| retry \| review \| published`, 시도 횟수, `next_retry_at`, 원문 메타, 카드 문구) + 누적 토큰/비용 원장(`usage_total`). **절대 삭제/초기화 금지.** |
| `backend/state/quality-report.json` | `algorithm_version: "quality-v1"`. 전수 논문 품질 감사 결과(`0~100점`, `ready \| needs_review`, 항목별 `checks`). |
| `backend/state/reporting-metrics.json` | GA4 + GSC 일일 수집 원천 스냅샷(`generated_at`, `ga4: {status, overview, top_pages}`, `search_console: {status, overview, top_pages, top_queries}`). |

### 3.2 공개 정적 산출물 (`frontend/public/content/` — 웹 & iOS 공용 API)

| 파일 | 갱신 주체 | API 호출 | 스키마 핵심 |
| --- | --- | --- | --- |
| `post_{id}.md` | `pipeline.py` | 생성 시 1회 | H1 한국어 제목 + 원문 정보 블록 + 6대 필수 H2(`3줄 핵심 요약`, `쉽게 풀어쓴 1분 핵심`, `배경 및 문제점`, `핵심 기술 및 아키텍처`, `실험 결과 분석`, `AI 패널 토론` 등) |
| `metadata.json` | `rebuild_metadata()` | 0회 | 전수 목록 배열: `id`, `filename`, `original_title`, `korean_title`, `korean_subtitle`, `published`, `authors`, `tags`, `topic`, `reading_minutes`, `quality: {score, status}` |
| `pipeline-status.json` | `pipeline.py` | 0회 | `last_run`, `last_publication_run`, `published_count`, `retry_count`, `review_count`, `next_scheduled_at`, `schedule_hours` (`6`), `usage_total`, `pricing` |
| `insights.json` | `pipeline.py` / `fetch_reporting.py` | 0회 | `algorithm_version`, `generated_at`, `overview`, `topic_distribution`, `monthly_velocity`, `hot_keywords`, `editorial_picks`, `performance`(28일 GA4/GSC 요약 — 개인정보·쿼리 원문 제외), `queue_health` |
| `weekly-briefings.json` | `weekly-briefing.yml` | 주 1회 | `briefings[]`: `week_id` (`2026-W50`), 기간, 제목, 요약, 3대 트렌드(`trends[]` + 검증된 `paper_id`), 에디터 필독 3선(`must_reads[]`), 실무 시사점 |
| `editorial-candidates.json` | `pipeline.py` / `fetch_reporting.py` | 0회 | 최대 24편. 내부 점수(최신성+다양성+실용성+품질) + 상한 있는 성과 신호(`+0~12점`) 기반 수동 심화 해설 후보 |
| `trending.json` | `pipeline.py` | 0회 | Hugging Face Daily Papers 실시간 인기 논문 목록 (티커 표시용) |

---

## 4. 품질 감사 v1 & 성과 가중치 공식

- **품질 검사 (`quality-v1`)**: H1 한국어 제목, 6개 필수 H2 섹션, 최소 본문 길이, 한국어 카드 부제목(`korean_subtitle`), 원문 정보 블록을 결정론적으로 채점(0~100점). `ready`는 독자용 최소 구조 충족을 뜻하며 학술적 진위 보증이 아니다.
- **성과 반영 공식**:
  ```text
  internal_score    = freshness + diversity + practical_signals + quality
  performance_bonus = bounded(GA4 engagement + GSC clicks/impressions, cap = +12.0)
  editorial_score   = internal_score + performance_bonus
  ```
  - 성과 신호는 상한(`+12점`)으로 제한해 우연히 바이럴된 글 하나가 신규 연구 주제를 독점하지 못하게 한다.
  - GA4/GSC API 장애가 나도 `performance_bonus = 0`으로 안전 폴백하며 발행을 막지 않는다.

---

## 5. 정적 SEO 산출물

`rebuild_metadata()`는 매 발행 성공 시 아래 SEO 자산을 자동 동기화합니다.
- `/papers/{id}/index.html`: 검색 엔진 크롤러용 정적 HTML + OpenGraph + GA4 태그 + 일반 방문자 SPA 리다이렉트.
- `/sitemap.xml` 및 `/sitemap-index.xml`: Search Console에는 **`/sitemap-index.xml`만 제출**.
- `/robots.txt` 및 `/ads.txt`.

---

## 6. 비밀값 · 외부 식별자 레지스트리 (Secrets Boundary)

> 실제 키 값과 토큰은 절대 문서·Git에 기록하지 않습니다.

| 이름 | 보관 위치 | 용도 & 권한 범위 |
| --- | --- | --- |
| `GEMINI_API_KEY` | GitHub Actions Secret (로컬은 `.env`) | 논문 해설 생성 및 주간 브리핑 전용 |
| `GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON` | GitHub Actions Secret | GCP 서비스 계정(`arxiv-reporting-bot@gen-lang-client-0210931874.iam.gserviceaccount.com`) 키 — GA4 Viewer + GSC Full user |
| `GA4_PROPERTY_ID` | GitHub Actions Secret | GA4 Data API 대상 숫자 ID (`546691773`) |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | GitHub Actions Secret | `@arxivdeskbot` 발행·장애 실시간 알림 |
| `GITHUB_TOKEN` | GitHub Actions 내장 토큰 | 자동 커밋(`contents: write`) 및 장애 이슈 개설/종료(`issues: write`) |
| Owner Fine-Grained PAT | 오너 iPhone/iPad `Keychain` 전용 | iOS 오너 컨트롤룸에서 `workflow_dispatch` 원격 실행 (`Actions: Read & Write` 최소 권한) |

### 공개 식별자 (비비밀)
- **Production URL:** `https://arxiv-ai-blog.vercel.app/`
- **GA4 Measurement ID:** `G-V4G2FBSDMG` · **GA4 Property ID:** `546691773`
- **iOS Bundle ID:** `com.hundeok.arxivdesk` · **App Store Connect App ID:** `6843999290` · **Apple Team ID:** `S4P788X68K`
- **Telegram Alert Bot:** `@arxivdeskbot`
