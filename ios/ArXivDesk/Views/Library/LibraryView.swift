import SwiftUI

struct LibraryView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var segment = 0
    @State private var cacheSummary = ""
    @Namespace private var segNamespace

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                VStack(spacing: 0) {
                    HStack {
                        VStack(alignment: .leading, spacing: 1) {
                            Text("OFFLINE SHELF")
                                .font(.system(size: 10, weight: .bold, design: .monospaced))
                                .foregroundStyle(palette.indigo)
                            Text("내 보관함")
                                .font(.system(size: 20, weight: .heavy))
                                .tracking(-0.5)
                                .foregroundStyle(palette.ink)
                        }
                        Spacer()
                        HeaderIconButton(
                            icon: colorScheme == .dark ? "sun.max.fill" : "moon.stars.fill",
                            palette: palette
                        ) {
                            store.toggleTheme(currentScheme: colorScheme)
                        }
                    }
                    .padding(.horizontal, 16)
                    .padding(.vertical, 10)
                    .background(palette.paper.opacity(0.96))
                    .overlay(alignment: .bottom) {
                        Rectangle().fill(palette.subtleBorder).frame(height: 0.8)
                    }

                    ScrollViewReader { scrollProxy in
                        ScrollView {
                            VStack(alignment: .leading, spacing: 16) {
                                Color.clear.frame(height: 0).id("LIBRARY_TOP")
                                // Bouncy sliding segmented control
                            HStack(spacing: 4) {
                                segmentPill("북마크 \(store.bookmarkedPapers.count)", tag: 0)
                                segmentPill("최근 읽음 \(store.recentReadPapers.count)", tag: 1)
                            }
                            .padding(4)
                            .background(palette.elevated)
                            .clipShape(Capsule())
                            .overlay(Capsule().stroke(palette.border, lineWidth: 1))
                            .animation(DeskMotion.bouncy, value: segment)

                            let items = segment == 0 ? store.bookmarkedPapers : store.recentReadPapers
                            if items.isEmpty {
                                VStack(spacing: 10) {
                                    Image(systemName: segment == 0 ? "bookmark" : "clock")
                                        .font(.title2)
                                        .foregroundStyle(palette.muted)
                                    Text(segment == 0 ? "북마크한 논문이 없습니다.\n카드의 북마크 버튼을 누르면 오프라인 읽기를 위해 자동 저장됩니다." : "아직 읽은 논문이 없습니다.")
                                        .font(.subheadline)
                                        .foregroundStyle(palette.muted)
                                        .multilineTextAlignment(.center)
                                        .lineSpacing(3)
                                }
                                .frame(maxWidth: .infinity)
                                .padding(.vertical, 36)
                                .padding(.horizontal, 16)
                                .editorialCard(palette)
                            } else {
                                LazyVStack(spacing: 12) {
                                    ForEach(items) { paper in
                                        PaperRowLinkCard(paper: paper, palette: palette)
                                    }
                                }
                            }

                            // Reading Preferences Card
                            VStack(alignment: .leading, spacing: 14) {
                                Text("READING PREFERENCES")
                                    .font(.system(size: 10.5, weight: .bold, design: .monospaced))
                                    .foregroundStyle(palette.muted)

                                HStack {
                                    Text("화면 테마")
                                        .font(.subheadline.weight(.semibold))
                                        .foregroundStyle(palette.ink)
                                    Spacer()
                                    Picker("테마", selection: $store.themePreference) {
                                        ForEach(AppThemePreference.allCases) { pref in
                                            Text(pref.label).tag(pref)
                                        }
                                    }
                                    .pickerStyle(.menu)
                                }

                                Divider()

                                HStack {
                                    Text("본문 글자 크기")
                                        .font(.subheadline.weight(.semibold))
                                        .foregroundStyle(palette.ink)
                                    Spacer()
                                    Stepper("\(Int(store.readerFontSize))pt", value: $store.readerFontSize, in: 13...22, step: 1)
                                        .fixedSize()
                                }

                                Divider()

                                HStack {
                                    Text("오프라인 본문 캐시")
                                        .font(.subheadline.weight(.semibold))
                                        .foregroundStyle(palette.ink)
                                    Spacer()
                                    Text(cacheSummary)
                                        .font(.system(.caption, design: .monospaced))
                                        .foregroundStyle(palette.muted)
                                }

                                Button {
                                    DeskHaptics.light()
                                    store.clearOfflineArticles()
                                    cacheSummary = store.offlineCacheSizeText()
                                } label: {
                                    HStack {
                                        Image(systemName: "trash")
                                        Text("오프라인 본문 캐시 비우기")
                                            .font(.subheadline.weight(.bold))
                                    }
                                    .frame(maxWidth: .infinity)
                                    .padding(.vertical, 11)
                                    .background(palette.coral.opacity(0.14))
                                    .foregroundStyle(palette.coral)
                                    .clipShape(RoundedRectangle(cornerRadius: 10, style: .continuous))
                                }
                                .buttonStyle(BouncyPressStyle(scale: 0.97, haptic: false))
                            }
                            .padding(16)
                            .editorialCard(palette)

                            Color.clear.frame(height: 86)
                        }
                        .padding(.horizontal, 16)
                        .padding(.top, 12)
                        .readableContainer()
                    }
                    .onChange(of: store.libraryScrollTopTick) { _, _ in
                        withAnimation(.easeOut(duration: 0.28)) {
                            scrollProxy.scrollTo("LIBRARY_TOP", anchor: .top)
                        }
                    }
                    }
                }
            }
            .toolbar(.hidden, for: .navigationBar)
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
            .onAppear {
                cacheSummary = store.offlineCacheSizeText()
            }
        }
    }

    private func segmentPill(_ title: String, tag: Int) -> some View {
        let active = segment == tag
        return Button {
            DeskHaptics.soft()
            segment = tag
        } label: {
            Text(title)
                .font(.subheadline.weight(.bold))
                .frame(maxWidth: .infinity)
                .padding(.vertical, 9)
                .foregroundStyle(active ? palette.onAccent : palette.muted)
                .background {
                    if active {
                        Capsule()
                            .fill(palette.yellow)
                            .matchedGeometryEffect(id: "LIBRARY_SEG", in: segNamespace)
                    }
                }
        }
        .buttonStyle(.plain)
    }
}
