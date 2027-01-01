package com.hundeok.arxivdesk.data

import android.app.Application
import android.content.Context
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.hundeok.arxivdesk.model.DeepDossier
import com.hundeok.arxivdesk.model.HFTrendingEntry
import com.hundeok.arxivdesk.model.InsightsData
import com.hundeok.arxivdesk.model.PaperArticle
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.model.PaperShowdown
import com.hundeok.arxivdesk.model.PipelineStatus
import com.hundeok.arxivdesk.model.ResearchLabData
import com.hundeok.arxivdesk.model.RoleLens
import com.hundeok.arxivdesk.model.WeeklyBriefing
import java.time.LocalDate
import com.hundeok.arxivdesk.theme.AppThemeMode
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

enum class DeskTab(val label: String) {
    DESK("데스크"),
    INSIGHTS("인사이트"),
    LAB("랩"),
    LIBRARY("서재"),
    ARCHIVE("아카이브"),
}

data class DeskUiState(
    val papers: List<PaperMetadata> = emptyList(),
    val filteredPapers: List<PaperMetadata> = emptyList(),
    val topicCounts: List<Pair<String, Int>> = emptyList(),
    val activeTopic: String = "전체",
    val roleLens: RoleLens = RoleLens.ALL,
    val onlyWithCode: Boolean = false,
    val briefStreakCount: Int = 0,
    val searchQuery: String = "",
    val isSearchOpen: Boolean = false,
    val status: PipelineStatus? = null,
    val insights: InsightsData? = null,
    val briefings: List<WeeklyBriefing> = emptyList(),
    val showdowns: List<PaperShowdown> = emptyList(),
    val researchLab: ResearchLabData? = null,
    val dossiers: List<DeepDossier> = emptyList(),
    val hfTrending: List<HFTrendingEntry> = emptyList(),
    val isLoading: Boolean = true,
    val isRefreshing: Boolean = false,
    val errorMessage: String? = null,
    val bookmarkedIds: Set<String> = emptySet(),
    val readIds: Set<String> = emptySet(),
    val cachedArticleIds: Set<String> = emptySet(),
    val themeMode: AppThemeMode = AppThemeMode.LIGHT,
    val readerFontScale: Float = 1.0f,
    val selectedTab: DeskTab = DeskTab.DESK,
    val activePaper: PaperMetadata? = null,
    val activeArticle: PaperArticle? = null,
    val isArticleLoading: Boolean = false,
    val articleError: String? = null,
    val isOwnerUnlocked: Boolean = false,
    val hasOwnerToken: Boolean = false,
    val isTriggeringWorkflow: Boolean = false,
    val ownerFeedback: String? = null,
)

class DeskViewModel(application: Application) : AndroidViewModel(application) {
    private val prefs = application.getSharedPreferences("arxiv_desk_prefs", Context.MODE_PRIVATE)
    private val ownerVault = OwnerVault(application)
    private val vaultStatus = runCatching { ownerVault.read().isNotBlank() }
    private val cacheDir = File(application.cacheDir, "articles").apply { mkdirs() }
    private val indexFile = File(application.cacheDir, "desk-index-v1.json")

    private val _uiState = MutableStateFlow(
        DeskUiState(
            bookmarkedIds = prefs.getStringSet("bookmarks", emptySet())?.toSet() ?: emptySet(),
            readIds = prefs.getStringSet("read_ids", emptySet())?.toSet() ?: emptySet(),
            cachedArticleIds = cacheDir.listFiles()?.filter { it.extension == "md" && it.length() > 0 }
                ?.map { it.nameWithoutExtension }?.toSet() ?: emptySet(),
            themeMode = AppThemeMode.fromKey(prefs.getString("theme_mode", AppThemeMode.LIGHT.prefKey)),
            readerFontScale = prefs.getFloat("reader_font_scale", 1.0f),
            roleLens = RoleLens.fromKey(prefs.getString("role_lens", RoleLens.ALL.key)),
            briefStreakCount = prefs.getInt("brief_streak_count", 0),
            hasOwnerToken = vaultStatus.getOrDefault(false),
            ownerFeedback = if (vaultStatus.isFailure) "보안 저장소를 열 수 없습니다. PAT를 다시 저장하세요." else null,
        )
    )
    val uiState: StateFlow<DeskUiState> = _uiState.asStateFlow()

