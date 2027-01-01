# ArXiv Research Desk — 운영 런북 (Operations Runbook)

> **최종 갱신** 2027-01-01
> 상태 확인은 예약 실행에 의존한다. 실행 자체가 멈추면 외부 감시가 필요하다. 아래 비용 정책은 해당 커밋이 main에 반영된 후 적용된다.

---

## 교대와 검증 (2027-01-01)

시작·종료 시 [공동 기록](HANDOFF.md)을 확인하고 갱신한다. 생성된 JSON은 직접 수정하지 않는다. 아래 명령은 저장소 루트에서 실행한다.

```bash
git status --short --branch
python3 -B -m unittest backend/test_pipeline.py backend/test_cost_guard.py
python3 -B backend/cost_guard.py
python3 -B backend/archive_integrity.py
npm --prefix frontend run build
android/gradlew -p android :app:assembleDebug
```

웹은 배포 커밋과 운영 JSON·대표 글을 대조한다. 앱은 플랫폼별로 빌드 성공과 스토어 배포를 구분한다. 발행 문제는 Actions 성공 여부와 함께 generated, skipped, failed, 가장 오래된 next_retry_at을 확인한다. 롤백할 때 자동 발행 커밋을 덮어쓰지 않는다. 현재 원장을 보존하고 변경 로직만 복구한 뒤 파생 데이터를 재생성해 ID 누락을 확인한다.

### 웹 릴리스 검사 · Phase 7

frontend에서 개발 의존성을 포함해 npm ci 후 npm run build를 실행한다. Vercel 루트는 frontend이며 buildCommand도 같은 명령이다. vite build 단독 호출은 검사를 건너뛴다. 첫 검사는 React 트리를 유지하며 빈 상태 → 부분 데이터 → 전체 데이터 → 초기화 → 재표시를 검사한다. 마지막 검사는 생성된 dist의 버전·정렬·검색·기존 앱 원본·복구를 확인한다. 실패 시 main을 강제로 되돌리지 않는다.

복구 훈련: 별도 임시 디렉터리에 현재 frontend의 검사 파일과 의존성·공개 데이터 및 InsightsSection을 준비한다. git archive로 ae589cc5의 ResearchLabSection.jsx만 추출해 node --test render.test.mjs가 훅 순서 오류로 실패하는지 확인한다. 같은 경로에 34775c5e의 해당 파일만 복원하고 통과를 확인한다. 이 테스트는 브라우저가 아니므로 실제 배포 후 홈·연구실·검색·상세·뒤로가기도 검수한다.

### 앱 데이터 호환성 · Phase 6

저장소 루트에서 검증한다. Swift 검사는 임시 폴더에 실행 파일을 만든다. Android 테스트는 app 모듈 경로를 기준으로 같은 공개 데이터를 읽는다.

    check_dir=$(mktemp -d)
    swiftc ios/ArXivDesk/Models/ArXivModels.swift ios/ContractChecks/ArchiveCheck.swift -o "$check_dir/check"
    "$check_dir/check" frontend/public/content
    android/gradlew -p android :app:testDebugUnitTest --tests com.hundeok.arxivdesk.ArchiveContractTest :app:assembleDebug

운영 확인 시 metadata, pipeline-status, insights, weekly-briefings, paper-showdowns, research-lab, deep-dossiers JSON이 테스트한 파일과 동일한지 확인한다. 모델 검사만으로 실기기 설치·앱 캐시·화면·스토어 심사를 통과 처리하지 않는다.

실기기: 이전 설치본의 북마크·읽음 상태 확인 → 같은 서명으로 업데이트 → 온라인 목록 동기화 및 글 열기 → 오프라인 재시작 → 저장 글과 미저장 글 구분 → 재접속 후 새 목록 확인. Android 인덱스는 최초 동기화 이전에는 없고 OS의 캐시 회수 시 사라질 수 있다. 기존 설치본 삭제나 사용자 데이터 초기화로 테스트하지 않는다.

### 비용과 통계 대조 · Phase 5

