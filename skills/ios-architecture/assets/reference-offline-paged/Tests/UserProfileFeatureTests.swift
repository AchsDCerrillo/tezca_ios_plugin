@testable import UserProfileFeature
import Core
import Database
import Foundation
import Networking
import Testing

// MARK: - API

@Suite("Workouts remote data source")
struct WorkoutsRemoteDataSourceTests {
    @Test func fetchWorkoutsCallsListEndpointWithPage() async throws {
        let client = FakeAPIClient()
        client.responses["GET workouts"] = WorkoutsPageDTO(items: [.sample()], page: 2, totalPages: 3)
        let remote = DefaultWorkoutsRemoteDataSource(client: client)

        let page = try await remote.fetchWorkouts(page: 2)

        #expect(page.items == [.sample()])
        #expect(page.page == 2)
        #expect(client.requests.first?.method == .get)
        #expect(client.requests.first?.path == "workouts")
        #expect(client.requests.first?.query == ["page": "2"])
    }

    @Test func decodesTheRealResponseSample() throws {
        let json = #"{"items":[{"id":"10","title":"Leg day","duration_minutes":55,"performed_at":"2026-10-01T18:30:00Z"}],"page":1,"total_pages":3}"#
        let page = try JSONCoders.decoder.decode(WorkoutsPageDTO.self, from: Data(json.utf8))

        #expect(page.items == [WorkoutDTO(id: "10", title: "Leg day", durationMinutes: 55, performedAt: sampleDate)])
        #expect(page.page == 1)
        #expect(page.totalPages == 3)
    }

    @Test func createWorkoutPostsTheRequest() async throws {
        let client = FakeAPIClient()
        client.responses["POST workouts"] = WorkoutDTO.sample(id: "abc")
        let remote = DefaultWorkoutsRemoteDataSource(client: client)
        let request = CreateWorkoutRequest(id: "abc", title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        let saved = try await remote.createWorkout(request)

        #expect(saved.id == "abc")
        #expect(client.requests.first?.method == .post)
        #expect(client.requests.first?.body as? CreateWorkoutRequest == request)
    }

    @Test func createRequestEncodesSnakeCaseAndISODates() throws {
        let request = CreateWorkoutRequest(id: "abc", title: "Leg day", durationMinutes: 55, performedAt: sampleDate)
        let json = try #require(String(data: JSONCoders.encoder.encode(request), encoding: .utf8))

        #expect(json.contains(#""duration_minutes":55"#))
        #expect(json.contains(#""performed_at":"2026-10-01T18:30:00Z""#))
    }

    @Test func errorsPropagateAsAppError() async {
        let client = FakeAPIClient()
        client.error = .network(.offline)
        let remote = DefaultWorkoutsRemoteDataSource(client: client)

        await #expect(throws: AppError.network(.offline)) {
            try await remote.fetchWorkouts(page: 1)
        }
    }
}

// MARK: - DAO / local data source

@Suite("Workouts local data source")
struct WorkoutsLocalDataSourceTests {
    private func makeLocal() -> DefaultWorkoutsLocalDataSource {
        DefaultWorkoutsLocalDataSource(database: .inMemory(UserProfileModels.all))
    }

    @Test func observeEmitsAfterWrites() async throws {
        let local = makeLocal()
        var iterator = local.observeWorkouts().makeAsyncIterator()
        #expect(try await iterator.next() == [])

        try await local.upsertSynced([.sample(id: "1")])

        #expect(try await iterator.next()?.map(\.id) == ["1"])
    }

    @Test func fetchAllReturnsMostRecentFirst() async throws {
        let local = makeLocal()
        try await local.upsertSynced([.sample(id: "old", daysAgo: 5), .sample(id: "new", daysAgo: 0), .sample(id: "mid", daysAgo: 2)])

        #expect(try await local.dao.fetchAll().map(\.id) == ["new", "mid", "old"])
    }

    @Test func replaceFirstPageKeepsPendingRowsAndOlderPages() async throws {
        let local = makeLocal()
        try await local.upsertSynced([
            .sample(id: "deletedOnServer", daysAgo: 1),   // newer than page 1's last item, missing → removed
            .sample(id: "page2", daysAgo: 10),            // older than page 1's last item → kept
        ])
        try await local.insertPending(.sample(id: "offline", daysAgo: 1))

        try await local.replaceFirstPage(with: [.sample(id: "a", daysAgo: 0), .sample(id: "b", daysAgo: 3)], isLastPage: false)

        let ids = Set(try await local.dao.fetchAll().map(\.id))
        #expect(ids == ["a", "b", "offline", "page2"])
    }

