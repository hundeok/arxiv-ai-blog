package com.hundeok.arxivdesk

import com.hundeok.arxivdesk.data.ArXivApi
import com.hundeok.arxivdesk.data.DeskCache
import com.hundeok.arxivdesk.model.*
import java.io.File
import kotlinx.serialization.decodeFromString
import org.junit.Test

class ArchiveContractTest {
    private val root = File("../../frontend/public/content")
    private inline fun <reified T> read(name: String): T =
        ArXivApi.json.decodeFromString(File(root, "$name.json").readText())

    @Test fun missingAndZeroAreDifferent() {
        val perf = ArXivApi.json.decodeFromString<PerformanceInsights>(
            """{"ga4_status":"warning","gsc_status":"ok","site_28d":{"page_views":999,"search_impressions":0}}"""
        )
        check(!perf.gaReady && perf.searchReady && perf.site28d.searchImpressions == 0)
        val reverse = perf.copy(ga4Status = "ok", gscStatus = "warning")
        check(reverse.gaReady && !reverse.searchReady)
    }

    @Test fun offlineRestartAndRecovery() {
        val rows = read<List<PaperMetadata>>("metadata")
        val index = File.createTempFile("desk-test", ".json")
        try {
            check(DeskCache.restore(index) == null)
            check(DeskCache.save(index, rows))
            check(!DeskCache.save(index, emptyList()))
            check(!DeskCache.save(index, listOf(rows.first(), rows.first())))
            check(!DeskCache.save(index, listOf(rows.first().copy(id = "../invalid"))))
            check(DeskCache.restore(index) == rows)
            index.writeText("[")
            check(DeskCache.restore(index) == null)
            check(DeskCache.save(index, rows))
            check(DeskCache.restore(index) == rows)
        } finally {
            index.delete()
        }
    }

    @Test fun publicArchive() {
        val papers = read<List<PaperMetadata>>("metadata")
        val alias = papers.single { it.id == "2608_22876v1" }
        check(alias.arxivPdfUrl?.endsWith("/2608.22876v2.pdf") == true)
        check(alias.webUrl.endsWith("/2608_22876v1"))
        val status = read<PipelineStatus>("pipeline-status")
        val insights = read<InsightsData>("insights")
        val lab = read<ResearchLabData>("research-lab")
        read<WeeklyBriefingsResponse>("weekly-briefings")
        read<PaperShowdownsResponse>("paper-showdowns")
        read<DeepDossiersResponse>("deep-dossiers")
        val ids = papers.map { it.id }.toSet()
        check(ids.isNotEmpty() && ids.size == papers.size)
        check(listOf(status.publishedCount, insights.overview.totalPapers, lab.totalPapers).all { it == ids.size })
        for (paper in papers) {
            check(File(root, paper.filename).isFile)
            check(ids.containsAll(paper.relatedIds.orEmpty()))
        }
        println("Android: 7 datasets, ${ids.size} papers, first ${papers.first().id}, last ${papers.last().id}")
    }
}