- python3 backend/monitor.py: 마지막 논문 실행 종료가 18시간 초과·누락·미래이거나 degraded, GA4/GSC 수집이 36시간 초과·누락·미래이거나 비정상이면 실패한다. 매일 통계 저장 뒤 검사. 예약 자체가 모두 멈추면 감지하지 못한다. 수집 시각은 원천 데이터 확정일이 아니다.
- last_publication_run.published_by_origin은 성공한 건만 retry 우선 → 원문 날짜 UTC 오늘 포함 7일 fresh / 이전 backfill / 날짜 없음·미래 undated로 구분한다. zero_streak 3 이상은 기존 장애 이슈 경로로 보낸다. 정상 발행 시 초기화한다. 백필을 늘리거나 유료 재실행해 경보를 없애지 않는다.
- Git 충돌로 push 실패 시 자동 재실행 금지. 비용 원장과 기존 실행 요약을 대조하고 누락분을 확인한다. 별도 원장 아티팩트 저장은 사용하지 않는다. 중복 JSON 키나 비정상 금액으로 차단된 장부는 초기화하지 말고 검증된 백업과 대조한다.

- pipeline-status.json의 last_publication_run.usage는 논문 실행분, usage_total은 과거부터의 응답 누계, cost_snapshot은 장부 기준 UTC 날짜의 추정값이다. 누계를 일일액에 더하지 않는다. day_held_usd는 미확인 요청 예약액이고 월 노출액은 이를 포함한다. 차액 null은 대조 불가이며 0이 아니다.
- 성공한 생성 작업 후 상태 파일과 insights.overview.estimated_total_usd(소수 4자리)를 원장과 비교한다. 실패 시 기존처럼 장부만 저장될 수 있으므로 장부가 우선이다. 월초·일자 변경 시 스냅샷 날짜를 먼저 확인한다. 장부 시작일 이전의 지출은 월 합계에서 알 수 없다.
- tracking_from_utc 이후 마감된 UTC 날짜만 같은 생성 프로젝트·모델·키 범위로 대조한다. cost_guard.py --help의 --compare 인수 확인. 요청·오류·토큰 일치가 실제 청구 일치를 뜻하지 않는다. Google 결제 세부 자료는 공개 저장소에 넣지 않는다.
- 통계 updated_at은 시도 시각, 각 서비스 collected_at은 성공 시각이다. 실패 시 원본에는 직전 값이 남으므로 status를 우선 확인한다. GA4 전일까지의 조회와 Search Console 검색 클릭은 서로 다른 지표다.

### 새 해설 수치 검사 · Phase 4

- 대상은 정규 논문 생성이다. 비교글·주간지·기존 글을 자동 변경하지 않는다. 모델 출력 직후와 제목 재번역 후, 원문 정보·관련 링크·댓글 추가 전에 실행한다. PDF에서 추출한 텍스트와 숫자를 비교하며 별도의 모델 호출은 없다.
- 명시적 A% → B% (+C%p)에서 표시 정밀도의 반올림 허용 범위를 넘는 산술 불일치 또는 쉼표로 끝나는 초안은 review로 보류한다. 첫 응답 사용량은 합산한다. 자동 재시도·댓글 생성·발행은 하지 않는다. 원장에는 초안 대신 사유 코드만 남긴다.
- 수치 미발견·절대적 표현·비교 기준 불명은 경고만 기록한다. 수치가 원문에 있어도 같은 실험의 결과인지 보장하지 않는다. 발행 원장 claim_notes와 실행 보고서 claim_reviews, claim_warnings 확인(미발생 시 필드 생략). 상태 review와 last_error=claim_review를 함께 확인해 중복 논문 보류와 구별한다. 자동 재투입 금지. 원문과 버전을 확인하고 재생성이 필요하면 비용을 확인한 뒤 별도 승인한다.
- 재검사: `python3 backend/claim_guard.py`. 과거 글은 원본 PDF 대신 저장 초록을 사용한다. 2,000편 중 초록 없음 7, 보류 0, 출처 확인 457, 절대적 표현 8, 비교 기준 확인 34(중복 가능). 경고의 합계는 오류 건수가 아니다.

### 백업과 복원 · Phase 3

