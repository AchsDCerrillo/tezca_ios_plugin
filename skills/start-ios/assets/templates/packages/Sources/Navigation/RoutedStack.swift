import SwiftUI

/// A `NavigationStack` driven by a `Router`, with sheet and full-screen cover support.
/// The `destination` builder maps every `AppRoute` to its view (see `AppDestinations`).
public struct RoutedStack<Root: View, Destination: View>: View {
    @Bindable private var router: Router
    private let root: Root
    private let destination: (AppRoute) -> Destination

    public init(
        router: Router,
        @ViewBuilder destination: @escaping (AppRoute) -> Destination,
        @ViewBuilder root: () -> Root
    ) {
        self.router = router
        self.destination = destination
        self.root = root()
    }

    public var body: some View {
        NavigationStack(path: $router.path) {
            root.navigationDestination(for: AppRoute.self) { destination($0) }
        }
        .sheet(item: $router.sheet) { route in
            NavigationStack { destination(route) }
        }
        .fullScreenCover(item: $router.fullScreenCover) { route in
            NavigationStack { destination(route) }
        }
        .environment(router)
    }
}
