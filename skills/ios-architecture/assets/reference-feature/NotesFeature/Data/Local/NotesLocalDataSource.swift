import Core
import Database
import Foundation
import SwiftData

/// What the repository needs from local storage. Works with domain models so
/// non-Sendable SwiftData objects never leave the DAO's actor.
protocol NotesLocalDataSource: Sendable {
    func observeNotes() -> AsyncThrowingStream<[Note], any Error>
    func upsert(_ notes: [Note]) async throws
    /// Replaces synced rows with `remote`, keeping rows that still have pending changes.
    func replaceSynced(with remote: [Note]) async throws
    func markSynced(id: String, with note: Note) async throws
}

/// SwiftData DAO. `@ModelActor` gives it its own `ModelContext` on a background executor.
@ModelActor
actor NotesDao {
    func fetchAll() throws -> [Note] {
        let descriptor = FetchDescriptor<NoteEntity>(sortBy: [SortDescriptor(\.updatedAt, order: .reverse)])
        return try modelContext.fetch(descriptor).map { $0.toDomain() }
    }

    func upsert(_ notes: [Note]) throws {
        for note in notes {
            if let existing = try entity(id: note.id) {
                existing.update(from: note)
            } else {
                modelContext.insert(NoteEntity(note))
            }
        }
        try modelContext.save()
    }

    func replaceSynced(with remote: [Note]) throws {
        let remoteIDs = Set(remote.map(\.id))
        let local = try modelContext.fetch(FetchDescriptor<NoteEntity>())
        for entity in local where !entity.isPendingSync && !remoteIDs.contains(entity.id) {
            modelContext.delete(entity)
        }
        for note in remote {
            if let existing = try entity(id: note.id) {
                guard !existing.isPendingSync else { continue }
                existing.update(from: note)
            } else {
                modelContext.insert(NoteEntity(note))
            }
        }
        try modelContext.save()
    }

    private func entity(id: String) throws -> NoteEntity? {
        var descriptor = FetchDescriptor<NoteEntity>(predicate: #Predicate { $0.id == id })
        descriptor.fetchLimit = 1
        return try modelContext.fetch(descriptor).first
    }
}

/// Bridges the DAO to `NotesLocalDataSource`, mapping errors and broadcasting changes.
struct DefaultNotesLocalDataSource: NotesLocalDataSource {
    let dao: NotesDao
    let changes: ChangeSignal

    init(database: AppDatabase) {
        dao = NotesDao(modelContainer: database.container)
        changes = database.changes
    }

    func observeNotes() -> AsyncThrowingStream<[Note], any Error> {
        changes.observe { [dao] in try await dao.fetchAll() }
    }

    func upsert(_ notes: [Note]) async throws {
        try await write { try await dao.upsert(notes) }
    }

    func replaceSynced(with remote: [Note]) async throws {
        try await write { try await dao.replaceSynced(with: remote) }
    }

    func markSynced(id: String, with note: Note) async throws {
        var synced = note
        synced.isPendingSync = false
        try await write { try await dao.upsert([synced]) }
    }

    private func write(_ operation: () async throws -> Void) async throws {
        do {
            try await operation()
            changes.notify()
        } catch {
            throw AppError.storage(String(describing: error))
        }
    }
}
