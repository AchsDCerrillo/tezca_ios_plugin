import Foundation

/// Domain model: what the rest of the app (use cases, ViewModels, UI) works with.
/// No Codable, no persistence annotations — DTOs and entities map to and from it.
struct Note: Identifiable, Equatable, Sendable {
    let id: String
    var title: String
    var body: String
    var updatedAt: Date
    /// True while the note only exists locally and is waiting in the sync outbox.
    var isPendingSync: Bool
}
