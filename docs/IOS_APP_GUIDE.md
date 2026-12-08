# ArXiv Desk — 네이티브 iOS/iPadOS 앱 개발 · 배포 가이드

> **최종 갱신:** `2026-12-08` · **현재 릴리즈:** `v1.0.0 (Build 4)` · **플랫폼:** iOS 17.0+ (iPhone & iPad Universal)  
> **App Store Connect:** `ArXiv Desk` · App ID `6843999290` · Bundle ID `com.hundeok.arxivdesk` · Team `S4P788X68K`

---

## 1. 앱 철학 & 웹 본체 100% 계승 구조

`ArXiv Desk` iOS 앱은 별도의 백엔드 서버를 두지 않습니다. **홈페이지(`https://arxiv-ai-blog.vercel.app`)가 유일한 진실의 원천(Single Source of Truth)**이며, 앱은 GitHub Actions가 6시간마다 자동 갱신해 Vercel CDN에 올리는 정적 JSON/Markdown을 직접 소비하는 **초경량 네이티브 리더 + 오프라인 캐시 + 오너 원격 리모컨**입니다.

- **외부 서드파티 SDK 0개:** Firebase, AdMob, 외부 분석 SDK 없음 → **App Store 개인정보 라벨 "데이터 수집 안 함(Data Not Collected)"** 100% 사실 충족.
- **무로그인·무료:** 앱 설치 즉시 모든 1,760+편 논문 해설, 주간 브리핑, 인사이트 차트, 오프라인 북마크 이용 가능.
- **수출 규정:** `ITSAppUsesNonExemptEncryption = false` (표준 HTTPS/Apple Keychain만 사용).

---

## 2. Xcode 프로젝트 구조 (`ios/ArXivDesk/`)

| 파일 | 역할 |
| --- | --- |
| `ArXivDeskApp.swift` | 앱 엔트리포인트, `DeskStore` 상태 주입, 라이트/다크 `preferredColorScheme` 바인딩, 백그라운드 전환 시 오너 모드 자동 재잠금 트리거 |
| `Theme.swift` | 에디토리얼 디자인 토큰 (웜 페이퍼 라이트 `#F6F2EA` / OLED 다크 `#0A0D16` / 시그니처 옐로우 `#FFE949` / 인디고 `#4E47D6`) |
| `MotionComponents.swift` | 토스/X 영감 스프링 모션, `LivePulseDot`(격리 애니메이션), 노란 `A` 씰 브랜드 배지, 반투명 플로팅 글래스 필 독 |
| `Models/ArXivModels.swift` | `metadata.json`, `pipeline-status.json`, `insights.json`, `weekly-briefings.json`, `trending.json` 디코딩 모델 |
| `Services/ArXivAPI.swift` | `https://arxiv-ai-blog.vercel.app/content/...` 비동기 fetch + 오너용 GitHub REST API(`workflow_dispatch` 트리거 및 최근 워크플로우 실행 상태 조회) |
| `Services/DeskStore.swift` | `@MainActor ObservableObject` 중앙 스토어. 캐시된 필터/검색 결과, 읽음 표시, 북마크, 기기 로컬 Markdown 오프라인 캐시(`Caches/`), Face ID/패스코드 잠금 상태 관리 |
| `Services/KeychainStore.swift` | 오너 GitHub Fine-Grained PAT를 기기 `Keychain`에 안전 보관 (`UserDefaults`·Git에 절대 저장 금지) |
| `Views/RootTabView.swift` | 4탭 컨테이너 + 하단 플로팅 글래스 독 + 현재 탭 재탭 시 `scrollToTop` 신호 브로드캐스트 |
| `Views/Desk/DeskHomeView.swift` | 메인 리서치 데스크: 노란 `A` 씰 헤더, 라이브 6H 배너, 4대 지표 요약, HF 글로벌 트렌딩 티커, 13개 연구 축 필터 칩, 통합 검색, 논문 카드 피드 |
| `Views/Desk/PaperDetailView.swift` | 6단계 구조화 Markdown 리더: H2/H3·불릿·번호목록·인라인 LaTeX(`$...$`) 정제, 글자 크기(`가가`) 조절, 북마크/공유, arXiv 원문 PDF 원탭 Safari 시트, iOS 네이티브 좌측 스와이프-뒤로 제스처 복구 |
| `Views/Desk/SafariSheet.swift` | `SFSafariViewController` 래퍼 (원문 arXiv PDF 및 정책 페이지 인앱 열기) |
| `Views/Insights/InsightsView.swift` | 주간 에디토리얼 브리핑(트렌드 3축 + 에디터 필독 + 실무 시사점) + `Swift Charts` 주제 분포/모멘텀/월별 추이 시각화 |
| `Views/Library/LibraryView.swift` | 오프라인 북마크 서재 (기기 캐시 기반 비행기/지하철 오프라인 즉시 열람) |
| `Views/ControlRoom/ControlRoomView.swift` | 4번째 탭 **아카이브 현황 & 정보**: 실시간 엔진 상태, AI 투명성 비용/토큰 차트, 아카이브 원장, GA4·GSC 28일 펄스, App Store 정책 링크 4종 + **5탭 숨김 오너 컨트롤룸 진입점** |
| `Info.plist` | `NSFaceIDUsageDescription`, `ITSAppUsesNonExemptEncryption = false`, 지원 방향 설정 |
| `Assets.xcassets/AppIcon.appiconset/` | `AppIcon-1024.png` (다크 잉크 배경 + 시그니처 노란 `A` 씰, 알파 채널 없는 불투명 RGB `1024×1024`) |

---

## 3. 오너 컨트롤룸(Owner Control Room) 보안 & 사용법

