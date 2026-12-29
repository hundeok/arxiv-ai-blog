import AVFoundation
import SwiftUI

@MainActor
private final class PaperSpeechPlayer: NSObject, ObservableObject, AVSpeechSynthesizerDelegate {
    @Published var isSpeaking = false
    private let synthesizer = AVSpeechSynthesizer()
    private var remainingUtterances = 0

    override init() {
        super.init()
        synthesizer.delegate = self
    }

    private func bestKoreanVoice() -> AVSpeechSynthesisVoice? {
        let koVoices = AVSpeechSynthesisVoice.speechVoices().filter { $0.language.lowercased().hasPrefix("ko") }
        if let premium = koVoices.first(where: { $0.quality == .premium }) { return premium }
        if let enhanced = koVoices.first(where: { $0.quality == .enhanced }) { return enhanced }
        return AVSpeechSynthesisVoice(language: "ko-KR")
    }

    private func cleanForSpeech(_ raw: String) -> String {
        var s = raw
        s = s.replacingOccurrences(of: #"https?://\S+"#, with: " ", options: .regularExpression)
        s = s.replacingOccurrences(of: #"\[([^\]]+)\]\([^)]*\)"#, with: "$1", options: .regularExpression)
        s = s.replacingOccurrences(of: #"\$\$[\s\S]*?\$\$|\$[^$\n]+\$"#, with: " ", options: .regularExpression)
        s = s.replacingOccurrences(of: #"[*_~#`>]"#, with: "", options: .regularExpression)
        s = s.replacingOccurrences(of: #"^\s*(?:[-•+]|\d+\.)\s+"#, with: "", options: .regularExpression)
        // Strip emoji/symbol clusters so TTS never vocalizes icons
        s = String(s.unicodeScalars.filter { scalar in
            !(0x1F300...0x1FAFF).contains(scalar.value) && !(0x2600...0x27BF).contains(scalar.value)
        })
        return s.replacingOccurrences(of: #"\s+"#, with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespacesAndNewlines)
    }

    func toggle(title: String, sections: [PaperSection], fallbackSummary: String) {
        if isSpeaking {
            stop()
            return
        }
        synthesizer.stopSpeaking(at: .immediate)
        let voice = bestKoreanVoice()
        var queue: [(text: String, preDelay: TimeInterval, postDelay: TimeInterval)] = []

        let cleanTitle = cleanForSpeech(title)
        if !cleanTitle.isEmpty {
            queue.append((cleanTitle, 0.05, 0.42))
        }

        if sections.isEmpty {
            let cleanFallback = cleanForSpeech(fallbackSummary)
            if !cleanFallback.isEmpty { queue.append((cleanFallback, 0.1, 0.1)) }
        } else {
            for sec in sections {
                let heading = cleanForSpeech(sec.heading)
                if heading.contains("관련 문서") || heading.contains("AI 패널") { continue }
                if !heading.isEmpty {
                    queue.append((heading, 0.24, 0.22))
                }
                for block in sec.blocks {
                    let body = cleanForSpeech(block)
                    if body.count >= 4 {
                        queue.append((body, 0.06, 0.14))
                    }
                }
            }
        }

        guard !queue.isEmpty else { return }
        #if os(iOS)
        // Use .playback audio session so audio briefings play even when the iPhone side mute switch is on
        let session = AVAudioSession.sharedInstance()
        try? session.setCategory(.playback, mode: .spokenAudio, options: [.duckOthers])
        try? session.setActive(true)
        #endif

        remainingUtterances = queue.count
        isSpeaking = true

        for item in queue {
            let utter = AVSpeechUtterance(string: item.text)
            utter.voice = voice
            utter.rate = AVSpeechUtteranceDefaultSpeechRate * 1.02
            utter.preUtteranceDelay = item.preDelay
            utter.postUtteranceDelay = item.postDelay
            synthesizer.speak(utter)
        }
    }

    func stop() {
        remainingUtterances = 0
        synthesizer.stopSpeaking(at: .immediate)
        isSpeaking = false
        #if os(iOS)
        try? AVAudioSession.sharedInstance().setActive(false, options: [.notifyOthersOnDeactivation])
        #endif
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance) {
        Task { @MainActor in
            self.remainingUtterances = max(0, self.remainingUtterances - 1)
            if self.remainingUtterances == 0 {
                self.isSpeaking = false
                #if os(iOS)
                try? AVAudioSession.sharedInstance().setActive(false, options: [.notifyOthersOnDeactivation])
                #endif
            }
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance) {
        Task { @MainActor in
            self.remainingUtterances = 0
            self.isSpeaking = false
        }
    }
}

struct PaperDetailView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.dismiss) private var dismiss

    let paper: PaperMetadata
    var showBackButton: Bool = true
    var onSelectRelated: ((PaperMetadata) -> Void)? = nil

    @State private var article: PaperArticle?
    @State private var isLoading = true
    @State private var loadError: String?
    @State private var safariItem: IdentifiableURL?
    @State private var bookmarkTick = 0
    @StateObject private var speech = PaperSpeechPlayer()

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        ZStack(alignment: .top) {
            palette.paper.ignoresSafeArea()

            VStack(spacing: 0) {
                readerTopBar

                Rectangle()
                    .fill(palette.subtleBorder)
                    .frame(height: 0.8)

                ScrollView {
                    VStack(alignment: .leading, spacing: 16) {
                        metaHeader

                        if let figURL = paper.figureURL {
                            paperFigureCard(figURL)
                        }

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
                    .padding(.vertical, 16)
                    .readableContainer()
                }
            }
        }
        .hideNavBarOnIOS()
        .sheet(item: $safariItem) { item in
            SafariSheet(url: item.url).ignoresSafeArea()
        }
        .onAppear {
            if showBackButton {
                store.readerDepth += 1
            }
        }
        .onDisappear {
            speech.stop()
            if showBackButton {
                store.readerDepth = max(0, store.readerDepth - 1)
            }
        }
        .task(id: paper.id) {
            speech.stop()
            await load()
        }
    }

    private var readerTopBar: some View {
        let isBookmarked = store.bookmarkedIds.contains(paper.id)
        return HStack(spacing: 10) {
            if showBackButton {
                Button {
                    DeskHaptics.soft()
                    dismiss()
                } label: {
                    HStack(spacing: 5) {
                        Image(systemName: "chevron.left")
                            .font(.system(size: 14, weight: .bold))
                        Text("목록")
                            .font(.subheadline.weight(.bold))
                    }
                    .foregroundStyle(palette.ink)
                    .padding(.horizontal, 12)
                    .padding(.vertical, 8)
                    .background(palette.card)
                    .clipShape(Capsule())
                    .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                }
                .buttonStyle(BouncyPressStyle(scale: 0.94, haptic: false))
            } else {
                HStack(spacing: 6) {
                    Text("#\(paper.shortCode)")
                        .font(.system(size: 12, weight: .bold, design: .monospaced))
                        .foregroundStyle(palette.indigo)
                    Text("·")
                        .foregroundStyle(palette.muted)
                    Text(paper.published)
                        .font(.system(size: 12, design: .monospaced))
                        .foregroundStyle(palette.muted)
                }
                .padding(.horizontal, 12)
                .padding(.vertical, 7)
                .background(palette.card)
                .clipShape(Capsule())
                .overlay(Capsule().stroke(palette.border, lineWidth: 1))
            }

            Spacer()

            Button {
                DeskHaptics.soft()
                speech.toggle(
                    title: article?.title ?? paper.koreanTitle,
                    sections: article?.sections ?? [],
                    fallbackSummary: paper.koreanSubtitle
                )
            } label: {
                Image(systemName: speech.isSpeaking ? "stop.fill" : "speaker.wave.2.fill")
                    .font(.system(size: 13.5, weight: .bold))
                    .foregroundStyle(speech.isSpeaking ? palette.onAccent : palette.ink)
                    .frame(width: 36, height: 36)
                    .background(speech.isSpeaking ? palette.coral : palette.card)
                    .clipShape(Circle())
                    .overlay(Circle().stroke(palette.border, lineWidth: 1))
            }
            .buttonStyle(BouncyPressStyle(scale: 0.90, haptic: false))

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
                        DeskExternalLink.open(pdf, sheet: $safariItem)
                    } label: {
                        Label("원문 PDF 보기", systemImage: "doc.richtext")
                    }
                }
                Button {
                    DeskExternalLink.open(paper.webURL, sheet: $safariItem)
                } label: {
                    Label("웹에서 열기", systemImage: "safari")
                }
            } label: {
                Image(systemName: "textformat.size")
                    .font(.system(size: 14, weight: .bold))
                    .foregroundStyle(palette.ink)
                    .frame(width: 36, height: 36)
                    .background(palette.card)
                    .clipShape(Circle())
                    .overlay(Circle().stroke(palette.border, lineWidth: 1))
            }
            #if os(macOS)
            .menuStyle(.borderlessButton)
            .menuIndicator(.hidden)
            .fixedSize()
            #endif

            Button {
                bookmarkTick += 1
                DeskHaptics.medium()
                withAnimation(DeskMotion.bouncy) {
                    store.toggleBookmark(paper)
                }
            } label: {
                Image(systemName: isBookmarked ? "bookmark.fill" : "bookmark")
                    .font(.system(size: 14, weight: .bold))
                    .symbolEffect(.bounce, value: bookmarkTick)
                    .foregroundStyle(isBookmarked ? palette.coral : palette.ink)
                    .frame(width: 36, height: 36)
                    .background(palette.card)
                    .clipShape(Circle())
                    .overlay(Circle().stroke(palette.border, lineWidth: 1))
            }
            .buttonStyle(BouncyPressStyle(scale: 0.90, haptic: false))

            ShareLink(item: paper.webURL) {
                Image(systemName: "square.and.arrow.up")
                    .font(.system(size: 14, weight: .bold))
                    .foregroundStyle(palette.ink)
                    .frame(width: 36, height: 36)
                    .background(palette.card)
                    .clipShape(Circle())
                    .overlay(Circle().stroke(palette.border, lineWidth: 1))
            }
            .buttonStyle(.plain)
        }
        .padding(.horizontal, 16)
        .padding(.vertical, 10)
        .background(palette.paper.opacity(0.96))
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
        VStack(alignment: .leading, spacing: 11) {
            HStack(spacing: 6) {
                ForEach(paper.tags, id: \.self) { tag in
                    Text(tag)
                        .font(.system(size: 11, weight: .bold))
                        .padding(.horizontal, 9)
                        .padding(.vertical, 4)
                        .background(palette.yellow)
                        .foregroundStyle(palette.onAccent)
                        .clipShape(Capsule())
                }
                Spacer()
                if store.isCachedOffline(paper) {
                    Label("오프라인", systemImage: "arrow.down.circle.fill")
                        .font(.caption2.weight(.bold))
                        .foregroundStyle(palette.healthy)
                }
            }

            Text(article?.title ?? paper.koreanTitle)
                .font(.system(size: 22, weight: .heavy))
                .tracking(-0.5)
                .foregroundStyle(palette.ink)
                .fixedSize(horizontal: false, vertical: true)

            Text(article?.originalTitle ?? paper.originalTitle)
                .font(.footnote)
                .foregroundStyle(palette.muted)

            HStack(spacing: 12) {
                Label(paper.published, systemImage: "calendar")
                Label("약 \(paper.readingMinutes)분", systemImage: "clock")
                if let inst = paper.institution, !inst.isEmpty {
                    Label(inst, systemImage: "building.columns")
                        .lineLimit(1)
                }
            }
            .font(.system(.caption2, design: .monospaced))
            .foregroundStyle(palette.muted)

            if let githubURL = paper.githubURL {
                Button {
                    DeskExternalLink.open(githubURL, sheet: $safariItem)
                } label: {
                    HStack {
                        Text("🐙 GitHub 공식 코드 보기")
                            .font(.subheadline.weight(.heavy))
                        Spacer()
                        Image(systemName: "arrow.up.right")
                            .font(.caption.weight(.bold))
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 11)
                    .background(palette.mint)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .overlay(
                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .stroke(palette.strongBorder, lineWidth: 1.2)
                    )
                }
                .buttonStyle(BouncyPressStyle(scale: 0.97))
            }

            if let pdf = article?.pdfURL ?? paper.arxivPDFURL {
                Button {
                    DeskExternalLink.open(pdf, sheet: $safariItem)
                } label: {
                    HStack {
                        Image(systemName: "doc.richtext.fill")
                        Text("arXiv 원문 PDF 바로 보기")
                            .font(.subheadline.weight(.heavy))
                        Spacer()
                        Image(systemName: "arrow.up.right")
                            .font(.caption.weight(.bold))
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 12)
                    .background(palette.yellow)
                    .foregroundStyle(palette.onAccent)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    .overlay(
                        RoundedRectangle(cornerRadius: 12, style: .continuous)
                            .stroke(palette.strongBorder, lineWidth: 1.3)
                    )
                }
                .buttonStyle(BouncyPressStyle(scale: 0.97))
                .padding(.top, 2)
            }
        }
        .padding(18)
        .editorialCard(palette)
    }

    @ViewBuilder
    private func paperFigureCard(_ url: URL) -> some View {
        AsyncImage(url: url) { phase in
            switch phase {
            case .success(let image):
                VStack(alignment: .leading, spacing: 10) {
                    HStack {
                        Text("📐 PAPER ARCHITECTURE · ARXIV FIGURE")
                            .font(.system(.caption2, design: .monospaced).weight(.bold))
                            .foregroundStyle(palette.indigo)
                        Spacer()
                        Button {
                            DeskExternalLink.open(url, sheet: $safariItem)
                        } label: {
                            Label("원본 확대", systemImage: "arrow.up.right.square")
                                .font(.caption2.weight(.bold))
                                .foregroundStyle(palette.muted)
                        }
                        .buttonStyle(.plain)
                    }
                    image
                        .resizable()
                        .scaledToFit()
                        .frame(maxWidth: .infinity, maxHeight: 340)
                        .padding(10)
                        .background(Color.white)
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                        .overlay(
                            RoundedRectangle(cornerRadius: 12, style: .continuous)
                                .stroke(palette.subtleBorder, lineWidth: 1)
                        )
                }
                .padding(14)
                .editorialCard(palette)
            case .empty:
                EmptyView()
            case .failure:
                EmptyView()
            @unknown default:
                EmptyView()
            }
        }
    }

    @ViewBuilder
    private func articleContent(_ article: PaperArticle) -> some View {
        ForEach(article.sections) { section in
            VStack(alignment: .leading, spacing: 11) {
                Text(section.heading)
                    .font(.headline.weight(.heavy))
                    .foregroundStyle(palette.ink)

                ForEach(Array(section.blocks.enumerated()), id: \.offset) { _, block in
                    markdownBlockView(block)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding(18)
            .editorialCard(palette)
        }

        if !article.relatedLinks.isEmpty {
            VStack(alignment: .leading, spacing: 10) {
                Text("🔗 함께 읽어볼 만한 관련 문서")
                    .font(.headline.weight(.bold))
                    .foregroundStyle(palette.ink)
                ForEach(article.relatedLinks) { link in
                    Button {
                        DeskExternalLink.open(link.url, sheet: $safariItem)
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
                        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                    }
                    .buttonStyle(.plain)
                }
            }
            .padding(18)
            .editorialCard(palette)
        }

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
                    if let onSelectRelated {
                        Button {
                            onSelectRelated(rel)
                        } label: {
                            relatedPaperRowLabel(rel)
                        }
                        .buttonStyle(.plain)
                    } else {
                        NavigationLink(value: rel) {
                            relatedPaperRowLabel(rel)
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
            .padding(18)
            .editorialCard(palette, background: palette.mint)
        }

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
                                .lineSpacing(4.5)
                        }
                    }
                    .padding(13)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .background(palette.elevated)
                    .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
                }
            }
            .padding(18)
            .editorialCard(palette)
        }
    }

