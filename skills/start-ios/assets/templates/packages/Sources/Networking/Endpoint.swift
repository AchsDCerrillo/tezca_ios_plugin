import Foundation

public enum HTTPVerb: String, Sendable {
    case get = "GET", post = "POST", put = "PUT", patch = "PATCH", delete = "DELETE"
}

/// Describes one HTTP call. Feature modules declare an enum conforming to `Endpoint`
/// (e.g. `NotesEndpoint`) so every request of a feature lives in one place.
public protocol Endpoint: Sendable {
    /// Path relative to `AppConfiguration.baseURL`, without a leading slash: `"notes/42"`.
    var path: String { get }
    var method: HTTPVerb { get }
    /// Query string items (any method).
    var query: [String: String] { get }
    /// JSON body for POST / PUT / PATCH.
    var body: (any Encodable & Sendable)? { get }
    var headers: [String: String] { get }
    /// Adds the bearer token from `AuthTokenProvider` and refreshes it on 401.
    var requiresAuth: Bool { get }
}

public extension Endpoint {
    var query: [String: String] { [:] }
    var body: (any Encodable & Sendable)? { nil }
    var headers: [String: String] { [:] }
    var requiresAuth: Bool { true }
}

/// Used for endpoints that answer with an empty body (204) or a body you don't care about.
public struct EmptyResponse: Decodable, Sendable {
    public init() {}
}
