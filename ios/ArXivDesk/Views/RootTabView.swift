import SwiftUI

struct RootTabView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        let palette = DeskPalette(scheme: colorScheme)

        ZStack(alignment: .bottom) {
            palette.paper.ignoresSafeArea()

            // Keep each tab's NavigationStack & scroll position alive for instant 0ms switching
            Group {
                DeskHomeView()
                    .opacity(store.selectedTab == .desk ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .desk)
                    .zIndex(store.selectedTab == .desk ? 1 : 0)

                InsightsView()
                    .opacity(store.selectedTab == .insights ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .insights)
                    .zIndex(store.selectedTab == .insights ? 1 : 0)

                LibraryView()
                    .opacity(store.selectedTab == .library ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .library)
                    .zIndex(store.selectedTab == .library ? 1 : 0)

                ControlRoomView()
                    .opacity(store.selectedTab == .controlRoom ? 1 : 0)
                    .allowsHitTesting(store.selectedTab == .controlRoom)
                    .zIndex(store.selectedTab == .controlRoom ? 1 : 0)
            }
            .animation(.easeOut(duration: 0.16), value: store.selectedTab)

            if !store.isDockHidden {
                FloatingDockBar(
                    selectedTab: $store.selectedTab,
                    palette: palette,
                    bookmarkCount: store.bookmarkedIds.count
                )
                .padding(.bottom, 8)
                .transition(.move(edge: .bottom).combined(with: .opacity))
                .zIndex(10)
            }
        }
        .animation(DeskMotion.snappy, value: store.isDockHidden)
    }
}
