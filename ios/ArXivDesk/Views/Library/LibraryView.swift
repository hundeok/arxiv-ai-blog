import SwiftUI

struct LibraryView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    @State private var segment = 0
    @State private var cacheSummary = ""

    private var palette: DeskPalette { DeskPalette(scheme: colorScheme) }

    var body: some View {
        NavigationStack {
            ZStack {
                palette.paper.ignoresSafeArea()

                List {
                    Section {
                        Picker("목록", selection: $segment) {
                            Text("북마크 (\(store.bookmarkedPapers.count))").tag(0)
                            Text("최근 읽음 (\(store.recentReadPapers.count))").tag(1)
                        }
                        .pickerStyle(.segmented)
                        .listRowBackground(Color.clear)
                        .listRowInsets(EdgeInsets(top: 6, leading: 0, bottom: 6, trailing: 0))
                    }

                    let items = segment == 0 ? store.bookmarkedPapers : store.recentReadPapers
                    if items.isEmpty {
                        Section {
                            VStack(spacing: 8) {
                                Image(systemName: segment == 0 ? "bookmark" : "clock")
                                    .font(.title2)
                                    .foregroundStyle(palette.muted)
                                Text(segment == 0 ? "북마크한 논문이 없습니다.\n북마크하면 오프라인 읽기를 위해 자동 저장됩니다." : "아직 읽은 논문이 없습니다.")
                                    .font(.subheadline)
                                    .foregroundStyle(palette.muted)
                                    .multilineTextAlignment(.center)
                            }
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 28)
                        }
                    } else {
                        Section(segment == 0 ? "북마크 · 오프라인 저장" : "최근 읽은 논문") {
                            ForEach(items) { paper in
                                NavigationLink(value: paper) {
                                    VStack(alignment: .leading, spacing: 5) {
                                        HStack {
                                            Text(paper.topic)
                                                .font(.caption2.weight(.bold))
                                                .padding(.horizontal, 6)
                                                .padding(.vertical, 2)
                                                .background(palette.yellow)
                                                .foregroundStyle(palette.onAccent)
                                                .clipShape(RoundedRectangle(cornerRadius: 4, style: .continuous))
                                            Text(paper.published)
                                                .font(.system(.caption2, design: .monospaced))
                                                .foregroundStyle(palette.muted)
                                            Spacer()
                                            if store.isCachedOffline(paper) {
                                                Image(systemName: "arrow.down.circle.fill")
                                                    .font(.caption)
                                                    .foregroundStyle(palette.healthy)
                                            }
                                        }
                                        Text(paper.koreanTitle)
                                            .font(.subheadline.weight(.bold))
                                            .lineLimit(2)
                                    }
                                    .padding(.vertical, 4)
                                }
                                .swipeActions(edge: .trailing) {
                                    if segment == 0 {
                                        Button(role: .destructive) {
                                            store.toggleBookmark(paper)
                                        } label: {
                                            Label("해제", systemImage: "bookmark.slash")
                                        }
                                    }
                                }
                            }
                        }
                    }

                    Section("읽기 환경 설정") {
                        Picker("테마", selection: $store.themePreference) {
                            ForEach(AppThemePreference.allCases) { pref in
                                Text(pref.label).tag(pref)
                            }
                        }

                        HStack {
                            Text("본문 글자 크기")
                            Spacer()
                            Stepper("\(Int(store.readerFontSize))pt", value: $store.readerFontSize, in: 13...22, step: 1)
                        }

                        HStack {
                            Text("오프라인 본문 캐시")
                            Spacer()
                            Text(cacheSummary)
                                .font(.system(.caption, design: .monospaced))
                                .foregroundStyle(palette.muted)
                        }

                        Button(role: .destructive) {
                            store.clearOfflineArticles()
                            cacheSummary = store.offlineCacheSizeText()
                        } label: {
                            Label("오프라인 본문 캐시 비우기", systemImage: "trash")
                        }
                    }
                }
                .scrollContentBackground(.hidden)
            }
            .navigationTitle("보관함")
            .navigationDestination(for: PaperMetadata.self) { paper in
                PaperDetailView(paper: paper)
            }
            .onAppear {
                cacheSummary = store.offlineCacheSizeText()
            }
        }
    }
}
