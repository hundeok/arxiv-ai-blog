import SwiftUI

struct RootTabView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        let palette = DeskPalette(scheme: colorScheme)

        ZStack(alignment: .bottom) {
            palette.paper.ignoresSafeArea()

            // Keep each tab's NavigationStack & scroll position alive with zero implicit layout animation
            Group {
                DeskHomeView()
                    .opacity(store.selectedTab == .desk ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .desk)
                    .zIndex(store.selectedTab == .desk ? 1 : 0)

                InsightsView()
                    .opacity(store.selectedTab == .insights ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .insights)
                    .zIndex(store.selectedTab == .insights ? 1 : 0)

                ResearchLabView()
                    .opacity(store.selectedTab == .lab ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .lab)
                    .zIndex(store.selectedTab == .lab ? 1 : 0)

                LibraryView()
                    .opacity(store.selectedTab == .library ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .library)
                    .zIndex(store.selectedTab == .library ? 1 : 0)

                ControlRoomView()
                    .opacity(store.selectedTab == .controlRoom ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .controlRoom)
                    .zIndex(store.selectedTab == .controlRoom ? 1 : 0)
            }
            .transaction { $0.animation = nil }

            FloatingDockBar(
                selectedTab: $store.selectedTab,
                palette: palette,
                bookmarkCount: store.bookmarkedIds.count,
                onReselect: { tab in
                    store.triggerScrollToTop(for: tab)
                }
            )
            .padding(.bottom, 8)
            .offset(y: store.isDockHidden ? 120 : 0)
            .opacity(store.isDockHidden ? 0 : 1)
            .allowsHitTesting(!store.isDockHidden)
            .animation(DeskMotion.snappy, value: store.isDockHidden)
            .zIndex(10)
        }
    }
}