    @Test func replaceLastPageDeletesEveryMissingSyncedRow() async throws {
        let local = makeLocal()
        try await local.upsertSynced([.sample(id: "gone", daysAgo: 10)])
        try await local.insertPending(.sample(id: "offline", daysAgo: 20))

        try await local.replaceFirstPage(with: [.sample(id: "a")], isLastPage: true)

        #expect(Set(try await local.dao.fetchAll().map(\.id)) == ["a", "offline"])
    }

    @Test func serverDataNeverOverwritesPendingRows() async throws {
        let local = makeLocal()
        try await local.insertPending(Workout(id: "1", title: "Mine", durationMinutes: 20, performedAt: sampleDate))

        try await local.upsertSynced([Workout(id: "1", title: "Server", durationMinutes: 90, performedAt: sampleDate)])

        let row = try #require(try await local.dao.fetchAll().first)
        #expect(row.title == "Mine")
        #expect(row.isPendingSync)
    }

    @Test func markSyncedReplacesTheLocalIdWithTheServerId() async throws {
        let local = makeLocal()
        try await local.insertPending(.sample(id: "client-id"))

        try await local.markSynced(id: "client-id", with: .sample(id: "server-id"))

        let rows = try await local.dao.fetchAll()
        #expect(rows.map(\.id) == ["server-id"])
        #expect(rows.first?.isPendingSync == false)
    }

    @Test func markFailedFlagsTheRow() async throws {
        let local = makeLocal()
        try await local.insertPending(.sample(id: "1"))

        try await local.markFailed(id: "1")

        let row = try #require(try await local.dao.fetchAll().first)
        #expect(row.syncFailed)
        #expect(!row.isPendingSync)
    }
}

// MARK: - Repository

@Suite("Workouts repository")
struct WorkoutsRepositoryTests {
    private struct Harness {
        let repository: DefaultWorkoutsRepository
        let remote: FakeWorkoutsRemoteDataSource
        let local: DefaultWorkoutsLocalDataSource
        let engine: SyncEngine
        let store: InMemoryPendingOperationStore
    }

