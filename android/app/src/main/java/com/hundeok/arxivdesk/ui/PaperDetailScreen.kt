package com.hundeok.arxivdesk.ui

import androidx.activity.compose.BackHandler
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
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.rounded.ChevronLeft
import androidx.compose.material.icons.rounded.CheckCircle
import androidx.compose.material.icons.rounded.Description
import androidx.compose.material.icons.rounded.NorthEast
import androidx.compose.material.icons.rounded.Share
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.data.MarkdownArticleParser
import com.hundeok.arxivdesk.model.PaperArticle
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LocalDeskPalette

@Composable
fun PaperDetailScreen(
    paper: PaperMetadata,
    article: PaperArticle?,
    isLoading: Boolean,
    errorMessage: String?,
    isBookmarked: Boolean,
    isCachedOffline: Boolean,
    fontScale: Float,
    onBack: () -> Unit,
    onCycleFontScale: () -> Unit,
    onToggleBookmark: () -> Unit,
    onShare: () -> Unit,
    onOpenUrl: (String) -> Unit,
    onRetry: () -> Unit,
) {
    BackHandler(onBack = onBack)
    val palette = LocalDeskPalette.current

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(palette.paper)
    ) {
        // Reader Top Toolbar
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Surface(
                onClick = onBack,
                shape = RoundedCornerShape(999.dp),
                color = palette.card,
                border = BorderStroke(1.dp, palette.border),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(
                        Icons.Rounded.ChevronLeft,
                        contentDescription = "목록",
                        tint = palette.ink,
                        modifier = Modifier.size(18.dp),
                    )
                    Text("목록", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = palette.ink)
                }
            }

            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Surface(
                    onClick = onCycleFontScale,
                    shape = CircleShape,
                    color = palette.card,
                    border = BorderStroke(1.dp, palette.border),
                    modifier = Modifier.size(38.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Text("가가", fontWeight = FontWeight.Bold, fontSize = 12.sp, color = palette.ink)
                    }
                }
                Surface(
                    onClick = onToggleBookmark,
                    shape = CircleShape,
                    color = palette.card,
                    border = BorderStroke(1.dp, palette.border),
                    modifier = Modifier.size(38.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = if (isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                            contentDescription = "북마크",
                            tint = if (isBookmarked) palette.indigo else palette.ink,
                            modifier = Modifier.size(19.dp),
                        )
                    }
                }
                Surface(
                    onClick = onShare,
                    shape = CircleShape,
                    color = palette.card,
                    border = BorderStroke(1.dp, palette.border),
                    modifier = Modifier.size(38.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            Icons.Rounded.Share,
                            contentDescription = "공유",
                            tint = palette.ink,
                            modifier = Modifier.size(18.dp),
                        )
                    }
                }
            }
        }

        // Scrollable Article Body
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 4.dp, bottom = 44.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // Article Hero Header Card
            item(key = "header_card") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                            paper.tags.take(3).forEach { tag ->
                                Box(
                                    modifier = Modifier
                                        .clip(RoundedCornerShape(999.dp))
                                        .background(palette.yellow)
                                        .padding(horizontal = 9.dp, vertical = 3.dp)
                                ) {
                                    Text(tag, fontSize = 11.sp, fontWeight = FontWeight.Bold, color = palette.onAccent)
                                }
                            }
                        }
                        if (isCachedOffline) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    Icons.Rounded.CheckCircle,
                                    contentDescription = null,
                                    tint = palette.healthy,
                                    modifier = Modifier.size(14.dp),
                                )
                                Spacer(Modifier.width(4.dp))
                                Text("오프라인", fontSize = 11.sp, fontWeight = FontWeight.Bold, color = palette.healthy)
                            }
                        }
                    }

                    Spacer(Modifier.height(12.dp))

                    Text(
                        text = article?.title ?: paper.koreanTitle,
                        fontSize = (22 * fontScale).sp,
                        fontWeight = FontWeight.ExtraBold,
                        lineHeight = (30 * fontScale).sp,
                        color = palette.ink,
                    )

                    val orig = article?.originalTitle ?: paper.originalTitle
                    if (orig.isNotBlank()) {
                        Spacer(Modifier.height(8.dp))
                        Text(
                            text = orig,
                            fontSize = 13.sp,
                            lineHeight = 19.sp,
                            color = palette.muted,
                        )
                    }

                    Spacer(Modifier.height(10.dp))

                    Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                        Text(paper.published, fontSize = 12.sp, fontFamily = FontFamily.Monospace, color = palette.muted)
                        Text("약 ${paper.readingMinutes}분", fontSize = 12.sp, color = palette.muted)
                        paper.quality?.let {
                            Text("품질 ${it.score}점", fontSize = 12.sp, color = palette.muted)
                        }
                    }

                    val pdfUrl = article?.pdfUrl ?: paper.arxivPdfUrl
                    if (pdfUrl != null) {
                        Spacer(Modifier.height(14.dp))
                        Surface(
                            onClick = { onOpenUrl(pdfUrl) },
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            color = palette.yellow,
                            border = BorderStroke(1.5.dp, palette.onAccent),
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 16.dp, vertical = 13.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Icon(
                                        Icons.Rounded.Description,
                                        contentDescription = null,
                                        tint = palette.onAccent,
                                        modifier = Modifier.size(18.dp),
                                    )
                                    Spacer(Modifier.width(8.dp))
                                    Text(
                                        "arXiv 원문 PDF 바로 보기",
                                        fontWeight = FontWeight.ExtraBold,
                                        fontSize = 14.sp,
                                        color = palette.onAccent,
                                    )
                                }
                                Icon(
                                    Icons.Rounded.NorthEast,
                                    contentDescription = null,
                                    tint = palette.onAccent,
                                    modifier = Modifier.size(18.dp),
                                )
                            }
                        }
                    }
                }
            }

            if (isLoading) {
                item(key = "loading") {
                    Box(
                        modifier = Modifier.fillMaxWidth().padding(vertical = 48.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator(color = palette.indigo)
                    }
                }
            } else if (errorMessage != null) {
                item(key = "error") {
                    EditorialCard(modifier = Modifier.fillMaxWidth()) {
                        Text("해설을 불러오지 못했습니다", fontWeight = FontWeight.Bold, color = palette.ink)
                        Spacer(Modifier.height(6.dp))
                        Text(errorMessage, fontSize = 13.sp, color = palette.muted)
                        Spacer(Modifier.height(12.dp))
                        Surface(
                            onClick = onRetry,
                            shape = RoundedCornerShape(10.dp),
                            color = palette.yellow,
                        ) {
                            Text(
                                "다시 시도",
                                modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
                                fontWeight = FontWeight.Bold,
                                color = palette.onAccent,
                            )
                        }
                    }
                }
            } else if (article != null) {
                // Structured Markdown Section Cards
                items(article.sections, key = { it.id }) { section ->
                    EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                        Text(
                            text = section.heading,
                            fontSize = (17 * fontScale).sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = palette.ink,
                        )
                        Spacer(Modifier.height(10.dp))
                        section.blocks.forEach { rawBlock ->
                            MarkdownBlockRow(rawBlock = rawBlock, fontScale = fontScale)
                            Spacer(Modifier.height(8.dp))
                        }
                    }
                }

                // AI Panel Discussion Cards
                if (article.aiComments.isNotEmpty()) {
                    item(key = "ai_panel") {
                        EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                            Text(
                                text = "💬 AI 패널 토론",
                                fontSize = (17 * fontScale).sp,
                                fontWeight = FontWeight.ExtraBold,
                                color = palette.ink,
                            )
                            Spacer(Modifier.height(12.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                article.aiComments.forEach { c ->
                                    Column(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .clip(RoundedCornerShape(12.dp))
                                            .background(palette.elevated)
                                            .padding(14.dp)
                                    ) {
                                        Row(verticalAlignment = Alignment.CenterVertically) {
                                            Text(c.avatar, fontSize = 16.sp)
                                            Spacer(Modifier.width(6.dp))
                                            Text(
                                                text = c.author,
                                                fontWeight = FontWeight.Bold,
                                                fontSize = 13.5.sp,
                                                color = palette.ink,
                                            )
                                            if (c.role.isNotBlank()) {
                                                Spacer(Modifier.width(6.dp))
                                                Text(c.role, fontSize = 11.5.sp, color = palette.muted)
                                            }
                                        }
                                        Spacer(Modifier.height(6.dp))
                                        Text(
                                            text = renderInlineBold(MarkdownArticleParser.cleanInlineMathAndMarkdown(c.content)),
                                            fontSize = (14.5 * fontScale).sp,
                                            lineHeight = (22 * fontScale).sp,
                                            color = palette.ink,
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                // Related External Links
                if (article.relatedLinks.isNotEmpty()) {
                    item(key = "related_links") {
                        EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                            Text(
                                text = "🔗 함께 읽어볼 만한 관련 문서",
                                fontSize = 16.sp,
                                fontWeight = FontWeight.ExtraBold,
                                color = palette.ink,
                            )
                            Spacer(Modifier.height(10.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                article.relatedLinks.forEach { link ->
                                    Surface(
                                        onClick = { onOpenUrl(link.url) },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp),
                                        color = palette.elevated,
                                    ) {
                                        Row(
                                            modifier = Modifier.padding(12.dp),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                        ) {
                                            Text(
                                                text = link.title,
                                                fontSize = 13.5.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = palette.ink,
                                                modifier = Modifier.weight(1f),
                                            )
                                            Icon(
                                                Icons.Rounded.NorthEast,
                                                contentDescription = null,
                                                tint = palette.muted,
                                                modifier = Modifier.size(16.dp),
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
    }
}

@Composable
private fun MarkdownBlockRow(rawBlock: String, fontScale: Float) {
    val palette = LocalDeskPalette.current
    val trimmed = rawBlock.trim()

    when {
        trimmed.startsWith("### ") -> {
            Text(
                text = MarkdownArticleParser.cleanInlineMathAndMarkdown(trimmed.removePrefix("### ")),
                fontSize = (15.5 * fontScale).sp,
                fontWeight = FontWeight.Bold,
                color = palette.indigo,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        trimmed.startsWith("* ") || trimmed.startsWith("- ") || trimmed.startsWith("• ") -> {
            val content = trimmed.drop(2).trim()
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = "•",
                    fontSize = (15 * fontScale).sp,
                    fontWeight = FontWeight.Bold,
                    color = palette.coral,
                    modifier = Modifier.padding(end = 8.dp),
                )
                Text(
                    text = renderInlineBold(MarkdownArticleParser.cleanInlineMathAndMarkdown(content)),
                    fontSize = (15 * fontScale).sp,
                    lineHeight = (24 * fontScale).sp,
                    color = palette.ink,
                    modifier = Modifier.weight(1f),
                )
            }
        }
        Regex("""^\d+[.)]\s+""").containsMatchIn(trimmed) -> {
            val num = trimmed.substringBefore(" ").trim()
            val content = trimmed.substringAfter(" ").trim()
            Row(modifier = Modifier.fillMaxWidth()) {
                Text(
                    text = num,
                    fontFamily = FontFamily.Monospace,
                    fontSize = (14 * fontScale).sp,
                    fontWeight = FontWeight.Bold,
                    color = palette.indigo,
                    modifier = Modifier.padding(end = 8.dp),
                )
                Text(
                    text = renderInlineBold(MarkdownArticleParser.cleanInlineMathAndMarkdown(content)),
                    fontSize = (15 * fontScale).sp,
                    lineHeight = (24 * fontScale).sp,
                    color = palette.ink,
                    modifier = Modifier.weight(1f),
                )
            }
        }
        else -> {
            Text(
                text = renderInlineBold(MarkdownArticleParser.cleanInlineMathAndMarkdown(trimmed)),
                fontSize = (15 * fontScale).sp,
                lineHeight = (25 * fontScale).sp,
                color = palette.ink,
            )
        }
    }
}

private fun renderInlineBold(text: String): AnnotatedString {
    val boldRegex = Regex("""\*\*([^*]+)\*\*""")
    return buildAnnotatedString {
        var lastIdx = 0
        for (m in boldRegex.findAll(text)) {
            if (m.range.first > lastIdx) {
                append(text.substring(lastIdx, m.range.first))
            }
            withStyle(SpanStyle(fontWeight = FontWeight.Bold)) {
                append(m.groupValues[1])
            }
            lastIdx = m.range.last + 1
        }
        if (lastIdx < text.length) {
            append(text.substring(lastIdx))
        }
    }
}
