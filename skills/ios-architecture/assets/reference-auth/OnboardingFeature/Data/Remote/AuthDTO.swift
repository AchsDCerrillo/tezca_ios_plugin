import Foundation

/// Body of `POST auth/login`. Encoded as `{"email": ..., "password": ...}`.
struct LoginRequest: Encodable, Sendable, Equatable {
    let email: String
    let password: String
}

/// Response of `POST auth/login`:
/// `{"access_token": "..", "refresh_token": "..", "user": {"id": 1, "name": "Ana"}}`.
struct LoginResponseDTO: Codable, Sendable, Equatable {
    let accessToken: String
    let refreshToken: String
    let user: UserDTO
}

struct UserDTO: Codable, Sendable, Equatable {
    let id: Int
    let name: String
}
