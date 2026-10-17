import Core
import Foundation

/// Single source of truth for the workout history. The UI observes the local cache;
/// `refresh()` / `loadPage(_:)` pull pages from the server into it; new workouts are saved
/// locally first and reach the server through the outbox.
protocol WorkoutsRepository: Sendable {
    func observeWorkouts() -> AsyncThrowingStream<[Workout], any Error>
    /// Fetches page 1 and reconciles it with the cache. Returns it so the caller knows `hasMore`.
    func refresh() async throws -> Page<Workout>
    /// Fetches and caches page `page` (> 1) for infinite scroll.
    func loadPage(_ page: Int) async throws -> Page<Workout>
    func addWorkout(title: String, durationMinutes: Int, performedAt: Date) async throws -> Workout
}
