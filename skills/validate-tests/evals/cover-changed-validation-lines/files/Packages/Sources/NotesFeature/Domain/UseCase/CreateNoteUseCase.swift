import Core
import Foundation

struct CreateNoteUseCase: Sendable {
    let repository: any NotesRepository

    func callAsFunction(title: String, body: String) async throws -> Note {
        let trimmed = title.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else {
            throw AppError.validation(field: "title", reason: "empty")
        }
        guard trimmed.count <= 80 else {
            throw AppError.validation(field: "title", reason: "too_long")
        }
        return try await repository.create(title: trimmed, body: body)
    }
}
