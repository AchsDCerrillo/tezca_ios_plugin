import Core
import Networking

protocol OnboardingRemoteDataSource: Sendable {
    /// Throws `AppError.unauthorized` on 401 (wrong credentials).
    func login(_ request: LoginRequest) async throws -> LoginResponseDTO
}

struct DefaultOnboardingRemoteDataSource: OnboardingRemoteDataSource {
    let client: any APIClient

    func login(_ request: LoginRequest) async throws -> LoginResponseDTO {
        try await client.request(OnboardingEndpoint.login(request), as: LoginResponseDTO.self)
    }
}
