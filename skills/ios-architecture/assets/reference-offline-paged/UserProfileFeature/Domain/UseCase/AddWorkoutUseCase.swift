import Core
import Foundation

/// Validates and logs a workout. Works offline: it's saved locally and syncs later.
///
/// Validation codes (`AppError.validation`):
/// - `title`: `empty`, `tooLong`
/// - `duration`: `outOfRange` (1...1440 minutes)
/// - `performedAt`: `inFuture`
struct AddWorkoutUseCase: Sendable {
    static let maxTitleLength = 80
    static let durationRange = 1...1440

    let repository: any WorkoutsRepository
    var now: @Sendable () -> Date = { .now }

    func callAsFunction(title: String, durationMinutes: Int, performedAt: Date) async throws -> Workout {
        let title = title.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !title.isEmpty else {
            throw AppError.validation(field: "title", reason: "empty")
        }
        guard title.count <= Self.maxTitleLength else {
            throw AppError.validation(field: "title", reason: "tooLong")
        }
        guard Self.durationRange.contains(durationMinutes) else {
            throw AppError.validation(field: "duration", reason: "outOfRange")
        }
        guard performedAt <= now() else {
            throw AppError.validation(field: "performedAt", reason: "inFuture")
        }
        return try await repository.addWorkout(title: title, durationMinutes: durationMinutes, performedAt: performedAt)
    }
}
