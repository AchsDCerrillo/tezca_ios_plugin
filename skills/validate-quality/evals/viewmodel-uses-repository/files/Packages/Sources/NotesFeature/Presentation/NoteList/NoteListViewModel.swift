import Core
import FactoryKit
import Observation

@MainActor
@Observable
final class NoteListViewModel {
    private(set) var state: LoadState<[Note]> = .loading
    private let repository: any NotesRepository

    init(repository: any NotesRepository = Container.shared.notesRepository()) {
        self.repository = repository
    }

    func start() async {
        do {
            for try await notes in repository.observeNotes() {
                state = notes.isEmpty ? .empty : .content(notes)
            }
        } catch {
            state = .error(AppError(error))
        }
    }
}
