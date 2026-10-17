import Core
import FactoryKit
import Foundation
import Observation

/// Form ViewModel: editable fields are plain `var`s (bound with `$viewModel.title`),
/// everything else is read-only for the view.
@MainActor
@Observable
final class CreateNoteViewModel {
    var title = "" { didSet { titleError = nil } }
    var text = ""
    private(set) var titleError: String?
    private(set) var isSaving = false
    private(set) var error: AppError?
    /// One-shot event: the screen reacts (dismisses) when it becomes non-nil.
    private(set) var createdNote: Note?

    var canSave: Bool { !title.trimmingCharacters(in: .whitespaces).isEmpty && !isSaving }

    private let createNote: CreateNoteUseCase

    init(createNote: CreateNoteUseCase = Container.shared.createNoteUseCase()) {
        self.createNote = createNote
    }

    func save() async {
        guard !isSaving else { return }
        isSaving = true
        error = nil
        defer { isSaving = false }
        do {
            createdNote = try await createNote(title: title, body: text)
        } catch let AppError.validation(field, reason) where field == "title" {
            titleError = reason == "tooLong"
                ? String(localized: "notes.create.titleTooLong", bundle: .module)
                : String(localized: "notes.create.titleRequired", bundle: .module)
        } catch {
            self.error = AppError(error)
        }
    }

    func dismissError() { error = nil }
}
