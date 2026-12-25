import SwiftUI

struct DeskHomeView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var visibleLimit = 30
    @State private var showSearch = false
    @State private var showMorningBrief = false
    @State private var safariItem: IdentifiableURL?
    @FocusState private var searchFocused: Bool
    @Namespace private var topicNamespace

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                VStack(spacing: 0) {
                    brandTopBar

                    if showSearch {
                        inlineSearchBar
                            .transition(.asymmetric(
                                insertion: .move(edge: .top).combined(with: .opacity),
                                removal: .move(edge: .top).combined(with: .opacity)
                            ))
                    }

                    ScrollViewReader { scrollProxy in
                        ScrollView {
                            LazyVStack(alignment: .leading, spacing: 14) {
                                Color.clear.frame(height: 0).id("DESK_TOP")
                                editorialHeroCard
                            if !store.trending.isEmpty {
                                trendingStrip
                            }
                            roleLensStrip
                            topicFilterBar

                            if let err = store.errorMessage, store.papers.isEmpty {
                                errorBanner(err)
                            } else if store.filteredPapers.isEmpty {
                                emptyState
                            } else {
                                resultsHeader
                                let slice = Array(store.filteredPapers.prefix(visibleLimit))
                                ForEach(slice) { paper in
                                    PaperRowLinkCard(paper: paper, palette: palette, onOpenPDF: { url in
                                        DeskExternalLink.open(url, sheet: $safariItem)
                                    })
                                }
                                .transaction { $0.animation = nil }

                                let remaining = max(0, store.filteredPapers.count - slice.count)
                                if remaining > 0 {
                                    Button {
                                        DeskHaptics.light()
                                        visibleLimit += 30
                                    } label: {
                                        HStack(spacing: 6) {
                                            Spacer()
                                            Text("해설 더 보기")
                                                .font(.subheadline.weight(.heavy))
                                            Text("+\(min(30, remaining)) · 남은 \(remaining)편")
                                                .font(.system(.caption, design: .monospaced).weight(.semibold))
                                                .opacity(0.75)
                                            Spacer()
                                        }
                                        .padding(.vertical, 14)
                                        .background(palette.yellow)
                                        .foregroundStyle(palette.onAccent)
                                        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                                        .overlay(
                                            RoundedRectangle(cornerRadius: 14, style: .continuous)
                                                .stroke(palette.strongBorder, lineWidth: 1.4)
                                        )
                                    }
                                    .buttonStyle(BouncyPressStyle(scale: 0.96, haptic: false))
                                    .padding(.top, 4)
                                }
                            }

                            // Bottom clearance so cards glide behind the floating glass dock
                            Color.clear.frame(height: 86)
                        }
                        .padding(.horizontal, 16)
                        .padding(.top, 10)
                        .readableContainer()
                    }
                    .scrollDismissesKeyboard(.interactively)
                    .refreshable {
                        DeskHaptics.light()
                        await store.refreshAll()
                    }
                    .onChange(of: store.deskScrollTopTick) { _, _ in
                        withAnimation(.easeOut(duration: 0.28)) {
                            scrollProxy.scrollTo("DESK_TOP", anchor: .top)
                        }
                    }
                    .onChange(of: store.activeTopic) { _, _ in
                        visibleLimit = 30
                        withAnimation(.easeOut(duration: 0.24)) {
                            scrollProxy.scrollTo("DESK_TOP", anchor: .top)
                        }
                    }
                    }
                }
            }
            .hideNavBarOnIOS()
            .onChange(of: store.searchQuery) { _, newValue in
                visibleLimit = 30
                if !newValue.isEmpty && !showSearch {
                    withAnimation(DeskMotion.snappy) { showSearch = true }
                }
            }
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
            .sheet(item: $safariItem) { item in
                SafariSheet(url: item.url).ignoresSafeArea()
            }
            .sheet(isPresented: $showMorningBrief) {
                MorningBriefSheet(palette: palette)
            }
        }
    }

    // MARK: - Brand Header

    private var brandTopBar: some View {
        HStack(spacing: 10) {
            Button {
                DeskHaptics.soft()
                store.activeTopic = "전체"
                store.searchQuery = ""
                withAnimation(DeskMotion.snappy) {
                    showSearch = false
                }
            } label: {
                BrandWordmark(palette: palette)
            }
            .buttonStyle(BouncyPressStyle(scale: 0.95, haptic: false))

            Spacer()

            HeaderIconButton(
                icon: showSearch ? "xmark" : "magnifyingglass",
                palette: palette,
                active: showSearch || !store.searchQuery.isEmpty
            ) {
                withAnimation(DeskMotion.snappy) {
                    showSearch.toggle()
                    if showSearch {
                        searchFocused = true
                    } else {
                        searchFocused = false
                        store.searchQuery = ""
                    }
                }
            }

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
            Rectangle()
                .fill(palette.subtleBorder)
                .frame(height: 0.8)
        }
    }

    private var inlineSearchBar: some View {
        HStack(spacing: 8) {
            Image(systemName: "magnifyingglass")
                .font(.subheadline.weight(.semibold))
                .foregroundStyle(palette.muted)
            TextField("제목, 저자, 주제, 영문 키워드 검색", text: $store.searchQuery)
                .font(.subheadline)
                .foregroundStyle(palette.ink)
                .focused($searchFocused)
                .submitLabel(.search)
                .autocorrectionDisabled()
            if !store.searchQuery.isEmpty {
                Button {
                    DeskHaptics.soft()
                    store.searchQuery = ""
                } label: {
                    Image(systemName: "xmark.circle.fill")
                        .foregroundStyle(palette.muted)
                }
            }
        }
        .padding(.horizontal, 14)
        .padding(.vertical, 11)
        .background(palette.card)
        .clipShape(Capsule(style: .continuous))
        .overlay(Capsule().stroke(palette.strongBorder.opacity(0.35), lineWidth: 1.2))
        .padding(.horizontal, 16)
        .padding(.vertical, 8)
    }

    // MARK: - Editorial Hero Card

    private var editorialHeroCard: some View {
        let run = store.status?.effectiveRun
        let healthy = (run?.health ?? "healthy") != "degraded"

        return VStack(alignment: .leading, spacing: 14) {
            HStack(spacing: 7) {
                LivePulseDot(color: healthy ? palette.healthy : palette.coral)
                Text(healthy ? "LIVE · \(store.status?.scheduleHours ?? 6)H AUTO" : "발행 점검 필요")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.ink)
                Spacer()
                if let finished = run?.finishedAt {
                    Text("최근 \(DeskDateFormat.relativeAgo(finished))")
                        .font(.system(.caption2, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
            }

            VStack(alignment: .leading, spacing: 2) {
                Text("오늘의 AI 연구를")
                    .font(.system(size: 24, weight: .heavy))
                    .tracking(-0.8)
                    .foregroundStyle(palette.ink)
                HStack(spacing: 5) {
                    Text("맥락까지")
                        .font(.custom("Georgia-Bold", size: 25))
                        .foregroundStyle(palette.indigo)
                    Text("읽습니다.")
                        .font(.system(size: 24, weight: .heavy))
                        .tracking(-0.8)
                        .foregroundStyle(palette.ink)
                }
            }

            HStack(spacing: 0) {
                rollingStat(value: store.papers.count, suffix: "", label: "누적 해설")
                Divider().frame(height: 24).opacity(0.4)
                rollingStat(value: store.topicCounts.count, suffix: "", label: "연구 축")
                Divider().frame(height: 24).opacity(0.4)
                rollingStat(value: store.codePaperCount, suffix: "", label: "코드 공개")
                if let avg = store.insights?.overview.averageQuality {
                    Divider().frame(height: 24).opacity(0.4)
                    rollingStat(value: Int(avg.rounded()), suffix: "점", label: "평균 품질")
                }
            }
            .padding(.vertical, 10)
            .background(palette.elevated)
            .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))

            Button {
                DeskHaptics.light()
                showMorningBrief = true
            } label: {
                HStack(spacing: 8) {
                    Text("☀️ 오늘의 3분 AI 모닝 브리핑")
                        .font(.subheadline.weight(.heavy))
                    Spacer()
                    if store.briefStreakCount > 0 {
                        Text("🔥 \(store.briefStreakCount)일")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .padding(.horizontal, 8)
                            .padding(.vertical, 3)
                            .background(palette.card)
                            .foregroundStyle(palette.ink)
                            .clipShape(Capsule())
                    }
                    Image(systemName: "arrow.right")
                        .font(.caption.weight(.bold))
                }
                .padding(.horizontal, 14)
                .padding(.vertical, 11)
                .background(palette.yellow)
                .foregroundStyle(palette.onAccent)
                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                .overlay(
                    RoundedRectangle(cornerRadius: 12, style: .continuous)
                        .stroke(palette.strongBorder, lineWidth: 1.2)
                )
            }
            .buttonStyle(BouncyPressStyle(scale: 0.97, haptic: false))
        }
        .padding(16)
        .editorialCard(palette)
    }

    private var roleLensStrip: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 7) {
                ForEach(RoleLens.allCases) { lens in
                    let active = store.roleLens == lens
                    Button {
                        DeskHaptics.soft()
                        store.roleLens = lens
                    } label: {
                        Text(lens.label)
                            .font(.system(size: 12, weight: .bold))
                            .padding(.horizontal, 11)
                            .padding(.vertical, 7)
                            .background(active ? palette.yellow : palette.card)
                            .foregroundStyle(active ? palette.onAccent : palette.ink)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(active ? palette.strongBorder : palette.border, lineWidth: 1))
                    }
                    .buttonStyle(.plain)
                }

                Button {
                    DeskHaptics.soft()
                    store.onlyWithCode.toggle()
                } label: {
                    Text("🐙 코드 공개")
                        .font(.system(size: 12, weight: .bold))
                        .padding(.horizontal, 11)
                        .padding(.vertical, 7)
                        .background(store.onlyWithCode ? palette.mint : palette.card)
                        .foregroundStyle(store.onlyWithCode ? palette.onAccent : palette.ink)
                        .clipShape(Capsule())
                        .overlay(Capsule().stroke(store.onlyWithCode ? palette.strongBorder : palette.border, lineWidth: 1))
                }
                .buttonStyle(.plain)
            }
            .padding(.vertical, 2)
        }
    }

    private func rollingStat(value: Int, suffix: String, label: String) -> some View {
        VStack(spacing: 2) {
            Text("\(value)\(suffix)")
                .font(.system(.headline, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.ink)
                .contentTransition(.numericText(value: Double(value)))
                .animation(DeskMotion.snappy, value: value)
            Text(label)
                .font(.system(size: 10.5, weight: .medium))
                .foregroundStyle(palette.muted)
        }
        .frame(maxWidth: .infinity)
    }

    // MARK: - HF Daily Papers Strip

    private var trendingStrip: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(spacing: 5) {
                Image(systemName: "flame.fill")
                    .foregroundStyle(.orange)
                    .font(.caption)
                Text("GLOBAL TRENDING · HF DAILY PAPERS")
                    .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                    .foregroundStyle(palette.muted)
            }
            .padding(.horizontal, 2)

            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(store.trending.prefix(10)) { item in
                        Button {
                            DeskExternalLink.open(item.url, sheet: $safariItem)
                        } label: {
                            HStack(spacing: 6) {
                                Text(item.title)
                                    .lineLimit(1)
                                    .font(.caption.weight(.semibold))
                                Image(systemName: "arrow.up.right")
                                    .font(.system(size: 10, weight: .bold))
                                    .foregroundStyle(palette.muted)
                            }
                            .frame(maxWidth: 235)
                            .padding(.horizontal, 12)
                            .padding(.vertical, 8)
                            .background(palette.card)
                            .foregroundStyle(palette.ink)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(.vertical, 2)
            }
        }
    }

    // MARK: - Sliding Spring Topic Filter Chips

    private var topicFilterBar: some View {
        ScrollViewReader { proxy in
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 7) {
                    topicChip(title: "전체", count: store.papers.count, proxy: proxy)
                    ForEach(store.topicCounts.prefix(10), id: \.topic) { item in
                        topicChip(title: item.topic, count: item.count, proxy: proxy)
                    }
                }
                .padding(.vertical, 3)
                .animation(.spring(response: 0.28, dampingFraction: 0.78), value: store.activeTopic)
            }
        }
    }

    private func topicChip(title: String, count: Int, proxy: ScrollViewProxy) -> some View {
        let active = store.activeTopic == title
        return Button {
            DeskHaptics.soft()
            store.activeTopic = title
            withAnimation(.easeOut(duration: 0.22)) {
                proxy.scrollTo(title, anchor: .center)
            }
        } label: {
            HStack(spacing: 5) {
                Text(title)
                    .font(.system(size: 12.5, weight: .bold))
                Text("\(count)")
                    .font(.system(size: 11, weight: .medium, design: .monospaced))
                    .opacity(active ? 0.8 : 0.6)
            }
            .padding(.horizontal, 13)
            .padding(.vertical, 8)
            .foregroundStyle(active ? palette.paper : palette.ink)
            .background {
                if active {
                    Capsule(style: .continuous)
                        .fill(palette.ink)
                        .matchedGeometryEffect(id: "ACTIVE_TOPIC_CHIP", in: topicNamespace)
                } else {
                    Capsule(style: .continuous)
                        .fill(palette.card)
                        .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                }
            }
        }
        .id(title)
        .buttonStyle(.plain)
    }

    private var resultsHeader: some View {
        HStack {
            Text(store.activeTopic == "전체" ? "최신 연구 해설" : "\(store.activeTopic) 연구")
                .font(.caption.weight(.heavy))
                .foregroundStyle(palette.muted)
            if !store.searchQuery.trimmingCharacters(in: .whitespaces).isEmpty {
                Text("· \"\(store.searchQuery)\"")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(palette.indigo)
                    .lineLimit(1)
            }
            Spacer()
            Text("\(store.filteredPapers.count)편")
                .font(.system(.caption, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
                .contentTransition(.numericText(value: Double(store.filteredPapers.count)))
                .animation(DeskMotion.snappy, value: store.filteredPapers.count)
        }
        .padding(.horizontal, 2)
        .padding(.top, 2)
    }

    private var emptyState: some View {
        VStack(spacing: 10) {
            Image(systemName: store.isLoading ? "arrow.triangle.2.circlepath" : "doc.text.magnifyingglass")
                .font(.title2)
                .foregroundStyle(palette.muted)
            Text(store.isLoading ? "최신 연구 아카이브를 불러오는 중입니다…" : "검색 조건에 맞는 논문이 없습니다.")
                .font(.subheadline)
                .foregroundStyle(palette.muted)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 48)
        .editorialCard(palette)
    }

    private func errorBanner(_ message: String) -> some View {
        VStack(spacing: 12) {
            Text(message)
                .font(.subheadline)
                .foregroundStyle(palette.coral)
                .multilineTextAlignment(.center)
            Button("다시 시도") {
                Task { await store.refreshAll() }
            }
            .buttonStyle(.borderedProminent)
        }
        .frame(maxWidth: .infinity)
        .padding(24)
        .editorialCard(palette)
    }
}

// MARK: - Refined Paper Card (Zero gesture conflict between card tap & bookmark tap)

struct PaperRowLinkCard: View {
    @EnvironmentObject private var store: DeskStore
    let paper: PaperMetadata
    let palette: DeskPalette
    var onOpenPDF: ((URL) -> Void)? = nil
    @State private var bookmarkTick = 0

    var body: some View {
        let isBookmarked = store.bookmarkedIds.contains(paper.id)

        ZStack(alignment: .topTrailing) {
            NavigationLink(value: paper) {
                PaperRowCard(paper: paper, palette: palette)
            }
            .buttonStyle(.plain)
            .contextMenu {
                Button {
                    store.toggleBookmark(paper)
                } label: {
                    Label(
                        isBookmarked ? "북마크 해제" : "북마크 & 오프라인 저장",
                        systemImage: isBookmarked ? "bookmark.slash" : "bookmark"
                    )
                }
                if let pdf = paper.arxivPDFURL, let onOpenPDF {
                    Button {
                        onOpenPDF(pdf)
                    } label: {
                        Label("원문 PDF 보기", systemImage: "doc.richtext")
                    }
                }
                ShareLink(item: paper.webURL) {
                    Label("링크 공유", systemImage: "square.and.arrow.up")
                }
            }

            Button {
                bookmarkTick += 1
                DeskHaptics.medium()
                withAnimation(DeskMotion.bouncy) {
                    store.toggleBookmark(paper)
                }
            } label: {
                Image(systemName: isBookmarked ? "bookmark.fill" : "bookmark")
                    .font(.system(size: 14, weight: .semibold))
                    .symbolEffect(.bounce, value: bookmarkTick)
                    .foregroundStyle(isBookmarked ? palette.coral : palette.muted)
                    .frame(width: 36, height: 36)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .padding(.top, 8)
            .padding(.trailing, 8)
        }
    }
}

struct PaperRowCard: View {
    @EnvironmentObject private var store: DeskStore
    let paper: PaperMetadata
    let palette: DeskPalette

    var body: some View {
        let isRead = store.readIds.contains(paper.id)

        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 6) {
                Text("#\(paper.shortCode)")
                    .font(.system(size: 11, weight: .bold, design: .monospaced))
                    .foregroundStyle(palette.indigo)
                Text("·")
                    .foregroundStyle(palette.muted)
                Text(paper.published)
                    .font(.system(size: 11, design: .monospaced))
                    .foregroundStyle(palette.muted)
                if isRead {
                    Text("읽음")
                        .font(.system(size: 10, weight: .bold))
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(palette.elevated)
                        .clipShape(Capsule())
                        .foregroundStyle(palette.muted)
                }
                Spacer(minLength: 32)
            }

            HStack(spacing: 6) {
                ForEach(paper.tags.prefix(2), id: \.self) { tag in
                    Text(tag)
                        .font(.system(size: 11, weight: .bold))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3.5)
                        .background(palette.yellow)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(Capsule(style: .continuous))
                }
                if let inst = paper.institution, !inst.isEmpty {
                    Text("🏛 \(inst)")
                        .font(.system(size: 10.5, weight: .bold))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3.5)
                        .background(palette.blue)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(Capsule(style: .continuous))
                        .lineLimit(1)
                }
                if paper.githubURL != nil {
                    Text("🐙 코드")
                        .font(.system(size: 10.5, weight: .bold))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3.5)
                        .background(palette.mint)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(Capsule(style: .continuous))
                }
            }

            Text(paper.koreanTitle)
                .font(.system(size: 17, weight: .heavy))
                .tracking(-0.3)
                .foregroundStyle(palette.ink)
                .fixedSize(horizontal: false, vertical: true)

            let displaySummary = paper.summary(for: store.roleLens)
            if !displaySummary.isEmpty && displaySummary != paper.koreanTitle {
                Text(displaySummary)
                    .font(.system(size: 13.5))
                    .foregroundStyle(palette.muted)
                    .lineSpacing(3)
                    .lineLimit(2)
            }

            HStack {
                Text(paper.authors.isEmpty ? "arXiv 연구팀" : paper.authors.joined(separator: ", "))
                    .font(.caption)
                    .foregroundStyle(palette.muted)
                    .lineLimit(1)
                Spacer()
                HStack(spacing: 4) {
                    Text("약 \(paper.readingMinutes)분")
                    Image(systemName: "arrow.up.right")
                        .font(.system(size: 10, weight: .bold))
                }
                .font(.caption.weight(.bold))
                .foregroundStyle(palette.ink)
            }
            .padding(.top, 3)
        }
        .padding(16)
        .editorialCard(palette)
    }
}

