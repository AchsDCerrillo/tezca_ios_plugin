import Foundation
import SwiftData

/// SwiftData row for a workout. `isPendingSync` and `syncFailed` are local-only:
/// the server never sends them, and refreshes must not overwrite rows with unsynced changes.
@Model
final class WorkoutEntity {
    @Attribute(.unique) var id: String
    var title: String
    var durationMinutes: Int
    var performedAt: Date
    var isPendingSync: Bool
    var syncFailed: Bool

    init(id: String, title: String, durationMinutes: Int, performedAt: Date, isPendingSync: Bool, syncFailed: Bool) {
        self.id = id
        self.title = title
        self.durationMinutes = durationMinutes
        self.performedAt = performedAt
        self.isPendingSync = isPendingSync
        self.syncFailed = syncFailed
    }
}

/// Every `@Model` of this feature. AppFeature adds them to the shared `ModelContainer`.
public enum UserProfileModels {
    public static var all: [any PersistentModel.Type] { [WorkoutEntity.self] }
}
