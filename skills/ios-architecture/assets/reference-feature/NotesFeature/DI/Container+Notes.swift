import Core
import Database
import FactoryKit
import Networking

// Dependency graph of the Notes feature. Each make-* skill adds one computed
// property per type under its marker; ViewModels resolve use cases from here through
// default init arguments, and tests override them with `Container.shared.x.register { ... }`.
extension Container {
    // MARK: Data sources
    var notesRemoteDataSource: Factory<any NotesRemoteDataSource> {
        self { DefaultNotesRemoteDataSource(client: self.apiClient()) }
    }

    var notesLocalDataSource: Factory<any NotesLocalDataSource> {
        self { DefaultNotesLocalDataSource(database: self.appDatabase()) }.singleton
    }
    // tezca-ios:notes-datasources

    // MARK: Repositories
    var notesRepository: Factory<any NotesRepository> {
        self {
            DefaultNotesRepository(
                remote: self.notesRemoteDataSource(),
                local: self.notesLocalDataSource(),
                syncEngine: self.syncEngine()
            )
        }.singleton
    }
    var notesSearchRepository: Factory<any NotesSearchRepository> {
        self { DefaultNotesSearchRepository(remote: self.notesRemoteDataSource()) }
    }
    // tezca-ios:notes-repositories

    // MARK: Use cases
    var observeNotesUseCase: Factory<ObserveNotesUseCase> {
        self { ObserveNotesUseCase(repository: self.notesRepository()) }
    }

    var refreshNotesUseCase: Factory<RefreshNotesUseCase> {
        self { RefreshNotesUseCase(repository: self.notesRepository()) }
    }

    var createNoteUseCase: Factory<CreateNoteUseCase> {
        self { CreateNoteUseCase(repository: self.notesRepository()) }
    }
    var searchNotesUseCase: Factory<SearchNotesUseCase> {
        self { SearchNotesUseCase(repository: self.notesSearchRepository()) }
    }
    // tezca-ios:notes-usecases
}
