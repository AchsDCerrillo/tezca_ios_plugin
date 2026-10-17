import DesignSystem
import Navigation
import SwiftUI

/// Maps `UserProfileRoute` cases to screens. `AppDestinations` (AppFeature) forwards here,
/// so this is the only public entry point of the module's UI.
public enum UserProfileDestinations {
    @MainActor
    @ViewBuilder
    public static func view(for route: UserProfileRoute) -> some View {
        switch route {
        case .root:
            // Replace with the feature's entry screen (make-screen does this).
            UserProfilePlaceholderScreen()
        case .workoutHistory:
            WorkoutHistoryScreen()
        case .addWorkout:
            AddWorkoutScreen()
        // tezca-ios:userProfile-destinations
        }
    }
}

/// Temporary entry screen so the module compiles and can be navigated to before
/// its first real screen exists. Delete it once `.root` points to a real screen.
struct UserProfilePlaceholderScreen: View {
    @Environment(\.appTheme) private var theme

    var body: some View {
        Text(verbatim: "UserProfile")
            .font(theme.typography.title)
            .foregroundStyle(theme.colors.onSurface)
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(theme.colors.background)
    }
}
