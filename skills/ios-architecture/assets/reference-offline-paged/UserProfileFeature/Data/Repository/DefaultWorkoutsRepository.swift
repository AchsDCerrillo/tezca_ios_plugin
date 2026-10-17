import Core
import Foundation

/// Offline-first, paginated repository:
/// - reads always come from the local cache;
/// - `refresh()` reconciles page 1 without wiping older cached pages; `loadPage(_:)` caches more;
/// - `addWorkout` writes locally first and enqueues a `PendingOperation` the `SyncEngine`
///   replays (now if online, later when connectivity returns).
struct DefaultWorkoutsRepository: WorkoutsRepository {
    static let createKind = "userProfile.createWorkout"

    let remote: any WorkoutsRemoteDataSource
    let local: any WorkoutsLocalDataSource
    let syncEngine: SyncEngine
    let makeID: @Sendable () -> String

    init(
        remote: any WorkoutsRemoteDataSource,
        local: any WorkoutsLocalDataSource,
        syncEngine: SyncEngine,
        makeID: @escaping @Sendable () -> String = { UUID().uuidString }
    ) {
        self.remote = remote
        self.local = local
        self.syncEngine = syncEngine
        self.makeID = makeID
    }

    func observeWorkouts() -> AsyncThrowingStream<[Workout], any Error> {
        local.observeWorkouts()
    }

    func refresh() async throws -> Page<Workout> {
        let page = try await fetch(page: 1)
        try await local.replaceFirstPage(with: page.items, isLastPage: !page.hasMore)
        return page
    }

    func loadPage(_ page: Int) async throws -> Page<Workout> {
        let result = try await fetch(page: page)
        try await local.upsertSynced(result.items)
        return result
    }

    func addWorkout(title: String, durationMinutes: Int, performedAt: Date) async throws -> Workout {
        let workout = Workout(id: makeID(), title: title, durationMinutes: durationMinutes, performedAt: performedAt, isPendingSync: true)
        try await local.insertPending(workout)
        try await syncEngine.enqueue(PendingOperation(kind: Self.createKind, encoding: workout.toCreateRequest()))
        return workout
    }

    private func fetch(page: Int) async throws -> Page<Workout> {
        let dto = try await remote.fetchWorkouts(page: page)
        return Page(items: dto.items.map { $0.toDomain() }, page: dto.page, hasMore: dto.page < dto.totalPages)
    }
}
