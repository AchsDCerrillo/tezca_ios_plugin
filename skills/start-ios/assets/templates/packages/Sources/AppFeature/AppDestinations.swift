import Navigation
import SwiftUI
// tezca-ios:feature-imports

/// Maps every `AppRoute` to the feature view that renders it. Each feature exposes
/// `<Feature>Destinations.view(for:)`; this switch only forwards to them.
@MainActor
enum AppDestinations {
    @ViewBuilder
    static func view(for route: AppRoute) -> some View {
        switch route {
        // tezca-ios:destinations
        default:
            EmptyView()
        }
    }
}
