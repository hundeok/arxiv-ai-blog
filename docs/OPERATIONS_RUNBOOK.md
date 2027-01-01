# ArXiv Research Desk — 운영 런북 (Operations Runbook)

> **최종 갱신** 2027-01-01
> 평소에는 GitHub Actions + Telegram(`@arxivdeskbot`) + GitHub Issue 자동 알림이 24시간 감시합니다. 이 문서는 정기 점검, 장애 복구, 수동 워크플로우 실행, 안전한 코드 변경 및 AdSense·App Store 체크리스트를 정리합니다.

---

## 교대와 검증 (2027-01-01)

시작·종료 시 [공동 기록](HANDOFF.md)을 확인하고 갱신한다. 생성된 JSON은 직접 수정하지 않는다. 아래 명령은 저장소 루트에서 실행한다.

```bash
git status --short --branch
python3 -B -m unittest backend/test_pipeline.py
npm --prefix frontend run build
android/gradlew -p android :app:assembleDebug
```

웹은 배포 커밋과 운영 JSON·대표 글을 대조한다. 앱은 플랫폼별로 빌드 성공과 스토어 배포를 구분한다. 발행 문제는 Actions 성공 여부와 함께 generated, skipped, failed, 가장 오래된 next_retry_at을 확인한다. 롤백할 때 자동 발행 커밋을 덮어쓰지 않는다. 현재 원장을 보존하고 변경 로직만 복구한 뒤 파생 데이터를 재생성해 ID 누락을 확인한다.

## 1. 일상 운영: 주 1회 5분 점검

1. **알림 채널 확인:** Telegram `@arxivdeskbot` 또는 GitHub Issues에 열린 `[Pipeline Alert]` 이슈가 없는지 확인.
2. **실시간 현황 확인:** 웹(`https://arxiv-ai-blog.vercel.app/`) 또는 iOS `ArXiv Desk` 4번째 탭(**아카이브 현황**)에서 아래 수치 확인:
   - `ENGINE ONLINE` (6h 주기), 최근 실행 성공 여부, 실패 `0편`
   - `retry_count` / `review_count` 폭증 여부
   - 누적 추정 비용(`usage_total.estimated_usd`) 및 AI Studio 잔액 추이
   - `READER & SEARCH PULSE (28D)` GA4/GSC 정상 갱신 여부
3. **주간 브리핑 확인 (매주 월요일 오전 9시 KST 이후):** 인사이트 탭에 이번 주 `YYYY-Wxx` 주간 브리핑이 발행됐는지 확인.
4. **Search Console (월 1~2회):** 색인 생성·제외 사유·`/sitemap-index.xml` 오류 여부 확인.

---

## 2. 장애 분류 및 즉시 복구 매트릭스

