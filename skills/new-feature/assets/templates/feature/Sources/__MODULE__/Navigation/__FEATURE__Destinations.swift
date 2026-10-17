import DesignSystem
import Navigation
import SwiftUI

/// Maps `__FEATURE__Route` cases to screens. `AppDestinations` (AppFeature) forwards here,
/// so this is the only public entry point of the module's UI.
public enum __FEATURE__Destinations {
    @MainActor
    @ViewBuilder
    public static func view(for route: __FEATURE__Route) -> some View {
        switch route {
        case .root:
            // Replace with the feature's entry screen (make-screen does this).
            __FEATURE__PlaceholderScreen()
        // tezca-ios:__feature__-destinations
        }
    }
}

/// Temporary entry screen so the module compiles and can be navigated to before
/// its first real screen exists. Delete it once `.root` points to a real screen.
struct __FEATURE__PlaceholderScreen: View {
    @Environment(\.appTheme) private var theme

    var body: some View {
        Text(verbatim: "__FEATURE__")
            .font(theme.typography.title)
            .foregroundStyle(theme.colors.onSurface)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(theme.colors.background)
    }
}
