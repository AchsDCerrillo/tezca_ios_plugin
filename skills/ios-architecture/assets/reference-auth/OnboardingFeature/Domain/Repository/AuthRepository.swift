/// Authentication. Remote-only by design: login never works offline and is never cached
/// as a "pending" operation; only the resulting session is persisted.
protocol AuthRepository: Sendable {
    /// Calls the server and persists the session on success.
    func login(email: String, password: String) async throws -> User
    /// The user of the stored session, or `nil` when signed out.
    func currentUser() async throws -> User?
    func logout() async throws
}
