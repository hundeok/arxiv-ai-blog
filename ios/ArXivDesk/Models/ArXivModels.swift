import Foundation

// MARK: - Paper Metadata (metadata.json)

struct PaperQuality: Codable, Hashable {
    let score: Int
    let status: String
}

struct PaperLens: Codable, Hashable {
    let eng: String?
    let pm: String?
}

enum RoleLens: String, CaseIterable, Identifiable {
    case all
    case eng
    case pm
    case researcher

    var id: String { rawValue }

    var label: String {
        switch self {
        case .all: return "전체"
        case .eng: return "💻 엔지니어"
        case .pm: return "🚀 PM·창업가"
        case .researcher: return "🎓 연구자"
        }
    }
}

struct PaperMetadata: Codable, Identifiable, Hashable {
    let id: String
    let sourceID: String?
    let filename: String
    let originalTitle: String
    let koreanTitle: String
    let koreanSubtitle: String
    let published: String
    let authors: [String]
    let tags: [String]
    let topic: String
    let readingMinutes: Int
    let quality: PaperQuality?
    let githubUrl: String?
    let institution: String?
    let relatedIds: [String]?
    let lens: PaperLens?
    let figureUrl: String?

    enum CodingKeys: String, CodingKey {
        case id, filename, published, authors, tags, topic, quality, institution, lens
        case sourceID = "source_id"
        case originalTitle = "original_title"
        case koreanTitle = "korean_title"
        case koreanSubtitle = "korean_subtitle"
        case readingMinutes = "reading_minutes"
        case githubUrl = "github_url"
        case relatedIds = "related_ids"
        case figureUrl = "figure_url"
    }

    var webURL: URL {
        URL(string: "https://arxiv-ai-blog.vercel.app/papers/\(id)")!
    }

    var githubURL: URL? {
        guard let githubUrl, !githubUrl.isEmpty else { return nil }
        return URL(string: githubUrl)
    }

    var figureURL: URL? {
        guard let figureUrl, !figureUrl.isEmpty else { return nil }
        return URL(string: figureUrl)
    }

    func summary(for roleLens: RoleLens) -> String {
        switch roleLens {
        case .eng:
            if let text = lens?.eng, !text.isEmpty { return text }
        case .pm:
            if let text = lens?.pm, !text.isEmpty { return text }
        case .all, .researcher:
            break
        }
        return koreanSubtitle
    }

    var arxivPDFURL: URL? {
        let cleaned = (sourceID ?? id).replacingOccurrences(of: "_", with: ".")
        guard cleaned.range(of: #"^\d{4}\.\d+(?:v\d+)?$"#, options: .regularExpression) != nil else {
            return nil
        }
        return URL(string: "https://arxiv.org/pdf/\(cleaned).pdf")
    }

    var shortCode: String {
        let digits = id.filter(\.isNumber)
        return digits.isEmpty ? id.prefix(4).uppercased() : String(digits.suffix(4))
    }
}

// MARK: - Parsed Markdown Article

struct PaperSection: Identifiable, Hashable {
    let id: String
    let heading: String
    let blocks: [String]
}

struct RelatedExternalLink: Identifiable, Hashable {
    var id: String { url.absoluteString }
    let title: String
    let url: URL
}

struct AIComment: Codable, Identifiable, Hashable {
    var id: String { "\(author)-\(role)-\(content.prefix(20))" }
    let author: String
    let avatar: String
    let role: String
    let content: String
}

struct PaperArticle: Hashable {
    let title: String
    let originalTitle: String?
    let authorsText: String?
    let publishedDate: String?
    let pdfURL: URL?
    let sections: [PaperSection]
    let relatedLinks: [RelatedExternalLink]
    let aiComments: [AIComment]
    let rawMarkdown: String
}

// MARK: - Pipeline Status (pipeline-status.json)

struct UsageSummary: Codable, Hashable {
    let model: String?
    let requests: Int
    let promptTokens: Int
    let outputTokens: Int
    let thoughtTokens: Int?
    let totalTokens: Int
    let estimatedUsd: Double

