import SwiftUI

// MARK: - Toss / X Spring Physics Presets

enum DeskMotion {
    static let snappy = Animation.spring(response: 0.30, dampingFraction: 0.72, blendDuration: 0.08)
    static let bouncy = Animation.spring(response: 0.36, dampingFraction: 0.64, blendDuration: 0.08)
    static let silky = Animation.spring(response: 0.42, dampingFraction: 0.82, blendDuration: 0.1)
}

enum DeskHaptics {
    static func soft() {
        UIImpactFeedbackGenerator(style: .soft).impactOccurred(intensity: 0.75)
    }
    static func light() {
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
    }
    static func medium() {
        UIImpactFeedbackGenerator(style: .medium).impactOccurred()
    }
    static func success() {
        UINotificationFeedbackGenerator().notificationOccurred(.success)
    }
}

// MARK: - Tactile Spring Press ButtonStyle (Toss-grade feel)

struct BouncyPressStyle: ButtonStyle {
    var scale: CGFloat = 0.968
    var haptic: Bool = true

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? scale : 1.0)
            .opacity(configuration.isPressed ? 0.94 : 1.0)
            .animation(.spring(response: 0.24, dampingFraction: 0.62), value: configuration.isPressed)
            .onChange(of: configuration.isPressed) { _, pressed in
                if pressed && haptic {
                    DeskHaptics.soft()
                }
            }
    }
}

// MARK: - Homepage Brand Wordmark (Yellow Circle Seal 'A' + ArXiv Research Desk)

struct BrandWordmark: View {
    let palette: DeskPalette
    var compact: Bool = false

    var body: some View {
        HStack(spacing: compact ? 8 : 10) {
            ZStack {
                Circle()
                    .fill(palette.coral)
                    .frame(width: compact ? 30 : 34, height: compact ? 30 : 34)
                    .offset(x: 2, y: 2)
                Circle()
                    .fill(palette.yellow)
                    .frame(width: compact ? 30 : 34, height: compact ? 30 : 34)
                    .overlay(
                        Circle()
                            .stroke(palette.onAccent, lineWidth: 1.8)
                    )
                Text("A")
                    .font(.custom("Georgia-Bold", size: compact ? 17 : 19))
                    .foregroundStyle(palette.onAccent)
                    .offset(y: -0.5)
            }

            VStack(alignment: .leading, spacing: -2) {
                Text("ArXiv")
                    .font(.system(size: compact ? 14 : 15, weight: .black, design: .rounded))
                    .tracking(-0.5)
                    .foregroundStyle(palette.ink)
                Text("Research Desk")
                    .font(.system(size: compact ? 11.5 : 12.5, weight: .bold))
                    .tracking(-0.3)
                    .foregroundStyle(palette.muted)
            }
        }
    }
}

// MARK: - Live Radar Pulse Indicator

struct LivePulseDot: View {
    let color: Color
    @State private var pulse = false

    var body: some View {
        ZStack {
            Circle()
                .fill(color.opacity(0.35))
                .frame(width: 16, height: 16)
                .scaleEffect(pulse ? 1.35 : 0.65)
                .opacity(pulse ? 0.0 : 0.85)
                .animation(.easeOut(duration: 1.6).repeatForever(autoreverses: false), value: pulse)
            Circle()
                .fill(color)
                .frame(width: 8, height: 8)
        }
        .onAppear {
            pulse = true
        }
    }
}

// MARK: - Floating Translucent Glass Pill Dock (Toss / iOS 26 Style)

struct FloatingDockBar: View {
    @Binding var selectedTab: MainTab
    let palette: DeskPalette
    var bookmarkCount: Int
    var onReselect: ((MainTab) -> Void)? = nil
    @Namespace private var dockNamespace
    @State private var bounceTab: MainTab?
    @State private var bounceTick = 0

    private struct DockItem: Identifiable {
        let tab: MainTab
        let title: String
        let icon: String
        let activeIcon: String
        var id: Int { tab.rawValue }
    }

    private let items: [DockItem] = [
        DockItem(tab: .desk, title: "데스크", icon: "doc.text.magnifyingglass", activeIcon: "doc.text.magnifyingglass"),
        DockItem(tab: .insights, title: "인사이트", icon: "sparkles", activeIcon: "sparkles"),
        DockItem(tab: .lab, title: "랩", icon: "flask", activeIcon: "flask.fill"),
        DockItem(tab: .library, title: "보관함", icon: "bookmark", activeIcon: "bookmark.fill"),
        DockItem(tab: .controlRoom, title: "아카이브", icon: "gauge.with.dots.needle.33percent", activeIcon: "gauge.with.dots.needle.33percent"),
    ]

