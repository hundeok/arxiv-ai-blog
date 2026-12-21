package com.hundeok.arxivdesk.data

import com.hundeok.arxivdesk.model.AIComment
import com.hundeok.arxivdesk.model.DeepDossiersResponse
import com.hundeok.arxivdesk.model.HFTrendingEntry
import com.hundeok.arxivdesk.model.InsightsData
import com.hundeok.arxivdesk.model.PaperArticle
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.model.PaperSection
import com.hundeok.arxivdesk.model.PaperShowdownsResponse
import com.hundeok.arxivdesk.model.PipelineStatus
import com.hundeok.arxivdesk.model.RelatedExternalLink
import com.hundeok.arxivdesk.model.ResearchLabData
import com.hundeok.arxivdesk.model.WeeklyBriefingsResponse
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

object ArXivApi {
    private const val BASE_URL = "https://arxiv-ai-blog.vercel.app/content"
    private const val REPO_OWNER = "hundeok"
    private const val REPO_NAME = "arxiv-ai-blog"

    val json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        coerceInputValues = true
    }

    suspend fun fetchMetadata(): List<PaperMetadata> =
        json.decodeFromString(fetchText("$BASE_URL/metadata.json"))

    suspend fun fetchPipelineStatus(): PipelineStatus =
        json.decodeFromString(fetchText("$BASE_URL/pipeline-status.json"))

    suspend fun fetchInsights(): InsightsData =
        json.decodeFromString(fetchText("$BASE_URL/insights.json"))

    suspend fun fetchWeeklyBriefings(): WeeklyBriefingsResponse =
        json.decodeFromString(fetchText("$BASE_URL/weekly-briefings.json"))

    suspend fun fetchPaperShowdowns(): PaperShowdownsResponse =
        json.decodeFromString(fetchText("$BASE_URL/paper-showdowns.json"))

    suspend fun fetchResearchLab(): ResearchLabData =
        json.decodeFromString(fetchText("$BASE_URL/research-lab.json"))

    suspend fun fetchDeepDossiers(): DeepDossiersResponse =
        json.decodeFromString(fetchText("$BASE_URL/deep-dossiers.json"))

    suspend fun fetchPaperMarkdown(filename: String): String =
        fetchText("$BASE_URL/$filename")

    @Serializable
    private data class HFRawPaper(val id: String? = null, val title: String? = null)

    @Serializable
    private data class HFRawItem(val paper: HFRawPaper? = null)

    suspend fun fetchHFTrending(): List<HFTrendingEntry> = runCatching {
        val raw = fetchText("https://huggingface.co/api/daily_papers")
        val items = json.decodeFromString<List<HFRawItem>>(raw)
        items.take(15).mapNotNull { entry ->
            val id = entry.paper?.id ?: return@mapNotNull null
            val title = entry.paper.title ?: return@mapNotNull null
            HFTrendingEntry(id = id, title = title)
        }
    }.getOrDefault(emptyList())

    @Serializable
    private data class DispatchPayload(
        val ref: String = "main",
        val inputs: Map<String, String> = emptyMap(),
    )

    suspend fun triggerWorkflow(
        workflowFile: String,
        inputs: Map<String, String>,
        token: String,
    ) = withContext(Dispatchers.IO) {
        val cleanToken = token.trim()
        require(cleanToken.isNotEmpty()) { "GitHub Personal Access Token이 설정되지 않았습니다." }
        val endpoint = "https://api.github.com/repos/$REPO_OWNER/$REPO_NAME/actions/workflows/$workflowFile/dispatches"
        val conn = (URL(endpoint).openConnection() as HttpURLConnection).apply {
            requestMethod = "POST"
            connectTimeout = 15_000
            readTimeout = 20_000
            doOutput = true
            setRequestProperty("Authorization", "Bearer $cleanToken")
            setRequestProperty("Accept", "application/vnd.github+json")
            setRequestProperty("Content-Type", "application/json")
        }
        try {
            val body = json.encodeToString(DispatchPayload(ref = "main", inputs = inputs))
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { it.write(body) }
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("GitHub API 응답 오류 (HTTP $code)")
            }
        } finally {
            conn.disconnect()
        }
    }

    private suspend fun fetchText(urlString: String): String = withContext(Dispatchers.IO) {
        val conn = (URL(urlString).openConnection() as HttpURLConnection).apply {
            requestMethod = "GET"
            connectTimeout = 15_000
            readTimeout = 20_000
            useCaches = false
            setRequestProperty("Cache-Control", "no-cache")
            setRequestProperty("Accept", "application/json, text/plain, */*")
        }
        try {
            val code = conn.responseCode
            if (code !in 200..299) {
                throw IllegalStateException("서버 응답 오류 (HTTP $code)")
            }
            conn.inputStream.bufferedReader(Charsets.UTF_8).use { it.readText() }
        } finally {
            conn.disconnect()
        }
    }
}

object MarkdownArticleParser {
    private val scriptCommentRegex = Regex(
        """<script[^>]*id="ai-comments"[^>]*>([\s\S]*?)</script>""",
        RegexOption.IGNORE_CASE,
    )
    private val fencedJsonRegex = Regex("""```json\s*\n([\s\S]*?)```""", RegexOption.IGNORE_CASE)
    private val linkRegex = Regex("""\[([^\]]+)\]\((https?://[^)]+)\)""")