- Mac 사용자 LaunchAgent `com.hundeok.arxivdesk.snapshot`은 로컬 시각 09:00에 고정된 실행기로 공개 main을 얕게 읽는다. 네트워크와 로그인 세션이 필요하며 전원이 꺼져 있으면 그날 백업을 보장할 수 없다. 저장 경로는 사용자 홈 아래 Backups/ArXivDesk. 작업 폴더와 별개지만 같은 물리 디스크다.
- check.log의 checked_at은 마지막 성공 검사, created_at은 실제 사본 생성 시각이다. error.log와 launchctl print에서 실패를 확인한다. 자동 삭제하지 않으며 ZIP 합계 2,000,000,000바이트를 넘길 새 사본은 거부한다. 임시 공간과 로그는 별도다. 첫 크기 기준 82개 분량이므로 월 1회 이상 사용량을 확인한다.
- 커밋별 source.zip과 manifest.json을 함께 보존한다. 추적 파일만 포함하며 Git 이력, 콘솔 설정, 인증정보 저장소, 서명 키, 런타임 및 외부 의존성은 대체하지 않는다. 체크섬은 손상 확인용이며 발행자 인증이 아니다. 다른 장치의 사본은 별도로 마련한다.
- 실행기는 runner/에 설치한 snapshot.py와 archive_integrity.py 두 파일이다. 원격에서 받은 코드를 자동 실행하지 않는다. 새 검사 규칙을 도입하면 실행기도 리뷰 후 함께 교체한다.

    python3 -B backend/snapshot.py backup --remote
    python3 -B /path/to/runner/snapshot.py restore /path/to/COMMIT /path/to/new-folder

복원은 빈 폴더가 아닌 **아직 없는 경로**로 한다. 네트워크 없이 압축 해제·체크섬·원장·정적 경로 검사가 가능하다. 복원한 코드를 검토한 뒤 의존성이 있는 격리 환경에서 backend/pipeline.py --rebuild-only, backend/archive_integrity.py 순으로 검증한다. 원격을 이전 커밋으로 덮어쓰지 말고 누락분을 대조한다.

### 아카이브 보존 검사 실패 시

발행 작업은 원장 로드 시 기존 글의 누락·중복·ID 변경을 검사하고 재생성 후 공개 페이지·사이트맵을 대조한다. 검사 실패 시 콘텐츠를 커밋하지 않는다. 해당 실행의 비용 장부는 별도 보존 경로를 사용한다. 원장이나 Markdown이 손상되면 정상 커밋의 동일 ID·파일명을 대조하고 해당 파일만 복구한 뒤 위 검사를 다시 실행한다. 누락된 원장을 새로 만드는 bootstrap은 초기 이관용이다. 장애 복구를 위해 임의로 실행하지 않는다.

## Gemini 비용 통제 및 대조

- UTC 날짜 기준. 일 USD 0.12, 월 1.80 경고, 월 3.00 제한. 일 48회 또는 미확인 3회 이후 추가 요청을 보류한다. 설정은 DAILY_BUDGET_USD, MONTHLY_WARNING_USD, MONTHLY_BUDGET_USD. 모델·가격 변경은 별도 검토한다. 환율·세금·프로젝트 공유 사용량·실제 청구는 포함하지 않는다.
- cost-ledger.json은 요청 직전 예상액을 예약하고 사용량이 확인된 응답을 정산한다. held는 청구 확정액이 아니다. 401/402/403 등은 해당 UTC 날짜 추가 호출을 보류한다. 429는 결제 거절로 간주하지 않는다. 예약 시각과 실제 청구일이 다를 수 있다.
- 발행·특집·비교·주간 실행의 Summary에서 작업별 시도와 확인 수, 미확인·차단을 본다. 일반 발행은 후보 보존 및 경고, 별도 편집 작업은 차단 시 비정상 종료 후 비용 파일만 커밋 시도. 강제 종료, 러너 손실, push 충돌은 장부 누락 위험이 있다. 재실행 전에 공급자 기록을 확인하고 이전 커밋으로 재실행하지 않는다.
- 수동 카드 교정은 ID 정렬 순서로 20편까지 처리하고 card_audit_cursor를 저장한다. 끝나면 다음 수동 실행에서 새 순회를 시작한다. 제목 번역은 미통과 글 20편까지다. --force도 예산을 우회하지 않는다.
- 생성 워크플로 4개에서 실행 후 `cost_guard.py --summary --notify`로 기존 Telegram 채널에 경고한다. 월 경고·월 제한은 각각 월 1회, 미확인·생성 제한은 각각 UTC 일 1회로 묶는다. 정상 시 비용 메시지는 없다. 성공한 발송만 장부에 표시한다. 장부 push 실패 시 중복 가능. 전송 실패는 Actions 경고를 확인하고 다음 실행에서 조건이 유효하면 재시도한다. 기존 발행 알림과 별개다.
- 월 중 도입 시 첫날의 이전 사용량은 당시 원장 스냅샷으로 이월했다. 배포 대기 중 원장이 바뀌면 최초 적용 전 누락 기간을 재대조한다. 장부를 초기화하거나 누락분을 0원으로 확정하지 않는다.

