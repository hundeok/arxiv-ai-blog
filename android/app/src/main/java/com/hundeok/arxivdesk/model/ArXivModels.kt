package com.hundeok.arxivdesk.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale

@Serializable
data class PaperQuality(
    val score: Int = 90,
    val status: String = "ready",
)

@Serializable
data class PaperLens(
    val eng: String? = null,
    val pm: String? = null,
)

enum class RoleLens(val key: String, val label: String) {
    ALL("all", "전체"),
    ENG("eng", "💻 엔지니어"),
    PM("pm", "🚀 PM·창업가"),
    RESEARCHER("researcher", "🎓 연구자");

    companion object {
        fun fromKey(key: String?): RoleLens = entries.firstOrNull { it.key == key } ?: ALL
    }
}

@Serializable
data class PaperMetadata(
    val id: String,
    val filename: String,
    @SerialName("original_title") val originalTitle: String = "",
    @SerialName("korean_title") val koreanTitle: String = "",
    @SerialName("korean_subtitle") val koreanSubtitle: String = "",
    val published: String = "",
    val authors: List<String> = emptyList(),
    val tags: List<String> = emptyList(),
    val topic: String = "AI 연구",
    @SerialName("reading_minutes") val readingMinutes: Int = 3,
    val quality: PaperQuality? = null,
    @SerialName("github_url") val githubUrl: String? = null,
    val institution: String? = null,
    @SerialName("related_ids") val relatedIds: List<String> = emptyList(),
    val lens: PaperLens? = null,
    @SerialName("figure_url") val figureUrl: String? = null,
    @SerialName("source_id") val sourceId: String? = null,
) {
    val webUrl: String
        get() = "https://arxiv-ai-blog.vercel.app/papers/$id"

    fun summaryFor(roleLens: RoleLens): String = when (roleLens) {
        RoleLens.ENG -> lens?.eng?.takeIf { it.isNotBlank() } ?: koreanSubtitle
        RoleLens.PM -> lens?.pm?.takeIf { it.isNotBlank() } ?: koreanSubtitle
        RoleLens.ALL, RoleLens.RESEARCHER -> koreanSubtitle
    }

    val arxivPdfUrl: String?
        get() {
            val cleaned = (sourceId ?: id).replace("_", ".")
            return if (Regex("""^\d{4}\.\d+(?:v\d+)?$""").matches(cleaned)) {
                "https://arxiv.org/pdf/$cleaned.pdf"
            } else {
                null
            }
        }

    val shortCode: String
        get() {
            val digits = id.filter { it.isDigit() }
            return if (digits.isEmpty()) id.take(4).uppercase() else digits.takeLast(4)
        }
}

data class PaperSection(
    val id: String,
    val heading: String,
    val blocks: List<String>,
)

data class RelatedExternalLink(
    val title: String,
    val url: String,
)

@Serializable
data class AIComment(
    val author: String = "AI 패널",
    val avatar: String = "💬",
    val role: String = "",
    val content: String = "",
)

data class PaperArticle(
    val title: String,
    val originalTitle: String?,
    val authorsText: String?,
    val publishedDate: String?,
    val pdfUrl: String?,
    val sections: List<PaperSection>,
    val relatedLinks: List<RelatedExternalLink>,
    val aiComments: List<AIComment>,
    val rawMarkdown: String,
)

@Serializable
data class UsageSummary(
    val model: String? = null,
    val requests: Int = 0,
    @SerialName("prompt_tokens") val promptTokens: Long = 0,
    @SerialName("output_tokens") val outputTokens: Long = 0,
    @SerialName("thought_tokens") val thoughtTokens: Long? = null,
    @SerialName("total_tokens") val totalTokens: Long = 0,
    @SerialName("estimated_usd") val estimatedUsd: Double = 0.0,
)

@Serializable
data class PipelineFailure(
    val id: String = "",
    val error: String = "",
)

