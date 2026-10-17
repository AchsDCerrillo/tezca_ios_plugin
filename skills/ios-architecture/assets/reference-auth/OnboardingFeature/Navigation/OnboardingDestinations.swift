import DesignSystem
import Navigation
import SwiftUI

/// Maps `OnboardingRoute` cases to screens. `AppDestinations` (AppFeature) forwards here,
/// so this is the only public entry point of the module's UI.
public enum OnboardingDestinations {
    @MainActor
    @ViewBuilder
    public static func view(for route: OnboardingRoute) -> some View {
        switch route {
        case .root:
            LoginScreen()
        // tezca-ios:onboarding-destinations
        }
    }
}
