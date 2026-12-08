# ArXiv Research Desk — 마스터플랜 · 비전 · 인수인계 기준서

> **마지막 갱신:** `2026-12-08` · **웹 주소:** https://arxiv-ai-blog.vercel.app · **iOS 앱:** `ArXiv Desk` (`App ID: 6843999290`)  
> 이 문서는 제품의 **비전·고정 원칙·현재 기준선·단계별 로드맵·인수인계 시작 프로토콜**을 정의하는 최상위 기준점입니다. 새로운 개발자나 AI 에이전트는 작업을 시작하기 전 반드시 이 문서를 먼저 읽습니다.

---

## 1. 제품 비전 & 고정 원칙

### 장기 비전 ("무한동력 한국어 AI 리서치 데스크")
매일 수백 편씩 쏟아지는 arXiv AI 연구를 **한국어 독자가 맥락까지 빠르게 이해하고, 주간 흐름을 읽고, 웹과 iPhone/iPad 어디서나 오프라인으로 소장할 수 있는 신뢰 가능한 오픈 리서치 아카이브**로 성장시킨다.

- **본체는 웹(정적 아카이브), 앱은 초고속 네이티브 클라이언트:** 별도 유료 백엔드 서버 없이 `GitHub Actions → Git main → Vercel Static CDN` 단일 파이프라인으로 웹과 iOS/iPadOS 앱을 동시에 구동한다.
- **자가운영(Low-Touch, Self-Healing):** 예산 상한, 지수 백오프 재시도, `402` 크레딧 소진 조기 중단, GitHub Issue + Telegram 자동 알림으로 사람이 매일 열어보지 않아도 안전하게 굴러간다.

### 절대 타협하지 않는 6대 원칙
1. **아카이브 보존:** 한 번 공개된 글은 삭제하지 않는다. 아카이브는 누적 자산이며 항상 최신순으로 노출된다.
2. **결정론 우선 · AI 호출 최소화:** 새 Gemini API 호출은 *논문 발행*과 *주 1회 주간 브리핑*에만 쓴다. 주제 분류, 품질 감사, 인사이트 통계, 편집 후보 선정은 API 호출 0회의 결정론적 알고리즘으로 재현 가능해야 한다.
3. **실패 보존:** 생성 실패 논문은 버리지 않고 `retry` 또는 `review` 상태로 원장에 보관한다.
4. **정직한 지표:** 추정·가짜 수치를 사실처럼 보여주지 않는다(GA4/GSC API 실패 시 마지막 정상 집계만 표시하거나 경고).
5. **프라이버시 & 비밀값 격리:** API 키·서비스 계정 JSON·PAT·개인 식별 정보는 저장소, Markdown, 공개 JSON, Vercel 환경에 절대 넣지 않는다. iOS 앱은 외부 추적 SDK 0개를 유지한다.
6. **예산·품질·경험 균형:** 발행량을 늘리기 위해 품질 기준이나 월 예산 가드를 무너뜨리지 않는다.

---

## 2. 2026-12-08 현재 기준선 (Live Baseline)

| 영역 | 현재 상태 | 비고 / 핵심 식별자 |
| --- | --- | --- |
| **공개 아카이브** | **1,767편** 라이브 (로컬 커밋 기준 1,763편, 평균 품질 **89.8점**) | 13개 연구 축, 24편 단위 페이지네이션 |
| **자동 발행 주기** | **6시간마다 4편** (`0 */6 * * *`, 최대 16편/일) | `.github/workflows/update-papers.yml` |
| **주간 에디토리얼** | **매주 월요일 00:00 UTC** (`2026-W50` 발행 완료) | `.github/workflows/weekly-briefing.yml` (월 ~`\$0.02`) |
| **GA4/GSC 피드백** | **매일 01:00 UTC** 자동 수집 (`status: ok` 양쪽 확인) | `.github/workflows/reporting-metrics.yml` |
| **생성 모델 & 비용** | `gemini-3.1-flash-lite` · 누적 추정 `\$6.02` (`11.3M` 토큰) | `₩16,000` 충전 시 6시간 주기 기준 **약 6개월 운용** |
| **장애 알림** | `402` 조기 중단 + GitHub Issue 자동 개설/종료 + Telegram | `@arxivdeskbot` (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) |
| **웹 분석 & SEO** | GA4 `G-V4G2FBSDMG` (속성 `546691773`) · GSC · Vercel Analytics | `/sitemap-index.xml`, 정적 `/papers/{id}/` 자동 갱신 |
| **네이티브 iOS/iPadOS** | **`ArXiv Desk` v1.0.0 (Build 4)** TestFlight 운영 + App Store 출시 세팅 완료 | `com.hundeok.arxivdesk` · App ID `6843999290` · Team `S4P788X68K` |
| **수익화 (AdSense)** | 신뢰 페이지 4종·주간 브리핑·모바일 UX 완료 → 재신청 시기 관찰 중 | 콘텐츠 독창성 보강 및 2~4주 색인/트래픽 추이 확인 후 신청 |

---

## 3. 단계별 로드맵 (Step 1 ~ Step 6)