    init {
        refreshAll(initial = true)
    }

    fun refreshAll(initial: Boolean = false) {
        viewModelScope.launch {
            if (initial) {
                val cached = withContext(Dispatchers.IO) { DeskCache.restore(indexFile) }
                if (cached != null) _uiState.update { state ->
                    if (state.papers.isNotEmpty()) state else state.copy(
                        papers = cached,
                        filteredPapers = computeFiltered(cached, state.activeTopic, state.searchQuery, state.onlyWithCode),
                        topicCounts = cached.groupingBy { it.topic }.eachCount().toList().sortedByDescending { it.second },
                    )
                }
            }
            _uiState.update {
                it.copy(
                    isLoading = initial && it.papers.isEmpty(),
                    isRefreshing = !initial,
                    errorMessage = null,
                )
            }
            runCatching {
                coroutineScope {
                    val papersDef = async { ArXivApi.fetchMetadata() }
                    val statusDef = async { runCatching { ArXivApi.fetchPipelineStatus() }.getOrNull() }
                    val insightsDef = async { runCatching { ArXivApi.fetchInsights() }.getOrNull() }
                    val briefingsDef = async { runCatching { ArXivApi.fetchWeeklyBriefings() }.getOrNull() }
                    val showdownsDef = async { runCatching { ArXivApi.fetchPaperShowdowns() }.getOrNull() }
                    val labDef = async { runCatching { ArXivApi.fetchResearchLab() }.getOrNull() }
                    val dossiersDef = async { runCatching { ArXivApi.fetchDeepDossiers() }.getOrNull() }
                    val hfDef = async { ArXivApi.fetchHFTrending() }

                    val papers = papersDef.await()
                    withContext(Dispatchers.IO) {
                        check(DeskCache.valid(papers)) { "잘못된 논문 목록" }
                        DeskCache.save(indexFile, papers)
                    }
                    val status = statusDef.await()
                    val insights = insightsDef.await()
                    val briefings = briefingsDef.await()?.briefings ?: emptyList()
                    val showdowns = showdownsDef.await()?.showdowns ?: emptyList()
                    val labData = labDef.await()
                    val dossiers = dossiersDef.await()?.dossiers ?: emptyList()
                    val hf = hfDef.await()

                    val topicCounts = papers.groupingBy { it.topic }.eachCount()
                        .entries.sortedByDescending { it.value }
                        .map { it.key to it.value }

                    _uiState.update { state ->
                        val filtered = computeFiltered(papers, state.activeTopic, state.searchQuery, state.onlyWithCode)
                        state.copy(
                            papers = papers,
                            filteredPapers = filtered,
                            topicCounts = topicCounts,
                            status = status ?: state.status,
                            insights = insights ?: state.insights,
                            briefings = if (briefings.isNotEmpty()) briefings else state.briefings,
                            showdowns = if (showdowns.isNotEmpty()) showdowns else state.showdowns,
                            researchLab = labData ?: state.researchLab,
                            dossiers = if (dossiers.isNotEmpty()) dossiers else state.dossiers,
                            hfTrending = if (hf.isNotEmpty()) hf else state.hfTrending,
                            isLoading = false,
                            isRefreshing = false,
                            errorMessage = null,
                        )
                    }
                }
            }.onFailure { err ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        isRefreshing = false,
                        errorMessage = err.message ?: "네트워크 연결을 확인해 주세요.",
                    )
                }
            }
        }
    }

    private fun computeFiltered(
        papers: List<PaperMetadata>,
        topic: String,
        query: String,
        onlyWithCode: Boolean = false,
    ): List<PaperMetadata> {
        val q = query.trim().lowercase()
        return papers.filter { p ->
            val topicOk = topic == "전체" || p.topic == topic || p.tags.contains(topic)
            if (!topicOk) return@filter false
            if (onlyWithCode && p.githubUrl.isNullOrBlank()) return@filter false
            if (q.isEmpty()) return@filter true
            p.koreanTitle.lowercase().contains(q) ||
                p.originalTitle.lowercase().contains(q) ||
                p.koreanSubtitle.lowercase().contains(q) ||
                (p.institution?.lowercase()?.contains(q) == true) ||
                p.topic.lowercase().contains(q) ||
                p.authors.any { it.lowercase().contains(q) } ||
                p.tags.any { it.lowercase().contains(q) }
        }
    }

    fun selectTab(tab: DeskTab) {
        _uiState.update { it.copy(selectedTab = tab) }
    }

    fun selectTopic(topic: String) {
        _uiState.update { state ->
            state.copy(
                activeTopic = topic,
                filteredPapers = computeFiltered(state.papers, topic, state.searchQuery, state.onlyWithCode),
            )
        }
    }

    fun selectRoleLens(lens: RoleLens) {
        prefs.edit().putString("role_lens", lens.key).apply()
        _uiState.update { it.copy(roleLens = lens) }
    }

    fun toggleOnlyWithCode() {
        _uiState.update { state ->
            val next = !state.onlyWithCode
            state.copy(
                onlyWithCode = next,
                filteredPapers = computeFiltered(state.papers, state.activeTopic, state.searchQuery, next),
            )
        }
    }

    fun markMorningBriefCompleted() {
        val today = LocalDate.now().toString()
        val last = prefs.getString("brief_last_date", "") ?: ""
        if (last == today) return
        val yesterday = LocalDate.now().minusDays(1).toString()
        val prev = prefs.getInt("brief_streak_count", 0)
        val next = if (last == yesterday) prev + 1 else 1
        prefs.edit().putInt("brief_streak_count", next).putString("brief_last_date", today).apply()
        _uiState.update { it.copy(briefStreakCount = next) }
    }

    fun relatedPapersFor(paper: PaperMetadata, limit: Int = 3): List<PaperMetadata> {
        val all = _uiState.value.papers
        if (paper.relatedIds.isNotEmpty()) {
            val map = all.associateBy { it.id }
            val resolved = paper.relatedIds.mapNotNull { map[it] }
            if (resolved.isNotEmpty()) return resolved.take(limit)
        }
        val tagSet = paper.tags.toSet()
        return all.filter { it.id != paper.id && it.tags.any(tagSet::contains) }
            .sortedByDescending { it.tags.count(tagSet::contains) }
            .take(limit)
    }

    fun updateSearchQuery(query: String) {
        _uiState.update { state ->
            state.copy(
                searchQuery = query,
                filteredPapers = computeFiltered(state.papers, state.activeTopic, query, state.onlyWithCode),
            )
        }
    }

    fun toggleSearchBar() {
        _uiState.update { state ->
            val nextOpen = !state.isSearchOpen
            val nextQuery = if (nextOpen) state.searchQuery else ""
            state.copy(
                isSearchOpen = nextOpen,
                searchQuery = nextQuery,
                filteredPapers = computeFiltered(state.papers, state.activeTopic, nextQuery, state.onlyWithCode),
            )
        }
    }

    fun toggleLightDark() {
        val next = if (_uiState.value.themeMode == AppThemeMode.DARK) AppThemeMode.LIGHT else AppThemeMode.DARK
        prefs.edit().putString("theme_mode", next.prefKey).apply()
        _uiState.update { it.copy(themeMode = next) }
    }

    fun cycleFontScale() {
        val next = when {
            _uiState.value.readerFontScale < 1.05f -> 1.12f
            _uiState.value.readerFontScale < 1.18f -> 1.24f
            else -> 0.94f
        }
        prefs.edit().putFloat("reader_font_scale", next).apply()
        _uiState.update { it.copy(readerFontScale = next) }
    }

    fun openPaperById(paperId: String) {
        val paper = _uiState.value.papers.firstOrNull { it.id == paperId } ?: return
        openPaper(paper)
    }

    fun openPaper(paper: PaperMetadata) {
        val updatedReads = _uiState.value.readIds + paper.id
        prefs.edit().putStringSet("read_ids", updatedReads).apply()
        _uiState.update {
            it.copy(
                activePaper = paper,
                activeArticle = null,
                isArticleLoading = true,
                articleError = null,
                readIds = updatedReads,
            )
        }
        viewModelScope.launch {
            val cacheFile = File(cacheDir, "${paper.id}.md")
            val cachedMd = withContext(Dispatchers.IO) {
                if (cacheFile.exists()) runCatching { cacheFile.readText(Charsets.UTF_8) }.getOrNull()?.takeIf { it.isNotBlank() } else null
            }
            if (cachedMd != null) {
                val parsed = withContext(Dispatchers.Default) {
                    MarkdownArticleParser.parse(cachedMd, paper.koreanTitle)
                }
                _uiState.update {
                    it.copy(activeArticle = parsed, isArticleLoading = false, articleError = null)
                }
                return@launch
            }
            runCatching {
                val md = ArXivApi.fetchPaperMarkdown(paper.filename)
                val saved = withContext(Dispatchers.IO) { DeskCache.write(cacheFile, md) }
                val parsed = withContext(Dispatchers.Default) {
                    MarkdownArticleParser.parse(md, paper.koreanTitle)
                }
                _uiState.update {
                    it.copy(
                        activeArticle = parsed,
                        isArticleLoading = false,
                        articleError = null,
                        cachedArticleIds = if (saved) it.cachedArticleIds + paper.id else it.cachedArticleIds,
                    )
                }
            }.onFailure { err ->
                _uiState.update {
                    it.copy(
                        isArticleLoading = false,
                        articleError = err.message ?: "논문 본문을 불러오지 못했습니다.",
                    )
                }
            }
        }
    }

    fun closePaper() {
        _uiState.update { it.copy(activePaper = null, activeArticle = null, articleError = null) }
    }

    fun toggleBookmark(paper: PaperMetadata) {
        val current = _uiState.value.bookmarkedIds
        val adding = !current.contains(paper.id)
        val next = if (adding) current + paper.id else current - paper.id
        prefs.edit().putStringSet("bookmarks", next).apply()
        _uiState.update { it.copy(bookmarkedIds = next) }

        if (adding) {
            // Auto-cache Markdown for guaranteed offline reading
            viewModelScope.launch(Dispatchers.IO) {
                val cacheFile = File(cacheDir, "${paper.id}.md")
                if (cacheFile.length() == 0L) {
                    runCatching {
                        val md = ArXivApi.fetchPaperMarkdown(paper.filename)
                        if (DeskCache.write(cacheFile, md)) {
                            _uiState.update { it.copy(cachedArticleIds = it.cachedArticleIds + paper.id) }
                        }
                    }
                }
            }
        }
    }

    // Owner Control Room (hidden 5-tap + biometric auth)
    fun unlockOwnerMode() {
        _uiState.update { it.copy(isOwnerUnlocked = true, ownerFeedback = null) }
    }

    fun lockOwnerMode() {
        _uiState.update { it.copy(isOwnerUnlocked = false) }
    }

    fun saveOwnerToken(token: String) {
        val cleaned = token.trim()
        runCatching { ownerVault.save(cleaned) }.onFailure {
            _uiState.update { it.copy(ownerFeedback = "토큰 저장에 실패했습니다. 다시 시도하세요.") }
            return
        }
        _uiState.update {
            it.copy(
                hasOwnerToken = cleaned.isNotEmpty(),
                ownerFeedback = if (cleaned.isNotEmpty()) "GitHub PAT가 기기 보안 저장소에 저장되었습니다." else "저장된 토큰이 삭제되었습니다.",
            )
        }
    }

    fun triggerOwnerWorkflow(file: String, inputs: Map<String, String>, label: String) {
        if (!_uiState.value.isOwnerUnlocked) return
        val token = runCatching { ownerVault.read() }.getOrNull()
        if (token.isNullOrBlank()) {
            _uiState.update { it.copy(hasOwnerToken = false, ownerFeedback = "PAT를 다시 저장하세요.") }
            return
        }
        viewModelScope.launch {
            _uiState.update { it.copy(isTriggeringWorkflow = true, ownerFeedback = null) }
            runCatching {
                ArXivApi.triggerWorkflow(file, inputs, token)
            }.onSuccess {
                _uiState.update {
                    it.copy(
                        isTriggeringWorkflow = false,
                        ownerFeedback = "✅ [$label] 워크플로우 실행 요청을 보냈습니다.",
                    )
                }
            }.onFailure { err ->
                _uiState.update {
                    it.copy(
                        isTriggeringWorkflow = false,
                        ownerFeedback = "⚠️ 실패: ${err.message}",
                    )
                }
            }
        }
    }
}
