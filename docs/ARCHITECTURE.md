# ArXiv Research Desk — 풀스택 아키텍처 · 데이터 계약 · 보안 경계

> **최종 갱신:** `2027-01-01`

### 발행 모듈 경계 · E1

- pipeline.py는 큐·API·저장 순서를 담당하고 기존 호출 진입점을 유지한다. desk_settings.py는 사이트 설정과 시계를 공유한다.
- paper_quality.py: 분류·형식·부제·기관·역할 해설 추출. research_ranking.py: 후보 선택·유사도·트렌드·연구실. static_pages.py: 정적 HTML과 측정 태그. 세 모듈은 발행 엔진·모델 SDK를 가져오지 않는다.
- archive_integrity.py: 원장·기존 공개 ID 및 파일명 대조, 관련 글 검증, 공개 산출물 검사. 누락된 발행 글을 필터로 제거하지 않는다. 실제 Google 색인이 아닌 사이트맵 포함 여부를 검사한다.

### 생성 비용 경계

모든 pipeline 생성은 metered_generate → cost_guard.invoke를 통한다. SDK 내부 재시도는 1회 시도로 제한하며, 명시적 재시도는 각각 예약한다. 기존 usage_total은 응답 통계 호환용이고 별도 cost-ledger.json이 월·일 한도와 미확인분을 관리한다. 공개 저장소이므로 장부에는 요청 본문·키·오류 원문을 넣지 않는다. 동시성은 Actions 공통 그룹에 의존하며 여러 로컬 프로세스 동시 유료 실행은 지원하지 않는다. [운영 기준](OPERATIONS_RUNBOOK.md) 참조.

### 2027-01-01 추가 계약

- editorial_audit.py는 내부 quality-report의 shadow 진단용이다. 공개 quality-v1은 90점 만점 형식 지표다. 기준 표본은 QUALITY_BASELINE.md에 고정한다.
- GA4 전체 집계와 상위 경로는 별도 요청이다. 과거 스냅샷은 재해석하지 않는다. 7일·30일 인사이트는 UTC 날짜 기준이며 표본이 적어도 과거 글로 채우지 않는다.
- 일일 비용은 응답 사용량 기반 추정치다. 응답 누락, 저장 전 중단 및 마지막 요청으로 인한 초과 가능성이 있다. 과금 상한으로 사용하지 않는다.
- guides의 정적 문서는 홈과 사이트맵 양쪽에서 연결한다. 원문 불명 3편은 URL을 유지하되 정적 HTML에서 noindex 처리한다.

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
  ├─ weekly-briefing.yml    (월 00:23 UTC) → 주간 브리핑
  ├─ paper-showdown.yml     (화·금 01:17 UTC) → 논문 대조 분석
  ├─ deep-dossier.yml       (매월 1·15일 02:13 UTC) → 심층 특집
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
| **GitHub Actions** | `.github/workflows/` | 5개 예약 작업(논문·통계·특집·비교·주간) 및 `workflow_dispatch`, 자동 커밋, Issue/Telegram 알림 | 로그에 Secret 출력, 동시 실행으로 `main` push 충돌 유발 |
| **Vercel** | `vercel.json` (Root: `frontend`) | `npm run build` 정적 배포 및 CDN 서빙 | 백엔드 비밀값·Gemini 키 보관 |

---

## 3. 핵심 데이터 계약

### 3.1 비공개 운영 상태 (`backend/state/` — Vercel 미배포)

| 파일 | 용도 & 스키마 핵심 |
| --- | --- |
| `backend/state/pipeline-state.json` | 전체 논문 큐 원장(`papers.{id}`: `pending \| retry \| review \| published`, 시도 횟수, `next_retry_at`, 원문 메타, 카드 문구) + 누적 토큰/비용 원장(`usage_total`). **절대 삭제/초기화 금지.** |
| `backend/state/quality-report.json` | `algorithm_version: "quality-v1"`. 전수 논문 품질 감사 결과(`0~100점`, `ready \| needs_review`, 항목별 `checks`). |
| `backend/state/reporting-metrics.json` | `updated_at`, `window_days`, `ga4` 및 `gsc`에 각각 `status`, `collected_at`, `papers`(논문 ID별 집계). `top_papers` 필드는 없다. |

### 3.2 공개 정적 산출물 (`frontend/public/content/` — 웹 & iOS 공용 API)

| 파일 | 갱신 주체 | API 호출 | 스키마 핵심 |
| --- | --- | --- | --- |
| `post_{id}.md` | `pipeline.py` | 본문·제목 재시도·패널 등 가변 | 제목, 원문 정보, 필수 섹션, 선택적 패널 데이터. 파일 경로는 metadata의 filename을 사용한다. |
| `metadata.json` | `rebuild_metadata()` | 0회 | 전수 목록 배열: `id`, `filename`, `original_title`, `korean_title`, `korean_subtitle`, `published`, `authors`, `tags`, `topic`, `reading_minutes`, `quality: {score, status}` |
| `pipeline-status.json` | `pipeline.py` | 0회 | `last_run`, `last_publication_run`, `published_count`, `retry_count`, `review_count`, `next_scheduled_at`, `schedule_hours` (`6`), `usage_total`, `pricing` |
| `insights.json` | `pipeline.py` / `fetch_reporting.py` | 0회 | `algorithm_version`, `generated_at`, `overview`, `topic_distribution`, `monthly_velocity`, `hot_keywords`, `editorial_picks`, `performance`(28일 GA4/GSC 요약 — 개인정보·쿼리 원문 제외), `queue_health` |
| `weekly-briefings.json` | `weekly-briefing.yml` | 주 1회 | `briefings[]`: `week_id` (`2026-W50`), 기간, 제목, 요약, 3대 트렌드(`trends[]` + 검증된 `paper_id`), 에디터 필독 3선(`must_reads[]`), 실무 시사점 |
| `editorial-candidates.json` | 발행 파이프라인 | 0회 | 수동 심화 후보 최대 24개 |
| `research-lab.json` | 발행 파이프라인 | 0회 | best_papers.overall 및 by_topic |
| `paper-showdowns.json` | paper-showdown.yml | 생성 시 | showdowns 배열 |
| `deep-dossiers.json` | deep-dossier.yml | 생성 시 | dossiers 배열 |

트렌드 티커는 외부 Hugging Face 데이터를 사용한다.

## 4. 품질과 추천 계약

- quality-v1은 한국어 제목 15, 부제 10, 출처 표기 10, 필수 문구 30, 분량 25로 최대 90점이다. 필수 문구는 문자열 존재를 검사한다. ready는 형식 기준이며 사실 확인 여부를 뜻하지 않는다.
- 편집 후보는 ready 항목에 최신순 가점(최대 18)과 조회·클릭·노출의 로그 가점(최대 12)을 더해 100으로 제한한다. 주제별 최대 3개다. 입력 집계가 없으면 가점은 0이다.
- 연구실 Top 20은 별도 산식이다. 코드·기관·그림·최근성에 조회×0.6 + 클릭×3을 최대 8점까지 더하고 주제별 최대 4편을 뽑는다. 오류 상태인 제공자의 가점은 제외한다.
- 검증 진입점은 backend/pipeline.py의 assess_content_quality, select_editorial_candidates, build_best_papers_curation이다.

---

## 5. 정적 SEO 산출물

`rebuild_metadata()`는 매 발행 성공 시 아래 SEO 자산을 자동 동기화합니다.
- `/papers/{id}/index.html`에는 독자와 크롤러가 함께 읽는 정적 본문, OpenGraph, GA4 태그가 있다.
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
