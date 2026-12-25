import SwiftUI
#if os(macOS)
import AppKit
#endif

enum DeskSheetDetent {
    case medium
    case large
}

enum DeskExternalLink {
    @MainActor
    static func open(_ url: URL, sheet: Binding<IdentifiableURL?>) {
        #if os(macOS)
        NSWorkspace.shared.open(url)
        #else
        sheet.wrappedValue = IdentifiableURL(url: url)
        #endif
    }
}

extension View {
    @ViewBuilder
    func hideNavBarOnIOS() -> some View {
        #if os(iOS)
        self.toolbar(.hidden, for: .navigationBar)
        #else
        self
        #endif
    }

    @ViewBuilder
    func inlineNavTitleOnIOS() -> some View {
        #if os(iOS)
        self.navigationBarTitleDisplayMode(.inline)
        #else
        self
        #endif
    }

    @ViewBuilder
    func neverAutocapitalizeOnIOS() -> some View {
        #if os(iOS)
        self.textInputAutocapitalization(.never)
        #else
        self
        #endif
    }

    @ViewBuilder
    func sheetDetentsOnIOS(_ detent: DeskSheetDetent, macMinWidth: CGFloat = 520, macMinHeight: CGFloat = 480) -> some View {
        #if os(iOS)
        switch detent {
        case .medium:
            self.presentationDetents([.medium])
        case .large:
            self.presentationDetents([.large])
        }
        #else
        self.frame(minWidth: macMinWidth, idealWidth: macMinWidth + 60, minHeight: macMinHeight, idealHeight: macMinHeight + 60)
        #endif
    }
}