    private func relatedPaperRowLabel(_ rel: PaperMetadata) -> some View {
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
        .clipShape(RoundedRectangle(cornerRadius: 12, style: .continuous))
    }

    @ViewBuilder
    private func markdownBlockView(_ block: String) -> some View {
        if block.hasPrefix("### ") || block.hasPrefix("#### ") {
            let cleanHeading = cleanInlineMath(
                block.replacingOccurrences(of: #"^#{3,4}\s+"#, with: "", options: .regularExpression)
            )
            Text(cleanHeading)
                .font(.system(size: store.readerFontSize + 1, weight: .bold))
                .foregroundStyle(palette.ink)
                .padding(.top, 4)
        } else if let numMatch = block.range(of: #"^\d+\.\s+"#, options: .regularExpression) {
            let prefix = String(block[numMatch]).trimmingCharacters(in: .whitespaces)
            let bodyText = cleanInlineMath(String(block[numMatch.upperBound...]).trimmingCharacters(in: .whitespaces))
            let attributed = (try? AttributedString(markdown: bodyText, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(bodyText)
            HStack(alignment: .top, spacing: 8) {
                Text(prefix)
                    .font(.system(size: max(12, store.readerFontSize - 1), weight: .bold, design: .monospaced))
                    .foregroundStyle(palette.indigo)
                    .frame(minWidth: 22, alignment: .leading)
                Text(attributed)
                    .font(.system(size: store.readerFontSize))
                    .foregroundStyle(palette.ink.opacity(0.92))
                    .lineSpacing(5.5)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else if block.hasPrefix("* ") || block.hasPrefix("- ") || block.hasPrefix("• ") {
            let cleanText = cleanInlineMath(String(block.dropFirst(2)).trimmingCharacters(in: .whitespaces))
            let attributed = (try? AttributedString(markdown: cleanText, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(cleanText)
            HStack(alignment: .top, spacing: 8) {
                Text("•")
                    .font(.system(size: store.readerFontSize, weight: .bold))
                    .foregroundStyle(palette.coral)
                Text(attributed)
                    .font(.system(size: store.readerFontSize))
                    .foregroundStyle(palette.ink.opacity(0.92))
                    .lineSpacing(5.5)
                    .fixedSize(horizontal: false, vertical: true)
            }
        } else {
            let cleanText = cleanInlineMath(block)
            let attributed = (try? AttributedString(markdown: cleanText, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(cleanText)
            Text(attributed)
                .font(.system(size: store.readerFontSize))
                .foregroundStyle(palette.ink.opacity(0.92))
                .lineSpacing(6)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func cleanInlineMath(_ input: String) -> String {
        guard input.contains("$") || input.contains("\\") else { return input }
        var s = input
        // Unwrap common LaTeX wrappers like \text{...}, \mathbf{...}, \mathrm{...}
        s = s.replacingOccurrences(of: #"\\(?:text|mathbf|mathrm|mathcal|mathbb|operatorname)\{([^}]*)\}"#, with: "$1", options: .regularExpression)
        let replacements: [(String, String)] = [
            ("\\times", "×"), ("\\cdot", "·"), ("\\approx", "≈"), ("\\leq", "≤"), ("\\le", "≤"),
            ("\\geq", "≥"), ("\\ge", "≥"), ("\\neq", "≠"), ("\\pm", "±"), ("\\infty", "∞"),
            ("\\rightarrow", "→"), ("\\to", "→"), ("\\leftarrow", "←"), ("\\Rightarrow", "⇒"),
            ("\\alpha", "α"), ("\\beta", "β"), ("\\gamma", "γ"), ("\\delta", "δ"),
            ("\\epsilon", "ε"), ("\\theta", "θ"), ("\\lambda", "λ"), ("\\mu", "μ"),
            ("\\pi", "π"), ("\\sigma", "σ"), ("\\tau", "τ"), ("\\phi", "φ"), ("\\omega", "ω"),
            ("\\Delta", "Δ"), ("\\Sigma", "Σ"), ("\\Omega", "Ω"), ("\\%", "%"),
        ]
        for (latex, sym) in replacements {
            s = s.replacingOccurrences(of: latex, with: sym)
        }
        s = s.replacingOccurrences(of: "$$", with: "")
        // Strip inline $...$ delimiters while keeping literal currency amounts ($0.50) intact
        s = s.replacingOccurrences(of: #"\$([^$\n]+?)\$"#, with: "$1", options: .regularExpression)
        return s
    }
}
