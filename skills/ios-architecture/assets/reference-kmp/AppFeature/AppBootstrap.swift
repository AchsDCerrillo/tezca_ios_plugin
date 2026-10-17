import Core
import FactoryKit
import Foundation
import Navigation
import KMPBridge
// tezca-ios:bootstrap-imports
// tezca-ios:feature-imports

/// Composition root. Runs once from the app's `init()` before any view is created.
public enum AppBootstrap {
    @MainActor
    public static func configure() {
        let container = Container.shared
        // tezca-ios:bootstrap-database
        // tezca-ios:bootstrap-registrations
        KMPSDK.initialize(baseURL: container.appConfiguration().baseURL)
        _ = container
    }

    /// Decides the first flow (e.g. check for a stored session).
    @MainActor
    static func initialFlow() async -> AppFlow {
        // tezca-ios:initial-flow
        let syncEngine = Container.shared.syncEngine()
        // tezca-ios:sync-handlers
        await syncEngine.start()
        return .authenticated
    }
}
