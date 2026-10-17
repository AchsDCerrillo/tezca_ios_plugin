import Core
import FactoryKit

// Dependency graph of the __FEATURE__ feature. Each make-* skill adds one computed
// property per type under its marker; ViewModels resolve use cases from here through
// default init arguments, and tests override them with `Container.shared.x.register { ... }`.
extension Container {
    // MARK: Data sources
    // tezca-ios:__feature__-datasources

    // MARK: Repositories
    // tezca-ios:__feature__-repositories

    // MARK: Use cases
    // tezca-ios:__feature__-usecases
}
