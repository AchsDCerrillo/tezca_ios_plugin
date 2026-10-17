import Networking

/// Talks to the workouts API. Returns DTOs; throws `AppError` (mapped by `AlamofireAPIClient`).
protocol WorkoutsRemoteDataSource: Sendable {
    func fetchWorkouts(page: Int) async throws -> WorkoutsPageDTO
    func createWorkout(_ request: CreateWorkoutRequest) async throws -> WorkoutDTO
}

struct DefaultWorkoutsRemoteDataSource: WorkoutsRemoteDataSource {
    let client: any APIClient

    func fetchWorkouts(page: Int) async throws -> WorkoutsPageDTO {
        try await client.request(WorkoutsEndpoint.list(page: page), as: WorkoutsPageDTO.self)
    }

    func createWorkout(_ request: CreateWorkoutRequest) async throws -> WorkoutDTO {
        try await client.request(WorkoutsEndpoint.create(request), as: WorkoutDTO.self)
    }
}