### 수동 대조 (모델 호출 없음)

AI Studio에서 동일 프로젝트·키·모델과 종료된 UTC 일자를 확인한다. 태평양 시간 차트와 UTC를 그대로 비교하지 않는다. 전체 요청, 오류, 입력, 출력(추론 포함) 순으로 다음 명령에 숫자를 넣는다.

    python3 -B backend/cost_guard.py --compare START END REQUESTS ERRORS INPUT OUTPUT

START와 END는 YYYY-MM-DD, 양 끝 포함. 차이·미확인·기록 없는 날은 종료 코드 1, 범위 오류는 2. 0은 입력한 집계와 수치 일치이며 청구 또는 키 소유 확인이 아니다. 도입 첫날은 이전 시도 수 미확정으로 제외 권장. 공급자 측 수집은 자동화하지 않았다.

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
| **새 글 0건** | GitHub Actions `Daily ArXiv Paper Update` 로그 | 장애와 예산 보류를 구분한다. 큐는 초기화하지 않는다. |
| **arXiv `429` 또는 Gemini 일시 타임아웃** | `next_retry_at`, 시도 횟수 | 지수 백오프가 다음 주기에 자동 재시도함. 수동 연속 재실행 금지. |
| **GA4 / GSC 수집 실패** | `Daily Analytics & Search Reporting` Actions 로그, `backend/state/reporting-metrics.json` | GCP 서비스 계정(`arxiv-reporting-bot@...`) 권한 유지 여부 및 `GOOGLE_REPORTING_SERVICE_ACCOUNT_JSON` / `GA4_PROPERTY_ID` Secret 확인. (수집 실패가 논문 발행을 막지는 않음) |
| **비용 급증 징후** | cost-ledger.json, Actions Summary | 작업별 증가와 미확인 건수를 확인하고 실제 공급자 사용량과 대조한다. |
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

### Mac 독립 감시

- 사용자 LaunchAgent com.hundeok.arxivdesk.watchdog: 로그인 시 및 1800초마다 실행. Mac 종료·잠자기·로그아웃 중 실시간 보장 없음. GitHub 공개 main 조회 및 보호 여부, 운영 JSON의 발행 18시간·보고 36시간, 백업 성공 30시간·manifest·ZIP 크기 및 SHA-256 확인. GitHub 실패 시에도 나머지 검사 계속.
- ~/Backups/ArXivDesk/runner 설치본(watchdog.py, monitor.py, archive_integrity.py)은 검토 후 수동 동기화한다. Python 3.11 -B -E -S runner/watchdog.py --check 로 해당 백업 루트에서 무알림 진단. watchdog.json의 checked_at과 issues, notified 및 watchdog-error.log 확인. 알림 명령 성공은 실제 열람 증거가 아니다.
- launchctl print gui/$(id -u)/com.hundeok.arxivdesk.watchdog 로 등록과 종료 코드 확인. 중지 시 launchctl bootout gui/$(id -u)/com.hundeok.arxivdesk.watchdog 사용. 재등록은 launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.hundeok.arxivdesk.watchdog.plist 사용. 백업 작업은 별개다.
