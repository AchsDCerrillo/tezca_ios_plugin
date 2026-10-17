import FactoryKit

public extension Container {
    /// Registered by `AppBootstrap.configure()` with every feature's migrations.
    var appDatabase: Factory<AppDatabase> {
        self { preconditionFailure("Call AppBootstrap.configure() before resolving appDatabase") }.singleton
    }
}
