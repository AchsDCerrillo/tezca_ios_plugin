import Core
import DesignSystem
import Navigation
import SwiftUI

/// Entry screen of the unauthenticated flow. On success it switches to the authenticated flow.
struct LoginScreen: View {
    @State private var viewModel = LoginViewModel()
    @Environment(AppNavigator.self) private var navigator

    var body: some View {
        LoginContent(
            email: $viewModel.email,
            password: $viewModel.password,
            emailError: viewModel.emailError,
            passwordError: viewModel.passwordError,
            isSubmitting: viewModel.isSubmitting,
            canSubmit: viewModel.canSubmit,
            onSubmit: { Task { await viewModel.submit() } }
        )
        .alert(
            Text("onboarding.login.failed", bundle: .module),
            isPresented: Binding(get: { viewModel.error != nil }, set: { if !$0 { viewModel.dismissError() } }),
            presenting: viewModel.error
        ) { _ in
            Button(String(localized: "onboarding.login.ok", bundle: .module), role: .cancel) {}
        } message: { error in
            Text(viewModel.errorMessage ?? error.userMessage)
        }
        .onChange(of: viewModel.loggedInUser) { _, user in
            if user != nil { navigator.switchTo(.authenticated) }
        }
    }
}

struct LoginContent: View {
    @Environment(\.appTheme) private var theme
    @Binding var email: String
    @Binding var password: String
    let emailError: String?
    let passwordError: String?
    let isSubmitting: Bool
    let canSubmit: Bool
    let onSubmit: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: theme.spacing.lg) {
                VStack(alignment: .leading, spacing: theme.spacing.xs) {
                    Text("onboarding.login.title", bundle: .module)
                        .font(theme.typography.largeTitle)
                        .foregroundStyle(theme.colors.onSurface)
                    Text("onboarding.login.subtitle", bundle: .module)
                        .font(theme.typography.body)
                        .foregroundStyle(theme.colors.onSurfaceVariant)
                }
                VStack(spacing: theme.spacing.md) {
                    AppTextField(String(localized: "onboarding.login.emailField", bundle: .module), text: $email, error: emailError)
                        .textContentType(.username)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.next)
                    AppTextField(String(localized: "onboarding.login.passwordField", bundle: .module), text: $password, error: passwordError, isSecure: true)
                        .textContentType(.password)
                        .submitLabel(.go)
                        .onSubmit { if canSubmit { onSubmit() } }
                }
                PrimaryButton(String(localized: "onboarding.login.submit", bundle: .module), isLoading: isSubmitting, action: onSubmit)
                    .disabled(!canSubmit)
            }
            .padding(theme.spacing.lg)
            .padding(.top, theme.spacing.xl)
        }
        .scrollDismissesKeyboard(.interactively)
        .background(theme.colors.background)
    }
}

#Preview("Empty") {
    LoginContent(email: .constant(""), password: .constant(""), emailError: nil, passwordError: nil, isSubmitting: false, canSubmit: false, onSubmit: {})
}

#Preview("Errors") {
    LoginContent(email: .constant("ana@"), password: .constant(""), emailError: "Enter a valid email", passwordError: "Enter your password", isSubmitting: false, canSubmit: false, onSubmit: {})
}

#Preview("Submitting") {
    LoginContent(email: .constant("ana@kratosgym.com"), password: .constant("secret"), emailError: nil, passwordError: nil, isSubmitting: true, canSubmit: false, onSubmit: {})
}
