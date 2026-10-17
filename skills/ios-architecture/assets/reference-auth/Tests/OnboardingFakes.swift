@testable import OnboardingFeature
import Core
import Foundation
import Networking

/// Records requests and returns canned responses (or throws `error`).
final class FakeAPIClient: APIClient, @unchecked Sendable {
    private let lock = NSLock()
    private var _requests: [any Endpoint] = []
    var requests: [any Endpoint] { lock.withLock { _requests } }
    var responses: [String: any Sendable] = [:]
    var error: AppError?

    func request<Response: Decodable & Sendable>(_ endpoint: any Endpoint, as type: Response.Type) async throws -> Response {
        lock.withLock { _requests.append(endpoint) }
        if let error { throw error }
        guard let response = responses["\(endpoint.method.rawValue) \(endpoint.path)"] as? Response else {
            throw AppError.notFound
        }
        return response
    }
}

actor InMemorySessionLocalDataSource: SessionLocalDataSource {
    private(set) var session: StoredSession?
    func load() async throws -> StoredSession? { session }
    func save(_ session: StoredSession) async throws { self.session = session }
    func clear() async throws { session = nil }
}

final class FakeAuthRepository: AuthRepository, @unchecked Sendable {
    var result: Result<User, AppError> = .success(User(id: 1, name: "Ana"))
    private(set) var logins: [(email: String, password: String)] = []

    func login(email: String, password: String) async throws -> User {
        logins.append((email, password))
        return try result.get()
    }

    func currentUser() async throws -> User? { nil }
    func logout() async throws {}
}

extension LoginResponseDTO {
    static let sample = LoginResponseDTO(accessToken: "at", refreshToken: "rt", user: UserDTO(id: 1, name: "Ana"))
}
