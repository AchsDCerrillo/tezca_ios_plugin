import Core
import FactoryKit
import Foundation

/// Replays queued note writes against the API and marks the local rows as synced.
struct NotesSyncHandler: SyncHandler {
    let kind = DefaultNotesRepository.createKind
    let remote: any NotesRemoteDataSource
    let local: any NotesLocalDataSource

    func perform(_ operation: PendingOperation) async throws {
        let request = try operation.decode(CreateNoteRequest.self)
        let saved = try await remote.createNote(request)
        try await local.markSynced(id: request.id, with: saved.toDomain())
    }
}

/// Registered by AppBootstrap: `await syncEngine.register(NotesSync.handler())`.
public enum NotesSync {
    public static func handler() -> any SyncHandler {
        NotesSyncHandler(remote: Container.shared.notesRemoteDataSource(), local: Container.shared.notesLocalDataSource())
    }
}
