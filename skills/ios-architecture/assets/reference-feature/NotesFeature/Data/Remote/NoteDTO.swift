import Foundation

/// Wire format of `GET notes` items. Keys are snake_case in JSON; `JSONCoders` converts them.
struct NoteDTO: Codable, Equatable, Sendable {
    let id: String
    let title: String
    let body: String
    let updatedAt: Date
}

struct NotesPageDTO: Decodable, Sendable {
    let items: [NoteDTO]
}

struct CreateNoteRequest: Codable, Equatable, Sendable {
    let id: String
    let title: String
    let body: String
}

struct NotesSearchPageDTO: Decodable, Sendable {
    let items: [NoteDTO]
    let page: Int
    let totalPages: Int
}
