import Core

/// Remote-only repository (auth is never offline-first): the server decides, then the
/// session is stored locally so the next launch starts in the authenticated flow.
struct DefaultAuthRepository: AuthRepository {
    let remote: any OnboardingRemoteDataSource
    let local: any SessionLocalDataSource

    func login(email: String, password: String) async throws -> User {
        let response = try await remote.login(LoginRequest(email: email, password: password))
        try await local.save(response.toStoredSession())
        return response.user.toDomain()
    }

    func currentUser() async throws -> User? {
        try await local.load()?.toUser()
    }

    func logout() async throws {
        try await local.clear()
    }
}