    enum CodingKeys: String, CodingKey {
        case model, requests
        case promptTokens = "prompt_tokens"
        case outputTokens = "output_tokens"
        case thoughtTokens = "thought_tokens"
        case totalTokens = "total_tokens"
        case estimatedUsd = "estimated_usd"
    }
}

struct PipelineFailure: Codable, Identifiable, Hashable {
    let id: String
    let error: String
}

struct PipelineRunReport: Codable, Hashable {
    let startedAt: String?
    let finishedAt: String?
    let discovered: Int?
    let selected: Int?
    let generated: Int
    let failed: Int
    let skipped: Int?
    let health: String
    let failures: [PipelineFailure]?
    let fatalError: String?
    let alertReason: String?
    let usage: UsageSummary?

    enum CodingKeys: String, CodingKey {
        case discovered, selected, generated, failed, skipped, health, failures, usage
        case startedAt = "started_at"
        case finishedAt = "finished_at"
        case fatalError = "fatal_error"
        case alertReason = "alert_reason"
    }
}

struct PipelineStatus: Codable, Hashable {
    let lastRun: PipelineRunReport?
    let lastPublicationRun: PipelineRunReport?
    let publishedCount: Int
    let retryCount: Int
    let reviewCount: Int
    let nextRetryAt: String?
    let nextScheduledAt: String?
    let scheduleHours: Int
    let usageTotal: UsageSummary?

    enum CodingKeys: String, CodingKey {
        case lastRun = "last_run"
        case lastPublicationRun = "last_publication_run"
        case publishedCount = "published_count"
        case retryCount = "retry_count"
        case reviewCount = "review_count"
        case nextRetryAt = "next_retry_at"
        case nextScheduledAt = "next_scheduled_at"
        case scheduleHours = "schedule_hours"
        case usageTotal = "usage_total"
    }

    var effectiveRun: PipelineRunReport? {
        lastPublicationRun ?? lastRun
    }
}

// MARK: - Insights (insights.json)

struct InsightsOverview: Codable, Hashable {
    let totalPapers: Int
    let totalTopics: Int
    let recent7dCount: Int
    let recent30dCount: Int
    let momentumSampleSize: Int?
    let averageQuality: Double
    let readyCount: Int
    let readyRatio: Double
    let scheduleHours: Int
    let estimatedTotalUsd: Double

    enum CodingKeys: String, CodingKey {
        case totalPapers = "total_papers"
        case totalTopics = "total_topics"
        case recent7dCount = "recent_7d_count"
        case recent30dCount = "recent_30d_count"
        case momentumSampleSize = "momentum_sample_size"
        case averageQuality = "average_quality"
        case readyCount = "ready_count"
        case readyRatio = "ready_ratio"
        case scheduleHours = "schedule_hours"
        case estimatedTotalUsd = "estimated_total_usd"
    }
}

struct TopicMomentum: Codable, Identifiable, Hashable {
    var id: String { topic }
    let topic: String
    let count: Int
    let sharePct: Double
    let recentCount: Int
    let recentSharePct: Double
    let trendDeltaPct: Double
    let periodDeltaPct: Double?

    enum CodingKeys: String, CodingKey {
        case topic, count
        case sharePct = "share_pct"
        case recentCount = "recent_count"
        case recentSharePct = "recent_share_pct"
        case trendDeltaPct = "trend_delta_pct"
        case periodDeltaPct = "period_delta_pct"
    }
}

struct MonthlyVelocity: Codable, Identifiable, Hashable {
    var id: String { month }
    let month: String
    let count: Int
}

struct HotKeyword: Codable, Identifiable, Hashable {
    var id: String { keyword }
    let keyword: String
    let count: Int
}

struct EditorialPick: Codable, Identifiable, Hashable {
    let id: String
    let topic: String
    let title: String
    let subtitle: String?
    let published: String
    let readingMinutes: Int?
    let qualityScore: Int
    let priorityScore: Int
    let reasons: [String]

    enum CodingKeys: String, CodingKey {
        case id, topic, title, subtitle, published, reasons
        case readingMinutes = "reading_minutes"
        case qualityScore = "quality_score"
        case priorityScore = "priority_score"
    }
}

