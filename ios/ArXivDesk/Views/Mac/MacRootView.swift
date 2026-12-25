#if os(macOS)
import AppKit
import SwiftUI

struct MacRootView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationSplitView {
            sidebar
                .navigationSplitViewColumnWidth(min: 224, ideal: 244, max: 280)
        } detail: {
            ZStack {
                palette.paper.ignoresSafeArea()

                switch store.selectedTab {
                case .desk:
                    MacDeskSplitWorkspace()
                case .insights:
                    InsightsView()
                case .lab:
                    ResearchLabView()
                case .library:
                    LibraryView()
                case .controlRoom:
                    ControlRoomView()
                }
            }
        }
        .navigationSplitViewStyle(.balanced)
        .sheet(isPresented: $store.macShowMorningBrief) {
            MorningBriefSheet(palette: palette)
        }
        .frame(minWidth: 1020, minHeight: 680)
    }

    // MARK: - Native macOS Sidebar

    private var sidebar: some View {
        let run = store.status?.effectiveRun
        let healthy = (run?.health ?? "healthy") != "degraded"
        let year = Calendar.current.component(.year, from: Date())

        return VStack(alignment: .leading, spacing: 0) {
            // Brand header
            VStack(alignment: .leading, spacing: 10) {
                Button {
                    store.activeTopic = "전체"
                    store.searchQuery = ""
                    store.selectedTab = .desk
                } label: {
                    BrandWordmark(palette: palette, compact: true)
                }
                .buttonStyle(.plain)

                HStack(spacing: 6) {
                    LivePulseDot(color: healthy ? palette.healthy : palette.coral)
                    Text(healthy ? "LIVE · \(store.status?.scheduleHours ?? 6)H AUTO" : "점검 필요")
                        .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                        .foregroundStyle(palette.ink)
                    Spacer()
                    Text("\(store.papers.count)편")
                        .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 6)
                .background(palette.card)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(palette.border, lineWidth: 1))

                Button {
                    store.macShowMorningBrief = true
                } label: {
                    HStack(spacing: 6) {
                        Text("☀️ 3분 모닝 브리핑")
                            .font(.system(size: 12, weight: .heavy))
                        Spacer()
                        if store.briefStreakCount > 0 {
                            Text("🔥\(store.briefStreakCount)")
                                .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                                .padding(.horizontal, 6)
                                .padding(.vertical, 2)
                                .background(palette.card.opacity(0.9))
                                .foregroundStyle(palette.ink)
                                .clipShape(Capsule())
                        } else {
                            Text("⌘B")
                                .font(.system(size: 10, weight: .bold, design: .monospaced))
                                .opacity(0.7)
                        }
                    }
                    .padding(.horizontal, 11)
                    .padding(.vertical, 8)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(palette.strongBorder, lineWidth: 1.1))
                }
                .buttonStyle(.plain)
            }
            .padding(.horizontal, 14)
            .padding(.top, 14)
            .padding(.bottom, 12)

            Rectangle()
                .fill(palette.subtleBorder)
                .frame(height: 0.8)

            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    // Main Navigation
                    VStack(alignment: .leading, spacing: 4) {
                        sidebarSectionLabel("WORKSPACE")

                        sidebarNavRow(tab: .desk, title: "리서치 데스크", icon: "doc.text.magnifyingglass", shortcut: "⌘1", badge: nil)
                        sidebarNavRow(tab: .insights, title: "인사이트 · 대조", icon: "sparkles", shortcut: "⌘2", badge: nil)
                        sidebarNavRow(tab: .lab, title: "리서치 랩", icon: "flask", shortcut: "⌘3", badge: "4-in-1")
                        sidebarNavRow(tab: .library, title: "내 보관함", icon: "bookmark", shortcut: "⌘4", badge: store.bookmarkedIds.isEmpty ? nil : "\(store.bookmarkedIds.count)")
                        sidebarNavRow(tab: .controlRoom, title: "아카이브 현황", icon: "gauge.with.dots.needle.33percent", shortcut: "⌘5", badge: nil)
                    }

                    // Topic Quick Filters
                    if !store.topicCounts.isEmpty {
                        VStack(alignment: .leading, spacing: 4) {
                            sidebarSectionLabel("RESEARCH AXES")

                            sidebarTopicRow(topic: "전체", count: store.papers.count)
                            ForEach(store.topicCounts.prefix(8), id: \.topic) { item in
                                sidebarTopicRow(topic: item.topic, count: item.count)
                            }
                        }
                    }
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 12)
            }

            Rectangle()
                .fill(palette.subtleBorder)
                .frame(height: 0.8)

            // Sidebar Footer Controls
            VStack(alignment: .leading, spacing: 8) {
                HStack(spacing: 8) {
                    Button {
                        store.toggleTheme(currentScheme: colorScheme)
                    } label: {
                        HStack(spacing: 5) {
                            Image(systemName: colorScheme == .dark ? "sun.max.fill" : "moon.stars.fill")
                                .font(.system(size: 12, weight: .bold))
                            Text(colorScheme == .dark ? "라이트" : "다크")
                                .font(.system(size: 11.5, weight: .bold))
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 7)
                        .background(palette.card)
                        .foregroundStyle(palette.ink)
                        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).stroke(palette.border, lineWidth: 1))
                    }
                    .buttonStyle(.plain)

                    Button {
                        Task { await store.refreshAll() }
                    } label: {
                        HStack(spacing: 5) {
                            if store.isLoading {
                                ProgressView()
                                    .controlSize(.small)
                            } else {
                                Image(systemName: "arrow.clockwise")
                                    .font(.system(size: 12, weight: .bold))
                            }
                            Text("동기화")
                                .font(.system(size: 11.5, weight: .bold))
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 7)
                        .background(palette.card)
                        .foregroundStyle(palette.ink)
                        .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
                        .overlay(RoundedRectangle(cornerRadius: 8, style: .continuous).stroke(palette.border, lineWidth: 1))
                    }
                    .buttonStyle(.plain)
                    .disabled(store.isLoading)
                }

                Text("© \(String(year)) HDC Company")
                    .font(.system(size: 10.5, weight: .medium, design: .monospaced))
                    .foregroundStyle(palette.muted.opacity(0.8))
                    .frame(maxWidth: .infinity, alignment: .center)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 10)
        }
        .background(palette.elevated)
    }

    private func sidebarSectionLabel(_ text: String) -> some View {
        Text(text)
            .font(.system(size: 10, weight: .bold, design: .monospaced))
            .foregroundStyle(palette.muted)
            .padding(.horizontal, 8)
            .padding(.bottom, 2)
    }

    private func sidebarNavRow(tab: MainTab, title: String, icon: String, shortcut: String, badge: String?) -> some View {
        let active = store.selectedTab == tab
        return Button {
            store.selectedTab = tab
        } label: {
            HStack(spacing: 9) {
                Image(systemName: icon)
                    .font(.system(size: 13, weight: .semibold))
                    .frame(width: 18)
                Text(title)
                    .font(.system(size: 13, weight: active ? .heavy : .semibold))
                    .lineLimit(1)
                Spacer()
                if let badge {
                    Text(badge)
                        .font(.system(size: 10, weight: .bold, design: .monospaced))
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(active ? palette.onAccent.opacity(0.14) : palette.card)
                        .clipShape(Capsule())
                } else {
                    Text(shortcut)
                        .font(.system(size: 10, weight: .medium, design: .monospaced))
                        .opacity(active ? 0.72 : 0.45)
                }
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 8)
            .foregroundStyle(active ? palette.onAccent : palette.ink)
            .background {
                if active {
                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                        .fill(palette.yellow)
                        .overlay(
                            RoundedRectangle(cornerRadius: 9, style: .continuous)
                                .stroke(palette.strongBorder.opacity(0.7), lineWidth: 1)
                        )
                }
            }
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }

    private func sidebarTopicRow(topic: String, count: Int) -> some View {
        let active = store.selectedTab == .desk && store.activeTopic == topic
        return Button {
            store.activeTopic = topic
            store.selectedTab = .desk
            if let first = store.filteredPapers.first {
                store.macSelectedPaper = first
            }
        } label: {
            HStack(spacing: 8) {
                Circle()
                    .fill(active ? palette.indigo : palette.muted.opacity(0.35))
                    .frame(width: 6, height: 6)
                Text(topic)
                    .font(.system(size: 12.5, weight: active ? .bold : .medium))
                    .foregroundStyle(active ? palette.ink : palette.ink.opacity(0.84))
                    .lineLimit(1)
                Spacer()
                Text("\(count)")
                    .font(.system(size: 10.5, weight: .semibold, design: .monospaced))
                    .foregroundStyle(active ? palette.indigo : palette.muted)
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(active ? palette.card : Color.clear)
            .clipShape(RoundedRectangle(cornerRadius: 8, style: .continuous))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
    }
}

// MARK: - 2-Column Desktop Desk Workspace (List + Live Side-by-Side Reader)

struct MacDeskSplitWorkspace: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var visibleLimit = 40
    @FocusState private var searchFocused: Bool

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        HSplitView {
            listColumn
                .frame(minWidth: 340, idealWidth: 410, maxWidth: 500)

            readerColumn
                .frame(minWidth: 480, maxWidth: .infinity, maxHeight: .infinity)
        }
        .onChange(of: store.macSearchFocusTick) { _, _ in
            searchFocused = true
        }
        .onChange(of: store.activeTopic) { _, _ in
            visibleLimit = 40
        }
        .onChange(of: store.searchQuery) { _, _ in
            visibleLimit = 40
        }
        .onAppear {
            if store.macSelectedPaper == nil, let first = store.filteredPapers.first ?? store.papers.first {
                store.macSelectedPaper = first
            }
        }
    }

    // MARK: - Left Paper List Column

    private var listColumn: some View {
        VStack(spacing: 0) {
            // Search & Filter Header
            VStack(alignment: .leading, spacing: 10) {
                HStack(spacing: 8) {
                    Image(systemName: "magnifyingglass")
                        .font(.system(size: 13, weight: .semibold))
                        .foregroundStyle(palette.muted)
                    TextField("논문 제목, 저자, 기관, 키워드 검색 (⌘F)", text: $store.searchQuery)
                        .textFieldStyle(.plain)
                        .font(.system(size: 13))
                        .foregroundStyle(palette.ink)
                        .focused($searchFocused)
                    if !store.searchQuery.isEmpty {
                        Button {
                            store.searchQuery = ""
                        } label: {
                            Image(systemName: "xmark.circle.fill")
                                .foregroundStyle(palette.muted)
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(.horizontal, 11)
                .padding(.vertical, 8)
                .background(palette.card)
                .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                .overlay(RoundedRectangle(cornerRadius: 10, style: .continuous).stroke(palette.border, lineWidth: 1))

                // Role Lens + Open Code Filter
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack(spacing: 6) {
                        ForEach(RoleLens.allCases) { lens in
                            let active = store.roleLens == lens
                            Button {
                                store.roleLens = lens
                            } label: {
                                Text(lens.label)
                                    .font(.system(size: 11.5, weight: .bold))
                                    .padding(.horizontal, 9)
                                    .padding(.vertical, 5)
                                    .background(active ? palette.yellow : palette.card)
                                    .foregroundStyle(active ? palette.onAccent : palette.ink)
                                    .clipShape(Capsule())
                                    .overlay(Capsule().stroke(active ? palette.strongBorder : palette.border, lineWidth: 1))
                            }
                            .buttonStyle(.plain)
                        }

                        Button {
                            store.onlyWithCode.toggle()
                        } label: {
                            Text("🐙 코드 \(store.codePaperCount)")
                                .font(.system(size: 11.5, weight: .bold))
                                .padding(.horizontal, 9)
                                .padding(.vertical, 5)
                                .background(store.onlyWithCode ? palette.mint : palette.card)
                                .foregroundStyle(store.onlyWithCode ? palette.onAccent : palette.ink)
                                .clipShape(Capsule())
                                .overlay(Capsule().stroke(store.onlyWithCode ? palette.strongBorder : palette.border, lineWidth: 1))
                        }
                        .buttonStyle(.plain)
                    }
                }

                // Results Summary Bar
                HStack(spacing: 6) {
                    Text(store.activeTopic == "전체" ? "최신 연구 해설" : "\(store.activeTopic) 연구")
                        .font(.system(size: 11.5, weight: .heavy))
                        .foregroundStyle(palette.muted)
                    if store.activeTopic != "전체" || store.onlyWithCode || !store.searchQuery.isEmpty {
                        Button("초기화") {
                            store.activeTopic = "전체"
                            store.onlyWithCode = false
                            store.searchQuery = ""
                        }
                        .font(.system(size: 11, weight: .bold))
                        .foregroundStyle(palette.indigo)
                        .buttonStyle(.plain)
                    }
                    Spacer()
                    Text("\(store.filteredPapers.count)편")
                        .font(.system(size: 11.5, weight: .bold, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
            }
            .padding(.horizontal, 14)
            .padding(.vertical, 12)
            .background(palette.paper)

            Rectangle()
                .fill(palette.subtleBorder)
                .frame(height: 0.8)

            // Scrollable Paper Cards
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 10) {
                        Color.clear.frame(height: 0).id("MAC_DESK_TOP")

                        if !store.trending.isEmpty && store.searchQuery.isEmpty && store.activeTopic == "전체" {
                            macTrendingStrip
                        }

                        if let err = store.errorMessage, store.papers.isEmpty {
                            VStack(spacing: 10) {
                                Text(err)
                                    .font(.caption)
                                    .foregroundStyle(palette.coral)
                                Button("다시 시도") {
                                    Task { await store.refreshAll() }
                                }
                                .buttonStyle(.borderedProminent)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(20)
                            .editorialCard(palette)
                        } else if store.filteredPapers.isEmpty {
                            VStack(spacing: 8) {
                                Image(systemName: store.isLoading ? "arrow.triangle.2.circlepath" : "doc.text.magnifyingglass")
                                    .font(.title3)
                                    .foregroundStyle(palette.muted)
                                Text(store.isLoading ? "최신 아카이브를 불러오는 중입니다…" : "조건에 맞는 논문이 없습니다.")
                                    .font(.subheadline)
                                    .foregroundStyle(palette.muted)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 44)
                            .editorialCard(palette)
                        } else {
                            let slice = Array(store.filteredPapers.prefix(visibleLimit))
                            ForEach(slice) { paper in
                                macPaperCard(paper)
                            }

                            let remaining = max(0, store.filteredPapers.count - slice.count)
                            if remaining > 0 {
                                Button {
                                    visibleLimit += 40
                                } label: {
                                    HStack(spacing: 6) {
                                        Spacer()
                                        Text("해설 더 보기")
                                            .font(.system(size: 13, weight: .heavy))
                                        Text("+\(min(40, remaining)) · 남은 \(remaining)편")
                                            .font(.system(size: 11, weight: .semibold, design: .monospaced))
                                            .opacity(0.75)
                                        Spacer()
                                    }
                                    .padding(.vertical, 11)
                                    .background(palette.yellow)
                                    .foregroundStyle(palette.onAccent)
                                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                                    .overlay(RoundedRectangle(cornerRadius: 12, style: .continuous).stroke(palette.strongBorder, lineWidth: 1.2))
                                }
                                .buttonStyle(.plain)
                                .padding(.top, 2)
                            }
                        }
                    }
                    .padding(12)
                }
                .onChange(of: store.activeTopic) { _, _ in
                    proxy.scrollTo("MAC_DESK_TOP", anchor: .top)
                }
            }
        }
        .background(palette.paper)
    }

    private var macTrendingStrip: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 4) {
                Image(systemName: "flame.fill")
                    .foregroundStyle(.orange)
                    .font(.system(size: 10.5))
                Text("HF DAILY TRENDING")
                    .font(.system(size: 10, weight: .bold, design: .monospaced))
                    .foregroundStyle(palette.muted)
            }
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 6) {
                    ForEach(store.trending.prefix(8)) { item in
                        Button {
                            NSWorkspace.shared.open(item.url)
                        } label: {
                            HStack(spacing: 5) {
                                Text(item.title)
                                    .lineLimit(1)
                                    .font(.system(size: 11, weight: .semibold))
                                Image(systemName: "arrow.up.right")
                                    .font(.system(size: 9, weight: .bold))
                                    .foregroundStyle(palette.muted)
                            }
                            .frame(maxWidth: 210)
                            .padding(.horizontal, 10)
                            .padding(.vertical, 6)
                            .background(palette.card)
                            .foregroundStyle(palette.ink)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
        .padding(.bottom, 2)
    }

    private func macPaperCard(_ paper: PaperMetadata) -> some View {
        let selected = store.macSelectedPaper?.id == paper.id
        let isBookmarked = store.bookmarkedIds.contains(paper.id)
        let isRead = store.readIds.contains(paper.id)

        return ZStack(alignment: .topTrailing) {
            Button {
                store.macSelectedPaper = paper
            } label: {
                VStack(alignment: .leading, spacing: 7) {
                    HStack(spacing: 5) {
                        Text("#\(paper.shortCode)")
                            .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                            .foregroundStyle(palette.indigo)
                        Text("·")
                            .foregroundStyle(palette.muted)
                        Text(paper.published)
                            .font(.system(size: 10.5, design: .monospaced))
                            .foregroundStyle(palette.muted)
                        if isRead {
                            Text("읽음")
                                .font(.system(size: 9.5, weight: .bold))
                                .padding(.horizontal, 5)
                                .padding(.vertical, 1.5)
                                .background(palette.elevated)
                                .clipShape(Capsule())
                                .foregroundStyle(palette.muted)
                        }
                        Spacer(minLength: 28)
                    }

                    HStack(spacing: 5) {
                        ForEach(paper.tags.prefix(2), id: \.self) { tag in
                            Text(tag)
                                .font(.system(size: 10, weight: .bold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2.5)
                                .background(palette.yellow)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                        }
                        if let inst = paper.institution, !inst.isEmpty {
                            Text("🏛 \(inst)")
                                .font(.system(size: 10, weight: .bold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2.5)
                                .background(palette.blue)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                                .lineLimit(1)
                        }
                        if paper.githubURL != nil {
                            Text("🐙 코드")
                                .font(.system(size: 10, weight: .bold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2.5)
                                .background(palette.mint)
                                .foregroundStyle(palette.onAccent)
                                .clipShape(Capsule())
                        }
                    }

                    Text(paper.koreanTitle)
                        .font(.system(size: 14.5, weight: .heavy))
                        .tracking(-0.2)
                        .foregroundStyle(palette.ink)
                        .multilineTextAlignment(.leading)
                        .fixedSize(horizontal: false, vertical: true)

                    let summary = paper.summary(for: store.roleLens)
                    if !summary.isEmpty && summary != paper.koreanTitle {
                        Text(summary)
                            .font(.system(size: 12))
                            .foregroundStyle(palette.muted)
                            .lineSpacing(2.5)
                            .lineLimit(2)
                    }

                    HStack {
                        Text(paper.authors.isEmpty ? "arXiv 연구팀" : paper.authors.prefix(2).joined(separator: ", "))
                            .font(.system(size: 11))
                            .foregroundStyle(palette.muted)
                            .lineLimit(1)
                        Spacer()
                        Text("약 \(paper.readingMinutes)분")
                            .font(.system(size: 11, weight: .bold))
                            .foregroundStyle(palette.ink.opacity(0.8))
                    }
                }
                .padding(13)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(selected ? palette.card : palette.card.opacity(0.82))
                .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
                .overlay(
                    RoundedRectangle(cornerRadius: 14, style: .continuous)
                        .stroke(selected ? palette.indigo : palette.border, lineWidth: selected ? 2.0 : 1.0)
                )
                .shadow(color: selected ? palette.indigo.opacity(0.14) : palette.shadow, radius: selected ? 10 : 5, y: 2)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .contextMenu {
                Button {
                    store.toggleBookmark(paper)
                } label: {
                    Label(isBookmarked ? "북마크 해제" : "북마크 & 오프라인 저장", systemImage: isBookmarked ? "bookmark.slash" : "bookmark")
                }
                if let pdf = paper.arxivPDFURL {
                    Button {
                        NSWorkspace.shared.open(pdf)
                    } label: {
                        Label("arXiv 원문 PDF 열기", systemImage: "doc.richtext")
                    }
                }
                if let gh = paper.githubURL {
                    Button {
                        NSWorkspace.shared.open(gh)
                    } label: {
                        Label("GitHub 공식 코드 열기", systemImage: "chevron.left.forwardslash.chevron.right")
                    }
                }
                Button {
                    NSWorkspace.shared.open(paper.webURL)
                } label: {
                    Label("웹 브라우저에서 열기", systemImage: "safari")
                }
                Divider()
                Button {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(paper.webURL.absoluteString, forType: .string)
                } label: {
                    Label("링크 복사", systemImage: "doc.on.doc")
                }
            }

            Button {
                store.toggleBookmark(paper)
            } label: {
                Image(systemName: isBookmarked ? "bookmark.fill" : "bookmark")
                    .font(.system(size: 12.5, weight: .semibold))
                    .foregroundStyle(isBookmarked ? palette.coral : palette.muted)
                    .frame(width: 30, height: 30)
                    .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .padding(.top, 6)
            .padding(.trailing, 6)
        }
    }

    // MARK: - Right Live Side-by-Side Reader

    @ViewBuilder
    private var readerColumn: some View {
        if let selected = store.macSelectedPaper {
            PaperDetailView(
                paper: selected,
                showBackButton: false,
                onSelectRelated: { next in
                    store.macSelectedPaper = next
                }
            )
        } else {
            VStack(spacing: 14) {
                BrandWordmark(palette: palette)
                Text("왼쪽 목록에서 논문을 선택하면\n한국어 구조화 해설과 음성 브리핑이 바로 열립니다.")
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
                    .multilineTextAlignment(.center)
                    .lineSpacing(4)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(palette.paper)
        }
    }
}
#endif
