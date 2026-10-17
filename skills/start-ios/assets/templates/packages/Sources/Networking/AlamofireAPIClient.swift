import Alamofire
import Core
import Foundation

/// `APIClient` backed by Alamofire.
///
/// - Builds URLs from `AppConfiguration.baseURL` + `Endpoint.path`.
/// - Encodes bodies as snake_case JSON and decodes responses with `JSONCoders.decoder`.
/// - Adds the bearer token and refreshes it once on 401 through `AuthInterceptor`.
/// - Retries idempotent requests on transient failures (Alamofire `RetryPolicy`).
/// - Maps every failure to `AppError`.
public final class AlamofireAPIClient: APIClient {
    private let baseURL: URL
    private let session: Session
    private let authInterceptor: AuthInterceptor

    public init(
        configuration: AppConfiguration,
        tokenProvider: any AuthTokenProvider,
        session: Session? = nil
    ) {
        self.baseURL = configuration.baseURL
        self.authInterceptor = AuthInterceptor(tokenProvider: tokenProvider)
        self.session = session ?? Session(
            interceptor: RetryPolicy(retryLimit: 2),
            eventMonitors: configuration.isProduction ? [] : [NetworkLogger()]
        )
    }

    public func request<Response: Decodable & Sendable>(_ endpoint: any Endpoint, as type: Response.Type) async throws -> Response {
        let url = baseURL.appending(path: endpoint.path)
        let request: DataRequest

        if let body = endpoint.body {
            request = session.request(
                url.appending(queryItems: endpoint.query.map { URLQueryItem(name: $0.key, value: $0.value) }),
                method: HTTPMethod(rawValue: endpoint.method.rawValue),
                parameters: AnyEncodable(body),
                encoder: JSONParameterEncoder(encoder: JSONCoders.encoder),
                headers: HTTPHeaders(endpoint.headers),
                interceptor: endpoint.requiresAuth ? authInterceptor : nil
            )
        } else {
            request = session.request(
                url,
                method: HTTPMethod(rawValue: endpoint.method.rawValue),
                parameters: endpoint.query,
                encoder: URLEncodedFormParameterEncoder(destination: .queryString),
                headers: HTTPHeaders(endpoint.headers),
                interceptor: endpoint.requiresAuth ? authInterceptor : nil
            )
        }

        let response = await request
            .validate()
            .serializingDecodable(
                Response.self,
                decoder: JSONCoders.decoder,
                emptyResponseCodes: [200, 204, 205],
                emptyRequestMethods: [.head, .delete]
            )
            .response

        switch response.result {
        case let .success(value):
            return value
        case let .failure(error):
            throw Self.map(error, statusCode: response.response?.statusCode, data: response.data)
        }
    }

    static func map(_ error: AFError, statusCode: Int?, data: Data?) -> AppError {
        if error.isExplicitlyCancelledError { return .cancelled }
        if let statusCode {
            switch statusCode {
            case 401: return .unauthorized
            case 403: return .forbidden
            case 404: return .notFound
            case 400...599 where !(200..<300).contains(statusCode):
                let message = data.flatMap { try? JSONCoders.decoder.decode(ServerErrorBody.self, from: $0) }?.message
                return .server(statusCode: statusCode, message: message)
            default: break
            }
        }
        if case let .responseSerializationFailed(reason) = error {
            return .decoding(String(describing: reason))
        }
        if let underlying = error.underlyingError {
            return AppError(underlying)
        }
        return .unknown(error.localizedDescription)
    }
}

/// Common `{"message": "..."}` error body. Adapt the keys to your backend.
struct ServerErrorBody: Decodable {
    let message: String?
}

/// Type-erases `any Encodable & Sendable` so Alamofire's generic `parameters:` accepts it.
struct AnyEncodable: Encodable, Sendable {
    private let value: any Encodable & Sendable
    init(_ value: any Encodable & Sendable) { self.value = value }
    func encode(to encoder: any Encoder) throws { try value.encode(to: encoder) }
}
