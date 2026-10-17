import Core

/// Server-side search, one page at a time (remote-only: results aren't cached).
struct SearchNotesUseCase: Sendable {
    let repository: any NotesSearchRepository

    func callAsFunction(query: String, page: Int) async throws -> Page<Note> {
        try await repository.search(query: query.trimmingCharacters(in: .whitespaces), page: page)
    }
}
