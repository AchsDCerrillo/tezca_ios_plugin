import Foundation

extension WorkoutDTO {
    func toDomain() -> Workout {
        Workout(id: id, title: title, durationMinutes: durationMinutes, performedAt: performedAt)
    }
}

extension WorkoutEntity {
    convenience init(_ workout: Workout) {
        self.init(
            id: workout.id,
            title: workout.title,
            durationMinutes: workout.durationMinutes,
            performedAt: workout.performedAt,
            isPendingSync: workout.isPendingSync,
            syncFailed: workout.syncFailed
        )
    }

    func toDomain() -> Workout {
        Workout(
            id: id,
            title: title,
            durationMinutes: durationMinutes,
            performedAt: performedAt,
            isPendingSync: isPendingSync,
            syncFailed: syncFailed
        )
    }

    func update(from workout: Workout) {
        title = workout.title
        durationMinutes = workout.durationMinutes
        performedAt = workout.performedAt
        isPendingSync = workout.isPendingSync
        syncFailed = workout.syncFailed
    }
}

extension Workout {
    func toCreateRequest() -> CreateWorkoutRequest {
        CreateWorkoutRequest(id: id, title: title, durationMinutes: durationMinutes, performedAt: performedAt)
    }
}
