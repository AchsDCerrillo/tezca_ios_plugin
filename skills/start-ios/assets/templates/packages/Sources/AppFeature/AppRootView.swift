import DesignSystem
import Navigation
import SwiftUI

/// The whole app: picks the current flow and gives each one its own navigation stack.
/// The app target only does `WindowGroup { AppRootView() }`.
public struct AppRootView: View {
    @State private var navigator = AppNavigator()

    public init() {}

    public var body: some View {
        Group {
            switch navigator.flow {
            case .launching:
                LoadingView()
                    .task { navigator.switchTo(await AppBootstrap.initialFlow()) }
            case .unauthenticated:
                RoutedStack(router: navigator.unauthenticatedRouter, destination: AppDestinations.view(for:)) {
                    AppRoots.unauthenticated()
                }
            case .authenticated:
                RoutedStack(router: navigator.authenticatedRouter, destination: AppDestinations.view(for:)) {
                    AppRoots.authenticated()
                }
            }
        }
        .environment(navigator)
        .environment(\.appTheme, .standard)
    }
}
