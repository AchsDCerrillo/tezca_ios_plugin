import Networking

/// Every HTTP call of the Onboarding feature.
enum OnboardingEndpoint: Endpoint {
    case login(LoginRequest)
    // tezca-ios:onboarding-endpoints

    var path: String {
        switch self {
        case .login: "auth/login"
        }
    }

    var method: HTTPVerb {
        switch self {
        case .login: .post
        }
    }

    var body: (any Encodable & Sendable)? {
        switch self {
        case let .login(request): request
        }
    }

    /// Login is public: no bearer token, and a 401 means wrong credentials (no refresh retry).
    var requiresAuth: Bool {
        switch self {
        case .login: false
        }
    }
}
