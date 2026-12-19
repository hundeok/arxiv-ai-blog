package com.hundeok.arxivdesk.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.rounded.Close
import androidx.compose.material.icons.rounded.DarkMode
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.NorthEast
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.data.DeskUiState
import com.hundeok.arxivdesk.model.DeskDateFormat
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.model.RoleLens
import com.hundeok.arxivdesk.theme.BrandSeal
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LivePulseDot
import com.hundeok.arxivdesk.theme.LocalDeskPalette
import java.text.NumberFormat
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DeskHomeScreen(
    state: DeskUiState,
    listState: LazyListState,
    onRefresh: () -> Unit,
    onToggleSearch: () -> Unit,
    onSearchChange: (String) -> Unit,
    onToggleTheme: () -> Unit,
    onSelectTopic: (String) -> Unit,
    onSelectRoleLens: (RoleLens) -> Unit,
    onToggleOnlyWithCode: () -> Unit,
    onCompleteMorningBrief: () -> Unit,
    onOpenPaper: (PaperMetadata) -> Unit,
    onToggleBookmark: (PaperMetadata) -> Unit,
    onOpenExternalUrl: (String) -> Unit,
) {
    val palette = LocalDeskPalette.current
    val nf = remember { NumberFormat.getNumberInstance(Locale.US) }
    var visibleLimit by remember(state.activeTopic, state.searchQuery, state.onlyWithCode) { mutableIntStateOf(30) }
    var showMorningBrief by remember { mutableStateOf(false) }
    val codePaperCount = remember(state.papers) { state.papers.count { !it.githubUrl.isNullOrBlank() } }
    val shownPapers = remember(state.filteredPapers, visibleLimit) {
        state.filteredPapers.take(visibleLimit)
    }

    if (showMorningBrief && state.papers.isNotEmpty()) {
        MorningBriefDialog(
            papers = state.papers.take(3),
            roleLens = state.roleLens,
            streakCount = state.briefStreakCount,
            onDismiss = { showMorningBrief = false },
            onOpenPaper = { p -> showMorningBrief = false; onOpenPaper(p) },
            onComplete = onCompleteMorningBrief,
        )
    }

    PullToRefreshBox(
        isRefreshing = state.isRefreshing,
        onRefresh = onRefresh,
        modifier = Modifier.fillMaxSize(),
    ) {
        LazyColumn(
            state = listState,
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 10.dp, bottom = 112.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Top Brand Bar
            item(key = "header") {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        BrandSeal(size = 38.dp)
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(
                                text = "ArXiv",
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 18.sp,
                                color = palette.ink,
                                lineHeight = 19.sp,
                            )
                            Text(
                                text = "Research Desk",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 12.sp,
                                color = palette.muted,
                                lineHeight = 14.sp,
                            )
                        }
                    }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Surface(
                            onClick = onToggleSearch,
                            shape = CircleShape,
                            color = palette.card,
                            border = BorderStroke(1.dp, palette.border),
                            modifier = Modifier.size(40.dp),
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(
                                    imageVector = if (state.isSearchOpen) Icons.Rounded.Close else Icons.Rounded.Search,
                                    contentDescription = "검색",
                                    tint = palette.ink,
                                    modifier = Modifier.size(20.dp),
                                )
                            }
                        }
                        Surface(
                            onClick = onToggleTheme,
                            shape = CircleShape,
                            color = palette.card,
                            border = BorderStroke(1.dp, palette.border),
                            modifier = Modifier.size(40.dp),
                        ) {
                            Box(contentAlignment = Alignment.Center) {
                                Icon(
                                    imageVector = if (palette.isDark) Icons.Rounded.LightMode else Icons.Rounded.DarkMode,
                                    contentDescription = "테마 전환",
                                    tint = palette.ink,
                                    modifier = Modifier.size(20.dp),
                                )
                            }
                        }
                    }
                }
            }

            // Expandable Search Bar
            if (state.isSearchOpen) {
                item(key = "search_bar") {
                    OutlinedTextField(
                        value = state.searchQuery,
                        onValueChange = onSearchChange,
                        modifier = Modifier.fillMaxWidth(),
                        placeholder = {
                            Text("논문 제목, 저자, 주제 검색...", color = palette.muted, fontSize = 14.sp)
                        },
                        singleLine = true,
                        shape = RoundedCornerShape(14.dp),
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = palette.card,
                            unfocusedContainerColor = palette.card,
                            focusedBorderColor = palette.indigo,
                            unfocusedBorderColor = palette.border,
                            focusedTextColor = palette.ink,
                            unfocusedTextColor = palette.ink,
                        ),
                        leadingIcon = {
                            Icon(Icons.Rounded.Search, contentDescription = null, tint = palette.muted)
                        },
                        trailingIcon = {
                            if (state.searchQuery.isNotEmpty()) {
                                IconButton(onClick = { onSearchChange("") }) {
                                    Icon(Icons.Rounded.Close, contentDescription = "지우기", tint = palette.muted)
                                }
                            }
                        },
                    )
                }
            }

            // Hero Editorial Card
            item(key = "hero") {
                val scheduleHours = state.status?.scheduleHours ?: 6
                val lastAgo = DeskDateFormat.relativeAgo(state.status?.effectiveRun?.finishedAt)
                val avgQuality = state.insights?.overview?.averageQuality?.toInt() ?: 90
                val totalCount = state.papers.size.takeIf { it > 0 } ?: (state.status?.publishedCount ?: 0)
                val topicTotal = state.topicCounts.size.takeIf { it > 0 } ?: 13

                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            LivePulseDot(color = palette.healthy, size = 7.dp)
                            Spacer(Modifier.width(6.dp))
                            Text(
                                text = "LIVE  ·  ${scheduleHours}H AUTO",
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.Bold,
                                fontSize = 11.sp,
                                color = palette.ink,
                                letterSpacing = 0.6.sp,
                            )
                        }
                        Text(
                            text = "최근 $lastAgo",
                            fontSize = 11.sp,
                            color = palette.muted,
                        )
                    }

                    Spacer(Modifier.height(12.dp))

                    Text(
                        text = buildAnnotatedString {
                            append("오늘의 AI 연구를\n")
                            withStyle(SpanStyle(color = palette.indigo)) {
                                append("맥락까지")
                            }
                            append(" 읽습니다.")
                        },
                        fontSize = 25.sp,
                        fontWeight = FontWeight.ExtraBold,
                        lineHeight = 32.sp,
                        color = palette.ink,
                    )

                    Spacer(Modifier.height(16.dp))

                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(14.dp))
                            .background(palette.elevated)
                            .padding(vertical = 12.dp, horizontal = 8.dp),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                    ) {
                        HeroMetricCell(nf.format(totalCount), "누적 해설")
                        HeroMetricCell(topicTotal.toString(), "연구 축")
                        HeroMetricCell(codePaperCount.toString(), "코드 공개")
                        HeroMetricCell("${avgQuality}점", "평균 품질")
                    }

                    Spacer(Modifier.height(12.dp))

                    Surface(
                        onClick = { showMorningBrief = true },
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(12.dp),
                        color = palette.yellow,
                        border = BorderStroke(1.3.dp, palette.onAccent),
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 11.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            Text(
                                text = "☀️ 오늘의 3분 AI 모닝 브리핑",
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 13.5.sp,
                                color = palette.onAccent,
                            )
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                if (state.briefStreakCount > 0) {
                                    Box(
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(999.dp))
                                            .background(palette.card)
                                            .padding(horizontal = 8.dp, vertical = 2.dp)
                                    ) {
                                        Text(
                                            text = "🔥 ${state.briefStreakCount}일",
                                            fontFamily = FontFamily.Monospace,
                                            fontWeight = FontWeight.Bold,
                                            fontSize = 11.sp,
                                            color = palette.ink,
                                        )
                                    }
                                }
                                Text("→", fontWeight = FontWeight.ExtraBold, color = palette.onAccent)
                            }
                        }
                    }
                }
            }

            // Global HF Trending Ticker
            if (state.hfTrending.isNotEmpty()) {
                item(key = "hf_trending") {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text(
                            text = "🔥 GLOBAL TRENDING · HF DAILY PAPERS",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 11.sp,
                            color = palette.muted,
                            letterSpacing = 0.5.sp,
                        )
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            items(state.hfTrending, key = { it.id }) { item ->
                                Surface(
                                    onClick = { onOpenExternalUrl(item.url) },
                                    shape = RoundedCornerShape(999.dp),
                                    color = palette.card,
                                    border = BorderStroke(1.dp, palette.border),
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 13.dp, vertical = 8.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                    ) {
                                        Text(
                                            text = item.title,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis,
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            color = palette.ink,
                                            modifier = Modifier.width(210.dp),
                                        )
                                        Spacer(Modifier.width(4.dp))
                                        Icon(
                                            Icons.Rounded.NorthEast,
                                            contentDescription = null,
                                            tint = palette.muted,
                                            modifier = Modifier.size(13.dp),
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Role Lens + Code Filter Strip
            item(key = "role_lens") {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    items(RoleLens.entries, key = { it.key }) { lens ->
                        val active = state.roleLens == lens
                        Surface(
                            onClick = { onSelectRoleLens(lens) },
                            shape = RoundedCornerShape(999.dp),
                            color = if (active) palette.yellow else palette.card,
                            border = BorderStroke(1.dp, if (active) palette.onAccent else palette.border),
                        ) {
                            Text(
                                text = lens.label,
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 7.dp),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (active) palette.onAccent else palette.ink,
                            )
                        }
                    }
                    item(key = "only_code") {
                        Surface(
                            onClick = onToggleOnlyWithCode,
                            shape = RoundedCornerShape(999.dp),
                            color = if (state.onlyWithCode) palette.mint else palette.card,
                            border = BorderStroke(1.dp, if (state.onlyWithCode) palette.onAccent else palette.border),
                        ) {
                            Text(
                                text = "🐙 코드 공개 ($codePaperCount)",
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 7.dp),
                                fontSize = 12.sp,
                                fontWeight = FontWeight.Bold,
                                color = if (state.onlyWithCode) palette.onAccent else palette.ink,
                            )
                        }
                    }
                }
            }

            // 13 Research Axis Filter Chips
            item(key = "topics") {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    item(key = "all") {
                        TopicChip(
                            label = "전체",
                            count = state.papers.size,
                            selected = state.activeTopic == "전체",
                            onClick = { onSelectTopic("전체") },
                        )
                    }
                    items(state.topicCounts, key = { it.first }) { (topic, count) ->
                        TopicChip(
                            label = topic,
                            count = count,
                            selected = state.activeTopic == topic,
                            onClick = { onSelectTopic(topic) },
                        )
                    }
                }
            }

            // Feed Header
            item(key = "feed_header") {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(top = 2.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = if (state.activeTopic == "전체") "최신 연구 해설" else state.activeTopic,
                        fontWeight = FontWeight.Bold,
                        fontSize = 14.sp,
                        color = palette.muted,
                    )
                    Text(
                        text = "${nf.format(state.filteredPapers.size)}편",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = palette.indigo,
                    )
                }
            }

            // Loading / Error States
            if (state.isLoading) {
                item(key = "loading") {
                    Box(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 48.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator(color = palette.indigo)
                    }
                }
            } else if (state.errorMessage != null && state.papers.isEmpty()) {
                item(key = "error") {
                    EditorialCard(modifier = Modifier.fillMaxWidth()) {
                        Text("데이터를 불러오지 못했습니다", fontWeight = FontWeight.Bold, color = palette.ink)
                        Spacer(Modifier.height(6.dp))
                        Text(state.errorMessage, fontSize = 13.sp, color = palette.muted)
                        Spacer(Modifier.height(12.dp))
                        Surface(
                            onClick = onRefresh,
                            shape = RoundedCornerShape(10.dp),
                            color = palette.yellow,
                        ) {
                            Text(
                                "다시 시도",
                                modifier = Modifier.padding(horizontal = 16.dp, vertical = 9.dp),
                                fontWeight = FontWeight.Bold,
                                color = palette.onAccent,
                            )
                        }
                    }
                }
            } else {
                // Paper Cards
                items(shownPapers, key = { it.id }) { paper ->
                    PaperFeedCard(
                        paper = paper,
                        roleLens = state.roleLens,
                        isBookmarked = state.bookmarkedIds.contains(paper.id),
                        isRead = state.readIds.contains(paper.id),
                        onClick = { onOpenPaper(paper) },
                        onToggleBookmark = { onToggleBookmark(paper) },
                    )
                }

                // Load More Button
                if (state.filteredPapers.size > visibleLimit) {
                    item(key = "load_more") {
                        val remaining = state.filteredPapers.size - visibleLimit
                        Surface(
                            onClick = { visibleLimit += 30 },
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            color = palette.elevated,
                            border = BorderStroke(1.dp, palette.border),
                        ) {
                            Box(
                                modifier = Modifier.padding(vertical = 14.dp),
                                contentAlignment = Alignment.Center,
                            ) {
                                Text(
                                    text = "해설 더 보기 (+${minOf(30, remaining)}편 · 남은 ${nf.format(remaining)}편)",
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 14.sp,
                                    color = palette.ink,
                                )
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun HeroMetricCell(value: String, label: String) {
    val palette = LocalDeskPalette.current
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        Text(
            text = value,
            fontFamily = FontFamily.Monospace,
            fontWeight = FontWeight.ExtraBold,
            fontSize = 17.sp,
            color = palette.ink,
        )
        Spacer(Modifier.height(2.dp))
        Text(
            text = label,
            fontSize = 11.sp,
            color = palette.muted,
        )
    }
}

@Composable
private fun TopicChip(
    label: String,
    count: Int,
    selected: Boolean,
    onClick: () -> Unit,
) {
    val palette = LocalDeskPalette.current
    val nf = remember { NumberFormat.getNumberInstance(Locale.US) }
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(999.dp),
        color = if (selected) palette.ink else palette.card,
        border = BorderStroke(1.dp, if (selected) palette.ink else palette.border),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = label,
                fontWeight = FontWeight.Bold,
                fontSize = 13.sp,
                color = if (selected) palette.paper else palette.ink,
            )
            Spacer(Modifier.width(5.dp))
            Text(
                text = nf.format(count),
                fontFamily = FontFamily.Monospace,
                fontSize = 11.sp,
                color = if (selected) palette.paper.copy(alpha = 0.72f) else palette.muted,
            )
        }
    }
}

@Composable
fun PaperFeedCard(
    paper: PaperMetadata,
    roleLens: RoleLens = RoleLens.ALL,
    isBookmarked: Boolean,
    isRead: Boolean,
    onClick: () -> Unit,
    onToggleBookmark: () -> Unit,
) {
    val palette = LocalDeskPalette.current
    EditorialCard(
        modifier = Modifier.fillMaxWidth(),
        contentPadding = 16.dp,
        onClick = onClick,
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(
                    text = "#${paper.shortCode}",
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Bold,
                    fontSize = 12.sp,
                    color = palette.indigo,
                )
                Text("·", color = palette.muted, fontSize = 12.sp)
                Text(
                    text = paper.published,
                    fontFamily = FontFamily.Monospace,
                    fontSize = 12.sp,
                    color = palette.muted,
                )
                if (isRead) {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(6.dp))
                            .background(palette.elevated)
                            .padding(horizontal = 6.dp, vertical = 2.dp)
                    ) {
                        Text("읽음", fontSize = 10.sp, fontWeight = FontWeight.SemiBold, color = palette.muted)
                    }
                }
            }

            Box(
                modifier = Modifier
                    .size(32.dp)
                    .clip(CircleShape)
                    .clickable(onClick = onToggleBookmark),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = if (isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                    contentDescription = "북마크",
                    tint = if (isBookmarked) palette.indigo else palette.muted,
                    modifier = Modifier.size(20.dp),
                )
            }
        }

        Spacer(Modifier.height(8.dp))

        // Topic tags + Institution + GitHub Code badges
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            paper.tags.take(2).forEach { tag ->
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(999.dp))
                        .background(palette.yellow)
                        .padding(horizontal = 9.dp, vertical = 3.dp)
                ) {
                    Text(
                        text = tag,
                        fontSize = 11.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.onAccent,
                    )
                }
            }
            if (!paper.institution.isNullOrBlank()) {
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(999.dp))
                        .background(palette.blue)
                        .padding(horizontal = 8.dp, vertical = 3.dp)
                ) {
                    Text(
                        text = "🏛 ${paper.institution}",
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.onAccent,
                        maxLines = 1,
                    )
                }
            }
            if (!paper.githubUrl.isNullOrBlank()) {
                Box(
                    modifier = Modifier
                        .clip(RoundedCornerShape(999.dp))
                        .background(palette.mint)
                        .padding(horizontal = 8.dp, vertical = 3.dp)
                ) {
                    Text(
                        text = "🐙 코드",
                        fontSize = 10.5.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.onAccent,
                    )
                }
            }
        }

        Spacer(Modifier.height(10.dp))

        Text(
            text = paper.koreanTitle,
            fontSize = 17.sp,
            fontWeight = FontWeight.ExtraBold,
            lineHeight = 23.sp,
            color = palette.ink,
        )

        val summary = paper.summaryFor(roleLens)
        if (summary.isNotBlank()) {
            Spacer(Modifier.height(6.dp))
            Text(
                text = summary,
                fontSize = 13.5.sp,
                lineHeight = 20.sp,
                color = palette.muted,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }

        Spacer(Modifier.height(12.dp))

        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = paper.authors.joinToString(", ").ifBlank { "arXiv Authors" },
                fontSize = 12.sp,
                color = palette.muted,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Spacer(Modifier.width(12.dp))
            Text(
                text = "약 ${paper.readingMinutes}분 ↗",
                fontWeight = FontWeight.Bold,
                fontSize = 12.sp,
                color = palette.ink,
            )
        }
    }
}

