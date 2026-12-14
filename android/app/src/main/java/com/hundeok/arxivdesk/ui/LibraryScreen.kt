package com.hundeok.arxivdesk.ui

import androidx.compose.foundation.BorderStroke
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
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.rounded.DarkMode
import androidx.compose.material.icons.rounded.LightMode
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.data.DeskUiState
import com.hundeok.arxivdesk.model.PaperMetadata
import com.hundeok.arxivdesk.theme.EditorialCard
import com.hundeok.arxivdesk.theme.LocalDeskPalette

@Composable
fun LibraryScreen(
    state: DeskUiState,
    listState: LazyListState,
    onToggleTheme: () -> Unit,
    onOpenPaper: (PaperMetadata) -> Unit,
    onToggleBookmark: (PaperMetadata) -> Unit,
) {
    val palette = LocalDeskPalette.current
    val bookmarkedPapers = remember(state.papers, state.bookmarkedIds) {
        state.papers.filter { state.bookmarkedIds.contains(it.id) }
    }

    LazyColumn(
        state = listState,
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(start = 18.dp, end = 18.dp, top = 12.dp, bottom = 112.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item(key = "library_header") {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column {
                    Text(
                        text = "OFFLINE LIBRARY",
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        fontSize = 11.sp,
                        color = palette.indigo,
                        letterSpacing = 0.8.sp,
                    )
                    Text(
                        text = "내 서재 (${bookmarkedPapers.size})",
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

        item(key = "library_banner") {
            EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 16.dp) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column {
                        Text("오프라인 자동 캐시", fontWeight = FontWeight.Bold, fontSize = 14.sp, color = palette.ink)
                        Spacer(Modifier.height(3.dp))
                        Text(
                            "북마크한 논문은 기기에 저장되어 인터넷 없이도 바로 열립니다.",
                            fontSize = 12.5.sp,
                            color = palette.muted,
                        )
                    }
                }
            }
        }

        if (bookmarkedPapers.isEmpty()) {
            item(key = "empty") {
                EditorialCard(modifier = Modifier.fillMaxWidth(), contentPadding = 28.dp) {
                    Column(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        Icon(
                            Icons.Outlined.BookmarkBorder,
                            contentDescription = null,
                            tint = palette.muted,
                            modifier = Modifier.size(42.dp),
                        )
                        Spacer(Modifier.height(12.dp))
                        Text("아직 저장된 논문이 없습니다", fontWeight = FontWeight.Bold, fontSize = 16.sp, color = palette.ink)
                        Spacer(Modifier.height(6.dp))
                        Text(
                            "데스크에서 논문 카드 우측 북마크를 누르면 오프라인 서재에 자동 보관됩니다.",
                            fontSize = 13.sp,
                            color = palette.muted,
                        )
                    }
                }
            }
        } else {
            items(bookmarkedPapers, key = { it.id }) { paper ->
                PaperFeedCard(
                    paper = paper,
                    isBookmarked = true,
                    isRead = state.readIds.contains(paper.id),
                    onClick = { onOpenPaper(paper) },
                    onToggleBookmark = { onToggleBookmark(paper) },
                )
            }
        }
    }
}
