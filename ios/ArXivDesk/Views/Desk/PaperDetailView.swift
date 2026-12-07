import SwiftUI

struct PaperDetailView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    let paper: PaperMetadata

    @State private var article: PaperArticle?
    @State private var isLoading = true
    @State private var loadError: String?
    @State private var safariItem: IdentifiableURL?

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        ZStack {
            palette.paper.ignoresSafeArea()

            ScrollView {
                VStack(alignment: .leading, spacing: 18) {
                    metaHeader

                    if isLoading {
                        VStack(spacing: 12) {
                            ProgressView()
                            Text("논문 해설을 펼치는 중입니다…")
                                .font(.subheadline)
                                .foregroundStyle(palette.muted)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 56)
                        .editorialCard(palette)
                    } else if let loadError {
                        VStack(spacing: 12) {
                            Text(loadError)
                                .font(.subheadline)
                                .foregroundStyle(palette.coral)
                            Button("다시 불러오기") {
                                Task { await load() }
                            }
                            .buttonStyle(.borderedProminent)
                        }
                        .frame(maxWidth: .infinity)
                        .padding(24)
                        .editorialCard(palette)
                    } else if let article {
                        articleContent(article)
                    }
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 14)
            }
        }
        .navigationTitle("논문 해설")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItemGroup(placement: .topBarTrailing) {
                Menu {
                    Button("글자 작게 (A-)") {
                        store.readerFontSize = max(13, store.readerFontSize - 1)
                    }
                    Button("글자 크게 (A+)") {
                        store.readerFontSize = min(22, store.readerFontSize + 1)
                    }
                    Divider()
                    if let pdf = article?.pdfURL ?? paper.arxivPDFURL {
                        Button {
                            safariItem = IdentifiableURL(url: pdf)
                        } label: {
                            Label("원문 PDF 보기", systemImage: "doc.richtext")
                        }
                    }
                    Button {
                        safariItem = IdentifiableURL(url: paper.webURL)
                    } label: {
                        Label("웹에서 열기", systemImage: "safari")
                    }
                } label: {
                    Image(systemName: "textformat.size")
                }

                Button {
                    UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                    store.toggleBookmark(paper)
                } label: {
                    Image(systemName: store.bookmarkedIds.contains(paper.id) ? "bookmark.fill" : "bookmark")
                        .foregroundStyle(store.bookmarkedIds.contains(paper.id) ? palette.coral : palette.ink)
                }

                ShareLink(item: paper.webURL) {
                    Image(systemName: "square.and.arrow.up")
                }
            }
        }
        .sheet(item: $safariItem) { item in
            SafariSheet(url: item.url).ignoresSafeArea()
        }
        .task(id: paper.id) {
            await load()
        }
    }

    private func load() async {
        isLoading = true
        loadError = nil
        do {
            article = try await store.loadArticle(for: paper)
        } catch {
            loadError = "본문을 불러오지 못했습니다: \(error.localizedDescription)"
        }
        isLoading = false
    }

    private var metaHeader: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 6) {
                ForEach(paper.tags, id: \.self) { tag in
                    Text(tag)
                        .font(.caption2.weight(.bold))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 4)
                        .background(palette.yellow)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(RoundedRectangle(cornerRadius: 6, style: .continuous))
                }
                Spacer()
                if store.isCachedOffline(paper) {
                    Label("오프라인", systemImage: "arrow.down.circle.fill")
                        .font(.caption2.weight(.semibold))
                        .foregroundStyle(palette.healthy)
                }
            }

            Text(article?.title ?? paper.koreanTitle)
                .font(.title2.weight(.heavy))
                .foregroundStyle(palette.ink)
                .fixedSize(horizontal: false, vertical: true)

            Text(article?.originalTitle ?? paper.originalTitle)
                .font(.footnote)
                .foregroundStyle(palette.muted)

            HStack(spacing: 12) {
                Label(paper.published, systemImage: "calendar")
                Label("약 \(paper.readingMinutes)분", systemImage: "clock")
                if let q = paper.quality {
                    Label("품질 \(q.score)점", systemImage: "checkmark.seal.fill")
                }
            }
            .font(.system(.caption2, design: .monospaced))
            .foregroundStyle(palette.muted)

            if let pdf = article?.pdfURL ?? paper.arxivPDFURL {
                Button {
                    safariItem = IdentifiableURL(url: pdf)
                } label: {
                    HStack {
                        Image(systemName: "doc.richtext.fill")
                        Text("arXiv 원문 PDF 바로 보기")
                            .font(.subheadline.weight(.bold))
                        Spacer()
                        Image(systemName: "arrow.up.right")
                            .font(.caption)
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 11)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    .overlay(
                        RoundedRectangle(cornerRadius: 10, style: .continuous)
                            .stroke(palette.border, lineWidth: 1.2)
                    )
                }
                .padding(.top, 4)
            }
        }
        .padding(16)
        .editorialCard(palette)
    }

    @ViewBuilder
    private func articleContent(_ article: PaperArticle) -> some View {
        // Structured H2 sections
        ForEach(article.sections) { section in
            VStack(alignment: .leading, spacing: 10) {
                Text(section.heading)
                    .font(.headline.weight(.heavy))
                    .foregroundStyle(palette.ink)

                ForEach(Array(section.blocks.enumerated()), id: \.offset) { _, block in
                    markdownBlockView(block)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(16)
            .editorialCard(palette)
        }

        // External related links
        if !article.relatedLinks.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("🔗 함께 읽어볼 만한 관련 문서")
                    .font(.headline.weight(.bold))
                    .foregroundStyle(palette.ink)
                ForEach(article.relatedLinks) { link in
                    Button {
                        safariItem = IdentifiableURL(url: link.url)
                    } label: {
                        HStack {
                            Text(link.title)
                                .font(.subheadline.weight(.medium))
                                .multilineTextAlignment(.leading)
                                .foregroundStyle(palette.ink)
                            Spacer()
                            Image(systemName: "arrow.up.right")
                                .font(.caption)
                                .foregroundStyle(palette.muted)
                        }
                        .padding(12)
                        .background(palette.elevated)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }
                }
            }
            .padding(16)
            .editorialCard(palette)
        }

        // Related archive papers
        let related = store.relatedPapers(for: paper)
        if !related.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("KEEP EXPLORING")
                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                    .foregroundStyle(palette.onAccent.opacity(0.75))
                Text("함께 읽을 연구")
                    .font(.headline.weight(.heavy))
                    .foregroundStyle(palette.onAccent)
                ForEach(related) { rel in
                    NavigationLink(value: rel) {
                        HStack {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(rel.tags.prefix(2).joined(separator: " · "))
                                    .font(.system(.caption2, design: .monospaced).weight(.bold))
                                    .foregroundStyle(palette.muted)
                                Text(rel.koreanTitle)
                                    .font(.subheadline.weight(.bold))
                                    .foregroundStyle(palette.ink)
                                    .multilineTextAlignment(.leading)
                            }
                            Spacer()
                            Image(systemName: "chevron.right")
                                .font(.caption)
                                .foregroundStyle(palette.muted)
                        }
                        .padding(12)
                        .background(palette.card)
                        .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(16)
            .editorialCard(palette, background: palette.mint)
        }

        // AI Expert Panel Discussion
        if !article.aiComments.isEmpty {
            VStack(alignment: .leading, spacing: 14) {
                Text("AI 전문가 패널 토론")
                    .font(.headline.weight(.heavy))
                    .foregroundStyle(palette.ink)

                ForEach(article.aiComments) { comment in
                    HStack(alignment: .top, spacing: 12) {
                        Text(comment.avatar)
                            .font(.title2)
                        VStack(alignment: .leading, spacing: 4) {
                            HStack(spacing: 6) {
                                Text(comment.author)
                                    .font(.subheadline.weight(.bold))
                                    .foregroundStyle(palette.ink)
                                Text(comment.role)
                                    .font(.system(.caption2, design: .monospaced))
                                    .foregroundStyle(palette.muted)
                            }
                            Text(comment.content)
                                .font(.system(size: max(13, store.readerFontSize - 1)))
                                .foregroundStyle(palette.ink.opacity(0.9))
                                .lineSpacing(4)
                        }
                    }
                    .padding(12)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(palette.elevated)
                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                }
            }
            .padding(16)
            .editorialCard(palette)
        }
    }

    @ViewBuilder
    private func markdownBlockView(_ block: String) -> some View {
        let isBullet = block.hasPrefix("* ") || block.hasPrefix("- ") || block.hasPrefix("• ")
        let cleanText: String = {
            if isBullet {
                return String(block.dropFirst(2)).trimmingCharacters(in: .whitespaces)
            }
            return block
        }()
        let attributed = (try? AttributedString(markdown: cleanText, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(cleanText)

        if isBullet {
            HStack(alignment: .top, spacing: 8) {
                Text("•")
                    .font(.system(size: store.readerFontSize, weight: .bold))
                    .foregroundStyle(palette.coral)
                Text(attributed)
                    .font(.system(size: store.readerFontSize))
                    .foregroundStyle(palette.ink.opacity(0.92))
                    .lineSpacing(5)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else {
            Text(attributed)
                .font(.system(size: store.readerFontSize))
                .foregroundStyle(palette.ink.opacity(0.92))
                .lineSpacing(6)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}
