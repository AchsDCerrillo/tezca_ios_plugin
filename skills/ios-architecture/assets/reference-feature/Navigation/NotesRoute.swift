/// Screens of the Notes feature. Any feature can navigate here with
/// `router.push(.notes(.root))` without importing NotesFeature.
public enum NotesRoute: Hashable, Sendable {
    /// The feature's entry screen.
    case root
    case create
    case search
    // tezca-ios:notes-routes
}
