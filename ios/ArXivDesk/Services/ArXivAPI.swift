import Foundation

enum ArXivAPIError: LocalizedError {
    case invalidResponse(Int)
    case missingToken

    var errorDescription: String? {
        switch self {
        case .invalidResponse(let code):
            return "서버 응답 오류 (HTTP \(code))"
        case .missingToken:
            return "GitHub Personal Access Token이 설정되지 않았습니다."
        }
    }
}

actor ArXivAPI {
    static let shared = ArXivAPI()

    private let baseURL = URL(string: "https://arxiv-ai-blog.vercel.app/content")!
    private let repoOwner = "hundeok"
    private let repoName = "arxiv-ai-blog"

    private let session: URLSession = {
        let config = URLSessionConfiguration.default
        config.timeoutIntervalForRequest = 20
        config.requestCachePolicy = .reloadIgnoringLocalCacheData
        return URLSession(configuration: config)
    }()

    func fetchMetadata() async throws -> [PaperMetadata] {
        try await fetchJSON("metadata.json")
    }

    func fetchPipelineStatus() async throws -> PipelineStatus {
        try await fetchJSON("pipeline-status.json")
    }

    func fetchInsights() async throws -> InsightsData {
        try await fetchJSON("insights.json")
    }

    func fetchWeeklyBriefings() async throws -> WeeklyBriefingsResponse {
        try await fetchJSON("weekly-briefings.json")
    }

    func fetchPaperShowdowns() async throws -> PaperShowdownsResponse {
        try await fetchJSON("paper-showdowns.json")
    }

    func fetchResearchLab() async throws -> ResearchLabData {
        try await fetchJSON("research-lab.json")
    }

    func fetchDeepDossiers() async throws -> DeepDossiersResponse {
        try await fetchJSON("deep-dossiers.json")
    }

    func fetchPaperMarkdown(filename: String) async throws -> String {
        let url = baseURL.appendingPathComponent(filename)
        let (data, response) = try await session.data(from: url)
        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            throw ArXivAPIError.invalidResponse(http.statusCode)
        }
        return String(decoding: data, as: UTF8.self)
    }

    func fetchHFTrending() async -> [HFTrendingEntry] {
        guard let url = URL(string: "https://huggingface.co/api/daily_papers") else { return [] }
        do {
            let (data, _) = try await session.data(from: url)
            struct RawItem: Decodable {
                struct RawPaper: Decodable {
                    let id: String?
                    let title: String?
                }
                let paper: RawPaper?
            }
            let decoded = try JSONDecoder().decode([RawItem].self, from: data)
            return decoded.prefix(15).compactMap { item in
                guard let id = item.paper?.id, let title = item.paper?.title else { return nil }
                return HFTrendingEntry(id: id, title: title)
            }
        } catch {
            return []
        }
    }

    func triggerWorkflow(file: String, inputs: [String: String], token: String) async throws {
        guard !token.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw ArXivAPIError.missingToken
        }
        let url = URL(string: "https://api.github.com/repos/\(repoOwner)/\(repoName)/actions/workflows/\(file)/dispatches")!
        var req = URLRequest(url: url)
        req.httpMethod = "POST"
        req.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        req.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
        req.setValue("application/json", forHTTPHeaderField: "Content-Type")

        let payload: [String: Any] = ["ref": "main", "inputs": inputs]
        req.httpBody = try JSONSerialization.data(withJSONObject: payload)

        let (_, response) = try await session.data(for: req)
        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            throw ArXivAPIError.invalidResponse(http.statusCode)
        }
    }

    private func fetchJSON<T: Decodable>(_ filename: String) async throws -> T {
        let url = baseURL.appendingPathComponent(filename)
        let (data, response) = try await session.data(from: url)
        if let http = response as? HTTPURLResponse, !(200...299).contains(http.statusCode) {
            throw ArXivAPIError.invalidResponse(http.statusCode)
        }
        return try JSONDecoder().decode(T.self, from: data)
    }
}

// MARK: - Native Markdown & AI Comment Parser