    private func makeHarness(online: Bool = true, maxAttempts: Int = 5, store: InMemoryPendingOperationStore = InMemoryPendingOperationStore()) async -> Harness {
        let remote = FakeWorkoutsRemoteDataSource()
        let local = DefaultWorkoutsLocalDataSource(database: .inMemory(UserProfileModels.all))
        let engine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: online), maxAttempts: maxAttempts)
        await engine.register(WorkoutsSyncHandler(remote: remote, local: local))
        let repository = DefaultWorkoutsRepository(remote: remote, local: local, syncEngine: engine)
        return Harness(repository: repository, remote: remote, local: local, engine: engine, store: store)
    }

    @Test func refreshWritesPageOneLocallyAndReportsHasMore() async throws {
        let h = await makeHarness()
        await h.remote.set(page: 1, WorkoutsPageDTO(items: [.sample(id: "1"), .sample(id: "2", daysAgo: 1)], page: 1, totalPages: 3))

        let page = try await h.repository.refresh()

        #expect(page.hasMore)
        #expect(page.items.map(\.id) == ["1", "2"])
        #expect(try await h.local.dao.fetchAll().map(\.id) == ["1", "2"])
    }

    @Test func loadPageCachesWithoutRemovingEarlierPages() async throws {
        let h = await makeHarness()
        await h.remote.set(page: 1, WorkoutsPageDTO(items: [.sample(id: "1")], page: 1, totalPages: 2))
        await h.remote.set(page: 2, WorkoutsPageDTO(items: [.sample(id: "2", daysAgo: 7)], page: 2, totalPages: 2))
        _ = try await h.repository.refresh()

        let page2 = try await h.repository.loadPage(2)

        #expect(!page2.hasMore)
        #expect(try await h.local.dao.fetchAll().map(\.id) == ["1", "2"])
    }

    @Test func refreshOfflineThrowsAndKeepsTheCache() async throws {
        let h = await makeHarness()
        try await h.local.upsertSynced([.sample(id: "cached")])
        await h.remote.set(error: .network(.offline))

        await #expect(throws: AppError.network(.offline)) { try await h.repository.refresh() }
        #expect(try await h.local.dao.fetchAll().map(\.id) == ["cached"])
    }

    @Test func addWhileOfflineIsSavedLocallyAndQueued() async throws {
        let h = await makeHarness(online: false)

        let workout = try await h.repository.addWorkout(title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        #expect(workout.isPendingSync)
        #expect(try await h.local.dao.fetchAll().map(\.id) == [workout.id])
        #expect(await h.engine.pendingCount() == 1)
        #expect(await h.remote.created.isEmpty)
    }

    @Test func queuedWorkoutSyncsWhenConnectivityReturns() async throws {
        let store = InMemoryPendingOperationStore()
        let offline = await makeHarness(online: false, store: store)
        let workout = try await offline.repository.addWorkout(title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        // Same outbox and database, now online: draining replays the queued create.
        let onlineEngine = SyncEngine(store: store, connectivity: StaticConnectivityMonitor(isConnected: true))
        await onlineEngine.register(WorkoutsSyncHandler(remote: offline.remote, local: offline.local))
        await onlineEngine.drain()

        #expect(await offline.remote.created.map(\.id) == [workout.id])
        #expect(await onlineEngine.pendingCount() == 0)
        #expect(try await offline.local.dao.fetchAll().first?.isPendingSync == false)
    }

    @Test func addWhileOnlineSyncsAndMarksSynced() async throws {
        let h = await makeHarness(online: true)

        let workout = try await h.repository.addWorkout(title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        #expect(await h.remote.created.map(\.id) == [workout.id])
        #expect(try await h.local.dao.fetchAll().first?.isPendingSync == false)
        #expect(await h.engine.pendingCount() == 0)
    }

    @Test func serverAssignedIdReplacesTheLocalRow() async throws {
        let h = await makeHarness(online: true)
        await h.remote.set(serverAssignedID: "server-1")

        _ = try await h.repository.addWorkout(title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        #expect(try await h.local.dao.fetchAll().map(\.id) == ["server-1"])
    }

    @Test func rejectedWorkoutIsMarkedFailedWhenTheOutboxGivesUp() async throws {
        let h = await makeHarness(online: true, maxAttempts: 1)
        await h.remote.set(error: .server(statusCode: 422, message: nil))

        _ = try await h.repository.addWorkout(title: "Leg day", durationMinutes: 55, performedAt: sampleDate)

        let row = try #require(try await h.local.dao.fetchAll().first)
        #expect(row.syncFailed)
        #expect(await h.engine.pendingCount() == 0)
    }
}

// MARK: - Use cases

@Suite("Workout use cases")
struct WorkoutUseCaseTests {
    private func addUseCase(_ repository: FakeWorkoutsRepository) -> AddWorkoutUseCase {
        AddWorkoutUseCase(repository: repository, now: { sampleDate })
    }

    @Test func addRejectsEmptyTitle() async {
        let repository = FakeWorkoutsRepository()
        await #expect(throws: AppError.validation(field: "title", reason: "empty")) {
            try await addUseCase(repository)(title: "  ", durationMinutes: 30, performedAt: sampleDate)
        }
        #expect(repository.added.isEmpty)
    }

    @Test func addRejectsDurationOutOfRange() async {
        await #expect(throws: AppError.validation(field: "duration", reason: "outOfRange")) {
            try await addUseCase(FakeWorkoutsRepository())(title: "Run", durationMinutes: 0, performedAt: sampleDate)
        }
    }

    @Test func addRejectsFutureDates() async {
        await #expect(throws: AppError.validation(field: "performedAt", reason: "inFuture")) {
            try await addUseCase(FakeWorkoutsRepository())(title: "Run", durationMinutes: 30, performedAt: sampleDate.addingTimeInterval(60))
        }
    }

    @Test func addTrimsTheTitle() async throws {
        let repository = FakeWorkoutsRepository()
        let workout = try await addUseCase(repository)(title: "  Leg day ", durationMinutes: 55, performedAt: sampleDate)
        #expect(workout.title == "Leg day")
    }

    @Test func refreshTreatsOfflineAsNoUpdate() async throws {
        let repository = FakeWorkoutsRepository()
        repository.refreshResult = .failure(.network(.offline))
        #expect(try await RefreshWorkoutsUseCase(repository: repository)() == nil)
    }

    @Test func refreshPropagatesOtherErrors() async {
        let repository = FakeWorkoutsRepository()
        repository.refreshResult = .failure(.server(statusCode: 500, message: nil))
        await #expect(throws: AppError.server(statusCode: 500, message: nil)) {
            try await RefreshWorkoutsUseCase(repository: repository)()
        }
    }
}

// MARK: - ViewModels

@MainActor
@Suite("Workout history ViewModel")
struct WorkoutHistoryViewModelTests {
    private func makeViewModel(_ repository: FakeWorkoutsRepository) -> WorkoutHistoryViewModel {
        WorkoutHistoryViewModel(
            observeWorkouts: ObserveWorkoutsUseCase(repository: repository),
            refreshWorkouts: RefreshWorkoutsUseCase(repository: repository),
            loadMoreWorkouts: LoadMoreWorkoutsUseCase(repository: repository)
        )
    }

