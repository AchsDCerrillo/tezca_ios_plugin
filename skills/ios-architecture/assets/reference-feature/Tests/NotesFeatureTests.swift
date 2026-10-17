@testable import NotesFeature
import Core
import Database
import Foundation
import Networking
import Testing

@Suite("Notes remote data source")
struct NotesRemoteDataSourceTests {
    @Test func fetchNotesCallsListEndpoint() async throws {
        let client = FakeAPIClient()
        client.responses["GET notes"] = NotesPageDTO(items: [.sample()])
        let remote = DefaultNotesRemoteDataSource(client: client)

        let notes = try await remote.fetchNotes(page: 2)

        #expect(notes == [.sample()])
        #expect(client.requests.first?.query == ["page": "2"])
    }

    @Test func decodesSnakeCaseJSON() throws {
        let json = #"{"items":[{"id":"1","title":"A","body":"","updated_at":"2026-10-01T18:30:00Z"}]}"#
        let page = try JSONCoders.decoder.decode(NotesPageDTO.self, from: Data(json.utf8))
        #expect(page.items.first?.title == "A")
    }
}

@Suite("Notes local data source")
struct NotesLocalDataSourceTests {
    private func makeLocal() -> DefaultNotesLocalDataSource {
        DefaultNotesLocalDataSource(database: .inMemory(NotesModels.all))
    }

    @Test func replaceSyncedKeepsPendingRows() async throws {
        let local = makeLocal()
        let pending = Note(id: "p", title: "Offline", body: "", updatedAt: .now, isPendingSync: true)
        let stale = Note(id: "s", title: "Stale", body: "", updatedAt: .now, isPendingSync: false)
        try await local.upsert([pending, stale])

        try await local.replaceSynced(with: [NoteDTO.sample(id: "r").toDomain()])

        let ids = try await local.dao.fetchAll().map(\.id).sorted()
        #expect(ids == ["p", "r"])
    }

    @Test func observeEmitsAfterWrites() async throws {
        let local = makeLocal()
        var iterator = local.observeNotes().makeAsyncIterator()
        #expect(try await iterator.next() == [])

        try await local.upsert([NoteDTO.sample().toDomain()])

        #expect(try await iterator.next()?.map(\.id) == ["1"])
    }
}

@Suite("Notes repository")
struct NotesRepositoryTests {
    private func makeRepository(online: Bool = true) -> (DefaultNotesRepository, FakeNotesRemoteDataSource, DefaultNotesLocalDataSource, SyncEngine) {
        let remote = FakeNotesRemoteDataSource()
        let local = DefaultNotesLocalDataSource(database: .inMemory(NotesModels.all))
        let engine = SyncEngine(store: InMemoryPendingOperationStore(), connectivity: StaticConnectivityMonitor(isConnected: online))
        return (DefaultNotesRepository(remote: remote, local: local, syncEngine: engine), remote, local, engine)
    }

    @Test func refreshWritesRemoteNotesLocally() async throws {
        let (repository, remote, local, _) = makeRepository()
        await remote.set(notes: [.sample(id: "1"), .sample(id: "2")])

        try await repository.refresh()

        #expect(try await local.dao.fetchAll().count == 2)
    }

    @Test func createWhileOfflineIsSavedLocallyAndQueued() async throws {
        let (repository, remote, local, engine) = makeRepository(online: false)
        await engine.register(NotesSyncHandler(remote: remote, local: local))

        let note = try await repository.createNote(title: "Offline", body: "")

        #expect(note.isPendingSync)
        #expect(try await local.dao.fetchAll().map(\.id) == [note.id])
        #expect(await engine.pendingCount() == 1)
        #expect(await remote.created.isEmpty)
    }

    @Test func createWhileOnlineSyncsAndMarksSynced() async throws {
        let (repository, remote, local, engine) = makeRepository(online: true)
        await engine.register(NotesSyncHandler(remote: remote, local: local))

        let note = try await repository.createNote(title: "Online", body: "")

        #expect(await remote.created.map(\.id) == [note.id])
        #expect(try await local.dao.fetchAll().first?.isPendingSync == false)
        #expect(await engine.pendingCount() == 0)
    }
}

@Suite("Notes use cases")
struct NotesUseCaseTests {
    @Test func createRejectsEmptyTitle() async {
        let repository = FakeNotesRepository()
        let useCase = CreateNoteUseCase(repository: repository)

        await #expect(throws: AppError.validation(field: "title", reason: "empty")) {
            try await useCase(title: "   ", body: "")
        }
        #expect(repository.createdTitles.isEmpty)
    }

    @Test func refreshIgnoresOffline() async throws {
        let repository = FakeNotesRepository()
        repository.refreshError = .network(.offline)
        try await RefreshNotesUseCase(repository: repository)()
    }
}

@MainActor
@Suite("Notes ViewModels")
struct NotesViewModelTests {
    @Test func listShowsContent() async {
        let repository = FakeNotesRepository()
        repository.notes = [NoteDTO.sample().toDomain()]
        let viewModel = NoteListViewModel(
            observeNotes: ObserveNotesUseCase(repository: repository),
            refreshNotes: RefreshNotesUseCase(repository: repository)
        )

        await viewModel.start()

        #expect(viewModel.state.value?.map(\.id) == ["1"])
    }

    @Test func listShowsErrorWhenCacheEmptyAndRefreshFails() async {
        let repository = FakeNotesRepository()
        repository.refreshError = .server(statusCode: 500, message: nil)
        let viewModel = NoteListViewModel(
            observeNotes: ObserveNotesUseCase(repository: repository),
            refreshNotes: RefreshNotesUseCase(repository: repository)
        )

        await viewModel.start()

        #expect(viewModel.state.error == .server(statusCode: 500, message: nil))
    }

    @Test func createShowsFieldErrorForEmptyTitle() async {
        let viewModel = CreateNoteViewModel(createNote: CreateNoteUseCase(repository: FakeNotesRepository()))

        await viewModel.save()

        #expect(viewModel.titleError != nil)
        #expect(viewModel.createdNote == nil)
    }

    @Test func createEmitsCreatedNote() async {
        let viewModel = CreateNoteViewModel(createNote: CreateNoteUseCase(repository: FakeNotesRepository()))
        viewModel.title = "Hello"

        await viewModel.save()

        #expect(viewModel.createdNote?.title == "Hello")
    }
}

@MainActor
@Suite("Note search ViewModel")
struct NoteSearchViewModelTests {
    private func note(_ id: String) -> Note { Note(id: id, title: id, body: "", updatedAt: .distantPast, isPendingSync: false) }

    @Test func searchesAndPaginates() async {
        let repository = FakeNotesSearchRepository()
        repository.pages[1] = Page(items: (1...10).map { note("\($0)") }, page: 1, hasMore: true)
        repository.pages[2] = Page(items: [note("11")], page: 2, hasMore: false)
        let viewModel = NoteSearchViewModel(searchNotes: SearchNotesUseCase(repository: repository), debounce: .zero)
        viewModel.query = "leg"

        await viewModel.search()
        #expect(viewModel.state.value?.count == 10)

        await viewModel.loadMoreIfNeeded(currentItem: note("10"))
        #expect(viewModel.state.value?.count == 11)
        #expect(repository.queries == ["leg", "leg"])
    }

    @Test func blankQueryShowsEmptyWithoutCallingServer() async {
        let repository = FakeNotesSearchRepository()
        let viewModel = NoteSearchViewModel(searchNotes: SearchNotesUseCase(repository: repository), debounce: .zero)
        viewModel.query = "  "

        await viewModel.search()

        #expect(repository.queries.isEmpty)
    }
}
