import Core
import FactoryKit
import Foundation
import Navigation
import Database
import Networking
// tezca-ios:bootstrap-imports
import OnboardingFeature
// tezca-ios:feature-imports

/// Composition root. Runs once from the app's `init()` before any view is created.
public enum AppBootstrap {
    @MainActor
    public static func configure() {
        let container = Container.shared
        container.appDatabase.register { try! AppDatabase(models: AppDatabaseModels.all) }
        // tezca-ios:bootstrap-database
        // tezca-ios:bootstrap-registrations
        container.authTokenProvider.register { OnboardingSession.tokenProvider() } // scope: singleton (declared in Networking)
        _ = container
    }

    /// Decides the first flow (e.g. check for a stored session).
    @MainActor
    static func initialFlow() async -> AppFlow {
        // tezca-ios:initial-flow
        let syncEngine = Container.shared.syncEngine()
        // tezca-ios:sync-handlers
        await syncEngine.start()
        // Login is the first screen when there's no stored session.
        return await OnboardingSession.hasSession() ? .authenticated : .unauthenticated
    }
}