    @Test func showsCachedWorkouts() async {
        let repository = FakeWorkoutsRepository()
        repository.workouts = [.sample(id: "1")]
        let viewModel = makeViewModel(repository)

        await viewModel.start()

        #expect(viewModel.state.value?.map(\.id) == ["1"])
        #expect(!viewModel.isShowingCachedData)
    }

    @Test func loadsTheNextPageWhenTheLastRowAppears() async {
        let repository = FakeWorkoutsRepository()
        let firstPage = (1...10).map { Workout.sample(id: "\($0)", daysAgo: Double($0)) }
        repository.workouts = firstPage
        repository.refreshResult = .success(Page(items: firstPage, page: 1, hasMore: true))
        repository.pages[2] = Page(items: [.sample(id: "11", daysAgo: 11)], page: 2, hasMore: false)
        let viewModel = makeViewModel(repository)
        await viewModel.start()

        await viewModel.loadMoreIfNeeded(currentItem: firstPage[0])   // not near the end: ignored
        await viewModel.loadMoreIfNeeded(currentItem: firstPage[9])
        await viewModel.loadMoreIfNeeded(currentItem: firstPage[9])   // page 2 was the last one

        #expect(repository.loadedPages == [2])
        #expect(!viewModel.isLoadingMore)
    }

    @Test func showsErrorWhenCacheIsEmptyAndRefreshFails() async {
        let repository = FakeWorkoutsRepository()
        repository.refreshResult = .failure(.server(statusCode: 500, message: nil))
        let viewModel = makeViewModel(repository)

        await viewModel.start()

        #expect(viewModel.state.error == .server(statusCode: 500, message: nil))
    }

    @Test func offlineKeepsCachedWorkoutsAndFlagsThem() async {
        let repository = FakeWorkoutsRepository()
        repository.workouts = [.sample(id: "cached", isPendingSync: true)]
        repository.refreshResult = .failure(.network(.offline))
        let viewModel = makeViewModel(repository)

        await viewModel.start()

        #expect(viewModel.state.value?.map(\.id) == ["cached"])
        #expect(viewModel.isShowingCachedData)
    }

    @Test func offlineWithEmptyCacheShowsEmptyNotError() async {
        let repository = FakeWorkoutsRepository()
        repository.refreshResult = .failure(.network(.offline))
        let viewModel = makeViewModel(repository)

        await viewModel.start()

        #expect(viewModel.state == .empty)
    }

    @Test func pullToRefreshClearsTheOfflineFlag() async {
        let repository = FakeWorkoutsRepository()
        repository.workouts = [.sample(id: "1")]
        repository.refreshResult = .failure(.network(.offline))
        let viewModel = makeViewModel(repository)
        await viewModel.start()

        repository.refreshResult = .success(Page(items: [.sample(id: "1")], page: 1, hasMore: false))
        await viewModel.refresh()

        #expect(!viewModel.isShowingCachedData)
    }

    @Test func retryRestartsLoading() {
        let viewModel = makeViewModel(FakeWorkoutsRepository())
        viewModel.retry()
        #expect(viewModel.loadID == 1)
        #expect(viewModel.state.isLoading)
    }
}

@MainActor
@Suite("Add workout ViewModel")
struct AddWorkoutViewModelTests {
    private func makeViewModel(_ repository: FakeWorkoutsRepository = FakeWorkoutsRepository(), performedAt: Date = sampleDate) -> AddWorkoutViewModel {
        AddWorkoutViewModel(addWorkout: AddWorkoutUseCase(repository: repository, now: { sampleDate }), performedAt: performedAt)
    }

    @Test func emptyTitleShowsFieldError() async {
        let viewModel = makeViewModel()

        await viewModel.save()

        #expect(viewModel.titleError != nil)
        #expect(viewModel.createdWorkout == nil)
        #expect(!viewModel.canSave)
    }

    @Test func futureDateShowsFieldError() async {
        let viewModel = makeViewModel(performedAt: sampleDate.addingTimeInterval(3_600))
        viewModel.title = "Leg day"

        await viewModel.save()

        #expect(viewModel.performedAtError != nil)
        #expect(viewModel.createdWorkout == nil)
    }

    @Test func editingClearsTheFieldError() async {
        let viewModel = makeViewModel()
        await viewModel.save()

        viewModel.title = "L"

        #expect(viewModel.titleError == nil)
    }

    @Test func savingEmitsTheCreatedWorkout() async {
        let repository = FakeWorkoutsRepository()
        let viewModel = makeViewModel(repository)
        viewModel.title = "Leg day"
        viewModel.durationMinutes = 55

        await viewModel.save()

        #expect(viewModel.createdWorkout?.title == "Leg day")
        #expect(repository.added.first?.durationMinutes == 55)
        #expect(!viewModel.isSaving)
    }
}
