import Foundation
import LocalAuthentication
import SwiftUI

enum MainTab: Int, Hashable {
    case desk = 0
    case insights = 1
    case lab = 2
    case library = 3
    case controlRoom = 4
}

@MainActor
final class DeskStore: ObservableObject {
    @Published var papers: [PaperMetadata] = [] {
        didSet { recomputeIndexes() }
    }
    @Published var status: PipelineStatus?
    @Published var insights: InsightsData?
    @Published var briefings: [WeeklyBriefing] = []
    @Published var showdowns: [PaperShowdown] = []
    @Published var researchLab: ResearchLabData?
    @Published var dossiers: [DeepDossier] = []
    @Published var trending: [HFTrendingEntry] = []

    @Published var isLoading = false
    @Published var errorMessage: String?

    // Cached derived lists so scrolling / taps never re-scan 1,800+ papers on main thread
    @Published private(set) var topicCounts: [(topic: String, count: Int)] = []
    @Published private(set) var filteredPapers: [PaperMetadata] = []
    private var papersById: [String: PaperMetadata] = [:]

    // Cross-tab navigation & filtering
    @Published var selectedTab: MainTab = .desk
    @Published var activeTopic: String = "전체" {
        didSet { recomputeFiltered() }
    }
    @Published var searchQuery: String = "" {
        didSet { recomputeFiltered() }
    }
    @Published var onlyWithCode: Bool = false {
        didSet { recomputeFiltered() }
    }
    @Published var roleLens: RoleLens {
        didSet { UserDefaults.standard.set(roleLens.rawValue, forKey: Keys.roleLens) }
    }
    @Published var briefStreakCount: Int = 0
    @Published var briefLastDate: String = ""
    @Published var readerDepth: Int = 0
    @Published var deskScrollTopTick: Int = 0
    @Published var insightsScrollTopTick: Int = 0
    @Published var labScrollTopTick: Int = 0
    @Published var libraryScrollTopTick: Int = 0
    @Published var controlScrollTopTick: Int = 0
    @Published var macSelectedPaper: PaperMetadata?
    @Published var macShowMorningBrief: Bool = false
    @Published var macSearchFocusTick: Int = 0
    var isDockHidden: Bool { readerDepth > 0 }

    // User preferences & offline state
    @Published var themePreference: AppThemePreference {
        didSet { UserDefaults.standard.set(themePreference.rawValue, forKey: Keys.theme) }
    }
    @Published var readerFontSize: Double {
        didSet { UserDefaults.standard.set(readerFontSize, forKey: Keys.fontSize) }
    }
    @Published var bookmarkedIds: Set<String> {
        didSet { UserDefaults.standard.set(Array(bookmarkedIds), forKey: Keys.bookmarks) }
    }
    @Published var readIds: [String] {
        didSet { UserDefaults.standard.set(readIds, forKey: Keys.readHistory) }
    }
    @Published var requireBiometricsForControlRoom: Bool {
        didSet { UserDefaults.standard.set(requireBiometricsForControlRoom, forKey: Keys.biometrics) }
    }
    @Published var controlRoomUnlocked = false

    @Published var hasGitHubToken: Bool = false

    private enum Keys {
        static let theme = "arxivdesk.theme"
        static let fontSize = "arxivdesk.fontSize"
        static let bookmarks = "arxivdesk.bookmarks"
        static let readHistory = "arxivdesk.readHistory"
        static let biometrics = "arxivdesk.biometrics"
        static let githubPatAccount = "github_pat"
        static let roleLens = "arxivdesk.roleLens"
        static let briefStreakCount = "arxivdesk.briefStreakCount"
        static let briefLastDate = "arxivdesk.briefLastDate"
    }

    private let cacheDir: URL
    private let articlesDir: URL