    fun parse(markdown: String, fallbackTitle: String): PaperArticle {
        var working = markdown
        var comments = emptyList<AIComment>()

        // 1. Extract <script id="ai-comments">...</script>
        scriptCommentRegex.find(working)?.let { m ->
            val raw = m.groupValues[1].trim()
            runCatching { ArXivApi.json.decodeFromString<List<AIComment>>(raw) }
                .onSuccess { comments = it }
            working = working.removeRange(m.range)
        }

        // 2. Fallback: extract fenced ```json ... ``` panel discussions
        if (comments.isEmpty()) {
            fencedJsonRegex.find(working)?.let { m ->
                val raw = m.groupValues[1].trim()
                if (raw.startsWith("[") && raw.contains("\"author\"")) {
                    runCatching { ArXivApi.json.decodeFromString<List<AIComment>>(raw) }
                        .onSuccess { comments = it }
                    working = working.removeRange(m.range)
                }
            }
        }

        var title = fallbackTitle
        var origTitle: String? = null
        var authorsText: String? = null
        var pubDate: String? = null
        var pdfUrl: String? = null
        val relatedLinks = mutableListOf<RelatedExternalLink>()
        val sections = mutableListOf<PaperSection>()

        var currentHeading: String? = null
        val currentBlocks = mutableListOf<String>()
        var inRelated = false

        fun flushSection() {
            val heading = currentHeading
            if (heading != null && currentBlocks.isNotEmpty()) {
                sections.add(
                    PaperSection(
                        id = "${sections.size}-$heading",
                        heading = heading,
                        blocks = currentBlocks.toList(),
                    )
                )
            }
            currentBlocks.clear()
        }

        for (rawLine in working.lines()) {
            val trimmed = rawLine.trim()
            if (trimmed.isEmpty()) continue
            if (trimmed.startsWith("```")) continue

            if (trimmed.startsWith("# ")) {
                title = trimmed.removePrefix("# ").trim()
                continue
            }

            if (trimmed.startsWith("## ")) {
                inRelated = false
                flushSection()
                val nextHeading = trimmed.removePrefix("## ").trim()
                if (nextHeading.contains("AI 패널 토론") && comments.isNotEmpty()) {
                    currentHeading = null
                } else {
                    currentHeading = nextHeading
                }
                continue
            }

            if (trimmed.contains("함께 읽어볼 만한 관련 문서")) {
                inRelated = true
                continue
            }

            if (inRelated && trimmed.startsWith(">")) {
                val content = trimmed.removePrefix(">").trim()
                parseLink(content)?.let { relatedLinks.add(it) }
                continue
            }

            if (trimmed.startsWith(">")) {
                val q = trimmed.removePrefix(">").trim()
                if (q.contains("원본 논문 정보")) continue
                if (q.contains("**제목:**")) {
                    origTitle = q.substringAfter("**제목:**").trim()
                    continue
                }
                if (q.contains("**저자:**")) {
                    authorsText = q.substringAfter("**저자:**").trim()
                    continue
                }
                if (q.contains("**발행일:**")) {
                    pubDate = q.substringAfter("**발행일:**").trim()
                    continue
                }
                if (q.contains("**PDF 링크:**")) {
                    parseLink(q)?.let { pdfUrl = it.url }
                    continue
                }
                if (currentHeading != null) {
                    currentBlocks.add(q)
                }
                continue
            }

            if (currentHeading == null) {
                currentHeading = "핵심 요약"
            }
            currentBlocks.add(trimmed)
        }
        flushSection()

        return PaperArticle(
            title = title,
            originalTitle = origTitle,
            authorsText = authorsText,
            publishedDate = pubDate,
            pdfUrl = pdfUrl,
            sections = sections,
            relatedLinks = relatedLinks,
            aiComments = comments,
            rawMarkdown = working,
        )
    }

    private fun parseLink(text: String): RelatedExternalLink? {
        val m = linkRegex.find(text) ?: return null
        return RelatedExternalLink(title = m.groupValues[1], url = m.groupValues[2])
    }

    fun cleanInlineMathAndMarkdown(raw: String): String {
        var s = raw
        // Clean common inline LaTeX tokens into readable Unicode symbols
        s = s.replace(Regex("""\$\$(.+?)\$\$"""), "$1")
            .replace(Regex("""\$([^$]+)\$"""), "$1")
            .replace("\\times", "×")
            .replace("\\cdot", "·")
            .replace("\\approx", "≈")
            .replace("\\leq", "≤")
            .replace("\\geq", "≥")
            .replace("\\neq", "≠")
            .replace("\\rightarrow", "→")
            .replace("\\leftarrow", "←")
            .replace("\\alpha", "α")
            .replace("\\beta", "β")
            .replace("\\gamma", "γ")
            .replace("\\delta", "δ")
            .replace("\\theta", "θ")
            .replace("\\lambda", "λ")
            .replace("\\sigma", "σ")
            .replace("\\mu", "μ")
            .replace("\\pi", "π")
            .replace("\\infty", "∞")
            .replace("\\pm", "±")
            .replace(Regex("""\\text\{([^}]*)\}"""), "$1")
            .replace(Regex("""\\mathrm\{([^}]*)\}"""), "$1")
            .replace(Regex("""\\mathbf\{([^}]*)\}"""), "$1")
            .replace(Regex("""\\mathcal\{([^}]*)\}"""), "$1")
            .replace(Regex("""\\(?:left|right)"""), "")
            .replace(Regex("""\[([^\]]+)\]\((https?://[^)]+)\)"""), "$1")
        return s.trim()
    }
}