// MARK: - 3-Min Morning Brief Sheet (Local Streak, Zero Tracking)

struct MorningBriefSheet: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.dismiss) private var dismiss
    let palette: DeskPalette

    @State private var index = 0
    @State private var completed = false

    private var cards: [PaperMetadata] { Array(store.papers.prefix(3)) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()
                if cards.isEmpty {
                    Text("불러올 최신 논문이 없습니다.")
                        .foregroundStyle(palette.muted)
                } else if completed {
                    VStack(spacing: 16) {
                        Image(systemName: "checkmark.seal.fill")
                            .font(.system(size: 52))
                            .foregroundStyle(palette.healthy)
                        Text("오늘의 3분 AI 브리핑 완료!")
                            .font(.title3.weight(.heavy))
                            .foregroundStyle(palette.ink)
                        Text("🔥 연속 학습 \(store.briefStreakCount)일째 (기기 로컬 저장)")
                            .font(.system(.subheadline, design: .monospaced).weight(.bold))
                            .padding(.horizontal, 14)
                            .padding(.vertical, 7)
                            .background(palette.yellow)
                            .foregroundStyle(palette.onAccent)
                            .clipShape(Capsule())
                        Button("리서치 데스크로 돌아가기") {
                            dismiss()
                        }
                        .font(.subheadline.weight(.heavy))
                        .padding(.horizontal, 20)
                        .padding(.vertical, 12)
                        .background(palette.ink)
                        .foregroundStyle(palette.paper)
                        .clipShape(Capsule())
                    }
                    .padding(24)
                } else {
                    let current = cards[min(index, cards.count - 1)]
                    VStack(alignment: .leading, spacing: 14) {
                        HStack(spacing: 6) {
                            ForEach(0..<cards.count, id: \.self) { i in
                                Capsule()
                                    .fill(i <= index ? palette.yellow : palette.elevated)
                                    .frame(height: 6)
                            }
                        }

                        Text("TODAY'S 3-MIN AI BRIEF · \(index + 1) / \(cards.count)")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.indigo)

                        ScrollView {
                            VStack(alignment: .leading, spacing: 12) {
                                HStack(spacing: 6) {
                                    ForEach(current.tags.prefix(2), id: \.self) { tag in
                                        Text(tag)
                                            .font(.caption2.weight(.bold))
                                            .padding(.horizontal, 8)
                                            .padding(.vertical, 4)
                                            .background(palette.yellow)
                                            .foregroundStyle(palette.onAccent)
                                            .clipShape(Capsule())
                                    }
                                    if let inst = current.institution {
                                        Text("🏛 \(inst)")
                                            .font(.caption2.weight(.bold))
                                            .padding(.horizontal, 8)
                                            .padding(.vertical, 4)
                                            .background(palette.blue)
                                            .foregroundStyle(palette.onAccent)
                                            .clipShape(Capsule())
                                    }
                                }

                                Text(current.koreanTitle)
                                    .font(.title3.weight(.heavy))
                                    .foregroundStyle(palette.ink)

                                Text(current.originalTitle)
                                    .font(.system(.caption, design: .monospaced))
                                    .foregroundStyle(palette.muted)

                                VStack(alignment: .leading, spacing: 6) {
                                    Text("✨ 30초 핵심 요약")
                                        .font(.caption.weight(.heavy))
                                        .foregroundStyle(palette.indigo)
                                    Text(current.summary(for: store.roleLens))
                                        .font(.subheadline)
                                        .foregroundStyle(palette.ink)
                                        .lineSpacing(4)
                                }
                                .frame(maxWidth: .infinity, alignment: .leading)
                                .padding(14)
                                .background(palette.card)
                                .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                                .overlay(RoundedRectangle(cornerRadius: 12).stroke(palette.border, lineWidth: 1))
                            }
                        }

                        HStack(spacing: 10) {
                            Button("이전") {
                                index = max(0, index - 1)
                            }
                            .disabled(index == 0)
                            .font(.subheadline.weight(.bold))
                            .padding(.horizontal, 14)
                            .padding(.vertical, 12)
                            .background(palette.card)
                            .foregroundStyle(palette.ink)
                            .clipShape(RoundedRectangle(cornerRadius: 12))

                            Spacer()

                            Button(index + 1 < cards.count ? "다음 카드 →" : "완료 체크 ✓") {
                                DeskHaptics.medium()
                                if index + 1 < cards.count {
                                    index += 1
                                } else {
                                    store.markMorningBriefCompleted()
                                    completed = true
                                }
                            }
                            .font(.subheadline.weight(.heavy))
                            .padding(.horizontal, 18)
                            .padding(.vertical, 12)
                            .background(palette.yellow)
                            .foregroundStyle(palette.onAccent)
                            .clipShape(RoundedRectangle(cornerRadius: 12))
                        }
                    }
                    .padding(18)
                }
            }
            .navigationTitle("3분 모닝 브리핑")
            .inlineNavTitleOnIOS()
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("닫기") { dismiss() }
                }
            }
        }
        .sheetDetentsOnIOS(.large, macMinWidth: 560, macMinHeight: 540)
    }
}
