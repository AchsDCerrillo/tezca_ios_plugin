import SwiftUI

/// Full-width primary call to action with a built-in loading state.
public struct PrimaryButton: View {
    @Environment(\.appTheme) private var theme
    @Environment(\.isEnabled) private var isEnabled
    private let title: String
    private let isLoading: Bool
    private let action: () -> Void

    public init(_ title: String, isLoading: Bool = false, action: @escaping () -> Void) {
        self.title = title
        self.isLoading = isLoading
        self.action = action
    }

    public var body: some View {
        Button(action: action) {
            ZStack {
                Text(title).opacity(isLoading ? 0 : 1)
                if isLoading { ProgressView().tint(theme.colors.onPrimary) }
            }
            .font(theme.typography.headline)
            .frame(maxWidth: .infinity, minHeight: 50)
            .foregroundStyle(theme.colors.onPrimary)
            .background(theme.colors.primary.opacity(isEnabled ? 1 : 0.4), in: .rect(cornerRadius: theme.radius.md))
        }
        .disabled(isLoading)
    }
}

/// Text field with a label and an optional validation message underneath.
public struct AppTextField: View {
    @Environment(\.appTheme) private var theme
    private let title: String
    @Binding private var text: String
    private let error: String?
    private let isSecure: Bool

    public init(_ title: String, text: Binding<String>, error: String? = nil, isSecure: Bool = false) {
        self.title = title
        self._text = text
        self.error = error
        self.isSecure = isSecure
    }

    public var body: some View {
        VStack(alignment: .leading, spacing: theme.spacing.xs) {
            Group {
                if isSecure {
                    SecureField(title, text: $text)
                } else {
                    TextField(title, text: $text)
                }
            }
            .padding(theme.spacing.md)
            .background(theme.colors.surfaceVariant, in: .rect(cornerRadius: theme.radius.md))
            .overlay {
                RoundedRectangle(cornerRadius: theme.radius.md)
                    .stroke(error == nil ? Color.clear : theme.colors.error, lineWidth: 1)
            }
            if let error {
                Text(error)
                    .font(theme.typography.caption)
                    .foregroundStyle(theme.colors.error)
            }
        }
    }
}
