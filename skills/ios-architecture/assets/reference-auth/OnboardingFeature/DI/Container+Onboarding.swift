import Core
import FactoryKit
import Networking

// Dependency graph of the Onboarding feature. Each make-* skill adds one computed
// property per type under its marker; ViewModels resolve use cases from here through
// default init arguments, and tests override them with `Container.shared.x.register { ... }`.
extension Container {
    // MARK: Data sources
    var onboardingRemoteDataSource: Factory<any OnboardingRemoteDataSource> {
        self { DefaultOnboardingRemoteDataSource(client: self.apiClient()) }
    }

    var sessionLocalDataSource: Factory<any SessionLocalDataSource> {
        self { DefaultSessionLocalDataSource(store: self.secureStore()) }.singleton
    }
    // tezca-ios:onboarding-datasources

    // MARK: Repositories
    var authRepository: Factory<any AuthRepository> {
        self { DefaultAuthRepository(remote: self.onboardingRemoteDataSource(), local: self.sessionLocalDataSource()) }.singleton
    }
    // tezca-ios:onboarding-repositories

    // MARK: Use cases
    var loginUseCase: Factory<LoginUseCase> {
        self { LoginUseCase(repository: self.authRepository()) }
    }

    var getCurrentUserUseCase: Factory<GetCurrentUserUseCase> {
        self { GetCurrentUserUseCase(repository: self.authRepository()) }
    }
    // tezca-ios:onboarding-usecases
}
