import DesignSystem
import Navigation
import SwiftUI

/// Maps `PlaylistsRoute` cases to screens. `AppDestinations` (AppFeature) forwards here,
/// so this is the only public entry point of the module's UI.
public enum PlaylistsDestinations {
    @MainActor
    @ViewBuilder
    public static func view(for route: PlaylistsRoute) -> some View {
        switch route {
        case .root:
            PlaylistListScreen()
        // tezca-ios:playlists-destinations
        }
    }
}
