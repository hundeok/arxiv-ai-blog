import SwiftUI

struct RootTabView: View {
    @EnvironmentObject private var store: DeskStore
    @Environment(\.colorScheme) private var colorScheme

    var body: some View {
        let palette = DeskPalette(scheme: colorScheme)

        TabView(selection: $store.selectedTab) {
            DeskHomeView()
                .tabItem {
                    Label("데스크", systemImage: "doc.text.magnifyingglass")
                }
                .tag(MainTab.desk)

            InsightsView()
                .tabItem {
                    Label("인사이트", systemImage: "chart.bar.xaxis")
                }
                .tag(MainTab.insights)

            LibraryView()
                .tabItem {
                    Label("보관함", systemImage: "bookmark.fill")
                }
                .tag(MainTab.library)

            ControlRoomView()
                .tabItem {
                    Label("컨트롤룸", systemImage: "slider.horizontal.3")
                }
                .tag(MainTab.controlRoom)
        }
        .tint(palette.scheme == .dark ? palette.yellow : palette.ink)
    }
}
