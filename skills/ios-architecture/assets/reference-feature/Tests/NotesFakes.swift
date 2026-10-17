@testable import NotesFeature
import Core
import Foundation
import Networking

/// Records requests and returns canned JSON-decodable responses.
final class FakeAPIClient: APIClient, @unchecked Sendable {
    private let lock = NSLock()
    private var _requests: [any Endpoint] = []
    var requests: [any Endpoint] { lock.withLock { _requests } }
    var responses: [String: any Sendable] = [:]
    var error: AppError?

    func request<Response: Decodable & Sendable>(_ endpoint: any Endpoint, as type: Response.Type) async throws -> Response {
        lock.withLock { _requests.append(endpoint) }
        if let error { throw error }
        guard let response = responses["\(endpoint.method.rawValue) \(endpoint.path)"] as? Response else {
            throw AppError.notFound
        }
        return response
    }
}

actor FakeNotesRemoteDataSource: NotesRemoteDataSource {
    var notes: [NoteDTO] = []
    var error: AppError?
    private(set) var created: [CreateNoteRequest] = []

    func set(notes: [NoteDTO]) { self.notes = notes }
    func set(error: AppError?) { self.error = error }

    func fetchNotes(page: Int) async throws -> [NoteDTO] {
        if let error { throw error }
        return notes
    }

    func createNote(_ request: CreateNoteRequest) async throws -> NoteDTO {
        if let error { throw error }
        created.append(request)
        return NoteDTO(id: request.id, title: request.title, body: request.body, updatedAt: .distantPast)
    }

    func searchNotes(query: String, page: Int) async throws -> NotesSearchPageDTO {
        NotesSearchPageDTO(items: notes, page: page, totalPages: 1)
    }
}

final class FakeNotesSearchRepository: NotesSearchRepository, @unchecked Sendable {
    var pages: [Int: Page<Note>] = [:]
    private(set) var queries: [String] = []

    func search(query: String, page: Int) async throws -> Page<Note> {
        queries.append(query)
        return pages[page] ?? Page(items: [], page: page, hasMore: false)
    }
}

final class FakeNotesRepository: NotesRepository, @unchecked Sendable {
    var notes: [Note] = []
    var refreshError: AppError?
    var createdTitles: [String] = []

    func observeNotes() -> AsyncThrowingStream<[Note], any Error> {
        let notes = notes
        return AsyncThrowingStream { $0.yield(notes); $0.finish() }
    }

    func refresh() async throws {
        if let refreshError { throw refreshError }
    }

    func createNote(title: String, body: String) async throws -> Note {
        createdTitles.append(title)
        return Note(id: "new", title: title, body: body, updatedAt: .distantPast, isPendingSync: true)
    }
}

extension NoteDTO {
    static func sample(id: String = "1", title: String = "Leg day") -> NoteDTO {
        NoteDTO(id: id, title: title, body: "", updatedAt: Date(timeIntervalSince1970: 0))
    }
}
