import Core
import Foundation

/// The only thing remote data sources depend on. Tests swap it for a fake.
public protocol APIClient: Sendable {
    /// Performs the request and decodes the JSON body into `Response`.
    /// Always throws `AppError`.
    func request<Response: Decodable & Sendable>(_ endpoint: any Endpoint, as type: Response.Type) async throws -> Response
}

public extension APIClient {
    func request<Response: Decodable & Sendable>(_ endpoint: any Endpoint) async throws -> Response {
        try await request(endpoint, as: Response.self)
    }

    /// For calls whose response body is ignored.
    func send(_ endpoint: any Endpoint) async throws {
        _ = try await request(endpoint, as: EmptyResponse.self)
    }
}

public enum JSONCoders {
    /// snake_case JSON ⇄ camelCase Swift, ISO-8601 dates.
    public static let decoder: JSONDecoder = {
        let decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
        decoder.dateDecodingStrategy = .iso8601
        return decoder
    }()

    public static let encoder: JSONEncoder = {
        let encoder = JSONEncoder()
        encoder.keyEncodingStrategy = .convertToSnakeCase
        encoder.dateEncodingStrategy = .iso8601
        return encoder
    }()
}