| 단계 | 목표 | 상태 | 핵심 결과물 / 다음 액션 |
| --- | --- | --- | --- |
| **Step 1 — 신뢰·품질 기반** | 편집 기준과 투명성 확립 | ✅ **완료** (`2026-08-16`) | 결정론적 품질 감사 v1, `editorial-candidates.json`, 신뢰/정책 페이지 4종(`/about/`, `/ai-policy/`, `/privacy/`, `/contact/`) |
| **Step 2 — 하이브리드 인사이트 & 주간 브리핑** | 재방문 이유 창출 | ✅ **완료** (`2026-12-07`) | `insights.json`(0 API 호출), `weekly-briefings.json`(주 1회 AI), 프런트 인사이트 섹션 & 24편 페이지네이션 |
| **Step 3 — 독창성·SEO 편집 루프** | 검색 유입 & 깊은 에디토리얼 축적 | 🔄 **진행 가능 (다음 우선순위)** | `editorial-candidates.json` 상위 논문 중 주제별 3~5편에 운영자 심화 코멘트 추가, 주제 허브·관련 논문 내부 링크 강화, GSC 노출/CTR 2~4주 트래킹 |
| **Step 4 — GA4/GSC 성과 피드백 자동화** | 실제 독자·검색 신호의 안전한 반영 | ✅ **완료** (`2026-12-07`) | GCP 서비스 계정 + `fetch_reporting.py` + `reporting-metrics.yml`, 비공개 원천(`backend/state/reporting-metrics.json`) + 공개 상한 `+12점` 가중치 |
| **Step 5 — 네이티브 iOS/iPadOS 앱 출시** | 모바일 일상 소비 + 오너 원격 제어 | ✅ **출시 직전** (`2026-12-08`) | SwiftUI `ArXiv Desk` Build 4, 120Hz 최적화, 5탭 Face ID 오너 컨트롤룸, TestFlight 배포, App Store 스크린샷 10장·메타데이터·개인정보·가격 완료 (전화번호 입력 후 심사 제출) |
| **Step 6 — 수익화 & 차세대 확장 비전** | 지속 가능한 자생 모델 & 생태계 확장 | 🧭 **비전 / 백로그** | ① AdSense 재신청(2~4주 GSC/GA4 추이 확인 후) ② 커스텀 도메인 연결(선택) ③ iOS 홈 화면 위젯("오늘의 논문 1편") & 주간 브리핑 로컬 알림 ④ iPad SplitView 2단 리더 ⑤ 필요 시 영문/글로벌 미러 확장 |

---

## 4. 문서 지도 (Documentation Map)

| 문서 | 언제 읽는가 |
| --- | --- |
| [README.md](../README.md) | 프로젝트 전체 개요, 로컬 실행 명령, 외부 서비스 ID 인덱스 |
| [docs/MASTER_PLAN.md](MASTER_PLAN.md) *(현재 문서)* | 비전, 고정 원칙, 현재 기준선, 로드맵, 인수인계 프로토콜 |
| [docs/ARCHITECTURE.md](ARCHITECTURE.md) | 풀스택 시스템 흐름도, 9대 JSON 데이터 계약, 보안/시크릿 경계 |
| [docs/HISTORY_AND_CHANGELOG.md](HISTORY_AND_CHANGELOG.md) | `2026-07-20`부터 `2026-12-08`까지 전 시대 연혁 & 장애 교훈(Post-mortem) |
| [docs/IOS_APP_GUIDE.md](IOS_APP_GUIDE.md) | SwiftUI 앱 파일 구조, 120Hz 성능 수칙, 오너 Face ID 모드, Xcode/App Store 배포 절차 |
| [docs/OPERATIONS_RUNBOOK.md](OPERATIONS_RUNBOOK.md) | 주간 점검, 장애 대응 매트릭스(`402` 등), 수동 워크플로우 실행, 체크리스트 |

---

## 5. 인수인계 시작 프로토콜 (Handoff Checklist)

누구(개발자 또는 AI 에이전트)든 이 저장소에서 새 작업을 시작할 때 **반드시 아래 5단계를 순서대로 수행**합니다.

1. **작업 트리 분리 확인:** `git status --short` 실행.
   - ⚠️ **주의:** 루트 및 `backend/`에 운영자의 기존 미추적 테스트 스크립트(`test*.py`, `backend/test_api*.py`, `backend/fast_run.py` 등 약 13개)가 존재합니다. **절대 삭제하거나 `git add -A`로 커밋하지 마세요.**
2. **현재 건강 상태 확인:**
   - `frontend/public/content/pipeline-status.json`에서 `last_run.health`, `published_count`, `retry_count`, `usage_total` 확인.
   - `backend/state/reporting-metrics.json`에서 `ga4.status`와 `search_console.status`가 `ok`인지 확인.
   - GitHub Issues에 열린 `[Pipeline Alert]` 이슈가 있는지 확인.
3. **변경 전 검증선 실행:**
   - 백엔드: `python3 -m unittest backend/test_pipeline.py`
   - 프런트엔드: `npm --prefix frontend run build`
   - iOS 수정 시: `docs/IOS_APP_GUIDE.md`의 120Hz 6대 수칙 숙지 + 시뮬레이터 `xcodebuild` 검증.
4. **데이터 계약 동기화:** JSON 스키마나 워크플로우, iOS 빌드 번호를 변경하면 **같은 커밋 안에서** `docs/ARCHITECTURE.md`, `docs/MASTER_PLAN.md`, `docs/HISTORY_AND_CHANGELOG.md`를 함께 갱신한다.
5. **배포 후 실검증:** `main` push 후 Vercel Ready 상태와 `https://arxiv-ai-blog.vercel.app/` 실페이지를 확인한다.
