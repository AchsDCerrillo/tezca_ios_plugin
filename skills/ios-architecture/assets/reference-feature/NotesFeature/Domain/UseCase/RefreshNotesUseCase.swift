import Core

/// Pulls the latest notes from the server. Being offline is not an error here:
/// the user keeps seeing the cached notes.
struct RefreshNotesUseCase: Sendable {
    let repository: any NotesRepository

    func callAsFunction() async throws {
        do {
            try await repository.refresh()
        } catch let error as AppError where error.isOffline {
            return
        }
    }
}
