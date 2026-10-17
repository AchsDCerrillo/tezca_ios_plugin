import Core
import FactoryKit

// Dependency graph of the Playlists feature. Each make-* skill adds one computed
// property per type under its marker; ViewModels resolve use cases from here through
// default init arguments, and tests override them with `Container.shared.x.register { ... }`.
extension Container {
    // MARK: Data sources
    // tezca-ios:playlists-datasources

    // MARK: Repositories
    // tezca-ios:playlists-repositories

    // MARK: Use cases
    // tezca-ios:playlists-usecases
    var observeMyPlaylistsUseCase: Factory<ObserveMyPlaylistsUseCase> {
        self { ObserveMyPlaylistsUseCase(connectivity: self.connectivityMonitor()) }
    }
}
