import Core
import Foundation

/// Offline-first repository:
/// - reads always come from the local data source (the single source of truth);
/// - `refresh()` fetches from the API and writes the result locally;
/// - writes are saved locally first and queued in the outbox (`SyncEngine`), so they
///   survive being offline or the app being killed, and reach the server later in order.
struct DefaultNotesRepository: NotesRepository {
    static let createKind = "notes.create"

    let remote: any NotesRemoteDataSource
    let local: any NotesLocalDataSource
    let syncEngine: SyncEngine
    let now: @Sendable () -> Date

    init(remote: any NotesRemoteDataSource, local: any NotesLocalDataSource, syncEngine: SyncEngine, now: @escaping @Sendable () -> Date = { .now }) {
        self.remote = remote
        self.local = local
        self.syncEngine = syncEngine
        self.now = now
    }

    func observeNotes() -> AsyncThrowingStream<[Note], any Error> {
        local.observeNotes()
    }

    func refresh() async throws {
        let notes = try await remote.fetchNotes(page: 1).map { $0.toDomain() }
        try await local.replaceSynced(with: notes)
    }

    func createNote(title: String, body: String) async throws -> Note {
        let note = Note(id: UUID().uuidString, title: title, body: body, updatedAt: now(), isPendingSync: true)
        try await local.upsert([note])
        try await syncEngine.enqueue(PendingOperation(kind: Self.createKind, encoding: note.toCreateRequest()))
        return note
    }
}
