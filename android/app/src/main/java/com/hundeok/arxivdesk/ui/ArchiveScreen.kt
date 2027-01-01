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
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.DarkMode
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material.icons.rounded.Lock
import androidx.compose.material.icons.rounded.NorthEast
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.BuildConfig
import com.hundeok.arxivdesk.data.DeskUiState
import com.hundeok.arxivdesk.model.DeskDateFormat
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LivePulseDot
import com.hundeok.arxivdesk.theme.LocalDeskPalette
import java.util.Locale

@Composable
fun ArchiveScreen(
    state: DeskUiState,
    listState: LazyListState,
    onToggleTheme: () -> Unit,
    onOpenUrl: (String) -> Unit,
    onRequestOwnerUnlock: () -> Unit,
    onLockOwner: () -> Unit,
    onSaveToken: (String) -> Unit,
    onTriggerWorkflow: (file: String, inputs: Map<String, String>, label: String) -> Unit,
) {
    val palette = LocalDeskPalette.current
    var versionTapCount by remember { mutableIntStateOf(0) }
    var patInput by remember { mutableStateOf("") }

    val status = state.status
    val run = status?.effectiveRun
    val usage = status?.usageTotal
    val queue = state.insights?.queueHealth
    val perf = state.insights?.performance

    LazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 112.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        // Header
        item(key = "archive_header") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "ARCHIVE STATUS & INFO",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                        letterSpacing = 0.8.sp,
                    )
                    Text(
                        text = "아카이브 현황",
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

        // Engine Status Card
        item(key = "engine_card") {
            val isHealthy = (run?.health ?: "healthy") == "healthy"
            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        LivePulseDot(color = if (isHealthy) palette.healthy else palette.coral, size = 8.dp)
                        Spacer(Modifier.width(6.dp))
                        Text(
                            text = if (isHealthy) "ENGINE ONLINE" else "ATTENTION NEEDED",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 12.5.sp,
                            color = palette.ink,
                        )
                    }
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(999.dp))
                            .background(palette.yellow)
                            .padding(horizontal = 10.dp, vertical = 4.dp)
                    ) {
                        Text(
                            text = "${status?.scheduleHours ?: 6}h 주기",
                            fontWeight = FontWeight.ExtraBold,
                            fontSize = 11.sp,
                            color = palette.onAccent,
                        )
                    }
                }

                Spacer(Modifier.height(14.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    StatTile("${run?.generated ?: 0}편", "최근 발행", Modifier.weight(1f))
                    StatTile("${run?.failed ?: 0}편", "실패", Modifier.weight(1f))
                    StatTile(DeskDateFormat.relativeAgo(run?.finishedAt), "최근 실행", Modifier.weight(1f))
                }

                Spacer(Modifier.height(12.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text("다음 정기 실행", fontSize = 12.5.sp, color = palette.muted)
                    Text(
                        text = DeskDateFormat.kstShort(status?.nextScheduledAt),
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 12.5.sp,
                        color = palette.ink,
                    )
                }
            }
        }

        // AI Transparency & Usage Card
        if (usage != null) {
            item(key = "usage_card") {
                val inputM = usage.promptTokens / 1_000_000.0
                val outputM = usage.outputTokens / 1_000_000.0
                val totalM = usage.totalTokens / 1_000_000.0
                val maxBar = maxOf(inputM, outputM, 0.1)

                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = "AI TRANSPARENCY · USAGE",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 11.sp,
                            color = palette.muted,
                        )
                        Text(
                            text = usage.model ?: "gemini-3.1-flash-lite",
                            fontFamily = FontFamily.Monospace,
                            fontSize = 11.sp,
                            color = palette.muted,
                        )
                    }

                    Spacer(Modifier.height(12.dp))

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        StatTile(String.format(Locale.US, "$%.4f", usage.estimatedUsd), "누적 추정", Modifier.weight(1f))
                        StatTile("${usage.requests}회", "총 호출", Modifier.weight(1f))
                        StatTile(String.format(Locale.US, "%.2fM", totalM), "총 토큰", Modifier.weight(1f))
                    }

                    Spacer(Modifier.height(14.dp))

                    TokenBar("입력 토큰 (M)", inputM, (inputM / maxBar).toFloat(), palette.blue)
                    Spacer(Modifier.height(8.dp))
                    TokenBar("출력 토큰 (M)", outputM, (outputM / maxBar).toFloat(), palette.coral)
                }
            }
        }

        // Archive Ledger
        item(key = "ledger_card") {
            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                Text(
                    text = "ARCHIVE LEDGER",
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Bold,
                    fontSize = 11.sp,
                    color = palette.muted,
                )
                Spacer(Modifier.height(12.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    StatTile("${queue?.published ?: status?.publishedCount ?: state.papers.size}", "공개 해설", Modifier.weight(1f))
                    StatTile("${queue?.pending ?: 0}", "대기 큐", Modifier.weight(1f))
                    StatTile("${queue?.retry ?: status?.retryCount ?: 0}", "재시도", Modifier.weight(1f))
                    StatTile("${queue?.review ?: status?.reviewCount ?: 0}", "검토", Modifier.weight(1f))
                }
            }
        }

        // Reader & Search Pulse (GA4 + GSC)
        if (perf != null) {
            item(key = "pulse_card") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Text(
                            text = "READER & SEARCH PULSE (${perf.windowDays}D)",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 11.sp,
                            color = palette.muted,
                        )
                        Text(
                            text = if (perf.gaReady && perf.searchReady) "GA4 · GSC" else "집계 미확인",
                            fontFamily = FontFamily.Monospace,
                            fontWeight = FontWeight.Bold,
                            fontSize = 11.sp,
                            color = if (perf.gaReady && perf.searchReady) palette.healthy else palette.muted,
                        )
                    }
                    Spacer(Modifier.height(12.dp))
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        StatTile(if (perf.gaReady) "${perf.site28d.pageViews}" else "—", "페이지뷰", Modifier.weight(1f))
                        StatTile(if (perf.searchReady) "${perf.site28d.searchImpressions}" else "—", "검색 노출", Modifier.weight(1f))
                        StatTile(if (perf.searchReady) String.format(Locale.US, "%.2f%%", perf.site28d.avgCtrPct) else "—", "CTR", Modifier.weight(1f))
                        StatTile(if (perf.searchReady) String.format(Locale.US, "%.1f위", perf.site28d.avgPosition) else "—", "평균 순위", Modifier.weight(1f))
                    }
                }
            }
        }

        // About & Policies (Google Play & App Store Compliance)
        item(key = "policies_card") {
            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 18.dp) {
                Text(
                    text = "ABOUT & POLICIES",
                    fontFamily = FontFamily.Monospace,
                    fontWeight = FontWeight.Bold,
                    fontSize = 11.sp,
                    color = palette.muted,
                )
                Spacer(Modifier.height(8.dp))
                Text(
                    text = "ArXiv Research Desk의 해설은 공개 arXiv 논문을 바탕으로 AI가 구조화한 한국어 요약입니다. 원 논문을 대체하지 않으며 모든 글에 원문 PDF 출처를 명시합니다.",
                    fontSize = 13.sp,
                    lineHeight = 20.sp,
                    color = palette.muted,
                )
                Spacer(Modifier.height(14.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    PolicyButton("운영 원칙", "https://arxiv-ai-blog.vercel.app/about/", onOpenUrl, Modifier.weight(1f))
                    PolicyButton("AI·저작권", "https://arxiv-ai-blog.vercel.app/ai-policy/", onOpenUrl, Modifier.weight(1f))
                }
                Spacer(Modifier.height(8.dp))
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    PolicyButton("개인정보처리방침", "https://arxiv-ai-blog.vercel.app/privacy/", onOpenUrl, Modifier.weight(1f))
                    PolicyButton("문의·정정 요청", "https://arxiv-ai-blog.vercel.app/contact/", onOpenUrl, Modifier.weight(1f))
                }
            }
        }

        // Hidden Owner Control Room (Unlocked via 5 taps on version footer + Biometric Auth)
        if (state.isOwnerUnlocked) {
            item(key = "owner_control_room") {
                EditorialCard(
                    modifier = Modifier.fillMaxWidth(),
                    backgroundColor = palette.elevated,
                    contentPadding = 18.dp,
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Icon(Icons.Rounded.Lock, contentDescription = null, tint = palette.indigo, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(
                                text = "OWNER CONTROL ROOM",
                                fontFamily = FontFamily.Monospace,
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 12.sp,
                                color = palette.indigo,
                            )
                        }
                        Surface(
                            onClick = onLockOwner,
                            shape = RoundedCornerShape(8.dp),
                            color = palette.card,
                        ) {
                            Text("잠금", modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp), fontSize = 12.sp, fontWeight = FontWeight.Bold, color = palette.ink)
                        }
                    }

                    Spacer(Modifier.height(12.dp))

                    OutlinedTextField(
                        value = patInput,
                        onValueChange = { patInput = it },
                        modifier = Modifier.fillMaxWidth(),
                        singleLine = true,
                        visualTransformation = PasswordVisualTransformation(),
                        placeholder = {
                            Text(
                                if (state.hasOwnerToken) "토큰 저장됨 (변경하려면 새 PAT 입력)" else "GitHub Fine-Grained PAT 입력 (actions:write)",
                                fontSize = 12.sp,
                            )
                        },
                    )
                    Spacer(Modifier.height(8.dp))
                    Button(
                        onClick = {
                            onSaveToken(patInput)
                            patInput = ""
                        },
                        colors = ButtonDefaults.buttonColors(containerColor = palette.ink, contentColor = palette.paper),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text("PAT 기기 보안 저장", fontWeight = FontWeight.Bold)
                    }

                    if (state.hasOwnerToken) {
                        Spacer(Modifier.height(12.dp))
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            Button(
                                onClick = {
                                    onTriggerWorkflow("update-papers.yml", mapOf("operation" to "publish", "batch_size" to "4"), "논문 4편 즉시 발행")
                                },
                                enabled = !state.isTriggeringWorkflow,
                                colors = ButtonDefaults.buttonColors(containerColor = palette.yellow, contentColor = palette.onAccent),
                                modifier = Modifier.weight(1f),
                            ) {
                                Text("즉시 4편 발행", fontWeight = FontWeight.ExtraBold, fontSize = 12.5.sp)
                            }
                            Button(
                                onClick = {
                                    onTriggerWorkflow("weekly-briefing.yml", mapOf("force" to "true"), "주간 브리핑 갱신")
                                },
                                enabled = !state.isTriggeringWorkflow,
                                colors = ButtonDefaults.buttonColors(containerColor = palette.indigo, contentColor = Color.White),
                                modifier = Modifier.weight(1f),
                            ) {
                                Text("주간 브리핑", fontWeight = FontWeight.Bold, fontSize = 12.5.sp)
                            }
                        }
                        Spacer(Modifier.height(8.dp))
                        Button(
                            onClick = {
                                onTriggerWorkflow("reporting-metrics.yml", emptyMap(), "GA4/GSC 수집")
                            },
                            enabled = !state.isTriggeringWorkflow,
                            colors = ButtonDefaults.buttonColors(containerColor = palette.card, contentColor = palette.ink),
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text("GA4 · Search Console 즉시 수집", fontWeight = FontWeight.Bold, fontSize = 12.5.sp)
                        }
                    }

                    state.ownerFeedback?.let { msg ->
                        Spacer(Modifier.height(10.dp))
                        Text(msg, fontSize = 12.5.sp, color = palette.ink, fontWeight = FontWeight.SemiBold)
                    }
                }
            }
        }

        // Hidden 5-tap Version Footer
        item(key = "version_footer") {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable {
                        versionTapCount += 1
                        if (versionTapCount >= 5) {
                            versionTapCount = 0
                            if (!state.isOwnerUnlocked) onRequestOwnerUnlock()
                        }
                    }
                    .padding(vertical = 12.dp),
                contentAlignment = Alignment.Center,
            ) {
                Text(
                    text = "© ${java.time.Year.now().value} HDC Company · ArXiv Research Desk · v${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})",
                    fontFamily = FontFamily.Monospace,
                    fontSize = 11.5.sp,
                    color = palette.muted.copy(alpha = 0.7f),
                )
            }
        }
    }
}

