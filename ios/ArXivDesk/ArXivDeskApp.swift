import SwiftUI

@main
struct ArXivDeskApp: App {
    @StateObject private var store = DeskStore()

    var body: some Scene {
        WindowGroup {
            #if os(macOS)
            MacRootView()
                .environmentObject(store)
                .preferredColorScheme(store.themePreference.colorScheme)
                .task {
                    await store.refreshAll()
                }
            #else
            RootTabView()
                .environmentObject(store)
                .preferredColorScheme(store.themePreference.colorScheme)
                .task {
                    await store.refreshAll()
                }
            #endif
        }
        #if os(macOS)
        .defaultSize(width: 1340, height: 860)
        .commands {
            CommandMenu("탐색") {
                Button("리서치 데스크") {
                    store.selectedTab = .desk
                }
                .keyboardShortcut("1", modifiers: .command)

                Button("인사이트 & 주간 브리핑") {
                    store.selectedTab = .insights
                }
                .keyboardShortcut("2", modifiers: .command)

                Button("리서치 랩 (4-in-1)") {
                    store.selectedTab = .lab
                }
                .keyboardShortcut("3", modifiers: .command)

                Button("내 보관함") {
                    store.selectedTab = .library
                }
                .keyboardShortcut("4", modifiers: .command)

                Button("아카이브 현황") {
                    store.selectedTab = .controlRoom
                }
                .keyboardShortcut("5", modifiers: .command)

                Divider()

                Button("논문 검색") {
                    store.selectedTab = .desk
                    store.macSearchFocusTick += 1
                }
                .keyboardShortcut("f", modifiers: .command)

                Button("3분 모닝 브리핑") {
                    store.macShowMorningBrief = true
                }
                .keyboardShortcut("b", modifiers: .command)

                Button("최신 데이터 동기화") {
                    Task { await store.refreshAll() }
                }
                .keyboardShortcut("r", modifiers: .command)
            }

            CommandMenu("리더") {
                Button("글자 크게") {
                    store.readerFontSize = min(22, store.readerFontSize + 1)
                }
                .keyboardShortcut("+", modifiers: .command)

                Button("글자 작게") {
                    store.readerFontSize = max(13, store.readerFontSize - 1)
                }
                .keyboardShortcut("-", modifiers: .command)

                Button("글자 크기 기본값") {
                    store.readerFontSize = 16
                }
                .keyboardShortcut("0", modifiers: .command)

                Divider()

                Button("테마 전환 (라이트 / 다크)") {
                    store.themePreference = (store.themePreference == .dark) ? .light : .dark
                }
                .keyboardShortcut("d", modifiers: [.command, .shift])
            }
        }
        #endif
    }
}
