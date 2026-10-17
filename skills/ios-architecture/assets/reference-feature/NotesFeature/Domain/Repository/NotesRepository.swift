import Foundation

/// Single source of truth for notes. The UI observes the local copy; `refresh()` pulls
/// from the server and writes into it; writes go local-first and sync through the outbox.
protocol NotesRepository: Sendable {
    func observeNotes() -> AsyncThrowingStream<[Note], any Error>
    func refresh() async throws
    func createNote(title: String, body: String) async throws -> Note
}
