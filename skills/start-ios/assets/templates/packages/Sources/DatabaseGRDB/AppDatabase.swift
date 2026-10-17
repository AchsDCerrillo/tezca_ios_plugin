import Core
import Foundation
import GRDB

/// A feature module contributes its tables through a migrations provider:
///
/// ```swift
/// enum NotesMigrations: DatabaseMigrationsProvider {
///     static func register(in migrator: inout DatabaseMigrator) {
///         migrator.registerMigration("notes.v1") { db in try db.create(table: "note") { ... } }
///     }
/// }
/// ```
/// Prefix migration identifiers with the feature name so modules never collide.
public protocol DatabaseMigrationsProvider {
    static func register(in migrator: inout DatabaseMigrator)
}

/// Owns the app's single GRDB `DatabasePool` (or an in-memory queue for tests).
/// DAOs read with `reader`, write with `writer`, and observe with `ValueObservation`.
public final class AppDatabase: Sendable {
    public let writer: any DatabaseWriter
    public var reader: any DatabaseReader { writer }

    public init(_ writer: any DatabaseWriter, migrations: [any DatabaseMigrationsProvider.Type]) throws {
        self.writer = writer
        var migrator = DatabaseMigrator()
        #if DEBUG
        migrator.eraseDatabaseOnSchemaChange = true
        #endif
        for provider in migrations {
            provider.register(in: &migrator)
        }
        try migrator.migrate(writer)
    }

    /// On-disk database in Application Support.
    public static func live(migrations: [any DatabaseMigrationsProvider.Type], fileName: String = "app.sqlite") throws -> AppDatabase {
        let folder = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask, appropriateFor: nil, create: true)
        let pool = try DatabasePool(path: folder.appendingPathComponent(fileName).path)
        return try AppDatabase(pool, migrations: migrations)
    }

    public static func inMemory(migrations: [any DatabaseMigrationsProvider.Type]) -> AppDatabase {
        do {
            return try AppDatabase(DatabaseQueue(), migrations: migrations)
        } catch {
            fatalError("Could not create in-memory database: \(error)")
        }
    }
}
