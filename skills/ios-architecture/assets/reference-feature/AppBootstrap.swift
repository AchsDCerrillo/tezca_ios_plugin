import Core
import FactoryKit
import Foundation
import Navigation
import Database
import Networking
// tezca-ios:bootstrap-imports
import NotesFeature
import UserProfileFeature
// tezca-ios:feature-imports

/// Composition root. Runs once from the app's `init()` before any view is created.
public enum AppBootstrap {
    @MainActor
    public static func configure() {
        let container = Container.shared
        container.appDatabase.register { try! AppDatabase(models: AppDatabaseModels.all) }
        // tezca-ios:bootstrap-database
        // tezca-ios:bootstrap-registrations
        _ = container
    }

    /// Decides the first flow (e.g. check for a stored session).
    @MainActor
    static func initialFlow() async -> AppFlow {
        // tezca-ios:initial-flow
        let syncEngine = Container.shared.syncEngine()
        await syncEngine.register(NotesSync.handler())
        // tezca-ios:sync-handlers
        await syncEngine.start()
        return .authenticated
    }
}
