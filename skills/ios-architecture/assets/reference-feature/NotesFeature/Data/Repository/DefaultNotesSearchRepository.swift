import Core

/// Remote-only repository (the user asked for no offline support): no local data source,
/// no outbox — it maps DTOs to domain models and nothing else.
struct DefaultNotesSearchRepository: NotesSearchRepository {
    let remote: any NotesRemoteDataSource

    func search(query: String, page: Int) async throws -> Page<Note> {
        let dto = try await remote.searchNotes(query: query, page: page)
        return Page(items: dto.items.map { $0.toDomain() }, page: dto.page, hasMore: dto.page < dto.totalPages)
    }
}