struct SitePerformance28d: Codable, Hashable {
    let pageViews: Int
    let engagementRatePct: Double
    let searchClicks: Int
    let searchImpressions: Int
    let avgCtrPct: Double
    let avgPosition: Double

    enum CodingKeys: String, CodingKey {
        case pageViews = "page_views"
        case engagementRatePct = "engagement_rate_pct"
        case searchClicks = "search_clicks"
        case searchImpressions = "search_impressions"
        case avgCtrPct = "avg_ctr_pct"
        case avgPosition = "avg_position"
    }
}

struct PopularPaperStat: Codable, Identifiable, Hashable {
    let id: String
    let title: String
    let topic: String
    let views: Int
    let clicks: Int
    let impressions: Int
    let hasGA4Row: Bool?
    let hasGSCRow: Bool?

    enum CodingKeys: String, CodingKey {
        case id, title, topic, views, clicks, impressions
        case hasGA4Row = "has_ga4_row"
        case hasGSCRow = "has_gsc_row"
    }
}

struct PerformanceInsights: Codable, Hashable {
    let windowDays: Int
    let collectedAt: String?
    let ga4Status: String
    let gscStatus: String
    let site28d: SitePerformance28d
    let popularPapers: [PopularPaperStat]

    var gaReady: Bool { ga4Status == "ok" }
    var searchReady: Bool { gscStatus == "ok" }
    var sourceLabel: String { gaReady && searchReady ? "GA4 · GSC" : "집계 미확인" }

    func summary(for paper: PopularPaperStat) -> String {
        let views = gaReady && paper.hasGA4Row != false ? String(paper.views) : "—"
        let search = searchReady && paper.hasGSCRow != false
        let clicks = search ? String(paper.clicks) : "—"
        let impressions = search ? String(paper.impressions) : "—"
        return "\(paper.topic) · 조회 \(views) · 클릭 \(clicks) · 노출 \(impressions)"
    }

    enum CodingKeys: String, CodingKey {
        case windowDays = "window_days"
        case collectedAt = "collected_at"
        case ga4Status = "ga4_status"
        case gscStatus = "gsc_status"
        case site28d = "site_28d"
        case popularPapers = "popular_papers"
    }
}

struct QueueHealth: Codable, Hashable {
    let published: Int
    let pending: Int
    let retry: Int
    let review: Int
    let health: String
}

struct InsightsData: Codable, Hashable {
    let algorithmVersion: String
    let generatedAt: String
    let overview: InsightsOverview
    let topicDistribution: [TopicMomentum]
    let monthlyVelocity: [MonthlyVelocity]
    let hotKeywords: [HotKeyword]
    let editorialPicks: [EditorialPick]
    let performance: PerformanceInsights?
    let queueHealth: QueueHealth

    enum CodingKeys: String, CodingKey {
        case overview, performance
        case algorithmVersion = "algorithm_version"
        case generatedAt = "generated_at"
        case topicDistribution = "topic_distribution"
        case monthlyVelocity = "monthly_velocity"
        case hotKeywords = "hot_keywords"
        case editorialPicks = "editorial_picks"
        case queueHealth = "queue_health"
    }
}

// MARK: - Weekly Editorial Briefings (weekly-briefings.json)

struct BriefingTheme: Codable, Identifiable, Hashable {
    var id: String { title }
    let title: String
    let summary: String
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case title, summary
        case paperIds = "paper_ids"
    }
}

struct BriefingMustRead: Codable, Identifiable, Hashable {
    var id: String { paperId }
    let paperId: String
    let why: String

    enum CodingKeys: String, CodingKey {
        case paperId = "paper_id"
        case why
    }
}

struct WeeklyBriefing: Codable, Identifiable, Hashable {
    var id: String { weekId }
    let weekId: String
    let generatedAt: String
    let periodStart: String
    let periodEnd: String
    let paperCount: Int
    let headline: String
    let deck: String
    let themes: [BriefingTheme]
    let mustReads: [BriefingMustRead]
    let outlook: String