@Composable
private fun StatTile(value: String, label: String, modifier: Modifier = Modifier) {
    val palette = LocalDeskPalette.current
    Column(
        modifier = modifier
            .clip(RoundedCornerShape(12.dp))
            .background(palette.elevated)
            .padding(horizontal = 10.dp, vertical = 12.dp),
    ) {
        Text(
            text = value,
            fontFamily = FontFamily.Monospace,
            fontWeight = FontWeight.ExtraBold,
            fontSize = 15.sp,
            color = palette.ink,
            maxLines = 1,
        )
        Spacer(Modifier.height(2.dp))
        Text(text = label, fontSize = 11.sp, color = palette.muted, maxLines = 1)
    }
}

@Composable
private fun TokenBar(label: String, valueM: Double, ratio: Float, color: Color) {
    val palette = LocalDeskPalette.current
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(label, fontSize = 11.5.sp, color = palette.muted)
            Text(String.format(Locale.US, "%.2fM", valueM), fontFamily = FontFamily.Monospace, fontSize = 11.5.sp, color = palette.ink)
        }
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(10.dp)
                .clip(RoundedCornerShape(999.dp))
                .background(palette.elevated)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth(ratio.coerceIn(0.05f, 1f))
                    .fillMaxHeight()
                    .clip(RoundedCornerShape(999.dp))
                    .background(color)
            )
        }
    }
}

@Composable
private fun PolicyButton(
    label: String,
    url: String,
    onOpenUrl: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val palette = LocalDeskPalette.current
    Surface(
        onClick = { onOpenUrl(url) },
        modifier = modifier,
        shape = RoundedCornerShape(12.dp),
        color = palette.elevated,
        border = BorderStroke(1.dp, palette.subtleBorder),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 11.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(label, fontSize = 12.5.sp, fontWeight = FontWeight.Bold, color = palette.ink)
            Icon(Icons.Rounded.NorthEast, contentDescription = null, tint = palette.muted, modifier = Modifier.size(14.dp))
        }
    }
}
