import Core

/// Pulls page 1 of the history from the server. Being offline is not an error:
/// it returns `nil` and the user keeps seeing the cached workouts.
struct RefreshWorkoutsUseCase: Sendable {
    let repository: any WorkoutsRepository

    func callAsFunction() async throws -> Page<Workout>? {
        do {
            return try await repository.refresh()
        } catch let error as AppError where error.isOffline {
            return nil
        }
    }
}
