package com.hundeok.arxivdesk.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.material.icons.rounded.DarkMode
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.NorthEast
import androidx.compose.material.icons.rounded.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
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
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LocalDeskPalette

private enum class AndroidLabStudio(val label: String) {
    BEST("🏆 필독 베스트"),
    CODE("🛠️ 코드 랩"),
    LINEAGE("🧭 기술 계보"),
    GLOSSARY("📖 개념 도감"),
    DOSSIER("🗞️ 특집호"),
}

@Composable
fun ResearchLabScreen(
    state: DeskUiState,
    listState: LazyListState,
    onToggleTheme: () -> Unit,
    onOpenPaper: (PaperMetadata) -> Unit,
    onOpenPaperById: (String) -> Unit,
    onOpenUrl: (String) -> Unit,
) {
    val palette = LocalDeskPalette.current
    val paperMap = remember(state.papers) { state.papers.associateBy { it.id } }
    var studio by remember { mutableStateOf(AndroidLabStudio.BEST) }
    var bestTopic by remember { mutableStateOf("전체 Top 20") }
    var codeTopic by remember { mutableStateOf("전체") }
    var lineageInstMode by remember { mutableStateOf(false) }
    var selectedLineageTopic by remember { mutableStateOf<String?>(null) }
    var glossaryQuery by remember { mutableStateOf("") }
    var selectedDossierIdx by remember { mutableStateOf(0) }

    val lab = state.researchLab
    val allCodePapers = remember(lab, state.papers, paperMap) {
        val ids = lab?.codeLab?.paperIds?.takeIf { it.isNotEmpty() }
            ?: state.papers.filter { !it.githubUrl.isNullOrBlank() }.map { it.id }
        ids.mapNotNull { paperMap[it] }
    }
    val filteredCodePapers = remember(allCodePapers, codeTopic) {
        if (codeTopic == "전체") allCodePapers
        else allCodePapers.filter { it.topic == codeTopic || it.tags.contains(codeTopic) }
    }

    LazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 112.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Header
        item(key = "lab_header") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "RESEARCH LAB · 5-IN-1 STUDIO",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                        letterSpacing = 0.8.sp,
                    )
                    Text(
                        text = "리서치 랩",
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

        // 4-Studio Switcher Pills
        item(key = "lab_tabs") {
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                items(AndroidLabStudio.entries, key = { it.name }) { tab ->
                    val active = studio == tab
                    Surface(
                        onClick = { studio = tab },
                        shape = RoundedCornerShape(999.dp),
                        color = if (active) palette.yellow else palette.card,
                        border = BorderStroke(1.dp, if (active) palette.onAccent else palette.border),
                    ) {
                        Text(
                            text = tab.label,
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 9.dp),
                            fontSize = 13.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = if (active) palette.onAccent else palette.ink,
                        )
                    }
                }
            }
        }

        when (studio) {
            AndroidLabStudio.BEST -> {
                val bestOverall = lab?.bestPapers?.overall ?: emptyList()
                val bestByTopic = lab?.bestPapers?.byTopic ?: emptyList()
                val activeBest = if (bestTopic == "전체 Top 20") {
                    bestOverall
                } else {
                    bestByTopic.firstOrNull { it.topic == bestTopic }?.items ?: bestOverall
                }

                item(key = "best_topics") {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        item(key = "best_all") {
                            LabSmallChip("전체 Top 20", bestTopic == "전체 Top 20") { bestTopic = "전체 Top 20" }
                        }
                        items(bestByTopic, key = { "bt_${it.topic}" }) { grp ->
                            LabSmallChip("${grp.topic} Top ${grp.items.size}", bestTopic == grp.topic) { bestTopic = grp.topic }
                        }
                    }
                }

                if (activeBest.isEmpty()) {
                    item(key = "best_empty") {
                        EditorialCard(modifier = Modifier.fillMaxWidth()) {
                            Text("필독 베스트 큐레이션을 불러오는 중입니다…", color = palette.muted, fontSize = 13.5.sp)
                        }
                    }
                } else {
                    items(activeBest, key = { "best_${bestTopic}_${it.id}" }) { entry ->
                        val paper = paperMap[entry.id]
                        if (paper != null) {
                            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 15.dp) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                    verticalAlignment = Alignment.CenterVertically,
                                ) {
                                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                                        Box(
                                            modifier = Modifier
                                                .clip(RoundedCornerShape(999.dp))
                                                .background(if (entry.rank == 1) palette.yellow else if (entry.rank <= 3) palette.mint else palette.elevated)
                                                .padding(horizontal = 8.dp, vertical = 3.dp)
                                        ) {
                                            Text(
                                                text = "#${entry.rank.toString().padStart(2, '0')}",
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 11.sp,
                                                fontWeight = FontWeight.ExtraBold,
                                                color = if (entry.rank <= 3) palette.onAccent else palette.ink,
                                            )
                                        }
                                        Box(
                                            modifier = Modifier
                                                .clip(RoundedCornerShape(999.dp))
                                                .background(palette.elevated)
                                                .padding(horizontal = 8.dp, vertical = 3.dp)
                                        ) {
                                            Text(paper.topic, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = palette.ink)
                                        }
                                    }
                                    Text(paper.published, fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = palette.muted)
                                }
                                Spacer(Modifier.height(8.dp))
                                Text(paper.koreanTitle, fontWeight = FontWeight.ExtraBold, fontSize = 15.5.sp, color = palette.ink)
                                Spacer(Modifier.height(5.dp))
                                Text(
                                    text = paper.koreanSubtitle,
                                    fontSize = 13.sp,
                                    lineHeight = 19.sp,
                                    color = palette.muted,
                                    maxLines = 2,
                                    overflow = TextOverflow.Ellipsis,
                                )
                                if (entry.reasons.isNotEmpty()) {
                                    Spacer(Modifier.height(8.dp))
                                    LazyRow(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                                        items(entry.reasons, key = { "${entry.id}_$it" }) { reason ->
                                            Box(
                                                modifier = Modifier
                                                    .clip(RoundedCornerShape(999.dp))
                                                    .background(palette.elevated)
                                                    .padding(horizontal = 8.dp, vertical = 3.dp)
                                            ) {
                                                Text(reason, fontFamily = FontFamily.Monospace, fontSize = 10.sp, fontWeight = FontWeight.Bold, color = palette.ink)
                                            }
                                        }
                                    }
                                }
                                Spacer(Modifier.height(10.dp))
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    if (!paper.githubUrl.isNullOrBlank()) {
                                        Surface(
                                            onClick = { onOpenUrl(paper.githubUrl) },
                                            modifier = Modifier.weight(1f),
                                            shape = RoundedCornerShape(10.dp),
                                            color = palette.mint,
                                        ) {
                                            Box(modifier = Modifier.padding(vertical = 9.dp), contentAlignment = Alignment.Center) {
                                                Text("🐙 코드 ↗", fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp, color = palette.onAccent)
                                            }
                                        }
                                    }
                                    Surface(
                                        onClick = { onOpenPaper(paper) },
                                        modifier = Modifier.weight(1f),
                                        shape = RoundedCornerShape(10.dp),
                                        color = palette.yellow,
                                    ) {
                                        Box(modifier = Modifier.padding(vertical = 9.dp), contentAlignment = Alignment.Center) {
                                            Text("해설 읽기 →", fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp, color = palette.onAccent)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            AndroidLabStudio.CODE -> {
                item(key = "code_topics") {
                    LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                        item(key = "all") {
                            LabSmallChip("전체 ${allCodePapers.size}", codeTopic == "전체") { codeTopic = "전체" }
                        }
                        items((lab?.codeLab?.topics ?: emptyList()).take(7), key = { it.topic }) { t ->
                            LabSmallChip("${t.topic} ${t.count}", codeTopic == t.topic) { codeTopic = t.topic }
                        }
                    }
                }

                items(filteredCodePapers.take(24), key = { "code_${it.id}" }) { paper ->
                    EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 15.dp) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(palette.yellow)
                                        .padding(horizontal = 8.dp, vertical = 3.dp)
                                ) {
                                    Text(paper.topic, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = palette.onAccent)
                                }
                                if (!paper.institution.isNullOrBlank()) {
                                    Box(
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(999.dp))
                                            .background(palette.blue)
                                            .padding(horizontal = 8.dp, vertical = 3.dp)
                                    ) {
                                        Text("🏛 ${paper.institution}", fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = palette.onAccent)
                                    }
                                }
                            }
                            Text(paper.published, fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = palette.muted)
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(paper.koreanTitle, fontWeight = FontWeight.ExtraBold, fontSize = 15.5.sp, color = palette.ink)
                        Spacer(Modifier.height(5.dp))
                        Text(
                            text = paper.lens?.eng?.takeIf { it.isNotBlank() } ?: paper.koreanSubtitle,
                            fontSize = 13.sp,
                            lineHeight = 19.sp,
                            color = palette.muted,
                            maxLines = 2,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Spacer(Modifier.height(10.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (!paper.githubUrl.isNullOrBlank()) {
                                Surface(
                                    onClick = { onOpenUrl(paper.githubUrl) },
                                    modifier = Modifier.weight(1f),
                                    shape = RoundedCornerShape(10.dp),
                                    color = palette.mint,
                                ) {
                                    Box(modifier = Modifier.padding(vertical = 9.dp), contentAlignment = Alignment.Center) {
                                        Text("🐙 GitHub 코드 ↗", fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp, color = palette.onAccent)
                                    }
                                }
                            }
                            Surface(
                                onClick = { onOpenPaper(paper) },
                                modifier = Modifier.weight(1f),
                                shape = RoundedCornerShape(10.dp),
                                color = palette.elevated,
                                border = BorderStroke(1.dp, palette.subtleBorder),
                            ) {
                                Box(modifier = Modifier.padding(vertical = 9.dp), contentAlignment = Alignment.Center) {
                                    Text("해설 읽기 →", fontWeight = FontWeight.Bold, fontSize = 12.5.sp, color = palette.ink)
                                }
                            }
                        }
                    }
                }
            }

            AndroidLabStudio.LINEAGE -> {
                val topics = lab?.lineage?.byTopic ?: emptyList()
                val insts = lab?.lineage?.byInstitution ?: emptyList()
                val activeTopic = topics.firstOrNull { it.topic == selectedLineageTopic } ?: topics.firstOrNull()

                item(key = "lineage_mode") {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        LabSmallChip("분야별 연표", !lineageInstMode) { lineageInstMode = false }
                        LabSmallChip("주요 연구소 (${insts.size})", lineageInstMode) { lineageInstMode = true }
                    }
                }

                if (!lineageInstMode) {
                    item(key = "lineage_topics") {
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                            items(topics, key = { it.topic }) { t ->
                                LabSmallChip("${t.topic} ${t.total}", activeTopic?.topic == t.topic) {
                                    selectedLineageTopic = t.topic
                                }
                            }
                        }
                    }
                    if (activeTopic != null) {
                        items(activeTopic.months, key = { "m_${activeTopic.topic}_${it.month}" }) { bucket ->
                            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 15.dp) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.SpaceBetween,
                                ) {
                                    Text(bucket.month, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.ExtraBold, fontSize = 15.sp, color = palette.indigo)
                                    Text("${bucket.count}편 발행", fontFamily = FontFamily.Monospace, fontSize = 11.5.sp, color = palette.muted)
                                }
                                Spacer(Modifier.height(10.dp))
                                Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                                    bucket.paperIds.forEach { pid ->
                                        val p = paperMap[pid]
                                        if (p != null) {
                                            Surface(
                                                onClick = { onOpenPaper(p) },
                                                modifier = Modifier.fillMaxWidth(),
                                                shape = RoundedCornerShape(10.dp),
                                                color = palette.elevated,
                                            ) {
                                                Column(modifier = Modifier.padding(11.dp)) {
                                                    Text(p.koreanTitle, fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = palette.ink)
                                                    Spacer(Modifier.height(2.dp))
                                                    Text(
                                                        text = p.published + (p.institution?.let { " · 🏛 $it" } ?: ""),
                                                        fontFamily = FontFamily.Monospace,
                                                        fontSize = 11.sp,
                                                        color = palette.muted,
                                                    )
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                } else {
                    items(insts, key = { "inst_${it.institution}" }) { inst ->
                        EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 15.dp) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text("🏛 ${inst.institution}", fontWeight = FontWeight.ExtraBold, fontSize = 16.sp, color = palette.ink)
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(palette.yellow)
                                        .padding(horizontal = 9.dp, vertical = 3.dp)
                                ) {
                                    Text("${inst.count}편", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 11.sp, color = palette.onAccent)
                                }
                            }
                            Spacer(Modifier.height(10.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(7.dp)) {
                                inst.paperIds.take(4).forEach { pid ->
                                    val p = paperMap[pid]
                                    if (p != null) {
                                        Surface(
                                            onClick = { onOpenPaper(p) },
                                            modifier = Modifier.fillMaxWidth(),
                                            shape = RoundedCornerShape(10.dp),
                                            color = palette.elevated,
                                        ) {
                                            Row(
                                                modifier = Modifier.padding(11.dp),
                                                verticalAlignment = Alignment.CenterVertically,
                                                horizontalArrangement = Arrangement.SpaceBetween,
                                            ) {
                                                Text(p.koreanTitle, fontWeight = FontWeight.Bold, fontSize = 13.sp, color = palette.ink, maxLines = 2, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                                                Spacer(Modifier.width(8.dp))
                                                Icon(Icons.Rounded.NorthEast, contentDescription = null, tint = palette.muted, modifier = Modifier.size(14.dp))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            AndroidLabStudio.GLOSSARY -> {
                val allTerms = lab?.glossary ?: emptyList()
                val q = glossaryQuery.trim().lowercase()
                val filteredTerms = if (q.isEmpty()) allTerms else allTerms.filter {
                    it.term.lowercase().contains(q) || it.koreanName.lowercase().contains(q) || it.definition.lowercase().contains(q)
                }

                item(key = "glossary_search") {
                    OutlinedTextField(
                        value = glossaryQuery,
                        onValueChange = { glossaryQuery = it },
                        modifier = Modifier.fillMaxWidth(),
                        placeholder = { Text("예: GRPO, RAG, World Model...", color = palette.muted, fontSize = 13.5.sp) },
                        singleLine = true,
                        shape = RoundedCornerShape(14.dp),
                        leadingIcon = { Icon(Icons.Rounded.Search, contentDescription = null, tint = palette.muted) },
                        colors = OutlinedTextFieldDefaults.colors(
                            focusedContainerColor = palette.card,
                            unfocusedContainerColor = palette.card,
                            focusedBorderColor = palette.indigo,
                            unfocusedBorderColor = palette.border,
                            focusedTextColor = palette.ink,
                            unfocusedTextColor = palette.ink,
                        ),
                    )
                }

                items(filteredTerms, key = { "gl_${it.slug}" }) { item ->
                    EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 15.dp) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Box(
                                modifier = Modifier
                                    .clip(RoundedCornerShape(999.dp))
                                    .background(palette.elevated)
                                    .padding(horizontal = 9.dp, vertical = 3.dp)
                            ) {
                                Text(item.category, fontFamily = FontFamily.Monospace, fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = palette.ink)
                            }
                            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                                if (item.momentum == "rising") {
                                    Box(
                                        modifier = Modifier
                                            .clip(RoundedCornerShape(999.dp))
                                            .background(palette.coral)
                                            .padding(horizontal = 8.dp, vertical = 2.dp)
                                    ) {
                                        Text("🔥 급상승", fontSize = 10.5.sp, fontWeight = FontWeight.Bold, color = palette.onAccent)
                                    }
                                }
                                Text("${item.count}편", fontFamily = FontFamily.Monospace, fontSize = 11.5.sp, fontWeight = FontWeight.Bold, color = palette.muted)
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Text(item.term, fontWeight = FontWeight.ExtraBold, fontSize = 16.5.sp, color = palette.ink)
                        Text(item.koreanName, fontWeight = FontWeight.Bold, fontSize = 12.5.sp, color = palette.indigo)
                        Spacer(Modifier.height(6.dp))
                        Text(item.definition, fontSize = 13.sp, lineHeight = 19.sp, color = palette.muted)
                        if (item.paperIds.isNotEmpty()) {
                            Spacer(Modifier.height(10.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                                item.paperIds.take(2).forEach { pid ->
                                    val p = paperMap[pid]
                                    if (p != null) {
                                        Surface(
                                            onClick = { onOpenPaper(p) },
                                            modifier = Modifier.fillMaxWidth(),
                                            shape = RoundedCornerShape(9.dp),
                                            color = palette.elevated,
                                        ) {
                                            Row(
                                                modifier = Modifier.padding(10.dp),
                                                verticalAlignment = Alignment.CenterVertically,
                                                horizontalArrangement = Arrangement.SpaceBetween,
                                            ) {
                                                Text(p.koreanTitle, fontSize = 12.5.sp, fontWeight = FontWeight.Bold, color = palette.ink, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
                                                Spacer(Modifier.width(6.dp))
                                                Icon(Icons.Rounded.NorthEast, contentDescription = null, tint = palette.muted, modifier = Modifier.size(13.dp))
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            AndroidLabStudio.DOSSIER -> {
                val safeIdx = selectedDossierIdx.coerceIn(0, (state.dossiers.size - 1).coerceAtLeast(0))
                val dossier = state.dossiers.getOrNull(safeIdx)
                if (state.dossiers.size > 1) {
                    item(key = "dossier_switcher") {
                        LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                            items(state.dossiers.indices.toList(), key = { "dos_idx_$it" }) { idx ->
                                val d = state.dossiers[idx]
                                LabSmallChip("#${d.issueNo.toString().padStart(2, '0')} ${d.topic}", safeIdx == idx) {
                                    selectedDossierIdx = idx
                                }
                            }
                        }
                    }
                }
                if (dossier != null) {
                    item(key = "dossier_card") {
                        EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(palette.yellow)
                                        .padding(horizontal = 10.dp, vertical = 4.dp)
                                ) {
                                    Text("DEEP DOSSIER #${dossier.issueNo} · ${dossier.topic}", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.ExtraBold, fontSize = 11.sp, color = palette.onAccent)
                                }
                                Text("격주 발행", fontFamily = FontFamily.Monospace, fontSize = 11.sp, color = palette.muted)
                            }
                            Spacer(Modifier.height(10.dp))
                            Text(dossier.title, fontWeight = FontWeight.ExtraBold, fontSize = 19.sp, lineHeight = 26.sp, color = palette.ink)
                            if (dossier.subtitle.isNotBlank()) {
                                Spacer(Modifier.height(5.dp))
                                Text(dossier.subtitle, fontWeight = FontWeight.SemiBold, fontSize = 13.5.sp, color = palette.indigo)
                            }
                            Spacer(Modifier.height(10.dp))
                            Box(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .clip(RoundedCornerShape(12.dp))
                                    .background(palette.elevated)
                                    .padding(13.dp)
                            ) {
                                Text(dossier.executiveSummary, fontSize = 13.5.sp, lineHeight = 20.sp, color = palette.ink)
                            }
                            Spacer(Modifier.height(14.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                dossier.threeShifts.forEachIndexed { idx, shift ->
                                    Column(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(12.dp))
                                            .background(palette.elevated)
                                            .padding(13.dp)
                                    ) {
                                        Text("SHIFT 0${idx + 1}", fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 11.sp, color = palette.indigo)
                                        Spacer(Modifier.height(3.dp))
                                        Text(shift.title, fontWeight = FontWeight.ExtraBold, fontSize = 14.5.sp, color = palette.ink)
                                        Spacer(Modifier.height(4.dp))
                                        Text(shift.detail, fontSize = 13.sp, lineHeight = 19.sp, color = palette.muted)
                                    }
                                }
                            }
                            if (dossier.adoptionChecklist.isNotEmpty()) {
                                Spacer(Modifier.height(14.dp))
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clip(RoundedCornerShape(12.dp))
                                        .background(palette.elevated)
                                        .padding(13.dp),
                                    verticalArrangement = Arrangement.spacedBy(6.dp),
                                ) {
                                    Text("실무 도입 체크리스트", fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp, color = palette.coral)
                                    dossier.adoptionChecklist.forEachIndexed { idx, pt ->
                                        Text("0${idx + 1}. $pt", fontSize = 12.5.sp, lineHeight = 18.sp, color = palette.ink)
                                    }
                                }
                            }
                            if (dossier.readingCourse.isNotEmpty()) {
                                Spacer(Modifier.height(14.dp))
                                Text("4단계 필독 코스", fontWeight = FontWeight.ExtraBold, fontSize = 13.sp, color = palette.indigo)
                                Spacer(Modifier.height(8.dp))
                                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                    dossier.readingCourse.forEach { step ->
                                        val p = paperMap[step.paperId]
                                        if (p != null) {
                                            Surface(
                                                onClick = { onOpenPaperById(step.paperId) },
                                                modifier = Modifier.fillMaxWidth(),
                                                shape = RoundedCornerShape(11.dp),
                                                color = palette.elevated,
                                            ) {
                                                Column(modifier = Modifier.padding(12.dp)) {
                                                    Text(step.stepLabel, fontFamily = FontFamily.Monospace, fontWeight = FontWeight.Bold, fontSize = 11.sp, color = palette.indigo)
                                                    Spacer(Modifier.height(3.dp))
                                                    Text(p.koreanTitle, fontWeight = FontWeight.Bold, fontSize = 13.5.sp, color = palette.ink)
                                                    Spacer(Modifier.height(2.dp))
                                                    Text(step.note, fontSize = 12.sp, color = palette.muted)
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                } else {
                    item(key = "dossier_empty") {
                        EditorialCard(modifier = Modifier.fillMaxWidth()) {
                            Text("에디토리얼 특집 리포트를 불러오는 중입니다.", color = palette.muted, fontSize = 13.5.sp)
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun LabSmallChip(label: String, active: Boolean, onClick: () -> Unit) {
    val palette = LocalDeskPalette.current
    Surface(
        onClick = onClick,
        shape = RoundedCornerShape(999.dp),
        color = if (active) palette.ink else palette.card,
        border = BorderStroke(1.dp, if (active) palette.ink else palette.border),
    ) {
        Text(
            text = label,
            modifier = Modifier.padding(horizontal = 11.dp, vertical = 6.dp),
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
            color = if (active) palette.paper else palette.ink,
        )
    }
}
