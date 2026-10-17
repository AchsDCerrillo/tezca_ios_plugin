import Core
import Foundation

/// Validates the credentials and signs in against the server.
///
/// Errors:
/// - `.validation(field: "email", reason: "empty" | "invalid")`
/// - `.validation(field: "password", reason: "empty")`
/// - `.domain(code: "invalidCredentials")` when the server answers 401
/// - anything else (`.network(.offline)`, `.server`...) is rethrown: login is online-only.
struct LoginUseCase: Sendable {
    static let invalidCredentials = "invalidCredentials"

    let repository: any AuthRepository

    func callAsFunction(email: String, password: String) async throws -> User {
        let email = email.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !email.isEmpty else { throw AppError.validation(field: "email", reason: "empty") }
        guard Self.isValidEmail(email) else { throw AppError.validation(field: "email", reason: "invalid") }
        guard !password.isEmpty else { throw AppError.validation(field: "password", reason: "empty") }
        do {
            return try await repository.login(email: email, password: password)
        } catch AppError.unauthorized {
            throw AppError.domain(code: Self.invalidCredentials)
        }
    }

    static func isValidEmail(_ email: String) -> Bool {
        email.wholeMatch(of: /[^@\s]+@[^@\s]+\.[^@\s]+/) != nil
    }
}
