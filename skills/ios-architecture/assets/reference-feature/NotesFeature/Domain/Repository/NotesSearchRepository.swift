import Core

protocol NotesSearchRepository: Sendable {
    func search(query: String, page: Int) async throws -> Page<Note>
}
