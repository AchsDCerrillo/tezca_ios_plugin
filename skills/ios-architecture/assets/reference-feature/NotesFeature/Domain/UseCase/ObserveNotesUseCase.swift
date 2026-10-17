/// Streams the user's notes, newest first.
struct ObserveNotesUseCase: Sendable {
    let repository: any NotesRepository

    func callAsFunction() -> AsyncThrowingStream<[Note], any Error> {
        repository.observeNotes()
    }
}
