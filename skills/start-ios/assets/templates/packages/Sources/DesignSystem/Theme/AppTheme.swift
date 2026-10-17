import SwiftUI
import UIKit

/// Design tokens. Views read them with `@Environment(\.appTheme) private var theme`
/// and never hardcode colors, spacing or fonts, so light/dark mode and re-branding
/// are a one-file change.
public struct AppTheme: Sendable {
    public var colors: AppColors
    public var spacing: AppSpacing
    public var radius: AppRadius
    public var typography: AppTypography

    public init(
        colors: AppColors = .standard,
        spacing: AppSpacing = .standard,
        radius: AppRadius = .standard,
        typography: AppTypography = .standard
    ) {
        self.colors = colors
        self.spacing = spacing
        self.radius = radius
        self.typography = typography
    }

    public static let standard = AppTheme()
}

public extension EnvironmentValues {
    @Entry var appTheme: AppTheme = .standard
}

/// Semantic colors. Each one has a light and a dark value.
public struct AppColors: Sendable {
    public var primary: Color
    public var onPrimary: Color
    public var secondary: Color
    public var background: Color
    public var surface: Color
    public var surfaceVariant: Color
    public var onSurface: Color
    public var onSurfaceVariant: Color
    public var outline: Color
    public var error: Color
    public var success: Color

    public static let standard = AppColors(
        primary: .dynamic(light: 0x4F46E5, dark: 0xA5B4FC),
        onPrimary: .dynamic(light: 0xFFFFFF, dark: 0x1E1B4B),
        secondary: .dynamic(light: 0x0EA5E9, dark: 0x7DD3FC),
        background: .dynamic(light: 0xF8FAFC, dark: 0x0B1120),
        surface: .dynamic(light: 0xFFFFFF, dark: 0x111827),
        surfaceVariant: .dynamic(light: 0xEEF2F7, dark: 0x1F2937),
        onSurface: .dynamic(light: 0x0F172A, dark: 0xF1F5F9),
        onSurfaceVariant: .dynamic(light: 0x475569, dark: 0x94A3B8),
        outline: .dynamic(light: 0xCBD5E1, dark: 0x334155),
        error: .dynamic(light: 0xDC2626, dark: 0xF87171),
        success: .dynamic(light: 0x16A34A, dark: 0x4ADE80)
    )
}

public struct AppSpacing: Sendable {
    public var xs: CGFloat = 4
    public var sm: CGFloat = 8
    public var md: CGFloat = 16
    public var lg: CGFloat = 24
    public var xl: CGFloat = 32
    public static let standard = AppSpacing()
}

public struct AppRadius: Sendable {
    public var sm: CGFloat = 8
    public var md: CGFloat = 12
    public var lg: CGFloat = 20
    public static let standard = AppRadius()
}

/// Dynamic-Type aware text styles.
public struct AppTypography: Sendable {
    public var largeTitle: Font = .largeTitle.weight(.bold)
    public var title: Font = .title2.weight(.semibold)
    public var headline: Font = .headline
    public var body: Font = .body
    public var callout: Font = .callout
    public var caption: Font = .caption
    public static let standard = AppTypography()
}

public extension Color {
    /// A color that resolves differently in light and dark mode. Values are 0xRRGGBB.
    static func dynamic(light: UInt32, dark: UInt32) -> Color {
        Color(uiColor: UIColor { traits in
            UIColor(rgb: traits.userInterfaceStyle == .dark ? dark : light)
        })
    }
}

extension UIColor {
    convenience init(rgb: UInt32) {
        self.init(
            red: CGFloat((rgb >> 16) & 0xFF) / 255,
            green: CGFloat((rgb >> 8) & 0xFF) / 255,
            blue: CGFloat(rgb & 0xFF) / 255,
            alpha: 1
        )
    }
}
