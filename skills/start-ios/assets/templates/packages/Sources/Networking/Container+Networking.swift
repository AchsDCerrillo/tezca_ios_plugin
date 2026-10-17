import Core
import FactoryKit

public extension Container {
    /// Override in `AppBootstrap` once a feature owns the session:
    /// `Container.shared.authTokenProvider.register { SessionTokenProvider() }`
    var authTokenProvider: Factory<any AuthTokenProvider> {
        self { NoAuthTokenProvider() }.singleton
    }

    var apiClient: Factory<any APIClient> {
        self {
            AlamofireAPIClient(configuration: self.appConfiguration(), tokenProvider: self.authTokenProvider())
        }.singleton
    }
}
