package com.hundeok.arxivdesk.ui

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideOutHorizontally
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.runtime.remember
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.Science
import androidx.compose.material.icons.outlined.Speed
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.hundeok.arxivdesk.data.DeskTab
import com.hundeok.arxivdesk.data.DeskViewModel
import com.hundeok.arxivdesk.theme.LocalDeskPalette
import kotlinx.coroutines.launch

@Composable
fun ArXivDeskRoot(
    viewModel: DeskViewModel,
    onOpenUrl: (String) -> Unit,
    onSharePaper: (title: String, url: String) -> Unit,
    onRequestBiometricUnlock: () -> Unit,
) {
    val state by viewModel.uiState.collectAsState()
    val palette = LocalDeskPalette.current
    val scope = rememberCoroutineScope()

    val deskListState = rememberLazyListState()
    val insightsListState = rememberLazyListState()
    val labListState = rememberLazyListState()
    val libraryListState = rememberLazyListState()
    val archiveListState = rememberLazyListState()

    Box(
        modifier = Modifier
            .fillMaxSize()
            .background(palette.paper)
            .statusBarsPadding()
    ) {
        // Centered max-width container (looks editorial on both phones & Android tablets!)
        Box(
            modifier = Modifier
                .fillMaxSize()
                .align(Alignment.TopCenter),
            contentAlignment = Alignment.TopCenter,
        ) {
            Box(modifier = Modifier.widthIn(max = 760.dp).fillMaxSize()) {
                when (state.selectedTab) {
                    DeskTab.DESK -> DeskHomeScreen(
                        state = state,
                        listState = deskListState,
                        onRefresh = { viewModel.refreshAll() },
                        onToggleSearch = { viewModel.toggleSearchBar() },
                        onSearchChange = { viewModel.updateSearchQuery(it) },
                        onToggleTheme = { viewModel.toggleLightDark() },
                        onSelectTopic = { viewModel.selectTopic(it) },
                        onSelectRoleLens = { viewModel.selectRoleLens(it) },
                        onToggleOnlyWithCode = { viewModel.toggleOnlyWithCode() },
                        onCompleteMorningBrief = { viewModel.markMorningBriefCompleted() },
                        onOpenPaper = { viewModel.openPaper(it) },
                        onToggleBookmark = { viewModel.toggleBookmark(it) },
                        onOpenExternalUrl = onOpenUrl,
                    )
                    DeskTab.INSIGHTS -> InsightsScreen(
                        state = state,
                        listState = insightsListState,
                        onToggleTheme = { viewModel.toggleLightDark() },
                        onOpenPaperById = { viewModel.openPaperById(it) },
                    )
                    DeskTab.LAB -> ResearchLabScreen(
                        state = state,
                        listState = labListState,
                        onToggleTheme = { viewModel.toggleLightDark() },
                        onOpenPaper = { viewModel.openPaper(it) },
                        onOpenPaperById = { viewModel.openPaperById(it) },
                        onOpenUrl = onOpenUrl,
                    )
                    DeskTab.LIBRARY -> LibraryScreen(
                        state = state,
                        listState = libraryListState,
                        onToggleTheme = { viewModel.toggleLightDark() },
                        onOpenPaper = { viewModel.openPaper(it) },
                        onToggleBookmark = { viewModel.toggleBookmark(it) },
                    )
                    DeskTab.ARCHIVE -> ArchiveScreen(
                        state = state,
                        listState = archiveListState,
                        onToggleTheme = { viewModel.toggleLightDark() },
                        onOpenUrl = onOpenUrl,
                        onRequestOwnerUnlock = onRequestBiometricUnlock,
                        onLockOwner = { viewModel.lockOwnerMode() },
                        onSaveToken = { viewModel.saveOwnerToken(it) },
                        onTriggerWorkflow = { file, inputs, label ->
                            viewModel.triggerOwnerWorkflow(file, inputs, label)
                        },
                    )
                }
            }
        }

        // Signature Floating Translucent Pill Dock (mirrors iOS ArXiv Desk!)
        if (state.activePaper == null) {
            Box(
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .navigationBarsPadding()
                    .padding(bottom = 14.dp),
            ) {
                FloatingPillDock(
                    selectedTab = state.selectedTab,
                    onSelectTab = { tab ->
                        if (tab == state.selectedTab) {
                            scope.launch {
                                when (tab) {
                                    DeskTab.DESK -> deskListState.animateScrollToItem(0)
                                    DeskTab.INSIGHTS -> insightsListState.animateScrollToItem(0)
                                    DeskTab.LAB -> labListState.animateScrollToItem(0)
                                    DeskTab.LIBRARY -> libraryListState.animateScrollToItem(0)
                                    DeskTab.ARCHIVE -> archiveListState.animateScrollToItem(0)
                                }
                            }
                        } else {
                            viewModel.selectTab(tab)
                        }
                    },
                )
            }
        }

        // Paper Detail Reader Overlay
        AnimatedVisibility(
            visible = state.activePaper != null,
            enter = slideInHorizontally(initialOffsetX = { it / 2 }) + fadeIn(),
            exit = slideOutHorizontally(targetOffsetX = { it / 2 }) + fadeOut(),
        ) {
            val paper = state.activePaper
            if (paper != null) {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .background(palette.paper)
                        .navigationBarsPadding(),
                    contentAlignment = Alignment.TopCenter,
                ) {
                    Box(modifier = Modifier.widthIn(max = 760.dp).fillMaxSize()) {
                        PaperDetailScreen(
                            paper = paper,
                            article = state.activeArticle,
                            relatedPapers = viewModel.relatedPapersFor(paper),
                            isLoading = state.isArticleLoading,
                            errorMessage = state.articleError,
                            isBookmarked = state.bookmarkedIds.contains(paper.id),
                            isCachedOffline = state.cachedArticleIds.contains(paper.id),
                            fontScale = state.readerFontScale,
                            onBack = { viewModel.closePaper() },
                            onCycleFontScale = { viewModel.cycleFontScale() },
                            onToggleBookmark = { viewModel.toggleBookmark(paper) },
                            onShare = { onSharePaper(paper.koreanTitle, paper.webUrl) },
                            onOpenUrl = onOpenUrl,
                            onOpenRelatedPaper = { viewModel.openPaper(it) },
                            onRetry = { viewModel.openPaper(paper) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun FloatingPillDock(
    selectedTab: DeskTab,
    onSelectTab: (DeskTab) -> Unit,
) {
    val palette = LocalDeskPalette.current
    val items: List<Pair<DeskTab, ImageVector>> = listOf(
        DeskTab.DESK to Icons.Outlined.Description,
        DeskTab.INSIGHTS to Icons.Outlined.AutoAwesome,
        DeskTab.LAB to Icons.Outlined.Science,
        DeskTab.LIBRARY to Icons.Outlined.BookmarkBorder,
        DeskTab.ARCHIVE to Icons.Outlined.Speed,
    )

    Surface(
        shape = RoundedCornerShape(999.dp),
        color = palette.dockSurface,
        border = BorderStroke(1.dp, palette.border),
        shadowElevation = 10.dp,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            items.forEach { (tab, icon) ->
                val isSelected = tab == selectedTab
                val interactionSource = remember { MutableInteractionSource() }
                if (isSelected) {
                    Surface(
                        shape = RoundedCornerShape(999.dp),
                        color = palette.yellow,
                        border = BorderStroke(1.2.dp, palette.onAccent),
                        modifier = Modifier
                            .clip(RoundedCornerShape(999.dp))
                            .clickable(interactionSource = interactionSource, indication = null) {
                                onSelectTab(tab)
                            },
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 15.dp, vertical = 10.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Icon(
                                imageVector = icon,
                                contentDescription = tab.label,
                                tint = palette.onAccent,
                                modifier = Modifier.size(18.dp),
                            )
                            Spacer(Modifier.width(6.dp))
                            Text(
                                text = tab.label,
                                fontWeight = FontWeight.ExtraBold,
                                fontSize = 13.sp,
                                color = palette.onAccent,
                                maxLines = 1,
                            )
                        }
                    }
                } else {
                    Box(
                        modifier = Modifier
                            .clip(RoundedCornerShape(999.dp))
                            .clickable(interactionSource = interactionSource, indication = null) {
                                onSelectTab(tab)
                            }
                            .padding(horizontal = 13.dp, vertical = 10.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(
                            imageVector = icon,
                            contentDescription = tab.label,
                            tint = palette.muted,
                            modifier = Modifier.size(20.dp),
                        )
                    }
                }
            }
        }
    }
}