@Composable
private fun MorningBriefDialog(
    papers: List<PaperMetadata>,
    roleLens: RoleLens,
    streakCount: Int,
    onDismiss: () -> Unit,
    onOpenPaper: (PaperMetadata) -> Unit,
    onComplete: () -> Unit,
) {
    val palette = LocalDeskPalette.current
    var step by remember { mutableIntStateOf(0) }
    var completed by remember { mutableStateOf(false) }

    Dialog(onDismissRequest = onDismiss) {
        EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
            if (completed) {
                Column(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text("✅", fontSize = 36.sp)
                    Spacer(Modifier.height(8.dp))
                    Text("오늘의 3분 AI 브리핑 완료!", fontWeight = FontWeight.ExtraBold, fontSize = 18.sp, color = palette.ink)
                    Spacer(Modifier.height(8.dp))
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(999.dp))
                            .background(palette.yellow)
                            .padding(horizontal = 12.dp, vertical = 5.dp)
                    ) {
                        Text(
                            text = "🔥 연속 학습 ${maxOf(1, streakCount)}일째 (로컬 저장)",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 12.sp,
                            color = palette.onAccent,
                        )
                    }
                    Spacer(Modifier.height(16.dp))
                    Surface(
                        onClick = onDismiss,
                        shape = RoundedCornerShape(12.dp),
                        color = palette.ink,
                    ) {
                        Text(
                            "리서치 데스크로 돌아가기",
                            modifier = Modifier.padding(horizontal = 18.dp, vertical = 10.dp),
                            fontWeight = FontWeight.Bold,
                            color = palette.paper,
                        )
                    }
                }
            } else {
                val current = papers[step.coerceIn(0, papers.lastIndex)]
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    papers.indices.forEach { i ->
                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .height(5.dp)
                                .clip(RoundedCornerShape(999.dp))
                                .background(if (i <= step) palette.yellow else palette.elevated)
                        )
                    }
                }
                Spacer(Modifier.height(12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "☀️ 3-MIN AI BRIEF · ${step + 1} / ${papers.size}",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                    )
                    Text(
                        text = "닫기",
                        fontSize = 12.sp,
                        fontWeight = FontWeight.Bold,
                        color = palette.muted,
                        modifier = Modifier.clickable(onClick = onDismiss),
                    )
                }
                Spacer(Modifier.height(10.dp))
                Text(current.koreanTitle, fontWeight = FontWeight.ExtraBold, fontSize = 17.sp, lineHeight = 23.sp, color = palette.ink)
                Spacer(Modifier.height(6.dp))
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(12.dp))
                        .background(palette.elevated)
                        .padding(12.dp)
                ) {
                    Text(
                        text = current.summaryFor(roleLens).ifBlank { current.originalTitle },
                        fontSize = 13.5.sp,
                        lineHeight = 20.sp,
                        color = palette.ink,
                    )
                }
                Spacer(Modifier.height(14.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "전문 보기 ↗",
                        fontWeight = FontWeight.Bold,
                        fontSize = 13.sp,
                        color = palette.indigo,
                        modifier = Modifier.clickable { onOpenPaper(current) },
                    )
                    Surface(
                        onClick = {
                            if (step + 1 < papers.size) {
                                step += 1
                            } else {
                                onComplete()
                                completed = true
                            }
                        },
                        shape = RoundedCornerShape(10.dp),
                        color = palette.yellow,
                        border = BorderStroke(1.dp, palette.onAccent),
                    ) {
                        Text(
                            text = if (step + 1 < papers.size) "다음 카드 →" else "완료 체크 ✓",
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 13.sp,
                            color = palette.onAccent,
                        )
                    }
                }
            }
        }
    }
}
