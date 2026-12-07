import SwiftUI

enum AppThemePreference: String, CaseIterable, Identifiable {
    case system
    case light
    case dark

    var id: String { rawValue }

    var label: String {
        switch self {
        case .system: return "시스템"
        case .light: return "에디토리얼 라이트"
        case .dark: return "OLED 다크"
        }
    }

    var colorScheme: ColorScheme? {
        switch self {
        case .system: return nil
        case .light: return .light
        case .dark: return .dark
        }
    }
}

struct DeskPalette {
    let scheme: ColorScheme

    var paper: Color {
        scheme == .dark ? Color(hex: 0x0A0C12) : Color(hex: 0xF4F0E7)
    }

    var card: Color {
        scheme == .dark ? Color(hex: 0x141722) : Color(hex: 0xFFFDF7)
    }

    var elevated: Color {
        scheme == .dark ? Color(hex: 0x1C2030) : Color(hex: 0xFBF7EC)
    }

    var ink: Color {
        scheme == .dark ? Color(hex: 0xF7F2E8) : Color(hex: 0x151827)
    }

    var muted: Color {
        scheme == .dark ? Color(hex: 0x9CA3B5) : Color(hex: 0x5E6273)
    }

    var border: Color {
        scheme == .dark ? Color.white.opacity(0.14) : Color(hex: 0x151827)
    }

    var subtleBorder: Color {
        scheme == .dark ? Color.white.opacity(0.09) : Color(hex: 0x151827).opacity(0.16)
    }

    var yellow: Color {
        scheme == .dark ? Color(hex: 0xF5D94F) : Color(hex: 0xFFE949)
    }

    var coral: Color {
        Color(hex: 0xFF7771)
    }

    var mint: Color {
        scheme == .dark ? Color(hex: 0x5FB896) : Color(hex: 0xBDE8D4)
    }

    var blue: Color {
        scheme == .dark ? Color(hex: 0x7388D6) : Color(hex: 0xB9C8FF)
    }

    var onAccent: Color {
        Color(hex: 0x151827)
    }

    var healthy: Color {
        Color(hex: 0x22C55E)
    }
}

extension Color {
    init(hex: UInt32, alpha: Double = 1.0) {
        let r = Double((hex >> 16) & 0xFF) / 255.0
        let g = Double((hex >> 8) & 0xFF) / 255.0
        let b = Double(hex & 0xFF) / 255.0
        self.init(.sRGB, red: r, green: g, blue: b, opacity: alpha)
    }
}

struct EditorialCardModifier: ViewModifier {
    let palette: DeskPalette
    var background: Color? = nil

    func body(content: Content) -> some View {
        content
            .background(background ?? palette.card)
            .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: 14, style: .continuous)
                    .stroke(palette.border, lineWidth: palette.scheme == .dark ? 1 : 1.5)
            )
    }
}

extension View {
    func editorialCard(_ palette: DeskPalette, background: Color? = nil) -> some View {
        modifier(EditorialCardModifier(palette: palette, background: background))
    }
}
