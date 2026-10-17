import Foundation

/// A workout the user performed. Plain domain value: no Codable, no persistence.
struct Workout: Identifiable, Equatable, Sendable {
    let id: String
    var title: String
    var durationMinutes: Int
    var performedAt: Date
    /// True while the workout only exists on the device and waits in the sync outbox.
    var isPendingSync: Bool = false
    /// True when the server kept rejecting it and the outbox gave up.
    var syncFailed: Bool = false
}
