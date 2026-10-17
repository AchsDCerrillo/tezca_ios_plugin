import Core
import Foundation

public extension AppError {
    /// A localized, user-facing message. Feature modules can switch on `.domain(code:)`
    /// themselves to show more specific copy.
    var userMessage: String {
        switch self {
        case .network(.offline): String(localized: "error.offline", bundle: .module)
        case .network(.timeout): String(localized: "error.timeout", bundle: .module)
        case .unauthorized: String(localized: "error.unauthorized", bundle: .module)
        case .notFound: String(localized: "error.notFound", bundle: .module)
        case let .server(_, message?) where !message.isEmpty: message
        default: String(localized: "error.generic", bundle: .module)
        }
    }
}
