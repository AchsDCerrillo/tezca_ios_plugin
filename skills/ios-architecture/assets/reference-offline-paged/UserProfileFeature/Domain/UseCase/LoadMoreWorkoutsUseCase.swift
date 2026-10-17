import Core

/// Fetches and caches one more page of the history (infinite scroll).
struct LoadMoreWorkoutsUseCase: Sendable {
    let repository: any WorkoutsRepository

    func callAsFunction(page: Int) async throws -> Page<Workout> {
        try await repository.loadPage(page)
    }
}
