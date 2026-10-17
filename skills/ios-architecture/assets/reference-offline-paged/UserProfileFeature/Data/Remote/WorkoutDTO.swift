import Foundation

/// Wire format of one item of `GET workouts`. JSON keys are snake_case
/// (`duration_minutes`, `performed_at`); `JSONCoders` converts them and parses ISO-8601 dates.
struct WorkoutDTO: Codable, Equatable, Sendable {
    let id: String
    let title: String
    let durationMinutes: Int
    let performedAt: Date
}

/// Envelope of `GET workouts?page=N`: `{"items": [...], "page": 1, "total_pages": 3}`.
struct WorkoutsPageDTO: Decodable, Equatable, Sendable {
    let items: [WorkoutDTO]
    let page: Int
    let totalPages: Int
}

/// Body of `POST workouts`. The id is generated on the device so the workout can exist
/// (and be shown) before the server knows about it.
struct CreateWorkoutRequest: Codable, Equatable, Sendable {
    let id: String
    let title: String
    let durationMinutes: Int
    let performedAt: Date
}
