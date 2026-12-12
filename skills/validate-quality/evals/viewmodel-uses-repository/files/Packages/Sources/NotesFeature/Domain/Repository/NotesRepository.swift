import Foundation

protocol NotesRepository: Sendable {
    func observeNotes() -> AsyncThrowingStream<[Note], any Error>
}
