import Observation
import SwiftUI

/// One navigation stack (plus its sheet / full-screen cover).
///
/// Get it in any view with `@Environment(Router.self) private var router` and call
/// `router.push(...)`. ViewModels don't hold the router: they emit an event or the screen
/// passes a closure, which keeps them testable and UI-framework free.
@MainActor
@Observable
public final class Router {
    public var path: [AppRoute] = []
    public var sheet: AppRoute?
    public var fullScreenCover: AppRoute?

    public init() {}

    public func push(_ route: AppRoute) { path.append(route) }

    public func pop() {
        guard !path.isEmpty else { return }
        path.removeLast()
    }

    public func popToRoot() { path.removeAll() }

    /// Replaces the whole stack, e.g. after finishing a wizard.
    public func replace(with routes: [AppRoute]) { path = routes }

    public func present(_ route: AppRoute) { sheet = route }
    public func presentFullScreen(_ route: AppRoute) { fullScreenCover = route }

    public func dismiss() {
        sheet = nil
        fullScreenCover = nil
    }

    public func reset() {
        path.removeAll()
        sheet = nil
        fullScreenCover = nil
    }
}