일반 독자와 Apple 심사관에게는 **100% 깔끔한 공개 아카이브 현황 화면**만 보입니다. 오너 전용 원격 제어 기능은 아래처럼 이중 보호되어 있습니다.

1. **진입 경로:** 4번째 탭(`아카이브`) 최하단 버전 문구 **`ArXiv Research Desk · v1.0.0 (4)`를 5회 연속 탭**.
2. **생체 인증:** `LAContext` (`deviceOwnerAuthentication` — Face ID 우선, 실패 시 기기 암호 자동 폴백). 별도 아이디/비밀번호 없음.
3. **자동 재잠금:** 앱이 백그라운드로 이동하면 즉시 오너 잠금 상태로 초기화.
4. **원격 제어 기능:**
   - GitHub Fine-Grained PAT(권한: 이 저장소의 `Actions: Read and write`만 부여)를 로컬 `Keychain`에 1회 등록.
   - 원탭으로 `update-papers.yml`(즉시 발행 / 배치 수 지정), `weekly-briefing.yml`(주간 브리핑 강제 갱신), `reporting-metrics.yml`(GA4/GSC 즉시 수집) 원격 트리거 및 실행 상태 확인.

---

## 4. SwiftUI 120Hz 성능 수칙 (Build 2 → Build 3 교훈)

이 앱을 수정하는 모든 개발자/에이전트는 아래 6가지 원칙을 반드시 지켜야 합니다.

1. **반복 애니메이션 누수 금지:** `.repeatForever` 애니메이션은 절대 `withAnimation` 블록으로 감싸지 말고 `.animation(.easeInOut(...).repeatForever(), value: flag)`로 해당 뷰에 국소 격리한다.
2. **대량 리스트 전역 애니메이션 금지:** `LazyVStack`(1,760+편)을 구동하는 `activeTopic`, `searchText`, `selectedTab` 변경 시 전역 `withAnimation`을 사용하지 않는다.
3. **`NavigationLink` 내부 중첩 버튼 금지:** `ScrollView` 내 `NavigationLink` 안에 커스텀 `ButtonStyle`이나 중첩 `Button`을 넣지 않는다 (터치 제스처 충돌 및 점프 원인).
4. **프레임당 `PreferenceKey` 루프 금지:** 스크롤 오프셋을 매 프레임 `State`로 되먹임하는 진행률 바 패턴을 쓰지 않는다.
5. **필터 결과 캐싱:** `DeskStore`에서 주제/검색 필터 결과를 캐싱해 뷰 body 재평가마다 1,763편 배열을 재순회하지 않는다.
6. **iPad 가독성 폭 유지:** iPad 대화면에서는 메인 컬럼에 `maxWidth: 740` 중앙 정렬 컨테이너를 유지한다.

---

## 5. 빌드 · TestFlight · App Store 배포 플레이북

### 5.1 시뮬레이터 로컬 테스트
```bash
xcodebuild \
  -project ios/ArXivDesk.xcodeproj \
  -scheme ArXivDesk \
  -sdk iphonesimulator \
  -destination 'platform=iOS Simulator,name=iPhone 16 Pro Max' \
  CODE_SIGNING_ALLOWED=NO build
```

### 5.2 새 빌드 아카이브 & App Store Connect 업로드
1. `ios/ArXivDesk.xcodeproj/project.pbxproj`에서 `CURRENT_PROJECT_VERSION`(빌드 번호, 현재 `4` → 다음 `5`)과 필요 시 `MARKETING_VERSION`(현재 `1.0.0`) 증가.
2. Archive 생성:
```bash
xcodebuild -project ios/ArXivDesk.xcodeproj \
  -scheme ArXivDesk \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath /tmp/ArXivDesk.xcarchive \
  -allowProvisioningUpdates archive
```
3. App Store Connect 업로드(`ExportOptions.plist`는 `method=app-store-connect`, `destination=upload`, `teamID=S4P788X68K`, `signingStyle=automatic`):
```bash
xcodebuild -exportArchive \
  -archivePath /tmp/ArXivDesk.xcarchive \
  -exportOptionsPlist /tmp/ArXivDeskExportOptions.plist \
  -exportPath /tmp/ArXivDeskExport \
  -allowProvisioningUpdates
```
4. 약 5~10분 뒤 App Store Connect → **TestFlight**에 빌드가 처리되면 내 기기 테스트 후, **App Store 배포 → 버전 페이지**에서 해당 빌드를 선택하고 **저장**한다.

### 5.3 App Store Connect 메타데이터 기준 (v1.0)
- **부제:** `오늘의 AI 논문을 맥락까지 읽다`
- **카테고리:** 기본 `참고(Reference)` / 보조 `교육(Education)`
- **연령 등급:** `4+` · **가격:** 무료 (`₩0` / `\$0.00`) · **배포 국가:** 전 세계 175개국
- **개인정보 보호:** `데이터 수집 안 함` 게시 완료 · URL: `https://arxiv-ai-blog.vercel.app/privacy/`
- **지원 URL:** `https://arxiv-ai-blog.vercel.app/contact/` · **마케팅 URL:** `https://arxiv-ai-blog.vercel.app/`
- **스크린샷 규격 (알파 채널 없는 불투명 RGB PNG 필수):**
  - iPhone 6.9": `1320 × 2868`
  - iPad 13": `2064 × 2752`
- **심사 유의사항:** 로그인 불필요(체크 해제), 심사 메모에 "공개 arXiv.org 논문 요약 리더이며 원문 PDF 출처를 명시하고 로그인/개인정보 수집이 없음"을 명확히 기재한다.
