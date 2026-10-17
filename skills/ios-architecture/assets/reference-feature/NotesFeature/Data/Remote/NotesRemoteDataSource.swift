import Networking

/// Talks to the Notes API. Returns DTOs; throws `AppError`.
protocol NotesRemoteDataSource: Sendable {
    func fetchNotes(page: Int) async throws -> [NoteDTO]
    func createNote(_ request: CreateNoteRequest) async throws -> NoteDTO
    func searchNotes(query: String, page: Int) async throws -> NotesSearchPageDTO
}

struct DefaultNotesRemoteDataSource: NotesRemoteDataSource {
    let client: any APIClient

    func fetchNotes(page: Int) async throws -> [NoteDTO] {
        try await client.request(NotesEndpoint.list(page: page), as: NotesPageDTO.self).items
    }

    func createNote(_ request: CreateNoteRequest) async throws -> NoteDTO {
        try await client.request(NotesEndpoint.create(request), as: NoteDTO.self)
    }

    func searchNotes(query: String, page: Int) async throws -> NotesSearchPageDTO {
        try await client.request(NotesEndpoint.search(query: query, page: page), as: NotesSearchPageDTO.self)
    }
}
