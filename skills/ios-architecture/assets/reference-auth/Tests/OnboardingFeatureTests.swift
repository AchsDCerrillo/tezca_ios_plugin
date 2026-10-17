@testable import OnboardingFeature
import Core
import Foundation
import Networking
import Testing

@Suite("Onboarding remote data source")
struct OnboardingRemoteDataSourceTests {
    @Test func loginPostsCredentialsWithoutAuth() async throws {
        let client = FakeAPIClient()
        client.responses["POST auth/login"] = LoginResponseDTO.sample
        let remote = DefaultOnboardingRemoteDataSource(client: client)

        let response = try await remote.login(LoginRequest(email: "ana@kratosgym.com", password: "secret"))

        #expect(response == .sample)
        let endpoint = try #require(client.requests.first)
        #expect(endpoint.requiresAuth == false)
        #expect(endpoint.body as? LoginRequest == LoginRequest(email: "ana@kratosgym.com", password: "secret"))
    }

    @Test func decodesContractJSON() throws {
        let json = #"{"access_token":"a.b.c","refresh_token":"r.s.t","user":{"id":1,"name":"Ana"}}"#
        let dto = try JSONCoders.decoder.decode(LoginResponseDTO.self, from: Data(json.utf8))
        #expect(dto == LoginResponseDTO(accessToken: "a.b.c", refreshToken: "r.s.t", user: UserDTO(id: 1, name: "Ana")))
    }

    @Test func encodesRequestAsEmailAndPassword() throws {
        let data = try JSONCoders.encoder.encode(LoginRequest(email: "a@b.co", password: "p"))
        let object = try #require(try JSONSerialization.jsonObject(with: data) as? [String: String])
        #expect(object == ["email": "a@b.co", "password": "p"])
    }
}

@Suite("Auth repository")
struct AuthRepositoryTests {
    @Test func loginStoresSession() async throws {
        let client = FakeAPIClient()
        client.responses["POST auth/login"] = LoginResponseDTO.sample
        let local = InMemorySessionLocalDataSource()
        let repository = DefaultAuthRepository(remote: DefaultOnboardingRemoteDataSource(client: client), local: local)

        let user = try await repository.login(email: "ana@kratosgym.com", password: "secret")

        #expect(user == User(id: 1, name: "Ana"))
        #expect(await local.session == StoredSession(accessToken: "at", refreshToken: "rt", userID: 1, userName: "Ana"))
        #expect(try await repository.currentUser() == user)
    }

    @Test func failedLoginStoresNothing() async throws {
        let client = FakeAPIClient()
        client.error = .network(.offline)
        let local = InMemorySessionLocalDataSource()
        let repository = DefaultAuthRepository(remote: DefaultOnboardingRemoteDataSource(client: client), local: local)

        await #expect(throws: AppError.network(.offline)) {
            try await repository.login(email: "ana@kratosgym.com", password: "secret")
        }
        #expect(await local.session == nil)
    }

    @Test func tokenProviderReadsStoredToken() async throws {
        let local = InMemorySessionLocalDataSource()
        let provider = SessionTokenProvider(local: local)
        #expect(await provider.accessToken() == nil)
        try await local.save(StoredSession(accessToken: "at", refreshToken: "rt", userID: 1, userName: "Ana"))
        #expect(await provider.accessToken() == "at")
    }
}

@Suite("Login use case")
struct LoginUseCaseTests {
    @Test func rejectsEmptyEmail() async {
        let useCase = LoginUseCase(repository: FakeAuthRepository())
        await #expect(throws: AppError.validation(field: "email", reason: "empty")) {
            try await useCase(email: "  ", password: "x")
        }
    }

    @Test func rejectsInvalidEmail() async {
        let useCase = LoginUseCase(repository: FakeAuthRepository())
        await #expect(throws: AppError.validation(field: "email", reason: "invalid")) {
            try await useCase(email: "ana@", password: "x")
        }
    }

    @Test func rejectsEmptyPassword() async {
        let useCase = LoginUseCase(repository: FakeAuthRepository())
        await #expect(throws: AppError.validation(field: "password", reason: "empty")) {
            try await useCase(email: "ana@kratosgym.com", password: "")
        }
    }

    @Test func mapsUnauthorizedToInvalidCredentials() async {
        let repository = FakeAuthRepository()
        repository.result = .failure(.unauthorized)
        await #expect(throws: AppError.domain(code: LoginUseCase.invalidCredentials)) {
            try await LoginUseCase(repository: repository)(email: "ana@kratosgym.com", password: "bad")
        }
    }

    @Test func trimsEmailBeforeCallingServer() async throws {
        let repository = FakeAuthRepository()
        _ = try await LoginUseCase(repository: repository)(email: " ana@kratosgym.com ", password: "secret")
        #expect(repository.logins.first?.email == "ana@kratosgym.com")
    }
}

@Suite("Login ViewModel")
@MainActor
struct LoginViewModelTests {
    @Test func successfulLoginEmitsUser() async {
        let vm = LoginViewModel(login: LoginUseCase(repository: FakeAuthRepository()))
        vm.email = "ana@kratosgym.com"
        vm.password = "secret"
        #expect(vm.canSubmit)

        await vm.submit()

        #expect(vm.loggedInUser == User(id: 1, name: "Ana"))
        #expect(vm.error == nil)
        #expect(!vm.isSubmitting)
    }

    @Test func wrongCredentialsShowsAlert() async {
        let repository = FakeAuthRepository()
        repository.result = .failure(.unauthorized)
        let vm = LoginViewModel(login: LoginUseCase(repository: repository))
        vm.email = "ana@kratosgym.com"
        vm.password = "bad"

        await vm.submit()

        #expect(vm.error == .domain(code: LoginUseCase.invalidCredentials))
        #expect(vm.errorMessage != nil)
        #expect(vm.loggedInUser == nil)
    }

    @Test func offlineIsAnErrorNotAnOfflineLogin() async {
        let repository = FakeAuthRepository()
        repository.result = .failure(.network(.offline))
        let vm = LoginViewModel(login: LoginUseCase(repository: repository))
        vm.email = "ana@kratosgym.com"
        vm.password = "secret"

        await vm.submit()

        #expect(vm.error == .network(.offline))
        #expect(vm.loggedInUser == nil)
    }

    @Test func invalidEmailSetsFieldErrorAndEditingClearsIt() async {
        let vm = LoginViewModel(login: LoginUseCase(repository: FakeAuthRepository()))
        vm.email = "ana@"
        vm.password = "secret"

        await vm.submit()
        #expect(vm.emailError != nil)

        vm.email = "ana@kratosgym.com"
        #expect(vm.emailError == nil)
    }
}

@Suite("Session local data source")
struct SessionLocalDataSourceTests {
    @Test func savesLoadsAndClearsThroughSecureStore() async throws {
        let store = InMemorySecureStore()
        let local = DefaultSessionLocalDataSource(store: store)
        let session = StoredSession(accessToken: "a", refreshToken: "r", userID: 1, userName: "Ana")

        try await local.save(session)
        #expect(try await DefaultSessionLocalDataSource(store: store).load() == session)

        try await local.clear()
        #expect(try await local.load() == nil)
    }
}
