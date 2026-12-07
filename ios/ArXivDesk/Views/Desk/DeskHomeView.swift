import SwiftUI

struct DeskHomeView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var visibleLimit = 30
    @State private var safariItem: IdentifiableURL?

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                ScrollView {
                    LazyVStack(alignment: .leading, spacing: 14) {
                        headerBanner
                        if !store.trending.isEmpty {
                            trendingStrip
                        }
                        topicFilterBar

                        if let err = store.errorMessage, store.papers.isEmpty {
                            errorBanner(err)
                        } else if store.filteredPapers.isEmpty {
                            emptyState
                        } else {
                            resultsHeader
                            let slice = Array(store.filteredPapers.prefix(visibleLimit))
                            ForEach(slice) { paper in
                                NavigationLink(value: paper) {
                                    PaperRowCard(paper: paper, palette: palette)
                                }
                                .buttonStyle(.plain)
                                .contextMenu {
                                    Button {
                                        store.toggleBookmark(paper)
                                    } label: {
                                        Label(
                                            store.bookmarkedIds.contains(paper.id) ? "북마크 해제" : "북마크 & 오프라인 저장",
                                            systemImage: store.bookmarkedIds.contains(paper.id) ? "bookmark.slash" : "bookmark"
                                        )
                                    }
                                    if let pdf = paper.arxivPDFURL {
                                        Button {
                                            safariItem = IdentifiableURL(url: pdf)
                                        } label: {
                                            Label("원문 PDF 보기", systemImage: "doc.richtext")
                                        }
                                    }
                                    ShareLink(item: paper.webURL) {
                                        Label("링크 공유", systemImage: "square.and.arrow.up")
                                    }
                                }
                            }

                            let remaining = max(0, store.filteredPapers.count - slice.count)
                            if remaining > 0 {
                                Button {
                                    visibleLimit += 30
                                } label: {
                                    HStack {
                                        Spacer()
                                        Text("해설 더 보기 (+\(min(30, remaining))편 · 남은 \(remaining)편)")
                                            .font(.subheadline.weight(.bold))
                                        Spacer()
                                    }
                                    .padding(.vertical, 14)
                                    .background(palette.yellow)
                                    .foregroundStyle(palette.onAccent)
                                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                                    .overlay(
                                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                                            .stroke(palette.border, lineWidth: 1.5)
                                    )
                                }
                                .padding(.top, 4)
                            }
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 12)
                }
                .refreshable {
                    await store.refreshAll()
                }
            }
            .navigationTitle("ArXiv Desk")
            .navigationBarTitleDisplayMode(.large)
            .searchable(text: $store.searchQuery, prompt: "제목, 저자, 주제, 영문 키워드 검색")
            .onChange(of: store.activeTopic) { _, _ in visibleLimit = 30 }
            .onChange(of: store.searchQuery) { _, _ in visibleLimit = 30 }
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
            .sheet(item: $safariItem) { item in
                SafariSheet(url: item.url).ignoresSafeArea()
            }
        }
    }

    // MARK: - Subviews

    private var headerBanner: some View {
        let run = store.status?.effectiveRun
        let healthy = (run?.health ?? "healthy") != "degraded"
        return VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 8) {
                Circle()
                    .fill(healthy ? palette.healthy : palette.coral)
                    .frame(width: 9, height: 9)
                Text(healthy ? "LIVE ARCHIVE · \(store.status?.scheduleHours ?? 6)H AUTO" : "발행 점검 필요")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.ink)
                Spacer()
                if let finished = run?.finishedAt {
                    Text(DeskDateFormat.relativeAgo(finished))
                        .font(.system(.caption2, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
            }

            HStack(spacing: 12) {
                statPill(value: "\(store.papers.count)", label: "누적 해설")
                statPill(value: "\(store.topicCounts.count)", label: "연구 축")
                statPill(value: "\(store.bookmarkedIds.count)", label: "북마크")
                if let avg = store.insights?.overview.averageQuality {
                    statPill(value: String(format: "%.0f점", avg), label: "평균 품질")
                }
            }
        }
        .padding(14)
        .editorialCard(palette)
    }

    private func statPill(value: String, label: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(value)
                .font(.system(.headline, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.ink)
            Text(label)
                .font(.caption2)
                .foregroundStyle(palette.muted)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private var trendingStrip: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack(spacing: 5) {
                Image(systemName: "flame.fill")
                    .foregroundStyle(.orange)
                    .font(.caption)
                Text("HUGGING FACE DAILY PAPERS")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.muted)
            }
            ScrollView(.horizontal, showsIndicators: false) {
                HStack(spacing: 8) {
                    ForEach(store.trending.prefix(10)) { item in
                        Button {
                            safariItem = IdentifiableURL(url: item.url)
                        } label: {
                            HStack(spacing: 5) {
                                Text(item.title)
                                    .lineLimit(1)
                                    .font(.caption.weight(.semibold))
                                Image(systemName: "arrow.up.right")
                                    .font(.caption2)
                            }
                            .frame(maxWidth: 230)
                            .padding(.horizontal, 10)
                            .padding(.vertical, 7)
                            .background(palette.elevated)
                            .foregroundStyle(palette.ink)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(palette.subtleBorder, lineWidth: 1))
                        }
                    }
                }
            }
        }
    }

    private var topicFilterBar: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                topicChip(title: "전체", count: store.papers.count)
                ForEach(store.topicCounts.prefix(10), id: \.topic) { item in
                    topicChip(title: item.topic, count: item.count)
                }
            }
            .padding(.vertical, 2)
        }
    }

    private func topicChip(title: String, count: Int) -> some View {
        let active = store.activeTopic == title
        return Button {
            UIImpactFeedbackGenerator(style: .light).impactOccurred()
            store.activeTopic = title
        } label: {
            HStack(spacing: 4) {
                Text(title)
                    .font(.caption.weight(.bold))
                Text("\(count)")
                    .font(.system(.caption2, design: .monospaced))
                    .opacity(0.75)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 7)
            .background(active ? palette.ink : palette.card)
            .foregroundStyle(active ? palette.paper : palette.ink)
            .clipShape(Capsule())
            .overlay(Capsule().stroke(palette.border, lineWidth: 1.2))
        }
    }

    private var resultsHeader: some View {
        HStack {
            Text(store.activeTopic == "전체" ? "최신 연구 해설" : "\(store.activeTopic) 연구")
                .font(.caption.weight(.bold))
                .foregroundStyle(palette.muted)
            Spacer()
            Text("\(store.filteredPapers.count)편")
                .font(.system(.caption, design: .monospaced).weight(.bold))
                .foregroundStyle(palette.muted)
        }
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
        VStack(spacing: 10) {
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

struct PaperRowCard: View {
    @EnvironmentObject private var store: DeskStore
    let paper: PaperMetadata
    let palette: DeskPalette

    var body: some View {
        let isBookmarked = store.bookmarkedIds.contains(paper.id)
        let isRead = store.readIds.contains(paper.id)

        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("#\(paper.shortCode)")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.scheme == .dark ? palette.yellow : Color(hex: 0x5949B4))
                Text("·")
                    .foregroundStyle(palette.muted)
                Text(paper.published)
                    .font(.system(.caption2, design: .monospaced))
                    .foregroundStyle(palette.muted)
                Spacer()
                if isRead {
                    Text("읽음")
                        .font(.system(size: 10, weight: .bold))
                        .padding(.horizontal, 6)
                        .padding(.vertical, 2)
                        .background(palette.subtleBorder)
                        .clipShape(Capsule())
                        .foregroundStyle(palette.muted)
                }
                if isBookmarked {
                    Image(systemName: "bookmark.fill")
                        .font(.caption)
                        .foregroundStyle(palette.coral)
                }
            }

            HStack(spacing: 6) {
                ForEach(paper.tags.prefix(3), id: \.self) { tag in
                    Text(tag)
                        .font(.caption2.weight(.bold))
                        .padding(.horizontal, 7)
                        .padding(.vertical, 3)
                        .background(palette.yellow)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
                }
            }

            Text(paper.koreanTitle)
                .font(.headline.weight(.bold))
                .foregroundStyle(palette.ink)
                .fixedSize(horizontal: false, vertical: true)

            if !paper.koreanSubtitle.isEmpty && paper.koreanSubtitle != paper.koreanTitle {
                Text(paper.koreanSubtitle)
                    .font(.subheadline)
                    .foregroundStyle(palette.muted)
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
                        .font(.caption2)
                }
                .font(.caption.weight(.bold))
                .foregroundStyle(palette.ink)
            }
            .padding(.top, 4)
        }
        .padding(15)
        .editorialCard(palette)
    }
}
