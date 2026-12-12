import Foundation

protocol NotesRepository: Sendable {
    func create(title: String, body: String) async throws -> Note
}
