package com.hundeok.arxivdesk.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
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
import androidx.compose.material.icons.rounded.DarkMode
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.NorthEast
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.data.DeskUiState
import com.hundeok.arxivdesk.model.DeskDateFormat
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LocalDeskPalette

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun InsightsScreen(
    state: DeskUiState,
    listState: LazyListState,
    onToggleTheme: () -> Unit,
    onOpenPaperById: (String) -> Unit,
) {
    val palette = LocalDeskPalette.current
    val paperMap = remember(state.papers) { state.papers.associateBy { it.id } }
    val latestBriefing = state.briefings.firstOrNull()
    val insights = state.insights
    var selectedShowdownIdx by remember { mutableStateOf(0) }

    LazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 112.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        // Screen Header
        item(key = "insights_header") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "RESEARCH RADAR",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                        letterSpacing = 0.8.sp,
                    )
                    Text(
                        text = "인사이트 & 주간 브리핑",
                        fontWeight = FontWeight.ExtraBold,
                        fontSize = 22.sp,
                        color = palette.ink,
                    )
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

        // Weekly Editorial Briefing Card
        if (latestBriefing != null) {
            item(key = "weekly_briefing") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(999.dp))
                            .background(palette.yellow)
                            .padding(horizontal = 12.dp, vertical = 5.dp)
                    ) {
                        Text(
                            text = "✦ WEEKLY BRIEFING",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 11.sp,
                            color = palette.onAccent,
                        )
                    }

                    Spacer(Modifier.height(10.dp))

                    Text(
                        text = "${latestBriefing.weekId} · 발행 ${DeskDateFormat.kstShort(latestBriefing.generatedAt)} · 매주 월요일 자동 발행",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.5.sp,
                        color = palette.indigo,
                    )
                    Spacer(Modifier.height(2.dp))
                    Text(
                        text = "수록 논문 ${latestBriefing.periodStart} ~ ${latestBriefing.periodEnd} · 대표 ${latestBriefing.paperCount}편",
                        fontFamily = FontFamily.Monospace,
                        fontSize = 11.sp,
                        color = palette.muted,
                    )

                    Spacer(Modifier.height(8.dp))

                    Text(
                        text = latestBriefing.headline,
                        fontSize = 20.sp,
                        fontWeight = FontWeight.ExtraBold,
                        lineHeight = 27.sp,
                        color = palette.ink,
                    )

                    Spacer(Modifier.height(8.dp))

                    Text(
                        text = latestBriefing.deck,
                        fontSize = 14.sp,
                        lineHeight = 22.sp,
                        color = palette.muted,
                    )

                    Spacer(Modifier.height(16.dp))

                    // 3 Core Trends
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        latestBriefing.themes.forEachIndexed { idx, theme ->
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(14.dp))
                                    .background(palette.elevated)
                                    .padding(14.dp)
                            ) {
                                Text(
                                    text = "TREND 0${idx + 1}",
                                    fontFamily = FontFamily.Monospace,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 11.sp,
                                    color = palette.indigo,
                                )
                                Spacer(Modifier.height(4.dp))
                                Text(
                                    text = theme.title,
                                    fontWeight = FontWeight.ExtraBold,
                                    fontSize = 16.sp,
                                    color = palette.ink,
                                )
                                Spacer(Modifier.height(6.dp))
                                Text(
                                    text = theme.summary,
                                    fontSize = 13.5.sp,
                                    lineHeight = 20.sp,
                                    color = palette.muted,
                                )
                                if (theme.paperIds.isNotEmpty()) {
                                    Spacer(Modifier.height(10.dp))
                                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                        theme.paperIds.forEach { pid ->
                                            val paper = paperMap[pid]
                                            if (paper != null) {
                                                Surface(
                                                    onClick = { onOpenPaperById(pid) },
                                                    modifier = Modifier.fillMaxWidth(),
                                                    shape = RoundedCornerShape(10.dp),
                                                    color = palette.card,
                                                    border = BorderStroke(1.dp, palette.subtleBorder),
                                                ) {
                                                    Row(
                                                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                                        verticalAlignment = Alignment.CenterVertically,
                                                        horizontalArrangement = Arrangement.SpaceBetween,
                                                    ) {
                                                        Text(
                                                            text = paper.koreanTitle,
                                                            fontWeight = FontWeight.Bold,
                                                            fontSize = 13.sp,
                                                            color = palette.ink,
                                                            maxLines = 2,
                                                            overflow = TextOverflow.Ellipsis,
                                                            modifier = Modifier.weight(1f),
                                                        )
                                                        Spacer(Modifier.width(8.dp))
                                                        Icon(
                                                            Icons.Rounded.NorthEast,
                                                            contentDescription = null,
                                                            tint = palette.muted,
                                                            modifier = Modifier.size(15.dp),
                                                        )
                                                    }
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Editor's Must-Reads
                    if (latestBriefing.mustReads.isNotEmpty()) {
                        Spacer(Modifier.height(18.dp))
                        Text(
                            text = "EDITOR'S MUST-READS",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 11.sp,
                            color = palette.muted,
                            letterSpacing = 0.7.sp,
                        )
                        Spacer(Modifier.height(10.dp))
                        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                            latestBriefing.mustReads.forEachIndexed { idx, mr ->
                                val paper = paperMap[mr.paperId]
                                if (paper != null) {
                                    Surface(
                                        onClick = { onOpenPaperById(mr.paperId) },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(14.dp),
                                        color = palette.mint,
                                    ) {
                                        Column(modifier = Modifier.padding(14.dp)) {
                                            Text(
                                                text = "0${idx + 1} · ${paper.topic}",
                                                fontFamily = FontFamily.Monospace,
                                                fontWeight = FontWeight.Bold,
                                                fontSize = 11.sp,
                                                color = if (palette.isDark) palette.yellow else palette.onAccent.copy(alpha = 0.75f),
                                            )
                                            Spacer(Modifier.height(4.dp))
                                            Text(
                                                text = paper.koreanTitle,
                                                fontWeight = FontWeight.ExtraBold,
                                                fontSize = 14.5.sp,
                                                color = if (palette.isDark) palette.ink else palette.onAccent,
                                            )
                                            Spacer(Modifier.height(4.dp))
                                            Text(
                                                text = mr.why,
                                                fontSize = 12.5.sp,
                                                lineHeight = 18.sp,
                                                color = if (palette.isDark) palette.ink.copy(alpha = 0.85f) else palette.onAccent.copy(alpha = 0.8f),
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // Practical Outlook
                    if (latestBriefing.outlook.isNotBlank()) {
                        Spacer(Modifier.height(16.dp))
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(palette.elevated)
                                .padding(14.dp)
                        ) {
                            Text(
                                text = "실무 시사점",
                                fontWeight = FontWeight.Bold,
                                fontSize = 12.sp,
                                color = palette.coral,
                            )
                            Spacer(Modifier.height(4.dp))
                            Text(
                                text = latestBriefing.outlook,
                                fontSize = 13.5.sp,
                                lineHeight = 21.sp,
                                color = palette.ink,
                            )
                        }
                    }
                }
            }
        }

        // AI Paper VS Showdown Card
        val safeShowdownIdx = selectedShowdownIdx.coerceIn(0, (state.showdowns.size - 1).coerceAtLeast(0))
        val latestShowdown = state.showdowns.getOrNull(safeShowdownIdx)
        if (latestShowdown != null) {
            item(key = "paper_showdown") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    if (state.showdowns.size > 1) {
                        LazyRow(
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                            modifier = Modifier.padding(bottom = 10.dp),
                        ) {
                            items(state.showdowns.indices.toList(), key = { "sh_idx_$it" }) { idx ->
                                val item = state.showdowns[idx]
                                val active = safeShowdownIdx == idx
                                Surface(
                                    onClick = { selectedShowdownIdx = idx },
                                    shape = RoundedCornerShape(999.dp),
                                    color = if (active) palette.ink else palette.elevated,
                                ) {
                                    Text(
                                        text = "#${state.showdowns.size - idx} ${item.topic}",
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold,
                                        color = if (active) palette.paper else palette.ink,
                                    )
                                }
                            }
                        }
                    }
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Box(
                            modifier = Modifier
                                .clip(RoundedCornerShape(999.dp))
                                .background(palette.coral)
                                .padding(horizontal = 11.dp, vertical = 5.dp)
                        ) {
                            Text(
                                text = "⚖️ 논문 대조 분석 · ${latestShowdown.topic}",
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 11.sp,
                                color = palette.onAccent,
                            )
                        }
                        Text(
                            text = "매주 화/금 발행",
                            fontFamily = FontFamily.Monospace,
                            fontSize = 11.sp,
                            color = palette.muted,
                        )
                    }

                    Spacer(Modifier.height(10.dp))
                    Text(
                        text = latestShowdown.title,
                        fontSize = 19.sp,
                        fontWeight = FontWeight.ExtraBold,
                        lineHeight = 25.sp,
                        color = palette.ink,
                    )
                    if (latestShowdown.question.isNotBlank()) {
                        Spacer(Modifier.height(6.dp))
                        Text(
                            text = "Q. ${latestShowdown.question}",
                            fontSize = 13.5.sp,
                            fontWeight = FontWeight.SemiBold,
                            color = palette.indigo,
                        )
                    }

                    Spacer(Modifier.height(14.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        listOf(
                            Triple("PAPER A", latestShowdown.paperATitle to latestShowdown.paperAPitch, latestShowdown.paperAId to palette.blue),
                            Triple("PAPER B", latestShowdown.paperBTitle to latestShowdown.paperBPitch, latestShowdown.paperBId to palette.coral),
                        ).forEach { (badge, titlePitch, idTint) ->
                            val (cTitle, cPitch) = titlePitch
                            val (cId, tint) = idTint
                            Column(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(palette.elevated)
                                    .padding(13.dp)
                            ) {
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(tint)
                                        .padding(horizontal = 8.dp, vertical = 2.dp)
                                ) {
                                    Text(badge, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.ExtraBold, fontSize = 10.sp, color = palette.onAccent)
                                }
                                Spacer(Modifier.height(6.dp))
                                Text(cTitle, fontWeight = FontWeight.ExtraBold, fontSize = 14.5.sp, color = palette.ink)
                                Spacer(Modifier.height(4.dp))
                                Text(cPitch, fontSize = 12.5.sp, lineHeight = 19.sp, color = palette.muted)
                                if (paperMap.containsKey(cId)) {
                                    Spacer(Modifier.height(8.dp))
                                    Surface(
                                        onClick = { onOpenPaperById(cId) },
                                        shape = RoundedCornerShape(8.dp),
                                        color = palette.card,
                                        border = BorderStroke(1.dp, palette.subtleBorder),
                                    ) {
                                        Text(
                                            text = "$badge 전문 보기 ↗",
                                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.Bold,
                                            color = palette.indigo,
                                        )
                                    }
                                }
                            }
                        }
                    }

                    if (latestShowdown.matrix.isNotEmpty()) {
                        Spacer(Modifier.height(14.dp))
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            latestShowdown.matrix.forEach { row ->
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(10.dp))
                                        .background(palette.elevated)
                                        .padding(12.dp)
                                ) {
                                    Text(row.criterion, fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp, color = palette.indigo)
                                    Spacer(Modifier.height(4.dp))
                                    Text("A · ${row.paperA}", fontSize = 12.5.sp, lineHeight = 18.sp, color = palette.ink)
                                    Spacer(Modifier.height(2.dp))
                                    Text("B · ${row.paperB}", fontSize = 12.5.sp, lineHeight = 18.sp, color = palette.ink.copy(alpha = 0.85f))
                                }
                            }
                        }
                    }

                    Spacer(Modifier.height(12.dp))
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(palette.blue)
                                .padding(12.dp)
                        ) {
                            Text("✅ PAPER A를 선택할 팀", fontWeight = FontWeight.ExtraBold, fontSize = 12.sp, color = palette.onAccent)
                            Spacer(Modifier.height(3.dp))
                            Text(latestShowdown.verdictA, fontSize = 12.5.sp, lineHeight = 18.sp, color = palette.onAccent)
                        }
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(palette.mint)
                                .padding(12.dp)
                        ) {
                            Text("✅ PAPER B를 선택할 팀", fontWeight = FontWeight.ExtraBold, fontSize = 12.sp, color = palette.onAccent)
                            Spacer(Modifier.height(3.dp))
                            Text(latestShowdown.verdictB, fontSize = 12.5.sp, lineHeight = 18.sp, color = palette.onAccent)
                        }
                    }

                    if (latestShowdown.synthesis.isNotBlank()) {
                        Spacer(Modifier.height(12.dp))
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(palette.elevated)
                                .padding(13.dp)
                        ) {
                            Text("에디터 종합 판정", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = palette.coral)
                            Spacer(Modifier.height(4.dp))
                            Text(latestShowdown.synthesis, fontSize = 13.sp, lineHeight = 20.sp, color = palette.ink)
                        }
                    }
                }
            }
        }

        // Topic Momentum Bar Chart
        if (insights != null && insights.topicDistribution.isNotEmpty()) {
            item(key = "topic_chart") {
                val maxCount = (insights.topicDistribution.maxOfOrNull { it.count } ?: 1).coerceAtLeast(1)
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Text(
                        text = "TOPIC MOMENTUM",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "${insights.topicDistribution.size}개 연구 축 분포",
                        fontWeight = FontWeight.ExtraBold,
                        fontSize = 17.sp,
                        color = palette.ink,
                    )
                    Text("누적 분포 · 증감은 원문 발표일 기준 최근 30일과 직전 30일의 비중 차이입니다. 표본 부족 시 생략합니다.",
                        fontSize = 12.sp, color = palette.muted)
                    Spacer(Modifier.height(14.dp))

                    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        insights.topicDistribution.take(8).forEach { tm ->
                            val ratio = (tm.count.toFloat() / maxCount.toFloat()).coerceIn(0.06f, 1f)
                            Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                ) {
                                    Text(tm.topic, fontSize = 13.sp, fontWeight = FontWeight.SemiBold, color = palette.ink)
                                    Text(
                                        text = "${tm.count}편 (${tm.sharePct}%)" +
                                            (tm.periodDeltaPct?.takeIf { it != 0.0 }?.let {
                                                " " + String.format(java.util.Locale.ROOT, "%+.1f%%p", it)
                                            } ?: ""),
                                        fontFamily = FontFamily.Monospace,
                                        fontSize = 12.sp,
                                        color = palette.muted,
                                    )
                                }
                                Box(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .height(8.dp)
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(palette.elevated)
                                ) {
                                    Box(
                                        modifier = Modifier
                                            .fillMaxWidth(ratio)
                                            .fillMaxHeight()
                                            .clip(RoundedCornerShape(999.dp))
                                            .background(palette.indigo)
                                    )
                                }
                            }
                        }
                    }
                }
            }
        }

        // Hot Keywords
        if (insights != null && insights.hotKeywords.isNotEmpty()) {
            item(key = "hot_keywords") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Text(
                        text = "HOT KEYWORDS",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                    )
                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "최근 급상승 키워드",
                        fontWeight = FontWeight.ExtraBold,
                        fontSize = 17.sp,
                        color = palette.ink,
                    )
                    Spacer(Modifier.height(12.dp))
                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        insights.hotKeywords.take(14).forEach { kw ->
                            Box(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(999.dp))
                                    .background(palette.elevated)
                                    .padding(horizontal = 12.dp, vertical = 6.dp)
                            ) {
                                Text(
                                    text = "#${kw.keyword} · ${kw.count}",
                                    fontFamily = FontFamily.Monospace,
                                    fontSize = 12.sp,
                                    fontWeight = FontWeight.SemiBold,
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