    var body: some View {
        HStack(spacing: 4) {
            ForEach(items) { item in
                let active = selectedTab == item.tab
                Button {
                    if selectedTab != item.tab {
                        DeskHaptics.soft()
                        selectedTab = item.tab
                    } else {
                        DeskHaptics.light()
                        onReselect?(item.tab)
                    }
                    bounceTab = item.tab
                    bounceTick += 1
                } label: {
                    HStack(spacing: 6) {
                        ZStack(alignment: .topTrailing) {
                            Image(systemName: active ? item.activeIcon : item.icon)
                                .font(.system(size: 16, weight: active ? .bold : .semibold))
                                .symbolEffect(.bounce, value: bounceTab == item.tab ? bounceTick : 0)

                            if item.tab == .library && bookmarkCount > 0 && !active {
                                Circle()
                                    .fill(palette.coral)
                                    .frame(width: 6, height: 6)
                                    .offset(x: 3, y: -2)
                            }
                        }

                        if active {
                            Text(item.title)
                                .font(.system(size: 13, weight: .bold))
                                .lineLimit(1)
                                .transition(.asymmetric(
                                    insertion: .opacity.combined(with: .scale(scale: 0.85, anchor: .leading)),
                                    removal: .opacity
                                ))
                        }
                    }
                    .foregroundStyle(active ? palette.onAccent : palette.muted)
                    .padding(.horizontal, active ? 16 : 14)
                    .padding(.vertical, 11)
                    .background {
                        if active {
                            Capsule(style: .continuous)
                                .fill(palette.yellow)
                                .overlay(
                                    Capsule(style: .continuous)
                                        .stroke(palette.onAccent.opacity(palette.scheme == .dark ? 0.25 : 0.85), lineWidth: 1.2)
                                )
                                .matchedGeometryEffect(id: "ACTIVE_DOCK_PILL", in: dockNamespace)
                                .shadow(color: palette.yellow.opacity(palette.scheme == .dark ? 0.25 : 0.35), radius: 8, y: 3)
                        }
                    }
                    .contentShape(Capsule())
                }
                .buttonStyle(BouncyPressStyle(scale: 0.93, haptic: false))
            }
        }
        .padding(.horizontal, 7)
        .padding(.vertical, 6)
        .animation(DeskMotion.bouncy, value: selectedTab)
        .background(.ultraThinMaterial, in: Capsule(style: .continuous))
        .overlay(
            Capsule(style: .continuous)
                .stroke(
                    palette.scheme == .dark ? Color.white.opacity(0.16) : Color(hex: 0x141726).opacity(0.14),
                    lineWidth: 1
                )
        )
        .shadow(
            color: Color.black.opacity(palette.scheme == .dark ? 0.55 : 0.14),
            radius: 22, x: 0, y: 10
        )
    }
}

// MARK: - Circle Icon Button for Sleek Top Header

struct HeaderIconButton: View {
    let icon: String
    let palette: DeskPalette
    var active: Bool = false
    var action: () -> Void
    @State private var tick = 0

    var body: some View {
        Button {
            tick += 1
            DeskHaptics.light()
            action()
        } label: {
            Image(systemName: icon)
                .font(.system(size: 15, weight: .bold))
                .symbolEffect(.bounce, value: tick)
                .foregroundStyle(active ? palette.onAccent : palette.ink)
                .frame(width: 36, height: 36)
                .background(active ? palette.yellow : palette.card)
                .clipShape(Circle())
                .overlay(
                    Circle().stroke(palette.border, lineWidth: 1)
                )
                .shadow(color: palette.shadow, radius: 6, y: 2)
        }
        .buttonStyle(BouncyPressStyle(scale: 0.90, haptic: false))
    }
}

// MARK: - Restore Native iOS Swipe-Back Gesture When Custom Top Bar Hides NavigationBar

extension UINavigationController: @retroactive UIGestureRecognizerDelegate {
    override open func viewDidLoad() {
        super.viewDidLoad()
        interactivePopGestureRecognizer?.delegate = self
    }

    public func gestureRecognizerShouldBegin(_ gestureRecognizer: UIGestureRecognizer) -> Bool {
        viewControllers.count > 1
    }
}

// MARK: - Centered Readable Column for iPad & Wide Screens

extension View {
    func readableContainer() -> some View {
        self
            .frame(maxWidth: 740)
            .frame(maxWidth: .infinity)
    }
}
