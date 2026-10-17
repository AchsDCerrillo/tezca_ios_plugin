import Core
import Foundation

/// Persists the authenticated session. Tokens are secrets, so they go to the Keychain through
/// Core's `SecureStore` (never SwiftData or UserDefaults).
protocol SessionLocalDataSource: Sendable {
    func load() async throws -> StoredSession?
    func save(_ session: StoredSession) async throws
    func clear() async throws
}

/// What is persisted after a successful login.
struct StoredSession: Codable, Sendable, Equatable {
    var accessToken: String
    var refreshToken: String
    var userID: Int
    var userName: String
}

/// An actor so reads from the auth interceptor and writes from login/logout never interleave;
/// it caches the session to avoid a Keychain round trip on every request.
actor DefaultSessionLocalDataSource: SessionLocalDataSource {
    private static let key = "onboarding.session"
    private let store: any SecureStore
    private var cache: StoredSession??

    init(store: any SecureStore) {
        self.store = store
    }

    func load() throws -> StoredSession? {
        if let cache { return cache }
        let session = try store.value(StoredSession.self, for: Self.key)
        cache = .some(session)
        return session
    }

    func save(_ session: StoredSession) throws {
        try store.set(session, for: Self.key)
        cache = .some(session)
    }

    func clear() throws {
        try store.set(nil as StoredSession?, for: Self.key)
        cache = .some(nil)
    }
}
