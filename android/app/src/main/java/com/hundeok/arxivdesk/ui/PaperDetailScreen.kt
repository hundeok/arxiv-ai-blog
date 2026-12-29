package com.hundeok.arxivdesk.ui

import android.graphics.BitmapFactory
import android.os.Handler
import android.os.Looper
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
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
import androidx.compose.foundation.layout.heightIn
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
import androidx.compose.material.icons.rounded.Stop
import androidx.compose.material.icons.rounded.VolumeUp
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import java.net.HttpURLConnection
import java.net.URL
import java.util.Locale
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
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
    relatedPapers: List<PaperMetadata>,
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
    onOpenRelatedPaper: (PaperMetadata) -> Unit,
    onRetry: () -> Unit,
) {
    val context = LocalContext.current
    var isSpeaking by remember(paper.id) { mutableStateOf(false) }
    var ttsReady by remember { mutableStateOf(false) }
    val finalUtteranceIdRef = remember { mutableStateOf("") }
    val mainHandler = remember { Handler(Looper.getMainLooper()) }
    val tts = remember(context) {
        var engine: TextToSpeech? = null
        engine = TextToSpeech(context.applicationContext) { status ->
            if (status == TextToSpeech.SUCCESS) {
                engine?.language = Locale.KOREA
                engine?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
                    override fun onStart(utteranceId: String?) {}
                    override fun onDone(utteranceId: String?) {
                        if (utteranceId == finalUtteranceIdRef.value) {
                            mainHandler.post { isSpeaking = false }
                        }
                    }
                    @Deprecated("Deprecated in Java")
                    override fun onError(utteranceId: String?) {
                        mainHandler.post { isSpeaking = false }
                    }
                    override fun onError(utteranceId: String?, errorCode: Int) {
                        mainHandler.post { isSpeaking = false }
                    }
                })
                ttsReady = true
            }
        }
        engine
    }

    DisposableEffect(paper.id) {
        onDispose {
            tts.stop()
            isSpeaking = false
        }
    }

    DisposableEffect(Unit) {
        onDispose {
            tts.stop()
            tts.shutdown()
        }
    }

    BackHandler(onBack = {
        tts.stop()
        isSpeaking = false
        onBack()
    })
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
                    onClick = {
                        if (isSpeaking) {
                            tts.stop()
                            isSpeaking = false
                        } else if (ttsReady) {
                            tts.stop()
                            val cleanForSpeech: (String) -> String = { raw ->
                                MarkdownArticleParser.cleanInlineMathAndMarkdown(raw)
                                    .replace(Regex("""https?://\S+"""), " ")
                                    .replace(Regex("""[*_~#`>]"""), "")
                                    .replace(Regex("""^\s*(?:[-•+]|\d+\.)\s+"""), "")
                                    .replace(Regex("""[\p{So}\p{Cn}]"""), "")
                                    .replace(Regex("""\s+"""), " ")
                                    .trim()
                            }
                            val cleanTitle = cleanForSpeech(article?.title ?: paper.koreanTitle)
                            var lastId = ""
                            if (cleanTitle.isNotEmpty()) {
                                lastId = "${paper.id}-title"
                                tts.speak(cleanTitle, TextToSpeech.QUEUE_FLUSH, null, lastId)
                                tts.playSilentUtterance(420L, TextToSpeech.QUEUE_ADD, "${paper.id}-p0")
                            }
                            article?.sections?.forEachIndexed { sIdx, sec ->
                                val heading = cleanForSpeech(sec.heading)
                                if (heading.contains("관련 문서") || heading.contains("AI 패널")) return@forEachIndexed
                                if (heading.isNotEmpty()) {
                                    lastId = "${paper.id}-h$sIdx"
                                    tts.speak(heading, TextToSpeech.QUEUE_ADD, null, lastId)
                                    tts.playSilentUtterance(260L, TextToSpeech.QUEUE_ADD, "${paper.id}-ph$sIdx")
                                }
                                sec.blocks.forEachIndexed { bIdx, b ->
                                    val body = cleanForSpeech(b)
                                    if (body.length >= 4) {
                                        lastId = "${paper.id}-b$sIdx-$bIdx"
                                        tts.speak(body, TextToSpeech.QUEUE_ADD, null, lastId)
                                        tts.playSilentUtterance(160L, TextToSpeech.QUEUE_ADD, "${paper.id}-pb$sIdx-$bIdx")
                                    }
                                }
                            }
                            if (lastId.isNotEmpty()) {
                                finalUtteranceIdRef.value = lastId
                                isSpeaking = true
                            }
                        }
                    },
                    shape = CircleShape,
                    color = if (isSpeaking) palette.coral else palette.card,
                    border = BorderStroke(1.dp, palette.border),
                    modifier = Modifier.size(38.dp),
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            imageVector = if (isSpeaking) Icons.Rounded.Stop else Icons.Rounded.VolumeUp,
                            contentDescription = if (isSpeaking) "읽기 멈춤" else "음성으로 듣기",
                            tint = if (isSpeaking) palette.onAccent else palette.ink,
                            modifier = Modifier.size(19.dp),
                        )
                    }
                }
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
                        if (!paper.institution.isNullOrBlank()) {
                            Text("🏛 ${paper.institution}", fontSize = 12.sp, fontWeight = FontWeight.SemiBold, color = palette.indigo)
                        }
                    }

                    if (!paper.githubUrl.isNullOrBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Surface(
                            onClick = { onOpenUrl(paper.githubUrl) },
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(14.dp),
                            color = palette.mint,
                            border = BorderStroke(1.3.dp, palette.onAccent),
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.SpaceBetween,
                            ) {
                                Text(
                                    "🐙 GitHub 공식 코드 보기",
                                    fontWeight = FontWeight.ExtraBold,
                                    fontSize = 14.sp,
                                    color = palette.onAccent,
                                )
                                Icon(
                                    Icons.Rounded.NorthEast,
                                    contentDescription = null,
                                    tint = palette.onAccent,
                                    modifier = Modifier.size(18.dp),
                                )
                            }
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

            if (!paper.figureUrl.isNullOrBlank()) {
                item(key = "figure_card") {
                    PaperFigureCard(
                        figureUrl = paper.figureUrl,
                        contentDescription = paper.koreanTitle,
                        onOpenUrl = onOpenUrl,
                    )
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

                // Semantic TF-IDF Related Papers Lineage
                if (relatedPapers.isNotEmpty()) {
                    item(key = "related_lineage") {
                        EditorialCard(
                            modifier = Modifier.fillMaxWidth(),
                            backgroundColor = palette.mint,
                            contentPadding = 18.dp,
                        ) {
                            Text(
                                text = "SEMANTIC LINEAGE · TF-IDF RELATED",
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.Bold,
                                fontSize = 10.5.sp,
                                color = palette.onAccent.copy(alpha = 0.75f),
                            )
                            Spacer(Modifier.height(3.dp))
                            Text(
                                text = "함께 읽을 연결 연구",
                                fontSize = 16.5.sp,
                                fontWeight = FontWeight.ExtraBold,
                                color = palette.onAccent,
                            )
                            Spacer(Modifier.height(10.dp))
                            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                relatedPapers.forEach { rel ->
                                    Surface(
                                        onClick = { onOpenRelatedPaper(rel) },
                                        modifier = Modifier.fillMaxWidth(),
                                        shape = RoundedCornerShape(12.dp),
                                        color = palette.card,
                                    ) {
                                        Column(modifier = Modifier.padding(12.dp)) {
                                            Text(
                                                text = rel.tags.take(2).joinToString(" · "),
                                                fontFamily = FontFamily.Monospace,
                                                fontSize = 10.5.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = palette.indigo,
                                            )
                                            Spacer(Modifier.height(3.dp))
                                            Text(
                                                text = rel.koreanTitle,
                                                fontSize = 13.5.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = palette.ink,
                                            )
                                        }
                                    }
                                }
                            }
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
private fun PaperFigureCard(
    figureUrl: String,
    contentDescription: String,
    onOpenUrl: (String) -> Unit,
) {
    val palette = LocalDeskPalette.current
    var bitmap by remember(figureUrl) { mutableStateOf<ImageBitmap?>(null) }

    LaunchedEffect(figureUrl) {
        bitmap = withContext(Dispatchers.IO) {
            runCatching {
                val conn = (URL(figureUrl).openConnection() as HttpURLConnection).apply {
                    connectTimeout = 7000
                    readTimeout = 8000
                    setRequestProperty("User-Agent", "ArXivResearchDesk/1.2")
                }
                if (conn.responseCode != 200) return@runCatching null
                val bytes = conn.inputStream.use { it.readBytes() }
                val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
                var sample = 1
                while (bounds.outWidth / sample > 1400 || bounds.outHeight / sample > 1400) {
                    sample *= 2
                }
                val opts = BitmapFactory.Options().apply { inSampleSize = sample }
                BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)?.asImageBitmap()
            }.getOrNull()
        }
    }

    val loaded = bitmap ?: return
    EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 14.dp) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = "📐 PAPER ARCHITECTURE · ARXIV FIGURE",
                fontFamily = FontFamily.Monospace,
                fontWeight = FontWeight.Bold,
                fontSize = 10.5.sp,
                color = palette.indigo,
            )
            Text(
                text = "원본 확대 ↗",
                fontSize = 11.sp,
                fontWeight = FontWeight.Bold,
                color = palette.muted,
                modifier = Modifier.clickable { onOpenUrl(figureUrl) },
            )
        }
        Spacer(Modifier.height(10.dp))
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(12.dp))
                .background(Color.White)
                .clickable { onOpenUrl(figureUrl) }
                .padding(8.dp),
            contentAlignment = Alignment.Center,
        ) {
            Image(
                bitmap = loaded,
                contentDescription = contentDescription,
                contentScale = ContentScale.Fit,
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 300.dp),
            )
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
