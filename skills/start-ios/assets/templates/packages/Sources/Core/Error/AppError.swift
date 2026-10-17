import Foundation

/// The one error type every layer speaks.
///
/// Data sources translate transport / storage errors (Alamofire, SwiftData, GRDB, a KMP SDK...)
/// into `AppError`, so repositories, use cases, ViewModels and views never import those libraries.
public enum AppError: Error, Equatable, Sendable {
    case network(NetworkReason)
    case unauthorized
    case forbidden
    case notFound
    case server(statusCode: Int, message: String?)
    case decoding(String)
    case storage(String)
    case validation(field: String, reason: String)
    /// A business rule failed. `code` is a stable identifier the UI can map to a message.
    case domain(code: String)
    case cancelled
    case unknown(String)

    public enum NetworkReason: Equatable, Sendable {
        case offline
        case timeout
        case other(String)
    }
}

public extension AppError {
    /// Wraps any error into an `AppError`, keeping it untouched when it already is one.
    init(_ error: any Error) {
        switch error {
        case let appError as AppError:
            self = appError
        case is CancellationError:
            self = .cancelled
        case let urlError as URLError:
            switch urlError.code {
            case .notConnectedToInternet, .networkConnectionLost, .dataNotAllowed:
                self = .network(.offline)
            case .timedOut:
                self = .network(.timeout)
            case .cancelled:
                self = .cancelled
            default:
                self = .network(.other(urlError.localizedDescription))
            }
        case let decodingError as DecodingError:
            self = .decoding(String(describing: decodingError))
        default:
            self = .unknown(String(describing: error))
        }
    }

    var isOffline: Bool { self == .network(.offline) }
    var isCancellation: Bool { self == .cancelled }
}
