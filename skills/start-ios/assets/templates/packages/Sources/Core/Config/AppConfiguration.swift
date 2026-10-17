import Foundation

/// Values that change per build flavor (Local / Dev / Prod).
///
/// They come from the app target's `Config/*.xcconfig` files, are copied into `Info.plist`
/// (`API_BASE_URL`, `APP_ENVIRONMENT`), and read once at launch.
public struct AppConfiguration: Sendable, Equatable {
    public enum Environment: String, Sendable {
        case local, dev, prod
    }

    public let baseURL: URL
    public let environment: Environment

    public init(baseURL: URL, environment: Environment) {
        self.baseURL = baseURL
        self.environment = environment
    }

    public var isProduction: Bool { environment == .prod }

    /// Reads the configuration from the main bundle's Info.plist.
    public static func fromBundle(_ bundle: Bundle = .main) -> AppConfiguration {
        let rawURL = bundle.object(forInfoDictionaryKey: "API_BASE_URL") as? String ?? ""
        let rawEnvironment = bundle.object(forInfoDictionaryKey: "APP_ENVIRONMENT") as? String ?? ""
        guard let url = URL(string: rawURL), url.scheme != nil else {
            assertionFailure("API_BASE_URL is missing or invalid in Info.plist: '\(rawURL)'")
            return AppConfiguration(baseURL: URL(string: "https://localhost")!, environment: .local)
        }
        return AppConfiguration(baseURL: url, environment: Environment(rawValue: rawEnvironment) ?? .dev)
    }
}
