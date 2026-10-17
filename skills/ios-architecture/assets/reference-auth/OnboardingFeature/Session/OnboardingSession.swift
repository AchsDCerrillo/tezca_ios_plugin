import FactoryKit
import Networking

/// Public session API of the Onboarding feature, used by AppFeature at launch
/// (`AppBootstrap`) to pick the first flow and to authenticate API calls.
public enum OnboardingSession {
    /// `true` when a session is stored (the app should start in the authenticated flow).
    public static func hasSession() async -> Bool {
        await Container.shared.getCurrentUserUseCase()() != nil
    }

    /// Bearer-token provider backed by the stored session. Register it in `AppBootstrap`.
    public static func tokenProvider() -> any AuthTokenProvider {
        // Depends on the local session only (not on AuthRepository): the repository needs the
        // APIClient, which needs this provider, so going through it would be a DI cycle.
        SessionTokenProvider(local: Container.shared.sessionLocalDataSource())
    }
}

/// Supplies the stored access token to `AlamofireAPIClient`.
struct SessionTokenProvider: AuthTokenProvider {
    let local: any SessionLocalDataSource

    func accessToken() async -> String? {
        try? await local.load()?.accessToken
    }

    /// The backend contract has no refresh endpoint yet, so a 401 on an authenticated call
    /// is final. Implement `POST auth/refresh` here (with `requiresAuth == false`) when it exists.
    func refreshToken() async -> Bool {
        false
    }
}
