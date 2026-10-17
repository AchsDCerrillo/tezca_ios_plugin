import Foundation

/// Values that change per build flavor (Local / Dev / Prod).
///
/// Dev (Debug configuration) and Prod (Release) come from `Config/Dev.xcconfig` / `Prod.xcconfig`
/// through `Info.plist` (`API_BASE_URL`, `APP_ENVIRONMENT`). Local is the Debug build launched by the
/// `<App>Local` scheme, which overrides both values with environment variables. Only Debug and
/// Release configurations exist on purpose: Xcode builds local packages with Release settings for
/// any custom configuration name, which would silently drop `#if DEBUG` and testability.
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

    /// Reads the configuration from the main bundle's Info.plist. Environment variables with the
    /// same names win: the `<App>Local` scheme sets them to point a Debug build at a local server.
    public static func fromBundle(_ bundle: Bundle = .main, environment: [String: String] = ProcessInfo.processInfo.environment) -> AppConfiguration {
        let rawURL = environment["API_BASE_URL"] ?? bundle.object(forInfoDictionaryKey: "API_BASE_URL") as? String ?? ""
        let rawEnvironment = environment["APP_ENVIRONMENT"] ?? bundle.object(forInfoDictionaryKey: "APP_ENVIRONMENT") as? String ?? ""
        guard let url = URL(string: rawURL), url.scheme != nil else {
            assertionFailure("API_BASE_URL is missing or invalid in Info.plist: '\(rawURL)'")
            return AppConfiguration(baseURL: URL(string: "https://localhost")!, environment: .local)
        }
        return AppConfiguration(baseURL: url, environment: Environment(rawValue: rawEnvironment) ?? .dev)
    }
}
