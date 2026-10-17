import Core
import Foundation
import SwiftData

/// Owns the app's single SwiftData `ModelContainer`.
///
/// Each feature module lists its `@Model` types in `<Feature>Models.all`; `AppBootstrap`
/// (AppFeature) concatenates them and registers the database. DAOs are `@ModelActor`
/// actors created from `container`, so all database work happens off the main thread.
public final class AppDatabase: Sendable {
    public let container: ModelContainer
    /// DAOs call `changes.notify()` after writing so `observe...()` streams re-query.
    public let changes = ChangeSignal()

    public init(models: [any PersistentModel.Type], inMemory: Bool = false) throws {
        let schema = Schema(models)
        // In-memory stores get a unique name, and creation is serialized: building several
        // ModelContainers concurrently (parallel test suites) can crash inside SwiftData.
        let configuration = inMemory
            ? ModelConfiguration(UUID().uuidString, schema: schema, isStoredInMemoryOnly: true)
            : ModelConfiguration(schema: schema)
        container = try Self.creationLock.withLock {
            try ModelContainer(for: schema, configurations: [configuration])
        }
    }

    private static let creationLock = NSLock()

    /// Convenience for tests and previews.
    public static func inMemory(_ models: [any PersistentModel.Type]) -> AppDatabase {
        do {
            return try AppDatabase(models: models, inMemory: true)
        } catch {
            fatalError("Could not create in-memory database: \(error)")
        }
    }
}