| 증상 / 알림 | 원인 진단 위치 | 복구 조치 |
| --- | --- | --- |
| **`HTTP 402` / 크레딧 소진 알림** (GitHub Issue + Telegram) | `pipeline-status.json` `alert_reason`, Google AI Studio Billing | [Google AI Studio](https://ai.studio/projects)에서 선불 크레딧 충전(예: `₩16,000` ≈ 6개월). 다음 6시간 주기에 자동 복구되며 GitHub Issue가 **자동 종료**됨. 급하면 `update-papers.yml` 수동 실행(또는 iOS 오너 컨트롤룸 원탭). |
| **새 글 0건 (`degraded`)** | GitHub Actions `Daily ArXiv Paper Update` 로그 | 원인(`429`, 일일 예산 초과 `DAILY_BUDGET_USD=0.50`, 네트워크 오류 등)만 수정. **`backend/state/pipeline-state.json` 큐는 절대 초기화하지 않음.** |
| **arXiv `429` 또는 Gemini 일시 타임아웃** | `next_retry_at`, 시도 횟수 | 지수 백오프가 다음 주기에 자동 재시도함. 수동 연속 재실행 금지. |
| **GA4 / GSC 수집 실패** | `Daily Analytics & Search Reporting` Actions 로그, `backend/state/reporting-metrics.json` | GCP 서비스 계정(`arxiv-reporting-bot@...`) 권한 유지 여부 및 `GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON` / `GA4_PROPERTY_ID` Secret 확인. (수집 실패가 논문 발행을 막지는 않음) |
| **비용 급증 징후** | `usage_total`, `update-papers.yml` 환경변수 | `BATCH_SIZE`(기본 `4`) 또는 `DAILY_BUDGET_USD`(기본 `0.50`)를 낮추고 `GEMINI_MODEL`(`gemini-3.1-flash-lite`) 유지 여부 확인. |
| **특정 논문 404** | `metadata.json` `filename`과 `frontend/public/content/post_*.md` 대조 | `update-papers.yml`을 `operation: rebuild_only`로 수동 실행해 메타·SEO HTML 재빌드. |
| **Sitemap 오류** | `https://arxiv-ai-blog.vercel.app/sitemap-index.xml` 응답 확인 | XML 및 `Content-Type` 확인 후 Search Console에 `/sitemap-index.xml`만 재제출. |
| **iOS 앱에서 최신 논문이 안 보임** | 웹에 반영됐는지 먼저 확인 → 앱 상단 당겨서 새로고침(Pull-to-Refresh) | 본체는 Vercel CDN이므로 웹에 보이면 앱도 즉시 동기화됨. |

---

## 3. 수동 워크플로우 실행 치트시트 (`workflow_dispatch`)

GitHub Actions UI 또는 iOS `ArXiv Desk` **오너 컨트롤룸(아카이브 탭 하단 버전 5탭 → Face ID)**에서 원격 실행할 수 있습니다.

| 워크플로우 | 입력 옵션 | 용도 |
| --- | --- | --- |
| `update-papers.yml` | `operation: publish`, `batch_size: 1~20` | 즉시 논문 발행 (기본 스케줄은 6시간마다 4편) |
| `update-papers.yml` | `operation: rebuild_only` | **API 호출 0회.** `metadata.json`, `insights.json`, `quality-report.json`, 정적 SEO HTML, Sitemap만 즉시 재빌드 |
| `update-papers.yml` | `operation: translate_titles` | 미번역/불완전 제목만 보정 |
| `update-papers.yml` | `operation: audit_cards` | 카드 부제/문구 감사 |
| `weekly-briefing.yml` | `force: true \| false` | 이번 주 주간 AI 연구 브리핑 수동 생성/재생성 |
| `reporting-metrics.yml` | *(옵션 없음)* | GA4 + Search Console 28일 집계 즉시 수집 및 `insights.json` 갱신 |

> ⚠️ 세 워크플로우 모두 `concurrency: { group: arxiv-paper-update, cancel-in-progress: false }`로 묶여 있어 동시에 실행해도 서로 `main` push 충돌 없이 순차 대기 후 실행됩니다.

---

## 4. 안전한 코드 변경 & 테스트 절차

1. `git status --short` 실행 — 기존 미추적 테스트 파일(`test*.py` 등 13개)을 건드리지 않도록 주의.
2. 백엔드 단위 테스트:
   ```bash
   python3 -m unittest backend/test_pipeline.py
   ```
3. 프런트엔드 프로덕션 빌드 검증:
   ```bash
   npm --prefix frontend run build
   ```
4. iOS 앱 변경 시 `docs/IOS_APP_GUIDE.md`의 120Hz 수칙 검토 및 시뮬레이터 빌드 확인.
5. `git diff --check` 및 비밀값 누출 여부 확인 후 관련 파일만 선택적으로 스테이징·커밋 (`git add -A` 지양).
6. `origin/main` push 후 Vercel 배포 `Ready` 및 라이브 사이트 정상 동작 확인.

---

## 5. 외부 심사 체크리스트

### 5.1 Google AdSense 재신청 체크리스트
- [x] 소개(`/about/`), AI·저작권 고지(`/ai-policy/`), 개인정보처리방침(`/privacy/`), 공개 문의(`/contact/`) 페이지 정비
- [x] 원문 arXiv 저자·PDF 출처 및 정정/삭제 요청 경로 명시
- [x] 13개 주제별 탐색, 24편 페이지네이션, 주간 에디토리얼 브리핑, 인사이트 허브 완비
- [x] 모바일에서 광고 없이도 완결된 읽기·탐색 경험 확보
- [ ] `editorial-candidates.json` 핵심 후보 중 운영자가 직접 보강한 독창 심화 해설 누적
- [ ] GA4/GSC 기준 2~4주 이상 안정적인 색인 및 자연 유입 데이터 확인 후 신청

### 5.2 Apple App Store 심사 체크리스트 (`ArXiv Desk v1.0`)
- [x] Build 4 (`1.0.0`) 아카이브 · TestFlight 검증 · App Store 버전 1.0 연결 및 앱 아이콘 노출 확인
- [x] iPhone 6.9" 5장 + iPad 13" 5장 스튜디오 스크린샷 업로드 완료
- [x] 한국어 소개·부제·키워드·URL·저작권·카테고리(참고/교육)·연령등급(`4+`) 저장 완료
- [x] 앱 개인정보 보호(`데이터 수집 안 함`) 게시 완료
- [x] 가격(무료 `₩0` / `\$0.00`) 및 175개국 배포 설정 완료
- [x] 오너 컨트롤룸 5탭 은닉 + Face ID 잠금 + 4대 정책 링크 노출 + 로그인 불필요 확인
- [ ] App Store Connect 버전 1.0 → 앱 심사 정보 → **전화번호(`+82...`)** 입력 후 저장 및 `심사에 추가` 클릭
