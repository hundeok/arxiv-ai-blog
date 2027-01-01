import Foundation

@main
enum ArchiveCheck {
    static func main() throws {
        let root = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        func read<T: Decodable>(_ name: String, _: T.Type) throws -> T {
            let data = try Data(contentsOf: root.appendingPathComponent(name + ".json"))
            return try JSONDecoder().decode(T.self, from: data)
        }
        let papers = try read("metadata", [PaperMetadata].self)
        let alias = papers.first { $0.id == "2608_22876v1" }
        precondition(alias?.arxivPDFURL?.lastPathComponent == "2608.22876v2.pdf")
        precondition(alias?.webURL.lastPathComponent == "2608_22876v1")
        let cached = try JSONEncoder().encode(papers)
        let restored = try JSONDecoder().decode([PaperMetadata].self, from: cached)
        precondition(restored == papers)
        precondition((try? JSONDecoder().decode([PaperMetadata].self, from: cached.dropLast())) == nil)
        let status = try read("pipeline-status", PipelineStatus.self)
        let insights = try read("insights", InsightsData.self)
        let lab = try read("research-lab", ResearchLabData.self)
        _ = try read("weekly-briefings", WeeklyBriefingsResponse.self)
        _ = try read("paper-showdowns", PaperShowdownsResponse.self)
        _ = try read("deep-dossiers", DeepDossiersResponse.self)
        let ids = Set(papers.map(\.id))
        if let perf = insights.performance {
            let partial = PerformanceInsights(windowDays: 28, collectedAt: nil, ga4Status: "warning",
                gscStatus: "ok", site28d: perf.site28d, popularPapers: [])
            let row = PopularPaperStat(id: "x", title: "x", topic: "x", views: 999, clicks: 0,
                impressions: 3, hasGA4Row: true, hasGSCRow: true)
            precondition(partial.summary(for: row) == "x · 조회 — · 클릭 0 · 노출 3")
            let missing = PopularPaperStat(id: "x", title: "x", topic: "x", views: 0, clicks: 0,
                impressions: 0, hasGA4Row: nil, hasGSCRow: false)
            precondition(partial.summary(for: missing) == "x · 조회 — · 클릭 — · 노출 —")
        }
        precondition(!papers.isEmpty && ids.count == papers.count)
        precondition([status.publishedCount, insights.overview.totalPapers, lab.totalPapers].allSatisfy { $0 == ids.count })
        for paper in papers {
            precondition(FileManager.default.fileExists(atPath: root.appendingPathComponent(paper.filename).path))
            precondition((paper.relatedIds ?? []).allSatisfy(ids.contains))
        }
        print("Apple: 7 datasets, \(ids.count) papers, first \(papers[0].id), last \(papers.last!.id)")
    }
}