    init() {
        let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first!
        self.cacheDir = caches.appendingPathComponent("ArXivDeskCache", isDirectory: true)
        self.articlesDir = cacheDir.appendingPathComponent("articles", isDirectory: true)
        try? FileManager.default.createDirectory(at: articlesDir, withIntermediateDirectories: true)

        let savedTheme = UserDefaults.standard.string(forKey: Keys.theme) ?? AppThemePreference.light.rawValue
        self.themePreference = AppThemePreference(rawValue: savedTheme) ?? .light

        let savedSize = UserDefaults.standard.double(forKey: Keys.fontSize)
        self.readerFontSize = savedSize > 0 ? savedSize : 16.0

        self.bookmarkedIds = Set(UserDefaults.standard.stringArray(forKey: Keys.bookmarks) ?? [])
        self.readIds = UserDefaults.standard.stringArray(forKey: Keys.readHistory) ?? []
        self.requireBiometricsForControlRoom = UserDefaults.standard.bool(forKey: Keys.biometrics)
        self.hasGitHubToken = (KeychainStore.load(account: Keys.githubPatAccount)?.isEmpty == false)
        let savedLens = UserDefaults.standard.string(forKey: Keys.roleLens) ?? RoleLens.all.rawValue
        self.roleLens = RoleLens(rawValue: savedLens) ?? .all
        self.briefStreakCount = UserDefaults.standard.integer(forKey: Keys.briefStreakCount)
        self.briefLastDate = UserDefaults.standard.string(forKey: Keys.briefLastDate) ?? ""

        loadDiskCache()
    }

    // MARK: - Derived Data (Pre-indexed & Cached)

    private func recomputeIndexes() {
        papersById = Dictionary(uniqueKeysWithValues: papers.map { ($0.id, $0) })
        var counts: [String: Int] = [:]
        for paper in papers {
            for tag in paper.tags {
                counts[tag, default: 0] += 1
            }
        }
        topicCounts = counts.map { ($0.key, $0.value) }
            .sorted { $0.count != $1.count ? $0.count > $1.count : $0.topic < $1.topic }
        recomputeFiltered()
        #if os(macOS)
        if macSelectedPaper == nil, let first = filteredPapers.first ?? papers.first {
            macSelectedPaper = first
        }
        #endif
    }

    private func recomputeFiltered() {
        let q = searchQuery.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        filteredPapers = papers.filter { paper in
            let topicOK = activeTopic == "전체" || paper.tags.contains(activeTopic) || paper.topic == activeTopic
            if !topicOK { return false }
            if onlyWithCode && paper.githubURL == nil { return false }
            if q.isEmpty { return true }
            return paper.koreanTitle.lowercased().contains(q)
                || paper.koreanSubtitle.lowercased().contains(q)
                || paper.originalTitle.lowercased().contains(q)
                || (paper.institution?.lowercased().contains(q) ?? false)
                || paper.authors.joined(separator: " ").lowercased().contains(q)
                || paper.tags.joined(separator: " ").lowercased().contains(q)
        }
    }

    var briefDoneToday: Bool {
        briefLastDate == Self.dayKey(Date())
    }

    var codePaperCount: Int {
        papers.reduce(0) { $0 + ($1.githubURL != nil ? 1 : 0) }
    }

    func markMorningBriefCompleted() {
        let today = Self.dayKey(Date())
        if briefLastDate == today { return }
        let yesterday = Self.dayKey(Date().addingTimeInterval(-86_400))
        briefStreakCount = (briefLastDate == yesterday) ? briefStreakCount + 1 : 1
        briefLastDate = today
        UserDefaults.standard.set(briefStreakCount, forKey: Keys.briefStreakCount)
        UserDefaults.standard.set(briefLastDate, forKey: Keys.briefLastDate)
    }

    private static func dayKey(_ date: Date) -> String {
        let f = DateFormatter()
        f.dateFormat = "yyyy-MM-dd"
        return f.string(from: date)
    }

    var bookmarkedPapers: [PaperMetadata] {
        papers.filter { bookmarkedIds.contains($0.id) }
    }

    var recentReadPapers: [PaperMetadata] {
        readIds.compactMap { papersById[$0] }
    }

    func paper(by id: String) -> PaperMetadata? {
        papersById[id]
    }

