@testable import UserProfileFeature
import Core
import Foundation
import Networking

/// Records requests and returns canned responses keyed by "METHOD path".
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

actor FakeWorkoutsRemoteDataSource: WorkoutsRemoteDataSource {
    var pages: [Int: WorkoutsPageDTO] = [:]
    var error: AppError?
    /// When set, the "server" assigns this id instead of keeping the client's.
    var serverAssignedID: String?
    private(set) var created: [CreateWorkoutRequest] = []
    private(set) var fetchedPages: [Int] = []

    func set(page: Int, _ dto: WorkoutsPageDTO) { pages[page] = dto }
    func set(error: AppError?) { self.error = error }
    func set(serverAssignedID: String?) { self.serverAssignedID = serverAssignedID }

    func fetchWorkouts(page: Int) async throws -> WorkoutsPageDTO {
        fetchedPages.append(page)
        if let error { throw error }
        return pages[page] ?? WorkoutsPageDTO(items: [], page: page, totalPages: page)
    }

    func createWorkout(_ request: CreateWorkoutRequest) async throws -> WorkoutDTO {
        if let error { throw error }
        created.append(request)
        return WorkoutDTO(id: serverAssignedID ?? request.id, title: request.title, durationMinutes: request.durationMinutes, performedAt: request.performedAt)
    }
}

final class FakeWorkoutsRepository: WorkoutsRepository, @unchecked Sendable {
    var workouts: [Workout] = []
    var refreshResult: Result<Page<Workout>, AppError> = .success(Page(items: [], page: 1, hasMore: false))
    var pages: [Int: Page<Workout>] = [:]
    private(set) var loadedPages: [Int] = []
    private(set) var added: [Workout] = []

    func observeWorkouts() -> AsyncThrowingStream<[Workout], any Error> {
        let workouts = workouts
        return AsyncThrowingStream { $0.yield(workouts); $0.finish() }
    }

    func refresh() async throws -> Page<Workout> {
        try refreshResult.get()
    }

    func loadPage(_ page: Int) async throws -> Page<Workout> {
        loadedPages.append(page)
        return pages[page] ?? Page(items: [], page: page, hasMore: false)
    }

    func addWorkout(title: String, durationMinutes: Int, performedAt: Date) async throws -> Workout {
        let workout = Workout(id: "new", title: title, durationMinutes: durationMinutes, performedAt: performedAt, isPendingSync: true)
        added.append(workout)
        return workout
    }
}

/// Fixed reference date: 2026-10-01T18:30:00Z (the API sample's `performed_at`).
let sampleDate = Date(timeIntervalSince1970: 1_790_879_400)

extension WorkoutDTO {
    /// `daysAgo` keeps ordering explicit: bigger = older.
    static func sample(id: String = "10", title: String = "Leg day", daysAgo: Double = 0) -> WorkoutDTO {
        WorkoutDTO(id: id, title: title, durationMinutes: 55, performedAt: sampleDate.addingTimeInterval(-daysAgo * 86_400))
    }
}

extension Workout {
    static func sample(id: String, daysAgo: Double = 0, isPendingSync: Bool = false) -> Workout {
        Workout(id: id, title: id, durationMinutes: 30, performedAt: sampleDate.addingTimeInterval(-daysAgo * 86_400), isPendingSync: isPendingSync)
    }
}
