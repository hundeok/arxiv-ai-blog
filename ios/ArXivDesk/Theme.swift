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
        scheme == .dark ? Color(hex: 0x07090E) : Color(hex: 0xF5F1E8)
    }

    var card: Color {
        scheme == .dark ? Color(hex: 0x121520) : Color(hex: 0xFFFDF8)
    }

    var elevated: Color {
        scheme == .dark ? Color(hex: 0x1A1E2D) : Color(hex: 0xF1ECE0)
    }

    var ink: Color {
        scheme == .dark ? Color(hex: 0xF7F3EA) : Color(hex: 0x141726)
    }

    var muted: Color {
        scheme == .dark ? Color(hex: 0x8F97AC) : Color(hex: 0x626678)
    }

    var border: Color {
        scheme == .dark ? Color.white.opacity(0.11) : Color(hex: 0x141726).opacity(0.13)
    }

    var strongBorder: Color {
        scheme == .dark ? Color.white.opacity(0.18) : Color(hex: 0x141726)
    }

    var subtleBorder: Color {
        scheme == .dark ? Color.white.opacity(0.08) : Color(hex: 0x141726).opacity(0.09)
    }

    var shadow: Color {
        scheme == .dark ? Color.black.opacity(0.45) : Color(hex: 0x141726).opacity(0.06)
    }

    var yellow: Color {
        scheme == .dark ? Color(hex: 0xF6DA52) : Color(hex: 0xFFE949)
    }

    var coral: Color {
        Color(hex: 0xFF7069)
    }

    var indigo: Color {
        scheme == .dark ? Color(hex: 0xA89BFF) : Color(hex: 0x5646B3)
    }

    var mint: Color {
        scheme == .dark ? Color(hex: 0x68C3A0) : Color(hex: 0xC6EEDB)
    }

    var blue: Color {
        scheme == .dark ? Color(hex: 0x7E94E6) : Color(hex: 0xB9C8FF)
    }

    var onAccent: Color {
        Color(hex: 0x141726)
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
    var cornerRadius: CGFloat = 18

    func body(content: Content) -> some View {
        content
            .background(background ?? palette.card)
            .clipShape(RoundedRectangle(cornerRadius: cornerRadius, style: .continuous))
            .overlay(
                RoundedRectangle(cornerRadius: cornerRadius, style: .continuous)
                    .stroke(palette.border, lineWidth: 1)
            )
            .shadow(color: palette.shadow, radius: 12, x: 0, y: 4)
    }
}

extension View {
    func editorialCard(_ palette: DeskPalette, background: Color? = nil, cornerRadius: CGFloat = 18) -> some View {
        modifier(EditorialCardModifier(palette: palette, background: background, cornerRadius: cornerRadius))
    }
}