    func relatedPapers(for paper: PaperMetadata, limit: Int = 3) -> [PaperMetadata] {
        if let semanticIds = paper.relatedIds, !semanticIds.isEmpty {
            let resolved = semanticIds.compactMap { papersById[$0] }
            if !resolved.isEmpty {
                return Array(resolved.prefix(limit))
            }
        }
        let tagSet = Set(paper.tags)
        return papers
            .filter { $0.id != paper.id && !tagSet.isDisjoint(with: $0.tags) }
            .sorted { lhs, rhs in
                Set(lhs.tags).intersection(tagSet).count > Set(rhs.tags).intersection(tagSet).count
            }
            .prefix(limit)
            .map { $0 }
    }

    // MARK: - Network Sync

    func refreshAll() async {
        isLoading = true
        errorMessage = nil
        defer { isLoading = false }

        async let metaTask = ArXivAPI.shared.fetchMetadata()
        async let statusTask = ArXivAPI.shared.fetchPipelineStatus()
        async let insightsTask = ArXivAPI.shared.fetchInsights()
        async let briefingsTask = ArXivAPI.shared.fetchWeeklyBriefings()
        async let showdownsTask = ArXivAPI.shared.fetchPaperShowdowns()
        async let labTask = ArXivAPI.shared.fetchResearchLab()
        async let dossiersTask = ArXivAPI.shared.fetchDeepDossiers()
        async let trendingTask = ArXivAPI.shared.fetchHFTrending()

        do {
            let meta = try await metaTask
            self.papers = meta
            saveCache(meta, name: "metadata.json")
        } catch {
            if self.papers.isEmpty {
                self.errorMessage = "논문 목록을 불러오지 못했습니다: \(error.localizedDescription)"
            }
        }

        if let st = try? await statusTask {
            self.status = st
            saveCache(st, name: "pipeline-status.json")
        }

        if let ins = try? await insightsTask {
            self.insights = ins
            saveCache(ins, name: "insights.json")
        }

        if let br = try? await briefingsTask {
            self.briefings = br.briefings
            saveCache(br, name: "weekly-briefings.json")
        }

        if let sh = try? await showdownsTask {
            self.showdowns = sh.showdowns
            saveCache(sh, name: "paper-showdowns.json")
        }

        if let labData = try? await labTask {
            self.researchLab = labData
            saveCache(labData, name: "research-lab.json")
        }

        if let dos = try? await dossiersTask {
            self.dossiers = dos.dossiers
            saveCache(dos, name: "deep-dossiers.json")
        }

        self.trending = await trendingTask
    }

    // MARK: - Article Loading & Offline Cache

    func loadArticle(for paper: PaperMetadata) async throws -> PaperArticle {
        markRead(paper.id)
        let localURL = articlesDir.appendingPathComponent(paper.filename)
        if let cached = try? String(contentsOf: localURL, encoding: .utf8), !cached.isEmpty {
            // Refresh quietly in background if network available, return instant cached version
            Task.detached { [filename = paper.filename] in
                if let fresh = try? await ArXivAPI.shared.fetchPaperMarkdown(filename: filename) {
                    try? fresh.write(to: localURL, atomically: true, encoding: .utf8)
                }
            }
            return MarkdownArticleParser.parse(cached, fallbackTitle: paper.koreanTitle)
        }

        let markdown = try await ArXivAPI.shared.fetchPaperMarkdown(filename: paper.filename)
        try? markdown.write(to: localURL, atomically: true, encoding: .utf8)
        return MarkdownArticleParser.parse(markdown, fallbackTitle: paper.koreanTitle)
    }

    func isCachedOffline(_ paper: PaperMetadata) -> Bool {
        FileManager.default.fileExists(atPath: articlesDir.appendingPathComponent(paper.filename).path)
    }

    func toggleBookmark(_ paper: PaperMetadata) {
        if bookmarkedIds.contains(paper.id) {
            bookmarkedIds.remove(paper.id)
        } else {
            bookmarkedIds.insert(paper.id)
            // Pre-cache markdown for offline reading!
            Task {
                _ = try? await loadArticle(for: paper)
            }
        }
    }

    func markRead(_ id: String) {
        var next = readIds.filter { $0 != id }
        next.insert(id, at: 0)
        readIds = Array(next.prefix(60))
    }

