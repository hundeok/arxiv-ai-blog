import Charts
import SwiftUI

struct ControlRoomView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.scenePhase) private var scenePhase

    @AppStorage("arxivdesk.ownerModeEnabled") private var ownerModeEnabled = false
    @State private var versionTapCount = 0
    @State private var patInput = ""
    @State private var showPatSheet = false
    @State private var actionBanner: String?
    @State private var actionIsError = false
    @State private var isDispatching = false
    @State private var safariItem: IdentifiableURL?

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                VStack(spacing: 0) {
                    HStack {
                        VStack(alignment: .leading, spacing: 1) {
                            Text(ownerModeEnabled ? "OWNER CONTROL ROOM" : "ARCHIVE STATUS & INFO")
                                .font(.system(size: 10, weight: .bold, design: .monospaced))
                                .foregroundStyle(palette.indigo)
                            Text(ownerModeEnabled ? "파이프라인 컨트롤룸" : "아카이브 현황")
                                .font(.system(size: 20, weight: .heavy))
                                .tracking(-0.5)
                                .foregroundStyle(palette.ink)
                        }
                        Spacer()
                        HeaderIconButton(
                            icon: colorScheme == .dark ? "sun.max.fill" : "moon.stars.fill",
                            palette: palette
                        ) {
                            store.toggleTheme(currentScheme: colorScheme)
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 10)
                    .background(palette.paper.opacity(0.96))
                    .overlay(alignment: .bottom) {
                        Rectangle().fill(palette.subtleBorder).frame(height: 0.8)
                    }

                    if ownerModeEnabled && store.requireBiometricsForControlRoom && !store.controlRoomUnlocked {
                        Spacer()
                        lockedView
                        Spacer()
                    } else {
                        contentScroll
                    }
                }
            }
            .hideNavBarOnIOS()
            .sheet(isPresented: $showPatSheet) {
                patSheet
            }
            .sheet(item: $safariItem) { item in
                SafariSheet(url: item.url).ignoresSafeArea()
            }
            .onChange(of: scenePhase) { _, phase in
                if phase == .background && store.requireBiometricsForControlRoom {
                    store.controlRoomUnlocked = false
                }
            }
        }
    }

    private var lockedView: some View {
        VStack(spacing: 16) {
            Image(systemName: "faceid")
                .font(.system(size: 48))
                .foregroundStyle(palette.yellow)
            Text("오너 컨트롤룸 잠금")
                .font(.title3.weight(.bold))
                .foregroundStyle(palette.ink)
            Text("Face ID 또는 기기 암호로 인증하여 원격 제어에 접근하세요.")
                .font(.subheadline)
                .foregroundStyle(palette.muted)
                .multilineTextAlignment(.center)
                .padding(.horizontal, 32)
            Button {
                Task { await store.unlockControlRoomWithBiometrics() }
            } label: {
                Text("잠금 해제")
                    .font(.headline.weight(.bold))
                    .padding(.horizontal, 28)
                    .padding(.vertical, 12)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(Capsule())
            }
            .buttonStyle(BouncyPressStyle(scale: 0.95))
        }
    }

    private var contentScroll: some View {
        ScrollViewReader { scrollProxy in
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Color.clear.frame(height: 0).id("CONTROL_TOP")

                    if let banner = actionBanner {
                        HStack(spacing: 8) {
                            Image(systemName: actionIsError ? "exclamationmark.triangle.fill" : "checkmark.circle.fill")
                            Text(banner)
                                .font(.caption.weight(.semibold))
                        }
                        .padding(12)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .background(actionIsError ? palette.coral.opacity(0.2) : palette.healthy.opacity(0.2))
                        .foregroundStyle(palette.ink)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }

                    pipelineHealthCard
                    usageAndCostCard
                    queueHealthCard
                    analyticsStatusCard

                    if ownerModeEnabled {
                        remoteDispatchCard
                        ownerSecurityCard
                    }

                    policyAndTrustCard
                    versionFooter

                    Color.clear.frame(height: 86)
                }
                .padding(.horizontal, 16)
                .padding(.top, 12)
                .readableContainer()
            }
            .refreshable {
                DeskHaptics.light()
                await store.refreshAll()
            }
            .onChange(of: store.controlScrollTopTick) { _, _ in
                withAnimation(.easeOut(duration: 0.28)) {
                    scrollProxy.scrollTo("CONTROL_TOP", anchor: .top)
                }
            }
        }
    }

    // MARK: - Public Archive Transparency Cards

    private var pipelineHealthCard: some View {
        let run = store.status?.effectiveRun
        let health = run?.health ?? "healthy"
        let isOK = health == "healthy"

        return VStack(alignment: .leading, spacing: 12) {
            HStack {
                HStack(spacing: 8) {
                    Circle()
                        .fill(isOK ? palette.healthy : palette.coral)
                        .frame(width: 10, height: 10)
                    Text(isOK ? "ENGINE ONLINE" : "ATTENTION NEEDED (\(health.uppercased()))")
                        .font(.system(.caption, design: .monospaced).weight(.bold))
                        .foregroundStyle(palette.ink)
                }
                Spacer()
                Text("\(store.status?.scheduleHours ?? 6)h 주기")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(Capsule())
            }

            HStack(spacing: 10) {
                miniStat("최근 발행", "\(run?.generated ?? 0)편")
                miniStat("실패", "\(run?.failed ?? 0)편")
                miniStat("최근 실행", DeskDateFormat.relativeAgo(run?.finishedAt))
            }

            HStack {
                Text("다음 정기 실행")
                    .font(.caption)
                    .foregroundStyle(palette.muted)
                Spacer()
                Text(DeskDateFormat.kstShort(store.status?.nextScheduledAt))
                    .font(.system(.caption, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.ink)
            }

            if ownerModeEnabled, let fatal = run?.fatalError ?? run?.failures?.first?.error {
                Text(fatal)
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundStyle(palette.coral)
                    .lineLimit(3)
                    .padding(10)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(palette.coral.opacity(0.12))
                    .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    private var usageAndCostCard: some View {
        let total = store.status?.usageTotal
        let promptM = Double(total?.promptTokens ?? 0) / 1_000_000.0
        let outputM = Double(total?.outputTokens ?? 0) / 1_000_000.0
        let chartData: [(String, Double)] = [
            ("입력 토큰 (M)", promptM),
            ("출력 토큰 (M)", outputM),
        ]

        return VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("AI TRANSPARENCY · USAGE")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.muted)
                Spacer()
                Text(total?.model ?? "gemini-3.1-flash-lite")
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundStyle(palette.muted)
            }

            HStack(spacing: 10) {
                miniStat("누적 추정", String(format: "$%.4f", total?.estimatedUsd ?? 0))
                miniStat("총 호출", "\(total?.requests ?? 0)회")
                miniStat("총 토큰", String(format: "%.2fM", Double(total?.totalTokens ?? 0) / 1_000_000.0))
            }

            Chart(chartData, id: \.0) { item in
                BarMark(
                    x: .value("백만 토큰", item.1),
                    y: .value("구분", item.0)
                )
                .foregroundStyle(item.0.contains("입력") ? palette.blue : palette.coral)
                .cornerRadius(5)
            }
            .frame(height: 86)
        }
        .padding(16)
        .editorialCard(palette)
    }

    private var queueHealthCard: some View {
        let q = store.insights?.queueHealth
        return VStack(alignment: .leading, spacing: 10) {
            Text("ARCHIVE LEDGER")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)

            HStack(spacing: 10) {
                miniStat("공개 해설", "\(q?.published ?? store.status?.publishedCount ?? store.papers.count)")
                miniStat("대기 큐", "\(q?.pending ?? 0)")
                miniStat("재시도", "\(q?.retry ?? store.status?.retryCount ?? 0)")
                miniStat("검토", "\(q?.review ?? store.status?.reviewCount ?? 0)")
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    @ViewBuilder
    private var analyticsStatusCard: some View {
        if let perf = store.insights?.performance {
            VStack(alignment: .leading, spacing: 10) {
                HStack {
                    Text("READER & SEARCH PULSE (28D)")
                        .font(.system(.caption2, design: .monospaced).weight(.bold))
                        .foregroundStyle(palette.muted)
                    Spacer()
                    Text(perf.sourceLabel)
                        .font(.system(.caption2, design: .monospaced).weight(.bold))
                        .foregroundStyle(perf.gaReady && perf.searchReady ? palette.healthy : palette.muted)
                }

                HStack(spacing: 10) {
                    miniStat("페이지뷰", perf.gaReady ? "\(perf.site28d.pageViews)" : "—")
                    miniStat("검색 노출", perf.searchReady ? "\(perf.site28d.searchImpressions)" : "—")
                    miniStat("CTR", perf.searchReady ? String(format: "%.2f%%", perf.site28d.avgCtrPct) : "—")
                    miniStat("평균 순위", perf.searchReady ? String(format: "%.1f위", perf.site28d.avgPosition) : "—")
                }
            }
            .padding(16)
            .editorialCard(palette)
        }
    }

    // MARK: - App Store Trust & Policy Links (Required for AI Content Apps)

    private var policyAndTrustCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("ABOUT & POLICIES")
                .font(.system(.caption2, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)

            Text("ArXiv Research Desk의 해설은 공개 arXiv 논문을 바탕으로 AI가 구조화한 한국어 요약입니다. 원 논문을 대체하지 않으며 모든 글에 원문 PDF 출처를 명시합니다.")
                .font(.caption)
                .foregroundStyle(palette.muted)
                .lineSpacing(3)

            LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 8) {
                quickLink("운영 원칙", "https://arxiv-ai-blog.vercel.app/about/")
                quickLink("AI·저작권 고지", "https://arxiv-ai-blog.vercel.app/ai-policy/")
                quickLink("개인정보처리방침", "https://arxiv-ai-blog.vercel.app/privacy/")
                quickLink("문의·정정 요청", "https://arxiv-ai-blog.vercel.app/contact/")
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    // MARK: - Hidden Owner Mode Cards (Unlocked by 5 taps on Version Footer)

    private var remoteDispatchCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("OWNER REMOTE CONTROL")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.coral)
                Spacer()
                Button(store.hasGitHubToken ? "PAT 변경" : "GitHub PAT 연동") {
                    patInput = ""
                    showPatSheet = true
                }
                .font(.caption.weight(.bold))
            }

            if store.hasGitHubToken {
                VStack(spacing: 8) {
                    dispatchButton("논문 즉시 1편 발행 (publish)", icon: "paperplane.fill") {
                        await runDispatch(file: "update-papers.yml", inputs: ["operation": "publish", "batch_size": "1"], label: "논문 1편 발행")
                    }
                    dispatchButton("주간 AI 연구 브리핑 재생성", icon: "sparkles") {
                        await runDispatch(file: "weekly-briefing.yml", inputs: ["force": "true"], label: "주간 AI 브리핑")
                    }
                    dispatchButton("GA4 · Search Console 즉시 수집", icon: "chart.line.uptrend.xyaxis") {
                        await runDispatch(file: "reporting-metrics.yml", inputs: [:], label: "GA4·GSC 리포팅")
                    }
                }
            } else {
                Text("GitHub Personal Access Token(Actions write 권한)을 Keychain에 등록하면 아이폰에서 원탭으로 파이프라인을 원격 실행할 수 있습니다.")
                    .font(.caption)
                    .foregroundStyle(palette.muted)
                    .lineSpacing(3)
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    private var ownerSecurityCard: some View {
        VStack(alignment: .leading, spacing: 12) {
            Toggle(isOn: $store.requireBiometricsForControlRoom) {
                Label("오너 모드 Face ID 잠금", systemImage: "faceid")
                    .font(.subheadline.weight(.semibold))
            }
            .onChange(of: store.requireBiometricsForControlRoom) { _, enabled in
                if enabled { store.controlRoomUnlocked = true }
            }

            Divider()

            HStack(spacing: 10) {
                quickLink("웹 데스크", "https://arxiv-ai-blog.vercel.app")
                quickLink("AI Studio", "https://ai.studio/projects")
                quickLink("Actions", "https://github.com/hundeok/arxiv-ai-blog/actions")
            }

            Button {
                DeskHaptics.light()
                withAnimation(DeskMotion.snappy) {
                    ownerModeEnabled = false
                }
            } label: {
                Text("오너 모드 숨기기")
                    .font(.caption.weight(.bold))
                    .foregroundStyle(palette.muted)
                    .frame(maxWidth: .infinity)
                    .padding(.vertical, 8)
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    private var versionFooter: some View {
        let ver = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "1.0.0"
        let build = Bundle.main.infoDictionary?["CFBundleVersion"] as? String ?? "4"

        return Button {
            versionTapCount += 1
            if versionTapCount >= 5 {
                versionTapCount = 0
                DeskHaptics.success()
                withAnimation(DeskMotion.snappy) {
                    ownerModeEnabled.toggle()
                    if ownerModeEnabled {
                        store.controlRoomUnlocked = true
                    }
                }
            } else {
                DeskHaptics.soft()
            }
        } label: {
            let year = Calendar.current.component(.year, from: Date())
            Text("© \(String(year)) HDC Company · ArXiv Research Desk · v\(ver) (\(build))")
                .font(.system(.caption2, design: .monospaced))
                .foregroundStyle(palette.muted.opacity(0.75))
                .frame(maxWidth: .infinity)
                .padding(.vertical, 6)
        }
        .buttonStyle(.plain)
    }

    // MARK: - Helpers

    private func quickLink(_ title: String, _ urlString: String) -> some View {
        Button {
            if let url = URL(string: urlString) {
                DeskExternalLink.open(url, sheet: $safariItem)
            }
        } label: {
            HStack(spacing: 4) {
                Text(title)
                    .font(.caption.weight(.bold))
                    .lineLimit(1)
                Image(systemName: "arrow.up.right")
                    .font(.system(size: 10, weight: .bold))
            }
            .frame(maxWidth: .infinity)
            .padding(.vertical, 10)
            .padding(.horizontal, 8)
            .background(palette.elevated)
            .foregroundStyle(palette.ink)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
        .buttonStyle(BouncyPressStyle(scale: 0.96))
    }

    private func miniStat(_ label: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value)
                .font(.system(.subheadline, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.ink)
                .lineLimit(1)
                .minimumScaleFactor(0.8)
            Text(label)
                .font(.caption2)
                .foregroundStyle(palette.muted)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(10)
        .background(palette.elevated)
        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
    }

    private func dispatchButton(_ title: String, icon: String, action: @escaping () async -> Void) -> some View {
        Button {
            Task { await action() }
        } label: {
            HStack {
                Image(systemName: icon)
                Text(title)
                    .font(.subheadline.weight(.bold))
                Spacer()
                if isDispatching {
                    ProgressView().scaleEffect(0.8)
                } else {
                    Image(systemName: "play.fill")
                        .font(.caption)
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 11)
            .background(palette.yellow)
            .foregroundStyle(palette.onAccent)
            .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
        }
        .buttonStyle(BouncyPressStyle(scale: 0.97))
        .disabled(isDispatching)
    }

    private func runDispatch(file: String, inputs: [String: String], label: String) async {
        isDispatching = true
        defer { isDispatching = false }
        do {
            try await store.triggerRemoteWorkflow(file: file, inputs: inputs)
            DeskHaptics.success()
            actionIsError = false
            actionBanner = "\(label) 워크플로우 실행 요청 완료! (약 1분 후 반영)"
        } catch {
            DeskHaptics.error()
            actionIsError = true
            actionBanner = "실행 실패: \(error.localizedDescription)"
        }
    }

    private var patSheet: some View {
        NavigationStack {
            Form {
                Section("GitHub Personal Access Token (Keychain 암호화 저장)") {
                    SecureField("ghp_... 또는 github_pat_...", text: $patInput)
                        .neverAutocapitalizeOnIOS()
                        .autocorrectionDisabled()
                }
                Section {
                    Button("Keychain에 저장") {
                        store.saveGitHubToken(patInput)
                        showPatSheet = false
                    }
                    .disabled(patInput.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)

                    if store.hasGitHubToken {
                        Button("저장된 토큰 삭제", role: .destructive) {
                            store.saveGitHubToken("")
                            showPatSheet = false
                        }
                    }
                }
            }
            .navigationTitle("원격 실행 연동")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("닫기") { showPatSheet = false }
                }
            }
        }
        .sheetDetentsOnIOS(.medium, macMinWidth: 440, macMinHeight: 280)
    }
}
