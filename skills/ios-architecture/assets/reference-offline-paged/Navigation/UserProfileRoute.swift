/// Screens of the UserProfile feature. Any feature can navigate here with
/// `router.push(.userProfile(.root))` without importing UserProfileFeature.
public enum UserProfileRoute: Hashable, Sendable {
    /// The feature's entry screen.
    case root
    /// Paginated, offline-first list of the user's workouts.
    case workoutHistory
    /// Sheet to log a workout (works offline).
    case addWorkout
    // tezca-ios:userProfile-routes
}