    enum CodingKeys: String, CodingKey {
        case headline, deck, themes, outlook
        case weekId = "week_id"
        case generatedAt = "generated_at"
        case periodStart = "period_start"
        case periodEnd = "period_end"
        case paperCount = "paper_count"
        case mustReads = "must_reads"
    }
}

struct WeeklyBriefingsResponse: Codable, Hashable {
    let algorithmVersion: String
    let updatedAt: String
    let briefings: [WeeklyBriefing]

    enum CodingKeys: String, CodingKey {
        case briefings
        case algorithmVersion = "algorithm_version"
        case updatedAt = "updated_at"
    }
}

// MARK: - AI Paper VS Showdowns (paper-showdowns.json)

struct ShowdownMatrixRow: Codable, Identifiable, Hashable {
    var id: String { criterion }
    let criterion: String
    let paperA: String
    let paperB: String

    enum CodingKeys: String, CodingKey {
        case criterion
        case paperA = "paper_a"
        case paperB = "paper_b"
    }
}

struct PaperShowdown: Codable, Identifiable, Hashable {
    let id: String
    let generatedAt: String
    let topic: String
    let sharedKeywords: [String]?
    let title: String
    let question: String
    let paperAId: String
    let paperBId: String
    let paperATitle: String
    let paperBTitle: String
    let paperAPitch: String
    let paperBPitch: String
    let matrix: [ShowdownMatrixRow]
    let verdictA: String
    let verdictB: String
    let synthesis: String

    enum CodingKeys: String, CodingKey {
        case id, topic, title, question, matrix, synthesis
        case generatedAt = "generated_at"
        case sharedKeywords = "shared_keywords"
        case paperAId = "paper_a_id"
        case paperBId = "paper_b_id"
        case paperATitle = "paper_a_title"
        case paperBTitle = "paper_b_title"
        case paperAPitch = "paper_a_pitch"
        case paperBPitch = "paper_b_pitch"
        case verdictA = "verdict_a"
        case verdictB = "verdict_b"
    }
}

struct PaperShowdownsResponse: Codable, Hashable {
    let algorithmVersion: String
    let updatedAt: String?
    let showdowns: [PaperShowdown]

    enum CodingKeys: String, CodingKey {
        case showdowns
        case algorithmVersion = "algorithm_version"
        case updatedAt = "updated_at"
    }
}

// MARK: - Research Lab (research-lab.json) & Deep Dossiers (deep-dossiers.json)

struct CodeLabTopicCount: Codable, Identifiable, Hashable {
    var id: String { topic }
    let topic: String
    let count: Int
}

struct CodeLabSection: Codable, Hashable {
    let total: Int
    let topics: [CodeLabTopicCount]
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case total, topics
        case paperIds = "paper_ids"
    }
}

struct LineageMonthBucket: Codable, Identifiable, Hashable {
    var id: String { month }
    let month: String
    let count: Int
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case month, count
        case paperIds = "paper_ids"
    }
}

struct LineageTopicGroup: Codable, Identifiable, Hashable {
    var id: String { topic }
    let topic: String
    let total: Int
    let months: [LineageMonthBucket]
}

struct LineageInstitutionGroup: Codable, Identifiable, Hashable {
    var id: String { institution }
    let institution: String
    let count: Int
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case institution, count
        case paperIds = "paper_ids"
    }
}

struct TechLineageSection: Codable, Hashable {
    let byTopic: [LineageTopicGroup]
    let byInstitution: [LineageInstitutionGroup]

    enum CodingKeys: String, CodingKey {
        case byTopic = "by_topic"
        case byInstitution = "by_institution"
    }
}

struct GlossaryEntry: Codable, Identifiable, Hashable {
    var id: String { slug }
    let slug: String
    let term: String
    let koreanName: String
    let category: String
    let definition: String
    let count: Int
    let recent30dCount: Int
    let momentum: String
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case slug, term, category, definition, count, momentum
        case koreanName = "korean_name"
        case recent30dCount = "recent_30d_count"
        case paperIds = "paper_ids"
    }
}

struct BestPaperEntry: Codable, Identifiable, Hashable {
    let id: String
    let rank: Int
    let score: Double
    let topic: String
    let reasons: [String]
}

