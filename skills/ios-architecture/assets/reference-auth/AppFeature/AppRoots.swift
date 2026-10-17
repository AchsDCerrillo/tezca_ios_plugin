import DesignSystem
import Navigation
import SwiftUI
import OnboardingFeature
// tezca-ios:feature-imports

/// First screen of each flow. `make-screen` replaces the placeholders when you build
/// the real welcome / home screens.
@MainActor
enum AppRoots {
    @ViewBuilder
    static func unauthenticated() -> some View {
        // tezca-ios:root-unauthenticated
        OnboardingDestinations.view(for: .root)
    }

    @ViewBuilder
    static func authenticated() -> some View {
        // tezca-ios:root-authenticated
        PlaceholderRootView(title: "Home")
    }
}

struct PlaceholderRootView: View {
    @Environment(\.appTheme) private var theme
    let title: String

    var body: some View {
        Text(title)
            .font(theme.typography.largeTitle)
            .foregroundStyle(theme.colors.onSurface)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(theme.colors.background)
    }
}
