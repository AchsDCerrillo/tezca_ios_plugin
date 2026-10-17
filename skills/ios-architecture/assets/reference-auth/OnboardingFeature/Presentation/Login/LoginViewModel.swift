import Core
import FactoryKit
import Foundation
import Observation

/// Form ViewModel for the login screen.
@MainActor
@Observable
final class LoginViewModel {
    var email = "" { didSet { emailError = nil } }
    var password = "" { didSet { passwordError = nil } }
    private(set) var emailError: String?
    private(set) var passwordError: String?
    private(set) var isSubmitting = false
    /// Non-field failure (wrong credentials, offline, server...). Shown as an alert.
    private(set) var error: AppError?
    /// One-shot event: the screen switches to the authenticated flow when it becomes non-nil.
    private(set) var loggedInUser: User?

    var canSubmit: Bool {
        !email.trimmingCharacters(in: .whitespaces).isEmpty && !password.isEmpty && !isSubmitting
    }

    /// Message for `error`; wrong credentials get the feature's own copy.
    var errorMessage: String? {
        guard let error else { return nil }
        if error == .domain(code: LoginUseCase.invalidCredentials) {
            return String(localized: "onboarding.login.invalidCredentials", bundle: .module)
        }
        return nil // the screen falls back to `AppError.userMessage`
    }

    private let login: LoginUseCase

    init(login: LoginUseCase = Container.shared.loginUseCase()) {
        self.login = login
    }

    func submit() async {
        guard !isSubmitting else { return }
        isSubmitting = true
        error = nil
        defer { isSubmitting = false }
        do {
            loggedInUser = try await login(email: email, password: password)
        } catch let AppError.validation(field, reason) {
            switch (field, reason) {
            case ("email", "invalid"):
                emailError = String(localized: "onboarding.login.emailInvalid", bundle: .module)
            case ("email", _):
                emailError = String(localized: "onboarding.login.emailRequired", bundle: .module)
            default:
                passwordError = String(localized: "onboarding.login.passwordRequired", bundle: .module)
            }
        } catch {
            let appError = AppError(error)
            if !appError.isCancellation { self.error = appError }
        }
    }

    func dismissError() { error = nil }
}