struct BestPapersTopicGroup: Codable, Identifiable, Hashable {
    var id: String { topic }
    let topic: String
    let items: [BestPaperEntry]
}

struct BestPapersSection: Codable, Hashable {
    let overall: [BestPaperEntry]
    let byTopic: [BestPapersTopicGroup]

    enum CodingKeys: String, CodingKey {
        case overall
        case byTopic = "by_topic"
    }
}

struct ResearchLabData: Codable, Hashable {
    let algorithmVersion: String
    let generatedAt: String
    let totalPapers: Int
    let bestPapers: BestPapersSection?
    let codeLab: CodeLabSection
    let lineage: TechLineageSection
    let glossary: [GlossaryEntry]

    enum CodingKeys: String, CodingKey {
        case lineage, glossary
        case algorithmVersion = "algorithm_version"
        case generatedAt = "generated_at"
        case totalPapers = "total_papers"
        case bestPapers = "best_papers"
        case codeLab = "code_lab"
    }
}

struct DossierShift: Codable, Identifiable, Hashable {
    var id: String { title }
    let title: String
    let detail: String
    let paperIds: [String]

    enum CodingKeys: String, CodingKey {
        case title, detail
        case paperIds = "paper_ids"
    }
}

struct DossierCourseStep: Codable, Identifiable, Hashable {
    var id: String { "\(stepLabel)-\(paperId)" }
    let stepLabel: String
    let paperId: String
    let note: String

    enum CodingKeys: String, CodingKey {
        case note
        case stepLabel = "step_label"
        case paperId = "paper_id"
    }
}

struct DeepDossier: Codable, Identifiable, Hashable {
    let id: String
    let issueNo: Int
    let generatedAt: String
    let topic: String
    let paperCount: Int
    let title: String
    let subtitle: String
    let executiveSummary: String
    let threeShifts: [DossierShift]
    let adoptionChecklist: [String]
    let readingCourse: [DossierCourseStep]

    enum CodingKeys: String, CodingKey {
        case id, topic, title, subtitle
        case issueNo = "issue_no"
        case generatedAt = "generated_at"
        case paperCount = "paper_count"
        case executiveSummary = "executive_summary"
        case threeShifts = "three_shifts"
        case adoptionChecklist = "adoption_checklist"
        case readingCourse = "reading_course"
    }
}

struct DeepDossiersResponse: Codable, Hashable {
    let algorithmVersion: String
    let updatedAt: String?
    let dossiers: [DeepDossier]

    enum CodingKeys: String, CodingKey {
        case dossiers
        case algorithmVersion = "algorithm_version"
        case updatedAt = "updated_at"
    }
}

// MARK: - Hugging Face Daily Papers Ticker

struct HFTrendingEntry: Codable, Identifiable, Hashable {
    let id: String
    let title: String

    var url: URL {
        URL(string: "https://huggingface.co/papers/\(id)")!
    }
}

// MARK: - Date Formatting Helpers

enum DeskDateFormat {
    private static let isoFormatterWithFractional: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()

    private static let isoFormatterBasic: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime]
        return f
    }()

    static func parseISO(_ iso: String?) -> Date? {
        guard let iso, !iso.isEmpty else { return nil }
        return isoFormatterWithFractional.date(from: iso) ?? isoFormatterBasic.date(from: iso)
    }

    static func relativeAgo(_ iso: String?) -> String {
        guard let date = parseISO(iso) else { return "확인 중" }
        let minutes = max(0, Int(Date().timeIntervalSince(date) / 60))
        if minutes < 1 { return "방금 전" }
        if minutes < 60 { return "\(minutes)분 전" }
        if minutes < 1440 { return "\(minutes / 60)시간 전" }
        return "\(minutes / 1440)일 전"
    }

    static func kstShort(_ iso: String?) -> String {
        guard let date = parseISO(iso) else { return "미정" }
        let f = DateFormatter()
        f.locale = Locale(identifier: "ko_KR")
        f.timeZone = TimeZone(identifier: "Asia/Seoul")
        f.dateFormat = "M/d HH:mm"
        return "\(f.string(from: date)) KST"
    }
}
