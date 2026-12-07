import SwiftUI

@main
struct ArXivDeskApp: App {
    @StateObject private var store = DeskStore()

    var body: some Scene {
        WindowGroup {
            RootTabView()
                .environmentObject(store)
                .preferredColorScheme(store.themePreference.colorScheme)
                .task {
                    await store.refreshAll()
                }
        }
    }
}
