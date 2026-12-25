import SwiftUI
#if os(iOS)
import SafariServices

struct SafariSheet: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> SFSafariViewController {
        let vc = SFSafariViewController(url: url)
        vc.dismissButtonStyle = .close
        return vc
    }

    func updateUIViewController(_ uiViewController: SFSafariViewController, context: Context) {}
}
#else
import AppKit

struct SafariSheet: View {
    @Environment(\.dismiss) private var dismiss
    let url: URL

    var body: some View {
        Color.clear
            .frame(width: 1, height: 1)
            .onAppear {
                NSWorkspace.shared.open(url)
                dismiss()
            }
    }
}
#endif

struct IdentifiableURL: Identifiable {
    let id = UUID()
    let url: URL
}