enum MarkdownArticleParser {
    static func parse(_ markdown: String, fallbackTitle: String) -> PaperArticle {
        var working = markdown
        var comments: [AIComment] = []

        // Extract <script type="application/json" id="ai-comments">...</script>
        if let regex = try? NSRegularExpression(
            pattern: #"<script[^>]*id="ai-comments"[^>]*>([\s\S]*?)</script>"#,
            options: [.caseInsensitive]
        ) {
            let range = NSRange(working.startIndex..., in: working)
            if let match = regex.firstMatch(in: working, range: range),
               let jsonRange = Range(match.range(at: 1), in: working) {
                let rawJson = String(working[jsonRange]).trimmingCharacters(in: .whitespacesAndNewlines)
                if let data = rawJson.data(using: .utf8),
                   let parsed = try? JSONDecoder().decode([AIComment].self, from: data) {
                    comments = parsed
                }
                if let fullRange = Range(match.range(at: 0), in: working) {
                    working.removeSubrange(fullRange)
                }
            }
        }

        var title = fallbackTitle
        var origTitle: String?
        var authorsText: String?
        var pubDate: String?
        var pdfURL: URL?
        var relatedLinks: [RelatedExternalLink] = []
        var sections: [PaperSection] = []

        var currentHeading: String?
        var currentBlocks: [String] = []
        var inRelatedLinks = false

        func flushSection() {
            if let heading = currentHeading, !currentBlocks.isEmpty {
                sections.append(PaperSection(id: "\(sections.count)-\(heading)", heading: heading, blocks: currentBlocks))
            }
            currentBlocks = []
        }

        for rawLine in working.components(separatedBy: .newlines) {
            let trimmed = rawLine.trimmingCharacters(in: .whitespaces)
            if trimmed.isEmpty { continue }

            if trimmed.hasPrefix("# ") {
                title = String(trimmed.dropFirst(2)).trimmingCharacters(in: .whitespaces)
                continue
            }

            if trimmed.hasPrefix("## ") {
                inRelatedLinks = false
                flushSection()
                currentHeading = String(trimmed.dropFirst(3)).trimmingCharacters(in: .whitespaces)
                continue
            }

            if trimmed.contains("함께 읽어볼 만한 관련 문서") {
                inRelatedLinks = true
                continue
            }

            if inRelatedLinks && trimmed.hasPrefix(">") {
                let content = trimmed.dropFirst().trimmingCharacters(in: .whitespaces)
                if let link = parseMarkdownLink(content) {
                    relatedLinks.append(link)
                }
                continue
            }

            if trimmed.hasPrefix(">") {
                let q = trimmed.dropFirst().trimmingCharacters(in: .whitespaces)
                if q.contains("원본 논문 정보") { continue }
                if q.contains("**제목:**") {
                    origTitle = q.components(separatedBy: "**제목:**").last?.trimmingCharacters(in: .whitespaces)
                    continue
                }
                if q.contains("**저자:**") {
                    authorsText = q.components(separatedBy: "**저자:**").last?.trimmingCharacters(in: .whitespaces)
                    continue
                }
                if q.contains("**발행일:**") {
                    pubDate = q.components(separatedBy: "**발행일:**").last?.trimmingCharacters(in: .whitespaces)
                    continue
                }
                if q.contains("**PDF 링크:**"), let link = parseMarkdownLink(q) {
                    pdfURL = link.url
                    continue
                }
                if currentHeading != nil {
                    currentBlocks.append(q)
                }
                continue
            }

            if currentHeading == nil {
                currentHeading = "핵심 요약"
            }
            currentBlocks.append(trimmed)
        }
        flushSection()

        return PaperArticle(
            title: title,
            originalTitle: origTitle,
            authorsText: authorsText,
            publishedDate: pubDate,
            pdfURL: pdfURL,
            sections: sections,
            relatedLinks: relatedLinks,
            aiComments: comments,
            rawMarkdown: working
        )
    }

    private static func parseMarkdownLink(_ text: String) -> RelatedExternalLink? {
        guard let regex = try? NSRegularExpression(pattern: #"\[([^\]]+)\]\((https?://[^)]+)\)"#) else {
            return nil
        }
        let range = NSRange(text.startIndex..., in: text)
        guard let match = regex.firstMatch(in: text, range: range),
              let titleRange = Range(match.range(at: 1), in: text),
              let urlRange = Range(match.range(at: 2), in: text),
              let url = URL(string: String(text[urlRange])) else {
            return nil
        }
        return RelatedExternalLink(title: String(text[titleRange]), url: url)
    }
}