@Serializable
data class PipelineRunReport(
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("finished_at") val finishedAt: String? = null,
    val discovered: Int? = null,
    val selected: Int? = null,
    val generated: Int = 0,
    val failed: Int = 0,
    val skipped: Int? = null,
    val health: String = "healthy",
    val failures: List<PipelineFailure>? = null,
    @SerialName("fatal_error") val fatalError: String? = null,
    @SerialName("alert_reason") val alertReason: String? = null,
    val usage: UsageSummary? = null,
)

@Serializable
data class PipelineStatus(
    @SerialName("last_run") val lastRun: PipelineRunReport? = null,
    @SerialName("last_publication_run") val lastPublicationRun: PipelineRunReport? = null,
    @SerialName("published_count") val publishedCount: Int = 0,
    @SerialName("retry_count") val retryCount: Int = 0,
    @SerialName("review_count") val reviewCount: Int = 0,
    @SerialName("next_retry_at") val nextRetryAt: String? = null,
    @SerialName("next_scheduled_at") val nextScheduledAt: String? = null,
    @SerialName("schedule_hours") val scheduleHours: Int = 6,
    @SerialName("usage_total") val usageTotal: UsageSummary? = null,
) {
    val effectiveRun: PipelineRunReport?
        get() = lastPublicationRun ?: lastRun
}

@Serializable
data class InsightsOverview(
    @SerialName("total_papers") val totalPapers: Int = 0,
    @SerialName("total_topics") val totalTopics: Int = 0,
    @SerialName("recent_7d_count") val recent7dCount: Int = 0,
    @SerialName("recent_30d_count") val recent30dCount: Int = 0,
    @SerialName("average_quality") val averageQuality: Double = 89.8,
    @SerialName("ready_count") val readyCount: Int = 0,
    @SerialName("ready_ratio") val readyRatio: Double = 0.0,
    @SerialName("schedule_hours") val scheduleHours: Int = 6,
    @SerialName("estimated_total_usd") val estimatedTotalUsd: Double = 0.0,
)

@Serializable
data class TopicMomentum(
    val topic: String,
    val count: Int = 0,
    @SerialName("share_pct") val sharePct: Double = 0.0,
    @SerialName("recent_count") val recentCount: Int = 0,
    @SerialName("recent_share_pct") val recentSharePct: Double = 0.0,
    @SerialName("trend_delta_pct") val trendDeltaPct: Double = 0.0,
    @SerialName("period_delta_pct") val periodDeltaPct: Double? = null,
)

@Serializable
data class MonthlyVelocity(
    val month: String,
    val count: Int = 0,
)

@Serializable
data class HotKeyword(
    val keyword: String,
    val count: Int = 0,
)

@Serializable
data class EditorialPick(
    val id: String,
    val topic: String = "",
    val title: String = "",
    val subtitle: String? = null,
    val published: String = "",
    @SerialName("reading_minutes") val readingMinutes: Int? = null,
    @SerialName("quality_score") val qualityScore: Int = 90,
    @SerialName("priority_score") val priorityScore: Int = 0,
    val reasons: List<String> = emptyList(),
)

@Serializable
data class SitePerformance28d(
    @SerialName("page_views") val pageViews: Int = 0,
    @SerialName("engagement_rate_pct") val engagementRatePct: Double = 0.0,
    @SerialName("search_clicks") val searchClicks: Int = 0,
    @SerialName("search_impressions") val searchImpressions: Int = 0,
    @SerialName("avg_ctr_pct") val avgCtrPct: Double = 0.0,
    @SerialName("avg_position") val avgPosition: Double = 0.0,
)

@Serializable
data class PopularPaperStat(
    val id: String,
    val title: String = "",
    val topic: String = "",
    val views: Int = 0,
    val clicks: Int = 0,
    val impressions: Int = 0,
)

@Serializable
data class PerformanceInsights(
    @SerialName("window_days") val windowDays: Int = 28,
    @SerialName("collected_at") val collectedAt: String? = null,
    @SerialName("ga4_status") val ga4Status: String = "unknown",
    @SerialName("gsc_status") val gscStatus: String = "unknown",
    @SerialName("site_28d") val site28d: SitePerformance28d = SitePerformance28d(),
    @SerialName("popular_papers") val popularPapers: List<PopularPaperStat> = emptyList(),
) {
    val gaReady get() = ga4Status == "ok"
    val searchReady get() = gscStatus == "ok"
}

