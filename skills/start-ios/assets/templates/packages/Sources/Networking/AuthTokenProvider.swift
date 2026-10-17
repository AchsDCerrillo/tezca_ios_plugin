import Foundation

/// Supplies the bearer token for endpoints with `requiresAuth == true`.
///
/// The default `NoAuthTokenProvider` sends no token. A feature that owns the session
/// (usually `Onboarding`) registers its own implementation in `AppBootstrap`.
public protocol AuthTokenProvider: Sendable {
    func accessToken() async -> String?
    /// Called once after a 401. Return `true` when a new token is available and the
    /// request should be retried; `false` to give up (the call fails with `.unauthorized`).
    func refreshToken() async -> Bool
}

public struct NoAuthTokenProvider: AuthTokenProvider {
    public init() {}
    public func accessToken() async -> String? { nil }
    public func refreshToken() async -> Bool { false }
}
