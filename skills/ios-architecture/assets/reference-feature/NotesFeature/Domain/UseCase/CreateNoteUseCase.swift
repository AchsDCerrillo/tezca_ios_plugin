import Core

/// Validates and creates a note (works offline; it syncs later).
struct CreateNoteUseCase: Sendable {
    static let maxTitleLength = 80

    let repository: any NotesRepository

    func callAsFunction(title: String, body: String) async throws -> Note {
        let title = title.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !title.isEmpty else {
            throw AppError.validation(field: "title", reason: "empty")
        }
        guard title.count <= Self.maxTitleLength else {
            throw AppError.validation(field: "title", reason: "tooLong")
        }
        return try await repository.createNote(title: title, body: body)
    }
}
