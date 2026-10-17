import Core
import FactoryKit
import Foundation

/// Replays workouts created offline against `POST workouts` and marks the local rows synced.
struct WorkoutsSyncHandler: SyncHandler {
    let kind = DefaultWorkoutsRepository.createKind
    let remote: any WorkoutsRemoteDataSource
    let local: any WorkoutsLocalDataSource

    func perform(_ operation: PendingOperation) async throws {
        let request = try operation.decode(CreateWorkoutRequest.self)
        let saved = try await remote.createWorkout(request)
        try await local.markSynced(id: request.id, with: saved.toDomain())
    }

    /// The server kept rejecting it: flag the row so the UI shows "failed" instead of "syncing" forever.
    func discard(_ operation: PendingOperation, error: any Error) async {
        guard let request = try? operation.decode(CreateWorkoutRequest.self) else { return }
        try? await local.markFailed(id: request.id)
    }
}

/// Registered by AppBootstrap: `await syncEngine.register(UserProfileSync.handler())`.
public enum UserProfileSync {
    public static func handler() -> any SyncHandler {
        WorkoutsSyncHandler(
            remote: Container.shared.workoutsRemoteDataSource(),
            local: Container.shared.workoutsLocalDataSource()
        )
    }
}
