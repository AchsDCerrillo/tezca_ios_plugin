import Core

/// Returns the signed-in user, or `nil` when there is no stored session.
/// A storage failure is treated as "no session" so the user can sign in again.
struct GetCurrentUserUseCase: Sendable {
    let repository: any AuthRepository

    func callAsFunction() async -> User? {
        (try? await repository.currentUser()) ?? nil
    }
}