@Serializable
data class QueueHealth(
    val published: Int = 0,
    val pending: Int = 0,
    val retry: Int = 0,
    val review: Int = 0,
    val health: String = "healthy",
)

@Serializable
data class InsightsData(
    @SerialName("algorithm_version") val algorithmVersion: String = "",
    @SerialName("generated_at") val generatedAt: String = "",
    val overview: InsightsOverview = InsightsOverview(),
    @SerialName("topic_distribution") val topicDistribution: List<TopicMomentum> = emptyList(),
    @SerialName("monthly_velocity") val monthlyVelocity: List<MonthlyVelocity> = emptyList(),
    @SerialName("hot_keywords") val hotKeywords: List<HotKeyword> = emptyList(),
    @SerialName("editorial_picks") val editorialPicks: List<EditorialPick> = emptyList(),
    val performance: PerformanceInsights? = null,
    @SerialName("queue_health") val queueHealth: QueueHealth = QueueHealth(),
)

@Serializable
data class BriefingTheme(
    val title: String,
    val summary: String,
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class BriefingMustRead(
    @SerialName("paper_id") val paperId: String,
    val why: String,
)

@Serializable
data class WeeklyBriefing(
    @SerialName("week_id") val weekId: String,
    @SerialName("generated_at") val generatedAt: String = "",
    @SerialName("period_start") val periodStart: String = "",
    @SerialName("period_end") val periodEnd: String = "",
    @SerialName("paper_count") val paperCount: Int = 0,
    val headline: String = "",
    val deck: String = "",
    val themes: List<BriefingTheme> = emptyList(),
    @SerialName("must_reads") val mustReads: List<BriefingMustRead> = emptyList(),
    val outlook: String = "",
)

@Serializable
data class WeeklyBriefingsResponse(
    @SerialName("algorithm_version") val algorithmVersion: String = "",
    @SerialName("updated_at") val updatedAt: String = "",
    val briefings: List<WeeklyBriefing> = emptyList(),
)

@Serializable
data class ShowdownMatrixRow(
    val criterion: String = "",
    @SerialName("paper_a") val paperA: String = "",
    @SerialName("paper_b") val paperB: String = "",
)

@Serializable
data class PaperShowdown(
    val id: String = "",
    @SerialName("generated_at") val generatedAt: String = "",
    val topic: String = "",
    @SerialName("shared_keywords") val sharedKeywords: List<String> = emptyList(),
    val title: String = "",
    val question: String = "",
    @SerialName("paper_a_id") val paperAId: String = "",
    @SerialName("paper_b_id") val paperBId: String = "",
    @SerialName("paper_a_title") val paperATitle: String = "",
    @SerialName("paper_b_title") val paperBTitle: String = "",
    @SerialName("paper_a_pitch") val paperAPitch: String = "",
    @SerialName("paper_b_pitch") val paperBPitch: String = "",
    val matrix: List<ShowdownMatrixRow> = emptyList(),
    @SerialName("verdict_a") val verdictA: String = "",
    @SerialName("verdict_b") val verdictB: String = "",
    val synthesis: String = "",
)

@Serializable
data class PaperShowdownsResponse(
    @SerialName("algorithm_version") val algorithmVersion: String = "",
    @SerialName("updated_at") val updatedAt: String? = null,
    val showdowns: List<PaperShowdown> = emptyList(),
)

@Serializable
data class CodeLabTopicCount(
    val topic: String = "",
    val count: Int = 0,
)

@Serializable
data class CodeLabSection(
    val total: Int = 0,
    val topics: List<CodeLabTopicCount> = emptyList(),
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class LineageMonthBucket(
    val month: String = "",
    val count: Int = 0,
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class LineageTopicGroup(
    val topic: String = "",
    val total: Int = 0,
    val months: List<LineageMonthBucket> = emptyList(),
)

@Serializable
data class LineageInstitutionGroup(
    val institution: String = "",
    val count: Int = 0,
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class TechLineageSection(
    @SerialName("by_topic") val byTopic: List<LineageTopicGroup> = emptyList(),
    @SerialName("by_institution") val byInstitution: List<LineageInstitutionGroup> = emptyList(),
)

@Serializable
data class GlossaryEntry(
    val slug: String = "",
    val term: String = "",
    @SerialName("korean_name") val koreanName: String = "",
    val category: String = "",
    val definition: String = "",
    val count: Int = 0,
    @SerialName("recent_30d_count") val recent30dCount: Int = 0,
    val momentum: String = "steady",
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class BestPaperEntry(
    val id: String = "",
    val rank: Int = 1,
    val score: Double = 0.0,
    val topic: String = "",
    val reasons: List<String> = emptyList(),
)

@Serializable
data class BestPapersTopicGroup(
    val topic: String = "",
    val items: List<BestPaperEntry> = emptyList(),
)

@Serializable
data class BestPapersSection(
    val overall: List<BestPaperEntry> = emptyList(),
    @SerialName("by_topic") val byTopic: List<BestPapersTopicGroup> = emptyList(),
)

@Serializable
data class ResearchLabData(
    @SerialName("algorithm_version") val algorithmVersion: String = "",
    @SerialName("generated_at") val generatedAt: String = "",
    @SerialName("total_papers") val totalPapers: Int = 0,
    @SerialName("best_papers") val bestPapers: BestPapersSection? = null,
    @SerialName("code_lab") val codeLab: CodeLabSection = CodeLabSection(),
    val lineage: TechLineageSection = TechLineageSection(),
    val glossary: List<GlossaryEntry> = emptyList(),
)

@Serializable
data class DossierShift(
    val title: String = "",
    val detail: String = "",
    @SerialName("paper_ids") val paperIds: List<String> = emptyList(),
)

@Serializable
data class DossierCourseStep(
    @SerialName("step_label") val stepLabel: String = "",
    @SerialName("paper_id") val paperId: String = "",
    val note: String = "",
)

@Serializable
data class DeepDossier(
    val id: String = "",
    @SerialName("issue_no") val issueNo: Int = 1,
    @SerialName("generated_at") val generatedAt: String = "",
    val topic: String = "",
    @SerialName("paper_count") val paperCount: Int = 0,
    val title: String = "",
    val subtitle: String = "",
    @SerialName("executive_summary") val executiveSummary: String = "",
    @SerialName("three_shifts") val threeShifts: List<DossierShift> = emptyList(),
    @SerialName("adoption_checklist") val adoptionChecklist: List<String> = emptyList(),
    @SerialName("reading_course") val readingCourse: List<DossierCourseStep> = emptyList(),
)

@Serializable
data class DeepDossiersResponse(
    @SerialName("algorithm_version") val algorithmVersion: String = "",
    @SerialName("updated_at") val updatedAt: String? = null,
    val dossiers: List<DeepDossier> = emptyList(),
)

data class HFTrendingEntry(
    val id: String,
    val title: String,
) {
    val url: String
        get() = "https://huggingface.co/papers/$id"
}

object DeskDateFormat {
    private val kstZone = ZoneId.of("Asia/Seoul")
    private val kstFmt = DateTimeFormatter.ofPattern("M/d HH:mm", Locale.KOREA).withZone(kstZone)

    private fun parseInstant(iso: String?): Instant? {
        if (iso.isNullOrBlank()) return null
        return runCatching { Instant.parse(iso) }.getOrNull()
            ?: runCatching { java.time.OffsetDateTime.parse(iso).toInstant() }.getOrNull()
    }

    fun relativeAgo(iso: String?): String {
        val instant = parseInstant(iso) ?: return "확인 중"
        val minutes = Duration.between(instant, Instant.now()).toMinutes().coerceAtLeast(0)
        return when {
            minutes < 1 -> "방금 전"
            minutes < 60 -> "${minutes}분 전"
            minutes < 1440 -> "${minutes / 60}시간 전"
            else -> "${minutes / 1440}일 전"
        }
    }

    fun kstShort(iso: String?): String {
        val instant = parseInstant(iso) ?: return "미정"
        return "${kstFmt.format(instant)} KST"
    }
}