    func jumpToTopic(_ topic: String) {
        activeTopic = topic
        searchQuery = ""
        selectedTab = .desk
    }

    func jumpToKeyword(_ keyword: String) {
        activeTopic = "전체"
        searchQuery = keyword
        selectedTab = .desk
    }

    func toggleTheme(currentScheme: ColorScheme) {
        themePreference = (currentScheme == .dark) ? .light : .dark
    }

    func triggerScrollToTop(for tab: MainTab) {
        switch tab {
        case .desk: deskScrollTopTick += 1
        case .insights: insightsScrollTopTick += 1
        case .lab: labScrollTopTick += 1
        case .library: libraryScrollTopTick += 1
        case .controlRoom: controlScrollTopTick += 1
        }
    }

    func offlineCacheSizeText() -> String {
        guard let urls = try? FileManager.default.contentsOfDirectory(at: articlesDir, includingPropertiesForKeys: [.fileSizeKey]) else {
            return "0 KB"
        }
        let bytes = urls.reduce(0) { sum, url in
            let size = (try? url.resourceValues(forKeys: [.fileSizeKey]).fileSize) ?? 0
            return sum + size
        }
        if bytes < 1024 * 1024 {
            return "\(max(1, bytes / 1024)) KB (\(urls.count)편)"
        }
        return String(format: "%.1f MB (%d편)", Double(bytes) / 1_048_576.0, urls.count)
    }

    func clearOfflineArticles() {
        guard let urls = try? FileManager.default.contentsOfDirectory(at: articlesDir, includingPropertiesForKeys: nil) else { return }
        for url in urls {
            try? FileManager.default.removeItem(at: url)
        }
    }

    // MARK: - Control Room Auth & Remote Triggers

    func saveGitHubToken(_ token: String) {
        let clean = token.trimmingCharacters(in: .whitespacesAndNewlines)
        if clean.isEmpty {
            KeychainStore.delete(account: Keys.githubPatAccount)
            hasGitHubToken = false
        } else {
            KeychainStore.save(clean, account: Keys.githubPatAccount)
            hasGitHubToken = true
        }
    }

    func triggerRemoteWorkflow(file: String, inputs: [String: String]) async throws {
        guard let token = KeychainStore.load(account: Keys.githubPatAccount), !token.isEmpty else {
            throw ArXivAPIError.missingToken
        }
        try await ArXivAPI.shared.triggerWorkflow(file: file, inputs: inputs, token: token)
    }

    func unlockControlRoomWithBiometrics() async {
        let context = LAContext()
        var error: NSError?
        if context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &error) {
            do {
                let ok = try await context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: "ArXiv Desk 오너 컨트롤룸 잠금 해제")
                if ok { controlRoomUnlocked = true }
            } catch {
                controlRoomUnlocked = false
            }
        } else {
            controlRoomUnlocked = true
        }
    }

    // MARK: - Disk Cache Helpers

    private func loadDiskCache() {
        if let cached: [PaperMetadata] = loadCache("metadata.json") {
            self.papers = cached
            recomputeIndexes()
        }
        if let cached: PipelineStatus = loadCache("pipeline-status.json") { self.status = cached }
        if let cached: InsightsData = loadCache("insights.json") { self.insights = cached }
        if let cached: WeeklyBriefingsResponse = loadCache("weekly-briefings.json") { self.briefings = cached.briefings }
        if let cached: PaperShowdownsResponse = loadCache("paper-showdowns.json") { self.showdowns = cached.showdowns }
        if let cached: ResearchLabData = loadCache("research-lab.json") { self.researchLab = cached }
        if let cached: DeepDossiersResponse = loadCache("deep-dossiers.json") { self.dossiers = cached.dossiers }
    }

    private func saveCache<T: Encodable>(_ value: T, name: String) {
        let url = cacheDir.appendingPathComponent(name)
        if let data = try? JSONEncoder().encode(value) {
            try? data.write(to: url, options: .atomic)
        }
    }

    private func loadCache<T: Decodable>(_ name: String) -> T? {
        let url = cacheDir.appendingPathComponent(name)
        guard let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(T.self, from: data)
    }
}
