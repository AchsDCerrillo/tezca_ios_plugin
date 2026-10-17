import Foundation
import SwiftData

/// SwiftData row for a note. `isPendingSync` is local-only: the server never sends it,
/// and refreshes must not overwrite rows that still have unsynced changes.
@Model
final class NoteEntity {
    @Attribute(.unique) var id: String
    var title: String
    var body: String
    var updatedAt: Date
    var isPendingSync: Bool

    init(id: String, title: String, body: String, updatedAt: Date, isPendingSync: Bool) {
        self.id = id
        self.title = title
        self.body = body
        self.updatedAt = updatedAt
        self.isPendingSync = isPendingSync
    }
}

/// Every `@Model` of this feature. AppFeature adds them to the shared `ModelContainer`.
public enum NotesModels {
    public static var all: [any PersistentModel.Type] { [NoteEntity.self] }
}
