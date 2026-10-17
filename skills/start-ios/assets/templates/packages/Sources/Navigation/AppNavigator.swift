import Observation
import SwiftUI

/// Top-level flows: the app shows exactly one at a time (like `AppFlow` in Deep Decibels).
public enum AppFlow: Hashable, Sendable {
    case launching
    case unauthenticated
    case authenticated
}

/// Owns the current flow and one `Router` per flow. Switching flows resets the stacks,
/// so logging out never leaves authenticated screens behind.
@MainActor
@Observable
public final class AppNavigator {
    public private(set) var flow: AppFlow
    public let unauthenticatedRouter = Router()
    public let authenticatedRouter = Router()

    public init(flow: AppFlow = .launching) {
        self.flow = flow
    }

    public func switchTo(_ flow: AppFlow) {
        guard flow != self.flow else { return }
        unauthenticatedRouter.reset()
        authenticatedRouter.reset()
        self.flow = flow
    }
}
